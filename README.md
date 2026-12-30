# Python-flower-bloom 🌸

Flor 3D **desabrochando**, renderizada como **ASCII de alta resolução** com
`pygame` + `numpy`, com o nome **"Anna"** estilizado girando, ondulando e se
distorcendo ao redor de tudo.

![preview](preview.gif)

## O que aparece na tela

- Uma flor paramétrica 3D que sai de um **botão fechado** e **abre** com uma
  curva suave (ease-out).
- O nome **Anna** rasterizado, amostrado e replicado em **anéis 3D** que
  envolvem a flor como um "giroscópio" de texto.
- Cada anel **gira** e **ondula** com `sin/cos(tempo, posição)` (estilo vertex
  shader), então as palavras se movem e se deformam ao redor da flor.
- Uma **distorção de tela** (campo de ondas) faz o conjunto inteiro "respirar".
- Tudo com **z-buffer**, iluminação difusa, paleta rosa/dourada na flor e
  ciano→violeta no "Anna", mais um **glow** suave.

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
python3 bloom_anna.py --text "Anna" --duration 6  # texto e tempo de abertura
```

Para gerar imagens sem abrir janela (útil em servidor/headless):

```bash
python3 bloom_anna.py --preview saida/ --times 0,2,4,6,8,10,12
```

## Como funciona (resumo)

1. **Flor** — malha paramétrica de pétalas (4 camadas + miolo). O parâmetro
   `bloom` (0 = fechada, 1 = aberta) é *linear* na geometria, então a malha é
   pré-computada nos dois extremos e interpolada por frame (rápido).
2. **"Anna"** — o texto é rasterizado uma vez, amostrado em pontos e replicado
   em anéis 3D com giro e ondulação.
3. **Z-buffer ASCII** — cada célula guarda o caractere do ponto mais próximo,
   com iluminação difusa e cor.
4. **Render rápido** — atlas de glifos + composição vetorizada em `numpy`
   (o texto não é re-renderizado a cada frame).
5. **Glow** — redução/expansão com `pygame.transform.smoothscale`.

## Arquivos

- `bloom_anna.py` — a animação principal (esta versão).
- `bloom3d.py` — versão anterior: só a flor 3D em ASCII, sem o "Anna".
- `make_gif.py` — gera um GIF de preview (requer `Pillow`).
- `preview.gif` — amostra do resultado.

## Referências / inspiração

- Efeitos demoscene de **"text tunnel"** / tipografia cinética (字の隧道):
  o texto replicado em anéis que giram.
- Distorção por **ondas** no estilo vertex shader (`sin/cos` de tempo e posição).
- Renderizadores ASCII com **atlas de glifos + quantização de cor** para
  performance.
- Base da flor 3D em ASCII: `bloom3d.py`.
