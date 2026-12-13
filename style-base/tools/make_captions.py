#!/usr/bin/env python3
"""Субтитры в стиле базы → .ass (libass / ffmpeg).

Два режима входа:
  1) words.json из transcribe.py — блоки и акценты расставляются автоматически;
  2) captions.json (ручная разметка, как reference/timeline.json → blocks):
     [{"pos": "right|top|top_center|...", ("x","y","align": поправка позиции), "words": [["слово", t_появления, (t_голоса), "acc big"], ...]}, ...]

    python3 make_captions.py words.json out.ass [--plan plan.json] [--lead 0.0]
    python3 make_captions.py captions.json out.ass --manual

plan.json (необязательно) — тот же файл, что для render.py: по его сегментам
выбирается позиция блока (split → справа у груди, full → сверху по центру).
"""
import argparse, json, re, os

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE = json.load(open(os.path.join(HERE, "..", "style.json")))
C = STYLE["captions"]; COL = STYLE["colors"]


def ass_color(hex_rgb, alpha=0):
    h = hex_rgb.lstrip("#"); r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ts(t):
    t = max(0.0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


NUM = re.compile(r"^[\d\s.,:%+\-–]+$")


def auto_blocks(words, lead):
    """Режем речь на блоки: конец предложения/запятая или лимит слов/символов/строк."""
    blocks, cur = [], []
    lo, hi = C["words_per_block"]
    for i, w in enumerate(words):
        txt = w["w"]
        flags = "acc" if NUM.match(txt.replace("%", "")) else ""
        cur.append([txt, round(w["s"] - lead, 2), w["s"], flags])
        nxt_gap = (words[i + 1]["s"] - w["e"]) if i + 1 < len(words) else 9
        chars = sum(len(x[0]) + 1 for x in cur)
        end_sent = txt[-1:] in ".!?"
        comma = txt[-1:] in ",;:—"
        if (end_sent and len(cur) >= 2) or (comma and len(cur) >= lo) or len(cur) >= hi \
                or chars > C["max_chars_per_line"] * C["max_lines"] - 6 or nxt_gap > 0.7:
            blocks.append({"words": cur, "clear": w["e"] + min(0.25, max(0.0, nxt_gap - 0.05))}); cur = []
    if cur:
        blocks.append({"words": cur, "clear": words[-1]["e"] + 0.4})
    # ограничиваем акценты: не больше 2 на блок
    for b in blocks:
        n = 0
        for wd in b["words"]:
            if "acc" in wd[3]:
                n += 1
                if n > 2: wd[3] = wd[3].replace("acc", "")
    return blocks


def wrap(words, maxc):
    """Перенос по строкам.
    Ручной: флаг "br" у слова = после него новая строка.
    Авто (как в референсе): короткие фразовые строки ~1–2 слова, число строк = ceil(символы/16)
    (макс. max_lines), слова распределяются так, чтобы самая длинная строка была минимальной;
    при равенстве — длиннее нижние строки («пирамида»)."""
    flags = [(w[3] if len(w) > 3 else "") for w in words]
    if any("br" in f for f in flags):
        lines, cur = [], []
        for i, f in enumerate(flags):
            cur.append(i)
            if "br" in f.split(): lines.append(cur); cur = []
        if cur: lines.append(cur)
        return lines
    n = len(words); L = [len(w[0]) for w in words]
    total = sum(L) + n - 1
    k = max(1, min(C["max_lines"], n, -(-total // C["soft_chars_per_line"])))
    import itertools
    best = None
    for cuts in itertools.combinations(range(1, n), k - 1):
        b = (0,) + cuts + (n,)
        lens = [sum(L[b[j]:b[j + 1]]) + (b[j + 1] - b[j] - 1) for j in range(k)]
        if max(lens) > maxc + 6: continue
        score = (max(lens), -sum(j * lens[j] for j in range(k)))
        if best is None or score < best[0]: best = (score, b)
    if best is None:
        b = tuple(round(j * n / k) for j in range(k + 1))
    else:
        b = best[1]
    return [list(range(b[j], b[j + 1])) for j in range(k)]


def layout_at(plan, t):
    if not plan: return "split"
    for s in plan["segments"]:
        if s["from"] <= t < s["to"]:
            return s.get("layout", "split")
    return plan["segments"][-1].get("layout", "split")


POS = {"right": "split_right", "split": "split_right", "split_right": "split_right",
       "top": "full_top", "full_top": "full_top", "full_right": "full_right"}


def block_events(b, pos_key):
    p = dict(C["positions"][pos_key])
    p.update({k: b[k] for k in ("x", "y", "align") if k in b})  # ручная поправка блока: не закрывать лицо
    an = {"right": 9, "left": 7}.get(p["align"], 8)
    ps = p.get("scale", 1.0)  # у правого края текст крупнее, чем сверху по центру
    words = b["words"]; t0 = words[0][1]; t1 = b["clear"]
    rv = C["reveal"]; dur = rv["duration_ms"]; fb = rv["from_blur"]
    out_ms = STYLE["captions"]["block_out"]["duration_ms"]
    lines = wrap(words, C["max_chars_per_line"])
    sh = C["shadow"]; sh_alpha = int(255 * (1 - sh["opacity"]))

    def text(for_shadow, idxs):
        parts = []
        if True:
            for k, i in enumerate(idxs):
                w = words[i]; flags = w[3] if len(w) > 3 else ""
                st = int(round((w[1] - t0) * 1000))
                col = COL["caption_accent"] if "acc" in flags else COL["caption_text"]
                tag = ""
                if not for_shadow:
                    tag += f"\\1c{ass_color(col)}"
                s = int(round(ps * (C["big_scale"] if "big" in flags else 1.0) * 100))
                tag += f"\\fscx{s}\\fscy{s}"
                if for_shadow:
                    tag += f"\\alpha&HFF&\\t({st},{st + dur},\\alpha&H{sh_alpha:02X}&)"
                else:
                    tag += f"\\alpha&HFF&\\blur{fb}\\t({st},{st + dur},\\alpha&H00&\\blur0)"
                sep = " " if k < len(idxs) - 1 else ""
                parts.append("{" + tag + "}" + w[0].replace("{", "(").replace("}", ")") + sep)
        return "".join(parts)

    # каждая строка — отдельное событие с точным шагом line_height (в ASS межстрочный
    # интервал не задаётся, а у шрифта он больше, чем в референсе)
    x, y = p["x"], p["y"]; ev = []
    for idxs in lines:
        big = any("big" in (words[i][3] if len(words[i]) > 3 else "") for i in idxs)
        lh = C["line_height"] * (C["big_scale"] if big else 1.0)  # шаг строк не зависит от scale позиции
        yy = round(y)
        lay_sh = f"{{\\an{an}\\pos({x},{yy + sh['offset_y']})\\blur{sh['blur']}\\1c{ass_color(COL['caption_shadow'])}\\fad(0,{out_ms})}}"
        lay_tx = f"{{\\an{an}\\pos({x},{yy})\\fad(0,{out_ms})}}"
        ev.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},Cap,,0,0,0,,{lay_sh}{text(True, idxs)}")
        ev.append(f"Dialogue: 1,{ts(t0)},{ts(t1)},Cap,,0,0,0,,{lay_tx}{text(False, idxs)}")
        y += lh
    return ev


def header():
    f = STYLE["fonts"]["caption"]
    W, H = STYLE["canvas"]["width"], STYLE["canvas"]["height"]
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{f['family']},{C['font_size']},{ass_color(COL['caption_text'])},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,9,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--manual", action="store_true", help="вход — ручная разметка блоков")
    ap.add_argument("--plan", help="plan.json для выбора позиции по раскладке")
    ap.add_argument("--lead", type=float, default=C["reveal"]["lead_ms"] / 1000,
                    help="на сколько секунд показывать слово раньше голоса (по умолчанию 0)")
    a = ap.parse_args()
    data = json.load(open(a.input))
    plan = json.load(open(a.plan)) if a.plan else None
    if a.manual:
        blocks = data["blocks"] if isinstance(data, dict) else data
        for b in blocks:
            for w in b["words"]:
                while len(w) < 4: w.append("" if len(w) == 3 else w[1])
            if "clear" not in b:
                b["clear"] = b["words"][-1][1] + 0.8
    else:
        blocks = auto_blocks(data["words"], a.lead)
    for b, nb in zip(blocks, blocks[1:]):  # блоки не перекрываются
        b["clear"] = min(b["clear"], nb["words"][0][1])
    lines = [header()]
    for b in blocks:
        if "pos" in b:
            key = POS.get(b["pos"], "split_right")
            if b.get("layout") == "full" and key == "split_right": key = "full_right"
        else:
            lay = layout_at(plan, (b["words"][0][1] + b["clear"]) / 2)  # по середине блока
            key = "split_right" if lay == "split" else "full_top"
        lines += block_events(b, key)
    open(a.output, "w").write("\n".join(lines) + "\n")
    print(f"{len(blocks)} блоков → {a.output}")


if __name__ == "__main__":
    main()
