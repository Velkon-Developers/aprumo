# Aprumo — auditoria de arte e conta

Pedido de o autor em 31/12/2026: olhar direitinho cada coisa que falta
para fazer imagem/arte e conta de verdade, de forma completa — até
proporção áurea — sem se prender à listinha anterior (matemática,
binário no nativo, `para cada`). Só auditoria: nada implementado.

Fontes conferidas: `ESPECIFICACAO-v0.1.md` inteira,
`casa/imagem.apr`, `BIFURCACAO.md`, biblioteca e interpretador em
`aprumo/aprumo.py`, subconjunto e métodos do gerador em
`aprumo/gerador_c.py`.

Legenda: **I** = interpretador, **N** = nativo compilado (perfis
árvore e rápido, salvo nota). Prioridade: **E** = essencial para
redesenhar o corvo direito, **I** = importante, **D** = depois.
Nome novo citado aqui é proposta a conferir no dicionário pt-BR
antes de entrar, como manda a regra da casa; nenhum nome desta
auditoria está aprovado.

## Veredito curto

A Aprumo tem base de linguagem de aplicação — tipos, capacidades,
lista/mapa/conjunto, Decimal exato, conta conferida, dois perfis
rápidos — e quase nada de conta científica ou arte. O corvo saiu
por contorção: geometria inteira na mão, hash pequeno para não
estourar, recursão por ponto e PPM em texto pelo `Diário` com
conversão externa. Não é falta de uma função: são famílias
inteiras ausentes — constante matemática, trigonometria,
`Flutuante` no nativo, cor com alfa, tela/grade de pontos, forma
com preenchimento e contorno, ruído, fonte, animação, octeto
operável e formato binário.

Contagem aproximada, por itens nomeados nas tabelas abaixo
(agrupados quando compartilham estado): cerca de **190 itens
auditados**, dos quais uns **45 existem**, **35 existem parciais**
e **110 faltam**. Das faltas, umas **48 são essenciais** para o
redesenho direito do corvo; o resto é importante ou depois.

## O que já existe (base, para não auditar fantasma)

- `Inteiro` 64 bits com estouro definido, `Decimal` exato até 38
  dígitos com percentual e escala em português, conta conferida
  `resultado(...)`, nos dois motores.
- `Flutuante` 64 bits no interpretador: literal, `+ - * / %`,
  comparação, `analisar`, `para_texto`. **Fora do nativo.**
- `Lista`/`Mapa`/`Conjunto` com transformar/filtrar/reduzir/
  buscar/ordenar nos dois motores; registro, variantes, distinto.
- Capacidades no interpretador: arquivos (ler/escrever texto e
  octetos), rede, relógio, aleatório com semente SplitMix64
  contratual, ambiente, diário, argumentos — com falsas em teste.
  **No nativo só `Diário` e `Argumentos`.**
- `Octetos` no interpretador: `de`, `quantidade`, `para_texto`;
  `Texto.para_octetos`. **Fora do nativo.**
- Dois perfis de representação (árvore que floresce, trem-bala)
  com semântica idêntica.

## 1. Constantes e tipos numéricos

| Item | Estado | Motor | Erro/contorção que a falta causa | Prioridade |
|---|---|---|---|---|
| π, τ (2π), e, proporção áurea φ, √2, ln 2, ln 10, γ (Euler–Mascheroni), infinito, não-número nomeado, maior/menor flutuante, épsilon de máquina | falta | — | cada programa digita aproximação própria; duas aproximações de π no mesmo desenho desalinham ângulo e anel; φ digitado à mão erra a composição áurea em silêncio | E (π, τ, e, φ); I (resto) |
| Constante de módulo calculada (só literal hoje) | parcial | I/N | `seja PHI = (1 + raiz(5)) / 2` não declara; constante vira número mágico sem origem | E |
| `Flutuante` no nativo (literal, conta, comparação, ordenar, lista) | falta | N recusa `APR603` | arte compilada é obrigada a conta inteira; elipse inclinada vira álgebra de inteiros com risco de estouro | E |
| Conversões: Inteiro→Flutuante, Decimal→Flutuante, Flutuante→Inteiro (truncar/arredondar conferido), Flutuante→Decimal | falta | — | coordenada inteira não entra na trigonometria; ponto calculado não volta para pixel sem contorção | E |
| Formatar flutuante com casas, sinal, largura; analisar com expoente completo | parcial | I | depurar coordenada e gerar PPM/CSV sai com dígito demais ou de menos | I |
| Inteiro sem sinal, 8/16/32 bits, aritmética que volta (wrapping) declarada | falta | — | hash e cor empacotada precisam de volta módulo 2⁶⁴; hoje hash é pequeno e fraco para não dar `APR601` | I |
| Operadores de bits: e/ou/xor bit a bit, deslocar, girar, contar bits, inverter | falta | — | CRC, PNG, hash, empacotar RGBA e máscara viram divisão/resto lentos e ilegíveis | E (para PNG/hash) |
| Racional exato, complexo, inteiro grande, aritmética de intervalo | falta | — | fractal de Mandelbrot/Julia e conta exata de proporção pedem complexo/racional; sem eles, par de flutuantes na mão | D |
| Ângulo como distinto (graus × radianos) com conversão | falta | — | grau passado onde radiano era esperado gira a forma errada sem diagnóstico | I |
| Comparação aproximada de flutuante (perto, com tolerância) | falta | — | `==` em flutuante falha em teste de geometria e ponto calculado | I |

