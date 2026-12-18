"""Render the three short films on the website from the site's own data files.

    python -I scripts/site/make_videos.py [--ffmpeg PATH] [--only 1]

Reads  docs/data/*.json, docs/img/art/*.webp, docs/img/elev_D01.png and docs/media/narration_*.mp3
Writes docs/media/<film>.mp4, .vtt (captions) and .jpg (poster)

Every chart and map in the films is drawn from the same numbers the website uses. Needs Pillow, numpy
and an ffmpeg binary (on PATH, given with --ffmpeg, or from the imageio-ffmpeg package).
"""
import argparse, json, math, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DATA, MEDIA, IMG = ROOT / "docs/data", ROOT / "docs/media", ROOT / "docs/img"
W, H, FPS = 1280, 720, 30
INK, COLD, LITE, WARM, SUN, ICE, SAND = (14, 35, 52), (11, 111, 194), (140, 203, 242), (226, 88, 28), (255, 200, 61), (228, 242, 250), (251, 235, 208)
LAND, WHITE = (36, 66, 88), (255, 255, 255)
URL = "devanwaltonai-blip.github.io/younger-dryas-classroom-dataset"

J = lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
ease = lambda x: (lambda u: u * u * (3 - 2 * u))(clamp(x))
ramp = lambda t, a, b: ease((t - a) / (b - a))

_fonts = {}
def font(size, weight="black"):
    key = (size, weight)
    if key not in _fonts:
        for name in {"black": ["seguibl.ttf", "arialbd.ttf"], "bold": ["segoeuib.ttf", "arialbd.ttf"], "regular": ["segoeui.ttf", "arial.ttf"]}[weight] + ["DejaVuSans-Bold.ttf"]:
            try: _fonts[key] = ImageFont.truetype(name, size); break
            except OSError: continue
        else: _fonts[key] = ImageFont.load_default(size)
    return _fonts[key]

def text(d, xy, s, size, fill=WHITE, weight="black", anchor="la", a=1.0):
    if a > 0.01: d.text(xy, s, font=font(size, weight), fill=tuple(fill) + (int(255 * clamp(a)),), anchor=anchor)

def wrap(s, size, weight, maxw):
    f, lines, cur = font(size, weight), [], ""
    for w in s.split():
        if f.getlength((cur + " " + w).strip()) > maxw and cur: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    return lines + [cur]

def headline(d, t, s, x=80, y=110, size=64, fill=WHITE, maxw=1100, delay=0.0, weight="black", anchor="la"):
    """Lines rise and fade in one after another. Returns the y below the block."""
    for i, line in enumerate(wrap(s, size, weight, maxw)):
        k = ramp(t, delay + i * 0.18, delay + i * 0.18 + 0.5)
        text(d, (x, y + (1 - k) * 22), line, size, fill, weight, anchor, k); y += int(size * 1.16)
    return y

# ---------------------------------------------------------------- data
CL, CASES, SEA, CORE = J("climate"), J("cases"), J("sea"), J("core")
T, EP = CL["fine"]["gisp2_temperature"], CL["fine"]["antarctica_epica_temperature"]
REC = {r["id"]: r for r in CL["records"]}
BINS = CORE["bins"]
LANDP, ICEJ, SITES, FAUNA = J("land"), J("ice"), J("sites")["sites"], J("fauna")["dates"]

def temp_colour(v, lo=-50.0, hi=-30.0):
    k = clamp((v - lo) / (hi - lo)); stops = [(0, (8, 60, 130)), (.35, COLD), (.5, ICE), (.65, SAND), (1, WARM)]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if k <= b: u = (k - a) / (b - a); return tuple(int(ca[i] + (cb[i] - ca[i]) * u) for i in range(3))
    return WARM
STRIPES = [temp_colour(v) if v is not None else LAND for v in REC["gisp2_temperature"]["v"]]

# ---------------------------------------------------------------- pieces
_art = {}
def art(im, name, t, dur, dark=0.55, side="left"):
    """Slow push across an illustration, darkened on the side that carries the words."""
    if name not in _art:
        a = Image.open(IMG / "art" / f"{name}.webp").convert("RGB").resize((int(W * 1.12), int(H * 1.12)), Image.LANCZOS)
        g = np.linspace(1, 0, W)[None, :, None] if side == "left" else np.ones((1, W, 1))
        _art[name] = (a, (1 - dark * (0.35 + 0.65 * g)).astype(np.float32))
    a, shade = _art[name]; k = t / max(dur, 1)
    x, y = int((a.width - W) * k), int((a.height - H) * (0.5 + 0.2 * k))
    im.paste(Image.fromarray((np.asarray(a.crop((x, y, x + W, y + H)), np.float32) * shade).astype(np.uint8)))

