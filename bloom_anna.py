#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bloom_anna.py
=============
Uma flor 3D desabrochando, renderizada como ASCII de alta resolucao com pygame +
numpy, tendo o nome "Anna" estilizado girando, ondulando e se distorcendo ao
redor de tudo.

Como funciona (resumo)
----------------------
1. A flor e uma malha parametrica de petalas (varias camadas) + miolo. O parametro
   `bloom` (0 = botao fechado, 1 = flor aberta) e' linear na geometria, entao a
   malha e' pre-computada nos dois extremos e interpolada por frame (rapido).
2. O nome "Anna" e' rasterizado uma vez, amostrado em pontos e replicado em
   ANEIS 3D que envolvem a flor. Cada anel gira e ondula com sin/cos(tempo,posicao)
   (estilo vertex shader), entao o texto se move e se distorce ao redor de tudo.
3. Tudo passa por um z-buffer ASCII: cada celula guarda o caractere do ponto mais
   proximo, com iluminacao difusa e cor.
4. A imagem final ainda recebe uma DISTORCAO de tela (campo de ondas) que faz o
   conjunto "respirar" e deformar.
5. Render rapido: atlas de glifos + composicao vetorizada em numpy.

Inspirado em bloom3d.py (flor ASCII 3D), em efeitos demoscene de "text tunnel"
(字の隧道) e em renderizadores ASCII com atlas de glifos.

Controles
---------
  ESC / Q : sair          R : reiniciar o desabrochar
  A       : liga/desliga "Anna"      W : liga/desliga a distorcao de tela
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
BLOOM_DURATION = 6.0           # segundos ate a flor abrir totalmente
TEXT = "Anna"                  # o nome estilizado

# Direcao da luz (normalizada)
LIGHT_DIR = np.array([0.35, -0.55, 0.76], dtype=np.float64)
LIGHT_DIR /= np.linalg.norm(LIGHT_DIR)

# Rampa de luminosidade ASCII (do mais escuro ao mais denso)
ASCII_RAMP = " .,:;-=+*#%@"

# Distorcao de tela (campo de ondas que deforma o conjunto)
WARP_AMP = 9.0                 # amplitude em pixels (deslocamento principal)
WARP_AMP2 = 17.0               # amplitude secundaria (ondas lentas)

# Brilho (bloom) aplicado a imagem final para dar profundidade
GLOW = 0.75                    # 0 desliga

# Fatores de camera
FOCAL_FACTOR = 2.0             # focal = FOCAL_FACTOR * altura
CAM_DIST = 4.8                 # distancia inicial da camera (maior = menos perspectiva)


# =========================================================
# UTILITARIOS MATEMATICOS
# =========================================================
def rot3(x, y, z, rx, ry, rz):
    """Rotacao escalar (mesma convencao do bloom3d.py)."""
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
    """Matriz de rotacao 3x3 equivalente a rot3 (ordem Z*Y*X)."""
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
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def petal_color(shade, radius_norm, is_core=False):
    """Paleta da flor (rosa/dourado) em funcao da luz e do raio."""
    if is_core:
        return lerp_color((90, 50, 15), (255, 220, 110), shade)
    dark = lerp_color((75, 18, 45), (165, 55, 110), radius_norm)
    mid = lerp_color((220, 95, 150), (255, 185, 215), radius_norm)
    hi = lerp_color((255, 195, 220), (255, 245, 250), radius_norm)
    if shade < 0.55:
        return lerp_color(dark, mid, shade / 0.55)
    return lerp_color(mid, hi, (shade - 0.55) / 0.45)


