# Aprumo — análise dos dados de construção das imagens de referência

Data: 31/12/2026. Fatia 19, aprovada por o autor. Ele mandou seis
imagens dele e mandou analisar qual código/dado de construção
faz o computador mostrar aquilo, traduzindo esse mecanismo para
a Aprumo: celular em clínica de estética, celular em salão,
celular em barbearia, ficha da Comandante personagem, ficha de
personagem e a pirata no navio.

## Método honesto — onde mora o saber do gerador

Não existe o código original dessas imagens para ler, e é
preciso dizer isso com precisão sem enfraquecer o pedido:
o modelo gerador que fez essas imagens **sabe** o que vira cada
detalhe — sabe que pele tem poro e brilho, que vidro reflete o
ambiente, que a cicatriz continua do close para o perfil — mas
esse saber mora **estatístico e latente nos pesos** da rede,
aprendido de milhões de imagens, não como código explícito
legível por detalhe. Não há um arquivo onde esteja escrito
"laranja: cor laranja, casca com relevo, luz da esquerda".
Há bilhões de números que, juntos, produzem esse comportamento
sem que nenhum deles, sozinho, seja a regra.

A tradução para a Aprumo é o movimento contrário: **tornar
explícito como dado e mecanismo o que no gerador é implícito**.
Cada camada abaixo nomeia a estrutura de dados inferida da
imagem — o que um construtor explícito precisaria guardar para
produzir aquele detalhe de forma controlável, repetível e
editável. É também a diferença de soberania: no gerador, o
detalhe acerta por estatística e erra sem explicação (texto
torto na tela, dedo a mais); no construtor nosso, o detalhe é
dado declarado — se está errado, está errado num lugar nomeado
que se corrige. Não vamos alcançar o nível dessas imagens nesta
fatia nem fingir isso; vamos traduzir a próxima camada da
estrutura que as sustenta.

Para cada camada: o dado inferido nas imagens, o que a Aprumo
já tem (fatias 15–18), o que falta e a contorção atual.

## 1. Geometria e malha

**Dado inferido.** Nada nas seis imagens é esfera ou caixa
primitiva: o celular tem cantos arredondados, moldura fina,
ilha da câmera e vidro curvo na borda; a cadeira do salão tem
encosto curvo e base cromada; os personagens têm rosto, mão,
armadura articulada, manto com dobra; a pirata tem cabelo em
mechas, espartilho, navio e cidade inteira ao fundo. O dado
que sustenta isso num construtor explícito é **malha**: vértices
no espaço ligados por triângulos, com normais suaves por
vértice para a superfície curvar sem facetar, e subdivisão para
a malha grossa virar superfície lisa. Personagem e objeto são
malhas reutilizáveis, não desenhos por cena.

**Já tem.** Sólidos analíticos fechados (esfera, elipsoide,
caixa alinhada, plano, cilindro, triângulo avulso) com
interseção de raio exata, cena como dado imutável (fatia 18).

**Falta.** Malha como dado: lista de vértices + triângulos por
índice, normal suave calculada da malha, e objeto agrupado
reutilizável com transformação (posição, rotação, escala) —
sem isso não há celular inclinado, cadeira, rosto nem manto;
só primitiva alinhada aos eixos ou cilindro inclinado na mão.

**Contorção atual.** Empilhar elipsoides e cilindros imitando
volume (o corvo da v5 é isso): funciona para silhueta simples,
não produz canto arredondado, dobra, mão nem rosto, e cada
reuso é reescrever coordenadas.

## 2. Material físico

**Dado inferido.** Cada superfície responde à luz pelo que ela
é: pele com poro, brilho de suor e luz atravessando a borda da
orelha e do nariz (subsuperfície); cabelo fio a fio com brilho
anisotrópico ao longo da mecha; tecido e couro com trama e
desgaste; metal gasto com risco, sujeira nas frestas e reflexo
tingido; vidro do celular refletindo a janela e deixando a
tela aparecer; madeira com veio e verniz. O dado é material
físico por superfície: cor base, rugosidade, metalicidade,
relevo/normal, e os termos que faltam — transmissão para vidro,
subsuperfície para pele, anisotropia para cabelo e metal
escovado, desgaste procedural nas bordas.

