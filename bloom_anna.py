#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bloom_anna.py
=============
Um GIRASSOL 3D desabrochando, renderizado como ASCII ultra-detalhado com
pygame + numpy, usando projecao FISHEYE (olho de peixe). O nome "Anna" em tom
dourado envolve e ondula ao redor da flor, com o caule e as folhas completando
a planta.

Destaques
---------
* Girassol completo: petalas douradas (3 camadas), disco com espiral de
  sementes (filotaxia), CAULE verde e FOLHAS.
* Projecao FISHEYE equidistante: as petalas e tudo o mais curvam como numa
  lente olho-de-peixe, dando um 3D mais bonito e envolvente.
* Abertura organica "tipo asa": cada petala tem ATRASO e tremor proprios
  (aleatorios), entao algumas se movem antes das outras.
* "Anna" legivel em aneis 3D girando e ondulando, num tom dourado que combina
  com o girassol.
* Z-buffer ASCII, iluminacao difusa, distorcao de tela por ondas e glow.

Controles
---------
  ESC / Q : sair            R : reiniciar o desabrochar
  A       : liga/desliga "Anna"     W : liga/desliga a distorcao de tela
  ESPACO  : pausa

Uso
---
  python3 bloom_anna.py
  python3 bloom_anna.py --width 1920 --height 1080 --font-size 7
  python3 bloom_anna.py --preview preview/ --times 0,2,4,6,8,10,12
"""

import argparse
import math
import os

import numpy as np
import pygame
import pygame.surfarray as surfarray

# =========================================================
# CONFIGURACAO
# =========================================================
WIDTH, HEIGHT = 1152, 648     # resolucao alvo (ajustada ao tamanho da celula)
FPS = 30
FONT_SIZE = 8                 # menor = mais "pixels" ASCII (mais pesado)
BLOOM_DURATION = 8.0          # segundos ate abrir totalmente
TEXT = "Anna"

# Direcao da luz (normalizada)
LIGHT_DIR = np.array([0.35, -0.4, 0.84], dtype=np.float64)
LIGHT_DIR /= np.linalg.norm(LIGHT_DIR)

# Rampa de luminosidade ASCII (do mais escuro ao mais denso)
ASCII_RAMP = " .,:;-=+*#%@"

# Distorcao de tela (campo de ondas que deforma o conjunto)
WARP_AMP = 5.0                # amplitude em pixels
WARP_AMP2 = 10.0              # amplitude secundaria (ondas lentas)

# Brilho (bloom) aplicado a imagem final
GLOW = 0.5                    # 0 desliga

# Camera FISHEYE
CAM_DIST = 4.6                # distancia do olho ao centro da cena
FISHEYE_FOCAL = 0.88          # multiplicado pela altura da janela (px/radiano)

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))   # angulo de ouro (~137.5 graus)


# =========================================================
# UTILITARIOS MATEMATICOS
# =========================================================
def rot_matrix(rx, ry, rz):
    """Matriz de rotacao 3x3 (ordem Z*Y*X)."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def rot3v(x, y, z, rx, ry, rz):
    """Rotacao vetorizada (arrays numpy)."""
    if rx:
        c, s = math.cos(rx), math.sin(rx)
        y, z = y * c - z * s, y * s + z * c
    if ry:
        c, s = math.cos(ry), math.sin(ry)
        x, z = x * c + z * s, -x * s + z * c
    if rz:
        c, s = math.cos(rz), math.sin(rz)
        x, y = x * c - y * s, x * s + y * c
    return x, y, z


