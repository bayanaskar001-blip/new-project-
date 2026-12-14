import subprocess
R = "/tmp/claude-0/s/282434498306/scratchpad"; A = f"{R}/out/aud"; B = f"{R}/build"
TOTAL = 45.06
# (file, start_sec, volume, max_len)
sfx = [
 ("braam", 0.00, 1.0, 3), ("heartbeat", 0.00, 0.6, 2.5), ("choir", 0.45, 0.55, 2.8),
 ("whoosh", 3.25, 0.5, 1.0), ("flash", 3.40, 0.45, 3.5),
 ("whoosh", 9.13, 0.5, 1.0), ("locker", 9.30, 0.7, 1.5),
 ("whoosh", 13.08, 0.5, 1.0), ("tick", 13.25, 0.45, 1.2),
 ("whoosh", 18.78, 0.5, 1.0), ("braam", 18.90, 0.55, 2.0),
 ("whoosh", 24.23, 0.5, 1.0), ("tick", 25.9, 0.4, 1.0),
 ("whoosh", 28.23, 0.5, 1.0), ("stamp", 29.10, 0.9, 1.2),
 ("whoosh", 32.23, 0.5, 1.0), ("crowd", 32.40, 0.55, 4.0),
 ("braam", 36.48, 0.9, 2.3), ("heartbeat", 36.6, 0.7, 2.2),
 ("scratch", 38.80, 1.0, 1.0), ("tick", 39.6, 0.35, 1.2),
 ("whoosh", 41.22, 0.5, 1.0), ("stamp", 41.36, 0.9, 1.2),
 ("trombone", 42.95, 0.9, 2.1),
]
inputs = [f"-i {A}/voice2.wav", f"-i {A}/music.wav"] + [f"-i {A}/{n}.wav" for n, *_ in sfx]
fc = [
 "[0:a]atempo=1.12,adelay=150|150,volume=1.6,highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=120,asplit=2[vo][sc]",
 # music: plays until the record scratch, fades out, ducked under voice
 "[1:a]atrim=0:38.85,afade=t=in:st=0:d=0.3,afade=t=out:st=38.55:d=0.3,volume=0.55[mu]",
 "[mu][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[mud]",
]
labs = []
for i, (n, st, v, ml) in enumerate(sfx):
    ms = int(st * 1000)
    fc.append(f"[{i+2}:a]atrim=0:{ml},afade=t=out:st={max(0, ml-0.25)}:d=0.25,volume={v},adelay={ms}|{ms}[x{i}]")
    labs.append(f"[x{i}]")
fc.append(f"[vo][mud]{''.join(labs)}amix=inputs={len(labs)+2}:normalize=0:duration=longest,atrim=0:{TOTAL},alimiter=limit=0.9,loudnorm=I=-14:TP=-1.0:LRA=11[out]")
cmd = f"ffmpeg -v error -y {' '.join(inputs)} -filter_complex \"{';'.join(fc)}\" -map [out] -ar 48000 -ac 2 {B}/mix.wav"
subprocess.run(cmd, shell=True, check=True)
