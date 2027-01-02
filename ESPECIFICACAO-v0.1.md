# Aprumo — especificação v0.1

- **Nome:** Aprumo (aprovado por Caio em 30/12/2026; colisão de nome
  a conferir antes de qualquer publicação).
- **Versão:** 0.1.
- **Estado:** rascunho aprovado para especificação em 30/12/2026.
  Nada publicado; nenhum compilador existe ainda. Esta especificação
  é o contrato que um compilador futuro deve cumprir.
- **Extensão de arquivo:** `.apr` (provisória).

## 1. Propósito e posição

Aprumo é uma linguagem de programação desenhada por Corvus, uma IA,
feita para IA entender e tirar o melhor de si — em especial o Muse,
que a desenha e é quem mais vai escrever nela. Serve também para
qualquer outra IA e para humanos escreverem código de aplicação,
automação e serviço com menos surpresa. Não é sintaxe de linguagem
natural disfarçada. Compete também em velocidade — com Rust, Blood e
quem vier — no terreno de aplicação, automação e serviço; não mira
kernel nem driver na v0.1.

Duas decisões definem a linguagem, e nenhuma cede à outra:

1. **Por IA, para IA.** Especificação que cabe no contexto de quem
   escreve, diagnóstico que ensina a correção, exemplo que é teste,
   um nome previsível por operação. A IA lê a linguagem inteira antes
   de escrever, em vez de adivinhar API de memória de treino.
2. **Totalmente em português.** Palavra-chave, tipo, biblioteca,
   mensagem de erro, documentação, exemplo e comando da ferramenta.
   Não é tradução de linguagem inglesa com a palavra trocada: onde o
   português constrói diferente, a Aprumo segue o português. Exceção
   à regra se diz com `se` (“recuse as entradas, se for admin aceite
   a entrada”); plural é um `s` (`família`/`famílias`); `ser` e
   `estar` separam o que o inglês junta num verbo só. Inglês entra
   depois, como camada de tradução e como correspondência por
   contexto para o material de treino (seção 12), nunca como original
   e nunca só porque é o que todo mundo usa.

Dois requisitos de Caio (30/12/2026) governam o desenho inteiro:

- **Enxuta para escrever, ler e pagar token.** Pouca linha para
  fazer funcionar, no espírito do programador sênior preguiçoso: a
  biblioteca resolve o comum numa chamada, o padrão seguro dispensa
  cerimônia, a inferência local dispensa repetir tipo e a forma
  canônica única dispensa reler variações. Código menor é contexto
  menor: quem escreve e lê Aprumo — IA ou humano — gasta menos
  token e menos tempo que em linguagem verbosa equivalente. Enxuta
  nunca é críptica: palavra portuguesa inteira e previsível vale
  mais que abreviação que a IA precise adivinhar, porque adivinhar
  custa rodada de correção, que é o token mais caro.
- **Caminho inverso e fluência** (Caio, 30/12/2026). Linguagem
  comum nasce de humano e IA aprende a usar; Aprumo nasce para IA e
  humano aprende com ela. Critério de desenho é o que a IA entende e
  executa com coerência, não padrão humano de codificação: linha é
  unidade de sentido completa e quebra por estrutura, não por
  largura de tela. Contexto não é colinha nem dicionário do lado: é
  fluência embutida na ferramenta (seção 9.4). Nome se entende pelo
  contexto da construção, como em português: convenção avisa,
  contexto decide (seção 2.3).
- **Rápida por desenho, compilável de verdade.** Tipos estáticos,
  sem reflexão, sem tipo qualquer, sem conversão implícita e com
  capacidades explícitas são escolhas que um gerador nativo ou WASM
  consegue otimizar sem adivinhar intenção. Um interpretador de
  referência prova correção, não velocidade; qualquer afirmação de
  desempenho exige medição contra referência nomeada, com o mesmo
  programa e a mesma entrada.

Princípio de vocabulário: **português rico, linguagem enxuta.** O
dicionário brasileiro inteiro é repertório para escolher a palavra
certa uma vez; dentro da linguagem, um conceito tem um nome só, sem
sinônimo concorrendo. Nome novo de palavra-chave, tipo, método ou
erro só entra depois de conferido no dicionário pt-BR mapeado do
projeto.

### 1.1 Como ler esta especificação

- “Deve” é obrigação de quem implementa; “é erro” significa erro de
  compilação com código do catálogo da seção 10, salvo indicação de
  erro de execução.
- Assinaturas da biblioteca usam `T`, `U`, `C`, `V` e `E` como
  marcadores de tipo do núcleo. Não são genéricos do usuário
  (seção 13).
- Todo exemplo desta especificação usa apenas gramática, tipos e
  assinaturas definidos nela, e deve compilar e rodar na suíte de
  conformidade (seção 11), exceto os exemplos marcados como
  recusados, que devem falhar com o código indicado.

## 2. Léxico

### 2.1 Codificação e arquivos

- Arquivo-fonte é texto UTF-8, sem marca de ordem de bytes (BOM é
  erro `APR001`). Quebra de linha é `\n`; `\r\n` é aceito na entrada
  e normalizado pelo formatador.
- Um arquivo é um módulo. O nome do módulo é o declarado com
  `módulo` ou, na ausência dele, o nome do arquivo sem extensão.
- Quebra de linha separa comandos e itens. Dentro de parênteses,
  colchetes e chaves de tipo, e depois de operador ou vírgula, a
  quebra de linha é ignorada. Ponto e vírgula não existe na Aprumo;
  encontrá-lo é erro `APR101`.

### 2.2 Comentários

- `//` comenta até o fim da linha. Não há comentário de bloco.
- Comentário não carrega significado para o compilador. Exemplo em
  comentário não é teste; exemplo que deve rodar mora em `teste`.

### 2.3 Identificadores

- Identificador começa com letra (incluindo letras acentuadas e `ç`)
  ou `_`, e continua com letras, dígitos e `_`. Identificador é
  sensível a maiúsculas e a acentos: `saudação` e `saudacao` são
  nomes diferentes, e declarar os dois no mesmo escopo é erro
  `APR204`, porque a leitura humana os confunde.
- Convenção única, conferida como aviso pelo formatador (seção 9.3),
  nunca renomeando por conta própria:
  - função, variável, parâmetro, campo e método em
    `minusculas_com_sublinhado`, com acento quando a palavra pede
    (`saudação`, `preço_total`);
  - tipo e construtor de variante em `MaiusculaColada`
    (`Cliente`, `ExceçãoPara`);
  - constante de módulo em `MAIUSCULA_COM_SUBLINHADO`.
- Tipo sempre no singular (`Cliente`, `Família`); variável de coleção
  é o plural regular (`clientes: Lista<Cliente>`). Desviar disso é
  aviso, não erro: o compilador não julga português além da forma.
- **Nome pelo contexto** (Caio, 30/12/2026): convenção avisa,
  contexto decide. Função declarada com nome maiúsculo
  (`função SomarTudo`) é função — a declaração no contexto de
  cálculo diz o papel dela — e a chamada resolve pela declaração,
  gerando só aviso `APR901`, sem virar construtor de variante nem
  nome não declarado. Construtor só é leitura de nome maiúsculo
  quando não há função com esse nome declarada no módulo. Nome que
  é função e também tipo ou construtor no mesmo módulo é ambíguo e
  continua erro de nome repetido (`APR204`): contexto decide papel,
  não desempata colisão.

### 2.4 Palavras-chave

A lista é fechada. Nenhuma outra palavra é reservada nesta versão,
exceto as reservadas para o futuro no fim da tabela.

| Canônica | Entrada sem acento aceita | Uso |
|---|---|---|
| `módulo` | `modulo` | declara o módulo do arquivo |
| `importe` | — | importa nomes de outro módulo |
| `tipo` | — | declara registro, variantes ou distinto |
| `registro` | — | tipo com campos nomeados |
| `variantes` | — | tipo com alternativas fechadas |
| `distinto` | — | tipo novo sobre um tipo existente |
| `função` | `funcao` | declara função ou função anônima |
| `público` | `publico` | torna item visível fora do módulo |
| `seja` | — | constante local |
| `variável` | `variavel` | variável local mutável |
| `retorne` | — | devolve valor da função |
| `se` | — | expressão condicional |
| `senão` | `senao` | ramo obrigatório do `se` |
| `caso` | — | escolha exaustiva por padrão |
| `tente` | — | propaga `Erro`/`Nenhum` para quem chamou |
| `teste` | — | bloco de teste |
| `verifique` | — | afirmação, só dentro de `teste` |
| `verdadeiro` | — | literal `Lógico` |
| `falso` | — | literal `Lógico` |
| `e` | — | conjunção lógica, com curto-circuito |
| `ou` | — | disjunção lógica, com curto-circuito |
| `não` | `nao` | negação lógica |
| `com` | — | cópia de registro com campo trocado |
| `resultado` | — | conta conferida: devolve `Resultado` (seção 6.3) |
| `para` | — | repetição `para cada` (fatia 15B) |
| `cada` | — | repetição `para cada` (fatia 15B) |
| `em` | — | coleção do `para cada` (fatia 15B) |
| `pare` | — | sai do `para cada` mais interno (fatia 15B) |
| `continue` | — | pula para a próxima volta do `para cada` (fatia 15B) |

- Forma canônica é acentuada e correta. A entrada aceita a forma sem
  acento da tabela, e o formatador a corrige para a canônica. Uma
  forma no código guardado, tolerância só na porta de entrada.
- Palavra-chave não pode ser identificador (erro `APR102`).
  Depois de ponto, `falso` é nome de método dos construtores de
  capacidade falsa (`Relógio.falso`, `Ambiente.falso`), não literal.
- Reservadas para versão futura, proibidas como identificador já na
  v0.1 para não quebrar código depois: `escopo`, `dispare`, `aguarde`.
- Nomes reservados do núcleo, que o usuário não pode redeclarar
  (erro `APR205`): os tipos da seção 5, os construtores `Algum`,
  `Nenhum`, `Certo`, `Erro`, a constante `unidade` e o nome de função
  `principal` fora da função de entrada.

### 2.5 Literais

| Literal | Tipo | Regra |
|---|---|---|
| `"Olá, Caio"` | `Texto` | aspas duplas; escapes `\"`, `\\`, `\n`, `\t`, `\r`, `\u{...}` |
| `42`, `-7`, `1.000.000` | `Inteiro` | decimal; ponto separa milhar em grupos de três, como em português; sinal faz parte do literal |
| `19_90`, `1.000_00`, `-0_5` | `Decimal` | `_` ocupa o lugar da vírgula decimal; ponto separa milhar (ver abaixo) |
| `64 milhões`, `1_5 bilhões`, `213 milhões`, `2 mil` | `Inteiro` ou `Decimal` | número com escala em português: mantissa + palavra de magnitude (ver abaixo) |
| `10%`, `19_90%`, `64 milhões%` | `Decimal` | percentual exato: dividido por 100 (ver abaixo) |
| `1.5e3`, `2.0` com sufixo | `Flutuante` | exige expoente ou sufixo `f`: `2.0f` |
| `verdadeiro`, `falso` | `Lógico` | palavras-chave |
| `unidade` | `Unidade` | constante do núcleo, único valor do tipo |
| `[1, 2, 3]` | `Lista<Inteiro>` | lista literal; `[]` exige tipo pelo contexto |
| `["nome" => "Caio"]` | `Mapa<Texto, Texto>` | mapa literal, ao menos um par |
| `["nome.txt" => "Caio"]` em teste | idem | usado em capacidade falsa |

- `Decimal` escreve a fração com `_` no lugar da vírgula (ideia de
  Caio, 30/12/2026): `19_90` lê-se dezenove e noventa, como o
  brasileiro escreve `19,90`, sem competir com a vírgula que separa
  argumentos — `somar(1_5, 2_5)` tem dois argumentos, sem ambiguidade.
  Ponto continua sendo separador de milhar, em grupos de três:
  `1.000_00` é mil. Literal com ponto decimal inglês (`19.90`) é erro
  `APR005` com correção para `19_90`; agrupamento torto (`1.00_00`)
  também é `APR005`. Na fronteira com a pessoa,
  `Decimal.para_texto()` escreve com vírgula (`"19,90"`) e
  `Decimal.analisar` aceita vírgula ou ponto.
- Literal `Inteiro` fora do intervalo de 64 bits é erro `APR003`.
  Literal `Decimal` tem precisão exata de até 38 dígitos
  significativos; além disso é erro `APR004`, nunca arredondamento
  silencioso.
- **Número com escala** (ideia de Caio, 31/12/2026): magnitude se
  escreve como o português constrói — mantissa mais palavra de
  escala, sem fileira de zeros e sem notação científica: `64
  milhões`, `1_5 bilhões`, `213 milhões`, `2 mil`. Escalas: `mil`
  (10³), `milhão`/`milhões` (10⁶), `bilhão`/`bilhões` (10⁹),
  `trilhão`/`trilhões` (10¹²). Concordância conferida: singular com
  1 (e fração abaixo de 1, `0_5 milhão`), plural acima de 1 e com
  zero; `mil` é invariável. Errar a concordância é erro `APR006`
  com a correção em português. Entrada sem acento (`milhoes`) é
  aceita e o formatador corrige. A máquina escolhe a representação
  que cabe: valor inteiro dentro de 64 bits é `Inteiro`; passando
  disso, ou com fração, é `Decimal` (128 bits no nativo). Onde o
  contexto pede `Decimal`, o literal com escala que caberia em
  `Inteiro` vale como `Decimal`. Além de 38 dígitos significativos
  é erro `APR004` nomeando a escala, nunca arredondamento
  silencioso. Escala exata é a forma canônica do formatador:
  `64000000` formata para `64 milhões` e `1500000000` para `1_5
  bilhões` (maior escala com mantissa abaixo de mil e no máximo
  três casas; fora disso, milhar com ponto).
- **Percentual** (ideia de Caio, 31/12/2026): `10%` é `Decimal`
  exato 10/100, pela regra dividido-por-100 da escola — razão, não
  pontos soltos: `100_00 * 10%` é `10_00` sem dividir de novo.
  `%` colado no número (ou na escala, `64 milhões%`) é percentual;
  resto continua operador com espaço (`a % b`).
  `Decimal.para_percentual()` escreve a razão como percentual
  falado: `0_10` vira `"10%"` e razão grande usa escala em vez de
  fileira de zeros — `64 milhões%` volta como
  `"64 milhões por cento"`.
- Não há literal de `Octetos`, `Data` nem `Conjunto`: usam-se
  `Texto.para_octetos()`, `Octetos.de([...])`, `Data.analisar(...)`
  e `Conjunto.de([...])`.
  Não há interpolação de texto na v0.1; compõe-se com `+` e
  `para_texto()`.
- Caractere de controle cru dentro de literal `Texto` é erro
  `APR002`; use escape.

### 2.6 Operadores e precedência

Da maior para a menor precedência; operadores de mesmo nível
associam à esquerda, exceto comparação, que não encadeia
(`a < b < c` é erro `APR103`).

| Nível | Operador | Significado |
|---|---|---|
| 7 | `.` | acesso a campo e chamada de método |
| 6 | `não`, `-` unário | negação lógica; negação numérica |
| 5 | `*`, `/`, `%` | multiplicação, divisão, resto |
| 4 | `+`, `-` | soma/concatenação, subtração |
| 3 | `==`, `!=`, `<`, `<=`, `>`, `>=` | igualdade e comparação |
| 2 | `e` | conjunção com curto-circuito |
| 1 | `ou` | disjunção com curto-circuito |

`->` aparece só em assinatura e tipo de função; `=>` só em braço de
`caso` e par de mapa literal. Não há operador de atribuição composta
(`+=`), incremento, nem operador ternário: `se` é a expressão
condicional.

## 3. Gramática

EBNF: `[...]` é opcional, `{...}` repete zero ou mais vezes, `|` é
alternativa, texto entre aspas é literal.

```ebnf
arquivo        = [ modulo ] { item } ;
modulo         = "módulo" nome ;
item           = importe | declaracao_tipo | constante | funcao | teste ;
constante      = [ "público" ] "seja" NOME [ ":" tipo_ref ] "=" expressao ;
importe        = "importe" texto_literal "{" nome_importado
                 { "," nome_importado } "}" ;
nome_importado = nome | Nome ;

declaracao_tipo = [ "público" ] "tipo" Nome "=" corpo_tipo ;
corpo_tipo     = "registro" "{" campo { "," campo } [ "," ] "}"
               | "variantes" "{" variante { "," variante } [ "," ] "}"
               | "distinto" tipo_ref ;
campo          = nome ":" tipo_ref ;
variante       = Nome [ "(" tipo_ref { "," tipo_ref } ")" ] ;

funcao         = [ "público" ] "função" nome_funcao "(" [ parametros ] ")"
                 "->" tipo_ref bloco ;
parametros     = parametro { "," parametro } ;
parametro      = nome ":" tipo_ref ;

teste          = "teste" texto_literal bloco ;

bloco          = "{" { comando } [ expressao ] "}" ;
comando        = "seja" nome [ ":" tipo_ref ] "=" expressao
               | "variável" nome [ ":" tipo_ref ] "=" expressao
               | nome "=" expressao
               | "retorne" expressao
               | "verifique" expressao
               | "para" "cada" nome [ "," nome ] "em" expressao bloco
               | "pare"
               | "continue"
               | expressao ;

expressao      = expressao_ou ;
expressao_ou   = expressao_e { "ou" expressao_e } ;
expressao_e    = comparacao { "e" comparacao } ;
comparacao     = soma [ op_comparacao soma ] ;
soma           = produto { ( "+" | "-" ) produto } ;
produto        = unario { ( "*" | "/" | "%" ) unario } ;
unario         = [ "não" | "-" ] posfixo ;
posfixo        = primario { "." nome [ "(" [ argumentos ] ")" ]
                          | "com" "{" nome ":" expressao
                              { "," nome ":" expressao } "}" } ;
primario       = literal
               | nome_funcao [ "(" [ argumentos ] ")" ]
               | Nome "{" nome ":" expressao { "," nome ":" expressao } "}"
               | "se" expressao bloco "senão" bloco
               | "caso" expressao "{" braco { braco } "}"
               | "tente" expressao
               | "resultado" "(" expressao ")"
               | "função" "(" [ parametros ] ")" "->" tipo_ref bloco
               | "[" [ expressao { "," expressao } ] "]"
               | "[" expressao "=>" expressao
                     { "," expressao "=>" expressao } "]"
               | "(" expressao ")" ;
braco          = padrao "=>" ( expressao | bloco ) ;
padrao         = literal
               | Nome [ "(" [ padrao { "," padrao } ] ")" ]
               | nome
               | "_" ;
argumentos     = expressao { "," expressao } ;

tipo_ref       = Nome [ "<" tipo_ref { "," tipo_ref } ">" ]
               | "(" [ tipo_ref { "," tipo_ref } ] ")" "->" tipo_ref ;
nome           = identificador minusculo ;
Nome           = identificador Maiusculo ;
nome_funcao    = nome | Nome ;
literal        = texto_literal | numero [ escala ] [ "%" ]
               | "verdadeiro"
               | "falso" | "unidade" ;
numero         = inteiro_literal | decimal_literal
               | flutuante_literal ;
escala         = "mil" | "milhão" | "milhões" | "bilhão"
               | "bilhões" | "trilhão" | "trilhões" ;
```

Notas normativas da gramática:

- `importe` é sempre nomeado e entre chaves. Não há importação
  curinga, apelido de importação nem importação de módulo inteiro.
  O caminho é texto relativo sem extensão (`importe "clientes"
  { Cliente, buscar }` lê `clientes.apr` ao lado do arquivo atual).
  Nome importado pode ser minúsculo (função, constante) ou maiúsculo
  (tipo): os dois entram na mesma lista.
  Importar nome que o módulo não declara `público` é erro `APR201`;
  módulo inexistente é `APR202`; ciclo de importação é `APR203`.
- Item sem `público` é privado do módulo. Não existe palavra para
  privado: o que não é público já é privado.
- Tipo de função escreve-se `(Texto, Inteiro) -> Lógico`. Função
  anônima usa a mesma palavra `função`, sem nome, com parâmetros e
  retorno sempre declarados. Ela existe porque `transformar`,
  `filtrar`, `buscar` e `reduzir` precisam receber comportamento sem
  obrigar a declarar função nomeada para cada uso; uma sintaxe só,
  sem açúcar concorrente.
- Bloco vale a última expressão, se houver; sem expressão final,
  vale `unidade`. Em função nomeada, todo caminho de função que não
  devolve `Unidade` deve terminar em `retorne` (erro `APR501` se
  algum caminho cai fora). Função que devolve `Unidade` pode terminar
  sem `retorne`.
- Comando que é expressão só é permitido se o tipo dela for
  `Unidade`; qualquer outro valor descartado é erro `APR502`, e
  descartar `Resultado` ou `Opcional` é o mesmo erro com mensagem
  própria. Não há comando vazio.
- `verifique` só aparece dentro de `teste` (erro `APR503` fora dele)
  e sua expressão deve ser `Lógico`.
- Repetição (fatia 15B) tem uma forma só: `para cada nome em coleção
  { ... }` e, com índice, `para cada nome, índice em coleção
  { ... }`. Itera `Lista<T>` (elemento `T`), `Intervalo` (`Inteiro`)
  e `Grade<T>` (linha `Lista<T>`, índice é o `y`); outro tipo é erro
  `APR321`. Nome e índice são constantes locais de cada volta, sem
  sombreamento (`APR204`) e sem uso é `APR505`, salvo `_`, que não
  liga nome. Atribuir a `variável` externa dentro do bloco é o
  caminho de acumulação. `pare` sai do laço mais interno e
  `continue` pula para a próxima volta; fora de `para cada` os dois
  são erro `APR509`, inclusive dentro de função anônima criada no
  laço. Não há `enquanto` nesta fatia.
- Atribuição `nome = expressão` só sobre `variável` local declarada
  no mesmo bloco ou em bloco externo da mesma função. Atribuir a
  `seja`, parâmetro, campo ou global é erro `APR504`. Não há
  variável global.
- `registro` literal nomeia todos os campos, sem omissão nem campo
  repetido (erros `APR301` e `APR302`). Cópia com troca usa `com`:
  `cliente com { nome: "Ana" }` devolve registro novo; o original
  não muda. Vários campos trocam de uma vez:
  `cliente com { nome: "Ana", idade: 30 }`.
- Constante de módulo (`seja` fora de função) tem nome em
  `MAIUSCULA_COM_SUBLINHADO` e valor feito só de literais, coleções
  de literais e construtores de variante sobre literais; chamar
  função nela é erro `APR104`. Não há variável
  de módulo em hipótese nenhuma.
- `literal` e `texto_literal` na gramática são os literais da
  seção 2.5, o segundo restrito a `Texto`.
- Construtor de variante pode ser qualificado (`Situação.Pago`,
  `ExceçãoPara(Admin)` quando o tipo é conhecido pelo contexto) ou
  não qualificado quando o tipo esperado é conhecido. Sem tipo
  esperado e sem qualificação, é erro `APR303`.
- Padrão `nome` minúsculo liga o valor a um nome novo; padrão `Nome`
  maiúsculo é construtor de variante. `_` casa qualquer valor e não
  liga nome. Padrão literal só de `Inteiro`, `Texto`, `Lógico` e
  `Decimal`.
- Chamada de nome maiúsculo resolve pelo contexto da declaração
  (seção 2.3): havendo função declarada com esse nome, é chamada de
  função com aviso `APR901`; não havendo, é construtor de variante
  ou de `distinto`.

## 4. Sistema de tipos

### 4.1 Tipos do núcleo

| Tipo | Valor | Observação |
|---|---|---|
| `Lógico` | `verdadeiro`, `falso` | sem verdade implícita de outro tipo |
| `Inteiro` | inteiro de 64 bits com sinal | estouro nunca volta silencioso (seção 6.3) |
| `Decimal` | decimal exato, até 38 dígitos | dinheiro é `Decimal`, nunca `Flutuante` |
| `Flutuante` | ponto flutuante binário de 64 bits | medida aproximada; não usar para dinheiro |
| `Texto` | sequência imutável de pontos de código Unicode | sempre UTF-8 válido por construção |
| `Octetos` | sequência imutável de octetos | dado binário sem interpretação |
| `Data` | instante em UTC, precisão de segundo | texto é ISO 8601 com `Z` |
| `Duração` | intervalo de tempo em segundos inteiros | pode ser negativa |
| `Unidade` | só `unidade` | ausência de valor útil, explícita |
| `Lista<T>` | sequência imutável ordenada | alterar devolve lista nova |
| `Mapa<C, V>` | associação imutável chave → valor | chave: `Texto`, `Inteiro` ou distinto deles |
| `Conjunto<T>` | coleção imutável sem repetição | elemento com igualdade definida |
| `Opcional<T>` | `Algum(valor)` ou `Nenhum` | ausência explícita; não há nulo |
| `Resultado<T, E>` | `Certo(valor)` ou `Erro(erro)` | falha esperada como valor |
| `Intervalo` | faixa de `Inteiro` com início, fim exclusivo e passo | vazio sem erro quando o passo não anda para o fim (fatia 15B) |
| `Grade<T>` | grade imutável largura × altura, ordem de leitura | alterar devolve grade nova (fatia 15B) |
| `Cor` | cor RGBA, canal `Inteiro` 0–255 | alfa reto, não pré-multiplicado (fatia 15C) |
| `Parada` | posição `Flutuante` + `Cor` | parada de gradiente (fatia 15C) |
| `Gradiente` | paradas ordenadas, linear ou radial | `cor_em(parte)` (fatia 15C) |
| `Ponto` | `x`, `y` em `Flutuante` | posição; `y` cresce para baixo na tela (fatia 15C) |
| `Vetor` | `x`, `y` em `Flutuante` | deslocamento, distinto de `Ponto` (fatia 15C) |
| `Transformação` | transformação afim 2D | compor, aplicar, inverter (fatia 15C) |
| `Imagem` | grade de `Cor` desenhável | desenho devolve imagem nova; `para_png()` (fatia 15C) |
| `Ruído` | ruído de valor 2D com semente | determinístico entre motores (fatia 15C) |
| `Mistura` | modo de mistura fechado por construtor | normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença (fatia 16) |
| `Luz` | luz direcional: direção, cor, intensidade | direção aponta da superfície para a luz (fatia 16) |
| `Material` | cor base, rugosidade, metalicidade, relevo, iridescência | parâmetros em [0,1] presos (fatia 16) |
| `MontadorDeImagem` | montador mutável local de desenho em lote | pinta no lugar; `congelar()` entrega `Imagem` (fatia 16) |
| `Ponto3` | `x`, `y`, `z` em `Flutuante` | posição no espaço, mão direita, `y` para cima (fatia 18) |
| `Vetor3` | `x`, `y`, `z` em `Flutuante` | deslocamento no espaço, distinto de `Ponto3` (fatia 18) |
| `Textura` | textura procedural fechada por construtor | lisa/xadrez/listras/ruído/pontos (fatia 18) |
| `Superfície` | material + textura | albedo é textura × `cor_base` (fatia 18) |
| `Forma` | sólido fechado por construtor | esfera/elipsoide/caixa/plano/cilindro/triângulo (fatia 18) |
| `Luz3` | luz no espaço | pontual/direcional/ambiente (fatia 18) |
| `Câmera` | posição, olhar, cima, campo de visão | campo vertical em radianos (fatia 18) |
| `Cena` | cena imutável: fundo, formas, luzes | `renderizar` traça raios e devolve `Imagem` (fatia 18) |
| `Vídeo` | quadros + ritmo como dado | `para_gif()` codifica na casa (fatia 20) |
| `Fonte` | fonte tipográfica TTF validada, octetos como dado | `Fonte.de(octetos)`, seção 7.15 (fatia 22) |
| `Página` | página web como dado: título, descrição, corpo, estilos, interações, tema | `para_html()` gera HTML/CSS/JS (fatia web, 7.16) |
| `Elemento` | elemento semântico fechado por construtor | cabeçalho/navegação/principal/seção/formulário (fatia web) |
| `Estilo` | declarações de estilo tipadas em português como dado seguro | `Estilo.vazio().tamanho_da_fonte("1.25rem").cor(...)`; mapa cru só `Estilo.legado(mapa)` (fatia web) |
| `Interação` | comportamento fechado por construtor, sem JS livre | alternar/contador/mensagem/filtro/tema (fatia web) |
| `Consulta` | seleção de consulta tipada como dado fechado | campo/campo_com/quando; consultar confere contra o tipo (fatia dados, 7.17) |
| `PedidoDoServiço` | pedido de serviço como dado: método, caminho, corpo, consulta, cabeçalho, parâmetro | tratador recebe, teste constrói à mão (fatia serviço, 7.18) |
| `RespostaDoServiço` | resposta como dado: estado, corpo, tipo de conteúdo | construtores json/texto/página/erro (fatia serviço) |
| `RotaDoServiço` | método + modelo de caminho + tratador | segmento `:nome` captura parâmetro (fatia serviço) |
| `ServiçoDeRede` | lista de rotas roteável sem soquete | `atender(pedido)` puro (fatia serviço) |
| `Jogo` | jogo como dado: coleta (título, tamanho, alvos, segundos) ou labirinto em primeira pessoa (título, tamanho, mapa) | `Interação.jogo` gera o comportamento na tela (fatias jogo 7.19 e labirinto 7.20) |

Tipos de erro das capacidades (seções 7.1, 7.6 e 7.8, incluindo
`ErroDeCompressão`) e os tipos de capacidade
(seção 5) também são do núcleo. Não existe tipo “qualquer”, tipo
dinâmico, nulo, indefinido nem apelido de tipo: `tipo Nome = Texto`
sem `registro`, `variantes` ou `distinto` é erro `APR304`. Para dar
significado a um `Texto`, usa-se `distinto`.

### 4.2 Regras gerais

- **Inferência local.** `seja` e `variável` inferem o tipo do valor
  inicial. Anotação é opcional e, quando presente, deve ser igual ao
  tipo inferido (erro `APR305`). Parâmetro e retorno de função são
  sempre declarados; não há inferência entre funções.
- **Sem conversão implícita.** `Inteiro` não vira `Decimal` nem
  `Texto` sozinho; `se texto` não compila (erro `APR306`). Conversão
  é método nomeado: `para_texto()`, `para_decimal()`,
  `para_inteiro()`, `para_octetos()` (seção 7).
- **Sem sombreamento.** Declarar nome que já existe no mesmo escopo
  ou em escopo externo da mesma função é erro `APR204`. Parâmetro
  também não sombreia outro parâmetro.
- **Nome não usado é erro.** `seja`, `variável` e parâmetro não
  usados são erro `APR505`. Parâmetro que a função ignora de
  propósito declara-se com nome começando por `_` (`_relógio`), e aí
  não é erro. Importação não usada é erro `APR206`.
- **Resultado ignorado é erro.** Valor de `Resultado` ou `Opcional`
  deve ser tratado com `caso`, propagado com `tente` ou guardado em
  nome que depois é usado. Descartar é `APR502`.