class Map:
    def __init__(self, lon0, lon1, lat0, lat1, box):
        self.v, self.box, self.cache = (lon0, lon1, lat0, lat1), box, {}
    def xy(self, lon, lat):
        lon0, lon1, lat0, lat1 = self.v; x0, y0, x1, y1 = self.box
        return x0 + (lon - lon0) / (lon1 - lon0) * (x1 - x0), y1 - (lat - lat0) / (lat1 - lat0) * (y1 - y0)
    def _poly(self, d, rings, fill):
        lon0, lon1, lat0, lat1 = self.v
        for r in rings:
            xs, ys = [p[0] for p in r], [p[1] for p in r]
            if max(xs) < lon0 or min(xs) > lon1 or max(ys) < lat0 or min(ys) > lat1 or len(r) < 3: continue
            d.polygon([self.xy(*p) for p in r], fill=fill)
    def base(self, ice_age=None):
        if ice_age not in self.cache:
            im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im, "RGBA")
            self._poly(d, LANDP["polygons"], LAND); self._poly(d, LANDP["holes"] + LANDP["lakes"], INK)
            if ice_age:
                for src, step in (("NADI-1", 500), ("DATED-1", 1000)):
                    want = round(ice_age / step) * step
                    for s in ICEJ["slices"]:
                        if s["source"] == src and s["age_calBP"] == want:
                            self._poly(d, s["polygons"], ICE + (235,)); self._poly(d, s["holes"], LAND)
            x0, y0, x1, y1 = self.box   # hide anything drawn outside the map's own box
            m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle(self.box, 18, fill=255)
            self.cache[ice_age] = Image.composite(im, Image.new("RGB", (W, H), INK), m)
        return self.cache[ice_age]
    def dots(self, d, pts, colour, r=4, a=1.0):
        lon0, lon1, lat0, lat1 = self.v
        for lon, lat in pts:
            if lon0 < lon < lon1 and lat0 < lat < lat1:
                x, y = self.xy(lon, lat); d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(colour) + (int(210 * a),))

def sites_in(a0, a1):
    idx = {i for i, b in enumerate(BINS) if a1 <= b <= a0}
    return [(s[0], s[1]) for s in SITES if idx & set(s[3])]

class Chart:
    def __init__(self, box, xr, yr): self.box, self.xr, self.yr = box, xr, yr
    def X(self, age): return self.box[0] + (self.xr[0] - age) / (self.xr[0] - self.xr[1]) * (self.box[2] - self.box[0])
    def Y(self, v): return self.box[3] - (v - self.yr[0]) / (self.yr[1] - self.yr[0]) * (self.box[3] - self.box[1])
    def axes(self, d, yticks=(), unit="", xticks=(16000, 14000, 12000, 10000), a=1.0, xlabel="years ago"):
        for v in yticks:
            d.line((self.box[0], self.Y(v), self.box[2], self.Y(v)), fill=WHITE + (int(40 * a),), width=1)
            text(d, (self.box[0] - 14, self.Y(v)), f"{v:g}{unit}", 22, LITE, "bold", "rm", a)
        for v in xticks: text(d, (self.X(v), self.box[3] + 14), f"{v:,}", 22, LITE, "bold", "ma", a)
        text(d, ((self.box[0] + self.box[2]) / 2, self.box[3] + 46), xlabel, 20, LITE, "regular", "ma", a)
    def band(self, d, a=1.0, label="Younger Dryas", a0=12850, a1=11650):
        d.rectangle((self.X(a0), self.box[1], self.X(a1), self.box[3]), fill=COLD + (int(70 * a),))
        text(d, ((self.X(a0) + self.X(a1)) / 2, self.box[1] + 10), label, 22, LITE, "bold", "ma", a)
    def line(self, d, pts, colour, upto=None, width=6):
        xy = [(self.X(p[0]), self.Y(p[1])) for p in pts if self.xr[1] <= p[0] <= self.xr[0] and (upto is None or p[0] >= upto)]
        if len(xy) > 1:
            d.line(xy, fill=tuple(colour) + (255,), width=width, joint="curve")
            x, y = xy[-1]; d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=tuple(colour) + (255,))

