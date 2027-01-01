# Bootstrap do motor nativo da Aprumo (fatia 23)

O motor é a ferramenta da Aprumo escrita em Aprumo: verificador,
gerador de C e CLI sem depender de Python para rodar. O Python
continua sendo a referência e o caminho de bootstrap até o motor
provar equivalência total; nada aqui aposenta a ferramenta atual.

## Arquivos

- `motor/gerador.apr` — verificador + gerador de C em Aprumo.
  Recebe a **fonte Aprumo** do subconjunto abaixo e emite C
  compilável com gcc. Não há AST em S-expressões ainda na casa;
  quando a peça do leitor entregar AST, o gerador passa a receber
  a árvore e a fonte direta vira caminho de compatibilidade. O
  formato de entrada está documentado no topo do arquivo.
  API pública: `analisar_fonte` (verifica e gera C, com manifesto),
  `analisar_fonte_testes` (gera o executável de `testar`),
  `api_fonte` e `formatar_fonte`.
- `motor/principal.apr` — CLI em Aprumo: `verificar` (com
  `--json`), `compilar`, `executar`, `testar`, `contexto`, `api`
  e `formatar`. Sem arquivo, usa o `principal` de `aprumo.toml`.
  O resolver de `importe` mora aqui: coleta o grafo, emite
  marcadores internos por módulo/importe na fonte junta e guarda
  o mapa linha da fonte junta -> arquivo/linha originais.
- `motor/provar_limites.py` — prova executável dos três limites
  residuais resolvidos em 01/01/2027 (flutuante estrangeiro,
  colisão entre módulos, `testar`); constrói o motor em pasta
  temporária ou recebe o caminho de um motor já construído.
- `motor/exemplo.apr` — exemplo do subconjunto usado na prova.
- `motor/aprumo-motor` e `motor/aprumo-motor.c` — executável do
  motor e o C que o gerador atual emitiu para ele (artefato de
  bootstrap; regenerável pelo passo 1 abaixo).

## Bootstrap

1. Compilar o motor uma vez pelo caminho atual (Python + gcc):

   ```sh
   ./aprumo/aprumo compilar motor/principal.apr -o motor/aprumo-motor
   ```

   Na prova de 31/12/2026 levou cerca de 2 minutos e gerou
   executável de 4,2 MB. O manifesto do motor é
   `["Argumentos", "LeituraDeArquivos", "EscritaDeArquivos", "Estrangeiras"]`.

2. Daí em diante o executável roda sozinho. Para compilar um
   programa ele chama o `gcc` do sistema
   (`gcc -O2 -std=gnu11 -o saída saída.c -lm`), como o gerador
   atual também faz; gcc é o compilador C do sistema, não uma
   dependência de linguagem da ferramenta.

3. Caminhos são relativos à pasta atual (a capacidade de arquivos
   do motor é restrita a ela): rode da pasta do programa e passe
   caminhos relativos. Caminho absoluto é recusado — limite
   nomeado abaixo.

## Prova sem Python (31/12/2026)

Diretório `/tmp/sem-python` só com elos para `gcc`, `ld` e `as`;
ambiente limpo, sem `python3` acessível:

```sh
$ env -i PATH=/tmp/sem-python /bin/sh -c '...'
python3 no PATH: codigo 127
válido: exemplo.apr (manifesto: ["Argumentos", "Diário"])
verificar: 0
compilado: exemplo (C em exemplo.c)
compilar: 0
Caio!, Ana!, Bia!
3628800
erro de estouro
site|manut
exemplo: 0
Caio!, Ana!, Bia!
3628800
erro de estouro
ola
executar: 0
formatado: exemplo.apr
formatar: 0
```

Ou seja: verificar, compilar, executar e formatar funcionam sem
Python no caminho, e o executável gerado pelo motor roda.

## Fronteira com a libc (nomeada)

