# Python-flower-bloom 🌻

Um **girassol 3D desabrochando**, renderizado como **ASCII de alta resolução**
com `pygame` + `numpy`, com o nome **"Anna"** (em rosa quente, combinando com o
girassol) girando, ondulando e se distorcendo ao redor de tudo.

![preview](preview.gif)

## O que aparece na tela

- Um **girassol**: pétalas douradas (duas camadas) e um disco central escuro
  com **espiral de sementes** (filotaxia, ângulo de ouro ≈ 137,5°).
- Abertura **orgânica "tipo asa"**: cada pétala tem seu próprio **atraso** e
  **tremor** (aleatórios), então algumas se movem antes das outras — nada de
  movimento 100% regular. As pétalas ainda balançam continuamente como folhas
  ao vento.
- A **flor é a protagonista**; o **"Anna"** (rosa) envolve a cena como uma
  moldura, em anéis 3D que giram e ondulam.
- **Distorção de tela** por campo de ondas + **glow** suave.
- Render rápido: atlas de glifos + composição vetorizada em `numpy`.

## Requisitos

- Python 3.9+
- `pygame` >= 2.0
- `numpy`

```bash
pip install pygame numpy
```

## Como rodar

```bash
python3 bloom_anna.py
```

### Controles

| Tecla   | Ação                                  |
|---------|---------------------------------------|
| `ESC`/`Q` | Sair                                |
| `R`     | Reiniciar o desabrochar               |
| `A`     | Liga/desliga o "Anna"                 |
| `W`     | Liga/desliga a distorção de tela      |
| `Espaço`| Pausa                                 |

### Opções

```bash
python3 bloom_anna.py --width 1600 --height 900   # maior resolução
python3 bloom_anna.py --font-size 9               # mais "pixels" ASCII (mais pesado)
python3 bloom_anna.py --text "Anna" --duration 7  # texto e tempo de abertura
```

Para gerar imagens sem abrir janela (útil em servidor/headless):

```bash
python3 bloom_anna.py --preview saida/ --times 0,2,4,6,8,10,12
```

## Como funciona (resumo)

1. **Girassol** — malha paramétrica: pétalas em duas camadas (com raio base no
   anel do disco) + disco central em filotaxia. Cada ponto guarda seus
   parâmetros de animação (atraso, tremor, azimute).
2. **Animação "de asa"** — a abertura aplica um `smoothstep` por pétala com
   **atraso individual**, e soma um **tremor senoidal** com fase/frequência
   próprias (mais forte na ponta). Resultado: movimento orgânico e escalonado.
3. **"Anna"** — o texto é rasterizado uma vez, amostrado e replicado em anéis
   3D com giro e ondulação (estilo *text tunnel*).
4. **Z-buffer ASCII** — cada célula guarda o caractere do ponto mais próximo,
   com iluminação difusa e cor.
5. **Render rápido** — atlas de glifos + composição vetorizada em `numpy`;
   **glow** via `pygame.transform.smoothscale`.

## Arquivos

- `bloom_anna.py` — a animação principal (girassol + "Anna").
- `bloom3d.py` — versão anterior: só a flor 3D em ASCII, sem o "Anna".
- `make_gif.py` — gera um GIF de preview (requer `Pillow`).
- `preview.gif` — amostra do resultado.

## Referências / inspiração

- Efeitos demoscene de **"text tunnel"** / tipografia cinética: o texto
  replicado em anéis que giram.
- Distorção por **ondas** no estilo vertex shader (`sin/cos` de tempo e posição).
- Renderizadores ASCII com **atlas de glifos + quantização de cor** para
  performance.
- Filotaxia / espiral de sementes do girassol (ângulo de ouro).
- Base da flor 3D em ASCII: `bloom3d.py`.
