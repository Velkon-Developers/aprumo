# Aprumo — auditoria de potência e realismo (fatia 16)

Data: 31/12/2026. Pedido de o autor: imagem mais potente e
realista que a v2, mistura/blending elaborado, produzir além —
sem contornar falta em silêncio. Auditoria feita antes de
implementar, olhando `casa/imagem-v2.apr`, a especificação
(seção 7.8) e os dois motores. Para cada família: existe,
parcial ou falta, e a contorção que a falta obriga.

## O que a v2 já tinha (fatia 15)

Cor RGBA com alfa reto e `sobre`, interpolar, gradiente
linear/radial/de paradas, formas com antisserrilhamento 4×4,
ruído de valor/fBm determinístico, trigonometria e constantes
(π/τ/e/φ), `para cada`, grade, PNG próprio. A v2 usou tudo
isso e mesmo assim saiu pintura estilizada com textura — o
teto não era capricho de traço, era modelo de luz, material,
mistura e acabamento que a linguagem não tinha.

## Famílias auditadas

### Desenho em lote — falta essencial
Desenhar devolve `Imagem` nova copiando todos os pontos a cada
traço. A v2, com milhares de traços de pena/folha/sulco, levou
~7 s de parede. Contorção obrigada: ou poucos traços grandes
(cena pobre), ou pagar cópia da tela por pincelada. Falta
montador público mutável local que pinta no lugar e congela
uma vez — o mesmo desenho do montador que congela das listas,
agora exposto para desenho.

### Luz — falta essencial
Não existe tipo luz nem sombreamento: direção, intensidade,
cor da luz, difusa (Lambert), especular (Blinn-Phong),
Fresnel, oclusão de contato e sombra projetada são todos
fingidos com gradiente e elipse translúcida na mão. Contorção:
volume vira degradê; brilho não responde ao ângulo; sombra
não tem desfoque nem direção coerente com a fonte.

### Material — falta essencial
Não existe material: rugosidade, metalicidade, relevo/normal
por ruído, iridescência por ângulo de vista, olho com reflexo
úmido, pena com barba e brilho direcional de verdade. A v2
pintou iridescência como cor fixa interpolada por ruído — não
muda com a vista nem com a luz. Relevo (bump) não existe:
casca e lua são cor sobre forma lisa.

### Mistura entre camadas — falta essencial
Só existe composição alfa normal (`sobre`). Faltam modos de
mistura elaborados: multiplicar, tela (screen), sobrepor
(overlay), luz suave (soft light), adicionar, escurecer,
clarear, diferença — e misturar imagem inteira como camada
com opacidade. Contorção: brilho, névoa e sombra só entram
como véu alfa, sem a matemática que faz luz somar e sombra
multiplicar.

### Profundidade e atmosfera — falta essencial
Sem desfoque (blur) não há névoa de verdade, profundidade de
campo, brilho difuso (glow) nem sombra macia: a névoa da v2 é
elipse de borda dura com alfa baixo. Sem perspectiva
atmosférica como operação, distância não dessatura nem
clareia sozinha.

### Acabamento fotográfico — falta essencial
Sem supersampling por redução (desenhar grande e reduzir com
média), sem mapeamento de tom (exposição/contraste/saturação
fílmicos), sem vinheta, sem gama linear/sRGB como operação.
Antisserrilhamento 4×4 existe, mas acabamento de cena potente
pede os três.

### Cor avançada — parcial
Existe RGBA/interpolar/gradiente. Falta luminância, mistura
por modo, paleta iridescente cíclica, conversão linear↔sRGB
e multiplicar luz. Contorção: conta de canal na mão, sem
garantia igual nos motores.

### Ruído para textura — parcial
Existe valor2d/fBm. Falta gradiente do ruído (para normal de
relevo), crista (ridged, para casca/montanha), turbulência e
fbm com torção de domínio (para pena, nuvem, mármore).
Contorção: derivada por diferença finita repetida no programa.

### Geometria fina — parcial
Formas básicas existem. Faltam Bézier/curva, traço com ponta
variável, pena/barba como primitiva, olho/garra como forma.
Parte disso é desenho do programa, não da linguagem; Bézier
segue nomeado fora do corte desde a fatia 15.

### Fora do corte, nomeado sem maquiagem
Fonte/texto na imagem, filtro convolucional geral, animação,
3D de verdade (malha, câmera, ray tracing), JPEG, espaço de
cor CMYK/Lab, HDR de 16 bits por canal, caminho de luz global
(global illumination). Nada disso entra na fatia 16; cena v3
não pode fingir que tem.

## Corte essencial da fatia 16

1. `MontadorDeImagem` público: pinta no lugar, `congelar()`
   entrega `Imagem` imutável; alias compartilhado é o contrato
   declarado do montador, como o montador de lista interno.
2. Tipos `Luz`, `Material` e `Mistura` com construtores em
   português; `Cor.sombrear(normal, vista, luz, material)`
   com difusa, especular, Fresnel e iridescência.
3. `Cor.misturar(fundo, modo, força)`, luminância, paleta
   iridescente, linear↔sRGB.
4. `Imagem.misturar(camada, modo, opacidade)`, `desfocar`,
   `brilho`, `mapear_tom`, `vinheta`, `reduzir`,
   `textura_ruído`, `iluminar_relevo`, `névoa`.
5. `Ruído.gradiente/crista/turbulência/fbm_torcido`,
   `Vetor.refletir/perpendicular/produto_cruzado`.
6. Prova: suíte verde nos dois perfis com teste dourado novo;
   cena v3 elaborada com luz/material/mistura/profundidade,
   tempo medido, x1 sem regressão.
