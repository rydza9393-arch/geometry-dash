import pygame
import sys
import math
import random
import json
import os

pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

# ── Ekran pełny ────────────────────────────────────────────────────────────────
info = pygame.display.Info()
W, H = info.current_w, info.current_h
ekran = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
pygame.display.set_caption("Geometry Dash")
zegar = pygame.time.Clock()
FPS = 60

SK = H / 720  # skala

# ── Kolory neon ────────────────────────────────────────────────────────────────
CZARNY     = (0, 0, 0)
BIALY      = (255, 255, 255)
NEON_CYAN  = (0, 255, 255)
NEON_MAG   = (255, 0, 255)
NEON_ZOLT  = (255, 255, 0)
NEON_ZIEL  = (0, 255, 100)
NEON_ORA   = (255, 140, 0)
NEON_ROZOW = (255, 50, 150)
NEON_NIEB  = (50, 150, 255)
SZARY_C    = (30, 30, 50)
SZARY_J    = (80, 80, 120)
TLO_GRA    = (10, 5, 25)
TLO_MENU   = (5, 5, 20)

PLIK_POZIOMOW = "poziomy_gd.json"

# ── Czcionki ───────────────────────────────────────────────────────────────────
def font(r): return pygame.font.SysFont("Arial Black", int(r * SK), bold=True)
def font2(r): return pygame.font.SysFont("Consolas", int(r * SK))

# ── Dźwięki syntetyczne ────────────────────────────────────────────────────────
try:
    import numpy as np
    NUMPY = True
except ImportError:
    NUMPY = False

def make_sound(freq, ms, typ="sin", vol=0.4, freq2=None):
    if not NUMPY: return None
    sr = 44100
    n = int(sr * ms / 1000)
    t = np.linspace(0, ms/1000, n, False)
    fade = np.ones(n)
    fade[-n//4:] = np.linspace(1, 0, n//4)
    if typ == "sin":
        w = np.sin(2*np.pi*freq*t)
        if freq2:
            w += 0.5*np.sin(2*np.pi*freq2*t)
            w /= 1.5
    elif typ == "square":
        w = np.sign(np.sin(2*np.pi*freq*t))
    elif typ == "noise":
        w = np.random.uniform(-1,1,n)
    else:
        w = np.sin(2*np.pi*freq*t)
    wave = (w * fade * vol * 32767).astype(np.int16)
    stereo = np.column_stack([wave, wave])
    return pygame.sndarray.make_sound(stereo)

SND_SKOK    = make_sound(440, 80, "sin", 0.3, 660)
SND_SMIERC  = make_sound(150, 300, "noise", 0.4)
SND_WIN     = make_sound(880, 400, "sin", 0.4, 1100)
SND_KLIK    = make_sound(600, 60, "sin", 0.2)
SND_BLOK    = make_sound(200, 100, "square", 0.15)

def play(snd):
    if snd: 
        try: snd.play()
        except: pass

# ── Muzyka proceduralnie (beep-boop) ──────────────────────────────────────────
muzyka_aktywna = False
muzyka_licznik = 0
BEAT = 30  # co ile klatek uderzenie

def beat_muzyka(czas):
    if not NUMPY: return
    if czas % BEAT == 0:
        freq = random.choice([220, 330, 440, 550, 660])
        snd = make_sound(freq, 100, "square", 0.08)
        play(snd)
    if czas % (BEAT*2) == BEAT//2:
        snd = make_sound(110, 80, "noise", 0.05)
        play(snd)

# ── Cząsteczki ────────────────────────────────────────────────────────────────
class Czastka:
    def __init__(self, x, y, kolor, vx=None, vy=None, r=None, zycie=None):
        self.x = float(x)
        self.y = float(y)
        self.kolor = kolor
        self.vx = vx if vx is not None else random.uniform(-4, 4)*SK
        self.vy = vy if vy is not None else random.uniform(-6, -1)*SK
        self.r  = r  if r  is not None else random.uniform(2, 6)*SK
        self.zycie     = zycie if zycie else random.randint(20, 50)
        self.max_zycie = self.zycie
        self.grawitacja= 0.15*SK

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += self.grawitacja
        self.zycie -= 1

    def draw(self, surf):
        a = self.zycie / self.max_zycie
        r = max(1, int(self.r * a))
        c = tuple(min(255, int(v)) for v in self.kolor)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), r)
        # poświata
        if r > 2:
            glow = pygame.Surface((r*4, r*4), pygame.SRCALPHA)
            gc = (*c, int(60*a))
            pygame.draw.circle(glow, gc, (r*2, r*2), r*2)
            surf.blit(glow, (int(self.x)-r*2, int(self.y)-r*2),
                      special_flags=pygame.BLEND_ADD)

czastki = []

def eksplozja(x, y, kolor, n=20):
    for _ in range(n):
        czastki.append(Czastka(x, y, kolor))

