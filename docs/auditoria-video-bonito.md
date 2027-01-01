# Aprumo — auditoria do vídeo bonito (referências do mantenedor)

Data: 31/12/2026. o mantenedor reprovou o vídeo de apresentação da Aprumo: nem
perto do reel explicativo numerado nem dos reels da própria
Velkon (Brasa Viva camada por camada, celular em cena escura,
tipografia limpa; abertura da série com tipografia grande,
cartões, Direct simulado e fecho de marca). Cada falta com o
teto atual e o corte, sem contorno silencioso.

## 1. Tipografia

**Teto.** `Imagem.texto` é fonte bitmap 5×7: bloco quadrado
ampliado, acento cai para letra base ("PROGRAMACAO"), um peso
só, espaçamento fixo. É o que mais denuncia amadorismo.

**Corte.** Fonte vetorial como dado da linguagem: glifo é
traço/curva, cobertura suave antisserrilhada, peso e
espaçamento parâmetros, acento pt-BR de verdade.
`texto_vetorial` novo; `texto` bitmap fica por compatibilidade.
Falta nomeada: fonte com serifa/display, kerning fino,
ligadura, quebra de linha automática — programa quebra.

## 2. Movimento

**Teto.** Só `parte.suavizar()` cúbico simétrico; entrada de
capítulo era alfa linear, tudo aparece igual.

**Corte.** Curvas de entrada, saída e entrada-saída nomeadas;
transição cruzada entre quadros de capítulo; elementos entram
deslizando/escalando com curva, em cascata. Falta: borrão de
movimento, quadro-chave declarado, física de mola.

## 3. Superfície

**Teto.** Fundo preto chapado, retângulo de canto vivo sem
sombra, gradiente só ponto a ponto na mão.

**Corte.** `gradiente_vertical`, `retângulo_arredondado` e
`cartão` com sombra suave. Cena escura com luz radial, grão
de ruído e vinheta já existiam (fatia 16) e entram no quadro.

## 4. Objeto-herói

**Teto.** Nenhum objeto em cena: só texto e tabela sobre preto.

**Corte.** Aparelho desenhado como dado no programa: corpo
arredondado com sombra, tela em gradiente, ilha, cartões de
interface dentro da tela, reflexo diagonal — o celular da
referência traduzido para o construtor 2D. Falta: perspectiva
3D real do aparelho com tela mapeada, foto dentro da tela.

## 5. Cor do arquivo

**Teto.** GIF com paleta fixa 3-3-2: gradiente vira faixa,
ouro vira mostarda, pele/cena morrem.

**Corte.** Paleta adaptativa de 256 cores por median-cut
determinístico sobre os quadros + pontilhamento, idêntica nos
motores. Falta nomeada: MP4/H.264 e narração/áudio — codec
moderno e voz não cabem neste corte; GIF segue sem som,
legenda na tela e roteiro para locução.
