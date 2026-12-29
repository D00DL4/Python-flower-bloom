import math
import pygame

# =========================
# CONFIGURAÇÕES
# =========================
WIDTH, HEIGHT = 960, 720
FPS = 30
CELL = 7  # tamanho da célula ASCII (menor = mais detalhes, mais pesado)
COLS = WIDTH // CELL
ROWS = HEIGHT // CELL

ASCII_RAMP = " .,:;-=+*#%@"

# Controle da animação de abertura
BLOOM_DURATION = 5.0  # segundos até abrir totalmente

# Direção da luz (normalizada)
LIGHT_DIR = (0.35, -0.55, 0.76)


def normalize(v):
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-8:
        return (0.0, 0.0, 1.0)
    return (v[0] / length, v[1] / length, v[2] / length)


LIGHT_DIR = normalize(LIGHT_DIR)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def rotate_xyz(x, y, z, rx, ry, rz=0.0):
    # Rotação em X
    cy, sy = math.cos(rx), math.sin(rx)
    y, z = y * cy - z * sy, y * sy + z * cy
    # Rotação em Y
    cx, sx = math.cos(ry), math.sin(ry)
    x, z = x * cx + z * sx, -x * sx + z * cx
    # Rotação em Z
    if rz != 0.0:
        cz, sz = math.cos(rz), math.sin(rz)
        x, y = x * cz - y * sz, x * sz + y * cz
    return x, y, z


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def petal_color(shade, radius_norm, is_core=False):
    if is_core:
        # Miolo amarelado/dourado
        base = lerp_color((90, 50, 15), (255, 220, 110), shade)
        return base
    # Gradiente da base rosa forte para pontas rosa-claro/quase branco
    dark = lerp_color((75, 18, 45), (165, 55, 110), radius_norm)
    mid = lerp_color((220, 95, 150), (255, 185, 215), radius_norm)
    hi = lerp_color((255, 195, 220), (255, 245, 250), radius_norm)
    if shade < 0.55:
        return lerp_color(dark, mid, shade / 0.55)
    return lerp_color(mid, hi, (shade - 0.55) / 0.45)