def iskry(x, y, kolor, n=5):
    for _ in range(n):
        czastki.append(Czastka(x, y, kolor,
            vx=random.uniform(-2, 0)*SK,
            vy=random.uniform(-3, 3)*SK,
            r=random.uniform(1,3)*SK, zycie=random.randint(10,25)))

# ── Neon glow helper ──────────────────────────────────────────────────────────
def neon_rect(surf, kolor, rect, grubosc=2, glow_r=8):
    x, y, w, h = rect
    # poświata
    gsurf = pygame.Surface((w + glow_r*2, h + glow_r*2), pygame.SRCALPHA)
    for i in range(glow_r, 0, -2):
        a = int(80 * (i/glow_r))
        gc = (*kolor, a)
        pygame.draw.rect(gsurf, gc, (glow_r-i, glow_r-i, w+i*2, h+i*2), border_radius=3)
    surf.blit(gsurf, (x-glow_r, y-glow_r), special_flags=pygame.BLEND_ADD)
    pygame.draw.rect(surf, kolor, rect, grubosc, border_radius=2)

def neon_line(surf, kolor, p1, p2, grubosc=2):
    pygame.draw.line(surf, kolor, p1, p2, grubosc)
    # glow
    try:
        gsurf = pygame.Surface((abs(p2[0]-p1[0])+20, abs(p2[1]-p1[1])+20), pygame.SRCALPHA)
        gc = (*kolor, 60)
        dx, dy = 10, 10
        pygame.draw.line(gsurf, gc,
            (p1[0]-min(p1[0],p2[0])+dx, p1[1]-min(p1[1],p2[1])+dy),
            (p2[0]-min(p1[0],p2[0])+dx, p2[1]-min(p1[1],p2[1])+dy), grubosc*3)
        surf.blit(gsurf, (min(p1[0],p2[0])-dx, min(p1[1],p2[1])-dy),
                  special_flags=pygame.BLEND_ADD)
    except: pass