# =========================================================
# GIRASSOL: MALHA DAS PETALAS (animada)
# =========================================================
def build_petals(rng):
    """Malha base das petalas em 3 camadas + parametros de animacao."""
    lx, ly, lz, nx, ny, nz = [], [], [], [], [], []
    az, uu, vv, t0, t1, ph, delay, famp, ffreq = [], [], [], [], [], [], [], [], []

    # (n, escala, tilt_fechado, tilt_aberto, fase, u_steps, v_steps, raio_base)
    layers = [
        (10, 0.62, 1.10, 0.13, 0.00, 12, 12, 0.78),   # internas (curtas)
        (16, 1.05, 1.22, 0.16, 0.30, 16, 16, 0.80),   # medianas
        (24, 1.52, 1.35, 0.18, 0.62, 16, 16, 0.82),   # externas (longas)
    ]
    for count, scale, tc, to, phase, us, vs, r0 in layers:
        for i in range(count):
            azi = (2.0 * math.pi * i) / count + phase
            d = float(rng.uniform(0.0, 0.45))
            amp = float(rng.uniform(0.05, 0.14))
            frq = float(rng.uniform(0.6, 1.7))
            pph = float(rng.uniform(0.0, 2.0 * math.pi))
            for ui in range(us):
                u = ui / (us - 1)
                width = 0.14 * scale * math.sin(u * math.pi) ** 0.5
                for vi in range(vs):
                    v = (vi / (vs - 1)) * 2.0 - 1.0
                    px = v * width
                    py = r0 + u * scale
                    pz = ((1.0 - v * v) * 0.05 * scale
                          - (u * u) * 0.04 * scale
                          + 0.015 * scale * math.sin(v * math.pi * 2.0) * u)
                    lx.append(px); ly.append(py); lz.append(pz)
                    nx.append(-v * 0.6); ny.append(-0.18 * u); nz.append(0.9)
                    az.append(azi); uu.append(u); vv.append(abs(v))
                    t0.append(tc); t1.append(to); ph.append(pph)
                    delay.append(d); famp.append(amp); ffreq.append(frq)

    f = lambda a: np.asarray(a, dtype=np.float64)
    return {
        "lx": f(lx), "ly": f(ly), "lz": f(lz),
        "nx": f(nx), "ny": f(ny), "nz": f(nz),
        "az": f(az), "u": f(uu), "v": f(vv),
        "t0": f(t0), "t1": f(t1), "ph": f(ph),
        "delay": f(delay), "famp": f(famp), "ffreq": f(ffreq),
    }


def animate_petals(p, bloom, t):
    """Abertura escalonada + tremor 'de asa'."""
    d = p["delay"]
    pb = np.clip((bloom - d) / (1.0 - d + 1e-6), 0.0, 1.0)
    pb = pb * pb * (3.0 - 2.0 * pb)

    tilt = p["t0"] + (p["t1"] - p["t0"]) * pb
    flut = (p["famp"] * np.sin(t * p["ffreq"] + p["ph"])
            * (0.2 + 0.8 * pb) * (0.3 + 0.7 * p["u"]))
    tilt = tilt + flut + 0.02 * np.sin(t * 0.5 + p["ph"])

    c, s = np.cos(tilt), np.sin(tilt)
    y1 = p["ly"] * c + p["lz"] * s
    z1 = -p["ly"] * s + p["lz"] * c
    x1 = p["lx"]
    ny1 = p["ny"] * c + p["nz"] * s
    nz1 = -p["ny"] * s + p["nz"] * c
    nx1 = p["nx"]

    az = p["az"] + 0.05 * np.sin(t * 0.8 + p["ph"])
    ca, sa = np.cos(az), np.sin(az)
    X = x1 * ca - y1 * sa
    Y = x1 * sa + y1 * ca
    NX = nx1 * ca - ny1 * sa
    NY = nx1 * sa + ny1 * ca
    return (np.stack([X, Y, z1], axis=1),
            np.stack([NX, NY, nz1], axis=1))


# =========================================================
# DISCO (sementes) + CAULE + FOLHAS (estaticos)
# =========================================================
def build_disc():
    N = 3600
    R = 0.84
    pos, nor, rn, seed = [], [], [], []
    for i in range(N):
        r = R * math.sqrt((i + 0.5) / N)
        a = i * GOLDEN
        px = r * math.cos(a)
        py = r * math.sin(a)
        pz = 0.16 * (1.0 - (r / R) ** 2) + 0.015 * math.sin(r * 9.0 - a * 3.0)
        nrm = np.array([px * 0.45, py * 0.45, 1.0])
        nrm /= np.linalg.norm(nrm)
        pos.append((px, py, pz))
        nor.append(tuple(nrm))
        rn.append(r / R)
        seed.append(0.5 + 0.5 * math.sin(i * 0.55))
    return (np.asarray(pos, dtype=np.float64),
            np.asarray(nor, dtype=np.float64),
            np.asarray(rn, dtype=np.float64),
            np.asarray(seed, dtype=np.float64))