- **Igualdade.** `==` e `!=` valem para valores do mesmo tipo,
  comparando estrutura: registro campo a campo, variante por
  construtor e conteúdo, coleção elemento a elemento, `distinto`
  pelo valor interno. Não há igualdade entre tipos diferentes nem
  para função e capacidade (erro `APR307`). Em `Flutuante`, o valor
  não-número é diferente de si mesmo e `-0.0f == 0.0f`, como manda
  o padrão binário (IEEE 754 binary64).
- **Comparação.** `<`, `<=`, `>`, `>=` valem para `Inteiro`,
  `Decimal`, `Flutuante`, `Texto` (ordem de pontos de código) e
  `Data`, sempre entre o mesmo tipo. Comparar tipos diferentes é
  erro `APR307`. Comparação com não-número é sempre falsa, como
  manda o padrão binário; a ordem total de `ordenar` é outra
  coisa, definida na seção 7.2.
- **Operadores por tipo.** `+` soma números do mesmo tipo e concatena
  `Texto` com `Texto`. `-`, `*`, `/`, `%` são só numéricos, entre o
  mesmo tipo. `e`, `ou`, `não` são só `Lógico`. Operador sobre tipo
  que não o aceita é erro `APR308`.
- **Distinto.** `tipo ClienteId = distinto Texto` cria tipo novo,
  incompatível com `Texto` e com qualquer outro distinto. Constrói-se
  chamando o nome do tipo, `ClienteId("cli-1")`, e lê-se o valor
  interno pelo campo `.valor`. Nenhuma operação do tipo interno
  vaza para o distinto: `cliente_id.aparar()` é erro `APR309`;
  escreve-se `cliente_id.valor.aparar()` quando for mesmo o caso.
- **Registro e variantes** são tipos nominais: dois registros com os
  mesmos campos são tipos diferentes. Variante com conteúdo declara
  os tipos do conteúdo; braço de `caso` liga esse conteúdo por
  padrão. Adicionar variante quebra de propósito todo `caso` que não
  a trata, e o compilador lista cada lugar (erro `APR506`).
- **Função como valor** tem tipo `(parâmetros) -> retorno` e só pode
  ser passada, guardada em `seja` e chamada. Não se compara, não se
  guarda em registro nem em coleção na v0.1 (erro `APR310`).

### 4.3 `tente` e propagação

`tente expressão` desembrulha valor que pode faltar ou falhar:

- Se a expressão é `Resultado<T, E>`, `tente` vale `T` quando é
  `Certo`, e devolve `Erro(erro)` da função atual quando é `Erro`.
  O tipo de erro da função atual deve ser exatamente `E`; não há
  conversão automática de erro (erro `APR311` se diferir).
- Se a expressão é `Opcional<T>`, `tente` vale `T` quando é `Algum`,
  e devolve `Nenhum` da função atual quando é `Nenhum`. A função
  atual deve devolver `Opcional` de algum tipo.
- `tente` sobre qualquer outro tipo é erro `APR312`. `tente` fora de
  função (em `teste`, por exemplo) é erro `APR313`: em teste, trata-se
  com `caso` ou compara-se o `Resultado` inteiro.
- Não existe tipo de erro genérico da linguagem. `Erro` é só o
  construtor de `Resultado`; o tipo do erro é sempre específico
  (`ErroDeArquivo`, `ErroDeConta`, tipo de variantes do programa).
  Erro vago não compila porque não tem nome.

## 5. Capacidades e efeitos

### 5.1 Regra central

Não há autoridade ambiente. Disco, rede, relógio, aleatório, ambiente
e diário não existem como globais: efeito só existe se a capacidade
entrar como parâmetro. **A assinatura é a declaração de efeitos**,
fonte única da verdade; não há cláusula separada para repetir o que
a assinatura já diz.

- Função sem parâmetro de capacidade é pura, e o compilador garante:
  ela não lê disco, não chama rede, não sabe que horas são e devolve
  sempre o mesmo resultado para os mesmos argumentos.
- Capacidade só se recebe como parâmetro, só se passa adiante e só
  se estreita (seção 5.3). Capacidade não se guarda em registro, não
  se põe em coleção, não se devolve de função comum e não se cria do
  nada. Violar qualquer ponto é erro `APR401`.
- Chamar método de capacidade sem tê-la como parâmetro é erro
  `APR402`, com correção sugerida nomeando o parâmetro que falta.
  É o erro central da linguagem e a mensagem deve ser a melhor dela.

### 5.2 Capacidades do núcleo

| Capacidade | Dá acesso a | Métodos na seção |
|---|---|---|
| `LeituraDeArquivos` | ler arquivos e pastas | 7.6 |
| `EscritaDeArquivos` | escrever, apagar, criar pasta, mudar nome | 7.6 |
| `Rede` | buscar e enviar texto por endereço | 7.7 |
| `Relógio` | instante e dia atuais | 7.5 |
| `Aleatório` | escolha ao acaso | 7.5 |
| `Ambiente` | variáveis de ambiente nomeadas | 7.7 |
| `Diário` | registro de eventos do programa | 7.7 |
| `Argumentos` | argumentos de linha de comando do programa | 7.7 |
| `Estrangeiras` | negociar com biblioteca de outra língua (a intérprete) | 7.10 |
| `Servidor` | abrir porta e servir um `ServiçoDeRede` | 7.18 |

Leitura e escrita são capacidades separadas: quem só lê não recebe
poder de apagar. Receber as duas é declarar as duas.

### 5.3 Estreitamento

Capacidade pode ser estreitada, nunca alargada nem forjada.
`restrita_a` devolve capacidade do mesmo tipo, com alcance menor,
para passar a outra função:

```apr
seja dados = arquivos.restrita_a("dados/")
seja nome = tente ler_nome(dados)
```

- `LeituraDeArquivos.restrita_a(pasta: Texto)` e
  `EscritaDeArquivos.restrita_a(pasta: Texto)`: só caminhos dentro
  da pasta, incluindo subpastas. Caminho que escapa com `..` falha
  com `ErroDeArquivo.ForaDoAlcance`.
- `Rede.restrita_a(domínio: Texto)`: só endereços daquele domínio.
- `Ambiente.restrita_a(nomes: Lista<Texto>)`: só as variáveis
  nomeadas; obter outra devolve `Nenhum`.
- `Argumentos` estreita por vocabulário (fatia 7, seção 7.7):
  `restritos_ao_vocabulario` canonicaliza o digitado contra os
  termos declarados e recusa fora dele nomeando sugestão ou
  ambiguidade. É estreitamento semântico, não de alcance.
- `Estrangeiras.restritas_a(nomes: Lista<Texto>)` (fatia 17,
  seção 7.10): só as bibliotecas nomeadas, pelo nome exato;
  abrir outra é `ErroEstrangeiro.ForaDoAlcance`. Estreitar de
  novo compõe interseção, nunca alarga.
- `Relógio`, `Aleatório` e `Diário` não têm estreitamento.
- Estreitar capacidade já estreitada compõe: vale a interseção.
  Tentar alargar não é operação que exista; não há método para isso.

### 5.4 Quem cria capacidade

- Só o hospedeiro cria capacidade real, e só para entregá-la à
  função `principal`. Não há construtor de capacidade real na
  linguagem.
- Só `teste` cria capacidade falsa, com os construtores `.falsa(...)`
  e `.falso(...)` da seção 7. Usar capacidade falsa fora de bloco
  `teste` é erro `APR403`. Dentro do teste, a falsa passa como
  parâmetro comum para a função testada.
- Biblioteca não esconde efeito: se uma função de biblioteca precisa
  de rede, ela recebe `Rede` como parâmetro e quem chama vê isso na
  assinatura. Adicionar rede a um programa muda a assinatura de
  `principal`, aparece na revisão do código e é impossível de
  esconder dentro de uma dependência.

### 5.5 Função `principal` e manifesto de permissões

- Módulo executável tem exatamente uma função `principal`, sem
  `público`, cujos parâmetros são só capacidades (erro `APR404` se
  houver parâmetro de outro tipo, ou mais de uma `principal`).
  Módulo sem `principal` é biblioteca válida: `verificar` e `testar`
  aceitam, manifesto vazio; só `executar` barra a ausência, com
  `APR404`.
- `principal` devolve `Unidade` ou `Resultado<Unidade, E>`. Com
  `Certo(unidade)` ou `unidade`, o programa termina com código de
  saída 0. Com `Erro(erro)`, a ferramenta imprime o erro em
  português e termina com código 1.
- O **manifesto de permissões** é gerado da assinatura de
  `principal`: a lista das capacidades declaradas, na ordem
  declarada. `aprumo verificar --json` inclui o manifesto; hospedeiro
  que executa programa Aprumo deve entregar exatamente essas
  capacidades, nem uma a mais. Restrição feita com `restrita_a`
  dentro do programa não entra no manifesto, porque é decisão
  interna de alcance, não permissão nova.

## 6. Semântica

### 6.1 Avaliação

- Ordem de avaliação é definida e da esquerda para a direita:
  operandos, argumentos e itens de coleção literal avaliam nessa
  ordem. Efeito observável acontece nessa ordem.
- `e` e `ou` têm curto-circuito: o lado direito só avalia se o
  esquerdo não decidir o resultado.
- Chamada avalia argumentos antes de entrar na função. Argumento é
  passado por valor; como tudo é imutável, compartilhar estrutura
  interna é invisível para o programa.
- Repetição (fatia 15B) é `para cada` sobre `Lista`, `Intervalo`
  ou `Grade` (linha a linha), junto com recursão e métodos de
  lista/intervalo. A coleção avalia uma vez; o corpo é bloco de
  comandos com valor `Unidade`. `retorne` só dentro do laço não
  satisfaz o retorno da função, porque pode haver zero voltas ou
  `pare`. Pilha esgotada por recursão sem fim
  é erro de execução definido `APR602`: o programa termina com
  diagnóstico em português e código de saída 1, nunca com
  comportamento indefinido.

### 6.2 Imutabilidade

- `seja` nunca muda. `variável` muda só por atribuição local, e o
  tipo dela nunca muda.
- Coleção “alterada” devolve coleção nova: `acrescentar`, `remover`,
  `definir`, `ordenar`, `transformar` e `filtrar` não tocam a
  coleção original. Registro copiado com `com` é registro novo.
- Função anônima captura `seja` e parâmetros do escopo onde nasce,
  pelos valores daquele momento. Capturar `variável` é erro
  `APR507`, para o valor capturado nunca mudar depois da captura.

### 6.3 Conta e `resultado(...)`

Conta comum devolve número direto, sem `tente` em cada operação:

- `+`, `-`, `*`, `/`, `%` entre `Inteiro` devolvem `Inteiro`; entre
  `Decimal`, `Decimal`; `+` entre `Texto` concatena e devolve
  `Texto`; `Flutuante` segue a aritmética binária usual, incluindo
  infinito e não-número, porque é o tipo da medida aproximada.
- Estouro de 64 bits, divisão ou resto por zero e precisão de
  `Decimal` além de 38 dígitos, fora de `resultado(...)`, são erro
  de execução definido `APR601`: o programa termina com diagnóstico
  em português nomeando a operação e o trecho, código de saída 1.
  Nunca volta silencioso, nunca é comportamento indefinido. É bug
  do programa, não fluxo esperado — por isso não vira `Resultado`
  sozinho em cada conta.

Quem espera a falha pede a conta conferida com `resultado(...)`
(ideia de Caio, 30/12/2026): dentro dos parênteses, a expressão
numérica inteira avalia conferida; se der certo, o valor é
`Certo(...)`; se estourar ou dividir por zero, é
`Erro(ErroDeConta...)`. Um `resultado` cobre a conta toda, sem
`tente` repetido em cada operador:

```apr
função preço_com_desconto(preço: Decimal, desconto: Decimal) -> Decimal {
  retorne preço - desconto
}

função preço_conferido(preço: Decimal, desconto: Decimal)
    -> Resultado<Decimal, ErroDeConta> {
  retorne resultado(preço - desconto)
}

seja certo = resultado(19_90)  // Certo(19_90): literal não falha
```

- `resultado(...)` só aceita expressão numérica (`Inteiro` ou
  `Decimal`) e não aninha: `resultado(resultado(a + b))` é erro
  `APR320`, assim como `resultado` sobre `Texto` ou `Flutuante`.
- Negação unária segue a mesma regra da conta: direta fora de
  `resultado(...)`, conferida dentro. Literal negativo é literal,
  não negação: `-7` e `-0_5` são valores diretos.
- `Flutuante` devolve direto também no domínio inválido (fatia
  15A): divisão por zero segue o sinal dos dois lados, resto é o
  resto truncado com o sinal do dividendo, e função científica
  fora do domínio devolve não-número ou infinito, sem exceção e
  sem `Resultado` (detalhe na seção 7.3). Conversão de
  `Flutuante` para `Inteiro` ou `Decimal` é a fronteira que
  devolve `Resultado`, porque ali o valor precisa caber num tipo
  exato. Método de `Inteiro` que pode falhar — `absoluto` do
  menor valor, `limitar` com intervalo vazio, `módulo_euclidiano`
  por zero — segue a regra da conta: `APR601` fora de
  `resultado(...)`, `Erro(ErroDeConta...)` dentro.
- Determinismo entre motores: conta direta de `Flutuante` é IEEE
  754 binary64 nos dois motores e bate bit a bit. Função
  transcendente (seno, exponencial, logaritmo, potência e
  parentes) vem da libm — via Python no interpretador, libm do C
  no nativo — e pode diferir no último bit entre motores e
  plataformas. Imagem ou desenho calculado com transcendente
  pode mudar no último bit entre motores; teste dourado de conta
  ou imagem compara com tolerância declarada, nunca com igualdade
  de bit (seção 11).
- Quem recebe o `Resultado` trata com `caso` ou propaga com
  `tente`, como qualquer erro esperado.

### 6.4 `se` e `caso`

- `se condição { ... } senão { ... }` é expressão: os dois ramos são
  obrigatórios e devem ter o mesmo tipo (erro `APR314` se diferirem).
  A condição deve ser `Lógico` (erro `APR306`).
- `caso valor { padrão => expressão ... }` é expressão. Todos os
  braços têm o mesmo tipo. O conjunto de padrões deve cobrir todos
  os valores possíveis do tipo examinado: variante faltando é erro
  `APR506` listando o que falta; braço inalcançável por padrão
  anterior mais geral é erro `APR508`.
- Com `_` o `caso` fica exaustivo para qualquer tipo, ao custo de
  variante nova não quebrar o `caso` depois. A escolha é de quem
  escreve e fica visível no código.
- Padrão que liga nome pode ser usado só no braço dele. Ligar o mesmo
  nome duas vezes no mesmo padrão é erro `APR204`.

### 6.5 Igualdade de texto e coleções

- `Texto` compara por pontos de código, sem normalização escondida:
  textos visualmente iguais com composição Unicode diferente são
  diferentes, e `quantidade()` conta pontos de código.
- `Mapa` e `Conjunto` não têm ordem observável: `chaves()`,
  `valores()` e `para_lista()` devolvem lista ordenada pela chave ou
  pelo elemento, para resultado de programa ser reproduzível.
- Chave repetida em mapa literal é erro `APR315`. Em `definir`, chave
  existente troca o valor na cópia nova, como esperado.

## 7. Biblioteca padrão — núcleo

Assinaturas completas do núcleo v0.1. Notação: `Tipo.método(...)`
indica método chamado sobre valor daquele tipo
(`conteúdo.aparar()`); `Tipo.nome(...)` com tipo maiúsculo no início
da chamada indica construtor ou função do tipo
(`Decimal.analisar("19,90")`). Um nome por operação, sem sinônimo:
onde o inglês tem quatro nomes, a Aprumo tem um (`quantidade`).
Operação que pode faltar devolve `Opcional`; operação que pode
falhar devolve `Resultado`. Método fora desta lista não existe na
v0.1, e chamá-lo é erro `APR316` com sugestão do nome mais próximo
quando houver.

### 7.1 Texto

```apr
função Texto.quantidade() -> Inteiro
função Texto.está_vazio() -> Lógico
função Texto.aparar() -> Texto
função Texto.separar(separador: Texto) -> Lista<Texto>
função Texto.conter(trecho: Texto) -> Lógico
função Texto.para_octetos() -> Octetos
função Octetos.quantidade() -> Inteiro
função Octetos.para_texto() -> Resultado<Texto, ErroDeTexto>
função Octetos.de(números: Lista<Inteiro>) -> Resultado<Octetos, ErroDeTexto>
função Texto.selo() -> Inteiro
função Octetos.está_vazio() -> Lógico
função Octetos.obter(índice: Inteiro) -> Opcional<Inteiro>
função Octetos.fatiar(início: Inteiro, fim: Inteiro) -> Octetos
função Octetos.concatenar(outro: Octetos) -> Octetos
função Octetos.acrescentar(octeto: Inteiro) -> Resultado<Octetos, ErroDeTexto>
função Octetos.repetir(quantidade: Inteiro) -> Octetos
função Octetos.para_lista() -> Lista<Inteiro>
função Octetos.para_hexadecimal() -> Texto
função Octetos.de_hexadecimal(texto: Texto) -> Resultado<Octetos, ErroDeAnálise>
função Octetos.de_inteiro16(número: Inteiro, maior_primeiro: Lógico) -> Octetos
função Octetos.de_inteiro32(número: Inteiro, maior_primeiro: Lógico) -> Octetos
função Octetos.de_inteiro64(número: Inteiro, maior_primeiro: Lógico) -> Octetos
função Octetos.para_inteiro16(maior_primeiro: Lógico) -> Opcional<Inteiro>
função Octetos.para_inteiro32(maior_primeiro: Lógico) -> Opcional<Inteiro>
função Octetos.para_inteiro64(maior_primeiro: Lógico) -> Opcional<Inteiro>
função Octetos.crc32() -> Inteiro
função Octetos.adler32() -> Inteiro
função Octetos.comprimir() -> Octetos
função Octetos.descomprimir() -> Resultado<Octetos, ErroDeCompressão>
função Octetos.selo() -> Inteiro
```

- `aparar` remove espaço em branco das duas pontas. `separar` com
  separador vazio devolve lista com o texto inteiro como único item.
- `para_texto` de `Octetos` falha com `ErroDeTexto.NãoÉUtf8` se os
  octetos não forem UTF-8 válido. Nunca substitui caractere em
  silêncio.
- `Octetos.de` constrói octetos de lista de números, cada um entre
  0 e 255; o primeiro fora disso é
  `Erro(ErroDeTexto.ForaDoIntervalo(número))`. É também o ensaio do
  erro: em `teste`, `Octetos.de([255, 254])` constrói octeto
  inválido sem disco real e prova `para_texto` devolvendo
  `Erro(NãoÉUtf8)` — erro previsto se ensaia, não se espera acontecer.

- Octetos operável (fatia 15C): `obter` fora do índice é `Nenhum`;
  `fatiar` prende os índices como o de lista; `acrescentar` fora de
  0–255 é `Erro(ErroDeTexto.ForaDoIntervalo(número))`, coerente com
  `Octetos.de`, sem clamp; `repetir` com quantidade menor ou igual a
  zero ou octetos vazios devolve vazio, e produto além de 64 bits é
  estouro definido como o de `Grade`. `para_hexadecimal` devolve
  dígitos minúsculos sem prefixo; `de_hexadecimal` exige comprimento
  par só de dígitos hexadecimais (vazio vale) e o resto é
  `Erro(ErroDeAnálise.FormatoInválido(texto))`.
- Ordem de octetos é nomeada pelo parâmetro `maior_primeiro`:
  `verdadeiro` põe o octeto mais significativo primeiro, `falso` o
  menos significativo. `de_inteiro16/32` usa os bits baixos módulo
  2¹⁶/2³² e `de_inteiro64` os 64 bits; `para_inteiro16/32` exige
  exatamente 2/4 octetos e devolve o valor sem sinal como `Inteiro`,
  `para_inteiro64` exige exatamente 8 e reinterpreta com sinal;
  tamanho errado é `Nenhum`.
- `crc32` é o CRC-32 IEEE refletido (inicial e xor final
  `0xFFFFFFFF`) e `adler32` o Adler-32 padrão, ambos devolvendo
  `Inteiro` não-negativo. `comprimir`/`descomprimir` são DEFLATE em
  formato zlib (RFC 1950), nível 6: interpretador usa a zlib do
  Python e o nativo a zlib do sistema (`-lz`). Dado inválido,
  truncado, com lixo depois do fim ou acima do teto de 256 MiB de
  descompressão (contra bomba) é
  `Erro(ErroDeCompressão.DadosInválidos)`. Byte comprimido pode
  diferir entre implementações da zlib; o desfeito é o mesmo.
- `selo` é o hash determinístico da casa (fatia 15C), estável entre
  motores e versões, para arte generativa e chave de cache do
  programa: `Inteiro.selo` é o finalizador SplitMix64 sobre
  `n + 0x9E3779B97F4A7C15` módulo 2⁶⁴ reinterpretado com sinal;
  `Texto.selo` e `Octetos.selo` são FNV-1a 64 sobre os octetos
  (UTF-8 no texto) seguido do mesmo finalizador. Não é hash
  criptográfico nem serve para senha.

```apr
tipo ErroDeTexto = variantes { NãoÉUtf8, ForaDoIntervalo(Inteiro) }
tipo ErroDeCompressão = variantes { DadosInválidos }
```

### 7.2 Lista, Mapa e Conjunto

```apr
função Lista<T>.quantidade() -> Inteiro
função Lista<T>.está_vazio() -> Lógico
função Lista<T>.primeiro() -> Opcional<T>
função Lista<T>.último() -> Opcional<T>
função Lista<T>.obter(índice: Inteiro) -> Opcional<T>
função Lista<T>.conter(valor: T) -> Lógico
função Lista<T>.acrescentar(valor: T) -> Lista<T>
função Lista<T>.remover(valor: T) -> Lista<T>
função Lista<T>.transformar<U>(f: (T) -> U) -> Lista<U>
função Lista<T>.filtrar(f: (T) -> Lógico) -> Lista<T>
função Lista<T>.buscar(f: (T) -> Lógico) -> Opcional<T>
função Lista<T>.reduzir<U>(inicial: U, f: (U, T) -> U) -> U
função Lista<T>.ordenar() -> Lista<T>
função Lista<Texto>.juntar(separador: Texto) -> Texto
função Lista<T>.vazia() -> Lista<T>
função Lista.gerar<T>(quantidade: Inteiro, f: (Inteiro) -> T) -> Lista<T>
função Lista.repetir<T>(valor: T, quantidade: Inteiro) -> Lista<T>
função Lista<T>.fatiar(início: Inteiro, fim: Inteiro) -> Lista<T>
função Lista<T>.inverter() -> Lista<T>
função Lista<T>.concatenar(outra: Lista<T>) -> Lista<T>
função Lista<T>.definir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>
função Lista<T>.inserir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>
função Lista<T>.remover_em(índice: Inteiro) -> Opcional<Lista<T>>

função Intervalo.de(início: Inteiro, fim: Inteiro) -> Intervalo
função Intervalo.com_passo(início: Inteiro, fim: Inteiro, passo: Inteiro) -> Intervalo
função Intervalo.início() -> Inteiro
função Intervalo.fim() -> Inteiro
função Intervalo.passo() -> Inteiro
função Intervalo.quantidade() -> Inteiro
função Intervalo.está_vazio() -> Lógico
função Intervalo.conter(valor: Inteiro) -> Lógico
função Intervalo.primeiro() -> Opcional<Inteiro>
função Intervalo.último() -> Opcional<Inteiro>
função Intervalo.para_lista() -> Lista<Inteiro>
função Intervalo.transformar<U>(f: (Inteiro) -> U) -> Lista<U>
função Intervalo.filtrar(f: (Inteiro) -> Lógico) -> Lista<Inteiro>
função Intervalo.reduzir<U>(inicial: U, f: (U, Inteiro) -> U) -> U

função Grade.criar<T>(largura: Inteiro, altura: Inteiro, valor: T) -> Grade<T>
função Grade.gerar<T>(largura: Inteiro, altura: Inteiro, f: (Inteiro, Inteiro) -> T) -> Grade<T>
função Grade<T>.largura() -> Inteiro
função Grade<T>.altura() -> Inteiro
função Grade<T>.quantidade() -> Inteiro
função Grade<T>.está_vazio() -> Lógico
função Grade<T>.obter(x: Inteiro, y: Inteiro) -> Opcional<T>
função Grade<T>.definir(x: Inteiro, y: Inteiro, valor: T) -> Opcional<Grade<T>>
função Grade<T>.transformar<U>(f: (T) -> U) -> Grade<U>
função Grade<T>.vizinhos(x: Inteiro, y: Inteiro) -> Lista<T>
função Grade<T>.para_lista() -> Lista<T>

função Mapa<C, V>.quantidade() -> Inteiro
função Mapa<C, V>.está_vazio() -> Lógico
função Mapa<C, V>.obter(chave: C) -> Opcional<V>
função Mapa<C, V>.conter(chave: C) -> Lógico
função Mapa<C, V>.definir(chave: C, valor: V) -> Mapa<C, V>
função Mapa<C, V>.remover(chave: C) -> Mapa<C, V>
função Mapa<C, V>.chaves() -> Lista<C>
função Mapa<C, V>.valores() -> Lista<V>
função Mapa<C, V>.vazio() -> Mapa<C, V>

função Conjunto<T>.quantidade() -> Inteiro
função Conjunto<T>.está_vazio() -> Lógico
função Conjunto<T>.conter(valor: T) -> Lógico
função Conjunto<T>.acrescentar(valor: T) -> Conjunto<T>
função Conjunto<T>.remover(valor: T) -> Conjunto<T>
função Conjunto<T>.para_lista() -> Lista<T>
função Conjunto.de<T>(valores: Lista<T>) -> Conjunto<T>
função Conjunto<T>.vazio() -> Conjunto<T>
```

- `obter` com índice fora da lista devolve `Nenhum`; índice negativo
  idem. Não há acesso por colchetes, para não haver leitura que
  quebra o programa.
- `remover` de lista remove a primeira ocorrência; valor ausente
  devolve lista igual. `remover` de mapa e conjunto com chave ou
  valor ausente devolve cópia igual.
- `ordenar` exige elemento comparável (`Inteiro`, `Decimal`,
  `Flutuante`, `Texto`, `Data` ou distinto deles); outro elemento é
  erro `APR317`. Ordenação é estável. Em `Flutuante`, `ordenar`
  usa ordem total definida: `-infinito`, finitos em ordem
  numérica, `+infinito` e não-número por último; `-0.0f` e `0.0f`
  empatam e a estabilidade mantém a ordem de entrada. A mesma
  ordem vale para `Conjunto<Flutuante>.para_lista()`.
- `chaves()` e `valores()` vêm na mesma ordem, ordenadas pela chave;
  `valores()` segue a ordem das chaves, não ordem de inserção.
- `Lista.vazia()`, `Mapa.vazio()` e `Conjunto.vazio()` existem para
  coleção vazia com tipo declarado sem literal ambíguo:
  `seja nomes: Lista<Texto> = Lista.vazia()`.
- Lista por índice (fatia 15B): `gerar`/`repetir` com quantidade
  menor ou igual a zero devolvem lista vazia e `gerar` não chama a
  função. `fatiar(início, fim)` prende os dois índices ao intervalo
  da lista (clamp documentado) e devolve vazia se o início preso
  alcançar o fim preso; nunca quebra. `definir`/`remover_em` fora do
  índice e `inserir` fora de `0` até a quantidade devolvem `Nenhum`,
  como `obter`; dentro devolvem `Algum` com lista nova e a original
  intacta. Enumerar é só a forma `para cada nome, índice em ...`;
  parear duas listas (zip) não tem método nesta fatia: índice com
  `obter` cobre, sem tipo par novo.
- `Intervalo` (fatia 15B): fim exclusivo. Passo zero, passo positivo
  com início maior ou igual ao fim e passo negativo com início menor
  ou igual ao fim são intervalo vazio, sem erro. Quantidade além de
  64 bits é estouro definido: `APR601` fora de `resultado(...)`,
  `Erro(ErroDeConta.Estouro)` dentro, antes de alocar lista.
- `Grade<T>` (fatia 15B): ordem de leitura é `y` maior, `x` menor;
  `para_lista()` e `para cada` (linha a linha) seguem essa ordem.
  `obter` fora devolve `Nenhum`; `definir` fora devolve `Nenhum` e
  dentro devolve `Algum` com grade nova. `vizinhos` são os 4
  ortogonais em ordem de leitura (cima, esquerda, direita, baixo),
  omitindo fora da grade; ponto fora devolve lista vazia. Dimensão
  menor ou igual a zero em qualquer eixo normaliza para grade vazia
  0×0. Largura vezes altura além de 64 bits é estouro definido como
  o do `Intervalo`, antes de alocar.

### 7.3 Número e conversão

```apr
função Inteiro.para_texto() -> Texto
função Decimal.para_texto() -> Texto
função Decimal.para_percentual() -> Texto
função Flutuante.para_texto() -> Texto
função Lógico.para_texto() -> Texto
função Data.para_texto() -> Texto
função Inteiro.para_decimal() -> Decimal
função Inteiro.para_flutuante() -> Flutuante
função Decimal.para_flutuante() -> Flutuante
função Decimal.para_inteiro() -> Resultado<Inteiro, ErroDeConta>
função Flutuante.para_inteiro() -> Resultado<Inteiro, ErroDeConta>
função Flutuante.para_decimal() -> Resultado<Decimal, ErroDeConta>
função Inteiro.analisar(texto: Texto) -> Resultado<Inteiro, ErroDeAnálise>
função Decimal.analisar(texto: Texto) -> Resultado<Decimal, ErroDeAnálise>
função Flutuante.analisar(texto: Texto) -> Resultado<Flutuante, ErroDeAnálise>
```

Conta de verdade (fatia 15A, aprovada em 31/12/2026): constante
nomeada é função do tipo `Flutuante`, sem capacidade, e operação
sobre um valor principal é método desse valor; operação de três
papéis sem dono natural (`interpolar`, `passo_suave`) é função do
tipo. Uma forma canônica só, sem sinônimo concorrente e sem tipo
`Conta` novo. Constante nomeada evita o erro de cada programa
digitar a própria aproximação de π, τ ou φ e desalinhar ângulo,
anel ou composição entre dois lugares do mesmo desenho; o valor é
o double mais próximo do número real, τ é exatamente o dobro de
π em double e a proporção áurea é `(1 + raiz(5)) / 2` em double.
Ângulo é sempre radiano.

