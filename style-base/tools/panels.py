#!/usr/bin/env python3
"""Анимированные инфо-панели в стиле базы (бежевая плашка 1080×760 над видео).

    python3 panels.py scene.json out.mp4

scene.json:
{
  "duration": 8.0,                     # длительность сцены, с (время внутри сцены от 0)
  "label": "2026 қорытынды",           # мелкая серая подпись в левом верхнем углу
  "widgets": [ {...}, ... ]            # см. типы ниже; у каждого есть "t" — момент старта
}

Типы виджетов (все времена — секунды от начала сцены):
  heading   {"t":0.2, "parts":[["2026","text"],[" → ","arrow"],["2027","red"]], "y":193, "align":"left|center", "size":96, "underline_t":5.6,
             "parts_t":[0.2, 4.4, 4.4]}       # части могут появляться в разное время
  underline {"t":5.4, "x0":640, "x1":790, "y":170, "color":"accent"}   # растёт от центра
  pills     {"t":1.9, "items":["1-этап","2-этап","3-этап","4-этап"], "y":250, "stagger":0.15}
  ring      {"t":0.0, "count_t":1.2, "count_dur":1.6, "to":100, "x":160, "y":380, "label":"орындалды", "label_t":3.3,
             "plus_t":4.3, "plus_label":"одан да артық"}
  counter   {"t":0.1, "count_t":0.5, "count_dur":1.6, "to":100000, "caption":"адам", "y":160,
             "tag_t":2.1, "tag":["2027 —","PRIME"], "pulse_t":3.6}
  checklist {"items":[["саяхат",0.3],["мал-мүлік",1.7],["жетістіктер",5.2]], "x":40, "y":60}
  cards     {"t":0.1, "center":"2026 → қорытынды", "center_t":1.0, "fill_t":[3.0,3.2,3.4,4.0], "word":"бағыт"}
  cta       {"t":0.0, "title":["тегін","сабақ"], "sub":"орын саны шектеулі", "sub_t":2.4, "dots":10, "filled":8,
             "dots_t":2.6, "button":"тіркелу ↓", "button_t":3.1}
"""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
STYLE = json.load(open(os.path.join(ROOT, "style.json")))
COL = STYLE["colors"]; FPS = STYLE["canvas"]["fps"]
OUT_W = STYLE["canvas"]["width"]; OUT_H = STYLE["layout"]["split"]["panel_height"]
SC = STYLE["layout"]["split"].get("panel_scale", 1.0)
W = round(OUT_W / SC); H = round(OUT_H / SC)  # дизайн-единицы
PAL = {"text": COL["panel_text"], "red": COL["panel_red"], "accent": COL["panel_accent"], "arrow": COL["panel_red"],
       "track": COL["panel_track"], "card": COL["panel_card"], "label": COL["panel_label"], "bg": COL["panel_bg"]}
FH = os.path.join(ROOT, STYLE["fonts"]["panel_heading"]["file"])
FB = os.path.join(ROOT, STYLE["fonts"]["panel_body"]["file"])
_fc = {}


def font(path, size):
    k = (path, size)
    if k not in _fc: _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def clamp(x): return max(0.0, min(1.0, x))
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def ease_io(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def ease_back(x):
    x = clamp(x); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def fade(t, t0, d=0.2): return ease_out((t - t0) / d)


def rgba(hexc, a=1.0):
    h = PAL.get(hexc, hexc).lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(255 * clamp(a)))


def text(layer, xy, s, f, color, a=1.0, anchor="la"):
    if a <= 0: return
    ImageDraw.Draw(layer).text(xy, s, font=f, fill=rgba(color, a), anchor=anchor)


# ---------- виджеты ----------
def w_heading(L, t, w):
    size = w.get("size", 96); f = font(FH, size); y = w.get("y", 110)
    parts = w["parts"]; pts = w.get("parts_t", [w["t"]] * len(parts))
    widths = [ImageDraw.Draw(L).textlength(p[0], font=f) for p in parts]
    x = 52 if w.get("align", "left") == "left" else (W - sum(widths)) / 2
    for (s, c), pt, wd in zip(parts, pts, widths):
        a = fade(t, pt, 0.25)
        if c == "arrow" and a > 0:  # стрелка прорисовывается слева направо
            d = ImageDraw.Draw(L); p = ease_out((t - pt) / 0.35); x0, x1 = x + 12, x + wd - 12
            xe = x0 + (x1 - x0) * p; yc = y + size * 0.05
            d.line([(x0, yc), (xe, yc)], fill=rgba("red"), width=6)
            if p > 0.9: d.polygon([(xe + 4, yc), (xe - 16, yc - 11), (xe - 16, yc + 11)], fill=rgba("red"))
        elif a > 0:
            text(L, (x, y + (1 - a) * 12), s, f, c, a, "lm")
        x += wd
    if w.get("underline_t") is not None:  # подчёркивание последней части, растёт от центра
        p = ease_out((t - w["underline_t"]) / 0.5)
        if p > 0:
            cx = x - widths[-1] / 2; half = widths[-1] / 2 * p; yy = y + size * 0.42
            ImageDraw.Draw(L).rounded_rectangle([cx - half, yy, cx + half, yy + 7], 3, fill=rgba("accent"))


