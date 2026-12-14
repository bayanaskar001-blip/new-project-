import subprocess
R="/tmp/claude-0/s/282434498306/scratchpad"; B=f"{R}/build"; FPS=30
def sh(c): subprocess.run(c,shell=True,check=True)
# (name, start, end, z0, z1, cx, cy, fade_color)
shots=[("n9a",38.8375,41.33,1.00,1.08,0.50,0.50,"white"),
       ("n9b",41.33,42.95,1.85,2.05,0.27,0.47,"white"),
       ("n9c",42.95,45.05,1.40,1.55,0.62,0.60,"white")]
for n,a,b,z0,z1,cx,cy,fc in shots:
    d=b-a; N=round(d*FPS)
    z=f"({z0}+({z1}-{z0})*on/{N})"
    sh(f"ffmpeg -v error -y -loop 1 -i {B}/n9_up.png -vf \"crop=1594:2836,zoompan=z='{z}':x='max(0,min(iw-iw/zoom,{cx}*iw-iw/zoom/2))':y='max(0,min(ih-ih/zoom,{cy}*ih-ih/zoom/2))':d={N}:s=1080x1920:fps={FPS},"
       f"eq=contrast=1.06:saturation=1.05,vignette=PI/5,fade=in:st=0:d=0.15:color={fc}\" -frames:v {N} -c:v libx264 -crf 16 -pix_fmt yuv420p {B}/{n}.mp4")
names=["s1","s2","s3","s4","s5","s6","s7","s8","day47","n9a","n9b","n9c"]
open(f"{B}/list2.txt","w").write("".join(f"file '{B}/{n}.mp4'\n" for n in names))
sh(f"ffmpeg -v error -y -f concat -safe 0 -i {B}/list2.txt -c copy {B}/video_raw2.mp4")
