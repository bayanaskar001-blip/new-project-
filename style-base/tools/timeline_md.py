#!/usr/bin/env python3
"""reference/timeline.json → reference/TIMELINE.md (таблица «слово → что происходит на экране»)."""
import json, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reference")
d = json.load(open(os.path.join(R, "timeline.json")))
POS = {"right": "справа у груди", "top": "сверху по центру"}
ev = []  # (t, текст) события панели/раскладки
for p in d["panel_scenes"]:
    for t, what, word in p["events"]:
        ev.append((t, f"панель {p['id']}: {what}"))
    if p.get("transition_in"): ev.append((p["from"], f"переход панели {p['id']}: {p['transition_in']}"))
for s in d["layout_segments"]:
    if s["layout"] == "transition":
        ev.append((s["from"], f"переход {s['type']} ({s['from']:.2f}–{s['to']:.2f})" + (f" — {s['note']}" if s.get("note") else "")))
    elif s["layout"] == "full" and s.get("zoom", 1) != 1.0:
        ev.append((s["from"], f"punch-in ×{s['zoom']:.2f} (жёсткая склейка)" + (f" — {s['note']}" if s.get("note") else "")))
for t, what in d["audio"]["sfx"]: ev.append((t, f"SFX: {what}"))
ev.sort()
out = ["# Таймлайн референса: слово → анимация", "",
       "Колонки: **экран** — когда слово появилось в кадре (замер по кадрам, ±33 мс); **голос** — когда слово "
       "произнесено (Whisper; у чисел точность хуже); **Δ** = экран − голос: минус — слово показано раньше, чем произнесено. "
       "**Жирным** — акцентный цвет #E8A43C, ⬆ — слово увеличено. «/» — перенос строки.", "",
       "Что происходит параллельно в кадре (панель, зум, переходы, SFX), привязано к ближайшему слову.", ""]
used = set()
for b in d["blocks"]:
    lay = "сплит (панель сверху)" if b["layout"] == "split" else f"полный кадр, зум ×{b['zoom']}"
    first = b["words"][0][1]
    out += [f"## Блок {b['id']} · {first:.2f}–{b['clear']:.2f} с · {lay} · {POS[b['pos']]}", "",
            "| слово | экран, с | голос, с | Δ, с | одновременно в кадре |", "|---|---|---|---|---|"]
    ws = b["words"]
    for i, w in enumerate(ws):
        txt, cap, voice = w[0], w[1], w[2]; fl = w[3] if len(w) > 3 else ""
        nxt = ws[i + 1][1] if i + 1 < len(ws) else b["clear"]
        lo = cap - 0.25 if i == 0 else cap
        hits = [f"{t:.2f}: {e}" for (t, e) in ev if lo <= t < nxt and (t, e) not in used]
        for h in ev:
            if lo <= h[0] < nxt: used.add(h)
        show = f"**{txt}**" if "acc" in fl else txt
        if "big" in fl: show += " ⬆"
        if "br" in fl: show += " /"
        out.append(f"| {show} | {cap:.2f} | {voice:.2f} | {cap - voice:+.2f} | {'<br>'.join(hits)} |".replace("+0.00", "0.00").replace("-0.00", "0.00"))
    out.append(f"\nБлок гаснет (fade 130 мс) на {b['clear']:.2f} с.")
    if b.get("uncaptioned_speech"): out.append(f"\n> Не в субтитрах: {b['uncaptioned_speech']}")
    out.append("")
rest = [f"- {t:.2f}: {e}" for (t, e) in ev if (t, e) not in used]
if rest: out += ["## События между блоками", ""] + rest + [""]
open(os.path.join(R, "TIMELINE.md"), "w").write("\n".join(out))
print("ok", len(out))