def stat(d, t, x, y, big, small, colour, delay, size=104):
    k = ramp(t, delay, delay + 0.45)
    text(d, (x, y + (1 - k) * 26), big, size, colour, "black", "la", k)
    for i, line in enumerate(wrap(small, 26, "bold", 330)): text(d, (x, y + size * 1.2 + i * 32), line, 26, WHITE, "bold", "la", k)

_dog = {}
def doggerland(im, level, box=(690, 60, 1210, 652)):
    """The southern North Sea with the sea at `level` metres: sand = dry then and sea floor now."""
    if "e" not in _dog:
        a = np.asarray(Image.open(IMG / "elev_D01.png").convert("RGB"), np.int32)
        _dog["e"] = np.where(a[..., 2] > 0, -400, a[..., 0] * 256 + a[..., 1] - 1000)
    e = _dog["e"]; rgb = np.empty(e.shape + (3,), np.uint8)
    rgb[:] = (9, 70, 128); rgb[e > level] = (240, 190, 96); rgb[e > 0] = (86, 116, 100)
    w, h = box[2] - box[0], box[3] - box[1]
    pic = Image.fromarray(rgb).resize((w, h), Image.BILINEAR)
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w, h), 18, fill=255)
    im.paste(pic, box[:2], m)

def sea_at(age): return float(np.interp(-age, [-b for b in BINS], SEA["curve"]["sea_level_m"]))

def end_card(im, d, t, dur, line1, line2):
    y = headline(d, t, line1, y=200, size=70, maxw=1080)
    y = headline(d, t, line2, y=y + 16, size=70, fill=LITE, maxw=1080, delay=0.5)
    k = ramp(t, 1.4, 2.0)
    d.rounded_rectangle((80, y + 50, 80 + font(28, "bold").getlength(URL) + 56, y + 112), 31, fill=SUN + (int(255 * k),))
    text(d, (108, y + 81), URL, 28, INK, "bold", "lm", k)

# ---------------------------------------------------------------- film 1
MAP_N = Map(-170, 60, 25, 85, (40, 150, 1240, 650))
CH = Chart((150, 250, 1180, 560), (16000, 10000), (-52, -28))

def f1_ice(im, d, t, dur):
    im.paste(Image.blend(Image.new("RGB", (W, H), INK), MAP_N.base(16000), ramp(t, 0, 0.8)))
    headline(d, t, "16,000 years ago", y=40, size=70)
    text(d, (80, 660), "White: mapped ice sheets of North America and Eurasia (Greenland's own ice is not drawn).", 24, LITE, "bold", "lm", ramp(t, 1.2, 1.8))
def temp_scene(title, a_from, a_to, band=False, title_fill=WHITE):
    def fn(im, d, t, dur):
        headline(d, t, title, y=70, size=56, fill=title_fill)
        CH.axes(d, (-50, -40, -30), "°")
        if band: CH.band(d, ramp(t, dur * 0.25, dur * 0.4), "about 1,200 years")
        CH.line(d, T, LITE, a_from + (a_to - a_from) * ramp(t, 0.3, dur * 0.8))
        text(d, (1180, 222), "Greenland air temperature, read from ice", 22, LITE, "regular", "rm")
    return fn
def f1_back(im, d, t, dur):
    w = int(W * ramp(t, 0, dur)); bw = W / 80
    for i, c in enumerate(STRIPES):
        if i * bw < w: d.rectangle((i * bw, 0, (i + 1) * bw + 1, H), fill=c + (70,))
    headline(d, t, "And then", y=220, size=110); headline(d, t, "the cold came back.", y=345, size=110, fill=LITE, delay=0.5)
def f1_stats(im, d, t, dur):
    g, du, me = REC["gisp2_temperature"], REC["greenland_dust"], REC["methane"]
    headline(d, t, "12,850 years ago", y=60, size=56)
    c = Chart((150, 170, 1180, 370), (16000, 10000), (-52, -28)); c.band(d, ramp(t, dur * 0.25, dur * 0.4), "")
    c.line(d, T, LITE, 13000 - 1300 * ramp(t, dur * 0.12, dur * 0.5), 5)
    text(d, (c.X(12250), 190), "within a lifetime or two", 24, LITE, "bold", "ma", ramp(t, dur * 0.22, dur * 0.32))
    stat(d, t, 150, 410, f"{g['ba'] - g['yd']:.1f}°C", "colder in Greenland, on average", LITE, dur * 0.5, 84)
    stat(d, t, 540, 410, f"{du['yd'] / du['ba']:.0f}×", "the dust reaching the ice", SUN, dur * 0.74, 84)
    stat(d, t, 880, 410, f"−{(1 - me['yd'] / me['ba']) * 100:.0f}%", "methane in the air", WARM, dur * 0.87, 84)
