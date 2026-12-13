import subprocess, math, sys, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

S = '/tmp/claude-0/s/822062621290/scratchpad'
OUT = S + ('/style1t/t' if len(__import__('sys').argv)>1 else '/style1')
SRC = '/root/.claude/uploads/03fa7c45-ac5c-5a5c-86b3-196acabdde48/bfe08bd4-copy_B8CE0DB4-680D-42F6-9357-EC7A63CD04CA.mov'
FD = '/home/user/new-project-/style_base/fonts/'
W, H, FPS, SR = 1080, 1920, 25, 48000
TEST = sys.argv[1:]  # list of global times to dump as png (test mode)

NAVY, NAVY2, BLUE, BRIGHT, LIGHTB = (27, 34, 95), (23, 31, 105), (42, 58, 154), (48, 81, 235), (142, 160, 240)
FLASH = [0.5, 1.0, 0.7, 0.5, 0.33, 0.17, 0.05]
CARD_T = 1.92

# ---------------- content ----------------
NAME, ROLE = 'ҚАРЛЫҒАШ НҰРАДЕНҚЫЗЫ', '«RAI TOUR» НЕГІЗІН ҚАЛАУШЫ'
W_ = lambda *a: list(a)
SHOTS = [  # (src_a, src_b, keyword, words[(text,start)])
 [(0.40, 1.71, 'ҚАРЛЫҒАШ', [("Мен",0.40),("Қарлығаш",0.56),("Нұраденқызы.",0.92)]),
  (1.71, 3.61, 'САЯХАТ', [("Саяхаттауды",1.76),("жақсы",2.78),("көремін,",3.02)]),
  (3.61, 5.58, 'ІЗДЕНІС', [("үнемі",3.68),("ізденісте",4.14),("жүретін",4.58),("әйелмін",5.1)]),
  (5.58, 7.70, 'RAI TOUR', [("және",5.58),("«Rai Tour»",6.04),("негізін",6.58),("қалаушысымын.",7.02)])],
 [(8.15, 11.26, 'ӘЛЕМ', [("Мақсатым –",8.2),("адамдарға",8.96),("әлемді",9.86),("танытып,",10.52)]),
  (11.26, 13.96, 'ҚАУІПСІЗ', [("сапалы",11.28),("және",11.72),("қауіпсіз",12.1),("демалуға",12.6),("көмектесіп,",13.16)]),
  (13.96, 16.40, 'ДАМУ', [("және",13.96),("өзімнің",14.38),("жеке",14.96),("дамуымды",15.2),("көрсету.",15.78)])],
 [(17.18, 21.34, 'АРМАН', [("Менің",17.25),("құндылықтарым –",17.56),("арман-",18.3),("мақсаттарымның",18.92),("барлығын",19.82),("орындау",20.46),("үшін",21.0)]),
  (21.34, 23.84, 'ЛӘЗЗАТ', [("білім",21.34),("алып,",21.68),("өмірдің",22.12),("ләззатын",22.9),("сезіну",23.34)]),
  (23.84, 26.66, 'ТӘУЕЛСІЗДІК', [("және",23.84),("қаржылай",24.5),("тәуелсіздікке",25.54),("жету.",26.34)])],
 [(27.36, 31.43, 'ТӘЖІРИБЕ', [("Менің",27.4),("блогым –",27.76),("туризм",28.18),("саласында",28.76),("өзімнің",29.32),("тәжірибеммен",30.32),("бөлісу,",30.98)]),
  (31.43, 33.22, 'ПАЙДАЛЫ', [("пайдалы",31.52),("ақпараттарды",32.12),("беру",32.92)]),
  (33.22, 37.62, 'БЮДЖЕТ', [("және",33.22),("туристердің",33.82),("қалауы",34.6),("бойынша",35.3),("бюджетіне",35.7),("сай",36.38),("тур",36.7),("ұсыну.",36.98)])],
]
QUESTIONS = ["Мен кіммін?", "Менің мақсаттарым?", "Менің құндылықтарым қандай?", "Менің блогым кімге арналған?"]
CARD_KIND = ['paper', 'collage', 'paper', 'collage']
END_T = 4.1
END = dict(label='RAI TOUR  ·  САЯХАТ БЛОГЫ', t1='ӘЛЕМДІ', t2='БІРГЕ ТАНИМЫЗ',
           guest='Қарлығаш Нұраденқызы — «Rai Tour» негізін қалаушы', cta='▶  Жазылыңыз — жаңа турлар алда')