## 2. Matemática elementar

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| seno, cosseno, tangente; arco-seno/cosseno/tangente; arco-tangente de dois argumentos (`atan2`) | falta | — | rotação, anel de selos por ângulo, espiral áurea e órbita são impossíveis sem tabela ou álgebra inteira; foi a contorção central do corvo | E |
| seno/cosseno hiperbólicos e inversas | falta | — | curva catenária e easing hiperbólico sem caminho | D |
| exponencial, logaritmo natural, base 10, base 2, log de base qualquer, `expm1`/`log1p` precisos | falta | — | decaimento, brilho logarítmico, escala de cor e som sem fórmula | E (exp/log); I (precisos) |
| potência (flutuante e inteira), raiz quadrada, raiz cúbica, hipotenusa | falta | — | distância euclidiana, normalizar vetor e φ = (1+√5)/2 não se escrevem | E |
| absoluto, sinal, mínimo/máximo de dois e de lista, limitar (clamp) | falta (só na mão, como em `imagem.apr`) | — | cada programa redefine `absoluto`/`limitar`; definição divergente entre módulos | E |
| piso, teto, arredondar (meio-para-par e meio-para-cima), truncar, parte fracionária | falta | — | pixel, célula de ruído e quantizar cor sem operação nomeada; divisão inteira trunca para o lado errado em negativo | E |
| resto euclidiano e módulo sempre positivo; divisão com resto junto | parcial (`%` com sinal do dividendo) | I/N | ângulo e coordenada negativa caem fora do anel/célula; hash de célula negativa quebra | E |
| maior divisor comum, mínimo múltiplo comum, fatorial, combinação | falta | — | grade, ritmo e combinatória na mão | D |
| gama, erro (erf), Bessel, beta incompleta | falta | — | estatística e difusão sem biblioteca | D |
| soma/produto/média/mediana/desvio de lista numérica | parcial (`reduzir` monta) | I/N | cada análise reescreve redução e erra a média de lista vazia | I |
| Determinismo da matemática entre motores (mesmo seno no I e no N, tolerância de conformidade) | falta (sem decisão) | — | imagem muda de pixel ao compilar; teste dourado falha sem bug | E (decidir junto) |
| Domínio inválido definido: raiz de negativo, log de zero/negativo, arco fora de [-1,1] — não-número ou `Resultado`? | falta (sem decisão) | — | cada função futura inventa política; erro silencioso em desenho | E (decidir junto) |

## 3. Interpolação, suavização e curvas

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| interpolação linear (lerp) de número, ponto e cor; inverso dela | falta (mistura inteira na mão) | — | gradiente e mistura refeitos por programa, com arredondamento divergente | E |
| suavização: passo suave (smoothstep), mais suave, entrada/saída cúbica, elástica, quique | falta | — | transição e borda macia viram polinômio solto sem nome | E (passo suave); I (resto) |
| Bézier quadrática/cúbica, spline (Catmull-Rom), ponto e tangente na curva | falta | — | contorno de asa, galho curvo e caligrafia sem curva de verdade; segmento reto denuncia | I |
| comprimento de arco e ponto por distância na curva/caminho | falta | — | selo espaçado por igual no anel e traço animado sem medida | I |
| interpolação de ângulo pelo caminho curto; de quatérnio (slerp) | falta | — | rotação gira pelo lado longo | D |