def f1_flower(im, d, t, dur):
    cx, cy, k = 930, 360, ramp(t, 0.2, 2.2)
    for i in range(8):
        ang = i * math.pi / 4 + 0.25 * k; L = 150 * k
        petal = Image.new("RGBA", (W, H), (0, 0, 0, 0)); pd = ImageDraw.Draw(petal)
        pd.ellipse((cx - 44, cy - L - 30, cx + 44, cy - 20), fill=(250, 250, 244, int(235 * k)))
        im.paste(petal.rotate(math.degrees(ang), center=(cx, cy)), (0, 0), petal.rotate(math.degrees(ang), center=(cx, cy)))
    d.ellipse((cx - 46 * k, cy - 46 * k, cx + 46 * k, cy + 46 * k), fill=SUN + (255,))
    y = headline(d, t, "The Younger Dryas", y=230, size=66, maxw=640)
    headline(d, t, "Named after Dryas octopetala, a small Arctic flower that returned to European lake mud.", y=y + 14, size=30, fill=LITE, weight="bold", maxw=560, delay=0.8)
def f1_south(im, d, t, dur):
    headline(d, t, "But not cold everywhere.", y=70, size=60)
    a, b = Chart((150, 220, 1180, 400), (16000, 10000), (-52, -28)), Chart((150, 420, 1180, 600), (16000, 10000), (-9, 1))
    a.band(d, 1, ""); b.band(d, 1, "")
    up = 16000 - 6000 * ramp(t, 0.3, dur * 0.7)
    a.line(d, T, LITE, up); b.line(d, EP, WARM, up)
    text(d, (160, 232), "Greenland", 26, LITE, "bold"); text(d, (160, 432), "Antarctica", 26, WARM, "bold")
    b.axes(d, (), "")
def f1_question(im, d, t, dur):
    art(im, "lives", t, dur, 0.75)
    y = headline(d, t, "When the climate lurched,", y=190, size=62, maxw=900)
    headline(d, t, "what happened to the people living through it?", y=y + 6, size=62, fill=SUN, maxw=820, delay=0.6)

# ---------------------------------------------------------------- film 2
MAP_NA = Map(-150, -45, 30, 78, (560, 60, 1230, 650))
def f2_open(im, d, t, dur):
    art(im, "evidence", t, dur, 0.8)
    headline(d, t, "Who did it?", y=120, size=110)
    for i, s in enumerate(["1  A flood of fresh water", "2  A volcano", "3  Something from space"]):
        k = ramp(t, dur * 0.45 + i * 0.5, dur * 0.45 + i * 0.5 + 0.4); y = 330 + i * 84
        d.rounded_rectangle((80, y, 100 + font(34, "bold").getlength(s) + 40, y + 64), 32, fill=WHITE + (int(240 * k),))
        text(d, (108, y + 32), s, 34, INK, "bold", "lm", k)
def arrow(d, m, pts, k, colour):
    xy = [m.xy(*p) for p in pts]; n = max(2, int(1 + k * (len(xy) - 1) + 0.999)); xy = xy[:n]
    if k <= 0 or len(xy) < 2: return
    d.line(xy, fill=tuple(colour) + (255,), width=9, joint="curve")
    (x0, y0), (x1, y1) = xy[-2], xy[-1]; ang = math.atan2(y1 - y0, x1 - x0)
    d.polygon([(x1 + 24 * math.cos(ang), y1 + 24 * math.sin(ang)), (x1 + 16 * math.cos(ang + 2.4), y1 + 16 * math.sin(ang + 2.4)), (x1 + 16 * math.cos(ang - 2.4), y1 + 16 * math.sin(ang - 2.4))], fill=tuple(colour) + (255,))
