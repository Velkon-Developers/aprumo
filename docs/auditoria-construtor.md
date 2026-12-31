# Aprumo — auditoria do construtor nosso (fatia 18)

Data: 31/12/2026. Pedido de o autor: traduzir o código/mecanismo
de baixo da imagem realista para Aprumo nativo em português —
independência, não aluguel. Sem baixar Blender, sem produto
estrangeiro executando, sem batalha/x1. Auditoria feita antes
de implementar, olhando a especificação (§7.8/7.9), os dois
motores e `casa/imagem-v3.apr`. Para cada família: existe,
parcial ou falta, e a contorção que a falta obriga.

O ponto de partida honesto: a v3 já tem cor, material 2D,
luz direcional 2D, mistura, ruído, montador em lote e PNG
próprio. O que ela não tem é o dado que transforma desenho em
coisa: geometria no espaço, superfície que a luz encontra,
sombra que um corpo projeta em outro e câmera que olha a
cena. Na v3, volume é gradiente fingido e sombra é elipse
translúcida na mão — a cena não existe como dado, só como
pintura.

## Famílias auditadas

### Geometria no espaço — falta essencial
Não há ponto/vetor 3D, forma sólida (esfera, elipsoide, caixa,
plano, cilindro, triângulo no espaço) nem interseção de raio
com forma. Contorção obrigada: cada objeto vira elipse 2D com
degradê; laranja, tronco e copa não têm lado de trás, não
escondem o que está atrás por profundidade de verdade e não
mudam se a câmera andar.

### Câmera — falta essencial
Não há posição, olhar, cima nem campo de visão; a tela é a
cena. Contorção: enquadramento é conta de pixel na mão do
programa, perspectiva é imitação por tamanho desenhado.

### Superfície e textura no corpo — falta essencial
Material existe (fatia 16), mas não mora em superfície de
corpo: textura procedural por coordenada do objeto (xadrez,
listras, ruído, pontos), relevo perturbando a normal do
corpo e albedo multiplicado pela cor base não existem como
dado. Contorção: textura é véu 2D sobre a pintura, não pele
do objeto; girar o objeto não gira a textura junto.

### Luz no espaço — falta essencial
Luz é direcional 2D com `z` implícito. Faltam luz pontual com
distância e atenuação, luz ambiente da cena e sombreamento
com normal/vista 3D de verdade. Contorção: brilho não sabe
onde a luz mora; objeto perto e longe recebem o mesmo.

### Sombra projetada — falta essencial
Nenhum corpo projeta sombra em outro: não há raio de sombra
nem oclusão por geometria. Contorção: sombra desenhada à mão
com elipse desfocada, direção coerente só se o programa
acertar na mão, e errada assim que a cena muda.

### Rebote de luz — falta essencial
Reflexo especular é termo de fórmula, não raio que volta e
encontra outro corpo. Contorção: metal e superfície lisa não
mostram o mundo ao redor; ambiente refletido é cor fixa.

### Cena como dado — falta essencial
Não há tipo cena: formas, luzes e fundo não formam um valor
imutável que se constrói, se passa adiante e se renderiza.
Contorção: cena é o programa inteiro; reusar, variar câmera
ou testar um pedaço pede reescrever o desenho.

### Renderização própria — falta essencial
Não há traçador de raios nosso: raio primário por pixel,
amostra determinística por subpixel, profundidade mais
próxima vencendo, fundo onde o raio não acerta. Contorção:
pintor 2D em ordem de chamada, profundidade é ordem de
pintura decidida na mão.

### O que já existe e o construtor reusa
Cor RGBA e mistura, Material com rugosidade/metalicidade/
relevo/iridescência, Ruído determinístico igual nos motores,
Imagem/MontadorDeImagem, PNG próprio, `para cada`, grade,
Flutuante com trigonometria e constantes. O construtor nasce
sobre isso, não ao lado.

## Corte essencial da fatia 18

1. Tipos `Ponto3`/`Vetor3` com conta vetorial completa
   (produto vetorial incluído), campos `x`/`y`/`z` legíveis.
2. `Textura` procedural fechada por construtor (lisa, xadrez,
   listras, ruído, pontos) e `Superfície` = material + textura,
   albedo da textura multiplicado pela cor base do material,
   relevo perturbando a normal.
3. `Forma` sólida fechada por construtor: esfera, elipsoide,
   caixa, plano, cilindro, triângulo — cada uma com superfície.
4. `Luz3` pontual/direcional/ambiente e `Câmera` com posição,
   olhar, cima e campo de visão.
5. `Cena` imutável como dado: fundo, `com_forma`, `com_luz`,
   `renderizar(câmera, largura, altura, amostras)` com raio
   primário, sombra projetada por raio de sombra, rebote de
   reflexo até dois saltos e amostras determinísticas por
   subpixel, igual nos dois motores e perfis.
6. Prova: suíte verde nos dois perfis com teste dourado novo;
   cena v5 nascida do construtor (árvore, laranjas e corvo
   como dados), PNG pela Aprumo, tempo medido.

## Fora do corte, nomeado sem maquiagem
Malha importada e escultura, CSG, subdivisão, textura por
imagem externa e UV de malha, caminho de luz global completo
(path tracing com muitas amostras), cáustica, dispersão,
translucidez/subsurface, volume/névoa volumétrica, profundidade
de campo física, movimento de câmera (borrão), animação,
aceleração espacial (BVH) — cena grande com milhares de formas
paga varredura linear por raio nesta fatia. Nada disso entra;
cena que precisa declara a falta, não contorna em silêncio.