# =========================================================
# FLOR (malha 3D em ASCII)
# =========================================================
def flower_cloud(bloom):
    """
    Gera a nuvem de pontos da flor para um dado `bloom`.
    Retorna (pos (N,3), normal (N,3), r_norm (N,), is_core (N,)).
    """
    pos, nor, rn, ic, vn = [], [], [], [], []

    # (n_petalas, escala, inclinacao_fechada, inclinacao_aberta, fase, u_steps, v_steps)
    # inclinacao grande = petala dobrada (botao fechado); pequena = petala espalhada (aberta)
    layers = [
        (5, 0.48, 1.05, 0.25, 0.00, 14, 16),
        (7, 0.72, 1.20, 0.38, 0.45, 16, 18),
        (9, 0.96, 1.32, 0.52, 0.22, 18, 22),
        (11, 1.18, 1.45, 0.66, 0.60, 18, 24),
    ]

    for count, scale, ang_closed, ang_open, phase, u_steps, v_steps in layers:
        tilt = ang_closed + (ang_open - ang_closed) * bloom
        for i in range(count):
            az = (2.0 * math.pi * i) / count + phase
            for ui in range(u_steps):
                u = ui / (u_steps - 1)                     # 0 (base) -> 1 (ponta)
                width = 0.36 * scale * math.sin(u * math.pi) ** 0.72
                for vi in range(v_steps):
                    v = (vi / (v_steps - 1)) * 2.0 - 1.0   # -1 -> 1
                    px = v * width
                    py = u * scale
                    cup = (1.0 - v * v) * 0.11 * scale * (1.0 - 0.35 * bloom)
                    curl = (u * u) * 0.24 * scale * (0.25 + 0.75 * bloom)
                    ripple = 0.025 * scale * math.sin(v * math.pi * 2.5) * u
                    pz = cup - curl + ripple
                    nx, ny, nz = -v * 0.55, -0.35 * u, 0.85
                    px, py, pz = rot3(px, py, pz, -tilt, 0.0, 0.0)
                    nx, ny, nz = rot3(nx, ny, nz, -tilt, 0.0, 0.0)
                    px, py, pz = rot3(px, py, pz, 0.0, 0.0, az)
                    nx, ny, nz = rot3(nx, ny, nz, 0.0, 0.0, az)
                    pos.append((px, py, pz))
                    nor.append((nx, ny, nz))
                    rn.append(u)
                    ic.append(False)
                    vn.append(abs(v))

    # Miolo / estames
    for ri in range(5):
        r = 0.04 + 0.055 * ri
        n_pts = 8 + ri * 6
        for j in range(n_pts):
            a = (2.0 * math.pi * j) / n_pts + ri * 0.3
            px = math.cos(a) * r
            py = math.sin(a) * r
            pz = 0.12 - 0.02 * ri + 0.04 * math.sin(a * 3.0) * (0.3 + 0.7 * bloom)
            n = np.array([px * 0.6, py * 0.6, 1.0])
            n /= np.linalg.norm(n)
            pos.append((px, py, pz))
            nor.append(tuple(n))
            rn.append(1.0)
            ic.append(True)
            vn.append(0.0)

    return (
        np.asarray(pos, dtype=np.float64),
        np.asarray(nor, dtype=np.float64),
        np.asarray(rn, dtype=np.float64),
        np.asarray(ic, dtype=bool),
        np.asarray(vn, dtype=np.float64),
    )


# =========================================================
# TEXTO "Anna" -> ANEIS 3D que giram e ondulam
# =========================================================
def sample_text(text, font, step=3, threshold=60):
    """
    Rasteriza `text` e amostra pontos de tinta.
    Retorna (u, v, brilho, aspecto), com u,v normalizados em ~[-0.5, 0.5]
    (v para cima) e aspecto = largura/altura do texto.
    """
    surf = font.render(text, True, (255, 255, 255), (0, 0, 0))
    arr = surfarray.array3d(surf)          # (w, h, 3)
    lum = arr[:, :, 0].astype(np.float64)  # branco sobre preto -> canal R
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


# Cada anel: (raio, altura, tilt_x, tilt_z, velocidade_giro, fase, matiz_base, repeticoes|0=auto)
# Os raios ficam FORA da flor (~1.2) para os aneis envolverem tudo sem esconder o miolo.
ANNA_LAYERS = [
    (1.70, 0.62, 0.00, 0.00, 0.45, 0.0, 0.56, 5),
    (2.15, 0.82, 1.30, 0.00, -0.30, 1.7, 0.64, 4),
    (2.62, 0.66, 0.70, 0.80, 0.22, 3.1, 0.72, 4),
]