A língua ainda não tem capacidade de processo nem código de saída
arbitrário (`principal` devolve 0 ou 1; a ferramenta precisa de
2). O motor declara `Estrangeiras` no manifesto, restrito a
`["c"]`, e negocia com a libc só para: `system` (chamar o gcc e
rodar o executável gerado), `write` (stdout/stderr exatos, sem o
prefixo do Diário), `fflush` (não inverter ordem com o processo
filho) e `exit` (código exato 0, 1 ou 2). Capacidade `Processo`
própria é o passo seguinte; até lá esta é a fronteira declarada,
não um contorno escondido. Consequência: o motor é para o
executável nativo; no interpretador, o `exit` via FFI encerra o
processo hospedeiro.

## Contexto embutido

`contexto` imprime o pacote embutido em `principal.apr`
(`contexto_embutido`), gerado de `./aprumo/aprumo contexto` da
ferramenta de referência, selo `9a605550b8b59bf4`. Conferido
byte a byte idêntico ao da referência em 31/12/2026
(`diff` vazio). Em 01/01/2027 o selo da referência já mudou
(contexto em camadas) e o embutido está defasado: regenerar é
passo separado, não afirmar identidade até lá. Quando a especificação ou a correspondência
mudarem: gerar o contexto novo pela referência, trocar os pedaços
de texto de `contexto_embutido` e conferir com `diff` contra a
referência. Divergência do embutido é bug, como manda a seção 9.

## Subconjunto que o motor confere e compila

Fora dele é `APR603` nomeando o limite, nunca tradução errada em
silêncio. Dentro:

- tipos `Inteiro`, `Flutuante`, `Lógico`, `Texto`, `Unidade`,
  `Intervalo`,
  `Lista<T>`, `Opcional<T>`, `Resultado<T, E>`, registro,
  variantes com construtor de zero ou um conteúdo, distinto sobre
  tipo do subconjunto; erros `ErroDeConta`, `ErroDeArquivo`,
  `ErroDeAnálise`;
- função, constante de módulo, `seja`, `variável`, atribuição,
  `retorne`, `se`/`senão`, `caso` exaustivo, `tente`,
  `resultado(conta de Inteiro)`, `para cada` em `Lista` e
  `Intervalo` com `pare`/`continue`, recursão (guarda de pilha:
  além de 100 mil chamadas é `APR602`, não estouro do processo);
- conta de `Inteiro` conferida (`APR601` fora de
  `resultado(...)`, `Erro` dentro), `Texto + Texto`, comparação e
  igualdade estrutural;
- `Flutuante` inteiro da seção 7.3 menos `para_decimal`:
  literal com `f` ou expoente, operadores, constantes nomeadas,
  trigonometria/exponencial/logaritmos/potência/raízes pela
  libm, `analisar`, `para_texto` na forma curta da referência,
  `para_inteiro` conferido e `Lista<Flutuante>.ordenar` em
  ordem total (não-número por último, `-0.0` antes de `0.0`);
  método de `Inteiro` que pode falhar (`absoluto`, `limitar`,
  `módulo_euclidiano`) segue a conta: `APR601` fora de
  `resultado(...)`, `Erro(ErroDeConta...)` dentro;
- métodos de `Texto`, `Inteiro`, `Lógico`, `Intervalo` e `Lista`
  listados no topo de `gerador.apr`, incluindo
  `transformar`/`filtrar`/`buscar`/`reduzir` com função anônima
  literal ou função nomeada;
- `principal` com `Diário`, `Argumentos`, `LeituraDeArquivos` e
  `EscritaDeArquivos` (leitura/escrita com raiz restrita, sem
  escapar por `..`, caminho absoluto ou elo simbólico), devolvendo
  `Unidade` ou `Resultado<Unidade, E>`;
- entrada sem acento nas palavras-chave, comentário `//`, literal
  `Inteiro` com milhar em ponto e escala em português.

- `Octetos` e `ErroDeTexto` (métodos no topo de `gerador.apr`),
  `ler_octetos`/`escrever_octetos` nas capacidades de arquivo;