# ---------------- helpers ----------------
def ease(x): x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3
def font(name, size): return ImageFont.truetype(FD + name, int(size))

def text_rgba(text, fname, size, color, sx=1.0, tracking=0.0):
    f = font(fname, size)
    asc, desc = f.getmetrics()
    if tracking:
        w = int(sum(f.getlength(c) for c in text) + tracking * size * (len(text) - 1)) + 4
    else:
        w = int(f.getlength(text)) + 4
    im = Image.new('L', (w, asc + desc + 4), 0); d = ImageDraw.Draw(im)
    if tracking:
        x = 0
        for c in text: d.text((x, 0), c, font=f, fill=255); x += f.getlength(c) + tracking * size
    else:
        d.text((0, 0), text, font=f, fill=255)
    if sx != 1.0: im = im.resize((int(im.width * sx), im.height), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    rgba = np.zeros(a.shape + (4,), np.float32); rgba[..., :3] = np.array(color, np.float32) / 255; rgba[..., 3] = a
    return rgba, asc  # asc = baseline offset from top

def blit(dst, src, x, y, alpha=1.0):
    if alpha <= 0.001: return
    x, y = int(round(x)), int(round(y)); h, w = src.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4] * alpha
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a

def scaled(rgba, s):
    if abs(s - 1) < 1e-3: return rgba
    h, w = rgba.shape[:2]
    return cv2.resize(rgba, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_LINEAR)

def read_frames(a, n):
    p = subprocess.run(f'ffmpeg -v error -ss {a:.3f} -i "{SRC}" -frames:v {n} -vf fps={FPS} -f rawvideo -pix_fmt rgb24 -',
                       shell=True, capture_output=True, check=True)
    arr = np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)
    if len(arr) < n: arr = np.concatenate([arr, np.repeat(arr[-1:], n - len(arr), 0)])
    return arr[:n]

# grade
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
r2 = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
VIGN = (1 - 0.22 * np.clip(r2 - 0.25, 0, None))[..., None]
rng = np.random.default_rng(7)
GRAIN = [rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
def grain(i, amt): g = cv2.resize(GRAIN[i % 6], (W, H), interpolation=cv2.INTER_LINEAR); return g[..., None] * amt

def grade(rgb, i):
    g = rgb.astype(np.float32) / 255
    g = g * np.array([1.035, 1.0, 0.93], np.float32)            # warm
    g = 0.5 + (g - 0.5) * 1.06                                  # soft contrast
    g = 0.035 + g * 0.95                                        # lifted blacks
    g = g * VIGN + grain(i, 0.012)
    return np.clip(g, 0, 1)

def crop_zoom(rgb, z):
    if z == 1.0: return rgb
    cw, ch = int(W / z), int(H / z); x0 = (W - cw) // 2; y0 = 110
    return cv2.resize(rgb[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_CUBIC)

# segmentation
import mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions
SEG = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=BaseOptions(model_asset_path=S + '/models/selfie_multiclass.tflite'), output_confidence_masks=True))
def person_mask(rgb_u8):
    r = SEG.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb_u8)))
    bg = np.array(r.confidence_masks[0].numpy_view()).squeeze()
    m = np.clip((1 - bg - 0.35) / 0.3, 0, 1).astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), 2.5)

