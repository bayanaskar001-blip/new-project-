import json, re
R = "/tmp/claude-0/s/282434498306/scratchpad"
SPEED = 1.12; LEAD = 0.15
def T(t): return LEAD + t / SPEED
def ts(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"
words = json.load(open(f"{R}/words.json"))

head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,0,0,1,6,2,2,70,70,560,1
Style: Meme,DejaVu Sans,72,&H00FFFFFF,&H00FFFFFF,&H001010C8,&H001010C8,1,0,0,0,100,100,1,0,3,14,0,8,60,60,250,1
Style: Meme2,DejaVu Sans,54,&H00000000,&H00000000,&H0000D7FF,&H0000D7FF,1,0,0,0,100,100,0,0,3,10,0,8,60,60,400,1
Style: Label,DejaVu Sans,40,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,0,0,3,8,0,5,20,20,20,1
Style: Title,DejaVu Serif,150,&H001414D8,&H001414D8,&H00000000,&H64000000,1,0,0,0,100,100,6,0,1,6,6,5,20,20,20,1
Style: Big,DejaVu Serif,130,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,4,0,1,6,4,5,20,20,20,1
Style: Gold,DejaVu Serif,92,&H0037AFD4,&H0037AFD4,&H00000000,&H64000000,1,0,0,0,100,100,3,0,1,6,4,8,40,40,230,1
Style: Tag,DejaVu Sans,30,&H50FFFFFF,&H50FFFFFF,&H80000000,&H80000000,1,0,0,0,100,100,2,0,1,2,0,7,40,40,60,1
Style: Board,DejaVu Sans,40,&H00111111,&H00111111,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,0,0,1,0,0,5,20,20,20,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = []
def add(a, b, style, text, layer=1):
    ev.append(f"Dialogue: {layer},{ts(a)},{ts(b)},{style},,0,0,0,,{text}")

# ---- word-synced subtitles: chunks of up to 3 words, break on punctuation
chunks, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) >= 3 or re.search(r"[.,:]$", w["text"]):
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
for ci, ch in enumerate(chunks):
    c_end = T(chunks[ci + 1][0]["start"]) if ci + 1 < len(chunks) else T(ch[-1]["end"]) + 0.3
    c_end = min(c_end, T(ch[-1]["end"]) + 0.45)
    for wi, w in enumerate(ch):
        a = T(w["start"]) if wi else T(ch[0]["start"])
        b = T(ch[wi + 1]["start"]) if wi + 1 < len(ch) else c_end
        txt = " ".join(("{\\c&H00D7FF&}" + x["text"].lower() + "{\\c&HFFFFFF&}") if j == wi else x["text"].lower() for j, x in enumerate(ch))
        pop = "{\\fscx112\\fscy112\\t(0,90,\\fscx100\\fscy100)}" if wi == 0 else ""
        add(a, b, "Sub", pop + txt, 5)

POP = "{\\fscx135\\fscy135\\t(0,140,\\fscx100\\fscy100)}"
LB = lambda x, y: "{\\pos(%d,%d)\\fscx130\\fscy130\\t(0,120,\\fscx100\\fscy100)}" % (x, y)
# ---- hook / title
add(0.00, 3.30, "Meme", POP + "КАК МБАППЕ ЗАХВАТИЛ\\NРЕАЛ МАДРИД")
add(0.45, 3.30, "Title", "{\\pos(540,1000)\\fscx220\\fscy220\\alpha&HFF&\\t(0,180,\\fscx100\\fscy100\\alpha&H00&)}ДИКТАТОР")
add(0.90, 3.30, "Label", "{\\pos(540,1115)\\fad(150,0)}документальный фильм (почти)")
# ---- s2
add(3.50, 9.15, "Meme", POP + "ДЕНЬ 1")
add(5.10, 9.15, "Meme2", POP + "милый парень. пока что")
# ---- s3
add(9.30, 13.10, "Meme", POP + "ДЕНЬ 7")
add(11.0, 13.10, "Meme2", POP + "шкафчиков занято: 25 из 25")
# ---- s4 Vinicius
add(13.25, 18.80, "Meme", POP + "УКАЗ №1")
add(14.6, 18.80, "Meme2", POP + "все мячи → Килиану")
add(15.0, 18.80, "Label", LB(260, 1060) + "Винисиус\\N(бывший нападающий)")
# ---- s5 Bellingham & Rodrygo
add(18.95, 24.25, "Meme", POP + "ПРАВИЛА КЛУБА")
add(19.4, 24.25, "Meme2", POP + "1. голы празднует только Килиан\\N2. Родриго бегает молча")
add(19.6, 24.25, "Label", LB(215, 1010) + "Беллингем")
add(21.2, 24.25, "Label", LB(865, 1010) + "Родриго")
# ---- s6 coach
add(24.40, 28.25, "Meme", POP + "ТАКТИКА 2026")
add(25.9, 28.25, "Meme2", POP + "1 - 1 - КИЛИАН")
add(24.8, 28.25, "Label", LB(230, 960) + "тренер (стажёр)")
# ---- s7 president
add(28.40, 32.25, "Meme", POP + "ПРОШЕНИЕ №4381")
add(29.0, 32.25, "Meme2", POP + "купить ручки для офиса\\Nстатус: НА РАССМОТРЕНИИ")
add(28.6, 32.25, "Label", LB(290, 760) + "Флорентино Перес")
# ---- s8 balcony
add(32.45, 36.40, "Gold", "{\\fscx160\\fscy160\\alpha&HFF&\\t(0,200,\\fscx100\\fscy100\\alpha&H00&)}ВЕРХОВНЫЙ\\NГАЛАКТИКОС")
# ---- day 47
add(36.55, 38.80, "Big", "{\\pos(540,820)\\fad(80,0)}ДЕНЬ 47")
add(37.0, 38.80, "Label", "{\\pos(540,960)\\fad(120,0)}всё шло по плану")
# ---- new finale: sold for pens
add(38.90, 41.30, "Meme", POP + "СДЕЛКА ГОДА")
add(39.20, 41.30, "Label", LB(280, 1240) + "Флорентино Перес")
add(41.36, 42.93, "Meme", POP + "ТРАНСФЕР ЗАКРЫТ")
add(41.50, 42.93, "Meme2", POP + "Мбаппе → коробка ручек")
add(43.00, 45.10, "Meme", "{\\pos(540,330)\\fscx170\\fscy170\\t(0,160,\\fscx100\\fscy100)}ПРОДАН ЗА РУЧКИ.")
add(43.45, 45.10, "Meme", "{\\pos(540,470)\\fscx170\\fscy170\\t(0,160,\\fscx100\\fscy100)}РЕЖИМ ПАЛ.")
add(43.90, 45.10, "Meme2", "{\\pos(540,1480)\\fad(150,0)}подпишись, пока Флорентино\\Nне продал и тебя")
# ---- persistent parody tag
add(0, 45.1, "Tag", "ПАРОДИЯ • AI", 9)

open(f"{R}/build/subs.ass", "w").write(head + "\n".join(ev) + "\n")
print(len(ev), "events")