- `Estrangeiras` no programa compilado, com runtime próprio:
  `restritas_a`, `abrir`, `declarar`, `chamar`, `fechar`, valores
  inteiro/flutuante/texto/octetos/ponteiro/unidade
  (`de_flutuante`/`como_flutuante`/`como_ponteiro`/`selo`
  incluídos), bilhete que vence ao fechar (`BilheteVencido`).
  Parâmetro e retorno `flutuante` funcionam **sem libffi**: o
  gerador emite despacho por protótipos tipados para todos os
  padrões de classes inteiro/flutuante até 8 parâmetros e quem
  monta registradores/pilha da ABI é o compilador C. Argumento
  que não traduz (tipo trocado, `inteiro32` fora da faixa, texto
  com nulo interno) recusa `ArgumentoInválido` sem chamar.
  Limite: célula/memória de `ValorEstrangeiro`
  (`ler_*`/`escrever_*`/`avançar`/`conteúdo`) fora do
  subconjunto, `APR603` nomeando;
- `importe "caminho" { nomes }` multi-módulo com espaço de
  nomes de verdade: relativo à pasta do arquivo (importe pode
  quebrar em várias linhas), dependência primeiro, diamante sem
  duplicar, cada declaração qualificada pelo módulo dono —
  mesmo nome público ou privado em módulos diferentes não
  colide, construtor homônimo resolve pelo tipo esperado,
  privado de outro módulo não vaza. Ciclo `APR203`, inexistente
  `APR202`, não público/inexistente `APR201`, importado contra
  próprio ou contra importado `APR204`, não usada `APR206`;
  diagnóstico humano e JSON apontam arquivo/linha originais
  pelo mapa do CLI, e `api` lista só os públicos da raiz (com
  análise completa, corpo incluído). `formatar` continua no
  arquivo único;
- bloco `teste` conferido sempre: `verificar` recusa erro
  dentro de teste, e `testar` roda cada teste da raiz isolado,
  na ordem do arquivo, com `verifique` nomeando arquivo, linha
  e expressão; estouro de conta e pilha esgotada falham só
  aquele teste. Capacidades falsas do subconjunto só dentro de
  teste (`APR403` fora): `Diário.falso`, `Argumentos.falsos`,
  `LeituraDeArquivos.falsa` (literal de mapa texto=>texto ou
  `Mapa.vazio()`, arquivos falsos completos em memória),
  `EscritaDeArquivos.falsa` e `Estrangeiras.falsas` (abre nome
  declarado, declarar símbolo recusa `SímboloNãoEncontrado`).

Diagnósticos usam os códigos APR do catálogo nos casos cobertos
(ex.: `APR001`–`APR006`, `APR101`–`APR104`, `APR204`/`APR205`/
`APR207`, `APR301`–`APR321`, `APR401`–`APR404`, `APR501`–`APR509`,
`APR601`/`APR602` em execução, `APR603` fora do subconjunto).

## Equivalência medida em 31/12/2026

- `conformidade/compila/`: `lista`, `registro-texto`, `entrada`,
  `montador`, `arborizado`, `versoes` e `intervalo` compilados
  pelo motor e pela ferramenta atual produzem saída idêntica.
  Os demais são recusados com `APR603` nomeando o limite
  (Decimal, arte, vídeo, fonte, importe etc.).
- `conformidade/recusa/`: código APR igual ao esperado nos casos
  do subconjunto; divergências restantes são de construção fora
  do subconjunto (`APR603`). Corpo de `teste` é conferido.
- `contexto` idêntico byte a byte; `api` de
  `conformidade/auxiliar/clientes.apr` idêntica, ordenada por nome
  sem distinguir caixa.
- `verificar --json`, manifesto com acento (`"Diário"`), códigos
  de saída 0/1/2, `executar -- argumentos`, arquivo inexistente,
  comando desconhecido e biblioteca sem `principal` em `compilar`
  (`APR404`) conferidos contra a ferramenta atual.

## Ponto fixo provado (01/01/2027, refeito após os três limites)

