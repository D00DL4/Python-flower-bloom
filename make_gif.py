import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
from PIL import Image
import bloom_anna as B

W, H = 480, 270
FPS = 8
DUR = 7.5
COLORS = 64
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/opencode/preview.gif"

pygame.init()
r = B.AsciiRenderer(W, H, 8)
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

frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=int(1000/FPS),
               loop=0, optimize=True, disposal=2)
print("salvo:", OUT, os.path.getsize(OUT)//1024, "KB")
pygame.quit()