def build_stem():
    """Caule: tubo verde afinando para baixo, com leve encurvamento."""
    pos, nor, lenv = [], [], []
    ns, nr = 60, 14
    y0, y1 = -0.9, -3.0
    for si in range(ns):
        s = si / (ns - 1)
        y = y0 + (y1 - y0) * s
        x0 = 0.16 * math.sin(s * 1.1)
        z0 = -0.14 - 0.5 * s
        rad = 0.14 * (1.0 - 0.35 * s)
        for j in range(nr):
            a = 2.0 * math.pi * j / nr
            px = x0 + rad * math.cos(a)
            pz = z0 + rad * math.sin(a) * 0.6
            pos.append((px, y, pz))
            nor.append((math.cos(a), 0.1, math.sin(a) * 0.6))
            lenv.append(s)
    f = np.asarray
    return (f(pos, dtype=np.float64), f(nor, dtype=np.float64), f(lenv, dtype=np.float64))


def _leaf(origin, midrib, length, wscale, us=14, vs=10, bend=0.25, curl=0.0):
    """Constroi uma folha eliptica. midrib: vetor unitario base->ponta."""
    midrib = np.asarray(midrib, dtype=np.float64)
    midrib /= np.linalg.norm(midrib)
    up = np.array([0.0, 1.0, 0.0])
    across = np.cross(midrib, up)
    if np.linalg.norm(across) < 1e-6:
        across = np.array([1.0, 0.0, 0.0])
    across /= np.linalg.norm(across)
    pos, nor, uu = [], [], []
    for ui in range(us):
        u = ui / (us - 1)
        w = wscale * math.sin(math.pi * min(u * 1.1, 1.0))
        for vi in range(vs):
            v = (vi / (vs - 1)) * 2.0 - 1.0
            p = np.asarray(origin) + midrib * (u * length) + across * (v * w)
            p = p + midrib * (bend * u * u) + across * (curl * v * u * u)
            pos.append(tuple(p))
            nn = np.cross(midrib, across) + across * (-0.4 * v)
            n = nn / (np.linalg.norm(nn) + 1e-9)
            nor.append(tuple(n))
            uu.append(u)
    f = np.asarray
    return (f(pos, dtype=np.float64), f(nor, dtype=np.float64), f(uu, dtype=np.float64))


def build_plant():
    """Junta disco + caule + folhas em arrays unicos."""
    disc_p, disc_n, disc_rn, disc_seed = build_disc()
    stem_p, stem_n, stem_len = build_stem()

    leaves = [
        ((0.02, -1.25, -0.26), (0.95, 0.55, 0.42), 0.95),
        ((-0.06, -1.85, -0.36), (-0.95, 0.6, 0.4), 1.05),
        ((0.05, -2.4, -0.48), (0.7, 0.7, 0.32), 0.75),
    ]
    lp, ln, lu = [], [], []
    for (o, m, L) in leaves:
        a, b, c = _leaf(o, m, L, 0.16)
        lp.append(a); ln.append(b); lu.append(c)

    return {
        "disc_p": disc_p, "disc_n": disc_n, "disc_rn": disc_rn, "disc_seed": disc_seed,
        "stem_p": stem_p, "stem_n": stem_n, "stem_len": stem_len,
        "leaf_p": np.concatenate(lp, axis=0),
        "leaf_n": np.concatenate(ln, axis=0),
        "leaf_u": np.concatenate(lu, axis=0),
    }


# =========================================================
# TEXTO "Anna" -> ANEIS 3D (dourado)
# =========================================================
def sample_text(text, font, step=3, threshold=60):
    """Rasteriza `text` e amostra pontos de tinta -> (u, v, brilho, aspecto)."""
    surf = font.render(text, True, (255, 255, 255), (0, 0, 0))
    arr = surfarray.array3d(surf)
    lum = arr[:, :, 0].astype(np.float64)
    w, h = lum.shape
    sub = lum[::step, ::step]
    xs, ys = np.nonzero(sub > threshold)
    if len(xs) == 0:
        z = np.zeros(0)
        return z, z, z, 1.0
    xs = xs * step
    ys = ys * step
    u = (xs + 0.5) / w - 0.5
    v = 0.5 - (ys + 0.5) / h
    b = sub[sub > threshold] / 255.0
    return u, v, b, (w / float(h))


# (raio, altura, tilt_x, tilt_z, veloc_giro, fase, brilho, repeticoes)
ANNA_LAYERS = [
    (3.00, 1.02, 0.10, 0.00, 0.38, 0.0, 1.0, 4),
    (3.55, 0.86, 0.95, 0.18, -0.25, 1.7, 0.92, 3),
]