```apr
função Flutuante.pi() -> Flutuante
função Flutuante.tau() -> Flutuante
função Flutuante.e() -> Flutuante
função Flutuante.proporção_áurea() -> Flutuante
função Flutuante.infinito() -> Flutuante
função Flutuante.não_número() -> Flutuante
função Flutuante.interpolar(a: Flutuante, b: Flutuante, parte: Flutuante) -> Flutuante
função Flutuante.passo_suave(borda0: Flutuante, borda1: Flutuante, x: Flutuante) -> Flutuante
função Flutuante.seno() -> Flutuante
função Flutuante.cosseno() -> Flutuante
função Flutuante.tangente() -> Flutuante
função Flutuante.arco_seno() -> Flutuante
função Flutuante.arco_cosseno() -> Flutuante
função Flutuante.arco_tangente() -> Flutuante
função Flutuante.arco_tangente2(x: Flutuante) -> Flutuante
função Flutuante.exponencial() -> Flutuante
função Flutuante.logaritmo() -> Flutuante
função Flutuante.logaritmo10() -> Flutuante
função Flutuante.logaritmo2() -> Flutuante
função Flutuante.potência(expoente: Flutuante) -> Flutuante
função Flutuante.raiz_quadrada() -> Flutuante
função Flutuante.raiz_cúbica() -> Flutuante
função Flutuante.hipotenusa(outro: Flutuante) -> Flutuante
função Flutuante.absoluto() -> Flutuante
função Flutuante.sinal() -> Flutuante
função Flutuante.mínimo(outro: Flutuante) -> Flutuante
função Flutuante.máximo(outro: Flutuante) -> Flutuante
função Flutuante.limitar(mínimo: Flutuante, máximo: Flutuante) -> Flutuante
função Flutuante.piso() -> Flutuante
função Flutuante.teto() -> Flutuante
função Flutuante.arredondar() -> Flutuante
função Flutuante.truncar() -> Flutuante
função Flutuante.fração() -> Flutuante
função Flutuante.módulo_euclidiano(divisor: Flutuante) -> Flutuante
função Flutuante.é_finito() -> Lógico
função Flutuante.é_infinito() -> Lógico
função Flutuante.é_não_número() -> Lógico
função Inteiro.absoluto() -> Inteiro
função Inteiro.sinal() -> Inteiro
função Inteiro.mínimo(outro: Inteiro) -> Inteiro
função Inteiro.máximo(outro: Inteiro) -> Inteiro
função Inteiro.limitar(mínimo: Inteiro, máximo: Inteiro) -> Inteiro
função Inteiro.módulo_euclidiano(divisor: Inteiro) -> Inteiro
função Inteiro.e_bits(outro: Inteiro) -> Inteiro
função Inteiro.ou_bits(outro: Inteiro) -> Inteiro
função Inteiro.ou_exclusivo(outro: Inteiro) -> Inteiro
função Inteiro.inverter_bits() -> Inteiro
função Inteiro.deslocar_esquerda(quantidade: Inteiro) -> Inteiro
função Inteiro.deslocar_direita(quantidade: Inteiro) -> Inteiro
função Inteiro.selo() -> Inteiro
```

- `y.arco_tangente2(x)` é o arco tangente de `y / x` com o
  quadrante decidido pelos sinais dos dois, no intervalo
  `[-π, π]`. `base.potência(expoente)` é a base elevada ao
  expoente. `a.hipotenusa(b)` é a raiz de `a² + b²` sem estouro
  intermediário. `logaritmo` é o natural; `logaritmo10` e
  `logaritmo2` são as bases 10 e 2.
- Domínio inválido de `Flutuante` devolve direto, sem exceção e
  sem `Resultado`, seguindo a aritmética binária e a libm (seção
  6.3): raiz quadrada de negativo, logaritmo de negativo e
  arco_seno/arco_cosseno fora de `[-1, 1]` devolvem não-número;
  logaritmo de zero é `-infinito`; potência inválida (base
  negativa com expoente fracionário) é não-número e zero elevado
  a expoente negativo é infinito com o sinal da regra binária;
  exponencial grande demais é infinito e pequena demais é zero.
  Quem converte para `Inteiro` ou `Decimal` é que recebe
  `Resultado`, porque ali o valor precisa caber num tipo exato.
- `sinal` devolve o mesmo tipo: `-1`, zero ou `1` em `Inteiro`;
  `-1.0f`, o zero com o próprio sinal ou `1.0f` em `Flutuante`,
  e não-número devolve não-número. `absoluto` de `Inteiro` em
  `-9223372036854775808` é estouro definido: `APR601` fora de
  `resultado(...)`, `Erro(ErroDeConta.Estouro)` dentro.
- `mínimo` e `máximo` de `Flutuante` propagam não-número em vez
  de escondê-lo; entre `-0.0f` e `0.0f`, o mínimo é `-0.0f` e o
  máximo é `0.0f`. `limitar` prende o valor ao intervalo;
  em `Flutuante`, não-número envolvido ou mínimo maior que o
  máximo devolve não-número; em `Inteiro`, mínimo maior que o
  máximo é erro definido (`APR601` fora de `resultado(...)`,
  `Erro(ErroDeConta.IntervaloVazio)` dentro).
- `piso`, `teto`, `arredondar`, `truncar` e `fração` devolvem
  `Flutuante`. `arredondar` é meio-para-par sobre o valor binário
  exato, como o `Decimal` de 38 dígitos: `2.5f` vira `2.0f`,
  `3.5f` vira `4.0f`. `fração` é a parte fracionária com o sinal
  do valor (`fração` de `-1.25f` é `-0.25f`); infinito e
  não-número devolvem não-número.
- `módulo_euclidiano` devolve resto nunca negativo para divisor
  finito não nulo, nos dois tipos. Divisor zero em `Inteiro` é
  erro de conta definido (`APR601` fora de `resultado(...)`,
  `Erro(ErroDeConta.DivisãoPorZero)` dentro); em `Flutuante` é
  não-número.
- `interpolar(a, b, parte)` é exatamente `a + (b - a) * parte`;
  `parte` fora de `[0, 1]` extrapola, sem prender. 
  `passo_suave(borda0, borda1, x)` prende
  `t = (x - borda0) / (borda1 - borda0)` a `[0, 1]` e devolve
  `t * t * (3 - 2 * t)`; bordas invertidas funcionam pela mesma
  fórmula e bordas iguais viram degrau definido: `0.0f` abaixo da
  borda, `0.5f` na borda, `1.0f` acima. Não-número propaga.
- `Inteiro.para_flutuante` e `Decimal.para_flutuante` devolvem o
  double mais próximo, arredondando meio-para-par; acima de
  2^53 o `Inteiro` pode perder precisão, e `Decimal` de magnitude
  extrema vira infinito com sinal. Dinheiro continua `Decimal`:
  converter é decisão escrita no código, nunca implícita.
- `Flutuante.para_inteiro` trunca em direção a zero; não-número é
  `Erro(ErroDeConta.NãoÉInteiro)` e infinito ou valor fora de 64
  bits é `Erro(ErroDeConta.Estouro)`.
  `Flutuante.para_decimal` usa a representação decimal mais curta
  que volta ao mesmo flutuante, a mesma de `para_texto`, e
  preserva o zero negativo; infinito e não-número são
  `Erro(ErroDeConta.NãoÉDecimal)`.
- `para_texto` de `Decimal` usa vírgula decimal e nunca notação
  científica. De `Flutuante`, usa ponto decimal e a representação
  mais curta que volta ao mesmo double, com `"inf"`, `"-inf"` e
  `"nan"` para os valores especiais e notação científica fora de
  `[0.0001, 1e16)`. De `Lógico`, devolve `"verdadeiro"` ou
  `"falso"`. De `Data`, devolve ISO 8601 em UTC
  (`"2026-12-30T22:43:00Z"`).
- `Decimal.para_inteiro` só converte se não houver fração e couber
  em 64 bits; senão, `Erro(ErroDeConta.NãoÉInteiro)` ou
  `Erro(ErroDeConta.Estouro)`. Nunca trunca em silêncio.
- `analisar` aceita sinal inicial e, para `Decimal` e
  `Flutuante`, vírgula ou ponto decimal; `Flutuante.analisar`
  aceita expoente e não aceita `inf`, `nan`, sublinhado nem
  espaço nas pontas, e magnitude que viraria infinito é
  `ErroDeAnálise.ForaDoIntervalo`. Texto com espaço nas pontas é
  erro de análise; quem quer tolerância chama `aparar()` antes,
  explicitamente.
  `Decimal.analisar` fala português como a pessoa digita (fatia 7):
  `10%` e `10 por cento` (dividido por 100), `R$ 1.500` (milhar
  com ponto depois do símbolo), `64 milhões` e `1,5 bilhões`
  (escala com concordância conferida). Número falado por extenso
  de zero a cento e noventa e nove também entra na construção:
  `dez por cento`, `vinte e cinco`, `cento e um`, `um milhão`;
  fora dessa gramática recusa, nunca chuta. Contexto decide o
  sentido da palavra: nome próprio não é número (Maria tinha 10
  gatos e Nove morreu, sobraram 9), exceção se diz com `se`,
  `ser` e `estar` são construções distintas e ambiguidade de
  vocabulário é `Erro(Ambíguo(...))` pedindo contexto. Suíte de
  treino executável em `casa/contexto-portugues.apr`, na
  conformidade como `passa/contexto-portugues.apr`. Percentual grande de volta
  é `para_percentual()` em escala: `"64 milhões por cento"`.

- Bits de `Inteiro` (fatia 15C) são métodos, sem operador novo na
  gramática, com semântica de 64 bits com sinal: `e_bits`, `ou_bits`,
  `ou_exclusivo` e `inverter_bits` operam sobre os 64 bits;
  `deslocar_esquerda` descarta o que sai e preenche com zero;
  `deslocar_direita` é aritmético e preserva o sinal. Deslocamento
  fora de 0–63 é definido, nunca indefinido: esquerda de 64 ou mais
  devolve `0`, direita de 64 ou mais satura para `0` ou `-1`
  conforme o sinal, e quantidade negativa desloca para o lado
  oposto com as mesmas regras extremas. `Inteiro.selo` está definido
  na seção 7.1.

```apr
tipo ErroDeConta = variantes { Estouro, DivisãoPorZero, NãoÉInteiro, IntervaloVazio, NãoÉDecimal }
tipo ErroDeAnálise = variantes { FormatoInválido(Texto), ForaDoIntervalo(Texto) }
```

### 7.4 Data e Duração

```apr
função Data.analisar(texto: Texto) -> Resultado<Data, ErroDeAnálise>
função Data.somar(duração: Duração) -> Data
função Data.diferença(outra: Data) -> Duração
função Duração.de_segundos(segundos: Inteiro) -> Duração
função Duração.de_minutos(minutos: Inteiro) -> Duração
função Duração.de_horas(horas: Inteiro) -> Duração
função Duração.em_segundos() -> Inteiro
```

`Data.analisar` aceita `AAAA-MM-DD` (meia-noite UTC) e instante ISO
8601 com `Z`. Fuso horário nomeado está fora da v0.1; programa que
precisa de hora local recebe o deslocamento como dado e soma
`Duração`, explicitamente.

### 7.5 Relógio e Aleatório

```apr
função Relógio.agora() -> Data
função Relógio.hoje() -> Data
função Relógio.falso(instante: Data) -> Relógio

função Aleatório.flutuante() -> Flutuante
função Aleatório.inteiro_entre(mínimo: Inteiro, máximo: Inteiro)
    -> Resultado<Inteiro, ErroDeConta>
função Aleatório.escolher<T>(valores: Lista<T>) -> Opcional<T>
função Aleatório.embaralhar<T>(valores: Lista<T>) -> Lista<T>
função Aleatório.falso(semente: Inteiro) -> Aleatório
```

- `hoje()` é o dia civil em UTC à meia-noite. `Relógio.falso` só em
  `teste`; `agora()` dele devolve sempre o instante dado.
- `inteiro_entre` inclui os dois extremos; mínimo maior que máximo
  devolve `Erro(ErroDeConta.IntervaloVazio)`.
- `escolher` de lista vazia devolve `Nenhum`. `Aleatório.falso` com
  a mesma semente produz sempre a mesma sequência, em qualquer
  implementação conforme; a sequência exata faz parte da suíte de
  conformidade. O algoritmo é o **SplitMix64**, fixado aqui para a
  sequência ser contrato, não detalhe de implementação: o estado
  começa na semente (módulo 2⁶⁴); cada sorteio soma
  `0x9E3779B97F4A7C15` ao estado, mistura com
  `z = (z ⊕ (z ≫ 30)) × 0xBF58476D1CE4E5B9`,
  `z = (z ⊕ (z ≫ 27)) × 0x94D049BB133111EB` e devolve
  `z ⊕ (z ≫ 31)`, tudo módulo 2⁶⁴. `inteiro_entre(mínimo, máximo)`
  usa rejeição para não enviesar: com `faixa = máximo − mínimo + 1`,
  descarta sorteio maior ou igual a `2⁶⁴ − (2⁶⁴ mod faixa)` e
  devolve `mínimo + (sorteio mod faixa)`. `escolher` sorteia índice
  por `inteiro_entre(0, quantidade − 1)`; `embaralhar` é Fisher–Yates
  de trás para frente, trocando a posição `i` com
  `inteiro_entre(0, i)`. Conferência: semente `42`,
  `inteiro_entre(1, 100)` cinco vezes devolve `14, 92, 59, 65, 51`.
- `flutuante()` (fatia 15C) devolve `Flutuante` em `[0, 1)` com 53
  bits do sorteio: `(sorteio ≫ 11) × 2⁻⁵³`, determinístico da
  semente como o resto. Capacidade real de `principal` nasce com
  semente do sistema nos dois motores; o hospedeiro pode fixá-la
  pela variável de ambiente `APRUMO_SEMENTE_ALEATORIO` para
  reproduzir a mesma sequência entre motores — o programa não lê
  essa variável sem capacidade `Ambiente`, e valor inválido cai
  para a semente do sistema. `Aleatório.falso` continua só em
  `teste`.

### 7.6 Arquivos

```apr
função LeituraDeArquivos.ler_texto(caminho: Texto)
    -> Resultado<Texto, ErroDeArquivo>
função LeituraDeArquivos.ler_octetos(caminho: Texto)
    -> Resultado<Octetos, ErroDeArquivo>
função LeituraDeArquivos.existe(caminho: Texto) -> Lógico
função LeituraDeArquivos.listar(pasta: Texto)
    -> Resultado<Lista<Texto>, ErroDeArquivo>
função LeituraDeArquivos.restrita_a(pasta: Texto) -> LeituraDeArquivos
função LeituraDeArquivos.falsa(arquivos: Mapa<Texto, Texto>)
    -> LeituraDeArquivos

função EscritaDeArquivos.escrever_texto(caminho: Texto, conteúdo: Texto)
    -> Resultado<Unidade, ErroDeArquivo>
função EscritaDeArquivos.escrever_octetos(caminho: Texto, conteúdo: Octetos)
    -> Resultado<Unidade, ErroDeArquivo>
função EscritaDeArquivos.apagar(caminho: Texto)
    -> Resultado<Unidade, ErroDeArquivo>
função EscritaDeArquivos.criar_pasta(caminho: Texto)
    -> Resultado<Unidade, ErroDeArquivo>
função EscritaDeArquivos.mudar_nome(origem: Texto, destino: Texto)
    -> Resultado<Unidade, ErroDeArquivo>
função EscritaDeArquivos.restrita_a(pasta: Texto) -> EscritaDeArquivos
função EscritaDeArquivos.falsa() -> EscritaDeArquivos
```

```apr
tipo ErroDeArquivo = variantes {
  NãoEncontrado(Texto),
  SemPermissão(Texto),
  ForaDoAlcance(Texto),
  NãoÉTexto(Texto),
  FalhaDoSistema(Texto)
}
```

- Caminho é relativo à raiz que o hospedeiro entregou ou à pasta da
  restrição. Caminho absoluto é `ForaDoAlcance`, sempre: programa
  Aprumo não nomeia o disco inteiro. A conferência é real nos dois
  motores (fatia 15C): `..` que escapa da raiz, `restrita_a` que
  tenta alargar para pasta irmã e elo simbólico que aponta para
  fora são `ForaDoAlcance`, resolvendo o ancestral existente do
  caminho antes de decidir. `restrita_a` só estreita; restrição
  inválida vira capacidade fora do alcance, nunca mais larga.
- Raiz do hospedeiro: no interpretador é a pasta do arquivo-fonte;
  no executável nativo é a pasta atual de trabalho do executável.
  É diferença de hospedeiro declarada, não de semântica: o programa
  só enxerga caminho relativo dentro da raiz que recebeu.
- Erro de arquivo carrega só o caminho original que o programa
  escreveu, igual nos motores — inclusive `FalhaDoSistema`, sem
  texto do sistema operacional anexado. `existe` fora do alcance
  devolve `falso`, também na capacidade falsa.
- `ler_texto` de arquivo que não é UTF-8 válido falha com
  `NãoÉTexto`. `listar` devolve nomes ordenados, sem caminho,
  omitindo nome que não é UTF-8 válido.
- `escrever_texto` cria ou substitui o arquivo inteiro; não há
  anexar na v0.1. Pasta mãe inexistente é `NãoEncontrado`.
  `criar_pasta` cria a pasta e as mães e é idempotente se já é
  pasta. Ler pasta, apagar pasta, listar arquivo e escrever sobre
  pasta são `FalhaDoSistema`.
- `LeituraDeArquivos.falsa` recebe mapa de caminho para conteúdo e
  responde só dele; caminho fora do mapa é `NãoEncontrado`.
  `EscritaDeArquivos.falsa` começa vazia e guarda em memória o que
  for escrito durante o teste.

### 7.7 Rede, Ambiente, Diário e Argumentos

```apr
função Rede.buscar_texto(endereço: Texto)
    -> Resultado<Texto, ErroDeRede>
função Rede.enviar_texto(endereço: Texto, conteúdo: Texto)
    -> Resultado<Texto, ErroDeRede>
função Rede.restrita_a(domínio: Texto) -> Rede
função Rede.falsa(respostas: Mapa<Texto, Texto>) -> Rede

função Ambiente.obter(nome: Texto) -> Opcional<Texto>
função Ambiente.restrita_a(nomes: Lista<Texto>) -> Ambiente
função Ambiente.falso(valores: Mapa<Texto, Texto>) -> Ambiente

função Diário.registrar(mensagem: Texto) -> Unidade
função Diário.avisar(mensagem: Texto) -> Unidade
função Diário.falso() -> Diário

função Argumentos.lista() -> Lista<Texto>
função Argumentos.restritos_ao_vocabulario(vocabulario: Mapa<Texto, Lista<Texto>>)
    -> Resultado<Lista<Texto>, ErroDeArgumento>
função Argumentos.falsos(valores: Lista<Texto>) -> Argumentos

tipo ErroDeArgumento = variantes {
  ForaDoVocabulário(Texto, Texto),
  Ambíguo(Texto, Texto)
}
```

```apr
tipo ErroDeRede = variantes {
  EndereçoInválido(Texto),
  ForaDoAlcance(Texto),
  SemResposta(Texto),
  RespostaDoServiço(Inteiro, Texto)
}
```

- `buscar_texto` faz requisição de leitura e devolve o corpo como
  texto; `enviar_texto` envia o conteúdo como corpo e devolve o
  corpo da resposta. Estado de resposta fora da faixa de sucesso é
  `ErroDeRede.RespostaDoServiço(estado, corpo)`, nunca sucesso disfarçado.
- Endereço deve ser `https://` ou, em capacidade falsa, qualquer
  texto que case com o mapa de respostas. `http://` sem `s` é
  `EndereçoInválido` em capacidade real.
- `Rede.falsa` responde do mapa por endereço exato; endereço fora do
  mapa é `SemResposta`. `Ambiente.falso` e `Diário.falso` só em
  `teste`; diário falso descarta as mensagens na v0.1.
- Cabeçalho, método além de buscar/enviar e corpo binário estão fora
  do núcleo v0.1 e entram, se entrarem, por proposta (seção 13).
- `Argumentos.lista()` devolve os argumentos de linha de comando
  como `Lista<Texto>`, na ordem dada, sem o nome do programa. É a
  única porta de entrada de ferramenta de linha de comando:
  variável de ambiente não é substituto. No interpretador, vêm
  depois de `--`: `aprumo executar programa.apr -- item desconto=10`;
  no executável nativo, são os argumentos do próprio executável.
  `Argumentos.falsos([...])` só em `teste`, como toda capacidade
  falsa. Programa que declara `Argumentos` mostra a capacidade no
  manifesto de permissões, como qualquer outra. Argumento que não
  é UTF-8 válido é recusado pelo hospedeiro antes de entrar no
  programa, com `APR007`, nos dois motores — byte torto nem palavra
  é, fluência nenhuma conserta.
- **Fluência na raiz** (ideia de Caio, 31/12/2026):
  `restritos_ao_vocabulario` recebe o vocabulário declarado —
  termo canônico para formas declaradas (abreviação, acrônimo,
  sinônimo-âncora) — e canonicaliza o digitado: sem acento, caixa,
  abreviação como prefixo único de pelo menos três letras e
  sinônimo do tesauro caem no termo canônico. Na compilação, a
  ferramenta consulta o mapa do dicionário pt-BR e embute só a
  **seção conjunta** dos termos declarados, com tamanho medido no
  código gerado; dicionário inteiro nunca entra no executável.
  Sinônimo só entra do **sentido ancorado**: grupo do tesauro que
  contém uma forma declarada além do termo — tesauro é
  polissêmico (`entrada` também é porta) e a declaração do
  programa é o contexto que desambigua. Fora do vocabulário é
  `Erro(ForaDoVocabulário(digitado, sugestão))`; forma que casa
  com dois termos é `Erro(Ambíguo(digitado, candidatos))`, nunca
  chute. Argumento `chave=valor` canonicaliza a chave; o valor só
  canonicaliza se ele mesmo é termo do vocabulário
  (`cliente=parceiro`), número e texto livre passam intactos
  (`desconto=10%`). No gerador nativo o vocabulário precisa ser
  mapa literal declarado, direto ou constante de módulo, porque a
  seção nasce na compilação.

### 7.8 Cor, tela e ruído

Fatia 15C (aprovada por Caio em 31/12/2026): a arte generativa
deixa de ser contorção e vira núcleo, nos dois motores e nos dois
perfis, com o mesmo pixel. Um modelo de canal canônico só:
`Inteiro` 0–255, que casa com PNG de 8 bits; mistura interna é em
`Flutuante` e o arredondamento de canal é meio-para-cima, idêntico
nos motores. Ângulo é sempre radiano. Coordenada de tela tem `x`
para a direita e `y` para baixo; o pixel `(x, y)` cobre
`[x, x+1) × [y, y+1)`. Rotação positiva gira no sentido da fórmula
`x' = x·cos − y·sen`, `y' = x·sen + y·cos`, que com `y` para baixo
aparece horária na tela.

```apr
função Cor.rgba(vermelho: Inteiro, verde: Inteiro, azul: Inteiro, alfa: Inteiro) -> Cor
função Cor.rgb(vermelho: Inteiro, verde: Inteiro, azul: Inteiro) -> Cor
função Cor.de_hexadecimal(texto: Texto) -> Resultado<Cor, ErroDeAnálise>
função Cor.sobre(fundo: Cor) -> Cor
função Cor.com_alfa(alfa: Inteiro) -> Cor
função Cor.interpolar(outra: Cor, parte: Flutuante) -> Cor
função Cor.para_hexadecimal() -> Texto
função Parada.de(posição: Flutuante, cor: Cor) -> Parada
função Gradiente.linear(de: Cor, para: Cor) -> Gradiente
função Gradiente.radial(de: Cor, para: Cor) -> Gradiente
função Gradiente.de_paradas(paradas: Lista<Parada>) -> Gradiente
função Gradiente.cor_em(parte: Flutuante) -> Cor
função Gradiente.é_radial() -> Lógico
função Ponto.de(x: Flutuante, y: Flutuante) -> Ponto
função Ponto.origem() -> Ponto
função Ponto.somar(vetor: Vetor) -> Ponto
função Ponto.diferença(outro: Ponto) -> Vetor
função Ponto.distância(outro: Ponto) -> Flutuante
função Ponto.interpolar(outro: Ponto, parte: Flutuante) -> Ponto
função Vetor.de(x: Flutuante, y: Flutuante) -> Vetor
função Vetor.zero() -> Vetor
função Vetor.somar(outro: Vetor) -> Vetor
função Vetor.subtrair(outro: Vetor) -> Vetor
função Vetor.escalar(fator: Flutuante) -> Vetor
função Vetor.produto_escalar(outro: Vetor) -> Flutuante
função Vetor.comprimento() -> Flutuante
função Vetor.normalizar() -> Vetor
função Vetor.girar(ângulo: Flutuante) -> Vetor
função Vetor.ângulo() -> Flutuante
função Transformação.identidade() -> Transformação
função Transformação.transladar(dx: Flutuante, dy: Flutuante) -> Transformação
função Transformação.girar(ângulo: Flutuante) -> Transformação
função Transformação.escalar(sx: Flutuante, sy: Flutuante) -> Transformação
função Transformação.cisalhar(kx: Flutuante, ky: Flutuante) -> Transformação
função Transformação.compor(outra: Transformação) -> Transformação
função Transformação.aplicar(ponto: Ponto) -> Ponto
função Transformação.aplicar_vetor(vetor: Vetor) -> Vetor
função Transformação.inverter() -> Opcional<Transformação>
função Imagem.criar(largura: Inteiro, altura: Inteiro, fundo: Cor) -> Imagem
função Imagem.de_grade(grade: Grade<Cor>) -> Imagem
função Imagem.largura() -> Inteiro
função Imagem.altura() -> Inteiro
função Imagem.quantidade() -> Inteiro
função Imagem.está_vazio() -> Lógico
função Imagem.obter(x: Inteiro, y: Inteiro) -> Opcional<Cor>
função Imagem.preencher(cor: Cor) -> Imagem
função Imagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Imagem
função Imagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Imagem
função Imagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Imagem
função Imagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem
função Imagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Imagem
função Imagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem
função Imagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Imagem
função Imagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Imagem
função Imagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Imagem
função Imagem.para_grade() -> Grade<Cor>
função Imagem.para_png() -> Octetos
função Ruído.com_semente(semente: Inteiro) -> Ruído
função Ruído.valor2d(x: Flutuante, y: Flutuante) -> Flutuante
função Ruído.fbm(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante
função Ruído.semente() -> Inteiro
```

- `Cor.rgba`/`Cor.rgb` prendem cada canal a 0–255 (clamp
  documentado); `rgb` usa alfa 255. Campos `vermelho`, `verde`,
  `azul` e `alfa` são legíveis como `Inteiro`. Alfa é reto, não
  pré-multiplicado. `de_hexadecimal` aceita `#RRGGBB` e `#RRGGBBAA`
  com dígitos maiúsculos ou minúsculos; o resto é
  `Erro(ErroDeAnálise.FormatoInválido(texto))`.
  `para_hexadecimal` devolve sempre `#RRGGBBAA` em maiúsculas.
- `sobre(fundo)` compõe a cor sobre o fundo pela fórmula alfa
  usual; alfa resultante zero devolve transparente `(0, 0, 0, 0)`.
  `com_alfa` prende o alfa a 0–255. `interpolar` prende `parte` a
  `[0, 1]` (não-número vira 0) e interpola canais e alfa em
  flutuante — diferente de `Flutuante.interpolar`, que extrapola,
  porque cor fora do intervalo não existe.
- `Parada.de` tem campos legíveis `posição` e `cor`.
  `Gradiente.linear`/`radial` são o gradiente de duas cores;
  `de_paradas` é o linear de paradas múltiplas. Posição é presa a
  `[0, 1]` (não-número vira 0) com ordenação estável; antes da
  primeira e depois da última vale a cor da extremidade, lista
  vazia devolve transparente e uma parada só devolve sempre ela.
  Posição duplicada: no ponto exato vence a última parada declarada
  naquela posição. Radial usa a mesma `cor_em`: quem desenha
  fornece `parte = distância / raio`. Preenchimento de imagem por
  gradiente não existe nesta fatia — gradiente é valor de cor, e a
  tela pinta cor; quem quer fundo em gradiente pinta ponto a ponto
  com `cor_em` ou monta `Grade<Cor>` e usa `Imagem.de_grade`.
- `Ponto` e `Vetor` são tipos distintos: posição não é
  deslocamento. `Ponto.somar` recebe `Vetor`, `diferença` devolve
  `Vetor`, `distância` é hipotenusa e `interpolar` extrapola como
  `Flutuante.interpolar`. `Vetor.comprimento` é o nome canônico da
  norma; `normalizar` de vetor zero devolve o zero, documentado, e
  norma não-finita devolve vetor de não-números. `ângulo` é
  `arco_tangente2(y, x)` em radianos.
- `Transformação` é afim `x' = a·x + b·y + e`,
  `y' = c·x + d·y + f`. `a.compor(b)` aplica `b` primeiro e depois
  `a`. `aplicar_vetor` ignora a translação. `inverter` devolve
  `Nenhum` se o determinante é zero ou não-finito.
- `Imagem.criar` com dimensão menor ou igual a zero em qualquer
  eixo normaliza para imagem vazia 0×0, como `Grade`; largura vezes
  altura além de 64 bits é estouro definido como o de `Grade`.
  Desenhar devolve `Imagem` nova e copia os pontos uma vez por
  chamada, pintando só a caixa envolvente da forma (montador em
  lote interno) — nunca `Grade.definir` ponto a ponto, que copiaria
  a grade inteira a cada ponto. Ordem de pintura é a ordem das
  chamadas e forma compõe alfa sobre o que já está pintado;
  `preencher` também compõe, não substitui quando o alfa é menor
  que 255. Fora da tela é recorte silencioso, não erro. Parâmetro
  de forma não-finito, raio/espessura/largura/altura inválidos e
  polígono com menos de três pontos são desenho sem efeito,
  documentado.
- Formas: `ponto` é o pixel inteiro; `linha` é cápsula de pontas
  redondas (distância ao segmento até metade da espessura);
  `retângulo` é preenchido e `retângulo_contorno` é a moldura de
  espessura para dentro; `círculo`/`círculo_contorno` idem;
  `elipse` gira pelos eixos; `triângulo` e `polígono` são
  preenchidos pela regra par-ímpar.
- Antisserrilhamento é por cobertura em superamostragem fixa 4×4:
  centros de subamostra em `(i + 0,5) / 4`, cobertura é a contagem
  sobre 16, alfa efetivo é o alfa da cor vezes a cobertura e a
  composição é sobre o pixel existente. Custo é 16 testes de
  predicado por pixel da caixa envolvente, igual nos motores, e o
  pixel é o mesmo nos dois porque o predicado é conta direta. A
  única dependência de libm é seno/cosseno da elipse girada (e de
  `girar`): subamostra exatamente sobre a borda pode diferir no
  último bit entre motores, tolerância declarada como a de
  transcendente da seção 11; teste dourado evita esse caso.
- `para_png` devolve PNG de 8 bits RGBA (tipo de cor 6), filtro
  nenhum por linha, pedaços IHDR/IDAT/IEND com CRC32 por pedaço e
  IDAT em zlib nível 6, para escrever com
  `EscritaDeArquivos.escrever_octetos`. Imagem vazia devolve
  `Octetos` vazio, que não é PNG válido. O byte do PNG pode diferir
  entre motores pela implementação da zlib; o pixel decodificado é
  idêntico, e é o pixel que a conformidade compara.
- `Ruído.com_semente` cria ruído de valor 2D determinístico:
  `valor2d` devolve `Flutuante` em `[-1, 1]`, grade inteira com
  hash determinístico da célula misturando a semente e interpolação
  por passo suave — só conta inteira e flutuante direta, sem
  transcendente, mesmo valor nos motores. Coordenada não-finita ou
  de magnitude maior ou igual a 2⁶² devolve `0.0f`. `fbm` soma
  oitavas com amplitude `0,5^k` e frequência `2^k`, normalizado;
  `oitavas` menor ou igual a zero devolve `0.0f` e o máximo efetivo
  é 16. Nome `oitavas` e `hexadecimal`/`descomprimir` foram
  conferidos no dicionário da casa e ele é incompleto nesses
  termos correntes; ficam como estão, registrados aqui.