def f2_flood(im, d, t, dur):
    im.paste(MAP_NA.base(13000))
    y = headline(d, t, "Suspect 1", y=70, size=34, fill=SUN, weight="bold")
    y = headline(d, t, "A flood of fresh water", y=y + 4, size=54, maxw=460)
    x, yy = MAP_NA.xy(-98, 50.5); k = ramp(t, dur * 0.14, dur * 0.22)
    d.ellipse((x - 34 * k, yy - 20 * k, x + 34 * k, yy + 20 * k), fill=COLD + (255,))
    text(d, (x - 44, yy + 34), "Lake Agassiz", 22, WHITE, "bold", "ma", k); text(d, (x - 44, yy + 60), "(position sketched)", 17, LITE, "regular", "ma", k)
    arrow(d, MAP_NA, [(-93, 49), (-86, 46.5), (-78, 45), (-70, 47.5), (-60, 47)], ramp(t, dur * 0.42, dur * 0.54), WARM)
    arrow(d, MAP_NA, [(-103, 53), (-110, 58), (-118, 63), (-128, 67.5), (-134, 70)], ramp(t, dur * 0.52, dur * 0.64), LITE)
    text(d, (80, y + 30), "East, to the Atlantic?", 30, WARM, "bold", "la", ramp(t, dur * 0.42, dur * 0.5))
    text(d, (80, y + 74), "Or north, to the Arctic?", 30, LITE, "bold", "la", ramp(t, dur * 0.52, dur * 0.6))
    k = ramp(t, dur * 0.7, dur * 0.76)
    if k > 0:
        c = Chart((110, 440, 500, 600), (14500, 11000), (0, 3)); c.band(d, k, "")
        c.line(d, CASES["melt"][0]["pts"], WARM, 14500 - 3500 * ramp(t, dur * 0.74, dur * 0.93), 5)
        text(d, (80, 400), "Sea-floor mud off the St Lawrence: fresher water", 20, WHITE, "bold", "la", k)
    text(d, (1220, 668), "White: mapped ice sheet 13,000 years ago", 18, LITE, "regular", "rm")
def f2_volcano(im, d, t, dur):
    L = CASES["laacher"]; erupt = L["last_ring"][1] - L["last_ring"][2]; gap = erupt - 12850
    y = headline(d, t, "Suspect 2", y=70, size=34, fill=SUN, weight="bold"); headline(d, t, "A volcano", y=y + 4, size=54)
    cx, cy = 250, 420
    for i in range(14):
        if ramp(t, dur * 0.36 + i * 0.14, dur * 0.36 + 0.2 + i * 0.14) > 0: r = 14 + i * 11; d.ellipse((cx - r, cy - r * 0.82, cx + r, cy + r * 0.82), outline=WARM + (255,), width=3)
    text(d, (cx, 590), f"{L['n']} tree-ring measurements", 22, LITE, "bold", "ma", ramp(t, dur * 0.5, dur * 0.56))
    c = Chart((520, 300, 1180, 520), (13150, 12700), (0, 1)); y0 = 440
    d.line((c.X(13150), y0, c.X(12700), y0), fill=WHITE + (200,), width=4)
    for v in (13100, 13000, 12900, 12800): d.line((c.X(v), y0 - 8, c.X(v), y0 + 8), fill=WHITE + (200,), width=3); text(d, (c.X(v), y0 + 20), f"{v:,}", 20, LITE, "bold", "ma")
    k1, k2, k3 = ramp(t, dur * 0.14, dur * 0.2), ramp(t, dur * 0.6, dur * 0.66), ramp(t, dur * 0.76, dur * 0.82)
    d.ellipse((c.X(erupt) - 14 * k1, y0 - 14 * k1, c.X(erupt) + 14 * k1, y0 + 14 * k1), fill=WARM + (255,))
    text(d, (c.X(erupt), y0 - 70), "eruption", 26, WARM, "bold", "ma", k1); text(d, (c.X(erupt), y0 - 40), f"about {erupt:,}", 20, WHITE, "bold", "ma", k1)
    d.ellipse((c.X(12850) - 14 * k2, y0 - 14 * k2, c.X(12850) + 14 * k2, y0 + 14 * k2), fill=LITE + (255,))
    text(d, (c.X(12850), y0 - 70), "cold begins", 26, LITE, "bold", "ma", k2); text(d, (c.X(12850), y0 - 40), "12,850", 20, WHITE, "bold", "ma", k2)
    if k3 > 0:
        d.line((c.X(erupt), y0 + 70, c.X(12850), y0 + 70), fill=SUN + (int(255 * k3),), width=5)
        text(d, ((c.X(erupt) + c.X(12850)) / 2, y0 + 84), f"about {round(gap / 5) * 5} years too early", 30, SUN, "black", "ma", k3)
    text(d, (c.X(12925), y0 + 150), "years before 1950", 18, LITE, "regular", "ma")