def tekst_neon(surf, tekst, fnt, kolor, x, y, center=False, glow=True):
    t = fnt.render(tekst, True, kolor)
    if center: x -= t.get_width()//2
    if glow:
        for dx, dy in [(-2,0),(2,0),(0,-2),(0,2)]:
            g = fnt.render(tekst, True, tuple(min(255,v//2) for v in kolor))
            surf.blit(g, (x+dx, y+dy))
    surf.blit(t, (x, y))

# ── Rozmiar bloku ─────────────────────────────────────────────────────────────
BS = int(48 * SK)  # block size

# ── Typy bloków ───────────────────────────────────────────────────────────────
# 0=puste, 1=blok, 2=kolec, 3=skocznia, 4=portal_lataj, 5=portal_normal, 6=orb_skoku
KOLORY_BLOKOW = {
    1: NEON_CYAN,
    2: NEON_MAG,
    3: NEON_ZOLT,
    4: NEON_ZIEL,
    5: NEON_ORA,
    6: NEON_ROZOW,
}

# ── Poziom domyślny ────────────────────────────────────────────────────────────
def poziom_domyslny():
    """Generuje planszę jako listę obiektów {typ, gx, gy}"""
    obiekty = []
    # Podłoga
    for x in range(0, 120):
        obiekty.append({"typ": 1, "gx": x, "gy": 13})
    # Sufit
    for x in range(0, 120):
        obiekty.append({"typ": 1, "gx": x, "gy": 0})

    # Sekcja 1: proste bloki
    for x in range(5, 10):
        obiekty.append({"typ": 1, "gx": x, "gy": 12})
    obiekty.append({"typ": 2, "gx": 11, "gy": 12})  # kolec
    obiekty.append({"typ": 2, "gx": 12, "gy": 12})

    # Platforma
    for x in range(14, 18):
        obiekty.append({"typ": 1, "gx": x, "gy": 10})
    obiekty.append({"typ": 3, "gx": 18, "gy": 10})  # skocznia

    # Kolce
    for x in range(20, 23):
        obiekty.append({"typ": 2, "gx": x, "gy": 12})

    # Bloki schodkowe
    for i in range(4):
        for x in range(25+i, 26+i):
            obiekty.append({"typ": 1, "gx": x, "gy": 12-i})

    # Orb skoku
    obiekty.append({"typ": 6, "gx": 32, "gy": 9})

    # Więcej kolców
    for x in range(34, 37):
        obiekty.append({"typ": 2, "gx": x, "gy": 12})

    # Podwójne kolce
    obiekty.append({"typ": 2, "gx": 38, "gy": 12})
    obiekty.append({"typ": 2, "gx": 38, "gy": 1})

    # Portal latania
    obiekty.append({"typ": 4, "gx": 42, "gy": 7})

    # Sekcja latania — wąskie przejścia (sufit i podłoga zbliżone)
    for x in range(44, 55):
        obiekty.append({"typ": 1, "gx": x, "gy": 4})
        obiekty.append({"typ": 1, "gx": x, "gy": 10})
    # Bloki przeszkody w lataniu
    for x in range(46, 49):
        obiekty.append({"typ": 1, "gx": x, "gy": 6})
    for x in range(51, 54):
        obiekty.append({"typ": 1, "gx": x, "gy": 8})

    # Portal powrót
    obiekty.append({"typ": 5, "gx": 56, "gy": 7})

    # Finalna sekcja
    for x in range(58, 62):
        obiekty.append({"typ": 2, "gx": x, "gy": 12})
    obiekty.append({"typ": 3, "gx": 62, "gy": 12})

    for x in range(64, 70):
        obiekty.append({"typ": 1, "gx": x, "gy": 11})
    for x in range(64, 70):
        obiekty.append({"typ": 2, "gx": x, "gy": 10})

    # Meta
    obiekty.append({"typ": 6, "gx": 72, "gy": 8})
    for x in range(74, 78):
        obiekty.append({"typ": 1, "gx": x, "gy": 12})

    dlugosc = 85
    return {
        "nazwa": "Neon Storm",
        "dlugosc": dlugosc,
        "kolor_tla": [10, 5, 25],
        "kolor_gracza": list(NEON_CYAN),
        "obiekty": obiekty,
        "bpm": 128,
    }

# ── Wczytaj / zapisz poziomy ───────────────────────────────────────────────────
def wczytaj_poziomy():
    if os.path.exists(PLIK_POZIOMOW):
        try:
            with open(PLIK_POZIOMOW) as f:
                return json.load(f)
        except: pass
    return [poziom_domyslny()]

def zapisz_poziomy(poziomy):
    with open(PLIK_POZIOMOW, "w") as f:
        json.dump(poziomy, f, indent=2)

# ── Gracz ─────────────────────────────────────────────────────────────────────
class Gracz:
    def __init__(self, kolor):
        self.kolor = kolor
        self.reset()

    def reset(self):
        self.x    = float(W * 0.2)
        self.y    = float(H - BS * 2 - BS)
        self.vy   = 0.0
        self.na_ziemi = False
        self.tryb_lotu= False
        self.kat  = 0.0
        self.zywy = True
        self.przy_orbie = False

    def skocz(self):
        if self.tryb_lotu:
            self.vy = -5.5 * SK
            play(SND_SKOK)
            iskry(self.x, self.y, self.kolor)
        elif self.na_ziemi:
            self.vy = -13 * SK
            self.na_ziemi = False
            play(SND_SKOK)
            iskry(self.x, self.y, self.kolor)
        elif self.przy_orbie:
            self.vy = -13 * SK
            self.przy_orbie = False
            play(SND_SKOK)
            iskry(self.x, self.y, NEON_ROZOW, 10)

    def update(self, obiekty_rect, czas):
        if not self.zywy: return

        GR = 0.6 * SK if not self.tryb_lotu else 0.35 * SK
        MAX_VY = 15 * SK

        self.vy = min(self.vy + GR, MAX_VY)
        self.y += self.vy

        if self.tryb_lotu:
            self.kat = max(-30, min(self.vy * 2, 30))
        else:
            if self.na_ziemi:
                self.kat = (self.kat + 6) % 360
            else:
                self.kat = (self.kat + 8) % 360

        self.na_ziemi  = False
        self.przy_orbie= False

        pr = pygame.Rect(self.x - BS*0.45, self.y - BS*0.45, BS*0.9, BS*0.9)

        for obj in obiekty_rect:
            typ, rect = obj
            if not pr.colliderect(rect): continue

            if typ == 1:  # blok
                # Kolizja z góry (lądowanie)
                if self.vy >= 0 and pr.bottom - rect.top < BS*0.5 and pr.top < rect.top:
                    self.y = rect.top - BS*0.45
                    self.vy = 0
                    self.na_ziemi = True
                elif self.vy < 0 and rect.bottom - pr.top < BS*0.5:
                    self.y = rect.bottom + BS*0.45
                    self.vy = 0
                # Boki
                elif pr.right - rect.left < BS*0.4:
                    self.zywy = False
                elif rect.right - pr.left < BS*0.4:
                    self.zywy = False

            elif typ == 2:  # kolec — śmierć
                self.zywy = False

            elif typ == 3:  # skocznia
                self.vy = -16 * SK
                self.na_ziemi = False
                play(SND_SKOK)
                iskry(self.x, self.y, NEON_ZOLT, 12)

            elif typ == 4:  # portal lotu
                self.tryb_lotu = True
                iskry(self.x, self.y, NEON_ZIEL, 15)

            elif typ == 5:  # portal normalny
                self.tryb_lotu = False
                iskry(self.x, self.y, NEON_ORA, 15)

            elif typ == 6:  # orb skoku
                self.przy_orbie = True

        # Granice
        if self.y + BS*0.5 >= H:
            self.zywy = False
        if self.y - BS*0.5 <= 0:
            self.y = BS*0.5
            self.vy = 0

        if not self.zywy:
            eksplozja(self.x, self.y, self.kolor, 25)
            play(SND_SMIERC)

    def draw(self, surf):
        if not self.zywy: return
        cx, cy = int(self.x), int(self.y)
        s2 = int(BS * 0.45)

        # Obróć
        tmp = pygame.Surface((BS, BS), pygame.SRCALPHA)
        # Wypełnienie
        pygame.draw.rect(tmp, self.kolor, (2, 2, BS-4, BS-4), border_radius=4)
        # Wewnętrzny kwadrat
        ic = tuple(min(255, v+80) for v in self.kolor)
        pygame.draw.rect(tmp, ic, (BS//4, BS//4, BS//2, BS//2), border_radius=2)
        # Obramowanie neon
        pygame.draw.rect(tmp, BIALY, (2,2,BS-4,BS-4), 2, border_radius=4)

        if not self.tryb_lotu:
            rotated = pygame.transform.rotate(tmp, -self.kat)
        else:
            rotated = pygame.transform.rotate(tmp, -self.kat)

        rr = rotated.get_rect(center=(cx, cy))
        surf.blit(rotated, rr)

        # Poświata
        gsurf = pygame.Surface((BS*2, BS*2), pygame.SRCALPHA)
        gc = (*self.kolor, 40)
        pygame.draw.circle(gsurf, gc, (BS, BS), BS)
        surf.blit(gsurf, (cx-BS, cy-BS), special_flags=pygame.BLEND_ADD)

        # Tryb lotu — statek
        if self.tryb_lotu:
            pygame.draw.polygon(surf, self.kolor, [
                (cx + s2, cy),
                (cx - s2//2, cy - s2//2),
                (cx - s2//2, cy + s2//2),
            ])
            pygame.draw.polygon(surf, BIALY, [
                (cx + s2, cy),
                (cx - s2//2, cy - s2//2),
                (cx - s2//2, cy + s2//2),
            ], 2)

# ── Budowanie obiektów fizycznych z poziomu ────────────────────────────────────
def buduj_obiekty(poziom_data, kamera_x):
    """Zwraca listę (typ, pygame.Rect) dla obiektów widocznych ± margin"""
    wynik = []
    margin = BS * 2
    for obj in poziom_data["obiekty"]:
        px = obj["gx"] * BS - kamera_x
        py = obj["gy"] * BS
        if -margin < px < W + margin:
            wynik.append((obj["typ"], pygame.Rect(px, py, BS, BS)))
    return wynik

# ── Rysowanie obiektu ──────────────────────────────────────────────────────────
def rysuj_obiekt(surf, typ, rect, czas):
    x, y, w, h = rect
    kolor = KOLORY_BLOKOW.get(typ, BIALY)

    if typ == 1:  # Blok
        pygame.draw.rect(surf, tuple(v//3 for v in kolor), rect, border_radius=3)
        neon_rect(surf, kolor, rect, 2, 6)
        # Świecące linie wewnętrzne
        pygame.draw.line(surf, tuple(min(255,v+50) for v in kolor),
                         (x+4, y+4), (x+w-4, y+4), 1)
        pygame.draw.line(surf, tuple(min(255,v+50) for v in kolor),
                         (x+4, y+4), (x+4, y+h-4), 1)

    elif typ == 2:  # Kolec
        pts = [(x+w//2, y+4), (x+w-2, y+h-2), (x+2, y+h-2)]
        pygame.draw.polygon(surf, tuple(v//2 for v in kolor), pts)
        pygame.draw.polygon(surf, kolor, pts, 2)
        # glow
        gsurf = pygame.Surface((w+12, h+12), pygame.SRCALPHA)
        pygame.draw.polygon(gsurf, (*kolor, 40),
            [(w//2+6, 6), (w+8, h+8), (4, h+8)])
        surf.blit(gsurf, (x-6, y-6), special_flags=pygame.BLEND_ADD)

    elif typ == 3:  # Skocznia
        pygame.draw.rect(surf, tuple(v//3 for v in kolor), rect, border_radius=3)
        neon_rect(surf, kolor, rect, 2, 6)
        # Strzałka w górę
        mx = x + w//2
        pygame.draw.polygon(surf, kolor, [
            (mx, y+4), (x+w-4, y+h//2), (mx+6, y+h//2),
            (mx+6, y+h-4), (mx-6, y+h-4), (mx-6, y+h//2), (x+4, y+h//2)
        ])

    elif typ in (4, 5):  # Portale
        pulse = int(4*SK * math.sin(czas * 0.1))
        r = w//2 + pulse
        pygame.draw.circle(surf, tuple(v//3 for v in kolor), (x+w//2, y+h//2), r)
        pygame.draw.circle(surf, kolor, (x+w//2, y+h//2), r, 3)
        # Obracający się pierścień
        for i in range(6):
            a = czas*0.05 + i * math.pi/3
            px = int(x+w//2 + math.cos(a)*r*0.7)
            py = int(y+h//2 + math.sin(a)*r*0.7)
            pygame.draw.circle(surf, kolor, (px, py), int(4*SK))
        tekst = "FLY" if typ == 4 else "CUB"
        ft = font2(14).render(tekst, True, kolor)
        surf.blit(ft, (x+w//2 - ft.get_width()//2, y+h//2 - ft.get_height()//2))

    elif typ == 6:  # Orb
        pulse = int(3*SK * math.sin(czas * 0.12))
        r = w//2 - 4 + pulse
        pygame.draw.circle(surf, tuple(v//3 for v in kolor), (x+w//2, y+h//2), r)
        pygame.draw.circle(surf, kolor, (x+w//2, y+h//2), r, 3)
        pygame.draw.circle(surf, BIALY, (x+w//2, y+h//2), r//2, 2)

# ── Tło parallax ───────────────────────────────────────────────────────────────
GWIAZDY = [(random.randint(0,W), random.randint(0,H), random.randint(1,3)) for _ in range(200)]
SIATKA_KOLOR = (25, 10, 60)

def rysuj_tlo_gry(surf, kamera_x, kol_tla, czas):
    surf.fill(tuple(kol_tla))

    # Siatka (perspektywiczna)
    ox = int(kamera_x * 0.05) % int(BS*2)
    for gx in range(-int(BS*2), W+int(BS*2), int(BS*2)):
        x = gx - ox
        pygame.draw.line(surf, SIATKA_KOLOR, (x, 0), (x, H), 1)
    oy = int(czas * 0.5) % int(BS*2)
    for gy in range(0, H+int(BS*2), int(BS*2)):
        y = gy - int(oy)
        pygame.draw.line(surf, SIATKA_KOLOR, (0, y), (W, y), 1)

    # Gwiazdy parallax
    for gx, gy, gr in GWIAZDY:
        sx = (gx - int(kamera_x * 0.02)) % W
        br = int(150 + 105*math.sin(czas*0.03 + gx))
        pygame.draw.circle(surf, (br, br, br), (sx, gy), gr)

    # Poziom ziemi — linia neon
    neon_line(surf, NEON_CYAN, (0, H-BS), (W, H-BS), 2)

# ── Pasek postępu ──────────────────────────────────────────────────────────────
def rysuj_pasek(surf, postep, nazwa):
    bw = int(W * 0.5)
    bh = int(16*SK)
    bx = W//2 - bw//2
    by = int(10*SK)
    pygame.draw.rect(surf, (30,30,60), (bx, by, bw, bh), border_radius=4)
    fw = int(bw * min(1.0, postep))
    if fw > 0:
        kolor = NEON_ZIELT = (
            int(NEON_ZIEL[0]*(1-postep) + NEON_CYAN[0]*postep),
            int(NEON_ZIEL[1]*(1-postep) + NEON_CYAN[1]*postep),
            int(NEON_ZIEL[2]*(1-postep) + NEON_CYAN[2]*postep),
        )
        pygame.draw.rect(surf, kolor, (bx, by, fw, bh), border_radius=4)
    neon_rect(surf, NEON_CYAN, (bx, by, bw, bh), 2, 4)
    fp = font2(14)
    tekst_neon(surf, f"{int(postep*100)}%  {nazwa}", fp, BIALY,
               bx + bw + int(10*SK), by + bh//2 - fp.get_height()//2, glow=False)

# ══════════════════════════════════════════════════════════════════════════════
# GRA
# ══════════════════════════════════════════════════════════════════════════════
def graj(poziom_data, kolor_gracza):
    gracz = Gracz(tuple(kolor_gracza))
    kamera_x = 0.0
    PREDKOSC  = 5.5 * SK
    czas = 0
    proba = 1
    najlepszy_proc = 0.0
    czastki.clear()

    dlugosc_px = poziom_data["dlugosc"] * BS

    f_duza = font(48)
    f_sr   = font(26)
    f_mala = font2(18)

    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    return "menu"
                if ev.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    if not gracz.zywy:
                        # Restart
                        gracz.reset()
                        kamera_x = 0.0
                        czas = 0
                        proba += 1
                        czastki.clear()
                    else:
                        gracz.skocz()
            if ev.type == pygame.MOUSEBUTTONDOWN:
                if gracz.zywy:
                    gracz.skocz()
                else:
                    gracz.reset()
                    kamera_x = 0.0
                    czas = 0
                    proba += 1
                    czastki.clear()

        if gracz.zywy:
            kamera_x += PREDKOSC
            czas += 1
            beat_muzyka(czas)

        postep = min(1.0, kamera_x / dlugosc_px)
        najlepszy_proc = max(najlepszy_proc, postep)

        obiekty_rect = buduj_obiekty(poziom_data, kamera_x)
        if gracz.zywy:
            gracz.update(obiekty_rect, czas)

        # Wygrana
        if kamera_x >= dlugosc_px and gracz.zywy:
            eksplozja(gracz.x, gracz.y, tuple(kolor_gracza), 40)
            play(SND_WIN)
            return "win"

        # Rysowanie
        rysuj_tlo_gry(ekran, kamera_x, poziom_data["kolor_tla"], czas)

        for obj in poziom_data["obiekty"]:
            px = obj["gx"] * BS - int(kamera_x)
            py = obj["gy"] * BS
            if -BS*2 < px < W + BS*2:
                rysuj_obiekt(ekran, obj["typ"],
                             pygame.Rect(px, py, BS, BS), czas)

        # Cząsteczki
        for c in czastki[:]:
            c.update()
            c.draw(ekran)
            if c.zycie <= 0:
                czastki.remove(c)

        gracz.draw(ekran)
        rysuj_pasek(ekran, postep, poziom_data["nazwa"])

        # HUD
        tekst_neon(ekran, f"Próba: {proba}", f_mala, NEON_CYAN, int(10*SK), int(10*SK))
        tekst_neon(ekran, f"Rekord: {int(najlepszy_proc*100)}%",
                   f_mala, NEON_MAG, int(10*SK), int(35*SK))

        if not gracz.zywy:
            # Semi-transparent overlay
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0,0,0,120))
            ekran.blit(ov, (0,0))
            tekst_neon(ekran, "ZGINĄŁEŚ", f_duza, NEON_MAG, W//2, H//2-int(60*SK), center=True)
            tekst_neon(ekran, f"{int(najlepszy_proc*100)}% ukończone", f_sr,
                       NEON_CYAN, W//2, H//2, center=True)
            tekst_neon(ekran, "SPACJA = restart  |  ESC = menu", f_mala,
                       BIALY, W//2, H//2+int(50*SK), center=True)

        pygame.display.flip()
        zegar.tick(FPS)

# ══════════════════════════════════════════════════════════════════════════════
# EDYTOR POZIOMÓW
# ══════════════════════════════════════════════════════════════════════════════
class Edytor:
    def __init__(self, poziom_data):
        self.dane = poziom_data
        self.kamera_x = 0.0
        self.wybrany_typ = 1
        self.czas = 0
        self.info_msg = ""
        self.info_timer = 0

    def info(self, msg):
        self.info_msg = msg
        self.info_timer = 120

    def zapisz(self, poziomy, idx):
        poziomy[idx] = self.dane
        zapisz_poziomy(poziomy)
        self.info("💾 Zapisano!")

    def run(self, poziomy, idx):
        f_sr   = font(22)
        f_mala = font2(16)

        while True:
            self.czas += 1
            mx, my = pygame.mouse.get_pos()
            gx = int((mx + self.kamera_x) // BS)
            gy = int(my // BS)

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        return
                    if ev.key == pygame.K_s:
                        self.zapisz(poziomy, idx)
                    if ev.key == pygame.K_LEFT:
                        self.kamera_x = max(0, self.kamera_x - BS*5)
                    if ev.key == pygame.K_RIGHT:
                        self.kamera_x += BS*5
                    if ev.key == pygame.K_DELETE:
                        self.dane["obiekty"] = [
                            o for o in self.dane["obiekty"]
                            if not (o["gx"] == gx and o["gy"] == gy)]
                    # Wybór typu 1-6
                    for k, v in [(pygame.K_1,1),(pygame.K_2,2),(pygame.K_3,3),
                                 (pygame.K_4,4),(pygame.K_5,5),(pygame.K_6,6)]:
                        if ev.key == k:
                            self.wybrany_typ = v

                if ev.type == pygame.MOUSEBUTTONDOWN:
                    if ev.button == 1:  # LPM — postaw
                        # Usuń jeśli już jest
                        self.dane["obiekty"] = [
                            o for o in self.dane["obiekty"]
                            if not (o["gx"] == gx and o["gy"] == gy)]
                        self.dane["obiekty"].append(
                            {"typ": self.wybrany_typ, "gx": gx, "gy": gy})
                        play(SND_BLOK)
                    elif ev.button == 3:  # PPM — usuń
                        self.dane["obiekty"] = [
                            o for o in self.dane["obiekty"]
                            if not (o["gx"] == gx and o["gy"] == gy)]
                    elif ev.button == 2:  # środek — przedłuż poziom
                        self.dane["dlugosc"] = max(self.dane["dlugosc"], gx + 20)

                if ev.type == pygame.MOUSEMOTION:
                    if ev.buttons[0]:  # trzymanie LPM
                        exists = any(o["gx"]==gx and o["gy"]==gy
                                     for o in self.dane["obiekty"])
                        if not exists:
                            self.dane["obiekty"].append(
                                {"typ": self.wybrany_typ, "gx": gx, "gy": gy})

                if ev.type == pygame.MOUSEWHEEL:
                    self.kamera_x = max(0, self.kamera_x - ev.y * BS * 3)

            # Rysowanie
            rysuj_tlo_gry(ekran, self.kamera_x, self.dane["kolor_tla"], self.czas)

            # Siatka edytora
            ox = int(self.kamera_x) % BS
            for gxi in range(-1, W//BS + 2):
                x = gxi*BS - ox
                pygame.draw.line(ekran, (30,30,70), (x,0), (x,H), 1)
            for gyi in range(H//BS + 1):
                y = gyi*BS
                pygame.draw.line(ekran, (30,30,70), (0,y), (W,y), 1)

            # Obiekty
            for obj in self.dane["obiekty"]:
                px = obj["gx"] * BS - int(self.kamera_x)
                py = obj["gy"] * BS
                if -BS < px < W+BS:
                    rysuj_obiekt(ekran, obj["typ"],
                                 pygame.Rect(px, py, BS, BS), self.czas)

            # Kursor — podgląd
            kx = gx*BS - int(self.kamera_x)
            ky = gy*BS
            neon_rect(ekran, KOLORY_BLOKOW.get(self.wybrany_typ, BIALY),
                      (kx, ky, BS, BS), 2, 4)

            # Pasek narzędzi
            panel_h = int(50*SK)
            ps = pygame.Surface((W, panel_h), pygame.SRCALPHA)
            ps.fill((0,0,20,200))
            ekran.blit(ps, (0, H-panel_h))

            nazwy = {1:"Blok",2:"Kolec",3:"Skocznią",4:"Portal FLY",5:"Portal CUB",6:"Orb"}
            for i, (typ, kol) in enumerate(KOLORY_BLOKOW.items()):
                bx = int(10*SK) + i * int(80*SK)
                by = H - panel_h + int(5*SK)
                bw, bh = int(70*SK), panel_h - int(10*SK)
                if typ == self.wybrany_typ:
                    pygame.draw.rect(ekran, kol, (bx, by, bw, bh), border_radius=4)
                pygame.draw.rect(ekran, kol, (bx, by, bw, bh), 2, border_radius=4)
                tn = font2(13).render(f"{typ} {nazwy[typ]}", True, kol)
                ekran.blit(tn, (bx+2, by+bh//2 - tn.get_height()//2))

            # Info
            tekst_neon(ekran, f"ESC=wyjście  S=zapisz  DEL=usuń  Scroll=kamera  1-6=typ",
                       f_mala, SZARY_J, W//2, H-panel_h-int(22*SK), center=True, glow=False)
            tekst_neon(ekran, f"Kamera: {int(self.kamera_x//BS)}  Kursor: ({gx},{gy})  Typ: {self.wybrany_typ}",
                       f_mala, NEON_CYAN, W//2, int(5*SK), center=True, glow=False)

            if self.info_timer > 0:
                self.info_timer -= 1
                tekst_neon(ekran, self.info_msg, f_sr, NEON_ZOLT, W//2, H//2, center=True)

            pygame.display.flip()
            zegar.tick(FPS)

# ══════════════════════════════════════════════════════════════════════════════
# MENU
# ══════════════════════════════════════════════════════════════════════════════
def ekran_wygranej(nazwa):
    f_duza = font(64)
    f_sr   = font(28)
    f_mala = font2(20)
    czas = 0
    while True:
        czas += 1
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return

        ekran.fill(TLO_MENU)
        # Świętowanie cząstkami
        if czas % 5 == 0:
            eksplozja(random.randint(0,W), random.randint(0,H//2),
                      random.choice([NEON_CYAN,NEON_MAG,NEON_ZOLT,NEON_ZIEL]), 8)
        for c in czastki[:]:
            c.update(); c.draw(ekran)
            if c.zycie <= 0: czastki.remove(c)

        pulse = int(5*SK * math.sin(czas*0.08))
        tekst_neon(ekran, "UKOŃCZONO!", f_duza, NEON_ZOLT,
                   W//2, H//2-int(80*SK)+pulse, center=True)
        tekst_neon(ekran, nama := nazwa, f_sr, NEON_CYAN,
                   W//2, H//2, center=True)
        tekst_neon(ekran, "Kliknij aby kontynuować", f_mala, BIALY,
                   W//2, H//2+int(60*SK), center=True)
        pygame.display.flip()
        zegar.tick(FPS)

KOLORY_GRACZA_LISTA = [
    ("Cyan",    list(NEON_CYAN)),
    ("Magenta", list(NEON_MAG)),
    ("Żółty",   list(NEON_ZOLT)),
    ("Zielony", list(NEON_ZIEL)),
    ("Różowy",  list(NEON_ROZOW)),
    ("Niebieski",list(NEON_NIEB)),
]

def menu():
    poziomy = wczytaj_poziomy()
    wyb_poziom = 0
    wyb_kolor  = 0
    czas = 0
    f_tyt  = font(56)
    f_sr   = font(26)
    f_mala = font2(18)
    OPCJE = ["GRAJ", "EDYTOR", "NOWY POZIOM", "WYJŚCIE"]
    wyb_op = 0

    while True:
        czas += 1
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: pygame.quit(); sys.exit()
                if ev.key == pygame.K_UP:    wyb_op = (wyb_op-1)%len(OPCJE)
                if ev.key == pygame.K_DOWN:  wyb_op = (wyb_op+1)%len(OPCJE)
                if ev.key == pygame.K_LEFT:
                    if wyb_op == 0: wyb_poziom = (wyb_poziom-1)%len(poziomy)
                    if wyb_op == 1: wyb_poziom = (wyb_poziom-1)%len(poziomy)
                    if wyb_op == 2: wyb_kolor  = (wyb_kolor-1)%len(KOLORY_GRACZA_LISTA)
                if ev.key == pygame.K_RIGHT:
                    if wyb_op == 0: wyb_poziom = (wyb_poziom+1)%len(poziomy)
                    if wyb_op == 1: wyb_poziom = (wyb_poziom+1)%len(poziomy)
                    if wyb_op == 2: wyb_kolor  = (wyb_kolor+1)%len(KOLORY_GRACZA_LISTA)
                if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                    play(SND_KLIK)
                    if wyb_op == 0:  # Graj
                        wynik = graj(poziomy[wyb_poziom],
                                     KOLORY_GRACZA_LISTA[wyb_kolor][1])
                        if wynik == "win":
                            ekran_wygranej(poziomy[wyb_poziom]["nazwa"])
                    elif wyb_op == 1:  # Edytor
                        ed = Edytor(poziomy[wyb_poziom])
                        ed.run(poziomy, wyb_poziom)
                        poziomy = wczytaj_poziomy()
                    elif wyb_op == 2:  # Nowy poziom
                        nowy = poziom_domyslny()
                        nowy["nazwa"] = f"Poziom {len(poziomy)+1}"
                        poziomy.append(nowy)
                        zapisz_poziomy(poziomy)
                        wyb_poziom = len(poziomy)-1
                    elif wyb_op == 3:
                        pygame.quit(); sys.exit()

            if ev.type == pygame.MOUSEBUTTONDOWN:
                play(SND_KLIK)

        # Tło
        ekran.fill(TLO_MENU)
        # Animowane linie
        for i in range(8):
            y = int((i/8)*H + czas*0.5) % H
            c = int(30 + 20*math.sin(czas*0.03+i))
            pygame.draw.line(ekran, (c, c//2, c*2), (0,y), (W,y), 1)

        # Tytuł
        pulse = int(3*SK * math.sin(czas*0.06))
        tekst_neon(ekran, "GEOMETRY DASH", f_tyt, NEON_CYAN,
                   W//2, int(60*SK)+pulse, center=True)
        tekst_neon(ekran, "Python Edition", font2(20), NEON_MAG,
                   W//2, int(140*SK), center=True, glow=False)

        # Opcje menu
        for i, op in enumerate(OPCJE):
            y = int(220*SK) + i*int(60*SK)
            kol = NEON_ZOLT if i==wyb_op else SZARY_J
            if i == wyb_op:
                # Podświetlenie
                hs = pygame.Surface((int(300*SK), int(48*SK)), pygame.SRCALPHA)
                hs.fill((*NEON_ZOLT, 15))
                ekran.blit(hs, (W//2-int(150*SK), y))
                neon_rect(ekran, NEON_ZOLT, (W//2-int(150*SK), y, int(300*SK), int(48*SK)), 1, 4)
            tekst_neon(ekran, f"{'> ' if i==wyb_op else '  '}{op}", f_sr, kol,
                       W//2, y+int(8*SK), center=True)

        # Info poziomu
        poz = poziomy[wyb_poziom]
        tekst_neon(ekran, f"Poziom: ◄ {poz['nazwa']} ►  ({wyb_poziom+1}/{len(poziomy)})",
                   f_mala, NEON_CYAN, W//2, int(480*SK), center=True, glow=False)

        # Kolor gracza
        kn, kk = KOLORY_GRACZA_LISTA[wyb_kolor]
        tekst_neon(ekran, f"Kolor: ◄ {kn} ►", f_mala, tuple(kk),
                   W//2, int(510*SK), center=True, glow=False)
        pygame.draw.rect(ekran, tuple(kk),
            (W//2+int(70*SK), int(505*SK), int(25*SK), int(25*SK)), border_radius=3)

        # Podpowiedź
        tekst_neon(ekran, "↑↓ = nawigacja   ◄► = zmiana   ENTER = wybierz   ESC = wyjście",
                   font2(15), SZARY_J, W//2, H-int(35*SK), center=True, glow=False)

        pygame.display.flip()
        zegar.tick(FPS)

if __name__ == "__main__":
    menu()