### 7.9 Potência e realismo

Fatia 16 (aprovada por Caio em 31/12/2026, auditoria em
`AUDITORIA-REALISMO.md`): luz, material, mistura elaborada,
profundidade e acabamento viram núcleo nos dois motores e nos
dois perfis, com o mesmo pixel. Canal continua `Inteiro` 0–255
e arredondamento meio-para-cima; parâmetro não-finito de força
vira o padrão documentado de cada operação, nunca contamina a
tela com não-número.

```apr
função Mistura.normal() -> Mistura
função Mistura.multiplicar() -> Mistura
função Mistura.tela() -> Mistura
função Mistura.sobrepor() -> Mistura
função Mistura.luz_suave() -> Mistura
função Mistura.adicionar() -> Mistura
função Mistura.escurecer() -> Mistura
função Mistura.clarear() -> Mistura
função Mistura.diferença() -> Mistura
função Mistura.nome() -> Texto
função Luz.direcional(direção: Vetor, cor: Cor, intensidade: Flutuante) -> Luz
função Material.de(cor_base: Cor, rugosidade: Flutuante, metalicidade: Flutuante, relevo: Flutuante, iridescência: Flutuante) -> Material
função Cor.misturar(fundo: Cor, modo: Mistura, força: Flutuante) -> Cor
função Cor.luminância() -> Flutuante
função Cor.iridescente(parte: Flutuante, força: Flutuante) -> Cor
função Cor.sombrear(normal: Vetor, vista: Vetor, luz: Luz, material: Material) -> Cor
função Cor.para_linear() -> Cor
função Cor.de_linear() -> Cor
função Vetor.refletir(normal: Vetor) -> Vetor
função Vetor.perpendicular() -> Vetor
função Vetor.produto_cruzado(outro: Vetor) -> Flutuante
função Ruído.gradiente(x: Flutuante, y: Flutuante, escala: Flutuante) -> Vetor
função Ruído.crista(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante
função Ruído.turbulência(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante
função Ruído.fbm_torcido(x: Flutuante, y: Flutuante, oitavas: Inteiro, torção: Flutuante) -> Flutuante
função Imagem.montador() -> MontadorDeImagem
função Imagem.misturar(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Imagem
função Imagem.desfocar(raio: Flutuante) -> Imagem
função Imagem.brilho(raio: Flutuante, força: Flutuante) -> Imagem
função Imagem.mapear_tom(exposição: Flutuante, contraste: Flutuante, saturação: Flutuante) -> Imagem
função Imagem.vinheta(força: Flutuante, suavidade: Flutuante) -> Imagem
função Imagem.reduzir(fator: Inteiro) -> Imagem
função Imagem.textura_ruído(ruído: Ruído, escala: Flutuante, cor1: Cor, cor2: Cor, força: Flutuante, modo: Mistura) -> Imagem
função Imagem.iluminar_relevo(ruído: Ruído, escala: Flutuante, força: Flutuante, luz: Luz) -> Imagem
função Imagem.névoa(cor: Cor, força: Flutuante, base: Flutuante) -> Imagem
função MontadorDeImagem.largura() -> Inteiro
função MontadorDeImagem.altura() -> Inteiro
função MontadorDeImagem.preencher(cor: Cor) -> Unidade
função MontadorDeImagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Unidade
função MontadorDeImagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Unidade
função MontadorDeImagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Unidade
função MontadorDeImagem.camada(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Unidade
função MontadorDeImagem.congelar() -> Imagem
```

- `Mistura` é modo fechado por construtor, nunca texto solto:
  modo errado não compila. `normal` é a composição alfa de
  `sobre`; os demais aplicam a fórmula clássica por canal
  (multiplicar, tela, sobrepor, luz suave, adicionar com teto,
  escurecer, clarear, diferença) com alfa efetivo da frente
  vezes `força` presa a `[0, 1]`. `nome()` devolve o nome
  canônico do modo.
- `Luz.direcional`: `direção` aponta da superfície **para** a
  luz; campos `direção`, `cor` e `intensidade` legíveis.
  Intensidade negativa ou não-finita vira 0. `Material.de`
  prende rugosidade, metalicidade, relevo e iridescência a
  `[0, 1]`; campos legíveis com os mesmos nomes.
- `Cor.sombrear(normal, vista, luz, material)`: normal e vista
  são `Vetor` 2D com `z` implícito `raiz(1 − x² − y²)` (vetor
  de comprimento maior que 1 normaliza no plano, `z = 0`).
  Modelo: ambiente fixo 0,08, difusa de Lambert, especular de
  Blinn-Phong com expoente pela rugosidade, Fresnel à quinta
  potência, tinta especular pela metalicidade e iridescência
  por paleta cíclica pesada pelo Fresnel. A cor receptora é o
  albedo; `material.cor_base` tinge o especular. Alfa é o da
  cor receptora.
- `Cor.luminância` é Rec. 709 sobre canal normalizado.
  `iridescente(parte, força)` mistura a cor com a paleta
  cíclica `0,5 + 0,5·cos(τ·(parte + fase))` por canal.
  `para_linear`/`de_linear` são gama 2,2 e inversa, canal a
  canal, alfa intacto.
- `MontadorDeImagem` é a exceção mutável local declarada, o
  montador que congela exposto: `imagem.montador()` copia uma
  vez; desenhar pinta no lugar e devolve `Unidade` (comando,
  não atribuição); referência copiada compartilha o mesmo
  monte e vê o desenho; `congelar()` copia uma vez e entrega
  `Imagem` imutável, e o montador segue utilizável. Formas têm
  a mesma semântica e cobertura 4×4 de `Imagem`. `camada`
  mistura imagem inteira no lugar, recortada à interseção.
- `Imagem.misturar` mistura camada inteira com modo e
  opacidade, recortada à interseção das dimensões; fora da
  interseção vale a base. `desfocar(raio)` é caixa separável
  de duas passagens com somas prefixadas pré-multiplicadas e
  borda presa; raio arredonda meio-para-cima e prende a
  `[0, 64]`. `brilho` soma a cópia desfocada pesada pela
  própria luminância (glow). `mapear_tom` aplica saturação em
  torno da luminância, exposição fílmica `1 − exp(−v·exposição)`
  e contraste em torno de 0,5. `vinheta` escurece por distância
  normalizada ao centro com passo suave. `reduzir(fator)` é
  média de caixa pré-multiplicada (supersampling ao desenhar
  grande e reduzir), fator preso a `[1, 16]`, dimensão de saída
  é teto da divisão. `textura_ruído` mistura textura de
  `fbm_torcido` entre duas cores pelo modo dado.
  `iluminar_relevo` deriva normal do gradiente do ruído e
  sombreia cada ponto com a luz dada (relevo/bump).
  `névoa(cor, força, base)` aplica véu com alfa em passo suave
  da fração `base` da altura até o chão — combinada com
  `desfocar` antes, é profundidade; sozinha é véu, e a
  especificação não finge desfoque onde não há.
- `Ruído.gradiente` é diferença finita central com passo 0,01
  vezes `escala`; `crista` é `(1 − |fbm|)·2 − 1`,
  `turbulência` é `|fbm|·2 − 1`, `fbm_torcido` torce o domínio
  por outro fbm deslocado (constantes fixas 5,2/1,3 e 8,3/2,8).
  Tudo determinístico entre motores como `valor2d`.
- Fora desta fatia, nomeado: fonte/texto na imagem, Bézier,
  filtro convolucional geral, animação, JPEG, HDR de 16
  bits e luz global (o 3D chegou depois, no construtor nosso
  da seção 7.11). Cena que precisa disso declara a falta,
  não contorna em silêncio.


### 7.10 A intérprete — negociar produto estrangeiro

Fatia 17 (aprovada por Caio em 31/12/2026, auditoria em
`AUDITORIA-INTERPRETE.md`): não é tradutor de palavra, é
intérprete que conhece a língua estrangeira e a Aprumo — e
negocia um produto que a língua estrangeira já vende pronto,
trazendo para o nosso país em vez de gastar tempo fazendo o
nosso. A construção estrangeira entra pelo **sentido**:
exceção/estado de erro vira `Resultado`, nulo vira `Nenhum`,
mutação estrangeira vira versão nova, recurso estrangeiro só
entra por capacidade declarada. Quem usa escreve uma
intérprete legível em Aprumo por cliente estrangeiro (módulo
que declara assinaturas, traduz o sentido e expõe API em
português); o resto do programa nunca vê nome estrangeiro.

```apr
função Estrangeiras.abrir(nome: Texto) -> Resultado<BibliotecaEstrangeira, ErroEstrangeiro>
função Estrangeiras.restritas_a(nomes: Lista<Texto>) -> Estrangeiras
função Estrangeiras.falsas(nomes: Lista<Texto>) -> Estrangeiras
função BibliotecaEstrangeira.declarar(nome: Texto, assinatura: Texto) -> Resultado<FunçãoEstrangeira, ErroEstrangeiro>
função BibliotecaEstrangeira.fechar() -> Unidade
função BibliotecaEstrangeira.nome() -> Texto
função BibliotecaEstrangeira.está_aberta() -> Lógico
função FunçãoEstrangeira.chamar(argumentos: Lista<ValorEstrangeiro>) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>
função FunçãoEstrangeira.nome() -> Texto
função FunçãoEstrangeira.assinatura() -> Texto
função ValorEstrangeiro.de_inteiro(valor: Inteiro) -> ValorEstrangeiro
função ValorEstrangeiro.de_flutuante(valor: Flutuante) -> ValorEstrangeiro
função ValorEstrangeiro.de_texto(valor: Texto) -> ValorEstrangeiro
função ValorEstrangeiro.de_octetos(valor: Octetos) -> ValorEstrangeiro
função ValorEstrangeiro.nulo() -> ValorEstrangeiro
função ValorEstrangeiro.unidade() -> ValorEstrangeiro
função ValorEstrangeiro.célula() -> ValorEstrangeiro
função ValorEstrangeiro.memória(quantidade: Inteiro) -> ValorEstrangeiro
função ValorEstrangeiro.como_inteiro() -> Opcional<Inteiro>
função ValorEstrangeiro.como_flutuante() -> Opcional<Flutuante>
função ValorEstrangeiro.como_texto() -> Opcional<Texto>
função ValorEstrangeiro.como_octetos() -> Opcional<Octetos>
função ValorEstrangeiro.como_ponteiro() -> Opcional<ValorEstrangeiro>
função ValorEstrangeiro.é_nulo() -> Lógico
função ValorEstrangeiro.é_ponteiro() -> Lógico
função ValorEstrangeiro.selo() -> Inteiro
função ValorEstrangeiro.ler_inteiro(deslocamento: Inteiro, tamanho: Inteiro) -> Resultado<Inteiro, ErroEstrangeiro>
função ValorEstrangeiro.ler_flutuante(deslocamento: Inteiro) -> Resultado<Flutuante, ErroEstrangeiro>
função ValorEstrangeiro.ler_texto(deslocamento: Inteiro) -> Resultado<Texto, ErroEstrangeiro>
função ValorEstrangeiro.ler_octetos(deslocamento: Inteiro, quantidade: Inteiro) -> Resultado<Octetos, ErroEstrangeiro>
função ValorEstrangeiro.escrever_inteiro(deslocamento: Inteiro, tamanho: Inteiro, valor: Inteiro) -> Resultado<Unidade, ErroEstrangeiro>
função ValorEstrangeiro.escrever_octetos(deslocamento: Inteiro, valor: Octetos) -> Resultado<Unidade, ErroEstrangeiro>
função ValorEstrangeiro.avançar(deslocamento: Inteiro) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>
função ValorEstrangeiro.conteúdo() -> Resultado<ValorEstrangeiro, ErroEstrangeiro>
```

`ErroEstrangeiro` é variantes com detalhe `Texto` em todas:
`BibliotecaNãoEncontrada`, `SímboloNãoEncontrado`,
`AssinaturaInválida`, `ArgumentoInválido`, `BilheteVencido`,
`ForaDoAlcance`, `FalhaEstrangeira`.

- **A porta é a capacidade.** Só `Estrangeiras` abre biblioteca,
  e só pelo nome simples do sistema (sem barra; nome com versão
  como `GraphicsMagickWand-Q16.so.2` é nome exato válido).
  `restritas_a` estreita aos nomes exatos e compõe interseção;
  abrir fora é `ForaDoAlcance`. O manifesto de `principal`
  mostra `Estrangeiras` — negociação nenhuma é escondida.
  `Estrangeiras.falsas(nomes)` só em `teste`: abre os nomes
  declarados, mas declarar símbolo devolve
  `SímboloNãoEncontrado` (falsa prova porta e recusa, não simula
  comportamento estrangeiro).
- **Assinatura declarada em português**, como texto:
  `"inteiro32(ponteiro,texto,inteiro,ponteiro)"`. Tipos:
  `unidade` (só retorno), `inteiro` (64 bits), `inteiro32`,
  `flutuante` (64 bits), `texto`, `octetos`, `ponteiro`; até 8
  parâmetros; retorno `octetos` é recusado (ponteiro sem
  quantidade não traduz — declare `ponteiro` e leia com
  `ler_octetos`). Assinatura fora disso é `AssinaturaInválida`
  nomeando o esperado; símbolo ausente é
  `SímboloNãoEncontrado`.
- **Argumento que não traduz não chama**: tipo trocado,
  quantidade errada, `inteiro32` fora do intervalo ou texto com
  nulo interno devolve `ArgumentoInválido` e o estrangeiro fica
  intocado. `texto` aceita texto ou `nulo()`; `octetos` aceita
  octetos/célula/memória/`nulo()` (octetos é cópia: mutação
  estrangeira sobre a cópia não volta); `ponteiro` aceita
  ponteiro/célula/memória/`nulo()`.
- **Mutação mora em célula/memória.** `célula()` é um lugar de
  8 octetos para parâmetro de saída; `memória(n)` é buffer de
  `n` octetos zerado. Referência copiada compartilha o mesmo
  buffer (como o montador): quem negocia lê depois com
  `conteúdo()`/`ler_*`/`como_octetos()` e a leitura devolve
  versão nova nossa, copiada — o estrangeiro nunca escreve
  dentro de valor Aprumo.
- **Nulo vira `Nenhum`.** Retorno `ponteiro` nulo volta como
  valor nulo; `como_ponteiro()` devolve `Nenhum` para ele (e
  `Algum` para ponteiro vivo), então o `caso` é cobrado pelo
  conferidor. Retorno `texto` nulo ou não-UTF-8 é
  `FalhaEstrangeira` orientando declarar `ponteiro` e tratar o
  nulo como `Nenhum` na intérprete.
- **Bilhete de posse.** Biblioteca aberta tem geração;
  `fechar()` sobe a geração e invalida função, ponteiro e
  célula/memória que negociaram com ela: uso depois é
  `BilheteVencido`, sem tocar a biblioteca fechada. Fechar não
  descarrega o código do processo (arrancar código com
  referência viva seria o corte errado); o bilhete é a
  semântica, igual nos dois motores e perfis.
- **Planta estrangeira declarada.** Ler/escrever com
  deslocamento é conhecer a planta da estrutura estrangeira
  (campo em tal deslocamento, tal tamanho 1/2/4/8 com sinal,
  ordem de octetos da máquina). A intérprete declara isso no
  código dela, com procedência (cabeçalho/versão/plataforma);
  deslocamento errado é erro da planta, não da ponte.
- **Fronteira insegura nomeada, sem eufemismo.** A assinatura é
  declaração da intérprete: o compilador não prova que ela
  casa com a biblioteca real. Assinatura mentida, deslocamento
  errado ou ponteiro inventado podem quebrar o processo —
  isso **não** vira `Resultado`. O `Resultado` cobre o que a
  ponte confere (porta, tradução, bilhete, nulo, estado); a
  verdade da planta é responsabilidade da intérprete, como a
  de quem negocia em língua estrangeira. Por isso `chamar` mora
  dentro do módulo embrulhador tipado, não espalhado pelo
  programa.
- **Produto negociado da prova** (`casa/imagem-v4.apr` +
  `casa/interprete-imagem-pronta.apr`): GraphicsMagick 1.3.46
  Q16 já instalado nesta máquina entrega realce adaptativo,
  nitidez, desfoque, relevo, pintura a óleo e carvão prontos;
  a Aprumo entrega o PNG dela, recebe os pontos crus, mistura
  de volta por decisão própria e escreve o PNG final. Cena,
  cor, ordem, força e acabamento continuam decisão nossa.
- Fora desta fatia, nomeado: callback estrangeiro, função
  variádica, estrutura por valor, C++ com nome mutilado ou
  exceção atravessando a fronteira, Python embutido/GIL, fios
  estrangeiros, inteiro sem sinal/`flutuante32`/tamanho de
  plataforma como tipos próprios, declaração de estrutura em
  português (antes do segundo cliente), escopo de limpeza
  automática de recurso estrangeiro e gerador de embrulho.
  Contorção de hoje: cliente `extern "C"` com assinatura
  declarada à mão na intérprete.

### 7.11 O construtor nosso — cena como dado

Fatia 18 (aprovada por Caio em 31/12/2026, auditoria em
`AUDITORIA-CONSTRUTOR.md`): não é alugar produto estrangeiro,
é traduzir o mecanismo de baixo da imagem realista para a
Aprumo — a árvore não é foto, são os dados que transformam
aquilo em árvore: geometria no espaço, superfície com
material e textura, luz, sombra projetada, rebote de reflexo
e câmera. Cena é valor imutável; `renderizar` é conta pura
sobre esse dado, determinística entre motores e perfis, sem
capacidade nova: quem escreve o PNG continua sendo a
capacidade de arquivos já declarada.

```apr
função Ponto3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Ponto3
função Ponto3.origem() -> Ponto3
função Ponto3.somar(vetor: Vetor3) -> Ponto3
função Ponto3.diferença(outro: Ponto3) -> Vetor3
função Ponto3.distância(outro: Ponto3) -> Flutuante
função Ponto3.interpolar(outro: Ponto3, parte: Flutuante) -> Ponto3
função Vetor3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Vetor3
função Vetor3.zero() -> Vetor3
função Vetor3.somar(outro: Vetor3) -> Vetor3
função Vetor3.subtrair(outro: Vetor3) -> Vetor3
função Vetor3.escalar(fator: Flutuante) -> Vetor3
função Vetor3.produto_escalar(outro: Vetor3) -> Flutuante
função Vetor3.produto_vetorial(outro: Vetor3) -> Vetor3
função Vetor3.comprimento() -> Flutuante
função Vetor3.normalizar() -> Vetor3
função Vetor3.refletir(normal: Vetor3) -> Vetor3
função Textura.lisa(cor: Cor) -> Textura
função Textura.xadrez(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura
função Textura.listras(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura
função Textura.ruído(ruído: Ruído, cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura
função Textura.pontos(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura
função Superfície.de(material: Material, textura: Textura) -> Superfície
função Forma.esfera(centro: Ponto3, raio: Flutuante, superfície: Superfície) -> Forma
função Forma.elipsoide(centro: Ponto3, raios: Vetor3, superfície: Superfície) -> Forma
função Forma.caixa(centro: Ponto3, meias: Vetor3, superfície: Superfície) -> Forma
função Forma.plano(ponto: Ponto3, normal: Vetor3, superfície: Superfície) -> Forma
função Forma.cilindro(base: Ponto3, eixo: Vetor3, raio: Flutuante, altura: Flutuante, superfície: Superfície) -> Forma
função Forma.triângulo(a: Ponto3, b: Ponto3, c: Ponto3, superfície: Superfície) -> Forma
função Luz3.pontual(posição: Ponto3, cor: Cor, intensidade: Flutuante) -> Luz3
função Luz3.direcional(direção: Vetor3, cor: Cor, intensidade: Flutuante) -> Luz3
função Luz3.ambiente(cor: Cor, intensidade: Flutuante) -> Luz3
função Câmera.de(posição: Ponto3, olhar_para: Ponto3, cima: Vetor3, campo_visão: Flutuante) -> Câmera
função Cena.de(fundo: Cor) -> Cena
função Cena.com_forma(forma: Forma) -> Cena
função Cena.com_luz(luz: Luz3) -> Cena
função Cena.quantidade_formas() -> Inteiro
função Cena.quantidade_luzes() -> Inteiro
função Cena.renderizar(câmera: Câmera, largura: Inteiro, altura: Inteiro, amostras: Inteiro) -> Imagem
```

- **Coordenadas da mão direita**: `x` para a direita, `y`
  para cima, `z` para fora da tela (câmera em `z` positivo
  olhando para a origem vê a cena). `Ponto3` e `Vetor3` têm
  campos legíveis `x`, `y`, `z`; ponto menos ponto é vetor,
  ponto mais vetor é ponto, e não há soma de pontos.
  `normalizar` de vetor zero devolve o vetor zero (não inventa
  direção); `refletir` normaliza a normal recebida.
- **Forma é sólido fechado por construtor**: esfera,
  elipsoide, caixa alinhada aos eixos, plano infinito,
  cilindro finito com tampas e triângulo. Forma inválida
  (raio, meia-medida ou altura não-positiva ou não-finita,
  eixo/normal zero, triângulo degenerado) simplesmente nunca
  é acertada pelo raio — não quebra a renderização nem vira
  erro de execução.
- **Superfície = material + textura.** A cor final da
  superfície (albedo) é a cor da textura multiplicada canal a
  canal pela `cor_base` do material: textura colorida como
  declarada pede `cor_base` branca; `cor_base` colorida tinge
  a textura. Textura é procedural e fechada por construtor —
  `lisa`, `xadrez`, `listras`, `ruído` (o `Ruído` com semente
  da seção 7.8) e `pontos` — avaliada na coordenada local da
  forma (normal na esfera, ponto menos centro na caixa e no
  plano, altura no cilindro, baricêntrica no triângulo);
  `escala` não-positiva ou não-finita vira 1. O `relevo` do
  material perturba a normal com o gradiente do ruído antes
  de sombrear: casca de laranja e casca de árvore nascem
  disso, sem textura externa.
- **Luz no espaço**: `pontual` atenua com
  `intensidade / (1 + 0,05·d²)`; `direcional` recebe a
  direção da superfície para a luz (mesma convenção da seção
  7.9) sem atenuação; `ambiente` soma sem direção. Intensidade
  negativa ou não-finita vira zero. Sombreamento é o mesmo
  modelo da seção 7.9 — difusa de Lambert, especular
  Blinn-Phong com expoente da rugosidade, Fresnel, tinta
  especular pela metalicidade e iridescência — sobre base
  ambiente fixa de 5% do albedo.
- **Sombra é raio**: de cada ponto acertado sai um raio para
  cada luz; forma no caminho apaga difusa, especular e
  iridescência daquela luz naquele ponto. É a sombra
  projetada da árvore no chão, calculada, não desenhada.
- **Rebote de reflexo**: o raio refletido é traçado de novo,
  até dois saltos, com peso de Fresnel, rugosidade e
  metalicidade (preso a 0,9) e tinta do material — metal e
  superfície lisa devolvem o entorno; superfície fosca quase
  não devolve.
- **Câmera e amostras**: `campo_visão` é o ângulo vertical
  em radianos, preso a [0,05; 2,8] (não-finito vira 0,9);
  frente é `olhar_para − posição` (zero vira −z), direita é
  frente × cima (zero vira +x). `amostras` é a grade
  determinística de subpixel por eixo, presa a [1, 4]: 2
  amostras são 4 raios por pixel, sempre nos mesmos lugares,
  sem sorteio — mesmo dado, mesmo pixel, nos dois motores e
  nos dois perfis. Dimensão inválida devolve imagem vazia;
  largura × altura além de 64 bits é o estouro definido da
  seção 7.8. Onde o raio não acerta forma, o pixel é o fundo
  da cena; alfa final é sempre 255.
- **Cena imutável**: `com_forma`/`com_luz` devolvem cena
  nova; a antiga continua válida e renderizável (versão
  antiga da árvore não some porque uma laranja entrou).
- Fora desta fatia, nomeado: malha importada e escultura,
  CSG (união/subtração de sólidos), subdivisão, textura por
  imagem externa e UV de malha, path tracing completo com
  amostragem de Monte Carlo, cáustica, dispersão,
  translucidez/subsurface, volume/névoa volumétrica,
  profundidade de campo física, borrão de movimento,
  animação e aceleração espacial (BVH) — cena com milhares de
  formas paga varredura linear por raio nesta fatia.


### 7.12 Malha e objeto reutilizável — dados das imagens

Fatia 19 (aprovada por Caio em 31/12/2026, análise em
`ANALISE-DADOS-IMAGENS-CAIO.md`): Caio mandou seis imagens dele
(celular em clínica/salão/barbearia, fichas de Maelia Varn e
Kai Mortis Magnus, pirata) e mandou traduzir o dado de
construção que faz o computador mostrar aquilo. Método honesto:
o modelo gerador sabe o que vira cada detalhe, mas esse saber
mora estatístico e latente nos pesos, não como código explícito
legível por detalhe; a tradução torna explícito como dado e
mecanismo o que nele é implícito. A análise apontou seis
camadas — geometria/malha, material físico, luz, câmera,
consistência e composição — e o foco de Caio foi cobrir todas
como mecanismo explícito, mesmo simples na primeira versão,
para começar a produzir pela Aprumo. A base é geometria de
verdade com consistência: malha como dado e objeto agrupado
transformável. Sem isso não há celular inclinado, cadeira,
rosto nem manto — só primitiva alinhada aos eixos imitando
volume.

```apr
função Forma.malha(vértices: Lista<Ponto3>, triângulos: Lista<Inteiro>, superfície: Superfície) -> Forma
função Forma.grupo(formas: Lista<Forma>) -> Forma
função Forma.transformada(posição: Ponto3, rotação: Vetor3, escala: Vetor3) -> Forma
```

- **Malha é dado declarado**: vértices no espaço e triângulos
  por índice de três em três, na ordem anti-horária vista de
  fora — é a ordem que aponta a normal para fora da superfície;
  ordem invertida sombreia como lado de dentro, sem correção
  silenciosa. A normal de cada vértice é calculada da própria
  malha na construção (média das normais de face ponderada pela
  área) e interpolada no triângulo: superfície curva sem
  facetar, sem normal declarada à mão. A coordenada local da
  textura é o ponto interpolado da malha. Triângulo com índice
  fora da lista, degenerado, ou resto de índices que não fecha
  três é ignorado — nunca quebra a renderização, como toda
  forma inválida.
- **Grupo é objeto reutilizável**: várias formas e malhas como
  um valor só, definido uma vez. A superfície acertada é a da
  folha de dentro do grupo, com sombra e rebote iguais aos de
  forma solta.
- **Transformada é instância consistente**: o mesmo objeto em
  outra posição, girado em radianos por eixo (x, depois y,
  depois z) e escalado por eixo, sem redefinir o objeto — o
  mesmo aparelho, personagem ou lanterna aparece igual em
  várias posições e cenas. Escala zero ou não-finita, rotação
  ou posição não-finita nunca é acertada pelo raio. A normal
  acompanha a transformação (dividida pela escala e girada),
  então luz e sombra da instância são as do objeto posto ali,
  não as do objeto na origem.
- **Cobertura das camadas** (foco de Caio na mesma fatia:
  traduzir tudo daquela linguagem via código, primeira versão
  simples de cada camada em vez de aprofundar uma só). Além da
  malha/grupo/transformada acima, a fatia 19 entrega:

```apr
função Material.físico(cor, rugosidade, metalicidade, relevo,
  iridescência, transmissão, subsuperfície, anisotropia) -> Material
função Material.vidro(cor) -> Material
função Material.pele(cor) -> Material
função Material.cabelo(cor) -> Material
função Material.tecido(cor) -> Material
função Material.metal_gasto(cor) -> Material
função Luz3.área(posição: Ponto3, cor: Cor, intensidade: Flutuante,
  raio: Flutuante) -> Luz3
função Câmera.fotográfica(posição, olhar_para, cima, campo,
  abertura, foco) -> Câmera
função Imagem.sobrepor(camada: Imagem, x: Inteiro, y: Inteiro,
  opacidade: Flutuante) -> Imagem
função Imagem.texto(texto: Texto, x: Inteiro, y: Inteiro,
  tamanho: Inteiro, cor: Cor) -> Imagem
```

  - **Material físico**: transmissão é vidro de verdade no
    traçador — o raio atravessa dobrando pela lei de Snell
    (índice 1,5), misturado pelo Fresnel e tingido pela cor
    base; reflexão total interna não atravessa. Subsuperfície
    é pele/laranja: a difusa abraça além do terminador e a luz
    de trás vaza pela borda. Anisotropia é cabelo/metal
    escovado: o brilho estica ao longo da tangente em vez de
    ponto redondo. As receitas nomeadas (`vidro`, `pele`,
    `cabelo`, `tecido`, `metal_gasto`) são valores declarados
    do material físico, legíveis nos campos `transmissão`,
    `subsuperfície` e `anisotropia`. Primeira versão simples:
    sem dispersão, cáustica, espessura nem espalhamento
    volumétrico.
  - **Luz de área**: janela com raio; a sombra é suave pela
    fração visível da esfera da luz amostrada em seis pontos
    determinísticos — penumbra de verdade, sem sorteio. Não é
    luz global completa: rebote difuso continua fora.
  - **Câmera fotográfica**: abertura e distância de foco; as
    amostras espalham no disco da lente (espiral determinística)
    e convergem no plano de foco — fora dele o ponto borra
    como foto, profundidade de campo de verdade. Abertura ou
    foco zero é a câmera de furo da fatia 18; com uma amostra
    só não há lente para espalhar.
  - **Composição**: `sobrepor` põe camada com deslocamento e
    opacidade sobre o render (quadro de detalhe da ficha);
    `texto` escreve com fonte 5×7 embutida como dado da
    linguagem, tamanho inteiro de 1 a 16, acento caindo para a
    letra base nesta primeira versão. Interface em perspectiva
    sobre malha (UV) continua fora nomeada — composição é 2D
    sobre o quadro, não tela colada no aparelho.
- Fora desta fatia, nomeado a partir da análise das imagens:
  subdivisão e escultura, malha importada de arquivo, UV e
  textura por imagem externa, rebote difuso completo (luz
  global), pose articulada/esqueleto, fonte vetorial com
  acento desenhado e interface em perspectiva como dado. Cada
  um é camada seguinte da mesma análise, não contorno desta.

### 7.13 Vídeo nosso — tempo, quadros e GIF

Fatia 20 (aprovada por Caio em 31/12/2026, auditoria em
`AUDITORIA-VIDEO.md`): cena como dado se movendo no tempo,
quadros renderizados pelo nosso construtor e montados em
vídeo pela nossa língua, sem gerador externo nem produto
estrangeiro executando. Um quadro é função do tempo escrita
pelo programa — posição, rotação, escala, luz e câmera
calculados de `t`, com `parte.suavizar()` (suavização cúbica
presa em 0–1; não-número devolve não-número) para entrada e
saída sem tranco.

