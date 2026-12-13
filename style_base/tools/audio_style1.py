import json, math, subprocess, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
S = '/tmp/claude-0/s/822062621290/scratchpad'
SRC = '/root/.claude/uploads/03fa7c45-ac5c-5a5c-86b3-196acabdde48/bfe08bd4-copy_B8CE0DB4-680D-42F6-9357-EC7A63CD04CA.mov'
SR = 48000
tl = json.load(open(S + '/style1_tl.json'))
TOTAL = tl['total']; N = int(TOTAL * SR)
subprocess.run(f'ffmpeg -v error -y -i "{SRC}" -vn -ac 2 -ar {SR} -c:a pcm_f32le {S}/src48.wav', shell=True, check=True)
_, src = wavfile.read(S + '/src48.wav'); src = src.astype(np.float32)

voice = np.zeros((N, 2), np.float32); vmask = np.zeros(N, np.float32)
prev_end = None
for a, t0, d in tl['audio_map']:
    seg = src[int(a * SR):int((a + d) * SR)].copy()
    p0 = int(t0 * SR); seg = seg[:max(0, N - p0)]
    contiguous = prev_end is not None and abs(prev_end[0] - a) < 0.01 and abs(prev_end[1] - t0) < 0.03
    fl = int(0.025 * SR)
    if not contiguous: seg[:fl] *= np.linspace(0, 1, fl)[:, None]
    voice[p0:p0 + len(seg)] += seg; vmask[p0:p0 + len(seg)] = 1
    prev_end = (a + d, t0 + d)
# fade tails before cards (fade last 40ms of each non-contiguous segment end)
ends = []
for i, (a, t0, d) in enumerate(tl['audio_map']):
    nxt = tl['audio_map'][i + 1] if i + 1 < len(tl['audio_map']) else None
    if nxt is None or abs(nxt[0] - (a + d)) > 0.01:
        e = int((t0 + d) * SR); fl = int(0.04 * SR)
        voice[max(0, e - fl):e] *= np.linspace(1, 0, min(fl, e))[:, None]
rms = np.sqrt(np.mean(voice[vmask > 0] ** 2)); voice *= 0.1 / rms

rng = np.random.default_rng(5)
t_all = np.arange(N) / SR
def midi(m): return 440 * 2 ** ((m - 69) / 12)
music = np.zeros((N, 2), np.float32)
def add(buf, start, sig, pan=0.0):
    s0 = int(start * SR); e = min(len(buf), s0 + len(sig))
    if s0 >= len(buf) or e <= s0: return
    l = math.cos((pan + 1) * math.pi / 4); r = math.sin((pan + 1) * math.pi / 4)
    buf[s0:e, 0] += sig[:e - s0] * l; buf[s0:e, 1] += sig[:e - s0] * r
bpm = 72; beat = 60 / bpm; bar = 4 * beat
chords = [[48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 55]]  # Cmaj7 Am7 Fmaj7 G
for bi in range(int(TOTAL / bar) + 2):
    ch = chords[bi % 4]; t0 = bi * bar
    L = int((bar + 2) * SR); tt = np.arange(L) / SR
    env = np.minimum(tt / 1.5, 1) * np.clip((bar + 2 - tt) / 2, 0, 1)
    for n_ in ch:
        f = midi(n_ + 12)
        for det, pan in [(-0.1, -0.5), (0.1, 0.5)]:
            sig = sum((0.45 ** h) * np.sin(2 * np.pi * f * (h + 1) * tt * (1 + det / 100) + rng.uniform(0, 6)) for h in range(3))
            add(music, t0, (sig * env * 0.018).astype(np.float32), pan)
    Lb = int(bar * SR); tb = np.arange(Lb) / SR
    add(music, t0, (np.sin(2 * np.pi * midi(ch[0] - 12) * tb) * np.minimum(tb / 0.3, 1) * np.exp(-tb * 0.35) * 0.09).astype(np.float32))
    # soft piano notes (sparse)
    for si, (pi_, oc) in enumerate([(0, 24), (2, 24), (3, 24), (1, 36), (2, 24), (0, 36)]):
        f = midi(ch[pi_] + oc); Lp = int(2.5 * SR); tp = np.arange(Lp) / SR
        envp = np.minimum(tp / 0.006, 1) * np.exp(-tp * 2.2)
        sig = (np.sin(2 * np.pi * f * tp) + 0.25 * np.sin(2 * np.pi * 2 * f * tp) + 0.06 * np.sin(2 * np.pi * 3 * f * tp)) * envp
        add(music, t0 + si * bar / 6, (sig * 0.022).astype(np.float32), 0.3 if si % 2 else -0.3)
ir_len = int(2.8 * SR); ir = rng.standard_normal((ir_len, 2)) * np.exp(-np.arange(ir_len) / SR * 2.4)[:, None]
ir = sosfilt(butter(2, 3500, 'lp', fs=SR, output='sos'), ir, axis=0); ir /= np.sqrt((ir ** 2).sum(0))
wet = np.stack([fftconvolve(music[:, c], ir[:, c])[:N] for c in range(2)], 1)
music = music * 0.65 + wet * 0.55
music = sosfilt(butter(2, 7000, 'lp', fs=SR, output='sos'), music, axis=0).astype(np.float32)
music *= 0.1 / np.sqrt(np.mean(music ** 2))           # music RMS == voice RMS reference
duck = np.where(vmask > 0, 10 ** (-17 / 20), 10 ** (-8 / 20)).astype(np.float32)
k = int(0.3 * SR); duck = np.convolve(duck, np.ones(k) / k, mode='same')
music *= duck[:, None]
music *= np.minimum(1, t_all / 0.8)[:, None]
fade_start = TOTAL - 3.7
music *= np.clip(1 - (t_all - fade_start) / 3.7, 0, 1)[:, None]

sfx = np.zeros((N, 2), np.float32)
def boom():
    L = int(1.6 * SR); tt = np.arange(L) / SR
    f = 38 + 50 * np.exp(-tt * 12)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.6) * np.minimum(tt / 0.004, 1)
    nz = sosfilt(butter(2, 180, 'lp', fs=SR, output='sos'), rng.standard_normal(L)) * np.exp(-tt * 18) * 0.6
    return (s + nz) * 0.42
for kind, t in tl['events']:
    if kind == 'boom': add(sfx, t, boom().astype(np.float32))

mix = voice + music + sfx
mix[-int(0.45 * SR):] *= np.linspace(1, 0, int(0.45 * SR))[:, None]
pk = np.abs(mix).max(); print('peak', pk, 'total', TOTAL)
if pk > 0.98: mix *= 0.98 / pk
wavfile.write(S + '/style1_mix.wav', SR, mix.astype(np.float32))
subprocess.run(f'ffmpeg -v error -y -i {S}/style1_v.mp4 -i {S}/style1_mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k '
               f'-af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -movflags +faststart -shortest {S}/style1_final.mp4', shell=True, check=True)
print('done')