def w_underline(L, t, w):
    p = ease_out((t - w["t"]) / 0.5)
    if p <= 0: return
    cx = (w["x0"] + w["x1"]) / 2; half = (w["x1"] - w["x0"]) / 2 * p
    ImageDraw.Draw(L).rounded_rectangle([cx - half, w["y"], cx + half, w["y"] + 8], 4, fill=rgba(w.get("color", "accent")))


def w_pills(L, t, w):
    f = font(FB, 22); x = w.get("x", 52); y = w.get("y", 304); d = ImageDraw.Draw(L)
    for i, s in enumerate(w["items"]):
        t0 = w["t"] + i * w.get("stagger", 0.15)
        a = fade(t, t0, 0.15); fillp = clamp((t - t0 - 0.25) / 0.15)
        tw = d.textlength(s, font=f); bw = tw + 50
        if a > 0:
            box = [x, y, x + bw, y + 52]
            if fillp > 0: d.rounded_rectangle(box, 26, fill=rgba("text", a * fillp))
            d.rounded_rectangle(box, 26, outline=rgba("text", a), width=3)
            col = (255, 255, 255, int(255 * a * fillp)) if fillp > 0.5 else rgba("text", a)
            d.text((x + bw / 2, y + 27), s, font=f, fill=col, anchor="mm")
        x += bw + 14


def w_ring(L, t, w):
    d = ImageDraw.Draw(L); x, y = w.get("x", 185), w.get("y", 259); r = 124; sw = 22
    a = fade(t, w["t"], 0.2)
    if a <= 0: return
    box = [x - r, y - r, x + r, y + r]
    d.ellipse(box, outline=rgba("track", a), width=sw)
    p = ease_io((t - w["count_t"]) / w["count_dur"]); val = round(w.get("to", 100) * p)
    if p > 0: d.arc(box, -90, -90 + 360 * p * w.get("to", 100) / 100, fill=rgba("red", a), width=sw)
    pt = w.get("plus_t")
    if pt is not None and t >= pt:
        q = ease_out((t - pt) / 0.4)
        d.arc(box, -90, -90 + 60 * q, fill=rgba("accent"), width=sw)
        text(L, (x + r * 0.62, y - r * 0.62), "+", font(FH, 46), "accent", q, "mm")
    text(L, (x, y), f"{val}%", font(FH, 64), "text", a, "mm")
    if w.get("label"):
        text(L, (x + r + 30, y - 20), w["label"], font(FB, 36), "text", fade(t, w["label_t"]), "lm")
    if pt is not None and w.get("plus_label"):
        text(L, (x + r + 30, y + 26), w["plus_label"], font(FB, 24), "accent", fade(t, pt + 0.1), "lm")


def fmt_num(n): return f"{n:,}".replace(",", " ")


def w_counter(L, t, w):
    a = fade(t, w["t"], 0.2)
    if a <= 0: return
    y = w.get("y", 173); p = ease_out((t - w["count_t"]) / w["count_dur"])
    text(L, (W / 2, y), fmt_num(round(w["to"] * p)), font(FH, 104), "text", a, "mm")
    if p > 0: text(L, (W / 2, y + 91), w.get("caption", ""), font(FB, 34), "red", min(a, fade(t, w["count_t"], 0.3)), "mm")
    if w.get("tag"):
        ta = fade(t, w["tag_t"], 0.3)
        if ta > 0:
            pulse = 1.0
            if w.get("pulse_t") is not None and t >= w["pulse_t"]:
                pulse = 1 + 0.25 * math.sin(math.pi * clamp((t - w["pulse_t"]) / 0.35)) + 0.12 * clamp((t - w["pulse_t"]) / 0.35)
            f1 = font(FH, 32); f2 = font(FH, int(30 * pulse)); d = ImageDraw.Draw(L)
            w1 = d.textlength(w["tag"][0] + " ", font=f1); w2 = d.textlength(w["tag"][1], font=f2) + 46 * pulse
            x0 = W / 2 - (w1 + w2) / 2; yy = y + 194
            text(L, (x0, yy), w["tag"][0], f1, "text", ta, "lm")
            bx = x0 + w1; bh = 52 * pulse
            d.rounded_rectangle([bx, yy - bh / 2, bx + w2, yy + bh / 2], bh / 2, fill=rgba("red", ta))
            d.text((bx + w2 / 2, yy), w["tag"][1], font=f2, fill=(255, 255, 255, int(255 * ta)), anchor="mm")


