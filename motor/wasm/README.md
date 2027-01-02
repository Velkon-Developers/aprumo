# Playground da Aprumo em WebAssembly (verifica e executa)

O playground confere e executa código `.apr` no navegador, sem
servidor: o módulo wasm é o **leitor + conferidor + interpretador
escritos em Aprumo** (`motor/leitor.apr`, `motor/conferidor.apr`,
`motor/interpretador.apr`), não uma reimplementação em JavaScript.
Inválido mostra o diagnóstico humano com código APR; válido com
`principal` executa e mostra a saída do Diário (texto SVG sai
como está e a página desenha); válido sem principal ou sem saída
mostra `válido`.

## Peças

- `motor/playground.apr` — programa Aprumo mínimo: recebe a
  fonte como primeiro argumento, chama `analisar(fonte)` do
  conferidor e, válido, `executar_programa(fonte, ast)` do
  interpretador; imprime a saída do Diário, `válido` ou o
  diagnóstico humano com código APR.
- `motor/interpretador.apr` — interpretador do subconjunto do
  playground (cabeçalho do arquivo lista o que executa):
  principal com Diário/Argumentos vazios, Decimal exato
  (`19_90 + 10%` é `20,00`), funções/recursão, `se`/`caso`/
  `tente`, `para cada` em Lista/Intervalo, métodos comuns de
  Texto/Lista/Intervalo/Mapa/Conjunto/Octetos. Valores numa
  arena plana, estado encadeado, fluxo
  explícito — o desenho do conferidor.
- `motor/exemplos-playground/` + `motor/provar_playground.py` —
  exemplos executados (decimal, conta/texto, lista/intervalo,
  caso/tente, SVG procedural, limites) com
  saída comparada à do interpretador de referência.
- `motor/wasm/aprumo-wasm.c` + `cabecalhos/` — shim
  freestanding: declara e implementa só a libc que o C gerado
  referencia (alocador com lista livre e coalescência,
  texto/memória, `printf` dos formatos usados, captura de
  stdout/stderr num buffer, ajudantes `__int128` sem
  compiler-rt). O que o navegador não tem recusa nomeado:
  arquivos (`ENOENT`), fios (criar fio devolve erro),
  biblioteca estrangeira (`dlopen` nulo, libffi em erro) e
  zlib (`Z_BUF_ERROR`).
- `motor/wasm/construir.sh` — gera o C de `playground.apr`
  pela ferramenta atual (perfil **árvore**) e compila com
  `clang --target=wasm32 -nostdlib -Os`, `--gc-sections`
  cortando o runtime que o verificador não usa. Sem emcc,
  sem WASI. Saída em
  `publicacao/aprumo-linguagem/site/aprumo-verificador.wasm`.
- `publicacao/aprumo-linguagem/site/playground.html` —
  textarea, exemplos embutidos (19_90, 64 milhões, capacidade
  sem declarar) e JS mínimo: compila o módulo uma vez,
  instancia de novo a cada execução (globais e heap zerados),
  escreve a fonte em UTF-8 na memória, lê a saída e desenha
  SVG quando a saída é um documento SVG (via `<img>` com
  data URI: script de SVG não roda).
- `motor/wasm/provar.mjs` — prova fora do navegador (Node):
  os três exemplos com assert de saída executada e, com
  `--suite`, comparação de veredito contra o binário nativo
  `motor/prova` em `conformidade/passa` + `conformidade/recusa`
  (recusa é diagnóstico APR abaixo de 600; APR601/APR602 e
  saída do Diário são programa aceito que executou).

## Contrato do módulo

Exports inalterados: `memory`, `entrada_reservar(tamanho)
-> ponteiro`, `verificar(tamanho) -> código`,
`saida_dados()`, `saida_tamanho()`, `codigo_saida()`.
`verificar` monta `argv = {"playground", fonte}` e chama o
`main` gerado. `exit`/`abort` viram trap depois de guardar
o código; a saída parcial continua legível na memória.
Imports: só o Math do JavaScript (`env.sin/cos/tan/exp/log/
cbrt/asin/acos/atan/log2/log10/pow/atan2`), para os métodos
transcendentes de Flutuante do programa executado; página e
`provar.mjs` entregam esse `env`. Antes do interpretador era
zero imports porque o verificador não alcançava essas
funções e o `--gc-sections` as cortava.