## 4. Aleatório, ruído, hash e fractal

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Aleatório com semente no nativo; flutuante entre 0 e 1; normal (gaussiano); embaralhar/escolher no nativo | parcial | I sim, N não | arte compilada não sorteia estrela/folha reproduzível; semente vira hash caseiro | E |
| Hash determinístico de inteiro/par/texto, estável entre motores e versões | falta | — | célula de estrela/folha depende de hash fraco inventado; mudar motor muda o céu | E |
| Ruído de valor 1D/2D/3D com semente; Perlin/simplex; fBm (oitavas), turbulência, domínio deformado | falta | — | nuvem, copa, textura, terreno e mármore sem matéria-prima; folha vira círculo por célula | E (valor 2D + fBm); I (Perlin) |
| Ruído celular (Worley), distância ao ponto mais próximo | falta | — | pedra, escama e vitral sem célula natural | D |
| Amostragem: disco de Poisson, jitter de grade, sequência de baixa discrepância | falta | — | estrela agrupada e folha alinhada em grade denunciam o truque | I |
| Fractal iterado com escape (Mandelbrot/Julia), sistema-L para árvore | falta (sem complexo/laço) | — | árvore florescendo de verdade e fractal pedem iteração com parada | I |

## 5. Geometria: vetor, matriz, transformação

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Ponto/Vetor 2D e 3D como tipo ou registro do núcleo, soma, escala, produto escalar/vetorial, norma, normalizar, distância, ângulo | falta (registro na mão) | — | cada programa inventa `Cor`/ponto próprio e incompatível; geometria não compõe | E |
| Matriz 2D/3D, transformação afim (transladar, girar, escalar, cisalhar), compor e inverter, aplicar em ponto/forma | falta | — | girar elipse foi álgebra inteira embutida; forma girada/escalada não se reutiliza | E |
| Quatérnio, rotação 3D, projeção perspectiva/ortográfica, câmera | falta | — | cena 3D e objeto girando sem caminho | D |
| Retângulo, círculo, elipse, segmento, polígono como valores; caixa envolvente, interseção, contém ponto, distância ponto-segmento/polígono | falta (predicado na mão) | — | `dentro_círculo`/`perto_segmento` redefinidos por programa, com borda divergente | E |
| Recorte (clip) de forma/janela, união/interseção/diferença de caminho | falta | — | lua cortando galho e máscara de copa sem operação | I |
| Triangulação de polígono, casco convexo, polígono com furo | falta | — | preencher forma côncava e letra sem base | D |

## 6. Cor

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Tipo `Cor` com alfa (RGBA), construtores por canal e por hexadecimal | falta (registro de 3 inteiros) | — | sem alfa não há sobreposição macia, sombra nem folha translúcida | E |
| Mistura/composição alfa (sobre, multiplicar, tela, luz suave), alfa pré-multiplicado × reto | falta | — | camada sobre camada vira conta canal a canal com erro de borda | E |
| Espaços: sRGB linear × gama, HSL/HSV, Lab/LCH/OKLab, conversão entre eles | falta | — | gradiente negro→dourado em sRGB cru passa por cinza sujo; matiz não gira | I |
| Gradiente linear/radial/cônico com paradas, repetir/espelhar | falta (mistura por y na mão) | — | céu e lua refeitos por programa; parada de cor sem nome | E |
| Paleta, cor nomeada, interpolar paleta, quantizar para paleta | falta | — | identidade negro/dourado sem paleta declarada e reusável | I |
| Perfil de cor/ICC, gama no arquivo, cor 16 bits, HDR | falta | — | PNG sai sem perfil e muda de tom em outra tela | D |

