#!/usr/bin/env python3
"""Наложение B-roll (видео или фото) поверх участков исходника, звук исходника сохраняется.

    python3 broll.py broll.json

broll.json:
{
  "source": "src.mov", "output": "out.mp4",
  "clips": [
    {"from": 8.24, "to": 9.52, "file": "turkey.mp4", "label": "Түркия", "offset": 0.0},
    {"from": 9.52, "to": 11.2, "file": "maldives.jpg", "label": "Мальдив аралдары"}
  ],
  "kenburns": 1.08,          # медленный наезд на каждом клипе (1.0 — без него)
  "label": true              # подпись страны в стиле базы (крем + янтарная точка, мягкая тень)
}
Клип масштабируется «cover» в кадр 1080×1920 (обрезка по центру), стыки — жёсткие склейки на словах.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE = json.load(open(os.path.join(HERE, "..", "style.json")))
W, H = STYLE["canvas"]["width"], STYLE["canvas"]["height"]
FONT = os.path.join(HERE, "..", STYLE["fonts"]["caption"]["file"])
C = STYLE["colors"]


def main():
    plan = json.load(open(sys.argv[1])); base = os.path.dirname(os.path.abspath(sys.argv[1]))
    P = lambda f: f if os.path.isabs(f) else os.path.join(base, f)
    src = P(plan["source"]); kb = plan.get("kenburns", 1.08)
    fps = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=r_frame_rate", "-of", "csv=p=0", src]).decode().strip()
    inputs = ["-i", src]; fc = [f"[0:v]scale={W}:{H},setsar=1,fps={fps}[base]"]; last = "base"
    for i, c in enumerate(plan["clips"], 1):
        d = c["to"] - c["from"]; f = P(c["file"])
        if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            inputs += ["-loop", "1", "-t", f"{d + 0.1:.3f}", "-i", f]
        else:
            inputs += ["-ss", f"{c.get('offset', 0):.3f}", "-t", f"{d + 0.1:.3f}", "-i", f]
        z = f"(1+({kb}-1)*t/{d:.3f})"  # медленный наезд к центру за длительность клипа
        if plan.get("fit", "cover") == "contain_blur":
            # горизонтальный кадр на всю ширину поверх его же размытой копии (для 16:9 исходников низкого разрешения)
            fh = round(W * 9 / 16 / 2) * 2; fy = plan.get("fg_y", (H - fh) // 2 - 120)
            fc.append(f"[{i}:v]fps={fps},setsar=1,split[bg{i}][fg{i}]")
            fc.append(f"[bg{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                      f"boxblur=40:2,eq=brightness=-0.12:saturation=1.1[bgb{i}]")
            fc.append(f"[fg{i}]scale={W}:{fh},scale=w='ceil({W}*{z}/2)*2':h='ceil({fh}*{z}/2)*2':eval=frame,"
                      f"crop={W}:{fh}[fgz{i}]")
            fc.append(f"[bgb{i}][fgz{i}]overlay=0:{fy},format=yuv420p,setpts=PTS-STARTPTS+{c['from']:.3f}/TB[b{i}]")
            label_y = fy + fh + 50
        else:
            fc.append(f"[{i}:v]fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,"
                      f"crop={W}:{H},scale=w='ceil({W}*{z}/2)*2':h='ceil({H}*{z}/2)*2':eval=frame,"
                      f"crop={W}:{H},setsar=1,format=yuv420p,setpts=PTS-STARTPTS+{c['from']:.3f}/TB[b{i}]")
            label_y = "h*0.80"
        fo = c.get("fade_out", 0); bl = f"b{i}"  # растворение клипа в исходник (уход с перебивки без резкой склейки)
        if fo:
            fc.append(f"[b{i}]format=yuva420p,fade=t=out:st={c['to'] - fo:.3f}:d={fo:.3f}:alpha=1[bf{i}]"); bl = f"bf{i}"
        fc.append(f"[{last}][{bl}]overlay=0:0:eof_action=pass:enable='between(t,{c['from']:.3f},{c['to']:.3f})'[o{i}]")
        last = f"o{i}"
        if plan.get("label", True) and c.get("label"):
            txt = c["label"].replace(":", "\\:").replace("'", "’")
            tf = os.path.join(tempfile.gettempdir(), f"lbl_{i}.txt"); open(tf, "w").write(txt)
            a = f"if(lt(t,{c['from']:.3f}+0.12),(t-{c['from']:.3f})/0.12,1)"
            fc.append(f"[{last}]drawtext=fontfile='{FONT}':textfile='{tf}':fontsize=66:fontcolor={C['caption_text']}:"
                      f"x=(w-text_w)/2:y={label_y}:shadowcolor={C['caption_shadow']}@0.65:shadowx=0:shadowy=4:"
                      f"alpha='{a}':enable='between(t,{c['from']:.3f},{c['to']:.3f})'[t{i}]")
            last = f"t{i}"
    fc.append(f"[{last}]format=yuv420p[vout]")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as g:
        g.write(";\n".join(fc)); gf = g.name
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex_script", gf, "-map", "[vout]", "-map", "0:a",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", P(plan["output"])], check=True)
    print("готово →", P(plan["output"]))


if __name__ == "__main__":
    main()
