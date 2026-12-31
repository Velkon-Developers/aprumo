# Aprumo — auditoria de animação, tempo e vídeo

Data: 31/12/2026. Fatia 20, aprovada por o autor: vídeo feito em
Aprumo para hoje, peça de comemoração, sem gerador
externo nem produto estrangeiro executando. Auditoria do que
falta para cena como dado se mover no tempo e virar arquivo
tocável, sem listinha decorativa: cada item com o que já tem,
o que falta e o corte.

## 1. Tempo como dado

**Já tem.** Cena imutável como dado (fatia 18), objeto grupo +
transformada por instância (fatia 19), `para cada` sobre
intervalo, trigonometria e `Flutuante.interpolar` /
`passo_suave`. Um quadro é função do tempo escrita pelo
programa: posição, rotação, escala, luz e câmera calculados
de `t` — animação procedural já é possível sem API nova.

**Falta.** Nome para a suavização de entrada/saída (easing)
como operação única previsível, e convenção de tempo
normalizado (parte 0–1 do trecho). Linha do tempo com
quadros-chave declarados, curvas editáveis e pose articulada
não existem.

**Corte.** `parte.suavizar()` — suavização cúbica presa em
0–1, a mesma em todo programa. Tempo continua número do
programa; quadro-chave fica nomeado como falta.

## 2. Quadro renderizado em sequência

**Já tem.** `Cena.renderizar` determinístico, mesmo pixel nos
motores; composição 2D com texto e camada sobreposta para
legenda/título por quadro.

**Falta.** Borrão de movimento de verdade (amostrar o tempo
dentro do quadro), renderização paralela por quadro e
qualquer aceleração por placa gráfica. Custo é o do traçador:
quadro 576×324 sem luz de área é fração de segundo a poucos
segundos no nativo; vídeo de segundos são dezenas de quadros
e minutos de render — medido na entrega, sem fingir tempo
real.

**Corte.** Nenhum mecanismo novo: o programa monta a cena de
cada quadro e acumula `Lista<Imagem>`. Borrão de movimento
fica como falta nomeada (contorno honesto: renderizar
subquadros e misturar com `Imagem.misturar`).

## 3. Vídeo como valor

**Já tem.** `Imagem` imutável, `Octetos`, escrita de arquivo
por capacidade, PNG próprio.

**Falta.** Tipo que guarde quadros + ritmo como dado, com
quantidade, dimensões e duração legíveis, igualdade e selo
como todo valor da linguagem.

**Corte.** `Vídeo.de(quadros: Lista<Imagem>,
quadros_por_segundo: Inteiro)`, ritmo preso em 1–60,
`quantidade_quadros()`, `largura()`, `altura()`, `duração()`,
`quadro(índice) -> Opcional<Imagem>`. Quadro de tamanho
diferente do primeiro é recortado/completado de preto na
codificação, nunca quebra.

## 4. Codificação tocável sem produto estrangeiro

**Já tem.** DEFLATE e PNG próprios (fatia 15C) provam que
codificar formato aberto na casa é viável.

**Falta.** Qualquer codificador de vídeo: MP4/H.264 é patente
e complexidade de codec moderno (predição entre quadros,
transformada, entropia) — fora de uma fatia e de licença
limpa para embutir. WebM/VP9 idem em escala. GIF é formato
aberto, tocável em qualquer navegador e celular, com
paleta de 256 cores e compressão LZW sem perda sobre os
índices — qualidade de cor limitada, arquivo maior que MP4,
mas nosso, determinístico e idêntico nos dois motores.

**Corte.** `video.para_gif() -> Octetos`: GIF89a com laço
infinito, paleta fixa de 256 cores (cubo 3-3-2) com
pontilhamento de Floyd–Steinberg determinístico, LZW próprio.
Sem som (GIF não tem), sem MP4/WebM — nomeados como falta,
não contornados com ffmpeg nem biblioteca estrangeira.

## 5. Som, legenda sincronizada e publicação

Fora do corte, nomeado: trilha de áudio, legenda como dado
sincronizado, codificação MP4/WebM, borrão de movimento,
quadros-chave/curvas, pose articulada, render paralelo/GPU.
O vídeo de comemoração sai como arquivo para o autor julgar; nada
publicado sem aprovação dele naquele item.