## 7. Tela, forma e rasterização

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Tipo imagem/tela: largura, altura, obter/definir ponto, preencher, copiar região | falta | — | desenho é função pura ponto a ponto; não há onde pintar, corrigir nem compor | E |
| Desenhar: ponto, linha com espessura e ponta, retângulo, círculo/elipse, triângulo, polígono, caminho com preenchimento e contorno | falta | — | forma é predicado booleano por pixel; contorno, junção e tampa não existem | E |
| Antisserrilhamento (cobertura por subamostra ou distância) | falta | — | borda de corvo/lua serrilhada; supersampling na mão multiplica custo | E |
| Camada, máscara, recorte, opacidade de grupo, modo de mistura | falta | — | compor cena é aninhar `se` por pixel, ordem de pintura implícita e frágil | I |
| Filtro: desfoque (caixa/gaussiano), nitidez, borda, convolução, brilho/contraste/gama, inverter, limiar | falta | — | brilho da lua, sombra e névoa sem operação | I |
| Redimensionar (vizinho, bilinear, Lanczos), girar imagem, recortar, espelhar, amostrar com filtro | falta | — | miniatura e textura sem caminho; amostrar vira obter ponto seco | I |
| Padrão/textura repetida, preenchimento por imagem | falta | — | pena, escama e papel sem repetição | D |
| Sombra projetada, brilho externo, gradiente de forma | falta | — | profundidade só por cor chapada | D |

## 8. Texto e fonte na imagem

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Fonte: carregar, tamanho, medir texto, desenhar glifo, negrito/itálico | falta | — | selo, título e assinatura não entram na imagem; letra desenhada por segmento | I |
| Quebra de linha, alinhamento, espaçamento, kerning, ligadura, forma complexa (árabe/emoji) | falta | — | texto longo estoura a tela sem medida | D |
| Texto como caminho (contorno vetorial), texto em curva | falta | — | letra com gradiente/contorno impossível | D |
| Operações de `Texto`: obter caractere/ponto de código, fatiar, repetir, preencher, maiúsculas/minúsculas, começa/termina com, substituir | parcial (quantidade, aparar, separar, conter) | I/N parcial | montar PPM e analisar argumento com contorção; fonte bitmap caseira sem acesso a caractere | I |

## 9. Animação e tempo

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Relógio monotônico de alta resolução (milissegundo/nanossegundo), dormir, quadro por segundo | parcial (`Data` de segundo) | I; N sem relógio | animação e medição fina sem tempo; quadro vira chute | I |
| Linha do tempo, quadro-chave, interpolação por tempo, repetição/vaivém | falta | — | movimento refeito por programa sem relógio de cena | D |
| Sequência de quadros, GIF/vídeo, sincronizar som | falta | — | corvo voando não sai da linguagem | D |
| Entrada interativa: janela, mouse, teclado, toque, GPU/shader | falta (fora do desenho atual) | — | arte interativa e prévia ao vivo sem porta; decisão de escopo, não só biblioteca | D |

## 10. Repetição, coleção e grade

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| `para cada` sobre lista/intervalo/texto, com efeito e atribuição; `enquanto`; parar/continuar nomeados | falta (recursão e método) | — | varrer 614.400 pontos é recursão por ponto; pilha e legibilidade pagam | E |
| Intervalo numérico (de/até/passo) como valor e gerador de lista; enumerar com índice; parear listas (zip) | falta | — | coordenada x/y sem índice junto; grade vira recursão dupla manual | E |
| Gerar lista por função do índice; repetir valor; fatiar; inverter; concatenar; inserir/remover por índice; definir por índice | parcial (acrescentar/remover valor) | I/N | montar linha de pixel e grade sem operação de posição | E |
| Grade/matriz como tipo (largura×altura, obter/definir, vizinhos, transformar) | falta (lista de listas na mão) | — | imagem, mapa e tabuleiro sem vizinhança nem índice 2D conferido | E |
| Ordenar por chave/comparador; mínimo/máximo/soma por chave; agrupar; janelas deslizantes; pedaços (chunks) | parcial (ordenar natural) | I/N | folha ordenada por profundidade e média móvel na mão | I |
| Montador público de lista/texto/octetos com reserva de capacidade | parcial (interno do motor) | N interno | acumular saída grande depende de prova de não-publicação do gerador | I |
| Função como valor em registro/coleção e no nativo fora de método de lista; genérico do usuário | parcial | I parcial, N recusa | pincel/efeito parametrizado e biblioteca de arte genérica sem compor | I |
| `importe` no nativo; pacote/módulo de biblioteca além do núcleo | parcial | I sim, N não | biblioteca de arte em módulo próprio não compila | E (para biblioteca crescer) |