def _organic_noise(seed, t, freq=1.0, amp=1.0, octaves=3):
    """Ruído orgânico tipo Perlin simplificado: soma de senoidais com fases baseadas no seed."""
    rng = np.random.default_rng(int(seed * 10000) & 0xFFFFFFFF)
    phases = rng.uniform(0, 2*np.pi, octaves)
    freqs = freq * (2.0 ** np.arange(octaves))
    amps = amp * (0.5 ** np.arange(octaves))
    out = 0.0
    for f, a, ph in zip(freqs, amps, phases):
        out += a * np.sin(f * t + ph)
    return out


def anna_cloud(t, U, V, aspect, bloom=1.0, hug=0.0):
    """
    Anna em aneis 3D vindo de TRÁS da flor (layer de trás).
    Movimento orgânico tipo tentáculo/asa de pássaro.
    
    bloom: 0..1 - abertura sincronizada com a flor
    hug:   0..1 - progresso do "abraço" (vem de trás, envolve organicamente)
    """
    if U.size == 0:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)

    # Abertura suave (cúbica como a flor)
    b = bloom * bloom * bloom
    
    # Abraço: smoothstep mas com "overshoot" orgânico (vai um pouco além e volta)
    h = hug * hug * (3.0 - 2.0 * hug)
    # Adiciona um micro-overshoot orgânico no meio do abraço
    h_organic = h + 0.08 * np.sin(h * np.pi) * (1.0 - h)

    p = U + 0.5  # coordenadas normalizadas do texto [0,1] x [0,1]
    n_pts = p.size
    
    # Cada ponto do texto tem seu "DNA" orgânico baseado na posição
    # Isso cria variação natural como tentáculos independentes
    seed_x = p * 12.34 + 0.1
    seed_y = (1.0 - p) * 56.78 + 0.2
    seed_t = p * 9.99 + 0.3
    
    pos_list, nor_list, br_list = [], [], []
    
    for layer_idx, (R, Hs, tx, tz, spin, ph, bright, K) in enumerate(ANNA_LAYERS):
        ks = np.arange(K)
        # Ângulo base + rotação lenta do anel
        A = ((p[None, :] + ks[:, None]) / K) * (2.0 * math.pi) + spin * t + ph
        Vr = np.broadcast_to(V[None, :], A.shape)  # coordenada vertical do texto
        
        # ===== MOVIMENTO ORGÂNICO BASE (sempre ativo, mesmo antes do abraço) =====
        # Cada "traço" da letra tem seu próprio ritmo respiratório
        breath = 0.15 * np.sin(t * 0.7 + Vr * 3.0 + ph + seed_t * 2.0)
        sway   = 0.08 * np.sin(t * 0.4 + Vr * 2.0 - ph + seed_x * 1.5)
        tremor = 0.03 * np.sin(t * 2.3 + Vr * 5.0 + seed_y * 3.0)
        
        Aw = A + breath + sway + tremor
        
        # Raio base com pulso orgânico
        rad_base = R * (1.0 + 0.04 * np.sin(A * 2.0 + t * 1.1 + ph))
        rad_pulse = rad_base * (1.0 + 0.02 * np.sin(t * 0.9 + Vr * 4.0 + layer_idx))
        
        # ===== POSIÇÃO INICIAL: ATRÁS DA FLOR (z negativo) =====
        # Flor está em z≈0 com raio ~3.5. Anna começa em z = -5.5 a -6.5
        # Camada externa (maior R) começa mais atrás
        z_start = -5.8 - R * 0.4 - layer_idx * 0.3
        
        # Posição "final" no anel (onde Anna fica depois do abraço)
        x_final = np.cos(Aw) * rad_pulse
        z_final = np.sin(Aw) * rad_pulse
        y_final = Vr * Hs + 0.05 * np.sin(A * 2.2 + t * 0.9 + ph) + 0.03 * np.sin(t * 1.5 + ph)
        
        # ===== ABRAÇO ORGÂNICO: interpolação não-linear com "personalidade" =====
        # Cada ponto tem timing ligeiramente diferente (staggered)
        stagger = 0.15 * seed_x + 0.1 * seed_y  # 0..0.25 atraso por ponto
        h_local = np.clip((h_organic - stagger) / (1.0 - stagger + 1e-6), 0.0, 1.0)
        
        # Curva de aproximação: começa devagar, acelera, desacelera no final (sigmoid-like)
        approach = h_local * h_local * (3.0 - 2.0 * h_local)  # smoothstep
        # Adiciona "hesitação" orgânica no meio do caminho
        approach += 0.05 * np.sin(approach * np.pi * 2.0) * (1.0 - approach)
        approach = np.clip(approach, 0.0, 1.0)
        
        # Z: vem de trás (z_start) para a posição final no anel
        # Mas NUNCA passa de z_final (a flor em z≈0 sempre oclui)
        z = z_start + (z_final - z_start) * approach
        
        # Raio: começa compacto (0.25x) e expande organicamente
        rad = rad_pulse * (0.25 + 0.75 * approach)
        # Micro-variação no raio por ponto (dedos do tentáculo)
        rad *= 1.0 + 0.04 * np.sin(Vr * 8.0 + t * 1.7 + seed_x * 4.0) * (1.0 - approach * 0.5)
        
        x = np.cos(Aw) * rad
        # Z final já calculado acima; x usa o raio dinâmico
        
        # Y: sobe de uma posição mais baixa, com "impulso" orgânico
        y_start = y_final - Hs * 0.6 - 0.3  # começa mais embaixo
        y = y_start + (y_final - y_start) * approach
        # Balanço lateral tipo tentáculo subindo
        y += 0.12 * np.sin(t * 0.8 + Vr * 3.0 + seed_y * 2.5) * (1.0 - approach * 0.7)
        y += 0.06 * np.sin(t * 1.5 + Vr * 6.0 + seed_x * 3.0) * approach * (1.0 - approach)
        
        # Rotação extra durante o abraço (torção do tentáculo)
        twist = 0.4 * np.sin(t * 0.6 + Vr * 2.5 + layer_idx) * (1.0 - approach)
        Aw_twisted = Aw + twist
        x = np.cos(Aw_twisted) * rad
        z = np.sin(Aw_twisted) * rad
        
        # ===== NORMAL (para iluminação) =====
        nx, ny, nz = np.cos(Aw_twisted), np.zeros_like(Aw_twisted), np.sin(Aw_twisted)
        if tx or tz:
            x, y, z = rot3v(x, y, z, tx, 0.0, tz)
            nx, ny, nz = rot3v(nx, ny, nz, tx, 0.0, tz)
        nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
        nx, ny, nz = nx / nn, ny / nn, nz / nn
        
        # ===== BRILHO: fade-in orgânico =====
        # Começa invisível, aparece conforme abraça
        # Pulso "coração" durante o abraço
        heart = 0.15 * np.sin(t * 1.8 + Vr * 4.0 + ph) * approach
        visibility = approach * (0.5 + 0.5 * b)  # precisa de bloom E abraço
        br = bright * visibility * (0.7 + 0.3 * h_organic + heart)
        
        # Achata para concatenação
        pos_list.append(np.stack([x.ravel(), y.ravel(), z.ravel()], axis=-1))
        nor_list.append(np.stack([nx.ravel(), ny.ravel(), nz.ravel()], axis=-1))
        br_list.append(br.ravel())

    pos = np.concatenate(pos_list, axis=0)
    nor = np.concatenate(nor_list, axis=0)
    br  = np.concatenate(br_list, axis=0)
    
    # Sem bloom = invisível
    if bloom <= 0:
        br = br * 0.0
    
    return pos, nor, br