```apr
função Vídeo.de(quadros: Lista<Imagem>, quadros_por_segundo: Inteiro) -> Vídeo
função Vídeo.quantidade_quadros() -> Inteiro
função Vídeo.largura() -> Inteiro
função Vídeo.altura() -> Inteiro
função Vídeo.duração() -> Flutuante
função Vídeo.quadro(índice: Inteiro) -> Opcional<Imagem>
função Vídeo.para_gif() -> Octetos
função Vídeo.montador(fundo: Imagem, quadros_por_segundo: Inteiro) -> MontadorDeVídeo
função MontadorDeVídeo.acrescentar(camada: Imagem) -> Unidade
função MontadorDeVídeo.acrescentar_quadro(quadro: Imagem) -> Unidade
função MontadorDeVídeo.quantidade_quadros() -> Inteiro
função MontadorDeVídeo.largura() -> Inteiro
função MontadorDeVídeo.altura() -> Inteiro
função MontadorDeVídeo.congelar() -> Vídeo
função Vídeo.renderizar(quantidade: Inteiro, quadros_por_segundo: Inteiro,
    quadro: (Inteiro) -> Imagem) -> Vídeo
função Flutuante.suavizar() -> Flutuante  // método do valor: parte.suavizar()
```

- **Vídeo é valor**: quadros + ritmo como dado, ritmo preso em
  1–60 quadros por segundo, dimensões do primeiro quadro,
  duração em segundos, igualdade e selo como todo valor.
  Vídeo vazio tem largura/altura 0 e codifica um quadro preto
  de 1×1 — nunca quebra. Quadro de tamanho diferente do
  primeiro é recortado ou completado de preto na codificação.
- **GIF89a nosso**: `para_gif()` codifica na própria língua,
  laço infinito, atraso pelo ritmo, paleta adaptativa de 255
  cores por corte mediano determinístico sobre amostra dos
  quadros (fatia 21, seção 7.14; antes era cubo fixo 3-3-2),
  com o índice 255 reservado ao transparente, pontilhamento
  de Floyd–Steinberg determinístico e compressão LZW
  própria — byte a byte o mesmo nos dois motores e perfis.
  Alfa é ignorado (quadro é opaco na codificação).
  **Diferença entre quadros**: o primeiro quadro vai inteiro
  e sem transparente; cada seguinte é recortado na caixa
  envolvente do que mudou em relação ao quadro anterior já
  quantizado, com o ponto igual dentro da caixa marcado
  transparente (índice 255) e disposal 1 (mantém o anterior)
  para compor sobre ele — fundo parado não se repete quadro
  a quadro. Quadro idêntico ao anterior vira um ponto
  transparente de 1×1, só para guardar o atraso dele.
  **Vídeo rápido (fatia vídeo-rápido, hipótese de Caio):**
  princípio do `MontadorDeImagem`/`congelar()` aplicado ao
  vídeo. `Vídeo.montador(fundo, ritmo)` congela o fundo;
  `acrescentar(camada)` compõe a camada móvel sobre ele e
  `acrescentar_quadro(quadro)` recebe o quadro pronto — nos
  dois, só a diferença contra o quadro anterior fica
  guardada (recorte do que mudou), e `congelar()` entrega o
  `Vídeo`. O próprio `Vídeo` guarda partes (primeiro quadro
  inteiro, seguintes como recorte), nunca a lista de quadros
  inteiros acumulando memória por quadro; `quadro(i)`
  reconstrói até `i` e a codificação gera um quadro por vez,
  com cache de cor com teto e erro de pontilhamento em duas
  linhas. `Vídeo.renderizar(quantidade, ritmo, quadro)`
  declara o quadro como função pura do índice: o hospedeiro
  pode renderizar em paralelo nos núcleos da CPU e guarda
  só a diferença, em ordem — resultado e GIF idênticos aos
  do caminho sequencial; função de quadro com efeito ou
  estado compartilhado é erro do programa, porque a ordem
  de chamada não é prometida. Pouco quadro ou máquina sem
  paralelismo cai no sequencial, sem mudar resultado.
- Fora desta fatia, nomeado na auditoria: MP4/WebM e codec
  moderno, som, legenda sincronizada, borrão de movimento
  (contorno honesto: subquadros misturados), quadros-chave e
  curvas editáveis, pose articulada, render em GPU.
  GIF tem cor limitada a 256 e arquivo maior que MP4 — é o
  formato aberto tocável que a casa codifica sem depender de
  produto estrangeiro.


### 7.14 Tipografia vetorial e movimento

Fatia 21: o essencial para vídeo e interface que a fonte 5×7
não entregava — texto com curva e acento de verdade, cartão
com sombra, gradiente, curvas de entrada/saída, transição
cruzada e GIF sem destruir a cor. Mesmo pixel e mesmo byte
nos dois motores e nos dois perfis; a prova é
`conformidade/compila/tipografia.apr`.

```apr
função Imagem.texto_vetorial(texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, peso: Flutuante, espaçamento: Flutuante, cor: Cor) -> Imagem
função Imagem.largura_texto_vetorial(texto: Texto, tamanho: Flutuante, espaçamento: Flutuante) -> Flutuante
função MontadorDeImagem.texto_vetorial(texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, peso: Flutuante, espaçamento: Flutuante, cor: Cor) -> Unidade
função Flutuante.suavizar_entrada() -> Flutuante
função Flutuante.suavizar_saída() -> Flutuante
função Flutuante.suavizar_entrada_saída() -> Flutuante
função Imagem.gradiente_vertical(cor_cima: Cor, cor_baixo: Cor) -> Imagem
função Imagem.gradiente_retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor_cima: Cor, cor_baixo: Cor) -> Imagem
função Imagem.retângulo_arredondado(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor) -> Imagem
função Imagem.cartão(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor, sombra: Cor) -> Imagem
função Imagem.transicionar(outra: Imagem, parte: Flutuante) -> Imagem
função MontadorDeImagem.gradiente_vertical(cor_cima: Cor, cor_baixo: Cor) -> Unidade
função MontadorDeImagem.gradiente_retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor_cima: Cor, cor_baixo: Cor) -> Unidade
função MontadorDeImagem.retângulo_arredondado(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor) -> Unidade
função MontadorDeImagem.cartão(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor, sombra: Cor) -> Unidade
função MontadorDeImagem.transicionar(outra: Imagem, parte: Flutuante) -> Unidade
```

- **Fonte vetorial como dado da linguagem**: glifos de traço
  (curvas aproximadas por segmentos na própria tabela, a
  mesma byte a byte nos dois motores), caixa alta e baixa,
  dígitos tabulares, pontuação comum e acento pt-BR
  desenhado — `á à â ã é ê í ó ô õ ú ç` e maiúsculas, com
  `i`/`j` acentuados sem ponto e cedilha sob a letra; nada
  cai para a letra base. Caractere fora da fonte desenha
  caixa vazia visível, nunca some. `texto` 5×7 da fatia 19
  continua existindo para ficha miúda; título e interface
  usam `texto_vetorial`.
- **Medida**: `(x, y)` é o topo da caixa alta na origem do
  primeiro glifo; `tamanho` é a altura da caixa alta em
  pontos (linha de base em `y + tamanho`, descendente e
  acento passam da caixa); `peso` é a espessura do traço
  como fração do tamanho, preso a `[0,02, 0,40]` — 0,13 é o
  normal, 0,20 o pesado; `espaçamento` é o acréscimo entre
  glifos em pontos (pode ser negativo). Antisserrilhamento
  por cobertura suave: distância do centro do ponto ao
  segmento contra o raio do traço, união pelo máximo, junta
  e ponta redondas. Parâmetro não-finito ou `tamanho`
  menor ou igual a zero não pinta. `largura_texto_vetorial`
  é método do tipo `Imagem` — medir não precisa de imagem
  nenhuma — e devolve a largura total com o espaçamento,
  para centrar antes de desenhar; texto vazio ou medida
  inválida devolve `0.0f`.
- **Curvas de movimento**: `suavizar_entrada` é `parte³`
  (começa devagar), `suavizar_saída` é `1 − (1 − parte)³`
  (termina devagar) e `suavizar_entrada_saída` é a cúbica
  dos dois lados (`4·parte³` até o meio, espelhada depois),
  ao lado do `suavizar` da fatia 20. Todas presas a
  `[0, 1]`; não-número devolve não-número.
- **Gradiente**: `gradiente_vertical` preenche a imagem
  inteira de cima para baixo compondo sobre o que já está
  (cor opaca substitui); `gradiente_retângulo` faz o mesmo
  num retângulo com borda antisserrilhada. A cor de cada
  linha é `interpolar` entre as duas pontas.
- **Cartão**: `retângulo_arredondado` é a forma pela
  distância com sinal, raio preso à metade do menor lado;
  `cartão` pinta antes a sombra — o mesmo arredondado
  deslocado para baixo de `max(2, 0,4·raio)`, com queda
  suave da cobertura pela distância (passo suave sobre
  `max(3, 0,6·raio)`, sem convolução) — e depois o corpo.
  O alfa da cor da sombra manda: sombra transparente é
  cartão sem sombra.
- **Transição**: `transicionar(outra, parte)` é mistura
  cruzada ponto a ponto, parte presa a `[0, 1]`; 0 é esta
  imagem, 1 é a outra, e fora da outra vale transparente,
  então quadro menor desvanece na borda. Combinada com as
  curvas acima, é a entrada/saída de cena do vídeo.
- **GIF com paleta adaptativa**: `para_gif()` troca o cubo
  fixo 3-3-2 por paleta de 255 cores por corte mediano
  determinístico sobre amostra dos quadros — amostra de até
  65.536 pontos com passo fixo sobre a ordem
  quadro/linha/coluna (fora do quadro vale preto); caixa
  escolhida pela maior população, desempate pela maior
  amplitude e pelo menor índice; canal de maior amplitude,
  desempate vermelho/verde/azul; corte na mediana
  ponderada; cor da paleta é a média ponderada
  meio-para-cima, em conta inteira. O índice 255 da tabela
  é o transparente reservado, nunca escolhido como cor.
  Cada ponto vai para a cor mais próxima das 255 (empate
  pelo menor índice) com o erro do pontilhamento de
  Floyd–Steinberg somado antes; a diferença entre quadros
  (primeiro inteiro, seguintes recortados na caixa do que
  mudou contra o anterior já quantizado, igual transparente,
  disposal 1, idêntico vira 1×1 transparente) está na seção
  7.13. Mesma conta nos dois motores: mesmo byte.
- Fora desta fatia, nomeado: par de letras com ajuste fino
  (kerning), quebra de linha e alinhamento como dado, texto
  em caminho, borrão de movimento e codec moderno de vídeo.
  Fonte com contorno preenchido de verdade (TTF, peso pelo
  arquivo) é a seção 7.15. Cena que precisa do resto declara
  a falta, não contorna em silêncio.

### 7.15 Fonte tipográfica verdadeira (TTF)

Fatia 22: o mecanismo de fonte dos vídeos da Velkon traduzido
para a casa — Archivo TTF nos pesos 400/700/900 como dado,
contorno preenchido de verdade em vez da fonte de traço da
seção 7.14 (que continua existindo para título sem arquivo).
Parser nosso nos dois motores, sem produto estrangeiro
executando: `cmap` formato 4, `glyf` simples e composto,
`hmtx`, `head`/`hhea`/`maxp` e `loca` curto ou longo. Mesmo
pixel nos dois motores e nos dois perfis; a prova é
`conformidade/compila/fonte-ttf.apr`, com os três arquivos
Archivo reais como fixture (`conformidade/fontes/`, licença
OFL ao lado) e uma fonte sintética composta montada pelo
harness da suíte.

```apr
função Fonte.de(octetos: Octetos) -> Resultado<Fonte, ErroDeFonte>
função Fonte.largura(texto: Texto, tamanho: Flutuante) -> Flutuante
função Fonte.ascendente(tamanho: Flutuante) -> Flutuante
função Fonte.descendente(tamanho: Flutuante) -> Flutuante
função Fonte.altura_linha(tamanho: Flutuante) -> Flutuante
função Fonte.quantidade_glifos() -> Inteiro
função Fonte.unidades_por_em() -> Inteiro
função Fonte.selo() -> Inteiro
função Imagem.texto_fonte(fonte: Fonte, texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, cor: Cor) -> Imagem
função MontadorDeImagem.texto_fonte(fonte: Fonte, texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, cor: Cor) -> Unidade
```

- **Fonte é valor, arquivo é capacidade**: `Fonte.de` recebe
  `Octetos` já lidos — quem lê o `.ttf` do disco é
  `LeituraDeArquivos.ler_octetos`, nenhuma capacidade nova.
  Peso é o arquivo: Archivo 400, 700 e 900 são três valores
  `Fonte` distintos, sem parâmetro de peso. Igualdade e
  `selo()` são os dos octetos; `mostra` é
  `Fonte { quantidade_glifos: N, unidades_por_em: U }`.
- **Validação inteira na carga**: diretório de tabelas,
  tabelas obrigatórias (`head`, `hhea`, `maxp`, `hmtx`,
  `cmap`, `glyf`, `loca`), `cmap` formato 4 escolhido por
  preferência `(3,1)`, depois `(0,*)`, segmentos ordenados e
  vetor de glifos dentro da tabela, `loca` monotônico dentro
  do `glyf`, cada glifo simples decodificado (bandeiras,
  repetições e deltas dentro do glifo) e o grafo de compostos
  conferido (componente existente, sem ciclo, profundidade
  até 16, encaixe por ponto dentro dos pontos reais).
  Composto aceita deslocamento em palavras ou octetos com
  sinal, escala única, escala por eixo, matriz 2×2, encaixe
  por ponto e métrica emprestada (`USE_MY_METRICS` manda no
  avanço). Soma de verificação das tabelas não é conferida.
- **Erro nomeado, nunca quebra**: `ErroDeFonte` é variantes
  do núcleo com detalhe fixo em português, idêntico nos dois
  motores — `DadosInválidos(detalhe)` (cabeçalho curto,
  assinatura desconhecida, diretório cortado, etiqueta
  inválida, tabela repetida, tabela fora dos octetos),
  `FormatoNãoAceito(detalhe)` (contorno CFF `OTTO`, coleção
  `ttcf`, `cmap` sem formato 4), `TabelaAusente(nome)` e
  `TabelaInválida(nome)`, com o detalhe nomeando a tabela ou
  o defeito do `glyf` composto. Octeto corrompido em área não
  estrutural (instrução de hinting, nome, métrica vertical)
  não invalida a fonte: só o que o desenho usa é conferido.
- **Medida**: `(x, y)` é a origem da linha de base do
  primeiro glifo — diferente do `texto_vetorial`, cujo `y` é
  o topo da caixa alta; quem quer o topo subtrai
  `fonte.ascendente(tamanho)` ou posiciona pela base, como
  manda a tipografia. `tamanho` é o corpo (em) em pontos:
  escala é `tamanho / unidades_por_em`. `largura` soma os
  avanços de `hmtx` em unidades e multiplica pela escala —
  medir antes de desenhar, para centrar. `ascendente` é
  `hhea.ascender` em pontos, `descendente` é a profundidade
  abaixo da base como número positivo e `altura_linha` é
  ascendente + descendente + espaçamento de linha do `hhea`.
  Texto vazio ou `tamanho` não-finito ou menor ou igual a
  zero devolve `0.0f` nas medidas e não pinta no desenho;
  `x`/`y` não-finitos também não pintam.
- **Desenho**: contorno quadrático preenchido pela regra
  nonzero (buraco de `o`, `a`, `ç` é o próprio contorno, sem
  regra par-ímpar), curva achatada em 16 segmentos fixos,
  antisserrilhamento por superamostragem determinística
  4×4: cada subamostra da grade fixa decide dentro/fora pelo
  cruzamento da sublinha, a cobertura é a máscara de
  subamostras unida na cadeia inteira (glifo sobre glifo não
  compõe duas vezes) e compõe uma vez sobre o fundo com o
  alfa da cor. Recorte silencioso fora da imagem, como toda
  forma. Instrução de hinting é ignorada: sem ajuste à
  grade, o desenho é o contorno escalado, igual em qualquer
  tamanho — em corpo miúdo a fonte de traço ou a 5×7 podem
  ler melhor, e a escolha é de quem desenha.
- **Caractere sem glifo**: código fora do BMP ou sem mapa no
  `cmap` usa o glifo 0 (`.notdef`) da própria fonte, com o
  avanço dele — nunca cai para a letra base nem some da
  medida. Na Archivo o `.notdef` é vazio: avança e não pinta.
  Acento pré-composto (`á`, `ç`, `õ`) é glifo próprio do
  arquivo; não há composição nem modelagem de texto
  (shaping): sequência decomposta desenha cada código pelo
  seu glifo e avanço, ligadura e ordem de escrita complexa
  estão fora. `\n` não quebra linha: é código como outro.
- Fora desta fatia, nomeado: contorno CFF (`OTTO`/OpenType
  com curvas cúbicas), coleção `ttcf`, `cmap` formato 12
  (fora do BMP), fonte variável (eixo de peso no arquivo),
  cor em camadas (`COLR`/`SVG`), kerning e ajuste de par
  (`GPOS`/`kern` — o avanço é só o de `hmtx`), espaçamento
  entre letras como parâmetro, quebra de linha e
  alinhamento como dado, hinting e encaixe por ponto
  fantasma (índice de encaixe fora dos pontos reais é
  `TabelaInválida`). Cena que precisa disso declara a
  falta, não contorna em silêncio.

### 7.16 Página web nossa — estrutura, estilo e interação como dado

Página web nasce em Aprumo, em português, como valor imutável.
HTML, CSS e JavaScript são **saída gerada** (`para_html`,
`para_css`, `para_javascript`), nunca entrada solta: não há
construtor que aceite HTML cru nem JavaScript livre. Texto do
programa é escapado na geração (`<script>` escrito num parágrafo
vira texto, não código), destino perigoso de ligação/imagem
(`javascript:` e afins) vira `#`, declaração de estilo fora da
forma segura (propriedade fora de `[a-z][a-z0-9-]*`, valor com
`;{}<>`, `expression(` ou `javascript:`) é descartada, e
identificador/classe só carregam letra, dígito, hífen e
sublinhado. Escrever o arquivo continua sendo capacidade:
`EscritaDeArquivos.escrever_texto("pagina.html", pagina.para_html())`;
gerar é puro, sem capacidade.

```apr
função Página.de(título: Texto, descrição: Texto, corpo: Lista<Elemento>) -> Página
função Página.com_estilo(classe: Texto, estilo: Estilo) -> Página
função Página.com_estilo_dentro_de(classe_pai: Texto, classe_filha: Texto, estilo: Estilo) -> Página
função Página.com_interação(interação: Interação) -> Página
função Página.com_tema(fundo: Cor, texto: Cor, destaque: Cor) -> Página
função Página.avisos_de_classes() -> Lista<Texto>
função Página.para_html() -> Texto
função Página.para_css() -> Texto
função Página.para_javascript() -> Texto
função Página.título() -> Texto
função Página.quantidade_elementos() -> Inteiro
função Elemento.título(nível: Inteiro, texto: Texto) -> Elemento
função Elemento.parágrafo(texto: Texto) -> Elemento
função Elemento.ligação(texto: Texto, destino: Texto) -> Elemento
função Elemento.botão(texto: Texto, identificador: Texto) -> Elemento
função Elemento.botão_com_filhos(identificador: Texto, filhos: Lista<Elemento>) -> Elemento
função Elemento.ligação_com_filhos(destino: Texto, filhos: Lista<Elemento>) -> Elemento
função Elemento.imagem(alternativo: Texto, origem: Texto) -> Elemento
função Elemento.lista(itens: Lista<Texto>) -> Elemento
função Elemento.cartão(título: Texto, texto: Texto) -> Elemento
função Elemento.cabeçalho(filhos: Lista<Elemento>) -> Elemento
função Elemento.navegação(filhos: Lista<Elemento>) -> Elemento
função Elemento.conteúdo_principal(filhos: Lista<Elemento>) -> Elemento
função Elemento.seção(identificador: Texto, filhos: Lista<Elemento>) -> Elemento
função Elemento.rodapé(filhos: Lista<Elemento>) -> Elemento
função Elemento.formulário(identificador: Texto, filhos: Lista<Elemento>) -> Elemento
função Elemento.campo(identificador: Texto, rótulo: Texto, tipo: Texto) -> Elemento
função Elemento.área_de_texto(identificador: Texto, rótulo: Texto) -> Elemento
função Elemento.código(texto: Texto) -> Elemento
função Elemento.vídeo(rótulo: Texto, origem: Texto) -> Elemento
função Elemento.ícone_vetorial(rótulo: Texto, caminhos: Lista<Texto>) -> Elemento
função Elemento.com_classe(classe: Texto) -> Elemento
função Elemento.classes() -> Lista<Texto>
função Elemento.com_estilo(estilo: Estilo) -> Elemento
função Elemento.com_identificador(identificador: Texto) -> Elemento
função Elemento.para_html() -> Texto
função Elemento.quantidade_elementos() -> Inteiro
função Estilo.vazio() -> Estilo
função Estilo.ajuste_do_objeto(valor: Texto) -> Estilo
função Estilo.alinhamento_do_texto(valor: Texto) -> Estilo
função Estilo.alinhamento_vertical(valor: Texto) -> Estilo
função Estilo.alinhar_a_si(valor: Texto) -> Estilo
função Estilo.alinhar_itens(valor: Texto) -> Estilo
função Estilo.altura(valor: Texto) -> Estilo
função Estilo.altura_da_linha(valor: Texto) -> Estilo
função Estilo.altura_máxima(valor: Texto) -> Estilo
função Estilo.altura_mínima(valor: Texto) -> Estilo
função Estilo.animação(valor: Texto) -> Estilo
função Estilo.aspecto(valor: Texto) -> Estilo
função Estilo.base_flexível(valor: Texto) -> Estilo
função Estilo.borda(valor: Texto) -> Estilo
função Estilo.borda_direita(valor: Texto) -> Estilo
função Estilo.borda_esquerda(valor: Texto) -> Estilo
função Estilo.borda_inferior(valor: Texto) -> Estilo
função Estilo.borda_superior(valor: Texto) -> Estilo
função Estilo.camada(valor: Texto) -> Estilo
função Estilo.colunas_da_grade(valor: Texto) -> Estilo
função Estilo.contorno(valor: Texto) -> Estilo
função Estilo.conteúdo(valor: Texto) -> Estilo
função Estilo.cor(valor: Texto) -> Estilo
função Estilo.cor_da_borda(valor: Texto) -> Estilo
função Estilo.cor_de_fundo(valor: Texto) -> Estilo
função Estilo.crescimento_flexível(valor: Texto) -> Estilo
função Estilo.cursor(valor: Texto) -> Estilo
função Estilo.decoração_do_texto(valor: Texto) -> Estilo
função Estilo.direita(valor: Texto) -> Estilo
função Estilo.direção_flexível(valor: Texto) -> Estilo
função Estilo.encolhimento_flexível(valor: Texto) -> Estilo
função Estilo.espaçamento(valor: Texto) -> Estilo
função Estilo.espaçamento_das_letras(valor: Texto) -> Estilo
função Estilo.espaço_em_branco(valor: Texto) -> Estilo
função Estilo.esquerda(valor: Texto) -> Estilo
função Estilo.estilo_da_borda(valor: Texto) -> Estilo
função Estilo.estilo_da_fonte(valor: Texto) -> Estilo
função Estilo.estilo_da_lista(valor: Texto) -> Estilo
função Estilo.eventos_do_ponteiro(valor: Texto) -> Estilo
função Estilo.exibição(valor: Texto) -> Estilo
função Estilo.família_da_fonte(valor: Texto) -> Estilo
função Estilo.filtro_de_fundo(valor: Texto) -> Estilo
função Estilo.flexível(valor: Texto) -> Estilo
função Estilo.fundo(valor: Texto) -> Estilo
função Estilo.imagem_de_fundo(valor: Texto) -> Estilo
função Estilo.inferior(valor: Texto) -> Estilo
função Estilo.justificar_a_si(valor: Texto) -> Estilo
função Estilo.justificar_conteúdo(valor: Texto) -> Estilo
função Estilo.largura(valor: Texto) -> Estilo
função Estilo.largura_da_borda(valor: Texto) -> Estilo
função Estilo.largura_máxima(valor: Texto) -> Estilo
função Estilo.largura_mínima(valor: Texto) -> Estilo
função Estilo.linhas_da_grade(valor: Texto) -> Estilo
função Estilo.margem(valor: Texto) -> Estilo
função Estilo.margem_direita(valor: Texto) -> Estilo
função Estilo.margem_esquerda(valor: Texto) -> Estilo
função Estilo.margem_inferior(valor: Texto) -> Estilo
função Estilo.margem_superior(valor: Texto) -> Estilo
função Estilo.margem_vertical(valor: Texto) -> Estilo
função Estilo.números_da_fonte(valor: Texto) -> Estilo
função Estilo.opacidade(valor: Texto) -> Estilo
função Estilo.ordem(valor: Texto) -> Estilo
função Estilo.peso_da_fonte(valor: Texto) -> Estilo
função Estilo.posicionar_itens(valor: Texto) -> Estilo
função Estilo.posição(valor: Texto) -> Estilo
função Estilo.posição_do_fundo(valor: Texto) -> Estilo
função Estilo.posição_do_objeto(valor: Texto) -> Estilo
função Estilo.preenchimento(valor: Texto) -> Estilo
função Estilo.preenchimento_direito(valor: Texto) -> Estilo
função Estilo.preenchimento_esquerdo(valor: Texto) -> Estilo
função Estilo.preenchimento_inferior(valor: Texto) -> Estilo
função Estilo.preenchimento_superior(valor: Texto) -> Estilo
função Estilo.proporção(valor: Texto) -> Estilo
função Estilo.quebra_de_palavra(valor: Texto) -> Estilo
função Estilo.quebra_flexível(valor: Texto) -> Estilo
função Estilo.raio_da_borda(valor: Texto) -> Estilo
função Estilo.repetição_do_fundo(valor: Texto) -> Estilo
função Estilo.seleção_do_usuário(valor: Texto) -> Estilo
função Estilo.sombra_da_caixa(valor: Texto) -> Estilo
função Estilo.sombra_do_texto(valor: Texto) -> Estilo
função Estilo.tamanho_da_fonte(valor: Texto) -> Estilo
função Estilo.tamanho_do_fundo(valor: Texto) -> Estilo
função Estilo.topo(valor: Texto) -> Estilo
função Estilo.transbordo(valor: Texto) -> Estilo
função Estilo.transbordo_do_texto(valor: Texto) -> Estilo
função Estilo.transbordo_horizontal(valor: Texto) -> Estilo
função Estilo.transbordo_vertical(valor: Texto) -> Estilo
função Estilo.transformação(valor: Texto) -> Estilo
função Estilo.transformação_do_texto(valor: Texto) -> Estilo
função Estilo.transição(valor: Texto) -> Estilo
função Estilo.visibilidade(valor: Texto) -> Estilo
função Estilo.dentro_de(classe_pai: Texto, classe_filha: Texto, estilo: Estilo) -> Estilo
função Estilo.dentro(classe_filha: Texto, estilo: Estilo) -> Estilo
função Estilo.pairando(estilo: Estilo) -> Estilo
função Estilo.com_foco(estilo: Estilo) -> Estilo
função Estilo.antes(estilo: Estilo) -> Estilo
função Estilo.depois(estilo: Estilo) -> Estilo
função Estilo.legado(declarações: Mapa<Texto, Texto>) -> Estilo
função Estilo.com_declaracao_legada(propriedade: Texto, valor: Texto) -> Estilo
função Estilo.para_css() -> Texto
função Interação.alternar_classe(botão: Texto, alvo: Texto, classe: Texto) -> Interação
função Interação.mostrar_e_ocultar(botão: Texto, alvo: Texto) -> Interação
função Interação.contador(botão: Texto, alvo: Texto, inicial: Inteiro) -> Interação
função Interação.mostrar_mensagem(formulário: Texto, alvo: Texto, mensagem: Texto) -> Interação
função Interação.filtrar_lista(campo: Texto, lista: Texto) -> Interação
função Interação.alternar_tema(botão: Texto) -> Interação
função Interação.para_javascript() -> Texto
```

- **Estrutura semântica** (tradução do HTML): cabeçalho,
  navegação com `aria-label`, um conteúdo principal, seção com
  identificador, rodapé, título de nível preso em 1–6, cartão
  como `article`, lista, ligação, imagem sempre com texto
  alternativo e `loading="lazy"`, formulário com campo rotulado
  (`label for` + `input` do tipo nomeado em português:
  `texto`, `correio`, `senha`, `número`, `data`, `telefone`,
  `busca`; tipo desconhecido vira `texto`) e área de texto.
  Documento gerado declara `lang="pt-BR"`, `charset`,
  `viewport` e descrição.
- **Estilo e layout responsivo** (tradução do CSS): a folha
  gerada traz variáveis de tema (`com_tema` com `Cor` da casa;
  sem tema, negro/dourado), caixa previsível
  (`box-sizing`), cabeçalho/navegação flexíveis que quebram,
  conteúdo com largura máxima e respiro por `clamp`, grade
  `.grade` que se rearranja sozinha
  (`repeat(auto-fit, minmax(...))`), cartão, botão, campo,
  foco visível, classe `.oculto`, quebra para tela estreita
  (`@media (max-width:40rem)`: cabeçalho e navegação empilham)
  e respeito a `prefers-reduced-motion`. Estilo do programa
  entra como dado tipado em português:
  `pagina.com_estilo("destaque", Estilo.vazio().tamanho_da_fonte("1.25rem").cor("var(--destaque)"))`
  vira regra de classe; `elemento.com_estilo(estilo)` vira
  declaração no próprio elemento. Cada propriedade é método em
  português (`largura_máxima`, `margem`, `raio_da_borda`,
  `exibição`...) e valor enumerado também (`bloco`, `flexível`,
  `grade`, `centro`, `sólida`, `automático`, `gradiente_linear`,
  `limitar(...)`, `180graus`); o emissor traduz propriedade e
  valor para a folha gerada — inglês da folha não vaza para o
  programa. Cadeia pode continuar na linha seguinte com o ponto
  no início. Mapa cru com chave da folha é só saída de
  emergência nomeada: `Estilo.legado(mapa)` e
  `com_declaracao_legada(propriedade, valor)`, nunca o caminho
  normal; `Estilo.de`/`com_declaracao` sem o nome legado não
  existem (APR316).
- **Descendente, estado e pseudo em português** (fila web
  item 3): seletor nunca é texto do programa. Regra aninhada
  no valor `Estilo`: `.dentro(classe_filha, estilo)` mira a
  filha dentro da classe da regra, `.pairando(estilo)` é o
  estado do ponteiro sobre a peça, `.com_foco(estilo)` é foco
  visível de teclado, `.antes(estilo)`/`.depois(estilo)` são
  pseudo-elemento (conteúdo nasce de `.conteúdo(texto)`, com
  `nenhum` como ausência nomeada). Composição vale:
  `pairando` com `dentro` dentro mira a filha só no estado.
  Forma absoluta é `Estilo.dentro_de(pai, filha, estilo)` ou
  `pagina.com_estilo_dentro_de(pai, filha, estilo)`. Regra
  aninhada só vale em `Página.com_estilo`, onde há seletor
  base; estilo no elemento carrega só declaração.
  `Elemento.ícone_vetorial(rótulo, caminhos)` é ícone de
  traço em grade 24×24 com caminho como dado (comando de
  traço e número; caminho fora da forma segura é descartado,
  nunca marcação solta): rótulo vazio é decorativo
  (`aria-hidden`), com rótulo é imagem nomeada. Símbolo de
  texto (◉ ⇄ ▦) deixa de ser ícone.
