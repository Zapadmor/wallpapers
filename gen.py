from PIL import Image, ImageDraw, ImageFont, ImageFilter
from datetime import datetime, date
from zoneinfo import ZoneInfo
from pathlib import Path
import calendar
import math
import os

# --- temps ---------------------------------------------------------------
# WALLPAPER_NOW="2026-12-01 15:00" permet de tester une autre date/heure
TZ = ZoneInfo("Europe/Paris")
now = (datetime.fromisoformat(os.environ["WALLPAPER_NOW"]).replace(tzinfo=TZ)
       if os.environ.get("WALLPAPER_NOW") else datetime.now(TZ))
year = now.year
total = 366 if calendar.isleap(year) else 365
day = now.timetuple().tm_yday
END_HOUR = 23                                    # une journée est terminée à 23h
hours = now.hour + now.minute / 60
done = day - 1 + (1 if hours >= END_HOUR else 0)  # jours écoulés
left = total - done                               # jours restants (dont celui en cours)
pct = 100 * done / total
current = done + 1                                # jour en cours
fill = 0.0 if hours >= END_HOUR else hours / END_HOUR  # remplissage du jour en cours

# dates importantes (mois, jour)
SPECIAL = [(1, 21), (11, 14), (12, 10), (12, 13)]
special = {date(year, m, d).timetuple().tm_yday for m, d in SPECIAL}

# --- mise en page (1080x2400, Moto G75 5G 6,78") --------------------------
W, H = 1080, 2400
COLS = 17
rows = -(-total // COLS)
STEP, R = 56, 20
X0 = (W - STEP * (COLS - 1)) / 2
Y0 = 640
GRID_BOTTOM = Y0 + STEP * (rows - 1)
GRID_L, GRID_R = X0 - R, X0 + STEP * (COLS - 1) + R

BG = (0, 0, 0)
EMPTY = (34, 34, 36)
PEARL = (236, 232, 224)
SILVER = (178, 196, 220)
GOLD = (214, 178, 104)
TRACK = (28, 28, 30)

FONT = Path(__file__).parent / "fonts" / "Cormorant.ttf"
def font(size, weight):
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_name(weight)
    return f

f_big = font(64, "SemiBold")
f_pct = font(52, "Light")

pos = lambda n: (X0 + STEP * ((n - 1) % COLS), Y0 + STEP * ((n - 1) // COLS))


# --- rendu des points (suréchantillonné x4) --------------------------------
SS = 4
SIZE = 2 * R + 2

def season(n):
    """-1 au cœur de l'hiver (mi-janvier), +1 au cœur de l'été (mi-juillet)."""
    return math.cos(2 * math.pi * (n - 196) / total)

def shade(x, y, c, rad, kind, warmth=0.0):
    dx, dy = x + 0.5 - c, y + 0.5 - c
    dist = math.hypot(dx, dy) / rad
    if dist > 1:
        return None
    if kind == "empty":
        return EMPTY
    hl = max(0.0, 1 - math.hypot(dx + rad * 0.35, dy + rad * 0.4) / (rad * 0.9))
    edge = dist ** 3
    if kind == "pearl":
        t = (dy / rad + 1) / 2
        # irisation nacrée + teinte saisonnière (froid en hiver, chaud en été)
        tint = (6 * (1 - t) + 9 * warmth, -2 + 2 * warmth, 8 * t - 12 * warmth)
        col = [PEARL[i] + tint[i] - 40 * edge + 25 * hl ** 2 for i in range(3)]
    else:
        col = [SILVER[i] - 55 * edge + 70 * hl ** 2 for i in range(3)]
    return tuple(max(0, min(255, int(v))) for v in col)

def sprite(kind, warmth=0.0, level=1.0):
    size = SIZE * SS
    c, rad = size / 2, R * SS
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    cut = c + rad - 2 * rad * level          # niveau de remplissage (bas -> haut)
    for y in range(size):
        for x in range(size):
            k = kind if (kind != "silver" or y >= cut) else "empty"
            col = shade(x, y, c, rad, k, warmth)
            if col:
                px[x, y] = col + (255,)
    if kind == "silver":                      # fin anneau argent autour du jour
        ImageDraw.Draw(img).ellipse([c - rad, c - rad, c + rad, c + rad],
                                    outline=SILVER + (255,), width=SS * 2)
    return img.resize((SIZE, SIZE), Image.LANCZOS)

EMPTY_SPR = sprite("empty")
pearl_cache = {}
def pearl(n):
    w = round(season(n), 1)
    if w not in pearl_cache:
        pearl_cache[w] = sprite("pearl", w)
    return pearl_cache[w]


img = Image.new("RGB", (W, H), BG)

# halo bleuté autour du jour courant
glow = Image.new("RGB", (W, H), BG)
if current <= total:                          # le 31/12 après 23h, plus de jour en cours
    cx, cy = pos(current)
    ImageDraw.Draw(glow).ellipse([cx - R - 10, cy - R - 10, cx + R + 10, cy + R + 10],
                                 fill=(60, 80, 110))
img = glow.filter(ImageFilter.GaussianBlur(14))

for n in range(1, total + 1):
    x, y = pos(n)
    s = pearl(n) if n <= done else sprite("silver", level=fill) if n == current else EMPTY_SPR
    img.paste(s, (round(x - R - 1), round(y - R - 1)), s)

# anneaux dorés des dates importantes (dessinés en x4 pour l'antialiasing)
ring = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
rd = ImageDraw.Draw(ring)
for n in special:
    x, y = pos(n)
    r = R + 5
    rd.ellipse([2 * (x - r), 2 * (y - r), 2 * (x + r), 2 * (y + r)],
               outline=GOLD + (255,), width=4)
ring = ring.resize((W, H), Image.LANCZOS)
img.paste(ring, (0, 0), ring)

d = ImageDraw.Draw(img)

# barre de progression
by = GRID_BOTTOM + R + 60
d.rounded_rectangle([GRID_L, by - 2, GRID_R, by + 2], radius=2, fill=TRACK)
bx = GRID_L + (GRID_R - GRID_L) * done / total
for i in range(int(bx - GRID_L)):             # dégradé nacre -> argent
    t = i / max(1, GRID_R - GRID_L)
    col = tuple(int(PEARL[k] * (1 - t) + SILVER[k] * t) for k in range(3))
    d.line([GRID_L + i, by - 2, GRID_L + i, by + 2], fill=col)

# texte : jours restants · pourcentage
ty = by + 90
a = f"{left} jours restants"
b = f"   ·   {pct:.1f} %"
wa, wb = d.textlength(a, font=f_big), d.textlength(b, font=f_pct)
x0 = (W - wa - wb) / 2
d.text((x0, ty), a, font=f_big, fill=PEARL, anchor="ls")
d.text((x0 + wa, ty), b, font=f_pct, fill=SILVER, anchor="ls")

img.save(os.environ.get("WALLPAPER_OUT", "wallpaper.png"))
