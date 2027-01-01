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
  `api_fonte` e `formatar_fonte`.
- `motor/principal.apr` — CLI em Aprumo: `verificar` (com
  `--json`), `compilar`, `executar`, `contexto`, `api` e
  `formatar`. Sem arquivo, usa o `principal` de `aprumo.toml`.
- `motor/leitor.apr` e `motor/conferidor.apr` — leitor e
  conferidor em Aprumo (AST como dado, diagnósticos APR), a
  frente que analisa fonte sem o Python.
- `motor/exemplo.apr` — exemplo do subconjunto usado na prova.
- `motor/prova.apr` — analisa cada arquivo passado como
  argumento com leitor + conferidor e imprime aceita/recusa
  com código APR, um por linha.
- O executável `motor/aprumo-motor` e o C gerado dele não vão
  neste pacote (binário e artefato gerado de ~2 MB): são
  regeneráveis pelo passo 1 abaixo.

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

Pasta temporária só com elos para `gcc`, `ld` e `as`;
ambiente limpo, sem `python3` acessível:

```sh
$ env -i PATH=<pasta-sem-python> /bin/sh -c '...'
python3 no PATH: codigo 127
válido: exemplo.apr (manifesto: ["Argumentos", "Diário"])
verificar: 0
compilado: exemplo (C em exemplo.c)
compilar: 0
Bruno!, Ana!, Bia!
3628800
erro de estouro
site|manut
exemplo: 0
Bruno!, Ana!, Bia!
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
ferramenta de referência, selo `8831276263f94284`. Conferido
byte a byte idêntico ao da referência em 31/12/2026
(`diff` vazio). Quando a especificação ou a correspondência
mudarem: gerar o contexto novo pela referência, trocar os pedaços
de texto de `contexto_embutido` e conferir com `diff` contra a
referência. Divergência do embutido é bug, como manda a seção 9.

## Subconjunto que o motor confere e compila

Fora dele é `APR603` nomeando o limite, nunca tradução errada em
silêncio. Dentro:

- tipos `Inteiro`, `Lógico`, `Texto`, `Unidade`, `Intervalo`,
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
  do subconjunto (`APR603`) ou de corpo de `teste` não conferido.
- `contexto` idêntico byte a byte; `api` de
  `conformidade/auxiliar/clientes.apr` idêntica, ordenada por nome
  sem distinguir caixa.
- `verificar --json`, manifesto com acento (`"Diário"`), códigos
  de saída 0/1/2, `executar -- argumentos`, arquivo inexistente,
  comando desconhecido e biblioteca sem `principal` em `compilar`
  (`APR404`) conferidos contra a ferramenta atual.

## Limites nomeados (o que ainda falta)

- **O motor ainda não compila a si mesmo.** Ele usa `importe`,
  `Estrangeiras`, `Octetos` e biblioteca fora do próprio
  subconjunto. Ponto fixo (motor compilando motor com saída
  idêntica) é o alvo seguinte, não uma prova já feita.
- Fora do subconjunto (`APR603`): `Decimal`, `Flutuante`, `Mapa`,
  `Conjunto`, `Grade`, `Octetos` como tipo do programa, `Data`,
  `Duração`, arte/vídeo/fonte, rede, relógio, aleatório, ambiente,
  `Estrangeiras` no programa compilado pelo motor, `importe`,
  função como valor guardada, variante com mais de um conteúdo.
- `testar` não existe neste motor (recusado com código 2 nomeando
  o limite) e corpo de bloco `teste` é pulado sem conferência:
  programa cujo erro mora só no `teste` passa no `verificar` do
  motor. Não usar o motor como juiz de suíte ainda.
- Avisos `APR901`/`APR902` não são emitidos; sugestão de nome
  próximo em `APR207` não é gerada; diagnóstico humano não traz as
  linhas `esperado:`/`encontrado:`/`correção:` separadas da
  ferramenta atual (a mensagem principal carrega o fato).
- `formatar` é por tokens, linha a linha: canonicaliza
  palavra-chave sem acento, indentação e espaços, preserva
  comentário e literal, é idempotente no exemplo provado; não
  confere tipos e não quebra coleção/assinatura/registro por
  estrutura como o formatador canônico completo.
- `api` confere declarações e assinaturas, não corpos.
- `--perfil rapido|arvore` é aceito e validado, mas a
  representação do C gerado é única: fileira com cópia ao
  acrescentar, sem árvore, selo, setores nem lenhador. Semântica
  igual; desempenho de montagem grande não é o da árvore.
- Caminhos absolutos ou fora da pasta atual são recusados
  (`ForaDoAlcance`); a ferramenta atual aceita caminho absoluto.
- Recursão legítima além de 100 mil chamadas recebe `APR602` no
  programa gerado pelo motor.

## Rumo

Quando o motor cobrir o resto da biblioteca e compilar a si mesmo
até o ponto fixo, o Python vira legado de bootstrap; até lá, ele
continua sendo a referência que julga a equivalência.