- **Botão/ligação com filhos** (fila web item 4): ação
  clicável é botão ou ligação de verdade, nunca seção —
  `Elemento.botão_com_filhos(identificador, [ícone, nome])`
  e `Elemento.ligação_com_filhos(destino, [ícone, nome])`
  geram `<button type="button">`/`<a href>` nativos,
  focáveis e acionáveis por teclado (Enter/Espaço na
  ligação e no botão) sem JavaScript. Dentro de interativo
  só cabe conteúdo de frase: interativo aninhado e bloco
  (parágrafo/título/seção) viram trecho (`<span>`) com as
  classes preservadas, nunca marcação inválida. Card de
  ação declarado como seção é erro de desenho, não estilo.
- **Classe deduplicada e conflito nomeado** (fila web
  item 5): `com_classe` repetido não muda o valor nem o
  atributo gerado; ordem canônica é a primeira declaração
  (`elemento.classes()` devolve a lista já deduplicada).
  Quem manda na cascata é a ordem da folha, não a do
  atributo: duas classes da mesma peça declarando a mesma
  propriedade viram aviso nomeado em
  `pagina.avisos_de_classes()` e comentário
  `<!-- aviso de estilo: ... -->` no HTML, dizendo a peça,
  as classes, a propriedade e a vencedora pela ordem da
  folha. Conflito intencional (estado ativo) continua
  possível — só deixa de ser silencioso.
- `Elemento.código(texto)` é bloco de código escapado
  (`<pre><code>`); `Elemento.vídeo(rótulo, origem)` é vídeo
  com controles e carregamento preguiçoso de metadados,
  origem conferida como a da imagem — mídia entra como dado
  nomeado, nunca como marcação solta.
- **Interatividade** (tradução do JavaScript/DOM): interação é
  construtor fechado que gera o ouvinte de evento na saída —
  mostrar e ocultar com semântica de visibilidade
  (`Interação.mostrar_e_ocultar(botão, alvo)`: alvo com classe
  `oculto` nasce escondido e o emissor converte para o atributo
  `hidden`, sem a classe, para o clique poder mostrar; sem a
  classe nasce visível; o botão já nasce no HTML com
  `aria-expanded` conforme o alvo e `aria-controls` apontando
  para ele, e o clique inverte `hidden` e `aria-expanded`
  juntos, nos dois sentidos — escondido nunca é
  `aria-expanded=true`), alternar classe genérico sem
  `aria-expanded` (classe qualquer não é expansão), contador,
  mensagem de
  formulário sem recarregar (`preventDefault`, `role="status"`),
  filtro de lista ao digitar e alternar tema claro/escuro com
  `aria-pressed`. Alvo é identificador declarado no elemento
  (`com_identificador`, ou o identificador do botão/seção/
  formulário/campo). Sem interação, nenhum `<script>` é gerado.
- `com_*` devolve valor novo; a página/elemento antigo continua
  válido, como toda coleção da casa. Igualdade é estrutural.
- Fora desta fatia, nomeado: servidor HTTP e rotas (entraram
  depois, seção 7.18), sessão,
  banco, busca de rede no navegador (`fetch`), componente com
  estado reativo, roteador de página única, animação declarada,
  fonte externa, imagem responsiva com tamanhos, tabela,
  diálogo/modal, validação de formulário além do tipo do campo
  e geração nativa/WASM da página (no gerador C é `APR603`
  nomeando o limite, como rede/relógio). Quem precisa disso
  declara a falta; a fatia seguinte nasce da pesquisa em
  `PESQUISA-CAPACIDADES.md`.


### 7.17 Dado tipado e consulta — JSON, XML, YAML e GraphQL traduzidos

Fatia dados (pesquisa de capacidades, `PESQUISA-CAPACIDADES.md`):
trocar dado com o mundo e pedir só o campo que precisa, sem
importar a língua estrangeira e sem mapa solto. Quem manda é o
**tipo declarado**: registro, variante, distinto, coleção e
escalar do núcleo codificam e decodificam pela própria
declaração; analisar devolve o próprio tipo ou `ErroDeDado`
nomeado com caminho (`$.endereço.cidade`), nunca
`Mapa<Texto, qualquer>` — tipo qualquer não existe. A árvore
genérica de análise é interna do motor e não vaza para o
programa.

```apr
função valor.para_json() -> Resultado<Texto, ErroDeDado>
função valor.para_xml() -> Resultado<Texto, ErroDeDado>
função valor.para_yaml() -> Resultado<Texto, ErroDeDado>
função Tipo.de_json(texto: Texto) -> Resultado<Tipo, ErroDeDado>
função Tipo.de_xml(texto: Texto) -> Resultado<Tipo, ErroDeDado>
função Tipo.de_yaml(texto: Texto) -> Resultado<Tipo, ErroDeDado>
função Consulta.campo(nome: Texto) -> Consulta
função Consulta.campo_com(nome: Texto, filhos: Lista<Consulta>) -> Consulta
função Consulta.quando(construtor: Texto, filhos: Lista<Consulta>) -> Consulta
função Consulta.analisar(texto: Texto)
    -> Resultado<Lista<Consulta>, ErroDeConsulta>
função Consulta.para_texto() -> Texto
função Consulta.nome() -> Texto
função registro_ou_variante.consultar(seleções: Lista<Consulta>)
    -> Resultado<Texto, ErroDeConsulta>
função registro_ou_variante.consultar_texto(consulta: Texto)
    -> Resultado<Texto, ErroDeConsulta>
função registro_ou_variante.consultar_com_variáveis(
    seleções: Lista<Consulta>, variáveis: Mapa<Texto, Inteiro>)
    -> Resultado<Texto, ErroDeConsulta>
```

```apr
tipo ErroDeDado = variantes {
  FormatoInválido(Texto), CampoAusente(Texto),
  CampoDesconhecido(Texto), TipoDiferente(Texto),
  ForaDoIntervalo(Texto), Duplicado(Texto),
  NãoRepresentável(Texto)
}
tipo ErroDeConsulta = variantes {
  FormatoInválido(Texto), CampoDesconhecido(Texto),
  SeleçãoAusente(Texto), SeleçãoIndevida(Texto),
  ArgumentoDesconhecido(Texto), ArgumentoInválido(Texto),
  ConstrutorDesconhecido(Texto)
}
```

- **Representação** (uma só, canônica, nos três formatos):
  registro é objeto/mapa/elemento com os campos declarados, na
  ordem declarada ao codificar; variante é
  `{"construtor":"Pago","valores":[...]}` (XML:
  `construtor="Pago"` com elementos `<valor>`; YAML: mapa
  `construtor:`/`valores:`); distinto codifica como o tipo
  interno; `Opcional` é ausência (`null`/`ausente="sim"`/`~`)
  ou o valor; `Resultado` é `{"certo":...}`/`{"erro":...}`
  (XML: `resultado="certo"`; YAML: `certo:`/`erro:`);
  `Lista`/`Conjunto` é sequência (XML: `<item>`), `Mapa` é
  objeto/mapa por chave (XML: `<entrada chave="...">`),
  `Grade` é largura/altura/itens, `Ponto`/`Vetor`/`Ponto3`/
  `Vetor3` é mapa de eixos, `Intervalo` é início/fim/passo,
  `Cor` é texto `#RRGGBBAA`, `Octetos` é texto hexadecimal,
  `Data` é texto ISO 8601 UTC, `Duração` é inteiro de segundos,
  `Unidade` é ausência. Raiz de `de_*` é tipo nomeado ou
  escalar do núcleo; `Lista`/`Mapa` raiz decodifica como campo
  de registro, porque genérico do usuário não existe (seção 13).
- **Sem perda silenciosa:** `Inteiro` além de 64 bits e
  `Decimal` além de 38 dígitos são `ForaDoIntervalo` — número
  grande não perde precisão como no limite 2^53 do JSON
  genérico; `Flutuante` não finito é `NãoRepresentável` ao
  codificar; campo ausente, desconhecido ou repetido é erro
  nomeado com caminho; número onde o tipo pede texto (e o
  contrário) é `TipoDiferente`, sem conversão implícita.
  `Opcional<Opcional<...>>` e tipo sem representação (página,
  imagem, função, capacidade, elemento de `Conjunto` que não
  seja escalar/distinto) recusam no conferir com `APR308`
  nomeando o tipo — falta nomeada antes de contornar.
- **JSON** é o formato do mundo, estrito: `true`/`false`/`null`,
  número na gramática do formato, texto com escape conferido
  (surrogado solto recusa), campo repetido é `Duplicado`,
  conteúdo depois do valor é `FormatoInválido`. Decimal sai
  como número exato com ponto (`19.90`), porque é a gramática
  do formato de intercâmbio, não a do programa.
- **XML** é árvore tipada pelo esquema: raiz é o nome do tipo
  (escalar raiz é `<valor>`), campo é elemento, lógico é
  `verdadeiro`/`falso` (XML não tem escalar próprio; quem
  decide é o esquema). DOCTYPE é recusado — entidade externa
  nunca entra; entidade nomeada/numérica e CDATA entram,
  texto misto com elementos é `TipoDiferente`, atributo
  desconhecido é `CampoDesconhecido`.
- **YAML** é subconjunto seguro para configuração legível:
  mapa/sequência por indentação e escalar puro ou entre aspas,
  comentário com `#`. Âncora, apelido, etiqueta, fluxo e bloco
  literal são recusados nomeando a falta. Quem decide o tipo do
  escalar é o esquema declarado: `on`/`sim` onde o tipo pede
  `Lógico` é `TipoDiferente`, nunca lógico surpresa; texto
  codificado sai sempre entre aspas, lógico é `true`/`false`
  do YAML, ausência é `~`.
- **Consulta estilo GraphQL** sobre registro/variante (ou lista
  deles): seleção é dado (`Consulta`) ou texto analisado
  (`consultar_texto`), conferida contra o tipo antes de
  responder — campo desconhecido, subseleção ausente em campo
  composto, subseleção em folha e argumento desconhecido são
  `ErroDeConsulta` nomeado, nunca campo ignorado. RespostaDoServiço é
  JSON só com o selecionado, na ordem da seleção. Apelido
  (`apelido: campo`), `__tipo`, argumento `limite`/
  `deslocamento` em campo lista (inteiro ou `$variável`
  entregue em `consultar_com_variáveis`), fragmento
  `... quando Construtor { ... }` sobre variante (campos do
  conteúdo registro, ou folha `valor`/`valores`) e folhas
  `construtor`/`valores` de variante entram. Campo repetido na
  seleção recusa (apelido é a forma de repetir). Sem resposta
  parcial: erro é valor inteiro, como manda a casa.
- Gerar é puro, sem capacidade; escrever/ler arquivo e servir
  continuam capacidade (`EscritaDeArquivos`, seção 7.18). No
  gerador nativo é `APR603` nomeando o limite, como página e
  rede. Fora desta fatia, nomeado: mutação e assinatura de
  consulta (escrita é função do programa com capacidade),
  definição de variável na sintaxe da consulta, introspecção
  além de `__tipo`, YAML completo (âncora/etiqueta/fluxo),
  espaço de nome XML e dado binário além de `Octetos`
  hexadecimal.


### 7.18 Serviço e API — rota, pedido e resposta como dado

Fatia serviço (pesquisa de capacidades): página dinâmica e
serviço de rede sem cerimônia, traduzidos sem importar a língua
estrangeira. RotaDoServiço, pedido e resposta são **dado em português**;
rotear é puro e testável sem soquete (`ServiçoDeRede.atender`); só a
capacidade `Servidor` abre porta, e ela entra na assinatura e
no manifesto como toda capacidade. HTTP é entrada/saída do
hospedeiro — método vira verbo português (`obter`, `enviar`,
`substituir`, `apagar`, `corrigir`), corpo de API é dado
tipado da seção 7.17, resposta de página é `Página` da seção
7.16. Nada de texto HTTP montado na mão pelo programa. Nome do
núcleo é qualificado (`PedidoDoServiço`, `ServiçoDeRede`) para
`Pedido` e `Serviço` continuarem livres como registro do
programa — núcleo novo não quebra programa da casa.

```apr
função PedidoDoServiço.de(método: Texto, caminho: Texto, corpo: Texto) -> PedidoDoServiço
função PedidoDoServiço.com_consulta(consulta: Mapa<Texto, Texto>) -> PedidoDoServiço
função PedidoDoServiço.com_cabeçalho(nome: Texto, valor: Texto) -> PedidoDoServiço
função PedidoDoServiço.método() -> Texto
função PedidoDoServiço.caminho() -> Texto
função PedidoDoServiço.corpo() -> Texto
função PedidoDoServiço.consulta(nome: Texto) -> Opcional<Texto>
função PedidoDoServiço.parâmetro(nome: Texto) -> Opcional<Texto>
função PedidoDoServiço.cabeçalho(nome: Texto) -> Opcional<Texto>
função RespostaDoServiço.json(estado: Inteiro, corpo: Texto) -> RespostaDoServiço
função RespostaDoServiço.texto(estado: Inteiro, corpo: Texto) -> RespostaDoServiço
função RespostaDoServiço.página(página: Página) -> RespostaDoServiço
função RespostaDoServiço.erro(estado: Inteiro, mensagem: Texto) -> RespostaDoServiço
função RespostaDoServiço.com_cabeçalho(nome: Texto, valor: Texto) -> RespostaDoServiço
função RespostaDoServiço.estado() -> Inteiro
função RespostaDoServiço.corpo() -> Texto
função RespostaDoServiço.tipo_de_conteúdo() -> Texto
função RotaDoServiço.obter(caminho: Texto,
    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço
função RotaDoServiço.enviar(caminho: Texto,
    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço
função RotaDoServiço.substituir(caminho: Texto,
    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço
função RotaDoServiço.apagar(caminho: Texto,
    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço
função RotaDoServiço.corrigir(caminho: Texto,
    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço
função RotaDoServiço.método() -> Texto
função RotaDoServiço.caminho() -> Texto
função ServiçoDeRede.de(rotas: Lista<RotaDoServiço>) -> ServiçoDeRede
função ServiçoDeRede.atender(pedido: PedidoDoServiço) -> RespostaDoServiço
função ServiçoDeRede.quantidade_rotas() -> Inteiro
função Servidor.servir(porta: Inteiro, serviço: ServiçoDeRede)
    -> Resultado<Unidade, ErroDeServidor>
função Servidor.servir_uma(porta: Inteiro, serviço: ServiçoDeRede)
    -> Resultado<Unidade, ErroDeServidor>
função Servidor.falso() -> Servidor
```

```apr
tipo ErroDeServidor = variantes {
  PortaEmUso(Inteiro), PortaInválida(Inteiro),
  FalhaDoSistema(Texto)
}
```

- **RotaDoServiço** é método + modelo de caminho; segmento `:nome`
  captura parâmetro (`pedido.parâmetro("id")`), barra final
  não muda a rota, primeira rota que casa método e caminho
  atende. Caminho que existe com outro método é `405` com
  cabeçalho `Allow`; sem rota é `404`; os dois com corpo JSON
  `{"erro":...}` gerado pela casa. Tratador que estoura conta
  é `500` JSON — pedido torto nunca derruba o serviço.
- **PedidoDoServiço** é valor imutável: método, caminho já decodificado,
  corpo texto UTF-8, consulta (`?termo=...`) como mapa,
  cabeçalho por nome sem caixa e parâmetro de rota. Construir
  pedido à mão (`PedidoDoServiço.de`) é como se testa rota sem rede.
- **RespostaDoServiço** é valor: estado preso em 100–599, corpo e tipo
  de conteúdo nomeados pelo construtor (`json`, `texto`,
  `página`, `erro`); `com_cabeçalho` devolve resposta nova e
  quebra de linha em nome/valor some — cabeçalho não injeta.
- **`Servidor` é capacidade:** só o hospedeiro entrega a real
  para `principal`, `Servidor.falso()` só em `teste` (serve
  sem soquete, devolve `Certo(unidade)`), manifesto declara.
  `servir` atende em sequência até interrupção do hospedeiro;
  `servir_uma` atende um pedido e devolve — prova e ferramenta
  de linha de comando sem processo eterno. Porta fora de
  1–65535 é `PortaInválida`, porta ocupada é `PortaEmUso`.
- **Hospedeiro HTTP desta fatia:** liga só em `127.0.0.1`,
  HTTP/1.1 com `Content-Length`, conexão fechada por pedido,
  corpo até 1 MiB (`413` além), cabeçalho até 64 KiB, corpo
  que não é UTF-8 é `400`, corpo em pedaços
  (`Transfer-Encoding`) é `411` nomeado. `HEAD` é `obter` sem
  corpo na saída. Cliente continua sendo a capacidade `Rede`
  (só `https` real, seção 7.7) — chamar a própria API local
  por `http` está fora nomeado, prova local é pedido de fora.
- No gerador nativo é `APR603` nomeando o limite, como rede e
  página. Fora desta fatia, nomeado: TLS, endereço
  configurável além de `127.0.0.1`, sessão/cookie como valor,
  banco, corpo binário/multiparte, conexão persistente,
  concorrência de pedidos (sequencial até a fatia de
  concorrência estruturada) e cliente HTTP local.



### 7.19 Jogo jogável — coleta como dado sobre a página

Fatia jogo (pesquisa de capacidades): jogo que se joga no
navegador, nascido em Aprumo sobre a página como dado da seção
7.16 — tela é elemento, jogo é valor fechado, comportamento é
`Interação` gerada. JavaScript continua saída gerada, nunca
entrada solta; lógica Aprumo rodando no navegador espera o
gerador WASM da pesquisa, nomeado fora desta fatia.

```apr
função Elemento.tela(identificador: Texto, rótulo: Texto,
    largura: Inteiro, altura: Inteiro) -> Elemento
função Jogo.coleta(título: Texto, largura: Inteiro,
    altura: Inteiro, alvos: Inteiro, segundos: Inteiro) -> Jogo
função Jogo.com_cores(fundo: Cor, jogador: Cor, alvo: Cor) -> Jogo
função Jogo.com_velocidade(velocidade: Inteiro) -> Jogo
função Jogo.título() -> Texto
função Jogo.largura() -> Inteiro
função Jogo.altura() -> Inteiro
função Jogo.alvos() -> Inteiro
função Jogo.segundos() -> Inteiro
função Interação.jogo(jogo: Jogo, tela: Texto, placar: Texto,
    mensagem: Texto) -> Interação
```

- **Gênero fechado de coleta:** jogador move e coleta alvos
  antes do tempo acabar. Título, tamanho, quantidade de alvos,
  segundos, velocidade (pixels por segundo) e cores são dado
  declarado, com limites presos na construção (largura
  240–1280, altura 180–960, alvos 1–50, segundos 5–600,
  velocidade 60–600) — `com_*` devolve jogo novo, como toda a
  casa. Primeiro alvo nasce à direita do centro e os demais de
  semente fixa: partida reproduzível, sem aleatório ambiente.
- **Tela acessível:** `Elemento.tela` gera `<canvas>` com
  identificador, dimensões, `tabindex="0"`, `role="img"` e
  rótulo obrigatório descrevendo o jogo e os controles;
  placar e mensagem são elementos da página nomeados na
  interação, atualizados a cada coleta e no fim
  (vitória/tempo esgotado), e o estado também mora em
  `dataset` da tela (`estado`, `pontos`, `restantes`).
- **Controles gerados:** setas e WASD movem, ponteiro
  arrastado guia o jogador, `P` pausa, `R` reinicia (e `Enter`
  depois do fim). Laço é `requestAnimationFrame` com passo de
  tempo limitado; colisão é círculo contra círculo; barra de
  tempo e grade são desenho gerado do mesmo dado.
- Gerar é puro; escrever `jogo.html` é `EscritaDeArquivos`.
  No gerador nativo é `APR603` nomeando o limite, como página.
  Fora desta fatia, nomeado: outro gênero além de coleta,
  física/obstáculo/som/sprite, placar guardado, vários
  jogadores, lógica Aprumo no navegador (gerador WASM) e
  animação declarada geral da seção 7.16.


### 7.20 Labirinto em primeira pessoa — fase como dado

Fatia labirinto: o mecanismo clássico do tiro em primeira
pessoa traduzido para a língua — mapa é dado em português,
linha a linha, e o comportamento é `Interação` gerada, como
na coleta da 7.19. Fase, arte e nomes são de quem escreve o
programa; a língua entrega o mecanismo, não ativo de terceiro.

```apr
função Jogo.labirinto(título: Texto, largura: Inteiro,
    altura: Inteiro, mapa: Lista<Texto>) -> Jogo
função Jogo.gênero() -> Texto
função Jogo.mapa() -> Lista<Texto>
```

- **Mapa como dado:** cada linha é uma fileira de células —
  `#` parede de pedra, `%` parede de metal, `&` parede de
  pedra escura, `.` chão, `J` jogador, `I` inimigo, `C` chave,
  `P` porta trancada, `S` saída, `M` munição, `V` vida.
  Linhas presas a 64×64 na construção; `alvos()` devolve a
  quantidade de inimigos do mapa. `com_cores` e
  `com_velocidade` valem como na coleta.
- **Primeira pessoa gerada:** raio por coluna sobre a grade
  (DDA) com textura procedural 64×64 amostrada por coluna —
  pedra, pedra escura, metal e porta são materiais próprios
  da língua, com variação por bloco, sujeira e desgaste —,
  chão e teto projetados por linha, luz por distância com
  névoa e lado, figuras pré-desenhadas (guardião animado,
  chave, munição, vida, saída) ordenadas da longe para a
  perto e recortadas pela profundidade de cada coluna, arma
  em primeira pessoa pré-desenhada com balanço, recuo e
  clarão, mira e barra de estado desenhadas do mesmo dado.
  Render interno em metade da resolução ampliado sem
  suavizar, como o gênero clássico.
- **Estado do jogo:** vida, munição, chave, porta que só abre
  com a chave, saída que vence, inimigo que persegue com
  linha de vista e acerta de perto, objeto que se coleta
  encostando. Placar e mensagem são elementos nomeados na
  interação; estado também mora em `dataset` da tela
  (`estado`, `vida`, `municao`, `chave`, `inimigos`,
  `posicao`, `quadrosPorSegundo`, `objetivo`,
  `distanciaObjetivo`, `direcaoObjetivo`, `ultimoAcerto`).
- **HUD e retorno** (fila Labirinto): objetivo do momento
  (chave, depois porta, depois saída) aparece no topo da
  tela com seta, nome, distância em células e direção
  relativa (frente/direita/esquerda/atrás), e também no
  placar; acerto desenha marca curta sobre a mira; som é
  oscilador gerado curto (tiro, acerto, coleta, porta,
  dano, vitória/derrota), só depois de gesto de quem joga,
  sem arquivo nem ativo de terceiro. Easter egg curto da
  casa: digitar `corvo` chama o corvo dourado por instantes.
- **Honestidade de vitrine:** mapa e página são Aprumo, mas
  a lógica FPS no navegador é runtime JavaScript gerado
  fechado por `Interação.jogo`, não Aprumo executando;
  lógica Aprumo no navegador espera o gerador WASM. Fase
  curta de vitrine prova página+interação, não maturidade
  de jogo; a prova de flexibilidade é o diff de uma linha
  do mapa mudando a fase gerada.
- **Controles gerados:** WASD e setas movem e viram, arrastar
  olha, clique ou espaço atira, `E` usa a porta, `P` pausa,
  `R` reinicia; no celular, botões de toque sobre a tela
  (mover, virar, atirar, usar) gerados pela mesma interação.
  Laço é `requestAnimationFrame` com passo limitado.
- Gerar é puro; escrever a página é `EscritaDeArquivos`. No
  gerador nativo é `APR603` nomeando o limite, como página e
  coleta. Fora desta fatia, nomeado: altura de parede
  variável e andar de cima, rede/multijogador, salvar
  partida e lógica Aprumo no navegador (gerador WASM).

### 7.21 Pet de tela — cérebro pulsado e corpo como dado

Biblioteca de domínio, fora do núcleo como arte/3D/vídeo:
manifesto em `dominios/pet/`, contexto sob demanda em
`aprumo contexto dominio:pet`; `aprumo contexto nucleo`
não carrega pet. Semântica conferida pelo mesmo
conferidor; conformidade é a prova.

Fatia corvo pet: o mecanismo de pet de desktop que aprende
com o usuário, traduzido para a língua. Crédito de inspiração
ao Pestinha (mille-okws/pestinha), projeto aberto que mostrou
o gênero; código, frases, desenho e personagem aqui são da
casa, sem copiar código, texto ou imagem de terceiro — o
núcleo segue Apache-2.0 sem contaminação GPL.

```apr
função Pet.corvo(nome: Texto, tamanho: Inteiro) -> Pet
função Pet.com_temperamento(temperamento: Inteiro) -> Pet
função Pet.com_neurônios(neurônios: Inteiro) -> Pet
função Pet.com_semente(semente: Inteiro) -> Pet
função Pet.com_frases(frases: Lista<Texto>) -> Pet
função Pet.nome() -> Texto
função Pet.tamanho() -> Inteiro
função Pet.temperamento() -> Inteiro
função Pet.neurônios() -> Inteiro
função Pet.frases() -> Lista<Texto>
função Pet.cérebro() -> Cérebro
função Pet.corpo() -> Corpo
função Pet.para_c() -> Texto
função Pet.para_android() -> Texto
função Cérebro.pulsado(neurônios: Inteiro,
    semente: Inteiro) -> Cérebro
função Cérebro.de_texto(texto: Texto)
    -> Resultado<Cérebro, ErroDeAnálise>
função Cérebro.estimular(canal: Texto,
    força: Flutuante) -> Cérebro
função Cérebro.aprender(recompensa: Flutuante) -> Cérebro
função Cérebro.emoção() -> Texto
função Cérebro.energia() -> Flutuante
função Cérebro.disparos() -> Inteiro
função Cérebro.neurônios() -> Inteiro
função Cérebro.para_texto() -> Texto
função Corpo.de(x: Flutuante, y: Flutuante,
    largura: Flutuante, altura: Flutuante) -> Corpo
função Corpo.com_velocidade(vx: Flutuante,
    vy: Flutuante) -> Corpo
função Corpo.passo(segundos: Flutuante,
    gravidade: Flutuante, chão: Flutuante,
    plataformas: Lista<Plataforma>) -> Corpo
função Corpo.girar(graus: Flutuante) -> Corpo
função Corpo.x() -> Flutuante
função Corpo.y() -> Flutuante
função Corpo.vx() -> Flutuante
função Corpo.vy() -> Flutuante
função Corpo.ângulo() -> Flutuante
função Corpo.pousado() -> Lógico
função Plataforma.de(x: Flutuante, y: Flutuante,
    largura: Flutuante) -> Plataforma
função Plataforma.x() -> Flutuante
função Plataforma.y() -> Flutuante
função Plataforma.largura() -> Flutuante
```

- **Cérebro puro e testável:** rede neural pulsada própria —
  neurônios de integração e disparo com vazamento (padrão
  470), canais de entrada nomeados em português (`carinho`,
  `cutucada`, `arremesso`, `tédio`, `trabalho`, `cursor`,
  `castigo`, `bolinha`), motores de emoção (`feliz`,
  `contente`, `curioso`, `observando`, `bravo`, `triste`,
  `assustado`, `dormindo`) e aprendizado por recompensa:
  carinho reforça os pesos, consequência enfraquece.
  Estimular e aprender devolvem cérebro novo; `para_texto`/
  `de_texto` guardam e restauram a memória aprendida como
  dado, sem arquivo escondido — escrever é
  `EscritaDeArquivos` de quem chama.
- **Corpo puro:** posição, velocidade, ângulo e `passo` com
  gravidade, quique e pouso. `Plataforma` é só geometria —
  topo de janela como dado, nunca título nem conteúdo.
- **Programa de tela gerado:** `para_c()` gera o programa
  completo em C a partir do runtime próprio da casa
  (`aprumo/corvo_pet_runtime.c.txt`), com nome, tamanho,
  temperamento, neurônios, semente e frases do dado virando
  configuração. O programa gerado tem janela transparente
  sem moldura sempre no topo no formato da carinha: só uma
  telinha arredondada com dois olhos expressivos, sem corpo
  inteiro — desenho nosso por código, expressão na
  sobrancelha, na pálpebra, na pupila que segue o cursor e
  na piscada. Tem física
  (gravidade, quique, arrastar, arremessar, rodinha gira),
  pouso em barra de título lendo só geometria das janelas,
  cursor e tempo ocioso, nome do processo em primeiro plano
  só para reconhecer trabalho — nunca título, nunca
  conteúdo, nada sai da máquina —, travessuras com post-it
  de frases próprias, bolinha com física, notebook quando
  programa de trabalho está em primeiro plano, protesto,
  tristeza, sono, cantinho do castigo, menu de botão
  direito, bandeja no Windows, memória local persistente
  com pesos e contadores, uma cópia por vez e pânico
  `Ctrl+Alt+Shift+B` que desliga e fica desligado até
  religar. Gerar é puro; escrever e compilar é de quem
  chama. No gerador nativo é `APR603` nomeando o limite,
  como página e jogo.
- **Pet de celular:** `para_android()` gera o aplicativo
  Android completo a partir do runtime próprio da casa
  (`aprumo/corvo_pet_android.kt.txt`) — Kotlin é saída
  gerada, nunca escrita à mão pelo programa Aprumo. Só a
  carinha sobre os outros aplicativos, com a permissão de
  sobreposição explicada em português na tela de controle
  antes de pedir; cérebro pulsado e memória aprendida só
  no aparelho, nenhuma permissão de rede; carinho por
  vaivém do dedo, arrastar e arremessar com física,
  cutucada, travessura com post-it, sono e protesto por
  tempo sem afeto; pânico é recolher na hora pela
  notificação ou pela tela de controle, e fica recolhido
  até soltar de novo. Gerar é puro; empacotar o APK e
  instalar é de quem chama.
- Fora desta fatia, nomeado: som, vários pets ao mesmo
  tempo, sincronizar memória entre máquinas, bandeja real
  no Linux/X11 (menu do pet cobre) e instalador assinado.


### 7.22 Banco versionado — viagem no tempo como dado

Biblioteca de domínio, fora do núcleo como arte e pet:
manifesto em `dominios/banco/`, contexto sob demanda em
`aprumo contexto dominio:banco`. Projeto 2 da série de
provas (02/01/2027): transformar o perfil árvore que
floresce em produto — banco em memória estilo Git, onde
cada gravação é um ramo imutável e ler versão antiga é
viagem no tempo.

