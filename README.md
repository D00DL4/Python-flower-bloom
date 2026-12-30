# 🌻 flor-girassol

Uma animação em **ASCII** de um girassol desabrochando, com o nome **"Anna"**
girando ao redor da flor — e sua assinatura no canto inferior direito da tela.

É puro Python — desenha tudo com caracteres de terminal (em alta resolução,
com efeito de lente "olho de peixe").

![preview](preview.gif)

## O que é

Um girassol 3D que abre devagar, pétala por pétala (cada uma no seu tempo,
como asas tremulando ao vento). O caule e as folhas completam a planta, e a
palavra **"Anna"** dança em volta de tudo, num dourado que combina com a flor.

No canto inferior direito fica a **"assinatura Anna"** — um "Anna" menor,
como um autógrafo em ASCII.

Tudo renderizado como arte ASCII: cada "pixel" é um caractere (` . : ; - = + *
# % @`), colorido e com brilho.

## Como rodar

```bash
# instalar as dependências (elas estão no requirements.txt)
pip install -r requirements.txt

# rodar a animação
python bloom_anna.py
```

Controles:

| Tecla      | Faz o quê                     |
|------------|-------------------------------|
| `Esc`/`Q`  | Fecha                        |
| `R`        | Reinicia o desabrochar       |
| `A`        | Liga/desliga o "Anna" girante |
| `W`        | Liga/desliga a distorção     |
| `S`        | Liga/desliga a assinatura    |
| `Espaço`   | Pausa                        |

Também dá para ligar/desligar a assinatura na linha de comando:

```bash
python bloom_anna.py --no-signature   # oculta o autografo
python bloom_anna.py --signature      # mostra (padrao)
```

Dá para aumentar a resolução e os detalhes:

```bash
python bloom_anna.py --width 1920 --height 1080 --font-size 7
```

## O que tem aqui

- `bloom_anna.py` — a animação (girassol + Anna + assinatura).
- `bloom3d.py` — a versão antiga (só a flor, sem Anna e sem caule).
- `preview.gif` — uma amostra do resultado.
- `make_gif.py` — gera o `preview.gif` (precisa de `Pillow`).
- `requirements.txt` — as dependências para rodar (`pygame` e `numpy`).