def generate_flower_points(bloom):
    """
    Gera pontos 3D (x, y, z, nx, ny, nz, r_norm, is_core)
    bloom: 0.0 (botão fechado) até 1.0 (flor aberta)
    """
    points = []

    # Camadas de pétalas: (quantidade, escala, inclinação_fechada, inclinação_aberta, offset_angular, u_steps, v_steps)
    layers = [
        (5, 0.48, 0.18, 0.62, 0.00, 14, 16),
        (7, 0.72, 0.25, 0.92, 0.45, 16, 18),
        (9, 0.96, 0.34, 1.18, 0.22, 18, 22),
        (11, 1.18, 0.45, 1.42, 0.60, 18, 24),
    ]

    for count, scale, ang_closed, ang_open, phase, u_steps, v_steps in layers:
        tilt = ang_closed + (ang_open - ang_closed) * bloom
        for i in range(count):
            az = (2.0 * math.pi * i) / count + phase

            for ui in range(u_steps):
                u = ui / (u_steps - 1)  # 0 (base) -> 1 (ponta)
                # Largura da pétala com leve recorte suave na ponta
                width_profile = math.sin(u * math.pi) ** 0.72
                width = 0.36 * scale * width_profile

                for vi in range(v_steps):
                    v = (vi / (v_steps - 1)) * 2.0 - 1.0  # -1 -> 1

                    # Coordenadas locais da pétala
                    px = v * width
                    py = u * scale
                    # Curvatura em concha + leve ondulação nas bordas
                    cup = (1.0 - v * v) * 0.11 * scale * (1.0 - 0.35 * bloom)
                    curl = (u * u) * 0.24 * scale * (0.25 + 0.75 * bloom)
                    ripple = 0.025 * scale * math.sin(v * math.pi * 2.5) * u
                    pz = cup - curl + ripple

                    # Normal aproximada na pétala
                    nx = -v * 0.55
                    ny = -0.35 * u
                    nz = 0.85

                    # Inclina a pétala (abertura)
                    px, py, pz = rotate_xyz(px, py, pz, -tilt, 0.0, 0.0)
                    nx, ny, nz = rotate_xyz(nx, ny, nz, -tilt, 0.0, 0.0)

                    # Posiciona radialmente em torno do centro
                    px, py, pz = rotate_xyz(px, py, pz, 0.0, 0.0, az)
                    nx, ny, nz = rotate_xyz(nx, ny, nz, 0.0, 0.0, az)

                    points.append((px, py, pz, nx, ny, nz, u, False))

    # Miolo / estames
    core_rings = 5
    for ri in range(core_rings):
        r = 0.04 + 0.055 * ri
        n_pts = 8 + ri * 6
        for j in range(n_pts):
            a = (2.0 * math.pi * j) / n_pts + ri * 0.3
            px = math.cos(a) * r
            py = math.sin(a) * r
            pz = 0.12 - 0.02 * ri + 0.04 * math.sin(a * 3.0) * (0.3 + 0.7 * bloom)
            nx, ny, nz = normalize((px * 0.6, py * 0.6, 1.0))
            points.append((px, py, pz, nx, ny, nz, 1.0, True))

    return points


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("bloom3d.py — ASCII 3D")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("consolas,dejavusansmono,monospace", CELL + 1, bold=True)

    # Pré-renderiza o glifo branco uma vez e aplica cor via tint se quiser ainda mais FPS
    start_ticks = pygame.time.get_ticks()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    start_ticks = pygame.time.get_ticks()

        t = (pygame.time.get_ticks() - start_ticks) / 1000.0
        # Curva suave (ease-out) para desabrochar
        raw_bloom = min(1.0, t / BLOOM_DURATION)
        bloom = 1.0 - (1.0 - raw_bloom) ** 3

        # Inclinação de câmera estilo o vídeo (olhando levemente de cima + rotação suave)
        rx = 0.42 + 0.08 * math.sin(t * 0.55)
        ry = t * 0.45
        rz = 0.12 * math.sin(t * 0.35)

        # Z-buffer em grade ASCII
        zbuf = [-1e9] * (COLS * ROWS)
        cbuf = [None] * (COLS * ROWS)

        fov = 2.8
        cam_dist = 3.2 - 0.55 * bloom  # aproxima levemente conforme abre

        pts = generate_flower_points(bloom)
        for px, py, pz, nx, ny, nz, r_norm, is_core in pts:
            x, y, z = rotate_xyz(px, py, pz, rx, ry, rz)
            nx, ny, nz = rotate_xyz(nx, ny, nz, rx, ry, rz)
            n = normalize((nx, ny, nz))

            depth = cam_dist - z
            if depth <= 0.1:
                continue

            proj = fov / depth
            sx = int((x * proj) * (HEIGHT * 0.24) / CELL + COLS * 0.5)
            sy = int((-y * proj) * (HEIGHT * 0.24) / CELL + ROWS * 0.52)

            if 0 <= sx < COLS and 0 <= sy < ROWS:
                idx = sy * COLS + sx
                if z > zbuf[idx]:
                    zbuf[idx] = z
                    # Iluminação difusa + um pouco de luz ambiente
                    diff = abs(dot(n, LIGHT_DIR))
                    shade = max(0.08, min(1.0, 0.18 + 0.85 * diff))
                    char_idx = min(len(ASCII_RAMP) - 1, int(shade * len(ASCII_RAMP)))
                    ch = ASCII_RAMP[char_idx]
                    col = petal_color(shade, r_norm, is_core=is_core)
                    cbuf[idx] = (ch, col)

        screen.fill((0, 0, 0))

        for row in range(ROWS):
            base = row * COLS
            y_px = row * CELL
            for col_i in range(COLS):
                item = cbuf[base + col_i]
                if item is not None:
                    ch, color = item
                    surf = font.render(ch, True, color)
                    screen.blit(surf, (col_i * CELL, y_px))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
