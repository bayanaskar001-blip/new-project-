#!/usr/bin/env python3
"""Сборка ролика в стиле базы: раскладки full/split, punch-in зумы, въезд/выезд панели,
субтитры (.ass), музыкальная подложка, SFX и нормализация громкости до −14 LUFS.

    python3 render.py plan.json

plan.json (все времена — по таймлайну исходника; исходник уже черново смонтирован):
{
  "source": "raw.mp4",
  "output": "final.mp4",
  "segments": [
    {"from": 0.0,  "to": 0.43, "layout": "full",  "zoom": 1.0},
    {"from": 0.43, "to": 8.77, "layout": "split", "panel": "p1.mp4"},   # панель: видео 1080×760 (panels.py) или PNG
    {"from": 8.77, "to": 9.2,  "layout": "full",  "zoom": 1.0},
    {"from": 9.2,  "to": 9.83, "layout": "full",  "zoom": 1.2}
  ],
  "zoom_anchor": [540, 600],          # точка, которая остаётся на месте при зуме (лицо); у сегмента можно "anchor": [x, y]
  "captions": "captions.ass",          # make_captions.py (необязательно)
  "music": {"file": "bed.mp3", "gain_db": -17},   # необязательно; зацикливается, fade-out в конце
  "sfx": [{"t": 9.2, "file": "pop.wav", "gain_db": -12}],
  "voice_sections": [[0, 8.24], [8.24, 24.29], [24.29, 33.18]],   # куски с разной записью голоса — выравниваются по громкости
                                                                  # (элемент может быть {"from","to","treble": дБ} для глухого микрофона)
  "voice_lufs": -16
}
Переход full→split начинается в момент "from" сплит-сегмента (въезд 370 мс),
split→full заканчивается в момент "to" (выезд 300 мс) — как в референсе.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE = json.load(open(os.path.join(HERE, "..", "style.json")))
W, H, FPS = STYLE["canvas"]["width"], STYLE["canvas"]["height"], STYLE["canvas"]["fps"]
SPL = STYLE["layout"]["split"]; PH, OFF = SPL["panel_height"], SPL["video_offset_y"]
T_IN = STYLE["transitions"]["panel_in_push_down"]["duration_ms"] / 1000
T_OUT = STYLE["transitions"]["panel_out_push_up"]["duration_ms"] / 1000
BG = STYLE["colors"]["panel_bg"].lstrip("#")


def lufs(f, dur=None):
    """Интегральная громкость файла (LUFS) — чтобы ставить музыку относительно голоса, а не вслепую."""
    import re
    cmd = ["ffmpeg", "-nostats", "-i", f] + (["-t", f"{dur:.3f}"] if dur else []) + ["-vn", "-af", "ebur128", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])


def lufs_part(f, a0, a1):
    import re
    out = subprocess.run(["ffmpeg", "-nostats", "-ss", f"{a0:.3f}", "-t", f"{a1 - a0:.3f}", "-i", f, "-vn",
                          "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])


def probe_dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode().strip())


def p_expr(segs):
    """P(t) ∈ [0,1]: 0 — full, 1 — split; плавные въезды/выезды."""
    keys = []  # (t0, t1, v0, v1, kind)
    prev = "full"
    for s in segs:
        lay = s.get("layout", "full")
        if lay == "split" and prev != "split":
            keys.append((s["from"], s["from"] + T_IN, 0, 1, "out"))
        if lay != "split" and prev == "split":
            keys.append((s["from"] - T_OUT, s["from"], 1, 0, "io"))
        prev = lay
    expr = "0" if segs[0].get("layout", "full") != "split" else "1"
    # строим с конца: if(lt(t,t0), <до>, if(lt(t,t1), ease, <после>))
    level = []
    v_after = None
    cur = 1 if segs[0].get("layout") == "split" else 0
    parts = []
    for (t0, t1, v0, v1, kind) in keys:
        parts.append((t0, t1, v0, v1, kind))
    def ease(t0, t1, v0, v1, kind):
        x = f"clip((t-{t0:.3f})/{t1 - t0:.3f},0,1)"
        e = f"(1-pow(1-{x},3))" if kind == "out" else f"if(lt({x},0.5),4*pow({x},3),1-pow(-2*{x}+2,3)/2)"
        return f"({v0}+({v1 - v0})*{e})"
    tail = str(parts[-1][3]) if parts else str(cur)
    for (t0, t1, v0, v1, kind) in reversed(parts):
        tail = f"if(lt(t,{t0:.3f}),{v0},if(lt(t,{t1:.3f}),{ease(t0, t1, v0, v1, kind)},{tail}))"
    return tail


def main():
    plan = json.load(open(sys.argv[1])); base = os.path.dirname(os.path.abspath(sys.argv[1]))
    P = lambda f: f if os.path.isabs(f) else os.path.join(base, f)
    src = P(plan["source"]); segs = plan["segments"]; dur = segs[-1]["to"]
    ax, ay = plan.get("zoom_anchor", [W / 2, 600])
    inputs = ["-i", src]; fc = []
    n = len(segs)
    fc.append(f"[0:v]fps={FPS},scale={W}:{H},setsar=1,split={n}" + "".join(f"[s{i}]" for i in range(n)))
    for i, s in enumerate(segs):
        z = s.get("zoom", 1.0) if s.get("layout", "full") != "split" else 1.0
        sx, sy = s.get("anchor", [ax, ay])  # своя точка зума у сегмента (другой план/кадр)
        cw, ch = W / z, H / z; cx, cy = sx * (1 - 1 / z), sy * (1 - 1 / z)
        fc.append(f"[s{i}]trim=start={s['from']:.3f}:end={s['to']:.3f},setpts=PTS-STARTPTS,"
                  f"crop={cw:.1f}:{ch:.1f}:{cx:.1f}:{cy:.1f},scale={W}:{H},setsar=1[z{i}]")
    fc.append("".join(f"[z{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,setpts=PTS-STARTPTS[vz]")
    pe = p_expr(segs)
    fc.append(f"color=c=0x{BG}:s={W}x{H}:r={FPS}:d={dur:.3f}[bg]")
    fc.append(f"[bg][vz]overlay=x=0:y='{OFF}*({pe})':eval=frame:shortest=1[v0]")
    last = "v0"; k = 1
    for s in segs:
        if s.get("layout") == "split" and s.get("panel"):
            f = P(s["panel"])
            if f.lower().endswith((".png", ".jpg")):
                inputs += ["-loop", "1", "-t", f"{s['to'] - s['from']:.3f}", "-i", f]
            else:
                inputs += ["-i", f]
            fc.append(f"[{k}:v]scale={W}:{PH},setsar=1,setpts=PTS-STARTPTS+{s['from']:.3f}/TB[p{k}]")
            fc.append(f"[{last}][p{k}]overlay=x=0:y='-{PH}+{PH}*({pe})':eval=frame:eof_action=pass:"
                      f"enable='between(t,{s['from']:.3f},{s['to']:.3f})'[o{k}]")
            last = f"o{k}"; k += 1
    if plan.get("captions"):
        fonts = os.path.join(HERE, "..", "fonts")
        fc.append(f"[{last}]ass='{P(plan['captions'])}':fontsdir='{fonts}'[vc]"); last = "vc"
    fc.append(f"[{last}]format=yuv420p[vout]")
    # --- звук
    # голос: каждый кусок (разные дубли/микрофоны) приводим к одной громкости, иначе тихий дубль тонет
    # (в одном ролике куски различались на 16 дБ); затем срез гула, компрессия и подъём разборчивости
    VT = plan.get("voice_lufs", -16.0); amix = []
    secs = plan.get("voice_sections") or [[0, dur]]
    voice = ("highpass=f=80,acompressor=threshold=-24dB:ratio=3:attack=5:release=120:makeup=4dB,"
             "equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=3")
    secs = [s if isinstance(s, dict) else {"from": s[0], "to": s[1]} for s in secs]
    for i, sec in enumerate(secs):
        a0, a1 = sec["from"], sec["to"]
        g = VT - lufs_part(src, a0, a1)
        eq = f",highshelf=f=3500:g={sec['treble']}" if sec.get("treble") else ""
        amix.append(f"[0:a]atrim={a0:.3f}:{a1:.3f},asetpts=PTS-STARTPTS,volume={g:.1f}dB{eq},"
                    f"afade=t=in:d=0.02,afade=t=out:st={a1 - a0 - 0.02:.3f}:d=0.02[v{i}]")
    amix.append("".join(f"[v{i}]" for i in range(len(secs))) + f"concat=n={len(secs)}:v=0:a=1,{voice},asplit=2[a0][key]")
    al = ["[a0]"]
    if plan.get("music"):
        m = plan["music"]; inputs += ["-stream_loop", "-1", "-i", P(m["file"])]
        # музыка на gain_db ниже выровненного голоса, убрана из полосы речи и приглушается, когда говорят
        g = VT - lufs(P(m["file"])) + m.get("gain_db", -20)
        amix.append(f"[{k}:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume={g:.1f}dB,"
                    f"equalizer=f=1500:t=q:w=1.5:g=-4,"
                    f"afade=t=in:d=0.3,afade=t=out:st={max(0, dur - 1.2):.3f}:d=1.2[mraw]")
        amix.append("[mraw][key]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=350[am]")
        al.append("[am]"); k += 1
    else:
        amix.append("[key]anullsink")
    for j, sf in enumerate(plan.get("sfx", [])):
        inputs += ["-i", P(sf["file"])]; ms = int(sf["t"] * 1000)
        amix.append(f"[{k}:a]adelay={ms}|{ms},volume={sf.get('gain_db', -12)}dB[sx{j}]"); al.append(f"[sx{j}]"); k += 1
    a = STYLE["audio"]
    amix.append("".join(al) + f"amix=inputs={len(al)}:normalize=0:duration=first,"
                f"loudnorm=I={a['target_lufs']}:TP={a['true_peak_db']}:LRA=7,aresample=48000[aout]")
    graph = ";\n".join(fc + amix)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as tf:
        tf.write(graph); gfile = tf.name
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex_script", gfile, "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k",
           "-t", f"{dur:.3f}", "-movflags", "+faststart", P(plan["output"])]
    subprocess.run(cmd, check=True); os.unlink(gfile)
    print("готово →", P(plan["output"]))


if __name__ == "__main__":
    main()