Geração 0: a referência Python compila `motor/principal.apr`.
Geração 1: o motor compila `motor/principal.apr` (o `importe`
resolve `gerador`). Geração 2: a geração 1 compila o mesmo
arquivo. O C das gerações 1 e 2 é idêntico byte a byte (`cmp`
vazio), SHA-256
`1aaeec8ff1743ea5f9211175c53cf470d6a6f1d9d7e71df5d4c91d4adf6ae7a5`,
C de 1.963.884 bytes, executável de 3.179.504 bytes, ~1 min 23 s
a 1 min 36 s por geração nesta máquina (gcc do C grande
incluído). A geração 2 verifica a própria fonte. Prova dos três
limites: `python3 motor/provar_limites.py` (22 conferências,
todas passando com o motor construído em pasta temporária).
Nada publicado: artefato de bootstrap no repositório não foi
regenerado sem sim do Caio.

A autocompilação achou e corrigiu bugs reais do motor: apelido
`negacao` virando palavra-chave, `para cada` sem `;` no C,
corpo de laço em expressão de Unidade descartado, pilha padrão
insuficiente para a própria fonte (runtime amplia o limite) e
lista com cópia a cada acrescentar estourando memória (runtime
cresce geometricamente, copia só ao ramificar de versão antiga,
imutabilidade preservada; `juntar` com alocação única).

## Limites nomeados (o que ainda falta)

- Fora do subconjunto (`APR603`): `Decimal` (e
  `Flutuante.para_decimal`), `Mapa` geral (só literal
  texto=>texto e `Mapa.vazio()` como argumento de
  `LeituraDeArquivos.falsa`), `Conjunto`, `Grade`, `Data`,
  `Duração`, arte/vídeo/fonte, rede, relógio, aleatório,
  ambiente e as falsas dessas capacidades, função como valor
  guardada, variante com mais de um conteúdo, célula/memória
  de `ValorEstrangeiro`.
- Sombreamento local de nome de módulo (`seja`, parâmetro,
  `para cada` ou padrão de `caso` com o nome de uma função do
  módulo) a referência aceita e o motor ainda recusa `APR204`;
  tipo declarado depois do uso em assinatura a referência
  aceita e o motor recusa `APR207`. Divergências pré-existentes,
  nomeadas, fora dos três limites desta rodada.
- Avisos `APR901`/`APR902` não são emitidos; sugestão de nome
  próximo em `APR207` não é gerada; diagnóstico humano não traz as
  linhas `esperado:`/`encontrado:`/`correção:` separadas da
  ferramenta atual (a mensagem principal carrega o fato).
- `formatar` é por tokens, linha a linha: canonicaliza
  palavra-chave sem acento, indentação e espaços, preserva
  comentário e literal, é idempotente no exemplo provado; não
  confere tipos e não quebra coleção/assinatura/registro por
  estrutura como o formatador canônico completo.
- `--perfil rapido|arvore` é aceito e validado, mas a
  representação do C gerado é única: fileira com crescimento
  geométrico e cópia ao ramificar, sem árvore, selo, setores
  nem lenhador. Semântica igual; desempenho de montagem grande
  não é o da árvore.
- Caminhos absolutos ou fora da pasta atual são recusados
  (`ForaDoAlcance`); a ferramenta atual aceita caminho absoluto.
- Recursão legítima além de 100 mil chamadas recebe `APR602` no
  programa gerado pelo motor.

## Regra da casa

Nada disto foi publicado. Na referência Python, o toque foi só
a correção de `Estrangeiras.falsas` (especificação e contexto já
diziam `falsas`; conferidor e interpretador só aceitavam
`falsa`/`falso`/`falsos`) e o caso de conformidade
`passa/teste-estrangeira-falsa.apr` que a prova. Especificação,
correspondência e contexto não mudaram: a semântica dos três
limites já estava especificada, o motor é que chegou nela.
Quando o motor cobrir o resto da biblioteca e compilar a si mesmo
até o ponto fixo, o Python vira legado de bootstrap; até lá, ele
continua sendo a referência que julga a equivalência.