def w_checklist(L, t, w):
    d = ImageDraw.Draw(L); x, y = w.get("x", 52), w.get("y", 126); f = font(FB, 42)
    for i, (s, t0) in enumerate(w["items"]):
        yy = y + i * 118; a = fade(t, t0, 0.2)
        if a <= 0: continue
        d.rounded_rectangle([x, yy, x + 52, yy + 52], 12, outline=rgba("text", a), width=4)
        p = ease_out((t - t0 - 0.2) / 0.25)
        if p > 0:  # галочка штрихом
            pts = [(x + 12, yy + 27), (x + 22, yy + 38), (x + 41, yy + 14)]
            seg1 = min(1, p * 2); seg2 = clamp(p * 2 - 1)
            e1 = (pts[0][0] + (pts[1][0] - pts[0][0]) * seg1, pts[0][1] + (pts[1][1] - pts[0][1]) * seg1)
            d.line([pts[0], e1], fill=rgba("red"), width=6)
            if seg2 > 0:
                e2 = (pts[1][0] + (pts[2][0] - pts[1][0]) * seg2, pts[1][1] + (pts[2][1] - pts[1][1]) * seg2)
                d.line([pts[1], e2], fill=rgba("red"), width=6)
        text(L, (x + 76, yy + 26), s, f, "text", a, "lm")
        u = ease_out((t - t0 - 0.35) / 0.35)
        if u > 0:
            tw = d.textlength(s, font=f)
            d.rectangle([x + 76, yy + 62, x + 76 + tw * u, yy + 67], fill=rgba("red"))


def w_cards(L, t, w):
    d = ImageDraw.Draw(L); a = fade(t, w["t"], 0.25)
    if a <= 0: return
    gx, gy, cw, ch, gap = 52, 84, 289, 153, 15
    for i in range(4):
        cx = gx + (i % 2) * (cw + gap); cy = gy + (i // 2) * (ch + gap)
        ft = w["fill_t"][i] if i < len(w["fill_t"]) else 1e9; fp = fade(t, ft, 0.2)
        box = [cx, cy, cx + cw, cy + ch]
        if fp > 0: d.rounded_rectangle(box, 16, fill=rgba("card", fp))
        d.rounded_rectangle(box, 16, outline=rgba("card", a * (1 - fp) + fp * 0), width=3)
        if fp > 0:
            text(L, (cx + 24, cy + 50), f"{i + 1:02d}", font(FH, 58), "red", fp, "lm")
            text(L, (cx + 24, cy + 110), w.get("word", ""), font(FB, 28), "text", fp, "lm")
    if w.get("center"):
        first_fill = min(w["fill_t"]) if w["fill_t"] else 1e9
        ca = fade(t, w["center_t"], 0.25) * (1 - fade(t, first_fill - 0.15, 0.15))
        text(L, (gx + cw + gap / 2, gy + ch + gap / 2), w["center"], font(FB, 34), "text", ca, "mm")


def w_cta(L, t, w):
    d = ImageDraw.Draw(L); a = fade(t, w["t"], 0.3)
    text(L, (W / 2, 96), w["title"][0], font(FH, 92), "text", a, "mm")
    text(L, (W / 2, 185), w["title"][1], font(FH, 100), "red", a, "mm")
    if w.get("sub"):
        text(L, (W / 2, 264), w["sub"], font(FB, 26), "red", fade(t, w["sub_t"]), "mm")
    n = w.get("dots", 10); r = 9; gap = 28; x0 = W / 2 - (n - 1) * gap / 2
    da = fade(t, w.get("dots_t", 0))
    for i in range(n):
        filled = i < w.get("filled", 8) and t >= w.get("dots_t", 0) + i * 0.08
        cx = x0 + i * gap
        if da > 0:
            if filled: d.ellipse([cx - r, 296 - r, cx + r, 296 + r], fill=rgba("red", da))
            else: d.ellipse([cx - r, 296 - r, cx + r, 296 + r], outline=rgba("red", da), width=3)
    if w.get("button"):
        s = ease_back((t - w["button_t"]) / 0.25) if t >= w["button_t"] else 0
        if s > 0:
            f = font(FB, int(34 * s)); bw, bh = 250 * s, 70 * s
            d.rounded_rectangle([W / 2 - bw / 2, 385 - bh / 2, W / 2 + bw / 2, 385 + bh / 2], bh / 2, fill=rgba("text"))
            d.text((W / 2, 385), w["button"], font=f, fill=(255, 255, 255, 255), anchor="mm")


WIDGETS = {"heading": w_heading, "underline": w_underline, "pills": w_pills, "ring": w_ring, "counter": w_counter,
           "checklist": w_checklist, "cards": w_cards, "cta": w_cta}


def render_frame(scene, t):
    im = Image.new("RGBA", (W, H), rgba("bg"))
    if scene.get("label"):
        text(im, (44, 44), scene["label"], font(FB, 18), "label", 1.0, "lm")
    for w in scene["widgets"]:
        L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        WIDGETS[w["type"]](L, t, w)
        im.alpha_composite(L)
    return im.convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS)


def main():
    scene = json.load(open(sys.argv[1])); out = sys.argv[2]
    n = int(round(scene["duration"] * FPS))
    with tempfile.TemporaryDirectory() as td:
        for i in range(n):
            render_frame(scene, i / FPS).save(os.path.join(td, f"{i:05d}.png"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(td, "%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", out], check=True)
    print(f"{n} кадров → {out}")


if __name__ == "__main__":
    main()