def anna_cloud(t, U, V, B, aspect):
    """Constroi a nuvem de pontos do texto em aneis 3D ondulantes."""
    if U.size == 0:
        z = np.zeros((0, 3))
        return z, z, np.zeros(0)

    p = (U + 0.5)  # 0..1 ao longo da largura do texto
    pos_list, nor_list, hue_list = [], [], []

    for (R, Hs, tx, tz, spin, ph, hue0, Kfix) in ANNA_LAYERS:
        text_world_w = max(1e-3, Hs * aspect)
        K = Kfix if Kfix > 0 else max(2, int(round(2.0 * math.pi * R / (text_world_w * 1.12))))
        ks = np.arange(K)

        # angulo ao redor do anel (texto replicado K vezes) + giro no tempo
        A = ((p[None, :] + ks[:, None]) / K) * (2.0 * math.pi) + spin * t + ph
        Vr = np.broadcast_to(V[None, :], A.shape)
        Br = np.broadcast_to(B[None, :], A.shape)

        # ondulacao: o angulo e o raio "respiram" (vertex-shader style)
        Aw = A + 0.09 * np.sin(t * 0.7 + Vr * 2.6 + ph) + 0.04 * np.sin(t * 1.3 + A * 1.5)
        rad = R * (1.0 + 0.05 * np.sin(A * 2.0 + t * 1.1 + ph))

        x = np.cos(Aw) * rad
        z = np.sin(Aw) * rad
        y = Vr * Hs + 0.06 * np.sin(A * 2.2 + t * 0.9 + ph) + 0.04 * np.sin(t * 1.5 + ph)

        # normal "para fora" do anel (antes do tilt)
        nx, ny, nz = np.cos(Aw), np.zeros_like(Aw), np.sin(Aw)

        # inclina o anel inteiro (giroscopio de "Anna")
        if tx or tz:
            x, y, z = rot3v(x, y, z, tx, 0.0, tz)
            nx, ny, nz = rot3v(nx, ny, nz, tx, 0.0, tz)

        nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
        nx, ny, nz = nx / nn, ny / nn, nz / nn

        # matiz varia com o angulo e o tempo (paleta fria: ciano -> azul -> violeta)
        hue = hue0 + 0.07 * np.sin(A * 1.6 + t * 0.7 + ph) + 0.03 * np.sin(t * 0.5 + ph)

        pos_list.append(np.stack([x.ravel(), y.ravel(), z.ravel()], axis=-1))
        nor_list.append(np.stack([nx.ravel(), ny.ravel(), nz.ravel()], axis=-1))
        hue_list.append(hue.ravel())

    return (
        np.concatenate(pos_list, axis=0),
        np.concatenate(nor_list, axis=0),
        np.concatenate(hue_list, axis=0),
    )


