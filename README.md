# 🌻 flor-girassol

Uma animação em **ASCII** de um girassol desabrochando, com o nome **"Anna"**
girando ao redor da flor em anéis dourados 3D.

É puro Python — desenha tudo com caracteres de terminal (em alta resolução,
com efeito de lente "olho de peixe").

![preview](preview.gif)

## O que é

Um girassol 3D que abre devagar, pétala por pétala (cada uma no seu tempo,
como asas tremulando ao vento). O caule e as folhas completam a planta.

A palavra **"Anna"** aparece em **anéis dourados 3D** que orbitam a flor.
Ela tem sua própria animação de **abertura sincronizada com a flor** e, 
no momento certo, faz um **"abraço" vindo por trás da flor** — os anéis 
nascem atrás do caule, envolvem a flor e se expandem para a posição final.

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
| `Espaço`   | Pausa                        |

Dá para aumentar a resolução e os detalhes:

```bash
python bloom_anna.py --width 1920 --height 1080 --font-size 7
```

## O que tem aqui

- `bloom_anna.py` — a animação (girassol + Anna em anéis com abraço).
- `bloom3d.py` — a versão antiga (só a flor, sem Anna e sem caule).
- `preview.gif` — uma amostra do resultado.
- `make_gif.py` — gera o `preview.gif` (precisa de `Pillow`).
- `requirements.txt` — as dependências para rodar (`pygame` e `numpy`).