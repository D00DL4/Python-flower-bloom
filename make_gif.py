import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
from PIL import Image
import bloom_anna as B

# GIF de preview (resolucao menor e poucas cores para o arquivo nao ficar gigante)
W, H = 560, 315
FPS = 8
DUR = 8.5
COLORS = 96
OUT = sys.argv[1] if len(sys.argv) > 1 else "preview.gif"

pygame.init()
r = B.AsciiRenderer(W, H, 9)
screen = pygame.display.set_mode((r.sw, r.sh))
sc = B.Scene(r)

frames = []
n = int(FPS * DUR)
for i in range(n):
    t = i / FPS
    raw = min(1.0, t / B.BLOOM_DURATION)
    bloom = 1.0 - (1.0 - raw) ** 3
    sc.render(screen, t, bloom)
    img = pygame.image.tostring(screen, "RGB")
    im = Image.frombytes("RGB", (r.sw, r.sh), img).quantize(colors=COLORS, method=Image.MEDIANCUT)
    frames.append(im)
    if i % 15 == 0:
        print("frame", i, "/", n)

frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=int(1000 / FPS),
               loop=0, optimize=True, disposal=2)
print("salvo:", OUT, os.path.getsize(OUT) // 1024, "KB")
pygame.quit()