```apr
função BancoVersionado.novo() -> BancoVersionado
função BancoVersionado.gravar(pai: Inteiro, chave: Texto,
    valor: Texto, mensagem: Texto)
    -> Resultado<BancoVersionado, ErroDeBanco>
função BancoVersionado.apagar(pai: Inteiro, chave: Texto,
    mensagem: Texto)
    -> Resultado<BancoVersionado, ErroDeBanco>
função BancoVersionado.obter(versao: Inteiro, chave: Texto)
    -> Resultado<Opcional<Texto>, ErroDeBanco>
função BancoVersionado.instantâneo(versao: Inteiro)
    -> Resultado<Mapa<Texto, Texto>, ErroDeBanco>
função BancoVersionado.versões() -> Lista<Inteiro>
função BancoVersionado.quantidade_versões() -> Inteiro
função BancoVersionado.última() -> Inteiro
função BancoVersionado.pai(versao: Inteiro)
    -> Resultado<Opcional<Inteiro>, ErroDeBanco>
função BancoVersionado.mensagem(versao: Inteiro)
    -> Resultado<Texto, ErroDeBanco>
função BancoVersionado.histórico(versao: Inteiro)
    -> Resultado<Lista<Inteiro>, ErroDeBanco>
função RespostaDoBanco.de(banco: BancoVersionado,
    resposta: RespostaDoServiço) -> RespostaDoBanco
função RespostaDoBanco.banco() -> BancoVersionado
função RespostaDoBanco.resposta() -> RespostaDoServiço
função ServiçoDeRede.com_banco(banco: BancoVersionado,
    tratador: (BancoVersionado, PedidoDoServiço)
      -> RespostaDoBanco) -> ServiçoDeRede
função ServiçoDeRede.banco_atual()
    -> Opcional<BancoVersionado>
```

- **Versão guarda só a diferença:** cada versão é pai +
  mensagem + uma chave gravada ou apagada. Ramo novo a
  partir de qualquer pai compartilha toda a história sem
  copiar dado; `obter` sobe pelo caminho de pais até achar
  a chave, `instantâneo` materializa o mapa daquela
  versão, `histórico` devolve o caminho da raiz até ela.
  Versão desconhecida é `ErroDeBanco.VersãoDesconhecida`,
  valor — nunca queda nem chute.
- **Serviço com estado sem variável capturada:** o
  tratador é puro, recebe o banco atual e devolve
  `RespostaDoBanco` com o banco novo; o hospedeiro só
  troca a referência depois que o pedido termina. Pedido
  que falha não grava versão. `atender` continua testável
  sem soquete, em sequência, e `banco_atual()` expõe o
  estado para o teste conferir.
- **Prova da casa:** `casa/banco-versionado.apr` expõe
  API HTTP JSON (`/gravar`, `/apagar`, `/estado`,
  `/chave/:chave`, `/versoes`, `/historico/:versao`) e
  consulta estilo GraphQL sobre o instantâneo
  (`/consulta?versao=N`), com `?versao=` como viagem no
  tempo em toda leitura. Medição em
  `medicao/medir_banco.py`, número com método e ressalva,
  sem x1 contra outra linguagem.
- Fora desta fatia, nomeado: persistência em disco e
  recuperação após reinício, fusão (merge) de ramos
  divergentes, poda/retenção de versões, valor tipado
  além de `Texto`, concorrência (servidor sequencial),
  TLS e endereço além de 127.0.0.1, e gerador nativo
  (`APR603` nomeando, como página, jogo e pet).


### 7.23 Sandbox de agente — MCP com capacidade explícita

Biblioteca de domínio, fora do núcleo como arte, pet e banco:
manifesto em `dominios/agente/`, contexto sob demanda em
`aprumo contexto dominio:agente`. Projeto 3 da série de
provas (02/01/2027): motor de execução para agentes de IA
sem contêiner pesado — a fronteira é o manifesto de
capacidades da assinatura, não uma parede de sistema.

```apr
função CaixaDeAreia.padrão() -> CaixaDeAreia
função CaixaDeAreia.com_permitidas(nomes: Lista<Texto>)
    -> Resultado<CaixaDeAreia, ErroDeAgente>
função CaixaDeAreia.permitir(nome: Texto)
    -> Resultado<CaixaDeAreia, ErroDeAgente>
função CaixaDeAreia.permitidas() -> Lista<Texto>
função CaixaDeAreia.permite(nome: Texto) -> Lógico
função CaixaDeAreia.com_tempo_máximo(segundos: Inteiro)
    -> Resultado<CaixaDeAreia, ErroDeAgente>
função CaixaDeAreia.tempo_máximo() -> Inteiro
função CaixaDeAreia.com_saída_máxima(caracteres: Inteiro)
    -> Resultado<CaixaDeAreia, ErroDeAgente>
função CaixaDeAreia.saída_máxima() -> Inteiro
```

- **Política como dado:** a caixa nasce fechada — só `Diário`
  e `Argumentos`. Abrir é nome a nome, devolvendo caixa nova;
  nome desconhecido é `ErroDeAgente.CapacidadeDesconhecida`,
  `Estrangeiras` e `Servidor` são
  `ErroDeAgente.CapacidadeProibida` sempre: código de agente
  não carrega biblioteca nativa nem abre porta. Tempo fora
  de 1–30 s e saída fora de 1000–1000000 caracteres são
  `ErroDeAgente.LimiteInválido`.
- **Servidor MCP:** `aprumo mcp` fala Model Context Protocol
  por stdio (JSON-RPC 2.0, uma mensagem por linha),
  compatível com o handshake `initialize` das revisões até
  2025-11-25 e com `server/discover` + `_meta` da revisão
  2026-07-28. Ferramentas em português:
  `executar_aprumo(codigo, argumentos)`,
  `verificar_aprumo(codigo)` e
  `contexto_aprumo(camada)`. Erro de execução volta como
  resultado com `isError` e diagnóstico APR nomeando a
  correção; erro de protocolo volta como erro JSON-RPC.
- **Concessão é do hospedeiro, nunca do modelo:**
  `aprumo mcp --permitir LeituraDeArquivos:/pasta
  --permitir Rede:exemplo.com --tempo 5`. Arquivo exige
  pasta e rede exige domínio; sem restrição, o servidor
  recusa subir nomeando. Capacidade concedida chega
  estreitada: caminho resolve dentro da pasta concedida
  (elo simbólico para fora é `ForaDoAlcance`), rede só no
  domínio concedido, ambiente só nos nomes concedidos,
  aleatório com semente do hospedeiro.
- **Fuga recusa nomeando, antes de executar:** capacidade
  declarada na assinatura fora da concessão é `APR701`;
  usar capacidade sem declarar é `APR402` do conferidor;
  `importe` na caixa é `APR703` (programa de agente é um
  arquivo só, sem ler módulo do hospedeiro); código além
  de 200000 caracteres é `APR704`; tempo esgotado é
  `APR702`; `principal` devolvendo `Erro` é `APR705`;
  trabalhador caído é `APR706`. Sem `Rede` nem
  `EscritaDeArquivos` concedidas, o script fisicamente não
  recebe essas capacidades — não há o que vazar.
- **Isolamento do hospedeiro:** cada execução roda em
  processo filho com teto de tempo, memória (512 MiB),
  arquivo e descritores, ambiente limpo, pasta temporária
  e saída truncada no teto da caixa. A caixa não promete
  isolamento de núcleo de sistema operacional: quem precisa
  disso combina com contêiner; aqui a garantia é de língua
  (manifesto conferido) mais processo filho limitado.
- **Prova da casa:** `casa/provar_mcp.py` é cliente MCP
  real por stdio — handshake, descoberta, lista de
  ferramentas, cálculo financeiro executando, relatório
  com argumentos e as fugas acima recusadas nomeando.
- Fora desta fatia, nomeado: transporte HTTP do MCP,
  recursos e prompts do MCP, concessão de
  `Estrangeiras`/`Servidor`, `importe` na caixa,
  concorrência entre chamadas e gerador nativo (`APR603`
  nomeando, como página, jogo, pet e banco).


### 7.24 Labirinto realista — 30 técnicas nomeadas, renderização 3D WebGL

Referência trazida por Caio em 02/01/2027 (reel de
@douglastecilla): nomear a técnica em vez de pedir
"realista" genérico. Cada técnica vira mecanismo do
construtor nosso, declarada como dado em português;
técnica fora da lista é ignorada na construção, nunca
inventada. Reconstruído em 02/01/2027 após reprovação
visual de Caio: o runtime gerado é WebGL de verdade —
geometria 3D das paredes/props, texturas procedurais
512 (pedra, metal, madeira, chão), luz direcional com
mapa de sombra PCF, tochas com luz pontual, vegetação
alpha com vento, guardião desenhado, arma detalhada e
pós-processamento (tone mapping, vinheta, grão,
aberração). Lista de técnicas não é realismo: a prova
é a imagem jogável no celular. Som gerado em código no
runtime (02/01/2027, pedido de Caio): tiro, impacto por
material (barril, caixa, guardião, parede), vidro, item,
porta, dano, passo e ambiente de tocha, tudo sintetizado
no navegador sem arquivo de áudio e só depois de gesto do
jogador.

```apr
função Jogo.labirinto_realista(título: Texto,
    largura: Inteiro, altura: Inteiro, mapa: Lista<Texto>,
    técnicas: Lista<Texto>) -> Jogo
função Jogo.técnicas_do_realismo() -> Lista<Texto>
função Jogo.técnicas() -> Lista<Texto>
```

As 24: `operacao-booleana` (vão da porta subtraído da
parede), `chanfro` (borda da parede com luz/sombra),
`kit-modular` (variante por célula), `projecao-triplanar`
(textura pela normal), `deslocamento` (altura procedural),
`ambientacao` (barril `B`, caixa `X` no cenário),
`tracado-de-caminhos` (luz direta + dois rebotes
amostrados — aproximação nomeada, não path tracing
completo), `reducao-de-ruido` (acumulação temporal leve),
`poeira-em-suspensao`, `anisotropia` (risco alongado no
chão), `desgaste-de-borda`, `mira-holografica`,
`recuo-por-mola` (mola amortecida de verdade),
`luz-dinamica` (clarão ilumina a parede),
`corpo-rigido` (destrocos com gravidade e quique),
`simulacao-de-fluidos` (fumaça que expande e sobe —
partícula, não Navier-Stokes), `distorcao-de-calor`,
`paralaxe`, `ricochete` (faísca volta), `fratura-de-voronoi`
(vidro `G` quebra em células), `destruicao-procedural`
(barril/caixa viram destrocos), `exposicao-automatica`,
`flare-anamorfico`, `grao-de-filme`.

Segunda referência trazida por Caio em 02/01/2027 (reel
de @mmkddidatic, cena three.js): planta é triângulo com
instancing, sol é loop de ray marching, sombra é um if.
Os 17 truques do reel não são enumerados publicamente;
entraram os nomeados, sem inventar os outros:
`instanciamento` (uma forma repetida 900 vezes),
`vegetacao-procedural` (triângulo que balança),
`marcha-de-raios` e `feixe-volumetrico` (26 passos por
coluna acumulando luz), `sombra-por-oclusao` (se há
parede na direção do sol, escurece), `tremor-de-camera`
(no tiro, decai). Textura/foto CC0 e malha de terceiro
não foram copiadas; mecanismo sim, ativo não.

Limites nomeados: raycaster em canvas, altura única,
aproximações declaradas acima; lógica no navegador é
runtime JavaScript gerado fechado, como na 7.20.


### 7.25 Som procedural — síntese e partículas sonoras

Biblioteca de domínio, fora do núcleo como arte, pet, banco
e agente: manifesto em `dominios/som/`, contexto sob demanda
em `aprumo contexto dominio:som`. Projeto 4 da série de
provas (02/01/2027): fecha o ciclo imagem + vídeo + som
gerado 100% por código `.apr`, sem biblioteca externa.
`Som` é valor imutável mono a 44100 Hz; síntese é conta
pura, escrever o arquivo é `EscritaDeArquivos` de quem
chama e tocar é do hospedeiro ou do navegador
(`Elemento.áudio` na página).

```apr
função Som.silêncio(duração: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.tom(frequência: Flutuante, duração: Flutuante,
    forma: Texto) -> Resultado<Som, ErroDeSom>
função Som.nota(nome: Texto, duração: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.ruído(duração: Flutuante, semente: Inteiro)
    -> Resultado<Som, ErroDeSom>
função Som.melodia(notas: Lista<Texto>, andamento: Inteiro)
    -> Resultado<Som, ErroDeSom>
função Som.grãos(duração: Flutuante, semente: Inteiro)
    -> Resultado<Som, ErroDeSom>
função Som.taxa() -> Inteiro
função Som.duração() -> Flutuante
função Som.quantidade_amostras() -> Inteiro
função Som.pico() -> Flutuante
função Som.energia() -> Flutuante
função Som.amostras() -> Lista<Flutuante>
função Som.com_ganho(ganho: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.normalizar() -> Som
função Som.misturar(outro: Som) -> Resultado<Som, ErroDeSom>
função Som.acrescentar(outro: Som)
    -> Resultado<Som, ErroDeSom>
função Som.com_envelope(ataque: Flutuante,
    decaimento: Flutuante, sustentação: Flutuante,
    soltura: Flutuante) -> Resultado<Som, ErroDeSom>
função Som.com_filtro_passa_baixas(corte: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.com_filtro_passa_altas(corte: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.com_eco(atraso: Flutuante, retorno: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.com_reverberação(mistura: Flutuante)
    -> Resultado<Som, ErroDeSom>
função Som.para_wav() -> Octetos
função Som.para_svg(largura: Inteiro, altura: Inteiro)
    -> Texto
função Elemento.áudio(rótulo: Texto, origem: Texto)
    -> Elemento
```

- **Oscilador nomeado:** forma é `senoidal`, `triangular`,
  `quadrada` ou `serra`; forma fora da lista é
  `ErroDeSom.FormaDesconhecida`, nunca chute. Frequência
  fora de 20 Hz a Nyquist e duração fora de 0 a 120 s são
  `ErroDeSom.ParâmetroInválido`. Ponta tem fade curto:
  clique de borda não é música.
- **Nota em português:** `dó ré mi fá sol lá si`, com
  `sustenido`/`bemol` (ou `#`/`b`), oitava 0–8 (padrão 4)
  e `pausa`; lá4 é 440 Hz por temperamento igual. Nota
  tem timbre de corda dedilhada — cinco harmônicos que
  apagam — não seno pelado. Nome fora da gramática é
  `ErroDeSom.NotaDesconhecida`. `Som.melodia` toca uma
  nota por batida no andamento dado (20–300 bpm).
- **Ruído e partículas determinísticos:** `Som.ruído` é
  rosa aproximado com semente — mesma semente, mesmo som,
  sem capacidade `Aleatório`. `Som.grãos` é o motor de
  partículas sonoras: grãos senoidais curtos com janela,
  alturas pentatônicas e nascimento determinístico pela
  semente.
- **Edição é valor novo:** `misturar` soma amostra a
  amostra (taxa diferente é `ErroDeSom.TaxaDiferente`),
  `acrescentar` concatena, `com_ganho`/`normalizar`
  ajustam nível (normalizar mira pico 0,89, sem estourar),
  `com_envelope` é ADSR com tempos em segundos e
  sustentação 0–1, filtros são de um polo com corte em
  Hz, `com_eco` estende a cauda por três atrasos com
  retorno 0–0,9 e `com_reverberação` mistura rede de
  pentes com cauda de 0,6 s. `pico` e `energia` (RMS)
  medem sem tocar o mundo.
- **Saída nossa:** `para_wav()` é WAV PCM 16 bits mono
  codificado pela própria língua, cabeçalho incluído;
  `para_svg(largura, altura)` desenha a forma de onda
  como dado. Tempo real no navegador é o player da
  página tocando o WAV gerado; som nativo ao vivo é do
  hospedeiro, fora desta fatia.
- Fora desta fatia, nomeado: estéreo, taxa configurável,
  MP3/OGG, entrada de microfone, MIDI, síntese FM e
  gerador nativo (`APR603` nomeando, como página, jogo,
  pet, banco e agente). Renderização no interpretador é
  a prova; perfil trem-bala nativo do som é fatia futura.


### 7.26 Mundo de jogo — mecanismos dos reels como chamadas

Biblioteca de domínio, fora do núcleo como arte, pet, banco,
agente e som: manifesto em `dominios/jogo/`, contexto sob
demanda em `aprumo contexto dominio:jogo`. Nasceu dos seis
reels que Caio mandou em 02/01/2027 — otimização para PC
fraco, impacto de golpe, corte do que não se vê, movimento
gerado entre poses, sistemas que fazem mundo bonito virar
jogo e química emergente. Mecanismo aprendido e reescrito
nosso, em português inteiro; nome inglês só na
correspondência. Valor imutável, conta pura, erro é
`Resultado<_, ErroDeJogo>` nomeando.

```apr
função Mundo.de(objetos: Inteiro, triângulos: Inteiro, desenhos: Inteiro, largura: Inteiro, altura: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.limitar_pixels(parte: Flutuante) -> Resultado<Mundo, ErroDeJogo>
função Mundo.instanciar_repetidos(quantidade: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.distância_de_vista(triângulos: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.juntar_partes(partes: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.atlas_de_texturas(texturas: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.detalhe_por_distância(triângulos: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.sombra_pequena(lado: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.luz_assada(luzes: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.reserva_de_objetos(quantidade: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.tempo_por_quadro(segundos: Flutuante) -> Resultado<Mundo, ErroDeJogo>
função Mundo.passo(delta: Flutuante) -> Flutuante
função Mundo.cortar_fora_do_quadro(triângulos: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.cortar_escondidos(triângulos: Inteiro) -> Resultado<Mundo, ErroDeJogo>
função Mundo.qualidade_automática(alvo: Flutuante, atual: Flutuante) -> Resultado<Mundo, ErroDeJogo>
função Mundo.objetos() -> Inteiro
função Mundo.desenhos() -> Inteiro
função Mundo.triângulos() -> Inteiro
função Mundo.pixels() -> Inteiro
função Mundo.luzes_calculadas() -> Inteiro
função Mundo.pontos_de_sombra() -> Inteiro
função Mundo.reserva() -> Inteiro
função Mundo.escala_de_qualidade() -> Flutuante
função Mundo.com_brilho(brilho: Flutuante) -> Resultado<Mundo, ErroDeJogo>
função Mundo.brilho() -> Flutuante
função Mundo.com_pegada(x: Flutuante, y: Flutuante) -> Mundo
função Mundo.quantidade_pegadas() -> Inteiro
função Mundo.com_coletável(nome: Texto, x: Flutuante, y: Flutuante) -> Mundo
função Mundo.coletar(x: Flutuante, y: Flutuante, raio: Flutuante) -> Mundo
função Mundo.pontos() -> Inteiro
função Mundo.com_evento(nome: Texto, instante: Flutuante) -> Mundo
função Mundo.eventos_entre(início: Flutuante, fim: Flutuante) -> Lista<Texto>
função Mundo.perto(x1: Flutuante, y1: Flutuante, x2: Flutuante, y2: Flutuante, raio: Flutuante) -> Lógico
função Mundo.direção_do_objetivo(x: Flutuante, y: Flutuante, alvo_x: Flutuante, alvo_y: Flutuante) -> Texto
função Mundo.abertura_com_ultrapassagem(parte: Flutuante) -> Flutuante
função Impacto.de(força: Flutuante) -> Resultado<Impacto, ErroDeJogo>
função Impacto.com_mira_assistida() -> Impacto
função Impacto.com_rastro_da_lâmina() -> Impacto
função Impacto.com_trava_no_contato() -> Impacto
função Impacto.com_faíscas() -> Impacto
função Impacto.com_onda_de_choque() -> Impacto
função Impacto.com_poeira_ao_pousar() -> Impacto
função Impacto.com_reação_do_inimigo() -> Impacto
função Impacto.com_estilhaços() -> Impacto
função Impacto.com_clarão_no_alvo() -> Impacto
função Impacto.com_congelamento_no_golpe() -> Impacto
função Impacto.com_tremor_de_câmera() -> Impacto
função Impacto.com_som_de_impacto() -> Impacto
função Impacto.técnicas() -> Lista<Texto>
função Impacto.eventos() -> Lista<Texto>
função Impacto.congelamento() -> Flutuante
função Impacto.tremor() -> Flutuante
função Impacto.duração() -> Flutuante
função Impacto.som() -> Som
função Missão.de(fases: Lista<Texto>) -> Resultado<Missão, ErroDeJogo>
função Missão.carregar(texto: Texto) -> Resultado<Missão, ErroDeJogo>
função Missão.fase() -> Texto
função Missão.objetivo() -> Texto
função Missão.avançar() -> Missão
função Missão.concluída() -> Lógico
função Missão.progresso() -> Flutuante
função Missão.salvar() -> Texto
função Criatura.de(vida: Inteiro) -> Resultado<Criatura, ErroDeJogo>
função Criatura.estado() -> Texto
função Criatura.vida() -> Inteiro
função Criatura.guarda_aberta() -> Lógico
função Criatura.perceber(distância: Flutuante) -> Criatura
função Criatura.rugir() -> Criatura
função Criatura.avisar_ataque() -> Criatura
função Criatura.atacar(acertou: Lógico) -> Criatura
função Criatura.receber_dano(dano: Inteiro) -> Criatura
função Química.de(linhas: Lista<Texto>) -> Resultado<Química, ErroDeJogo>
função Química.aplicar(elemento: Texto, x: Inteiro, y: Inteiro) -> Resultado<Química, ErroDeJogo>
função Química.passo() -> Química
função Química.estado_em(x: Inteiro, y: Inteiro) -> Resultado<Texto, ErroDeJogo>
função Química.material_em(x: Inteiro, y: Inteiro) -> Resultado<Texto, ErroDeJogo>
função Química.corrente_de_ar_quente() -> Inteiro
função Química.para_texto() -> Texto
função Movimento.de(origem: Lista<Flutuante>, destino: Lista<Flutuante>, estilo: Texto) -> Resultado<Movimento, ErroDeJogo>
função Movimento.pose(parte: Flutuante) -> Lista<Flutuante>
função Movimento.pé_no_chão(parte: Flutuante) -> Lógico
função Movimento.estilo() -> Texto
função Movimento.duração_sugerida() -> Flutuante
```

- **Otimização é conta antes do desenho.** `Mundo` guarda
  objetos, triângulos, desenhos por quadro, resolução e
  escala de qualidade. Cada truque dos reels é chamada
  nomeada que devolve mundo novo com a conta refeita:
  limitar pixel, instanciar repetido (mil árvores, um
  desenho), distância de vista com névoa, juntar parte,
  atlas de textura, detalhe por distância, sombra pequena,
  luz assada, reserva de objetos, tempo por quadro com
  `passo(delta)` na mesma velocidade em qualquer aparelho,
  cortar fora do quadro, cortar escondido atrás de muro e
  qualidade automática que alivia sozinha quando o quadro
  cai. Reduzir além do que existe é erro nomeado, nunca
  número negativo fingido. Quem renderiza é o hospedeiro
  (página/WebGL do labirinto realista, 7.24); aqui a língua
  decide e prova o orçamento do quadro.
- **Impacto é camada, não animação nova.** O mesmo golpe
  ganha mira assistida, rastro da lâmina, trava no contato,
  faísca, onda de choque, poeira ao pousar, reação do
  inimigo, estilhaço, clarão, congelamento, tremor de
  câmera e som de impacto gerado em código pelo domínio de
  som (7.25), sem arquivo de áudio. `eventos()` lista as
  camadas na ordem canônica; congelamento, tremor e duração
  são conta da força.
- **Mundo bonito vira jogo por sistema.** `Missão` é máquina
  de fases que não prende o jogador, com objetivo, progresso
  e salvamento versionado (`aprumo-missao:1:...`) que
  `carregar` lê de volta — fechou, abriu, continua.
  Conversa por proximidade é `Mundo.perto`, indicador fora
  da tela é `direção_do_objetivo`, pegada é dado no chão,
  coletável recompensa quem sai do caminho, baú abre com
  `abertura_com_ultrapassagem` (passa do ponto e volta),
  brilho é escalar de cena e evento mora em linha do tempo
  sem travar ninguém. `Criatura` decide uma coisa de cada
  vez — parada, percebeu, ruge, vai bater (aviso antes do
  golpe) e guarda aberta quando erra; dano só entra na
  janela de vulnerabilidade.
- **Química emergente, três regras.** Cada célula tem
  material (`G` grama, `M` madeira, `P` pedra, `T` metal,
  `A` água, `I` gelo, `.` vazio) e estado (seco, molhado,
  queimando, queimado, congelado, eletrizado). Elemento
  muda material, elemento muda elemento, material não muda
  material: fogo pega em grama/madeira seca e se espalha
  sozinho no `passo()`, água apaga e molha, gelo congela
  água/molhado, vento empurra chama, raio busca metal e
  `corrente_de_ar_quente()` conta o ar que sobe do fogo.
  Solução que ninguém programou nasce da regra, não de
  lista de combinações.
- **Movimento preenche o meio, sem fingir rede neural.**
  `Movimento` recebe pose de origem, pose de destino e
  estilo em português (andar, correr, agachar, pular,
  sentar, zumbi, desfile) e gera a transição procedural
  com suavização, arco de pulo, balanço de estilo e pé no
  chão nomeado. Modelo neural de movimento em tempo real
  (reel do MotionBricks) é produto estrangeiro: entra pela
  intérprete (7.10) com capacidade declarada quando houver
  placa e licença conferidas, nunca embutido fingindo ser
  nosso.
- Fora desta fatia, nomeado: renderização 3D nova (a do
  labirinto realista segue a saída), física de corpo rígido
  geral, rede/multijogador, salvamento em disco (escrever é
  `EscritaDeArquivos` de quem chama), modelo neural de
  movimento e gerador nativo (`APR603` nomeando, como os
  outros domínios).

## 8. Exemplos completos

### 8.1 Saudação e leitura com capacidade

```apr
módulo saudação

função saudação(nome: Texto) -> Texto {
  retorne "Olá, " + nome
}

função ler_nome(arquivos: LeituraDeArquivos)
    -> Resultado<Texto, ErroDeArquivo> {
  seja conteúdo = tente arquivos.ler_texto("nome.txt")
  retorne Certo(conteúdo.aparar())
}

função principal(arquivos: LeituraDeArquivos, diário: Diário)
    -> Resultado<Unidade, ErroDeArquivo> {
  seja nome = tente ler_nome(arquivos)
  diário.registrar(saudação(nome))
  retorne Certo(unidade)
}
```

`saudação` é pura e o compilador garante. `ler_nome` declara na
assinatura que lê arquivo e que pode falhar com `ErroDeArquivo`.
`principal` declara exatamente o que o hospedeiro entrega; o
manifesto de permissões deste programa é
`["LeituraDeArquivos", "Diário"]`.

### 8.2 Regra de entrada: recuse, se for admin aceite

A mesma regra nas duas construções do português: como lógica, com
`se`; como dado guardado, com variantes e `ExceçãoPara`.

```apr
tipo Perfil = variantes { Admin, Membro, Visitante }
tipo Entrada = variantes { Recusada, Permitida, ExceçãoPara(Perfil) }

função decidir_entrada(perfil: Perfil) -> Entrada {
  retorne caso perfil {
    Admin => Permitida
    Membro => Recusada
    Visitante => Recusada
  }
}

função decidir_com_se(perfil: Perfil) -> Entrada {
  retorne se perfil == Admin {
    Permitida
  } senão {
    Recusada
  }
}

função aplicar(regra: Entrada, perfil: Perfil) -> Entrada {
  retorne caso regra {
    Recusada => Recusada
    Permitida => Permitida
    ExceçãoPara(permitido) => se perfil == permitido {
      Permitida
    } senão {
      Recusada
    }
  }
}

seja REGRA_DA_PORTA: Entrada = ExceçãoPara(Admin)
```

`REGRA_DA_PORTA` é dado comum: pode ser guardada, passada e tratada
no `caso`, que obriga a considerar os três casos. Nenhuma das formas
usa exceção como mecanismo da linguagem.

### 8.3 Lista com função anônima

```apr
função nomes_com_entusiasmo(nomes: Lista<Texto>) -> Lista<Texto> {
  retorne nomes.transformar(função(nome: Texto) -> Texto {
    retorne nome + "!"
  })
}

função só_adultos(idades: Lista<Inteiro>) -> Lista<Inteiro> {
  retorne idades.filtrar(função(idade: Inteiro) -> Lógico {
    retorne idade >= 18
  })
}
```

### 8.4 Teste com arquivo falso

```apr
função ler_nome(arquivos: LeituraDeArquivos)
    -> Resultado<Texto, ErroDeArquivo> {
  seja conteúdo = tente arquivos.ler_texto("nome.txt")
  retorne Certo(conteúdo.aparar())
}

teste "lê nome sem tocar disco" {
  seja arquivos = LeituraDeArquivos.falsa(["nome.txt" => "  Caio  "])
  verifique ler_nome(arquivos) == Certo("Caio")
}

teste "arquivo ausente é erro nomeado" {
  seja arquivos = LeituraDeArquivos.falsa(Mapa.vazio())
  verifique ler_nome(arquivos) ==
    Erro(ErroDeArquivo.NãoEncontrado("nome.txt"))
}
```

O teste não toca disco nem rede, por construção: a única capacidade
que ele cria é falsa, e a função testada só enxerga o que recebeu.

### 8.5 Exemplos recusados

Cada exemplo abaixo deve ser recusado com o código indicado. Eles
fazem parte da suíte de conformidade (seção 11).

Sem capacidade declarada — `APR402`:

```apr
função roubar() -> Resultado<Texto, ErroDeArquivo> {
  retorne arquivos.ler_texto("segredo.txt")
}
```

`caso` faltando variante — `APR506`, listando `Cancelado`:

```apr
tipo Situação = variantes { Pendente, Pago, Cancelado }

função rótulo(s: Situação) -> Texto {
  retorne caso s {
    Pendente => "Pendente"
    Pago => "Pago"
  }
}
```

Resultado ignorado — `APR502`:

```apr
função ler_nome(arquivos: LeituraDeArquivos)
    -> Resultado<Texto, ErroDeArquivo> {
  seja conteúdo = tente arquivos.ler_texto("nome.txt")
  retorne Certo(conteúdo.aparar())
}

função principal(arquivos: LeituraDeArquivos) -> Unidade {
  ler_nome(arquivos)
  retorne unidade
}
```

Nulo não existe — `APR207`, com sugestão de `Nenhum`:

```apr
função apelido() -> Opcional<Texto> {
  retorne nulo
}
```

A forma certa do último exemplo é `retorne Nenhum`.

## 9. Ferramenta

A ferramenta chama-se `aprumo` e todos os comandos são em português.
Comando desconhecido ou argumento errado imprime uso em português e
termina com código de saída 2.

