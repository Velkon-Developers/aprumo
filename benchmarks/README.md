# Aprumo — medições (benchmarks)

Fontes exatas dos programas medidos, método e números já
medidos. Velocidade aqui é medição com ressalva, nunca promessa
de linguagem: **um cenário de projeto grande não é veredito
geral**, o **Blood é pré-alfa (0.0.28)** e o número pode mudar
para qualquer lado, e no programa curto de conta **a partida do
processo domina** a leitura.

## Reproduzir

```sh
make curto    # conta, lista, texto (mediana de 30)
make grande   # cenário de projeto grande (mediana de 11)
make tudo
```

`run.sh` compila cada lado na forma da medição original —
Aprumo pelo gerador para C com `gcc -O2` nos dois perfis
(`--perfil rapido`, o trem-bala, e `--perfil arvore`, a árvore
que floresce), Rust com `rustc -O`, Blood com
`blood build --release` (`package.blood` ao lado, entrada
`x1_<nome>.main`), C à mão com `gcc -O2` — e mede processo novo
por repetição, tempo de parede **incluindo a partida**, 1
aquecimento descartado, mediana reportada e saída conferida
idêntica entre os lados. Cronômetro: **hyperfine, se estiver no
PATH; senão o fallback nomeado** em Python 3
(`time.perf_counter()` + `wait4`/`ru_maxrss` por filho para o
pico de memória). Na máquina das medições abaixo hyperfine não
estava no PATH: os números vieram do fallback Python. Lado sem
ferramenta instalada é pulado e nomeado pelo script.

Máquina das medições publicadas (31/12/2026): x86_64, Linux
7.0.0-58-generic; gcc 13.3.0; rustc 1.101.0; blood 0.0.28.

## Projeto grande — `grande.apr` / `grande.rs` / `grande.blood`

Cenário: base de 20000 inteiros e texto de 4000 repetições de
`"aprumo "` (28000 caracteres); 150 ciclos, cada um ramificando
40 versões da cabeça mudando pouquinho (um item acrescentado na
lista, um sufixo no texto), consultando cada versão (`reduzir`
somando a lista, `quantidade` e `conter` de trecho ausente no
texto), soltando o lote inteiro ao fim do ciclo e avançando a
cabeça um passo. Total: 6000 versões de lista e 6000 de texto
criadas, consultadas e soltadas. Saída idêntica nos lados:
`6153571600`. Mediana de 11 repetições, pico de memória
residente do filho via `wait4` (`ru_maxrss`).

Escolha de cada lado, na forma natural de cada linguagem:
Aprumo árvore compartilha setores entre versões (tronco-DNA,
selo curto, lenhador podando olhando o veio); Rust copia a
fileira inteira com capacidade reservada
(`Vec::with_capacity` + `extend_from_slice`,
`String::with_capacity` + `push_str`); Blood faz `clone()` de
`Vec`/`str` por versão. Crate de estrutura persistente ficou
fora: a comparação é com o que cada linguagem entrega de
fábrica.

| Lado | Tempo (mediana) | Pico de memória |
|---|---:|---:|
| **Aprumo árvore** | **86,5 ms** | **9,2 MiB** |
| Blood | 108,6 ms | 9,2 MiB |
| Rust | 780,1 ms | 9,2 MiB |
| Aprumo rápido (referência, perfil errado para o cenário) | 1916,5 ms | 1313,5 MiB |

Neste cenário a árvore roda em 0,80× do tempo do Blood e
0,11× do tempo do Rust, com o mesmo pico de memória dos dois.
Duas rodadas deram o mesmo quadro (árvore 85,7–86,5 ms, Blood
107,3–108,6 ms). O perfil rápido no mesmo cenário confirma a
bifurcação: trem-bala em projeto grande é o caminho errado,
como o desenho previa — mérito do desenho de dois perfis, não
velocidade superior.

Limites do cenário: um único formato de projeto grande
(ramificar versão mudando pouquinho e consultar); não mede
edição no meio da coleção, muitas versões vivas por muito
tempo, concorrência nem entrada/saída. Limite nomeado do
desenho atual: a receita de reconstrução retém a versão
anterior, então uma cadeia longa de cabeças fica retida pela
cabeça mais nova enquanto ela viver.

## Programa curto — conta / lista / texto

Mesmo programa, mesmo algoritmo e mesma entrada nos lados
(`.apr`, `.rs`, `.blood` e `.c` nesta pasta). Mediana de 30
repetições, processo novo por repetição incluindo a partida.
Aprumo no perfil rápido (trem-bala); Rust e Blood na forma
natural (`Vec`/`String` com crescimento amortizado); C à mão
sem conferência de estouro e copiando a sequência inteira — o
C não foi reescrito arborizado. Conta paga conferência de
estouro na Aprumo e no Blood; Rust em release não confere
estouro de `i64` por padrão.

| Programa | Saída | Aprumo rápido | Rust | Blood | C à mão |
|---|---|---:|---:|---:|---:|
| conta/recursão — fib(28) | 317811 | 2,6 ms | 3,1 ms | 3,8 ms | 1,9 ms |
| lista — construir 0..799, transformar, filtrar, reduzir, 30× | 9576000 | 1,6 ms | 1,3 ms | 1,1 ms | 50,3 ms |
| texto — concatenar `"aprumo "` 800×, quantidade e conter, 40× | 224040 | 1,3 ms | 1,2 ms | 1,1 ms | 56,7 ms |

Leitura honesta: conta à frente de Rust e Blood e atrás do C à
mão — mas programa de ~2 ms é dominado pela partida do
processo, e diferença pequena ali é ruído de partida, não
veredito de linguagem. Lista e texto ficam atrás do Blood por
pouco e em empate técnico com o Rust no texto; a comparação é
de representações do mesmo algoritmo (fileira mutável
amortizada, `Vec`/`String` amortizado, cópia inteira no C à
mão), então o resultado prova o conjunto desenho +
representação, não sintaxe isolada. Empate no curto, vitória
no grande — com as ressalvas do topo.

## Vídeo — evolução da renderização

Mesma peça de vídeo renderizada pela própria Aprumo, antes e
depois do trabalho de desempenho no caminho de imagem/vídeo:

| | Antes | Depois | Ganho |
|---|---:|---:|---:|
| Tempo de renderização | 629,57 s | 276,92 s | 2,27× |
| Tamanho do arquivo | 26,9 MB | 1,0 MB | ~27× menor |

Fonte da peça atual e o MP4 gerado: [`../provas/video-v3.apr`](../provas/video-v3.apr)
e [`../provas/video-v3.mp4`](../provas/video-v3.mp4). Reproduzir
os quadros exige as fontes Archivo (400/700/900) ao lado da
fonte, que não vêm nesta pasta; narração e montagem MP4 são
passos externos nomeados no cabeçalho da fonte.