def f2_impact(im, d, t, dur):
    Hi = CASES["hiawatha"]
    y = headline(d, t, "Suspect 3", y=70, size=34, fill=SUN, weight="bold"); headline(d, t, "Something from space", y=y + 4, size=54)
    X = lambda ma: 120 + (math.log10(ma) + 2.3) / 5.9 * 1040
    for v, lab in ((0.01, "10,000 years"), (1, "1 million"), (100, "100 million")):
        d.line((X(v), 300, X(v), 540), fill=WHITE + (50,), width=1); text(d, (X(v), 556), lab, 20, LITE, "bold", "ma")
    d.line((X(0.01285), 280, X(0.01285), 540), fill=WARM + (255,), width=7); text(d, (X(0.01285) + 14, 268), "the Younger Dryas", 24, WARM, "bold", "lm")
    n = int(len(Hi["ages"]) * ramp(t, dur * 0.3, dur * 0.7))
    for i, a in enumerate(Hi["ages"][:n]): x, yy = X(a), 335 + (i * 37) % 190; d.ellipse((x - 5, yy - 5, x + 5, yy + 5), fill=LITE + (150,))
    k = ramp(t, dur * 0.6, dur * 0.7)
    text(d, (X(58), 222), "crater rocks:", 22, LITE, "bold", "ma", k); text(d, (X(58), 250), f"{Hi['age_Ma']:.0f} million years old", 32, WHITE, "black", "ma", k)
    text(d, (640, 610), f"{Hi['n']} age measurements from the Hiawatha crater, Greenland", 20, LITE, "regular", "ma")

# ---------------------------------------------------------------- film 3
MAP_NE, MAP_W = Map(24, 52, 26, 42, (520, 90, 1230, 650)), Map(-170, 180, -56, 78, (40, 190, 1240, 640))
def place(m, title, sub, a0, a1, colour, ice=None):
    pts = sites_in(a0, a1)
    def fn(im, d, t, dur):
        im.paste(m.base(ice)); m.dots(d, pts, colour, 5, ramp(t, 0.6, 1.6))
        y = headline(d, t, title, y=150, size=58, maxw=420)
        headline(d, t, sub, y=y + 14, size=28, fill=LITE, weight="bold", maxw=400, delay=0.6)
        text(d, (m.box[2] - 10, m.box[3] + 22), "Dots: archaeological sites with a radiocarbon date in these centuries", 17, LITE, "regular", "rm")
    return fn
def f3_dogger(im, d, t, dur):
    doggerland(im, sea_at(13000))
    y = headline(d, t, "Northern Europe", y=110, size=34, fill=SUN, weight="bold")
    y = headline(d, t, "Reindeer hunters worked the edge of the ice.", y=y + 6, size=30, fill=WHITE, weight="bold", maxw=520, delay=0.3)
    y = headline(d, t, "Doggerland", y=y + 50, size=64, maxw=560, delay=dur * 0.42)
    headline(d, t, "Between Britain and Denmark there was no sea: only a low plain.", y=y + 14, size=28, fill=LITE, weight="bold", maxw=520, delay=dur * 0.5)
    text(d, (80, 600), "Sand colour: dry land 13,000 years ago, sea floor today", 20, SAND, "bold")
def f3_leave(im, d, t, dur):
    S = {(r["region"], r["period"]): r for r in CORE["summary"]}
    headline(d, t, "Did people leave?", y=70, size=60)
    text(d, (80, 180), "Sites in use before the cold that carry on into it", 28, LITE, "bold", "la", ramp(t, 0.5, 1))
    for i, (rid, name, col) in enumerate((("EUR_N", "Northern Europe", LITE), ("LEV_N", "Northern Levant", WARM))):
        v = S[(rid, "younger_dryas")]["carry_on_pct"] or 0; k = ramp(t, dur * 0.3 + i * dur * 0.34, dur * 0.42 + i * dur * 0.34); y = 270 + i * 150
        d.rounded_rectangle((80, y, 1200, y + 76), 38, fill=WHITE + (26,))
        if k > 0: d.rounded_rectangle((80, y, 80 + max(76, 1120 * v / 100 * k), y + 76), 38, fill=tuple(col) + (255,))
        text(d, (80, y - 36), name, 28, WHITE, "bold", "la", 1); text(d, (1200, y - 40), f"{v * k:.0f}%", 40, col, "black", "ra", k)
