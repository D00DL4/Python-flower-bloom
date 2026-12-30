#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bloom_anna.py
=============
Um GIRASSOL 3D desabrochando, renderizado como ASCII de alta resolucao com
pygame + numpy, com o nome "Anna" em rosa ondulando e se distorcendo ao redor
de tudo.

Destaques
---------
* Girassol: petalas douradas (2 camadas) + disco central com espiral de
  sementes (filotaxia, angulo de ouro 137.5 graus).
* Abertura organica "tipo asa": cada petala tem ATRASO e tremor proprios, entao
  algumas se movem antes das outras -- nada de movimento 100% regular.
* A flor e a protagonista; o "Anna" (rosa quente) envolve como uma moldura.
* Z-buffer ASCII, iluminacao difusa, distorcao de tela por ondas e glow.
* Render rapido: atlas de glifos + composicao vetorizada em numpy.

Controles
---------
  ESC / Q : sair            R : reiniciar o desabrochar
  A       : liga/desliga "Anna"     W : liga/desliga a distorcao de tela
  ESPACO  : pausa

Uso
---
  python3 bloom_anna.py
  python3 bloom_anna.py --width 1600 --height 900 --font-size 12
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
WIDTH, HEIGHT = 1280, 720      # resolucao desejada (ajustada ao tamanho da celula)
FPS = 30
FONT_SIZE = 11                 # menor = mais "pixels" ASCII (mais pesado)
BLOOM_DURATION = 7.0           # segundos ate o girassol abrir totalmente
TEXT = "Anna"                  # o nome estilizado

# Direcao da luz (normalizada)
LIGHT_DIR = np.array([0.35, -0.5, 0.79], dtype=np.float64)
LIGHT_DIR /= np.linalg.norm(LIGHT_DIR)

# Rampa de luminosidade ASCII (do mais escuro ao mais denso)
ASCII_RAMP = " .,:;-=+*#%@"

# Distorcao de tela (campo de ondas que deforma o conjunto)
WARP_AMP = 6.0                 # amplitude em pixels (deslocamento principal)
WARP_AMP2 = 12.0               # amplitude secundaria (ondas lentas)

# Brilho (bloom) aplicado a imagem final para dar profundidade
GLOW = 0.7                     # 0 desliga

# Fatores de camera (girassol como protagonista)
FOCAL_FACTOR = 0.95            # focal = FOCAL_FACTOR * altura
CAM_DIST = 5.0                 # distancia da camera (maior = menos perspectiva)

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))   # angulo de ouro (~137.5 graus)


# =========================================================
# UTILITARIOS MATEMATICOS
# =========================================================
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