## 11. Octetos, arquivo e formato binário

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| `Octetos` operável: obter octeto, fatiar, concatenar, acrescentar, repetir, comparar, para lista | parcial (`de`, quantidade, para_texto) | I; N não | montar PNG é impossível: não se lê nem junta o binário | E |
| Codificar/decodificar inteiro 16/32/64 com ordem de octetos, flutuante binário, hexadecimal/base64 | falta | — | cabeçalho de formato e cor hexadecimal sem caminho | E |
| Soma de conferência: CRC32, Adler32; compressão zlib/DEFLATE (e descompressão) | falta | — | PNG exige CRC e DEFLATE; sem eles, só PPM em texto gigante | E |
| Escrever/ler arquivo no nativo com restrição de pasta; manifesto com escrita | falta | N recusa capacidade | programa compilado não salva a própria imagem; `Diário` vira cano de saída | E |
| Formato imagem: escrever PNG (8 bits RGB/RGBA), ler PNG; PPM binário; BMP | falta | — | conversão externa obrigatória — foi o contorno do corvo | E (PNG escrever); I (ler) |
| JPEG/WebP/GIF, metadado EXIF/ICC, PNG 16 bits/paleta/entrelaçado | falta | — | foto e arquivo final de publicação sem formato | D |
| Escrita em fluxo/pedaços (não montar arquivo inteiro na memória) | falta | — | imagem grande estoura memória antes de salvar | I |

## 12. Desempenho de varredura e prova

| Item | Estado | Motor | Erro/contorção | Prioridade |
|---|---|---|---|---|
| Varredura de grade rápida nos dois perfis (montador, vetor, paralelismo por faixa com `escopo` futuro) | parcial (montador interno) | N | ponto a ponto com função por pixel; 0,45 s hoje vira minutos em 4K/antisserrilhado | E |
| Medir tempo do programa (relógio monotônico) e perfilamento nomeado | falta | — | otimizar desenho sem número; regressão de arte invisível | I |
| Teste dourado de imagem: comparar PNG/pixel com tolerância, diferença visual | falta | — | redesenho muda sem ninguém ver; conformidade não cobre arte | I |
| Exemplo de arte na suíte (exemplo é teste) | falta | — | biblioteca de arte nasce sem prova, contra a regra da casa | E (ao implementar) |

## Corte proposto da fatia 15

Essencial para redesenhar o corvo direito, sem tentar a
biblioteca inteira de uma vez. Três blocos que se provam juntos
no redesenho:

**15A — Conta de verdade.** `Flutuante` no nativo nos dois
perfis; conversões Inteiro/Decimal↔Flutuante conferidas;
constantes π, τ, e, φ (e infinito/não-número nomeados);
seno/cosseno/tangente e inversas com `atan2`; exponencial,
logaritmo, potência, raiz quadrada/cúbica, hipotenusa;
absoluto, sinal, mínimo/máximo, limitar, piso/teto/arredondar/
truncar/fração; módulo euclidiano; interpolar e passo suave;
decisão escrita de domínio inválido e de determinismo entre
motores, com conformidade por tolerância.

**15B — Repetição e grade.** `para cada` sobre lista e
intervalo (com índice), intervalo numérico, gerar lista por
índice, fatiar/inverter/concatenar/definir por índice; grade
como tipo com obter/definir/vizinhos; `importe` no nativo para
a biblioteca de arte morar em módulo próprio.

**15C — Cor, tela e arquivo.** `Cor` RGBA com mistura alfa e
gradiente linear/radial; tela/grade de pontos com preencher,
linha, retângulo, círculo/elipse, triângulo/polígono e
antisserrilhamento por cobertura; aleatório com semente no
nativo, hash determinístico e ruído de valor 2D com fBm;
`Octetos` operável com bits/deslocamento, CRC32/Adler32,
DEFLATE, escrita/leitura de arquivo no nativo restrita, e
escrever PNG RGB/RGBA 8 bits pela própria Aprumo.

Prova da fatia: redesenhar o corvo usando só o novo — anel de
selos por ângulo com τ, composição com φ, copa por ruído,
alfa e gradiente, PNG escrito pela linguagem sem conversão
externa — com teste dourado de imagem na suíte e x1 curto
conferido para o trem-bala não pagar a arte.

Fora da 15, nomeado para não inchar: fonte/texto na imagem,
curva de Bézier e caminho completo, espaço de cor perceptual,
filtro/redimensionar, animação/vídeo, 3D/quatérnio, JPEG/WebP,
janela/GPU. Importante ou depois, por proposta com o erro que
evita.