def f3_giants(im, d, t, dur):
    headline(d, t, "The giants disappear", y=70, size=60)
    edges = list(range(16000, 8000, -500)); n = [sum(1 for f in FAUNA if f[3] and f[0] < -50 and f[1] > 15 and e - 500 < f[2] <= e) for e in edges]
    c = Chart((120, 250, 1180, 560), (16000, 8000), (0, max(n) * 1.1)); c.band(d, 1)
    for i, (e, v) in enumerate(zip(edges, n)):
        k = ramp(t, 0.5 + i * 0.16, 0.9 + i * 0.16)
        d.rectangle((c.X(e) + 4, c.Y(v * k), c.X(e - 500) - 4, c.box[3]), fill=SUN + (255,))
    c.axes(d, (), "", (16000, 14000, 12000, 10000, 8000))
    text(d, (120, 215), "Dated bones of extinct large animals, North America, per 500 years", 22, LITE, "regular", "lm")
def f3_rise(im, d, t, dur):
    age = 11650 - (11650 - 8000) * ramp(t, dur * 0.1, dur * 0.7); doggerland(im, sea_at(age))
    y = headline(d, t, "The warmth returned. The sea kept rising.", y=120, size=50, maxw=560)
    text(d, (80, y + 40), f"{round(age / 50) * 50:,} years ago", 44, SUN, "black"); text(d, (80, y + 100), f"sea level {sea_at(age):.0f} m", 30, LITE, "bold")
    headline(d, t, "In the Near East, people began to farm.", y=y + 170, size=28, fill=WHITE, weight="bold", maxw=520, delay=dur * 0.66)
def f3_gap(im, d, t, dur):
    im.paste(MAP_W.base()); MAP_W.dots(d, [(s[0], s[1]) for s in SITES], SUN, 3, ramp(t, 0.4, 2.0))
    y = headline(d, t, "A gap in the dates is not always a gap in the people.", y=40, size=44, maxw=1150)
    text(d, (80, 668), f"All {len(SITES):,} dated sites in the dataset. Sometimes a gap is just where nobody has dug.", 22, LITE, "bold", "lm", ramp(t, dur * 0.5, dur * 0.6))

def hero(title, name="hero"):
    def fn(im, d, t, dur): art(im, name, t, dur, 0.7); headline(d, t, title, y=200, size=78, maxw=760)
    return fn

FILMS = [
    ("1_the_cold_came_back", "The cold came back", [f1_ice, temp_scene("14,700 years ago: fast warming", 16000, 13000), f1_back, f1_stats, f1_flower,
        temp_scene("It ended even faster than it began.", 13000, 10000, True), f1_south, f1_question]),
    ("2_who_did_it", "Who did it?", [f2_open, f2_flood, f2_volcano, f2_impact,
        lambda im, d, t, dur: end_card(im, d, t, dur, "Weigh the evidence yourself.", "Then ask an AI to argue the other side.")]),
    ("3_people", "Who was there?", [hero("Who was alive when the cold came back?"),
        place(MAP_NE, "The Natufians", "Some of the earliest known villages, gathering wild cereals.", 14650, 12850, SUN),
        place(MAP_NA, "Clovis hunters", "A spear-point style that fades from the record around the start of the cold.", 13400, 12700, SUN, 13000),
        f3_dogger, f3_leave, f3_giants, f3_rise, f3_gap,
        lambda im, d, t, dur: end_card(im, d, t, dur, "The real skill:", "knowing what the data cannot tell you.")]),
]