**Já tem.** `Material` com cor base, rugosidade, metalicidade,
relevo por ruído e iridescência; textura procedural (lisa,
xadrez, listras, ruído, pontos); sombreamento Lambert +
Blinn-Phong + Fresnel (fatias 16 e 18).

**Falta.** Transmissão/refração (vidro), subsuperfície (pele),
anisotropia (cabelo, metal escovado), textura por imagem com
UV de malha, mapas de rugosidade/relevo por ponto em vez de
valor único, desgaste de borda.

**Contorção atual.** Vidro vira superfície lisa refletiva sem
transparência; pele vira material fosco com relevo de ruído;
cabelo vira volume escuro com iridescência — lê como pintura,
não como material.

## 3. Luz global e sombra suave

**Dado inferido.** A luz das imagens não vem só da lâmpada:
rebate na parede e clareia o lado sombra do rosto, a janela
grande produz sombra de borda suave, o ambiente inteiro
reflete no vidro e no cromado, o pôr do sol da pirata tinge
céu, água e pele com a mesma paleta. O dado é iluminação
global: luz de área (janela, céu) com sombra suave por
amostragem, rebote difuso entre superfícies e ambiente como
imagem que ilumina e reflete.

**Já tem.** Luz pontual com atenuação, direcional, ambiente
constante, sombra projetada por raio com borda dura e rebote
de reflexo especular até dois saltos (fatia 18).

**Falta.** Luz de área e sombra suave, rebote difuso (a parede
clareando o rosto), ambiente com direção/cor por direção,
oclusão de contato entre corpos próximos.

**Contorção atual.** Ambiente constante finge o rebote sem
direção; sombra dura denuncia a fonte pontual; canto onde
objeto encosta no chão não escurece sozinho.

## 4. Câmera fotográfica e profundidade de campo

**Dado inferido.** As três fotos de celular têm fundo
desfocado e aparelho nítido, perspectiva de lente curta,
exposição e balanço de branco de foto; as fichas têm close com
profundidade rasa e cena aberta com tudo em foco. O dado é
câmera fotográfica: posição, lente/campo de visão, abertura
com foco a uma distância (o que está fora do plano de foco
borra), exposição e mapeamento de tom.

**Já tem.** Câmera com posição, olhar, cima e campo de visão;
amostras determinísticas de subpixel; brilho, mapeamento de
tom e vinheta na imagem 2D (fatias 16 e 18).

**Falta.** Abertura e distância de foco com desfoque por
profundidade de verdade no render, exposição declarada na
câmera, borrão de movimento.

**Contorção atual.** Desfoque 2D depois do render borra a
imagem inteira por igual; fundo e frente desfocam juntos se o
programa não separar camadas na mão.

## 5. Consistência de personagem e objeto

**Dado inferido.** a personagem é a mesma pessoa no close, no perfil,
de costas e diante do exército: mesmo rosto, mesma cicatriz do
lado esquerdo, mesma trança, mesma armadura e símbolo. o outro personagem idem,
inclusive a mão esquerda com veias negras em dois closes. O
celular das três fotos é o mesmo aparelho com a mesma interface
em três negócios. O dado é identidade reutilizável: objeto/
personagem definido uma vez como dado (malha + material +
marcas) e instanciado em várias poses, ângulos e cenas sem
mudar quem ele é.

**Já tem.** Cena imutável e forma como valor: dá para guardar
uma forma numa variável e reusar; superfície e material são
valores reusáveis (fatia 18).

**Falta.** Agrupar várias formas/malhas num objeto único com
transformação por instância — hoje reusar o corvo em outra
posição é recalcular cada elipsoide; pose articulada e
esqueleto estão ainda mais longe.

**Contorção atual.** Função que monta a cena de novo a cada
uso, com coordenadas repetidas e risco de divergir entre usos.

