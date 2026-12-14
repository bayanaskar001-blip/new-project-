import json, subprocess, os
R = "/tmp/claude-0/s/282434498306/scratchpad"
O = f"{R}/out"; B = f"{R}/build"; os.makedirs(B, exist_ok=True)
SPEED = 1.12; LEAD = 0.15; FPS = 30
W, H = 1080, 1920
def T(t): return LEAD + t / SPEED
def sh(c): subprocess.run(c, shell=True, check=True)

words = [w for w in json.load(open(f"{R}/words.json")) if not w["text"].startswith("[")]

# orig-time boundaries -> segments
bnd = [0, 3.60, 10.18, 14.60, 20.98, 27.09, 31.57, 36.05, 40.69, 43.33]
END_VOICE = 46.17
FINALE = 3.0
segs = []
names = ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "day47", "s9"]
for i, n in enumerate(names):
    a = 0 if i == 0 else T(bnd[i])
    b = T(bnd[i + 1]) if i + 1 < len(bnd) else T(END_VOICE) + 0.25
    segs.append((n, a, b))
segs.append(("finale", segs[-1][2], segs[-1][2] + FINALE))
TOTAL = segs[-1][2]
print("TOTAL", TOTAL); [print(s) for s in segs]

# per-segment look: (source, source_start, zoom_from, zoom_to, fade_in_color)
look = {
 "s1": ("s1", 0.0, 1.10, 1.00, "white"),
 "s2": ("s2", 0.0, 1.00, 1.08, "black"),
 "s3": ("s3", 0.0, 1.00, 1.10, "white"),
 "s4": ("s4", 0.0, 1.06, 1.00, "black"),
 "s5": ("s5", 0.0, 1.00, 1.10, "white"),
 "s6": ("s6", 0.0, 1.00, 1.07, "black"),
 "s7": ("s7", 0.0, 1.00, 1.06, "white"),
 "s8": ("s8", 0.0, 1.00, 1.08, "black"),
 "s9": ("s9", 0.0, 1.00, 1.15, "white"),
}
def dur(p): return float(subprocess.check_output(f"ffprobe -v error -show_entries format=duration -of csv=p=0 {p}", shell=True))

parts = []
for n, a, b in segs:
    d = b - a; out = f"{B}/{n}.mp4"; parts.append(out)
    if n in look:
        src, ss, z0, z1, fc = look[n]
        p = f"{O}/vid/{src}.mp4"
        avail = dur(p) - ss - 0.05
        f = max(1.0, d / avail)  # slow down if clip too short
        if n == "s7":
            # near-square clip: blurred 9:16 background + sharp clip in the middle
            base = (f"[0:v]setpts={f:.4f}*(PTS-STARTPTS),fps={FPS},split[a][b];"
                    f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.15[bg];"
                    f"[b]scale={int(W*1.25)}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-60[v0];[v0]")
        else:
            base = f"[0:v]setpts={f:.4f}*(PTS-STARTPTS),fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}[v0];[v0]"
        zoom = (f"scale=w='trunc({W}*({z0}+({z1}-{z0})*t/{d:.3f})/2)*2':h='trunc({H}*({z0}+({z1}-{z0})*t/{d:.3f})/2)*2':eval=frame,"
                f"crop={W}:{H}")
        fade = f",fade=in:st=0:d=0.18:color={fc}"
        grade = ",eq=contrast=1.06:saturation=1.05,vignette=PI/5"
        sh(f"ffmpeg -v error -y -ss {ss} -i {p} -filter_complex \"{base}{zoom}{fade}{grade}[v]\" -map [v] -t {d:.3f} -r {FPS} -an -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p {out}")
    elif n == "day47":
        # freeze last frame of s8, desaturate, slow zoom
        sh(f"ffmpeg -v error -y -sseof -0.1 -i {O}/vid/s8.mp4 -frames:v 1 {B}/s8last.png")
        sh(f"ffmpeg -v error -y -loop 1 -i {B}/s8last.png -filter_complex \"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
           f"scale=w='trunc({W}*(1+0.12*t/{d:.3f})/2)*2':h='trunc({H}*(1+0.12*t/{d:.3f})/2)*2':eval=frame,crop={W}:{H},"
           f"hue=s=0,eq=contrast=1.25:brightness=-0.08,noise=alls=12:allf=t,vignette=PI/4,fade=in:st=0:d=0.12:color=white[v]\" -map [v] -t {d:.3f} -r {FPS} -c:v libx264 -crf 16 -pix_fmt yuv420p {out}")
    elif n == "finale":
        sh(f"ffmpeg -v error -y -ss 0.4 -i {O}/vid/s9.mp4 -frames:v 1 {B}/s9freeze.png")
        sh(f"ffmpeg -v error -y -loop 1 -i {B}/s9freeze.png -filter_complex \"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
           f"scale=w='trunc({W}*(1.0+0.14*t/{d:.3f})/2)*2':h='trunc({H}*(1.0+0.14*t/{d:.3f})/2)*2':eval=frame,crop={W}:{H}:(iw-{W})*0.6:(ih-{H})*0.5,"
           f"eq=contrast=1.1:saturation=1.2,vignette=PI/4,fade=in:st=0:d=0.1:color=white[v]\" -map [v] -t {d:.3f} -r {FPS} -c:v libx264 -crf 16 -pix_fmt yuv420p {out}")

open(f"{B}/list.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
sh(f"ffmpeg -v error -y -f concat -safe 0 -i {B}/list.txt -c copy {B}/video_raw.mp4")
json.dump({"segs": segs, "total": TOTAL}, open(f"{B}/timeline.json", "w"))