# ---------------------------------------------------------------- timing, captions, encoding
def narration(stem):
    """Paragraphs of the script, as spoken. The text lives beside the audio so captions can be rebuilt."""
    return [p.strip() for p in (MEDIA / f"narration_{stem}.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]

# Where each paragraph of narration starts, in seconds: the pause that ends the paragraph before it.
# Checked sentence by sentence against the pauses ffmpeg reports. Used when the audio length still matches.
CUTS = {"1_the_cold_came_back": (59.84, [0, 11.02, 18.38, 20.28, 34.94, 41.25, 47.39, 53.44]),
        "2_who_did_it": (66.56, [0, 5.22, 28.14, 45.37, 60.21]),
        "3_people": (54.08, [0, 2.42, 9.27, 16.16, 24.81, 32.33, 36.85, 43.70, 50.24])}

def timings(ffmpeg, mp3, paras):
    out = subprocess.run([ffmpeg, "-hide_banner", "-i", str(mp3), "-af", "silencedetect=noise=-34dB:d=0.3", "-f", "null", "-"], capture_output=True, text=True).stderr
    dur = [int(h) * 3600 + int(m) * 60 + float(s) for h, m, s in re.findall(r"Duration: (\d+):(\d+):([\d.]+)", out)][0]
    sil = [(float(a), float(b)) for a, b in zip(re.findall(r"silence_start: ([\d.]+)", out), re.findall(r"silence_end: ([\d.]+)", out))]
    known = CUTS.get(mp3.stem.replace("narration_", ""))
    if known and abs(known[0] - dur) < 0.3 and len(known[1]) == len(paras): return dur, [max(0.0, c - 0.12) for c in known[1]]
    sil = [s for s in sil if s[0] > 0.5 and s[1] < dur - 0.5]   # otherwise guess: the longest pause near each expected break
    chars = np.cumsum([len(p) for p in paras]) / sum(len(p) for p in paras) * dur   # where each paragraph should end, by length
    cuts = []
    for target in chars[:-1]:   # the longest pause near each expected break
        near = [s for s in sil if abs((s[0] + s[1]) / 2 - target) < 4.5 and (not cuts or s[0] > cuts[-1] + 1)]
        cuts.append(max(near, key=lambda s: s[1] - s[0])[1] - 0.12 if near else float(target))
    return dur, [0.0] + cuts

def vtt(path, paras, starts, dur):
    def ts(x): return f"{int(x // 60):02d}:{x % 60:06.3f}"
    out = ["WEBVTT", ""]
    for p, a, b in zip(paras, starts, starts[1:] + [dur]):
        sents = re.findall(r"[^.?!]+[.?!]+(?:\s|$)|[^.?!]+$", p); tot = sum(len(s) for s in sents); t = a
        for s in sents:
            e = t + (b - a) * len(s) / tot; out += [f"{ts(t)} --> {ts(e)}", s.strip(), ""]; t = e
    path.write_text("\n".join(out), encoding="utf-8")

def render(ffmpeg, stem, title, scenes, no):
    paras = narration(stem); assert len(paras) == len(scenes), (stem, len(paras), len(scenes))
    mp3 = MEDIA / f"narration_{stem}.mp3"; dur, starts = timings(ffmpeg, mp3, paras)
    vtt(MEDIA / f"{stem}.vtt", paras, starts, dur)
    total = dur + 1.2; ends = starts[1:] + [total]
    enc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(mp3),
        "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(MEDIA / f"{stem}.mp4")], stdin=subprocess.PIPE)
    blank, k = Image.new("RGB", (W, H), INK), 0
    for i in range(int(total * FPS)):
        t = i / FPS
        while k < len(scenes) - 1 and t >= ends[k]: k += 1
        im = blank.copy(); d = ImageDraw.Draw(im, "RGBA"); tl, sd = t - starts[k], ends[k] - starts[k]
        scenes[k](im, d, tl, sd)
        d = ImageDraw.Draw(im, "RGBA")
        text(d, (W - 40, 34), f"THE COLD CAME BACK  ·  {no} OF 3", 16, LITE, "bold", "rm", 0.8)
        bw = W / 80
        for j, c in enumerate(STRIPES): d.rectangle((j * bw, H - 14, (j + 1) * bw + 1, H), fill=c + (255 if j * bw <= t / total * W else 70,))
        f = min(ramp(tl, 0, 0.35), 1 - ramp(tl, sd - 0.25, sd) * (k < len(scenes) - 1 or t > dur))
        if f < 0.999: im = Image.blend(blank, im, max(f, 0))
        if i == int(min(4.0, sd - 0.5) * FPS): im.save(MEDIA / f"{stem}.jpg", quality=86)
        enc.stdin.write(im.tobytes())
    enc.stdin.close(); assert enc.wait() == 0
    print(f"  {stem}.mp4  {total:.1f} s, {len(scenes)} scenes, cuts at {[round(s, 1) for s in starts]}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ffmpeg"); ap.add_argument("--only", type=int); a = ap.parse_args()
    ff = a.ffmpeg or shutil.which("ffmpeg")
    if not ff:
        import imageio_ffmpeg; ff = imageio_ffmpeg.get_ffmpeg_exe()
    for no, (stem, title, scenes) in enumerate(FILMS, 1):
        if not a.only or a.only == no: render(ff, stem, title, scenes, no)
