#!/usr/bin/env python3
"""Транскрибация с таймкодами слов (faster-whisper).

    python3 transcribe.py input.mp4 words.json [--lang kk] [--prompt "термины, имена"]

Результат: {"words": [{"w": "слово", "s": 1.23, "e": 1.56}, ...]}
Совет: в --prompt перечислите имена, бренды и числа, как они должны писаться
(например «PRIME, Азамат Скаков, 2026»), — это сильно улучшает текст.
"""
import argparse, json, subprocess, tempfile, os
from faster_whisper import WhisperModel

ap = argparse.ArgumentParser()
ap.add_argument("input"); ap.add_argument("output")
ap.add_argument("--lang", default=None, help="kk, ru, en ... (по умолчанию автоопределение)")
ap.add_argument("--model", default="large-v3-turbo")
ap.add_argument("--prompt", default=None)
a = ap.parse_args()

with tempfile.TemporaryDirectory() as td:
    wav = os.path.join(td, "a.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-ac", "1", "-ar", "16000", wav], check=True)
    m = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, info = m.transcribe(wav, language=a.lang, word_timestamps=True, beam_size=5,
                              condition_on_previous_text=False, initial_prompt=a.prompt)
    words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)}
             for s in segs for w in s.words if w.word.strip()]

json.dump({"language": info.language, "words": words}, open(a.output, "w"), ensure_ascii=False, indent=1)
print(f"{len(words)} слов, язык {info.language} → {a.output}")