## 6. Composição, tipografia e interface em perspectiva

**Dado inferido.** A tela do celular mostra interface legível
em perspectiva: nome do negócio, avaliação, horário 15h30,
botão de escolher serviço — texto nítido sobre vidro inclinado.
As fichas compõem tipografia editorial, quadros de detalhe e
símbolo sobre o render. O dado é composição: texto e interface
como camada com fonte de verdade, projetada na superfície do
objeto ou composta sobre a imagem sem distorcer a leitura.

**Já tem.** Imagem 2D com mistura de camadas, montador em lote
e PNG próprio; tipografia 2D existe na máquina (fontes), mas
não como dado da Aprumo (fatias 15C e 16).

**Falta.** Fonte/texto como dado da linguagem, textura de
interface sobre malha (UV), composição editorial declarada.

**Contorção atual.** Texto desenhado traço a traço ou fora da
Aprumo; interface na tela do aparelho ainda não existe como
dado nosso.

## O corte da fatia 19 — cobertura das seis camadas

Foco de o autor em 31/12/2026: traduzir tudo daquela linguagem via
código para começar a produzir pela Aprumo — cobertura das
camadas como mecanismo explícito, mesmo que a primeira versão
de cada uma seja simples, em vez de aprofundar uma só. A base
continua sendo a camada 1 com a 5 (malha + objeto consistente),
sem a qual não há celular, cadeira, rosto nem manto para o
material vestir; sobre ela entram as outras quatro.

Implementado nesta fatia, nos dois motores e perfis, com o
mesmo pixel:

1. **Geometria/malha** — `Forma.malha(vértices, triângulos,
   superfície)`: malha triangular como dado, normal suave por
   vértice calculada da própria malha (média ponderada pela
   área), interpolada no triângulo; índice inválido, degenerado
   ou resto é ignorado. Esfera envolvente corta o raio antes de
   testar cada triângulo.
2. **Material físico** — `Material.físico(...)` com transmissão,
   subsuperfície e anisotropia como dado, e receitas nomeadas
   `vidro`, `pele`, `cabelo`, `tecido`, `metal_gasto`. Vidro
   atravessa dobrando pela lei de Snell; pele/laranja espalha
   por dentro e vaza pela borda; cabelo/metal escovado estica o
   brilho ao longo da tangente. Primeira versão simples: sem
   dispersão, cáustica, espessura nem volume.
3. **Luz** — `Luz3.área(posição, cor, intensidade, raio)`:
   janela com sombra suave pela fração visível amostrada em
   seis pontos determinísticos. Rebote difuso completo (luz
   global) continua fora nomeado.
4. **Câmera fotográfica** — `Câmera.fotográfica(..., abertura,
   foco)`: amostras no disco da lente convergem no plano de
   foco; fora dele, borra como foto.
5. **Consistência** — `Forma.grupo` define o objeto uma vez;
   `forma.transformada(posição, rotação, escala)` instancia o
   mesmo objeto em várias posições sem redefinir — o mesmo
   aparelho/personagem aparece igual. Pose articulada e
   esqueleto continuam fora.
6. **Composição** — `Imagem.sobrepor(camada, x, y, opacidade)`
   põe quadro de detalhe sobre o render; `Imagem.texto(...)`
   escreve com fonte 5×7 embutida como dado (acento cai para a
   letra base nesta versão). Interface em perspectiva sobre
   malha (UV) continua fora nomeada.

Prova: suíte verde nos dois perfis com testes novos em
`conformidade/compila/malha-objeto.apr` e
`conformidade/compila/camadas.apr`; cena v6 em
`casa/imagem-v6.apr` exercitando o conjunto — malha de
revolução, lanterna definida uma vez e instanciada três vezes,
vidro/laranja/pena/latão/tecido, janela de luz de área, câmera
com foco, legenda e quadro sobrepostos — PNG pela Aprumo,
tempo medido, limites nomeados sem fingir o nível das imagens
dele.