# =========================================================
# RENDERIZADOR ASCII
# =========================================================
class AsciiRenderer:
    def __init__(self, width, height, font_size):
        pygame.font.init()
        path = self._find_font()
        self.font = pygame.font.Font(path, font_size)
        self.adv = max(1, self.font.size("M")[0])
        self.line = max(1, self.font.get_linesize())
        self.cols = max(1, width // self.adv)
        self.rows = max(1, height // self.line)
        self.sw = self.cols * self.adv
        self.sh = self.rows * self.line

        self.ramp = ASCII_RAMP
        self.n = len(self.ramp)
        self.atlas = np.zeros((self.n, self.line, self.adv, 3), dtype=np.uint8)
        for i, ch in enumerate(self.ramp):
            g = self.font.render(ch, True, (255, 255, 255), (0, 0, 0))
            ga = surfarray.array3d(g)
            h, w = ga.shape[1], ga.shape[0]
            h = min(h, self.line)
            w = min(w, self.adv)
            self.atlas[i, :h, :w] = np.transpose(ga[:w, :h], (1, 0, 2))

        # glifo e' cinza (R=G=B): manter canal unico reduz a indexacao em 3x
        self.atlas_a16 = self.atlas[..., 0].astype(np.uint16)
        self.char_idx = np.zeros((self.rows, self.cols), dtype=np.int32)
        self.color = np.zeros((self.rows, self.cols, 3), dtype=np.uint8)

    @staticmethod
    def _find_font():
        for name in ("dejavusansmono", "dejavusansmono,liberationmono,notomono",
                     "consolas,monospace"):
            p = pygame.font.match_font(name)
            if p:
                return p
        return None

    def compose(self, screen):
        """Compoe a grade de caracteres coloridos num array e envia a tela."""
        alpha = self.atlas_a16[self.char_idx]                 # (r, c, line, adv) uint16
        col = self.color.astype(np.uint16)[:, :, None, None, :]
        tinted = (alpha[..., None] * col) >> 8                # (r, c, line, adv, 3)
        # transpoe (view) e converte para uint8 contiguo numa unica copia
        frame = np.ascontiguousarray(tinted.transpose(1, 3, 0, 2, 4),
                                     dtype=np.uint8).reshape(self.sw, self.sh, 3)
        surfarray.blit_array(screen, frame)

        if GLOW > 0.0:
            sw8, sh8 = max(1, self.sw // 10), max(1, self.sh // 10)
            small = pygame.transform.smoothscale(screen, (sw8, sh8))
            g = int(GLOW * 255)
            small.fill((g, g, g), special_flags=pygame.BLEND_RGB_MULT)
            glow = pygame.transform.scale(small, (self.sw, self.sh))
            screen.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


# =========================================================
# CENA / RENDER (projecao FISHEYE, iluminacao em 1 passada)
# =========================================================
class Scene:
    # cor dourada do "Anna" (combina com o girassol)
    _GOLD = np.array([255, 196, 64], dtype=np.float64)

    def __init__(self, renderer, text=TEXT):
        self.r = renderer
        rng = np.random.default_rng(7)
        self.petals = build_petals(rng)
        self.plant = build_plant()

        big_path = pygame.font.match_font("dejavusansmonobold") or renderer._find_font()
        big = pygame.font.Font(big_path, 200)
        self.U, self.V, self.B, self.aspect = sample_text(text, big, step=3)

        self.focal = FISHEYE_FOCAL * renderer.sh
        self.cam_dist = CAM_DIST
        self.zbuf = np.full(renderer.cols * renderer.rows, -1e9, dtype=np.float64)

        # limites (indices) de cada parte na lista global de pontos
        self.n_petal = self.petals["lx"].size
        self.n_disc = self.plant["disc_p"].shape[0]
        self.n_stem = self.plant["stem_p"].shape[0]
        self.n_leaf = self.plant["leaf_p"].shape[0]

        self._c_stem_a = np.array([34, 96, 34])
        self._c_stem_b = np.array([94, 168, 60])
        self._c_leaf_a = np.array([22, 70, 24])
        self._c_leaf_b = np.array([92, 160, 52])

    def render(self, screen, t, bloom, warp=True, show_anna=True):
        r = self.r
        cols, rows = r.cols, r.rows
        sw, sh = r.sw, r.sh

        # ---- camera ----
        rx = 0.14 + 0.05 * math.sin(t * 0.5)
        ry = 0.28 * math.sin(t * 0.16) + 0.07 * math.sin(t * 0.5)
        rz = 0.04 * math.sin(t * 0.3)
        R = rot_matrix(rx, ry, rz)

        # ---- animacao do Anna: abertura sincronizada com a flor + abraco ---
        # O abraco comeca quando a flor ja esta bem aberta (bloom > 0.6)
        # e dura ~4 segundos para completar o "abraco"
        anna_bloom = np.clip((bloom - 0.15) / 0.85, 0.0, 1.0)  # comeca um pouco antes da flor
        hug_progress = np.clip((bloom - 0.55) / 0.45, 0.0, 1.0)  # abraco comeca no meio da floração

        # ---- posicoes e normais de cada parte ----
        Pp, Np = animate_petals(self.petals, bloom, t)
        plant = self.plant
        if show_anna:
            Pa, Na, bra = anna_cloud(t, self.U, self.V, self.aspect, bloom=anna_bloom, hug=hug_progress)
        else:
            Pa = np.zeros((0, 3)); Na = np.zeros((0, 3)); bra = np.zeros(0)
        n_anna = Pa.shape[0]

        P = np.concatenate([Pp, plant["disc_p"], plant["stem_p"], plant["leaf_p"], Pa], axis=0)
        N = np.concatenate([Np, plant["disc_n"], plant["stem_n"], plant["leaf_n"], Na], axis=0)

        # ---- uma unica passada de camera + iluminacao ----
        Pr = P @ R.T
        Nr = N @ R.T
        nn = np.linalg.norm(Nr, axis=1) + 1e-9
        Nr = Nr / nn[:, None]
        shade = np.clip(0.34 + 0.76 * np.abs(Nr @ LIGHT_DIR), 0.12, 1.0)

        n0 = 0
        n1 = self.n_petal
        n2 = n1 + self.n_disc
        n3 = n2 + self.n_stem
        n4 = n3 + self.n_leaf
        n5 = n4 + n_anna

        s_pet = shade[n0:n1]
        s_disc = shade[n1:n2]
        s_stem = shade[n2:n3]
        s_leaf = shade[n3:n4]
        s_anna = shade[n4:n5]

        # ---- cores e densidade de caracteres por parte ----
        color = np.zeros((P.shape[0], 3), dtype=np.float64)
        charf = np.zeros(P.shape[0], dtype=np.float64)

        # petalas (gradiente laranja->amarelo)
        pv_ = self.petals["v"]
        pu_ = self.petals["u"][:, None]
        psh = s_pet * (1.0 - 0.32 * pv_) * (0.85 + 0.2 * self.petals["u"])
        c_base = np.array([242, 152, 30]); c_mid = np.array([255, 212, 62])
        c_tip = np.array([255, 252, 195])
        grad_pet = np.where(pu_ < 0.5, c_base + (c_mid - c_base) * (pu_ / 0.5),
                            c_mid + (c_tip - c_mid) * ((pu_ - 0.5) / 0.5))
        color[n0:n1] = grad_pet * psh[:, None]
        charf[n0:n1] = np.clip(0.45 + 0.55 * psh, 0.0, 1.0)

        # disco (chocolate escuro, sementes)
        pr_ = self.plant["disc_rn"][:, None]
        sd_ = self.plant["disc_seed"][:, None]
        c_in = np.array([15, 9, 2]); c_out = np.array([82, 56, 17])
        color[n1:n2] = (c_in + (c_out - c_in) * (pr_ ** 1.8)) * (0.5 + 0.75 * sd_) * s_disc[:, None]
        charf[n1:n2] = s_disc * 0.5

        # caule
        sl_ = self.plant["stem_len"][:, None]
        color[n2:n3] = (self._c_stem_a + (self._c_stem_b - self._c_stem_a) * sl_) * s_stem[:, None]
        charf[n2:n3] = s_stem

        # folhas (nervura central mais clara)
        lu_ = self.plant["leaf_u"][:, None]
        vein = 1.0 + 0.45 * np.exp(-((lu_ - 0.5) ** 2) / 0.02)
        color[n3:n4] = np.clip(
            (self._c_leaf_a + (self._c_leaf_b - self._c_leaf_a) * lu_) * s_leaf[:, None] * vein,
            0, 255)
        charf[n3:n4] = s_leaf

        # anna (dourado, quase autoiluminado = legivel)
        if n_anna:
            val = np.clip(0.72 + 0.4 * s_anna, 0.0, 1.0) * (0.82 + 0.18 * bra)
            color[n4:n5] = self._GOLD[None, :] * val[:, None]
            charf[n4:n5] = np.clip(0.84 + 0.16 * s_anna, 0.0, 1.0)

        # ---- projecao FISHEYE equidistante ----
        zc = Pr[:, 2] + self.cam_dist
        keep = zc > 0.3
        xc = Pr[:, 0][keep]
        yc = Pr[:, 1][keep]
        zcc = zc[keep]
        color = color[keep]
        charf = charf[keep]
        near = -zcc

        r2 = np.sqrt(xc * xc + yc * yc)
        theta = np.arctan2(r2, zcc)
        rs = self.focal * theta
        dr = r2 + 1e-9
        cx0 = sw * 0.5
        cy0 = sh * 0.44
        sx = cx0 + rs * xc / dr
        sy = cy0 - rs * yc / dr

        # fog axial suave
        fog = np.clip(1.08 - 0.05 * (zcc - self.cam_dist), 0.62, 1.0)
        color = np.clip(color * fog[:, None], 0, 255)

        # ---- distorcao de tela ----
        if warp:
            sx = sx + WARP_AMP * np.sin(sy * 0.013 + t * 1.6) + WARP_AMP2 * np.sin(sy * 0.006 - t * 0.8)
            sy = sy + WARP_AMP * np.sin(sx * 0.011 - t * 1.3) + WARP_AMP2 * np.sin(sx * 0.005 + t * 1.0)

        cx = (sx / r.adv).astype(np.int64)
        cy = (sy / r.line).astype(np.int64)
        inside = (cx >= 0) & (cx < cols) & (cy >= 0) & (cy < rows)
        cx = cx[inside]; cy = cy[inside]; near = near[inside]
        col_i = color[inside]; ch_i = charf[inside]
        idx = cy * cols + cx

        # ---- z-buffer ----
        self.zbuf[:] = -1e9
        np.maximum.at(self.zbuf, idx, near)
        win = near >= self.zbuf[idx] - 1e-6

        r.char_idx[:] = 0
        r.color[:] = 0
        ci = np.clip((ch_i[win] * (r.n - 1) + 0.5).astype(np.int64), 0, r.n - 1)
        r.char_idx.ravel()[idx[win]] = ci
        r.color.reshape(-1, 3)[idx[win]] = col_i[win].astype(np.uint8)

        # ---- compoe ----
        # (sem screen.fill: o blit_array ja cobre a tela inteira)
        r.compose(screen)
        pygame.display.flip()


# =========================================================
# LOOP PRINCIPAL
# =========================================================
def main():
    ap = argparse.ArgumentParser(description="Girassol ASCII 3D (fisheye) + 'Anna' dourado.")
    ap.add_argument("--width", type=int, default=WIDTH)
    ap.add_argument("--height", type=int, default=HEIGHT)
    ap.add_argument("--font-size", type=int, default=FONT_SIZE)
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--duration", type=float, default=BLOOM_DURATION)
    ap.add_argument("--text", default=TEXT)
    ap.add_argument("--preview", metavar="DIR", default=None,
                    help="Renderiza frames para PNG em DIR (sem abrir janela).")
    ap.add_argument("--times", default="0,2,4,6,8,10,12",
                    help="Tempos (s) para os frames de preview, separados por virgula.")
    args = ap.parse_args()

    preview = args.preview is not None
    if preview:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

    pygame.init()
    renderer = AsciiRenderer(args.width, args.height, args.font_size)
    # vsync alinha o flip ao refresh do monitor, evitando "piscadas" de
    # quadro (pequenas travadas) num display de 60 Hz a 30 fps.
    try:
        screen = pygame.display.set_mode((renderer.sw, renderer.sh), vsync=1)
    except (TypeError, pygame.error):
        screen = pygame.display.set_mode((renderer.sw, renderer.sh))
    pygame.display.set_caption("bloom_anna.py — girassol ASCII 3D (fisheye) + 'Anna'")
    scene = Scene(renderer, args.text)

    if preview:
        os.makedirs(args.preview, exist_ok=True)
        times = [float(x) for x in args.times.split(",") if x.strip()]
        for t in times:
            raw = min(1.0, t / args.duration)
            bloom = 1.0 - (1.0 - raw) ** 3
            scene.render(screen, t, bloom)
            out = os.path.join(args.preview, f"frame_{t:05.1f}.png")
            pygame.image.save(screen, out)
            print("salvo:", out)
        pygame.quit()
        return

    clock = pygame.time.Clock()
    start_ticks = pygame.time.get_ticks()
    running, paused = True, False
    warp, show_anna = True, True
    elapsed = 0.0

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_r:
                    start_ticks = pygame.time.get_ticks()
                    elapsed = 0.0
                elif event.key == pygame.K_a:
                    show_anna = not show_anna
                elif event.key == pygame.K_w:
                    warp = not warp
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                    if not paused:
                        start_ticks = pygame.time.get_ticks() - int(elapsed * 1000)

        if not paused:
            elapsed = (pygame.time.get_ticks() - start_ticks) / 1000.0

        raw = min(1.0, elapsed / args.duration)
        bloom = 1.0 - (1.0 - raw) ** 3

        scene.render(screen, elapsed, bloom, warp=warp, show_anna=show_anna)
        clock.tick(args.fps)

    pygame.quit()


if __name__ == "__main__":
    main()