def rot_matrix(rx, ry, rz):
    """Matriz de rotacao 3x3 (ordem Z*Y*X)."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def hsv_to_rgb(h, s, v):
    """HSV -> RGB vetorizado. h em voltas (0..1), s/v em 0..1."""
    h = np.mod(h, 1.0)
    i = np.floor(h * 6.0)
    f = h * 6.0 - i
    i = i.astype(np.int64) % 6
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [v, q, p, p, t, v])
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [t, v, v, q, p, p])
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, float(t)))
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


# =========================================================
# GIRASSOL (malha 3D animada por petala)
# =========================================================
def sunflower_mesh(seed=7):
    """
    Constroi a malha base do girassol. Guarda, por ponto, tudo que e' preciso
    para animar depois: coordenadas locais, normal, azimute, coordenadas da
    petala (u ao longo, v atraves), e parametros de movimento (atraso, tremor).

    kind: 0 = petala, 1 = disco central.
    """
    rng = np.random.default_rng(seed)

    lx, ly, lz = [], [], []
    nx, ny, nz = [], [], []
    az, uu, vv, kind, pid = [], [], [], [], []
    t0, t1, ph, delay, famp, ffreq = [], [], [], [], [], []
    seedv = []

    # (n_petalas, escala, tilt_fechado, tilt_aberto, fase_az, u_steps, v_steps, raio_base)
    layers = [
        (11, 0.88, 1.05, 0.12, 0.00, 12, 14, 0.76),   # petalas internas
        (17, 1.45, 1.25, 0.14, 0.30, 16, 18, 0.78),   # petalas externas (longas)
    ]
    petal_id = 0
    for count, scale, tc, to, phase, us, vs, r0 in layers:
        for i in range(count):
            azi = (2.0 * math.pi * i) / count + phase
            # aleatoriedade por petala -> movimento nao 100% regular
            d = float(rng.uniform(0.0, 0.45))       # atraso na abertura
            amp = float(rng.uniform(0.06, 0.16))    # amplitude do tremor (asa)
            frq = float(rng.uniform(0.6, 1.7))      # frequencia do tremor
            pph = float(rng.uniform(0.0, 2.0 * math.pi))
            for ui in range(us):
                u = ui / (us - 1)
                width = 0.13 * scale * math.sin(u * math.pi) ** 0.5
                for vi in range(vs):
                    v = (vi / (vs - 1)) * 2.0 - 1.0
                    px = v * width
                    py = r0 + u * scale               # comeca na borda do disco
                    # leve concha + ondulacao da borda
                    pz = ((1.0 - v * v) * 0.05 * scale
                          - (u * u) * 0.05 * scale
                          + 0.018 * scale * math.sin(v * math.pi * 2.0) * u)
                    lx.append(px); ly.append(py); lz.append(pz)
                    nx.append(-v * 0.6); ny.append(-0.22 * u); nz.append(0.9)
                    az.append(azi)
                    uu.append(u); vv.append(abs(v)); kind.append(0); pid.append(petal_id)
                    t0.append(tc); t1.append(to); ph.append(pph)
                    delay.append(d); famp.append(amp); ffreq.append(frq)
                    seedv.append(0.0)
            petal_id += 1

    # Disco central com filotaxia (espiral de sementes)
    N = 3600
    R = 0.82
    for i in range(N):
        r = R * math.sqrt((i + 0.5) / N)
        a = i * GOLDEN
        px = r * math.cos(a)
        py = r * math.sin(a)
        pz = 0.15 * (1.0 - (r / R) ** 2)          # domo suave
        lx.append(px); ly.append(py); lz.append(pz)
        nrm = np.array([px * 0.5, py * 0.5, 1.0])
        nrm /= np.linalg.norm(nrm)
        nx.append(nrm[0]); ny.append(nrm[1]); nz.append(nrm[2])
        az.append(0.0)
        uu.append(r / R)                          # r_norm (0 centro -> 1 borda)
        vv.append(0.0); kind.append(1); pid.append(-1)
        t0.append(0.0); t1.append(0.0); ph.append(a)
        delay.append(0.0); famp.append(0.0); ffreq.append(0.0)
        # padrao de "sementes" ao longo da espiral
        seedv.append(0.5 + 0.5 * math.sin(i * 0.55))

    f = lambda a: np.asarray(a, dtype=np.float64)
    return {
        "lx": f(lx), "ly": f(ly), "lz": f(lz),
        "nx": f(nx), "ny": f(ny), "nz": f(nz),
        "az": f(az), "u": f(uu), "v": f(vv),
        "kind": np.asarray(kind, dtype=np.int8), "pid": np.asarray(pid, dtype=np.int64),
        "t0": f(t0), "t1": f(t1), "ph": f(ph),
        "delay": f(delay), "famp": f(famp), "ffreq": f(ffreq),
        "seed": f(seedv),
    }


def animate_sunflower(m, bloom, t):
    """
    Aplica a animacao de abertura + tremor "de asa" a malha e devolve
    (posicoes (N,3), normais (N,3)) no espaco local.
    """
    # abertura com atraso por petala (stagger) + easing
    d = m["delay"]
    pb = np.clip((bloom - d) / (1.0 - d + 1e-6), 0.0, 1.0)
    pb = pb * pb * (3.0 - 2.0 * pb)                       # smoothstep

    tilt = m["t0"] + (m["t1"] - m["t0"]) * pb

    # tremor tipo asa: mais forte na ponta e depois que a petala abriu
    flut = (m["famp"] * np.sin(t * m["ffreq"] + m["ph"])
            * (0.25 + 0.75 * pb) * (0.3 + 0.7 * m["u"]))
    flut += 0.03 * np.sin(t * 0.5 + m["ph"] * 0.5)        # respiracao lenta
    tilt = tilt + flut

    # rotacao sobre X por -tilt (por ponto)
    c, s = np.cos(tilt), np.sin(tilt)
    y1 = m["ly"] * c + m["lz"] * s
    z1 = -m["ly"] * s + m["lz"] * c
    x1 = m["lx"]
    ny1 = m["ny"] * c + m["nz"] * s
    nz1 = -m["ny"] * s + m["nz"] * c
    nx1 = m["nx"]

    # rotacao sobre Z pelo azimute (com leve torcao organica)
    az = m["az"] + 0.05 * np.sin(t * 0.8 + m["ph"])
    ca, sa = np.cos(az), np.sin(az)
    X = x1 * ca - y1 * sa
    Y = x1 * sa + y1 * ca
    Z = z1
    NX = nx1 * ca - ny1 * sa
    NY = nx1 * sa + ny1 * ca
    NZ = nz1

    return (np.stack([X, Y, Z], axis=1),
            np.stack([NX, NY, NZ], axis=1))


# =========================================================
# TEXTO "Anna" -> ANEIS 3D que giram e ondulam (rosa)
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


# Cada anel: (raio, altura, tilt_x, tilt_z, velocidade_giro, fase, matiz_base, repeticoes)
# Matiz ~0.93-0.96 = rosa quente, para combinar com o girassol.
ANNA_LAYERS = [
    (2.25, 0.72, 0.00, 0.00, 0.40, 0.0, 0.95, 4),
    (2.72, 0.60, 1.22, 0.00, -0.28, 1.7, 0.93, 4),
]


def anna_cloud(t, U, V, B, aspect):
    """Constroi a nuvem de pontos do texto em aneis 3D ondulantes."""
    if U.size == 0:
        z = np.zeros((0, 3))
        return z, z, np.zeros(0)

    p = (U + 0.5)
    pos_list, nor_list, hue_list = [], [], []

    for (R, Hs, tx, tz, spin, ph, hue0, K) in ANNA_LAYERS:
        ks = np.arange(K)
        A = ((p[None, :] + ks[:, None]) / K) * (2.0 * math.pi) + spin * t + ph
        Vr = np.broadcast_to(V[None, :], A.shape)
        Br = np.broadcast_to(B[None, :], A.shape)

        # ondulacao (vertex-shader style)
        Aw = A + 0.10 * np.sin(t * 0.7 + Vr * 2.6 + ph) + 0.04 * np.sin(t * 1.3 + A * 1.5)
        rad = R * (1.0 + 0.05 * np.sin(A * 2.0 + t * 1.1 + ph))

        x = np.cos(Aw) * rad
        z = np.sin(Aw) * rad
        y = Vr * Hs + 0.06 * np.sin(A * 2.2 + t * 0.9 + ph) + 0.04 * np.sin(t * 1.5 + ph)

        nx, ny, nz = np.cos(Aw), np.zeros_like(Aw), np.sin(Aw)
        if tx or tz:
            x, y, z = rot3v(x, y, z, tx, 0.0, tz)
            nx, ny, nz = rot3v(nx, ny, nz, tx, 0.0, tz)
        nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
        nx, ny, nz = nx / nn, ny / nn, nz / nn

        # matiz rosa com leve variacao
        hue = hue0 + 0.035 * np.sin(A * 1.6 + t * 0.7 + ph)

        pos_list.append(np.stack([x.ravel(), y.ravel(), z.ravel()], axis=-1))
        nor_list.append(np.stack([nx.ravel(), ny.ravel(), nz.ravel()], axis=-1))
        hue_list.append(hue.ravel())

    return (np.concatenate(pos_list, axis=0),
            np.concatenate(nor_list, axis=0),
            np.concatenate(hue_list, axis=0))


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
        glyphs = self.atlas[self.char_idx]
        col = self.color.astype(np.uint16)
        tinted = (glyphs.astype(np.uint16) * col[:, :, None, None, :]) // 255
        frame = tinted.astype(np.uint8).transpose(1, 3, 0, 2, 4).reshape(
            self.sw, self.sh, 3
        )
        surfarray.blit_array(screen, frame)

        # Glow rapido (reduz, escurece, re-expande) -- tudo em C.
        if GLOW > 0.0:
            sw6, sh6 = max(1, self.sw // 6), max(1, self.sh // 6)
            small = pygame.transform.smoothscale(screen, (sw6, sh6))
            g = int(GLOW * 255)
            small.fill((g, g, g), special_flags=pygame.BLEND_RGB_MULT)
            glow = pygame.transform.smoothscale(small, (self.sw, self.sh))
            screen.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


# =========================================================
# CENA / RENDER
# =========================================================
class Scene:
    def __init__(self, renderer, text=TEXT):
        self.r = renderer
        self.mesh = sunflower_mesh()

        # Amostras do texto "Anna" (fonte grande e pesada)
        big_path = pygame.font.match_font("dejavusansmonobold") or renderer._find_font()
        big = pygame.font.Font(big_path, 150)
        self.U, self.V, self.B, self.aspect = sample_text(text, big, step=3)

        self.focal = FOCAL_FACTOR * renderer.sh
        self.cam_dist = CAM_DIST
        self.zbuf = np.full(renderer.cols * renderer.rows, -1e9, dtype=np.float64)

    def render(self, screen, t, bloom, warp=True, show_anna=True):
        r = self.r
        cols, rows = r.cols, r.rows
        sw, sh = r.sw, r.sh

        # ---- camera (girassol quase de frente, com leve balanco) ----
        rx = 0.16 + 0.05 * math.sin(t * 0.5)
        ry = 0.30 * math.sin(t * 0.18) + 0.08 * math.sin(t * 0.5)
        rz = 0.04 * math.sin(t * 0.3)
        R = rot_matrix(rx, ry, rz)

        # ---- girassol animado ----
        Pfl, Nfl = animate_sunflower(self.mesh, bloom, t)

        # ---- anna ----
        if show_anna:
            Pa, Na, huea = anna_cloud(t, self.U, self.V, self.B, self.aspect)
        else:
            Pa, Na, huea = (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0))

        P = np.concatenate([Pfl, Pa], axis=0)
        N = np.concatenate([Nfl, Na], axis=0)
        n_flower = Pfl.shape[0]
        n_anna = Pa.shape[0]

        # ---- transforma para o espaco da camera ----
        Pr = P @ R.T
        Nr = N @ R.T
        depth = self.cam_dist - Pr[:, 2]

        # ---- iluminacao difusa ----
        nn = np.linalg.norm(Nr, axis=1) + 1e-9
        Nr = Nr / nn[:, None]
        diff = np.abs(Nr @ LIGHT_DIR)
        shade = np.clip(0.35 + 0.75 * diff, 0.15, 1.0)
        fog = np.clip(1.15 - 0.05 * depth, 0.6, 1.0)
        shade_f = shade * fog

        # ---- cores ----
        color = np.zeros((P.shape[0], 3), dtype=np.float64)
        charf = np.zeros(P.shape[0], dtype=np.float64)

        if n_flower:
            m = self.mesh
            pet = m["kind"] == 0
            sh_fl = shade_f[:n_flower]
            # fator de definicao das petalas: bordas/base um pouco mais escuras
            def_pet = (1.0 - 0.38 * m["v"]) * (0.82 + 0.22 * m["u"])
            petal_shade = sh_fl * def_pet
            # gradiente do girassol: laranja (base) -> amarelo (ponta)
            c_base = np.array([240, 150, 30]); c_mid = np.array([255, 210, 60])
            c_tip = np.array([255, 252, 190])
            pu = m["u"][:, None]                  # 0 (base) -> 1 (ponta)
            grad = np.where(pu < 0.5, c_base + (c_mid - c_base) * (pu / 0.5),
                            c_mid + (c_tip - c_mid) * ((pu - 0.5) / 0.5))
            # disco central: chocolate bem escuro, com sementes e borda mais clara
            c_in = np.array([14, 8, 2]); c_out = np.array([74, 50, 15])
            pr = m["u"][:, None]
            cen_col = (c_in + (c_out - c_in) * (pr ** 1.8)) * (0.5 + 0.75 * m["seed"][:, None])
            color[:n_flower] = np.where(pet[:, None],
                                        grad * petal_shade[:, None],
                                        cen_col * sh_fl[:, None])
            # densidade de caracteres: petalas densas (brilhantes), disco esparso (escuro)
            charf[:n_flower] = np.where(pet,
                                        np.clip(0.45 + 0.55 * petal_shade, 0.0, 1.0),
                                        sh_fl * 0.45)

        if n_anna:
            s = n_flower
            val = np.clip(0.5 + 0.6 * shade_f[s:], 0.0, 1.0) * (0.48 + 0.4 * bloom)
            rgb = hsv_to_rgb(huea, 0.48, val)
            color[s:] = rgb * 255.0
            charf[s:] = np.clip(0.55 + 0.4 * shade_f[s:], 0.0, 1.0)

        # ---- projeta ----
        keep = depth > 0.35
        Pr = Pr[keep]
        depth = depth[keep]
        color = color[keep]
        charf = charf[keep]

        proj = self.focal / depth
        sx = Pr[:, 0] * proj + sw * 0.5
        sy = -Pr[:, 1] * proj + sh * 0.52

        # ---- centraliza o girassol (compensa a assimetria da perspectiva) ----
        nf = int(np.count_nonzero(keep[:n_flower])) if n_flower else 0
        if nf > 4:
            sx -= 0.5 * (sx[:nf].min() + sx[:nf].max()) - sw * 0.5
            sy -= 0.5 * (sy[:nf].min() + sy[:nf].max()) - sh * 0.5

        # ---- distorcao de tela (campo de ondas) ----
        if warp:
            sx = sx + WARP_AMP * np.sin(sy * 0.013 + t * 1.6) + \
                 WARP_AMP2 * np.sin(sy * 0.006 - t * 0.8)
            sy = sy + WARP_AMP * np.sin(sx * 0.011 - t * 1.3) + \
                 WARP_AMP2 * np.sin(sx * 0.005 + t * 1.0)

        cx = (sx / r.adv).astype(np.int64)
        cy = (sy / r.line).astype(np.int64)
        inside = (cx >= 0) & (cx < cols) & (cy >= 0) & (cy < rows)
        cx, cy = cx[inside], cy[inside]
        z = (self.cam_dist - depth)[inside]      # maior = mais perto
        col_i = color[inside]
        ch_i = charf[inside]
        idx = cy * cols + cx

        # ---- z-buffer (vetorizado) ----
        self.zbuf[:] = -1e9
        np.maximum.at(self.zbuf, idx, z)
        win = z >= self.zbuf[idx] - 1e-6

        r.char_idx[:] = 0
        r.color[:] = 0
        ci = np.clip((ch_i[win] * (r.n - 1) + 0.5).astype(np.int64), 0, r.n - 1)
        r.char_idx.ravel()[idx[win]] = ci
        r.color.reshape(-1, 3)[idx[win]] = col_i[win].astype(np.uint8)

        # ---- compoe ----
        screen.fill((0, 0, 0))
        r.compose(screen)
        pygame.display.flip()


# =========================================================
# LOOP PRINCIPAL
# =========================================================
def main():
    ap = argparse.ArgumentParser(description="Girassol ASCII 3D com o nome Anna ondulando ao redor.")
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
    screen = pygame.display.set_mode((renderer.sw, renderer.sh))
    pygame.display.set_caption("bloom_anna.py — girassol ASCII 3D + 'Anna' ondulando")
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