# =========================================================
# RENDERIZADOR ASCII
# =========================================================
class AsciiRenderer:
    def __init__(self, width, height, font_size):
        pygame.font.init()
        path = self._find_font()
        self.font = pygame.font.Font(path, font_size)
        self.adv = max(1, self.font.size("M")[0])   # largura da celula (px)
        self.line = max(1, self.font.get_linesize())  # altura da celula (px)
        self.cols = max(1, width // self.adv)
        self.rows = max(1, height // self.line)
        self.sw = self.cols * self.adv
        self.sh = self.rows * self.line

        # Atlas de glifos: cada caractere da rampa, branco sobre preto.
        self.ramp = ASCII_RAMP
        self.n = len(self.ramp)
        self.atlas = np.zeros((self.n, self.line, self.adv, 3), dtype=np.uint8)
        for i, ch in enumerate(self.ramp):
            g = self.font.render(ch, True, (255, 255, 255), (0, 0, 0))
            ga = surfarray.array3d(g)                 # (w, h, 3)
            h, w = ga.shape[1], ga.shape[0]
            h = min(h, self.line)
            w = min(w, self.adv)
            self.atlas[i, :h, :w] = np.transpose(ga[:w, :h], (1, 0, 2))

        # Buffers reutilizaveis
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
        glyphs = self.atlas[self.char_idx]                      # (rows, cols, line, adv, 3)
        col = self.color.astype(np.uint16)
        tinted = (glyphs.astype(np.uint16) * col[:, :, None, None, :]) // 255
        frame = tinted.astype(np.uint8).transpose(1, 3, 0, 2, 4).reshape(
            self.sw, self.sh, 3
        )
        surfarray.blit_array(screen, frame)

        # Glow rapido: reduz, escurece e re-expande com smoothscale (tudo em C).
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
def build_luts():
    NR, NS = 32, 32
    flower = np.zeros((NR, NS, 3), dtype=np.uint8)
    for i in range(NR):
        rn = i / (NR - 1)
        for j in range(NS):
            flower[i, j] = petal_color(j / (NS - 1), rn, False)
    core = np.array([petal_color(j / (NS - 1), 1.0, True) for j in range(NS)], dtype=np.uint8)
    return flower, core


class Scene:
    def __init__(self, renderer, text=TEXT):
        self.r = renderer
        self.flower_lut, self.core_lut = build_luts()

        # Flor pre-computada nos extremos (geometria e' linear em bloom)
        self.P0, self.N0, self.rn, self.ic, self.vn = flower_cloud(0.0)
        self.P1, self.N1, _, _, _ = flower_cloud(1.0)

        # Amostras do texto "Anna" (fonte grande e pesada para boa legibilidade)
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

        # ---- camera ----
        rx = 0.60 + 0.08 * math.sin(t * 0.55)
        ry = t * 0.22
        rz = 0.12 * math.sin(t * 0.35)
        R = rot_matrix(rx, ry, rz)

        # ---- flor (interpolacao exata entre fechada e aberta) ----
        Pf = self.P0 + (self.P1 - self.P0) * bloom
        Nf = self.N0 + (self.N1 - self.N0) * bloom

        # ---- anna ----
        if show_anna:
            Pa, Na, huea = anna_cloud(t, self.U, self.V, self.B, self.aspect)
        else:
            Pa, Na, huea = (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0))

        P = np.concatenate([Pf, Pa], axis=0)
        N = np.concatenate([Nf, Na], axis=0)
        n_flower = Pf.shape[0]
        n_anna = Pa.shape[0]

        # ---- transforma para o espaco da camera ----
        Pr = P @ R.T
        Nr = N @ R.T
        depth = self.cam_dist - Pr[:, 2]

        # ---- iluminacao difusa ----
        nn = np.linalg.norm(Nr, axis=1) + 1e-9
        Nr = Nr / nn[:, None]
        diff = np.abs(Nr @ LIGHT_DIR)
        shade = np.clip(0.28 + 0.82 * diff, 0.14, 1.0)
        fog = np.clip(1.20 - 0.13 * depth, 0.34, 1.0)
        shade_f = shade * fog

        # ---- cores ----
        color = np.zeros((P.shape[0], 3), dtype=np.float64)
        charf = np.zeros(P.shape[0], dtype=np.float64)

        if n_flower:
            # escurece as bordas e a base das petalas para dar definicao
            edge = 1.0 - 0.5 * self.vn
            length_grad = 0.78 + 0.32 * self.rn
            fl_shade = shade_f[:n_flower] * np.where(self.ic, 1.0, edge * length_grad)
            si = np.clip((fl_shade * 31).astype(np.int64), 0, 31)
            ri = np.clip((self.rn * 31).astype(np.int64), 0, 31)
            # petalas (usa LUT 2D) e miolo (LUT 1D)
            petal_col = self.flower_lut[ri, si].astype(np.float64)
            core_col = self.core_lut[si].astype(np.float64)
            m = self.ic[:, None]
            color[:n_flower] = np.where(m, core_col, petal_col)
            charf[:n_flower] = fl_shade

        if n_anna:
            s = n_flower
            hue = huea
            val = np.clip(0.45 + 0.62 * shade_f[s:], 0.0, 1.0)
            val = val * (0.55 + 0.45 * bloom)
            rgb = hsv_to_rgb(hue, 0.72, val)
            color[s:] = rgb * 255.0
            # "Anna" com caracteres densos para ficar legivel
            charf[s:] = np.clip(0.62 + 0.38 * shade_f[s:], 0.0, 1.0)

        # ---- projeta ----
        keep = depth > 0.35
        Pr = Pr[keep]
        depth = depth[keep]
        color = color[keep]
        charf = charf[keep]

        proj = self.focal / depth
        sx = Pr[:, 0] * proj + sw * 0.5
        sy = -Pr[:, 1] * proj + sh * 0.52

        # ---- centraliza a flor (compensa a assimetria da perspectiva) ----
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
    ap = argparse.ArgumentParser(description="Flor ASCII 3D com o nome Anna ondulando ao redor.")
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
    pygame.display.set_caption("bloom_anna.py — flor ASCII 3D + 'Anna' ondulando")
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