## Medido em 01/01/2027 (Node, fora do navegador)

- Módulo só verificador: 1,53 MB (gzip ~415 KB), zero imports.
- Com interpretador (02/01/2027, build em /tmp, sem publicar):
  2,37 MB (gzip ~647 KB), imports só do Math. Exemplos de
  `motor/exemplos-playground/` executando no wasm entre
  21 ms e 293 ms; limite de 30000 passos em 876 ms e limite
  de profundidade (100 chamadas) com APR602 nomeado, sem
  trap, memória estável nos 64 MiB iniciais. Arena de
  valores em blocos de 64 foi o que segurou memória/tempo:
  acrescentar valor em lista grande copiava a arena e
  estourava 1 GiB em laço de 4000 voltas (medido).
- Exemplos do playground: 19_90 executa e imprime `10,00`,
  64 milhões imprime `64000000` e `213000001`, capacidade
  sem declarar recusada com APR402 e diagnóstico completo
  (esperado/encontrado/correção).
- Suíte: 87/88 vereditos idênticos ao nativo. A divergência
  é `ingles-codificacao.apr` (ISO-8859): texto de navegador
  é sempre UTF-8, então APR001 de codificação não chega ao
  conferidor — limite já documentado no leitor.
- Perfil rápido foi descartado por medição: vaza por desenho
  ("fileira morre com o processo") e passou de 1 GiB num
  arquivo de 9 KB (`cor-tela.apr`); no nativo, 1,36 GiB de
  RSS contra 93 MiB do perfil árvore.

## Limites nomeados

- **Executa um subconjunto, nomeado no interpretador.**
  `principal` pedindo capacidade além de Diário/Argumentos
  (Rede, arquivos, Relógio, Aleatório, Ambiente,
  Estrangeiras) verifica mas não executa: a página diz qual
  capacidade o playground não entrega. Arte e imagem
  (Imagem, Cor, Cena, Fonte, Vídeo e parentes), Grade,
  Data/Duração, `selo`, `restritos_ao_vocabulario` e método
  fora da tabela do interpretador recusam a execução
  nomeando o limite, sem fingir resultado. Bloco `teste` não
  executa (capacidade falsa só existe nele, APR403 fora).
- **Tetos de execução**: 30000 passos, 100 chamadas de
  profundidade e 200000 caracteres de saída do Diário.
  Laço ou recursão sem fim termina com erro nomeado em
  português (APR602 na profundidade), sem travar a aba.
- `importe` de outro arquivo não resolve (o conferidor
  recebe só o texto): nome importado entra como tipo
  desconhecido compatível, APR201–APR203 não são emitidos;
  usar o nome importado na execução recusa nomeando o
  limite. Limite do conferidor, não do wasm.
- Arquivo grande demora e usa memória: o conferidor monta a
  AST por concatenação de texto e busca linear. Medido:
  `cor-tela.apr` (9 KB) levou ~12 s e ~430 MiB no wasm
  (sem lenhador podando a quarentena: criar fio recusa no
  shim e a poda nunca roda). Trecho de playground é
  instantâneo; arquivo de projeto, não.
- Pilha wasm de 32 MiB (memória inicial 64 MiB) sem tratador
  de sinal: recursão do programa para no limite nomeado de
  100 chamadas (APR602) antes da pilha; recursão patológica
  do próprio conferidor em arquivo grande ainda pode virar
  trap do navegador. A página mostra a mensagem de limite.
- `Octetos` comprimidos, arte, rede, relógio de verdade e
  `Estrangeiras` não existem no módulo; se algum caminho do
  runtime os alcançar, a recusa é a do shim acima. O
  interpretador recusa essas capacidades antes, nomeando o
  limite, então o shim continua sendo só rede de segurança.
- A página precisa ser servida por HTTP (`fetch` do `.wasm`
  não funciona em `file://`).