# ---------------- static assets ----------------
def paper_tex(base, seed, amount=7):
    r = np.random.default_rng(seed)
    low = cv2.resize(r.normal(0, 1, (8, 5)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    fine = r.normal(0, 1, (H, W)).astype(np.float32)
    g = np.array(base, np.float32)[None, None] / 255 + (low * amount / 255 + fine * 3 / 255)[..., None]
    v = (1 - 0.13 * np.clip(r2 - 0.2, 0, None))[..., None]
    return np.clip(g * v, 0, 1)
PAPER = paper_tex((213, 209, 199), 1, 4)
COLD = paper_tex((206, 215, 232), 2, 5)

def grab(t, z=1.0):
    fr = read_frames(t, 1)[0]
    return crop_zoom(fr, z)

def polaroid(t):
    fr = grab(t)
    ph = fr[440:1200, 200:880]                                  # 680x760
    g = cv2.cvtColor(ph, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    g = np.clip(0.5 + (g - 0.5) * 1.25 - 0.03, 0, 1)
    g = cv2.resize(g, (520, 581))
    b = 16
    card = np.ones((581 + 2 * b, 520 + 2 * b, 4), np.float32); card[..., :3] = 0.97
    card[b:-b, b:-b, :3] = g[..., None]
    # rotate 2deg with alpha, add shadow
    pad = 60
    big = np.zeros((card.shape[0] + 2 * pad, card.shape[1] + 2 * pad, 4), np.float32)
    big[pad:-pad, pad:-pad] = card
    M = cv2.getRotationMatrix2D((big.shape[1] / 2, big.shape[0] / 2), -2, 1)
    big = cv2.warpAffine(big, M, (big.shape[1], big.shape[0]), flags=cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(big[..., 3], (0, 0), 12) * 0.35
    sh = np.roll(np.roll(sh, 10, 0), 6, 1)
    out = np.zeros_like(big); out[..., 3] = np.clip(sh + big[..., 3] * (1 - sh), 0, 1)
    a = big[..., 3:4]
    out[..., :3] = np.where(out[..., 3:4] > 0, (big[..., :3] * a) / np.maximum(out[..., 3:4], 1e-4), 0)
    return out

def sticker(t, size=600):
    fr = grab(t)
    m = person_mask(fr)
    x0, y0, x1, y1 = 140, 380, 940, 1180                        # head & shoulders
    rgb = fr[y0:y1, x0:x1].astype(np.float32) / 255; m = m[y0:y1, x0:x1]
    hh, ww = m.shape
    yy_, xx_ = np.mgrid[0:hh, 0:ww]
    circ = (((xx_ - ww / 2) / (ww * 0.48)) ** 2 + ((yy_ - hh * 0.42) / (hh * 0.56)) ** 2 <= 1).astype(np.float32)
    m = m * circ
    m = cv2.GaussianBlur(m, (0, 0), 1.2)
    s = size / ww
    rgb = cv2.resize(rgb, (size, int(hh * s))); m = cv2.resize(m, (size, int(hh * s)))
    pad = 40
    M = np.zeros((m.shape[0] + 2 * pad, m.shape[1] + 2 * pad), np.float32); M[pad:-pad, pad:-pad] = m
    C = np.zeros(M.shape + (3,), np.float32); C[pad:-pad, pad:-pad] = rgb
    border = cv2.dilate((M > 0.5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))).astype(np.float32)
    border = cv2.GaussianBlur(border, (0, 0), 1)
    shadow = np.roll(cv2.GaussianBlur(border, (0, 0), 10), 8, 0) * 0.3
    out = np.zeros(M.shape + (4,), np.float32)
    col = np.ones_like(C) * (1 - M[..., None]) + C * M[..., None]            # white border + photo
    a_obj = np.clip(border, 0, 1)
    out[..., 3] = np.clip(shadow * (1 - a_obj) + a_obj, 0, 1)
    out[..., :3] = np.where(out[..., 3:4] > 0, (col * a_obj[..., None]) / np.maximum(out[..., 3:4], 1e-4), 0)
    return out

def fit_lines(text, fname, sx, maxw, size0, maxlines=3):
    words = text.upper().split()
    size = size0
    while True:
        f = font(fname, size); lines, cur = [], ''
        for w in words:
            tt = (cur + ' ' + w).strip()
            if f.getlength(tt) * sx <= maxw or not cur: cur = tt
            else: lines.append(cur); cur = w
        lines.append(cur)
        if max(f.getlength(l) * sx for l in lines) <= maxw and len(lines) <= maxlines: return lines, size
        size -= 2

# ---------------- cards ----------------
def make_paper_card(q):
    photo = polaroid(3.0 if q == 0 else 22.4)
    name, _ = text_rgba('Қарлығаш Нұраденқызы', 'EBGaramond-500.ttf', 46, BLUE)
    role, _ = text_rgba('Rai Tour негізін қалаушы', 'EBGaramond-500.ttf', 30, (95, 100, 135))
    words = QUESTIONS[q].upper().split()
    lines, size = fit_lines(QUESTIONS[q], 'Montserrat-800.ttf', 1.25, 940, 84, 4)
    if len(lines) < len(words) and all(font('Montserrat-800.ttf', size).getlength(w) * 1.25 <= 940 for w in words):
        lines = words
    L = [text_rgba(l, 'Montserrat-800.ttf', size, NAVY, 1.25)[0] for l in lines]
    def render(t, fi):
        f = PAPER.copy()
        a = ease(t / 0.22); s = 1.03 - 0.03 * a
        ph = scaled(photo, s)
        wash = ph.copy(); wash[..., :3] = ph[..., :3] * a + (1 - a) * 0.85
        blit(f, wash, W / 2 - ph.shape[1] / 2, 690 - ph.shape[0] / 2, a)
        blit(f, name, W / 2 - name.shape[1] / 2, 255, ease((t - 0.22) / 0.15))
        if t >= 0.25:
            ln = (W - 540) * ease((t - 0.3) / 0.4)
            cv2.rectangle(f, (540, 1088), (int(540 + ln), 1091), tuple(c / 255 for c in BLUE), -1)
            cv2.circle(f, (540, 1089), int(8 * ease((t - 0.25) / 0.08)), tuple(c / 255 for c in BLUE), -1, cv2.LINE_AA)
        blit(f, role, W / 2 - role.shape[1] / 2, 1112, ease((t - 0.4) / 0.2))
        lh = int(size * 1.18); y0 = 1215
        for i, li in enumerate(L):
            blit(f, li, W / 2 - li.shape[1] / 2, y0 + i * lh, ease((t - 0.3 - 0.12 * i) / 0.2))
        return np.clip(f + grain(fi, 0.01), 0, 1)
    return render

def make_collage_card(q):
    st = sticker(12.2 if q == 1 else 34.2, 720)
    lines, size = fit_lines(QUESTIONS[q], 'Montserrat-800.ttf', 1.25, 900, 76, 3)
    L = [text_rgba(l, 'Montserrat-800.ttf', size, NAVY2, 1.25)[0] for l in lines]
    # dashed diagonals
    ang = math.radians(55); dvec = np.array([math.cos(ang), -math.sin(ang)])
    starts = [(-40, 1560), (150, 1760), (380, 1930), (620, 2010), (-60, 1300)]
    def render(t, fi):
        z = 1 + 0.015 * t / CARD_T
        bg = COLD if z == 1 else cv2.resize(COLD[int(H*(1-1/z)/2):int(H*(1+1/z)/2), int(W*(1-1/z)/2):int(W*(1+1/z)/2)], (W, H))
        f = bg * (1 - 0.08 * ease(t / 0.6))
        cv2.circle(f, (0, 0), 260, tuple(c / 255 for c in (23, 41, 137)), -1, cv2.LINE_AA)
        cv2.circle(f, (W, H), 330, tuple(c / 255 for c in BRIGHT), -1, cv2.LINE_AA)
        lh = int(size * 1.2)
        for i, li in enumerate(L):
            blit(f, li, W / 2 - li.shape[1] / 2, 210 + i * lh, ease((t - 0.1 * i) / 0.15))
        prog = ease((t - 0.12) / 0.48)
        for (sx_, sy_) in starts:
            Ltot = min(1500, (sy_ - 640) / math.sin(ang)) * prog; p = 0
            while p < Ltot:
                a = np.array([sx_, sy_]) + dvec * p; b = np.array([sx_, sy_]) + dvec * min(p + 30, Ltot)
                cv2.line(f, tuple(int(v) for v in a), tuple(int(v) for v in b), tuple(c / 255 for c in (27, 42, 138)), 6, cv2.LINE_AA)
                p += 62
        a = ease((t - 0.12) / 0.2)
        sti = scaled(st, 0.9 + 0.1 * a)
        blit(f, sti, 560 - sti.shape[1] / 2, 1130 - sti.shape[0] / 2, a)
        return np.clip(f + grain(fi, 0.012), 0, 1)
    return render

# ---------------- subtitles / overlays ----------------
SUB_SIZE, SUB_X, BASE0, LGAP, MAXW = 84, 73, 1358, 84, 850
NAME_IMG = text_rgba(NAME, 'Montserrat-800.ttf', 26, (255, 255, 255), 1.35)[0]
ROLE_IMG = text_rgba(ROLE, 'Montserrat-800.ttf', 18, (255, 255, 255), 1.35)[0]

def layout_words(words):
    f = font('Montserrat-700.ttf', SUB_SIZE); sp = f.getlength(' ')
    out, line, x = [], 0, 0
    for txt, st in words:
        img, asc = text_rgba(txt, 'Montserrat-700.ttf', SUB_SIZE, (255, 255, 255))
        w = f.getlength(txt)
        if x > 0 and x + w > MAXW: line += 1; x = 0
        out.append(dict(img=img, asc=asc, x=x, line=line, st=st)); x += w + sp
    return out

def draw_subs(f, lay, t):
    line_start = {}
    for w in lay: line_start.setdefault(w['line'], w['st'])
    s = sum(ease((t - line_start[l]) / 0.2) for l in line_start if l >= 2)
    for w in lay:
        if t < w['st'] - 0.001: continue
        a = 0.35 + 0.65 * min(1, (t - w['st']) / 0.12)
        rel = w['line'] - s
        if rel < 0: a *= max(0, 1 + rel)
        if rel > 1.0: a *= max(0, 2 - rel)
        if a <= 0: continue
        y = BASE0 + rel * LGAP - w['asc']
        # soft shadow
        sh = w['img'].copy(); sh[..., :3] = 0; sh[..., 3] = cv2.GaussianBlur(sh[..., 3], (0, 0), 3) * 0.35
        blit(f, sh, SUB_X + w['x'], y + 3, a)
        blit(f, w['img'], SUB_X + w['x'], y, a)

def keyword_img(word):
    img, _ = text_rgba(word, 'Montserrat-800.ttf', 220, (255, 255, 255), 1.3)
    ys = np.where(img[..., 3].max(1) > 0.05)[0]; xs = np.where(img[..., 3].max(0) > 0.05)[0]
    img = img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = min(0.92 * W / img.shape[1], 190 / img.shape[0])
    return scaled(img, s)

# ---------------- end card ----------------
def make_end():
    lab = text_rgba(END['label'], 'Montserrat-500.ttf', 26, LIGHTB, 1.0, 0.35)[0]
    t1 = text_rgba(END['t1'], 'Oswald-700.ttf', 170, (255, 255, 255))
    t2 = text_rgba(END['t2'], 'Oswald-700.ttf', 118, (255, 255, 255))
    gu = text_rgba(END['guest'], 'Montserrat-500.ttf', 27, (230, 230, 235))[0]
    cta = text_rgba(END['cta'], 'Montserrat-700.ttf', 27, (255, 255, 255))[0]
    pill = np.zeros((cta.shape[0] + 30, cta.shape[1] + 56, 4), np.float32)
    pm = np.zeros(pill.shape[:2], np.uint8); r = pill.shape[0] // 2
    cv2.rectangle(pm, (r, 0), (pill.shape[1] - r, pill.shape[0]), 255, -1)
    cv2.circle(pm, (r, r), r, 255, -1, cv2.LINE_AA); cv2.circle(pm, (pill.shape[1] - r, r), r, 255, -1, cv2.LINE_AA)
    pill[..., :3] = np.array((43, 69, 224)) / 255; pill[..., 3] = pm / 255
    blit_rgba = pill.copy()
    # put text on pill
    tmp = pill[..., :3].copy(); a = cta[..., 3:4]
    tmp[15:15 + cta.shape[0], 28:28 + cta.shape[1]] = tmp[15:15 + cta.shape[0], 28:28 + cta.shape[1]] * (1 - a) + a
    blit_rgba[..., :3] = tmp
    gy = (np.linspace(0, 1, H)[:, None, None])
    dark = np.clip((gy - 0.35) / 0.4, 0, 1) * 0.72 + 0.18
    def crop_text(ti):
        img, asc = ti; ys = np.where(img[..., 3].max(1) > 0.05)[0]; return img[ys.min() - 2:ys.max() + 3]
    T1, T2 = crop_text(t1), crop_text(t2)
    def render(base, t):
        f = base * (1 - dark)
        x = 110; ytop = 1005
        cv2.rectangle(f, (73, ytop - 10), (77, int(ytop - 10 + 300 * ease((t - 0.15) / 0.25))), tuple(c / 255 for c in (58, 91, 240)), -1)
        blit(f, lab, x, ytop - 8, ease((t - 0.15) / 0.2))
        y1 = ytop + 40
        for k, (T, t0) in enumerate([(T1, 0.25), (T2, 0.39)]):
            p = ease((t - t0) / 0.16); yy_ = y1 + (1 - p) * T.shape[0]
            vis = T[:max(0, int(T.shape[0] - (yy_ - y1)))]
            if vis.shape[0] > 0: blit(f, vis, x, yy_)
            y1 += T.shape[0] + 14
        blit(f, gu, x, y1 + 12, ease((t - 0.8) / 0.25))
        pa = ease((t - 0.95) / 0.2)
        blit(f, blit_rgba, x, y1 + 70 + 10 * (1 - pa), pa)
        return f
    return render

# ---------------- build timeline ----------------
timeline = []  # (kind, data, nframes)
for q in range(4):
    timeline.append(('card', q, int(round(CARD_T * FPS))))
    for (a, b, kw, words) in SHOTS[q]:
        timeline.append(('shot', (a, b, kw, words), int(round((b - a) * FPS))))
timeline.append(('end', None, int(round(END_T * FPS))))
total = sum(n for _, _, n in timeline)
print('total s', total / FPS)

enc = None
if not TEST:
    enc = subprocess.Popen(f'ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {FPS} -i - -c:v libx264 -crf 17 -preset medium -pix_fmt yuv420p {OUT}_v.mp4',
                           shell=True, stdin=subprocess.PIPE)
test_frames = set(int(round(float(x) * FPS)) for x in TEST)
gf = 0; audio_map = []; events = []; shot_i = 0; last_base = None
def emit(fr):
    global gf
    if enc: enc.stdin.write((np.clip(fr, 0, 1) * 255).astype(np.uint8).tobytes())
    elif gf in test_frames: Image.fromarray((np.clip(fr, 0, 1) * 255).astype(np.uint8)).save(f'{OUT}_test_{gf / FPS:.2f}.png')
    gf += 1

def need(n): return (not TEST) or any(gf <= x < gf + n for x in test_frames)

for kind, data, n in timeline:
    t0g = gf / FPS
    if not need(n):
        if kind == 'shot':
            a, b, kw, words = data; audio_map.append((a, t0g, n / FPS)); shot_i += 1
        if kind == 'card': events.append(('boom', t0g + 0.2))
        gf += n; continue
    if kind == 'card':
        q = data
        rend = make_paper_card(q) if CARD_KIND[q] == 'paper' else make_collage_card(q)
        events.append(('boom', t0g + 0.2))
        for i in range(n):
            fr = rend(i / FPS, gf)
            if q == 0 and i < len(FLASH): fr = fr * (1 - FLASH[i]) + FLASH[i]
            emit(fr)
    elif kind == 'shot':
        a, b, kw, words = data
        audio_map.append((a, t0g, n / FPS))
        z = 1.0 if shot_i % 2 == 0 else 1.18
        frames = read_frames(a, n)
        lay = layout_words([(w, st - a) for w, st in words])
        kimg = keyword_img(kw); ky = None; prevm = None
        for i in range(n):
            raw = crop_zoom(frames[i], z)
            m = person_mask(raw)
            m = m if prevm is None else 0.6 * m + 0.4 * prevm; prevm = m
            f = grade(raw, gf)
            if ky is None:
                rows = np.where((m > 0.5).sum(1) > 40)[0]
                head = rows.min() if len(rows) else 500
                ky = head - kimg.shape[0] * 0.62
            bgf = f.copy()
            blit(bgf, kimg, (W - kimg.shape[1]) / 2, ky, 0.42)
            f = bgf * (1 - m[..., None]) + f * m[..., None]
            blit(f, NAME_IMG, 73, 1100); blit(f, ROLE_IMG, 73, 1140, 0.85)
            draw_subs(f, lay, i / FPS)
            if i < len(FLASH): f = f * (1 - FLASH[i]) + FLASH[i]
            emit(f); last_base = (frames[i], z)
        shot_i += 1
    else:  # end
        rend = make_end()
        a_end = 37.62
        tail = read_frames(a_end, 12)  # remaining live footage
        events.append(('boom', t0g + 0.27))
        for i in range(n):
            src = tail[min(i, len(tail) - 1)]
            zz = 1.0 + 0.03 * i / n
            raw = crop_zoom(src, 1.18 if (shot_i - 1) % 2 else 1.0)
            if zz > 1: raw = cv2.resize(raw[int(H*(1-1/zz)/2):int(H*(1+1/zz)/2), int(W*(1-1/zz)/2):int(W*(1+1/zz)/2)], (W, H))
            f = rend(grade(raw, gf), i / FPS)
            if i < len(FLASH): f = f * (1 - FLASH[i]) + FLASH[i]
            k = (n - i) / (0.45 * FPS)
            if k < 1: f = f * max(k, 0)
            emit(f)
        audio_map.append((a_end, t0g, 0.53))

if enc: enc.stdin.close(); enc.wait()
SEG.close()
json.dump(dict(audio_map=audio_map, events=events, total=total / FPS), open(OUT + '_tl.json', 'w'))
print('video done', gf)