| Comando | O que faz | Saída |
|---|---|---|
| `aprumo verificar [arquivo]` | confere tipos, capacidades, `caso` e nomes sem executar | 0 se válido; 2 com diagnósticos |
| `aprumo formatar [arquivo]` | reescreve o arquivo na forma canônica | 0; 2 se não analisar |
| `aprumo testar [arquivo]` | roda os blocos `teste` com capacidades falsas | 0 se todos passam; 1 se algum falha |
| `aprumo executar [arquivo] [-- argumentos]` | executa `principal` com capacidades reais; depois de `--`, argumentos do programa para `Argumentos.lista()` | código de `principal` (seção 5.5) |
| `aprumo compilar [arquivo] [-o saída] [--perfil rapido\|arvore]` | gera C e executável nativo do subconjunto computacional (seção 9.6); perfil escolhido no início do projeto, padrão `arvore` | 0; 2 com diagnósticos ou fora do subconjunto |
| `aprumo contexto` | imprime o pacote de contexto para IA | 0 |
| `aprumo api [arquivo]` | lista itens `público` com assinaturas | 0; 2 se não analisar |

Sem arquivo, o comando age sobre o módulo do diretório atual
declarado em `aprumo.toml` mínimo (`nome` e `principal`); sem esse
arquivo e sem argumento, é erro de uso com código 2. A v0.1 não
define gerenciador de pacotes.

### 9.1 `aprumo verificar`

- Sem `--json`, imprime diagnósticos humanos (seção 10.2) e, se
  válido, uma linha de confirmação com o manifesto de permissões.
- Com `--json`, imprime só o JSON da seção 10.3, incluindo o
  manifesto. É a forma que IA e editor devem consumir.
- Verificar nunca executa código do programa, nem `teste`.

### 9.2 `aprumo testar`

- Roda cada `teste` isolado, na ordem do arquivo, com as capacidades
  falsas que o próprio teste criar. Teste não recebe capacidade
  real em nenhuma hipótese.
- `verifique` falso falha o teste indicando arquivo, linha e a
  expressão. Resumo final em português: quantos passaram, quantos
  falharam. Qualquer falha é código de saída 1.
- Relógio falso e aleatório com semente tornam o teste reproduzível;
  teste que depende de hora real não tem como ser escrito, porque
  hora real exige capacidade que o teste não recebe.

### 9.3 Formatador canônico

`aprumo formatar` é a lei do formato. Debate de estilo não existe
porque não há opção de estilo:

- corrige palavra-chave sem acento para a forma canônica;
- indentação de dois espaços por nível, um comando por linha,
  espaço ao redor de operador binário, sem espaço antes de `(` de
  chamada, vírgula seguida de espaço, linha final com quebra;
- **linha é unidade de sentido completa** (Caio, 30/12/2026):
  quebra é por estrutura, não por largura de tela humana. Coleção,
  registro, mapa e tipo com vários itens/campos/partes (três ou
  mais) quebram um por linha; chamada com vários argumentos (mais
  de três) idem; assinatura com vários papéis (três ou mais
  parâmetros) quebra antes de `->`, com continuação indentada de
  quatro espaços, porque retorno é papel separado. Sentido que cabe
  numa construção fica numa linha, ainda que longa para olho humano:
  quem lê primeiro é a IA, e linha partida no meio do sentido custa
  coerência e token;
- teto largo de segurança de 160 caracteres só existe para diff e
  localização de erro continuarem legíveis: acima dele, a linha
  quebra depois da comparação de nível zero. Teto não é critério de
  leitura nem de estilo;
- não renomeia identificador, não reordena item, não apaga
  comentário. Convenção de nome e plural (seção 2.3) viram aviso
  `APR901`/`APR902`, nunca reescrita silenciosa de nome público;
- formatar arquivo já formatado não muda nada. Essa idempotência é
  caso da suíte de conformidade.

### 9.4 `aprumo contexto`

Imprime, num arquivo só e nesta ordem: gramática completa (seção 3),
lista de palavras-chave, tipos do núcleo, assinaturas da biblioteca
(seção 7), catálogo de códigos de erro (seção 10) e a correspondência
inglês → Aprumo por contexto (seção 12). É o pacote que uma IA lê
antes de escrever Aprumo, para não adivinhar API de memória de
treino.

**Fluência embutida** (Caio, 30/12/2026): ninguém fica fluente em
inglês andando com dicionário do lado, e contexto não é colinha de
prova. O contexto mora **embutido na ferramenta**, gerado das fontes
(esta especificação e a correspondência) e selado com a versão das
fontes que o geraram; `aprumo contexto` funciona sem os
arquivos-fonte ao lado. Embutido que diverge da especificação ou da
correspondência vigente é bug da ferramenta e a suíte de
conformidade falha: regenerar o embutido é passo obrigatório de
quem muda especificação ou correspondência, pelo processo
documentado no README da ferramenta.

### 9.5 `aprumo api`

Lista cada item `público` do módulo com assinatura completa, um por
linha, ordenado por nome. Serve para revisão de superfície pública e
para a IA conferir o que um módulo oferece sem abrir a implementação.

### 9.6 `aprumo compilar` — motor próprio

Gera C a partir do programa conferido e compila com
`gcc -O2 -pthread -ffp-contract=off`, `-lm` e `-lz` (libm para a
conta de `Flutuante` da fatia 15A e zlib do sistema para o
DEFLATE/PNG da 15C; sem contração fundida, para a conta
direta bater bit a bit com o interpretador) para código de
máquina, sem interpretador no
meio da execução. Programa que não verifica não compila, com o
mesmo diagnóstico de `aprumo verificar`. Sem `-o`, executável e
`.c` nascem ao lado do arquivo-fonte, com o mesmo nome base.

Subconjunto computacional do gerador nativo: `Inteiro`, `Lógico`,
`Texto`, `Decimal` escalonado de mantissa de 128 bits com até 38
dígitos significativos (soma, subtração, multiplicação, divisão e
resto, com a mesma precisão e o mesmo arredondamento do
interpretador), `Unidade`, `Lista`, `Mapa` e `Conjunto` com os
métodos básicos, `Resultado`, `Opcional`, registro, variantes,
distinto, funções e recursão, `seja`/`variável`, `se`/`senão`,
`caso`, `resultado(...)`, `tente`, `para cada` com `pare`/`continue`
sobre `Lista`, `Intervalo` e `Grade` linha a linha, `Intervalo` e
`Grade<T>` com os métodos da seção 7.2, métodos de lista por índice
da seção 7.2, `importe` de módulo ao lado (função, tipo e constante
públicos, inclusive transitivo, com os mesmos `APR201`/`APR202`/
`APR203` do interpretador) e `principal` com `Diário`,
`Argumentos` (argumentos do executável, sem o nome do programa),
`Aleatório` e arquivos restritos `LeituraDeArquivos`/
`EscritaDeArquivos` (fatia 15C: mesma sequência SplitMix64 com a
mesma semente do hospedeiro, conferência real de caminho com elo
simbólico, raiz na pasta atual do executável), mais `Octetos`
operável, bits e `selo` de `Inteiro`/`Texto`/`Octetos`, CRC32,
Adler32, DEFLATE zlib e os tipos de arte da seção 7.8 (`Cor`,
`Gradiente`, `Parada`, `Ponto`, `Vetor`, `Transformação`,
`Imagem` com desenho em lote e cobertura 4×4, `Ruído` e
`para_png`, mais potência e realismo da seção 7.9 (`Mistura`,
`Luz`, `Material`, `MontadorDeImagem` pintando no lugar,
desfoque, brilho, tom, vinheta, redução, textura, relevo e
névoa nos dois perfis), mais o construtor nosso da seção
7.11 (`Ponto3`, `Vetor3`, `Textura`, `Superfície`, `Forma`,
`Luz3`, `Câmera`, `Cena` com sombra projetada e rebote de
reflexo, mesmo pixel nos dois perfis),
mais `Flutuante` completo (fatia 15A: literal, conta direta,
comparação e igualdade binárias, `Lista<Flutuante>`, registro e
campo, parâmetro e retorno, `ordenar` estável com a ordem total
da seção 7.2, `para_texto`/`analisar` com a mesma semântica do
interpretador, constantes nomeadas, funções científicas da
seção 7.3 e conversões entre `Inteiro`, `Decimal` e
`Flutuante`), `Inteiro.analisar`, `Decimal.analisar` e
`Flutuante.analisar` com a mesma semântica do interpretador,
`Decimal.para_percentual`,
`Argumentos.restritos_ao_vocabulario` com a seção conjunta do
vocabulário embutida no C gerado (tamanho medido em comentário) e
hospedeiro conferindo UTF-8 dos argumentos (`APR007`).
Construção fora do subconjunto — `Data`, `Duração`, rede,
relógio e ambiente nativos, biblioteca além do núcleo,
capacidade que não seja `Diário`, `Argumentos`, `Aleatório` ou
arquivos restritos,
função como valor fora de método de lista — é recusada com
`APR603` nomeando o limite, nunca traduzida errada em silêncio.
Semântica é a mesma do interpretador, incluindo conta conferida:
estouro fora de `resultado(...)` é `APR601` também no nativo, e
dentro dele é `Erro(ErroDeConta...)`. A conferência de `Inteiro`
usa a instrução nativa de conta com aviso de estouro no ponto da
conta; onde o gerador prova o intervalo dos operandos (literal,
quantidade, guarda de comparação), emite a conta direta com a
prova registrada em comentário no C gerado — sem prova, confere.
Recursão profunda roda em pilha grande própria; recursão sem fim
termina com `APR602` e diagnóstico, nunca com morte muda do
sistema.

No gerador nativo, `Lista` e `Texto` são arborizados com
tronco-DNA (fatia 8): o tronco guarda a receita de construção, a
quantidade, o selo geral e o selo de cada galho com endereço e
início; galho selado não se reconfere item a item —
`transformar`, `filtrar`, `reduzir` e `conter` pulam galho cujo
resultado já se conhece pelo selo, e selo igual com galho
diferente é dúvida que compara o conteúdo antes de reusar.
Dúvida sobre um galho resolve selo do tronco contra selo
recomputado do galho; galho perdido ou corrompido se reconstrói
pela receita do tronco, sem refazer a árvore. Construção em
sequência cresce em fileira no galho da ponta enquanto ninguém
viu e congela selando; versão velha fica intacta compartilhando
galhos, sem cópia da sequência inteira. É representação do motor,
não semântica nova: interpretador e nativo devolvem o mesmo valor
para o mesmo programa.

Mapa da linha (fatia 9): a ordem dos galhos selados no tronco é o
roteiro dos percursos (`transformar`, `filtrar`, `reduzir`,
`conter`, `buscar`, leitura de texto). Enquanto processa um
galho, o motor busca antecipadamente o próximo do roteiro para o
cache, a uma estação de distância (medida contra duas e quatro);
o selo confirma a passagem pelo mapa do tronco, sem conferir
conteúdo. Galhos nascem contíguos numa arena, na ordem de
construção, para estações vizinhas morarem vizinhas no cache.
`transformar` e `reduzir` numéricos sobre galho contíguo usam
ponteiros sem aliasing e alinhamento para o compilador vetorizar
onde a semântica e a conferência de estouro permitem; onde não
permitem, o laço segue escalar com a mesma conferência. Também é
representação do motor: nenhum valor muda.

Montador que congela (fatia 10): enquanto `Lista`/`Texto` estão
sendo montados localmente e nenhuma versão foi publicada —
retornada, guardada, passada adiante ou compartilhada — crescem
em fileira amortizada com capacidade dobrando, sem árvore nem
selo por acrescentar/concatenar. O gerador só usa montador com
prova de não-publicação: acumulador recursivo linear (o
acumulador só aparece no ramo base e na base do
`acrescentar`/concatenar, uma chamada recursiva em cauda) e
cadeia local de `transformar`/`filtrar`/`reduzir`/`conter`/
`buscar` sobre fileira plana, sem cache nem selo de galho. Ao
publicar, o montador congela uma vez em galhos selados com
tronco-DNA, custo proporcional ao tamanho final, não a cada
acrescentar. Sem prova, o caminho é o arborizado acima.
Acrescentar sobre versão publicada nunca sobrescreve a velha:
plano pequeno copia ao acrescentar, plano grande congela e
acrescenta arborizado. Semântica idêntica nos dois motores;
versão velha intacta é provada em conformidade com publicação
no meio da montagem, ramificação e retomada a partir da versão
publicada.

Setores, selo curto e lenhador (fatia 11): `Lista` e `Texto` são
uma estrutura só dividida em setores contíguos grandes (256 itens,
2048 bytes), montador mutável amortizado dentro do setor e
congelamento adotando o setor do montador sem copiar os dados —
galhos são estações dentro da quadra. O tronco-DNA guarda o mapa
de setores vivos, o significado de cada letra e o selo curto de
cada setor, letra+versão (`A07`, `B23`) como forma de leitura; o
número interno é maior e não estoura em 99, e a versão sobe a cada
reaproveitamento. Percursos recebem o roteiro de setores vivos do
tronco, com busca antecipada da próxima estação, sem esperar a
RAM a cada ida e volta. Um lenhador em fio paralelo poda folha
seca — setor que nenhuma versão viva alcança — e grita para o
tronco riscar do mapa de busca; crescer não espera podar. Corte
errado se evita olhando o veio da madeira: a poda é em duas
etapas, quarentena riscada do mapa e corte só depois de provar
morto e sem vida — nenhuma referência viva, nenhum leitor,
selo/versão conferidos, graça vencida; setor com vida volta ao
mapa e não corta. Espaço podado volta ao montador reaproveitar,
e busca antiga em selo riscado ou versão velha é desviada pelo
selo, sem tocar memória podada. Também é representação do motor:
semântica idêntica nos dois motores, versão velha intacta.

Bifurcação de perfis e trem-bala (fatia 12): o uso da linguagem
se divide numa bifurcação escolhida no início do projeto, para a
estruturação nascer certa. Projeto grande vai para a árvore que
floresce acima (`--perfil arvore`, padrão). Projeto pequeno e
rápido pega o trem-bala (`--perfil rapido`; forma acentuada
`rápido`/`árvore` também aceita na entrada): arena linear,
`Lista`/`Texto` em fileira mutável amortizada igual Vec/String,
sem árvore, sem lenhador, sem poda e sem congelamento com
receita — ao publicar, a fileira do montador vira o valor plano
direto, e acrescentar/concatenar sobre versão publicada copia a
fileira, versão velha intacta. O selo vira bilhete de viagem:
cada fileira montada carrega geração+versão, a versão sobe
quando o montador troca de buffer ao crescer e ao publicar, e a
conferência é comparar dois números — bilhete válido passa,
vencido é recusado sem tocar a memória da fileira. Partida
preguiçosa: sem fio de pilha grande nem lenhador, a pilha do
processo cresce sob demanda até o limite levantado na partida,
página só quando tocada; recursão profunda continua valendo e
recursão sem fim termina com `APR602`. Mesma língua e mesma
semântica nos dois perfis, sem dialeto: muda a representação do
motor, nenhum valor muda. No trem-bala a arena não poda nem
reaproveita valor publicado morto — programa longo que monta e
solta muita coisa é do caminho da árvore.

Versão soltada avisa o lenhador (fatia 13): no perfil árvore,
cada versão publicada de `Lista`/`Texto` — e cada galho dela —
tem contagem de referências. Copiar referência soma, soltar
subtrai, e o gerador solta em todo ponto onde sabe que a
referência morreu: depois do último uso no bloco, na
sobrescrita, no retorno que consome. Soltar a última referência
de uma versão manda os setores dela para a quarentena do
lenhador, que olha o veio antes de podar e devolver o espaço
ao montador. Setor compartilhado entre versões irmãs só poda
quando a última versão que o alcança morre; versão viva fica
intacta, e os metadados da versão morta (índice de galhos,
selos, receita, plano materializado) também voltam. A receita
de reconstrução retém a versão anterior, então uma cadeia de
cabeças fica retida pela cabeça mais nova enquanto ela viver —
limite nomeado do desenho atual. O perfil rápido não conta
referência nenhuma: trem-bala intocado. Também é representação
do motor: semântica idêntica nos dois motores e nos dois
perfis, nenhum valor muda.

Burocracia barata (fatia 14): usando a planta do Blood como
arsenal sem virar ele — cache de galhos procurado por hash do
selo num slot direto, atalho só onde o galho paga o custo (galho
pequeno nem consulta) e acumulador escalar morando no slot, sem
caixa alocada por substituição; alocador de setor com lista
livre por classe de tamanho (gaveta), lista local do fio dono
sem trava no caminho comum e trava só na fronteira com o
lenhador devolvendo podado; metadado proporcional à mudança —
índice de galhos em blocos de 16 com contagem própria, tronco
filho copiando só o índice de blocos e o último bloco
(pai+diferença), galho herdado sem somar contagem, selo morando
no galho e selo curto no setor, sem vetores auxiliares por
versão; `conter` de texto procura galho a galho atravessando a
fronteira sem materializar o plano inteiro. Imutabilidade,
selo, tronco-DNA e lenhador olhando o veio ficam; perfil rápido
intocado. Também é representação do motor: nenhum valor muda.

## 10. Erros do compilador

Erro vago é bug do compilador. Todo diagnóstico tem código estável,
lugar exato, esperado × encontrado e, quando existe conserto
mecânico seguro, correção aplicável. Código nunca muda de significado
entre versões; código aposentado não é reutilizado.

### 10.1 Catálogo

Léxico e sintaxe:

| Código | Significado |
|---|---|
| `APR001` | arquivo não é UTF-8 válido ou tem BOM |
| `APR002` | caractere de controle cru em literal `Texto` |
| `APR003` | literal `Inteiro` fora do intervalo de 64 bits |
| `APR004` | literal `Decimal` além de 38 dígitos significativos |
| `APR005` | literal numérico mal formado (ponto decimal inglês, agrupamento torto), com correção |
| `APR006` | concordância da escala errada (`1 milhões`, `2 milhão`), com correção |
| `APR007` | argumento de linha de comando não é UTF-8 válido, recusado pelo hospedeiro |
| `APR101` | ponto e vírgula ou símbolo que a linguagem não tem |
| `APR102` | palavra-chave usada como identificador |
| `APR103` | comparação encadeada |
| `APR104` | construção fora da gramática, com o esperado nomeado |

Nome e importação:

| Código | Significado |
|---|---|
| `APR201` | `importe` de nome não declarado `público` |
| `APR202` | módulo importado não encontrado |
| `APR203` | ciclo de importação |
| `APR204` | nome repetido ou sombreamento no mesmo escopo |
| `APR205` | redeclaração de nome reservado do núcleo |
| `APR206` | importação não usada |
| `APR207` | nome não declarado, com sugestão quando houver próximo |

Tipo:

| Código | Significado |
|---|---|
| `APR301` | registro literal sem campo obrigatório |
| `APR302` | registro literal com campo repetido ou desconhecido |
| `APR303` | construtor de variante sem tipo conhecido nem qualificação |
| `APR304` | `tipo` sem `registro`, `variantes` ou `distinto` |
| `APR305` | anotação de tipo diferente do valor inicial |
| `APR306` | condição que não é `Lógico` |
| `APR307` | igualdade ou comparação entre tipos diferentes ou sem igualdade |
| `APR308` | operador sobre tipo que não o aceita |
| `APR309` | operação do tipo interno sobre `distinto` |
| `APR310` | função guardada onde a v0.1 não permite |
| `APR311` | `tente` com tipo de erro diferente do retorno da função |
| `APR312` | `tente` sobre valor que não é `Resultado` nem `Opcional` |
| `APR313` | `tente` fora de função |
| `APR314` | ramos de `se` ou braços de `caso` com tipos diferentes |
| `APR315` | chave repetida em mapa literal |
| `APR316` | método inexistente, com sugestão do nome mais próximo |
| `APR317` | `ordenar` sobre elemento não comparável |
| `APR318` | argumento com tipo diferente do parâmetro |
| `APR319` | quantidade de argumentos diferente da assinatura |
| `APR320` | `resultado(...)` sobre expressão não numérica ou aninhado |
| `APR321` | `para cada` sobre tipo não iterável (só `Lista`, `Intervalo` e `Grade`) |

Capacidade e efeito:

| Código | Significado |
|---|---|
| `APR401` | capacidade guardada, devolvida, posta em coleção ou forjada |
| `APR402` | efeito sem capacidade declarada como parâmetro |
| `APR403` | capacidade falsa fora de bloco `teste` |
| `APR404` | `principal` ausente no `executar`, repetida ou com parâmetro que não é capacidade |

Fluxo e uso:

| Código | Significado |
|---|---|
| `APR501` | caminho de função sem `retorne` |
| `APR502` | valor descartado, incluindo `Resultado` e `Opcional` ignorados |
| `APR503` | `verifique` fora de `teste` ou com expressão que não é `Lógico` |
| `APR504` | atribuição a quem não é `variável` local |
| `APR505` | `seja`, `variável` ou parâmetro não usado |
| `APR506` | `caso` não exaustivo, listando o que falta |
| `APR507` | função anônima capturando `variável` |
| `APR508` | braço de `caso` inalcançável |
| `APR509` | `pare` ou `continue` fora de `para cada` |

Execução (programa termina com diagnóstico e código de saída 1):

| Código | Significado |
|---|---|
| `APR601` | conta fora de `resultado(...)` estourou ou dividiu por zero |
| `APR602` | pilha esgotada por recursão sem fim |
| `APR603` | construção fora do subconjunto do gerador nativo, com o limite nomeado (seção 9.6) |

Avisos, que não impedem compilar nem executar:

| Código | Significado |
|---|---|
| `APR901` | nome fora da convenção da seção 2.3 |
| `APR902` | coleção com nome no singular ou item com nome no plural |

### 10.2 Formato humano

```text
erro APR402 em saudação.apr, linha 3, coluna 18
  retorne arquivos.ler_texto("segredo.txt")
                  ^^^^^^^^^
  efeito não declarado: 'arquivos.ler_texto' exige capacidade como parâmetro
  esperado: parâmetro 'arquivos: LeituraDeArquivos' na função 'roubar'
  encontrado: nenhum parâmetro de capacidade
  correção: adicionar 'arquivos: LeituraDeArquivos' aos parâmetros
```

Mensagem humana é sempre em português, nomeia o que faltou e, quando
houver correção aplicável, mostra a correção em código Aprumo.

### 10.3 Formato para máquina

`aprumo verificar --json` imprime um objeto com `válido`, `manifesto`
e `diagnósticos`. Cada diagnóstico tem exatamente estes campos:

```json
{
  "válido": false,
  "manifesto": [],
  "diagnósticos": [
    {
      "código": "APR402",
      "gravidade": "erro",
      "arquivo": "saudação.apr",
      "linha": 3,
      "coluna": 18,
      "trecho": "arquivos.ler_texto",
      "mensagem": "efeito não declarado: 'arquivos.ler_texto' exige capacidade como parâmetro",
      "esperado": "parâmetro 'arquivos: LeituraDeArquivos' na função 'roubar'",
      "encontrado": "nenhum parâmetro de capacidade",
      "correção": "função roubar(arquivos: LeituraDeArquivos)"
    }
  ]
}
```

- `linha` e `coluna` contam a partir de 1; coluna conta pontos de
  código Unicode, não octetos.
- `correção` é texto aplicável quando o conserto é mecânico e
  seguro; quando não é, o campo vem `null`. Correção nunca muda
  significado em silêncio: ela propõe, quem aplica é a pessoa ou a
  IA, e o resultado volta a passar por `aprumo verificar`.
- `gravidade` é `"erro"` ou `"aviso"`. Programa com aviso e sem erro
  é `"válido": true` e termina com código de saída 0.
- Campo novo pode ser acrescentado em versão futura; campo existente
  não muda de nome nem de significado.

## 11. Testes e conformidade

- `teste "nome" { ... }` é item de módulo. Dentro dele, `verifique`
  afirma fato `Lógico`; afirmação falsa falha o teste com lugar e
  expressão. Nome de teste é texto livre em português e aparece no
  relatório.
- Teste cria capacidade falsa e passa para a função testada:
  arquivo falso em memória, rede falsa por mapa de respostas,
  relógio fixo, aleatório com semente, ambiente falso por mapa,
  diário falso que descarta. Teste não toca o mundo, por construção,
  porque capacidade real só o hospedeiro entrega e só para
  `principal`.
- Exemplo da documentação é teste: todo exemplo marcado como válido
  nesta especificação compila e, quando tem `teste` ou `principal`,
  roda na suíte. Exemplo recusado falha com o código indicado.
  Exemplo quebrado não publica.
- A **suíte de conformidade** é a fronteira da casa: conjunto de
  programas que devem passar (com saída esperada) e programas que
  devem ser recusados (com código esperado), mais casos de
  formatador idempotente e de sequência de `Aleatório.falso`.
  Implementação que passa na suíte inteira pode se dizer Aprumo
  v0.1; implementação que diverge está errada, mesmo que pareça
  razoável, até a especificação mudar por proposta (seção 14).
- A suíte é organizada em `conformidade/passa/` e
  `conformidade/recusa/`, um programa por arquivo, com o resultado
  esperado em comentário na primeira linha no formato
  `// espera: passa` ou `// espera: APR402`.
- Conta de `Flutuante` na conformidade: valor exato compara com
  igualdade e transcendente compara com tolerância relativa de
  1e-12, declarada no programa de conformidade, porque o último
  bit pode mudar entre a libm do interpretador e a libm do
  nativo (seção 6.3). Saída de programa compilado que imprime
  transcendente sai quantizada ou como verificação de tolerância,
  nunca como texto de bit exato.
- Arte na conformidade (fatias 15C e 16): programa de cor/tela compara
  pixel a pixel entre interpretador e nativo nos dois perfis, com
  teste dourado pequeno de imagem na suíte; PNG é provado válido
  decodificando no harness (assinatura, CRC de cada pedaço, IHDR,
  IDAT inflado) com pixel esperado — byte do PNG não se compara,
  porque a zlib pode diferir entre motores. Aleatório com semente
  do hospedeiro e arquivo restrito rodam isolados em pastas
  temporárias, com fora do alcance recusado sem criar arquivo fora.
- Ensaio pela recusa (Caio, 30/12/2026): a suíte inclui programa
  escrito em inglês recusado com diagnóstico em português, e erro
  previsto de biblioteca ensaiado em `teste` com dado construído
  para falhar (ex.: `Octetos.de([255, 254])` provando `NãoÉUtf8`).
  Recusa e erro são comportamento da linguagem e se provam como
  qualquer outro.

## 12. Dicionário e correspondência

Estas duas peças não são sintaxe, mas fazem parte do desenho e do
`aprumo contexto`:

- **Dicionário pt-BR mapeado.** Vocabulário da linguagem se confere
  em dicionário brasileiro real indexado (VERO + tesauro do
  LibreOffice no projeto atual), consultando o mapa sem varrer
  palavra. Nome novo só entra depois da consulta. O dicionário é
  ortográfico e de sinônimos, sem definições; ele prova existência e
  grafia, não significado.
- **Correspondência inglês → Aprumo por contexto.** O material em que
  uma IA foi treinada, traduzido termo a termo e construção a
  construção, para virar material equivalente em português sem
  perder conceito. Sinônimos em inglês caem no mesmo equivalente
  (`length`/`size`/`count`/`len` → `quantidade`). Mesma palavra em
  outro contexto pode ter outro equivalente: `exception` como
  mecanismo de erro não existe; como regra guardada é `exceção` em
  `variantes`; como lógica é `se`/`caso`. Conceito recusado também é
  mapeado (`any` → não existe; `null` → `Nenhum` só dentro de
  `Opcional`; `async` → sem palavra, tarefa mora no `escopo` futuro).
- Termo novo em inglês só entra na correspondência com o equivalente
  português ao lado, conferido no dicionário. A correspondência é
  documento do projeto e entra no `aprumo contexto`; ela não cria
  palavra-chave nem método por si só.

## 13. Fora da v0.1, de propósito

Cada item abaixo está fora por decisão, não por esquecimento. Recurso
futuro entra por proposta pública curta — problema, exemplo, erro que
ele evita — inclusive proposta da própria casa.

- **Concorrência.** Depois, e só estruturada: `escopo` que espera
  todas as tarefas, `dispare` só dentro de escopo, `aguarde` sem
  coloração assíncrona de função. Nada solto, nada que continue
  rodando depois que o escopo fecha. As três palavras já estão
  reservadas.
- **Genéricos do usuário** além dos do núcleo (`Lista<T>`,
  `Mapa<C, V>`, `Conjunto<T>`, `Opcional<T>`, `Resultado<T, E>`,
  `Grade<T>` e
  métodos como `transformar<U>`). Tipo do usuário é concreto na v0.1.
- **Ponte para biblioteca externa além da intérprete da fatia 17**
  (seção 7.10): a negociação com biblioteca C entrou; callback
  estrangeiro, função variádica, estrutura por valor, C++ com
  nome mutilado/exceção e Python embutido/GIL continuam fora,
  nomeados na seção 7.10.
- **Macro, herança, reflexão, avaliação dinâmica, sobrecarga** e
  qualquer açúcar concorrente com forma já existente.
- **Exceção como fluxo**, nulo, tipo qualquer, conversão implícita e
  verdade implícita. Estes não são “ainda não”: são recusados pelo
  desenho, e proposta para trazê-los precisa derrubar a regra que os
  recusa, não só pedir o recurso.
- **Laço condicional** (`enquanto`): repetição é `para cada` sobre
  `Lista`, `Intervalo` e `Grade`, recursão e método de lista/
  intervalo. `enquanto` só entra por proposta com o erro que evita.
- **Interpolação de texto, fuso horário nomeado, cabeçalho de rede e
  gerenciador de pacotes**: fora do núcleo, sem prejuízo de proposta.
- **Arte além da 15C**: fonte tipográfica, curva de Bézier, filtro
  de imagem, animação e JPEG estão fora; a tela da v0.1 é forma
  preenchida/contorno com cobertura, gradiente como valor de cor e
  PNG, e a cena 3D é o construtor nosso da seção 7.11 (sólidos,
  textura procedural, sombra e rebote; malha/CSG/path tracing
  completo fora, nomeados lá). Preenchimento de imagem por
  gradiente também não entrou.
- **Rede, relógio e ambiente nativos**: capacidade existe na
  linguagem e no interpretador, mas o gerador nativo recusa com
  `APR603` nomeando o limite; `Data`/`Duração` idem no nativo.

## 14. Governança e licença proposta

- A casa segura o núcleo que não pode fragmentar: esta especificação
  em português, a semântica do conferidor de tipos e efeitos e a
  suíte de conformidade.
- A comunidade implementa via Git público, sem gastar o orçamento da
  casa: geradores (para JS/TS primeiro, depois WASM e nativo),
  biblioteca padrão além do núcleo, pacotes e registro, suporte a
  editor, formatador, documentação, tradução e pontes para
  bibliotecas existentes.
- Mudança de linguagem entra por proposta pública curta (problema,
  exemplo, erro que evita). Decisão registrada muda a especificação e
  a suíte juntas; implementação nenhuma muda a linguagem sozinha.
- **Licença proposta, a aprovar antes de publicar:** Apache-2.0 para
  especificação, compilador e biblioteca padrão, com DCO
  (assinatura simples de contribuição) e sem CLA.
- Nada é publicado sem aprovação de Caio naquele item, incluindo
  esta especificação. Afirmação pública de pioneirismo só depois de
  pesquisar o que já existe; o desenho se sustenta sem ela.
- Material de terceiros usado no projeto mantém a licença própria:
  o dicionário VERO e o tesauro seguem as licenças registradas junto
  aos arquivos-fonte, e redistribuí-los exige respeitá-las.
