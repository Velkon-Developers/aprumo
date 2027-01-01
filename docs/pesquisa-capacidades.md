# Aprumo multimodal — pesquisa de capacidades por linguagem

Pesquisa pedida pelo mantenedor em 31/12/2026: olhar o que cada
linguagem entrega, o mecanismo de baixo que sustenta a
entrega, e traduzir a capacidade para a Aprumo em português —
sem importar a língua estrangeira, sem sinônimo concorrente e
sem contornar falta em silêncio. Fontes são as oficiais de
cada projeto (lista no fim). Proposta aqui não é decisão
aprovada: fatia só entra com o sim do mantenedor, especificação,
correspondência e contexto juntos.

## Régua da tradução

- Um conceito, um nome só, em português inteiro. Inglês é
  camada de correspondência (`dicionario/correspondencia.json`),
  nunca vocabulário do programa.
- Capacidade é parâmetro: disco, rede, relógio, aleatório e
  ambiente só existem se entrarem na assinatura. Função sem
  capacidade é pura.
- Erro esperado é valor (`Resultado`/`Opcional`, `caso`
  exaustivo). Sem nulo solto, sem exceção de fluxo, sem tipo
  qualquer, sem conversão implícita.
- Imutável por padrão; `variável` só local. Nada implícito,
  uma forma canônica.
- Mecanismo se traduz, superfície não se copia: o que entra é
  a capacidade como dado conferido da casa (foi assim com a
  página web da seção 7.16), não HTML/JS/SQL solto no programa.
- Recusado por desenho não é "ainda não": macro, herança,
  reflexão, avaliação dinâmica, exceção como fluxo, nulo,
  tipo qualquer e conversão implícita não entram.

## O que já entrou nesta leva

A fatia web (especificação 7.16) traduziu HTML, CSS e o
JavaScript do navegador como dado: `Página`, `Elemento`
(estrutura semântica, formulário rotulado, código escapado,
vídeo com controles), `Estilo` (tema como `Cor`, regra de
classe conferida, layout responsivo gerado) e `Interação`
(construtor fechado que gera o ouvinte de evento, sem
JavaScript livre). `capacidades/pagina.apr` é a página de
apresentação da Aprumo nascida nela mesma, gerando
`pagina.html` ao lado do programa.

## Por linguagem

### JavaScript (ECMAScript + hospedeiro web)

- **Capacidade:** rodar em qualquer navegador, reagir a evento
  de interface, buscar dado sem recarregar, montar página
  dinâmica.
- **Mecanismo de baixo:** a língua é ECMAScript; DOM, evento,
  `fetch` e temporizador são APIs do hospedeiro, não da língua.
  Um agente só, laço de eventos com fila de tarefas e
  microtarefas; promessa é valor futuro encadeável; módulo é
  arquivo com importação/exportação declarada.
- **Tradução Aprumo:** evento de interface já entrou como
  `Interação` fechada (7.16). Promessa/futuro vira `aguarde`
  sobre valor futuro sem coloração da função (palavra
  reservada); busca de rede vira capacidade de rede passada
  como parâmetro, devolvendo `Resultado`.
- **Já temos:** interação gerada, módulo (`importe`), função
  como valor no núcleo, texto/lista/mapa fortes.
- **Falta:** `aguarde` real, capacidade de rede no navegador e
  no servidor, componente com estado reativo.
- **Fatia proposta:** rede como capacidade (`Rede` com
  `buscar` devolvendo `Resultado<Octetos, ErroDeRede>`) e
  depois estado reativo de página sobre `Elemento`.

### TypeScript

- **Capacidade:** JavaScript com tipo conferido antes de rodar,
  sem custo em execução.
- **Mecanismo de baixo:** tipos estruturais apagados na
  emissão; estreitamento por guarda; união discriminada;
  genéricos; tipos utilitários derivados de outros tipos.
- **Tradução Aprumo:** união discriminada já é variante com
  `caso` exaustivo; estreitamento já é o `caso`/`se` conferido;
  tipo derivado vira `distinto` e registro nomeado. Tipo
  apagado não se copia: na Aprumo o tipo é da língua e o
  gerador nativo usa o desenho, não apaga e torce.
- **Já temos:** variantes, distinto, registro, conferência
  estática total, erro nomeado com correção.
- **Falta:** genéricos do usuário além do núcleo — fora por
  decisão registrada (seção 13), não por esquecimento.
- **Fatia proposta:** nenhuma nova; revisitar genéricos só se
  o mantenedor reabrir a decisão.

### HTML

- **Capacidade:** documento semântico que qualquer navegador,
  leitor de tela e buscador entende; formulário com validação
  nativa; widget sem script (`details`, `dialog`).
- **Mecanismo de baixo:** árvore de elementos com significado
  (cabeçalho, navegação, conteúdo principal, artigo), atributo
  como dado, controle de formulário com tipo e validação do
  próprio navegador.
- **Tradução Aprumo:** entrou na 7.16 — `Elemento.cabeçalho/
  navegação/conteúdo_principal/seção/cartão/formulário/campo`
  com rótulo ligado, texto escapado e destino perigoso
  recusado na geração.
- **Já temos:** estrutura semântica, formulário rotulado,
  imagem com alternativo obrigatório, código, vídeo.
- **Falta:** tabela, diálogo/modal, detalhes expansível,
  imagem responsiva com tamanhos, validação além do tipo do
  campo.
- **Fatia proposta:** `Elemento.tabela(cabeçalho, linhas)` e
  `Elemento.detalhes(título, filhos)` como dado, mesma régua.

### CSS

- **Capacidade:** layout responsivo, tema, estado visual,
  animação declarada, sem script.
- **Mecanismo de baixo:** cascata com especificidade, caixa,
  flexível em uma dimensão, grade em duas, consulta de mídia,
  variável de tema, movimento reduzido respeitado.
- **Tradução Aprumo:** entrou na 7.16 — `Estilo` como dado
  conferido, tema como valor `Cor`, grade que se rearranja,
  quebra de tela estreita e `prefers-reduced-motion` gerados.
  Propriedade continua nomeada como na saída (`font-size`)
  porque é o vocabulário do CSS gerado; o mecanismo traduzido
  é estilo como dado, não cada propriedade.
- **Já temos:** tema claro/escuro, grade responsiva, foco
  visível, classe e estilo por elemento.
- **Falta:** apelido português por propriedade, animação
  declarada, fonte externa, consulta de contêiner.
- **Fatia proposta:** animação declarada como dado
  (`Animação` com duração e curva nomeadas) gerando
  `@keyframes` conferido.

### WebAssembly

- **Capacidade:** código compilado rápido e portável dentro do
  navegador e fora dele, com fronteira segura.
- **Mecanismo de baixo:** módulo binário validado, memória
  linear isolada, importação/exportação tipada, instanciação
  pelo hospedeiro; sem acesso ambiente — tudo entra por
  importação declarada, que é exatamente a régua de capacidade
  da casa.
- **Tradução Aprumo:** gerador Aprumo→WASM como irmão do
  gerador Aprumo→C, com o mesmo manifesto de capacidades
  virando importações declaradas.
- **Já temos:** gerador nativo para C com dois perfis, manifesto
  de capacidades, motor próprio.
- **Falta:** gerador WASM inteiro; página gerada ainda não roda
  lógica Aprumo no navegador (só interação fechada).
- **Fatia proposta:** subconjunto do motor compilando para
  WASM com prova de saída idêntica, como foi o C.

### PHP

- **Capacidade:** página dinâmica no servidor com o mínimo de
  cerimônia; formulário, sessão e banco no mesmo arquivo.
- **Mecanismo de baixo:** requisição entra, programa roda,
  resposta sai; tipos nominais com união/interseção, classe/
  interface/trait/enum, gerador com `yield`.
- **Tradução Aprumo:** servidor como capacidade com rota
  declarada devolvendo `Página` (dado), nunca texto HTML
  montado na mão; sessão como valor com dono, não global.
- **Já temos:** `Página` como dado, variantes (enum com
  conteúdo), registro, erro como valor.
- **Falta:** servidor HTTP, rotas, sessão, banco, gerador/
  fluxo preguiçoso.
- **Fatia proposta:** `Servidor` como capacidade mínima —
  rota nomeada, pedido como registro tipado, resposta
  `Página` ou `Resultado` de erro.

### Python

- **Capacidade:** escrever rápido qualquer coisa: script,
  dado, automação, biblioteca para tudo.
- **Mecanismo de baixo:** dinâmico com estruturas e classes,
  geradores, `asyncio` com laço de eventos, anotação de tipo
  opcional conferida por ferramenta externa.
- **Tradução Aprumo:** a velocidade de escrita vira fluência
  embutida (`aprumo contexto`, forma canônica, biblioteca do
  núcleo forte); o dinâmico não entra — tipo é da língua.
  Gerador vira `fluxo` proposto com cancelamento nomeado.
- **Já temos:** interpretador, biblioteca núcleo, conta de
  verdade, imagem/vídeo/fonte, intérprete estrangeira para
  negociar biblioteca pronta.
- **Falta:** fluxo preguiçoso, pacote/registro de biblioteca,
  `aguarde` real.
- **Fatia proposta:** `fluxo` sobre lista/intervalo com
  produção sob demanda e cancelamento como valor.

### C# (.NET)

- **Capacidade:** aplicação completa tipada: web, desktop,
  jogo, com biblioteca enorme e ferramenta madura.
- **Mecanismo de baixo:** IL na CLR com JIT/AOT, registro
  imutável, casamento de padrão, LINQ (consulta como
  expressão), `async/await`, anulável conferido.
- **Tradução Aprumo:** registro e padrão já são da casa;
  consulta sobre coleção já é `transformar/filtrar/reduzir`;
  anulável já é `Opcional` sem nulo. `async` vira `aguarde`
  sem coloração.
- **Já temos:** registro, variantes, `caso`, coleções com
  operação nomeada, gerador nativo.
- **Falta:** `aguarde`, reflexão (recusada), pacote.
- **Fatia proposta:** a mesma do JavaScript/Python —
  concorrência estruturada, abaixo.

### Java (JVM)

- **Capacidade:** sistema grande e longevo, biblioteca e
  ecossistema, concorrência em escala.
- **Mecanismo de baixo:** bytecode na JVM com JIT; registro,
  classe selada (variante fechada), casamento de padrão, fio
  virtual barato e concorrência estruturada.
- **Tradução Aprumo:** classe selada já é variante; fio virtual
  vira `dispare` dentro de `escopo` (reservados), com dono e
  fim garantido — concorrência estruturada, nunca fio solto.
- **Já temos:** variantes fechadas, registro, manifesto de
  capacidade como fronteira.
- **Falta:** `escopo`/`dispare`/`aguarde` reais, canal,
  supervisão.
- **Fatia proposta:** concorrência estruturada mínima —
  `escopo` com `dispare` e `aguarde`, canal tipado, erro do
  filho como `Resultado` do pai.

### Go

- **Capacidade:** serviço de rede simples e rápido de escrever,
  binário único, concorrência sem cerimônia.
- **Mecanismo de baixo:** goroutine barata, canal como
  comunicação, `select`, interface implícita pequena,
  composição sem herança, erro como valor devolvido.
- **Tradução Aprumo:** erro como valor já é a casa; composição
  sem herança já é a casa; goroutine/canal viram
  `dispare`/canal tipado dentro de `escopo` com dono — o que
  o Go deixa solto, a Aprumo amarra no escopo. Interface
  implícita vira contrato declarado proposto, conferido pelo
  nome, sem herança.
- **Já temos:** erro como valor, composição, binário nativo.
- **Falta:** canal, `dispare` real, contrato declarado,
  servidor de rede.
- **Fatia proposta:** junto da concorrência estruturada do
  Java/Elixir — uma fatia só, três fontes.

### Ruby

- **Capacidade:** escrever expressivo e rápido, web com Rails,
  bloco como cidadão de primeira classe.
- **Mecanismo de baixo:** bloco/closure em tudo, módulo como
  mistura (mixin), fibra cooperativa com agendador,
  metaprogramação (definir método em execução).
- **Tradução Aprumo:** bloco já é função anônima nomeada nas
  coleções; mistura vira contrato declarado proposto, sem
  herança; fibra vira `aguarde` cooperativo. Metaprogramação
  é recusada por desenho.
- **Já temos:** função anônima nas coleções, módulo de arquivo.
- **Falta:** contrato declarado, `aguarde`.
- **Fatia proposta:** contrato/capacidade declarada sem
  herança, provado em coleção e em página.

### Rust

- **Capacidade:** desempenho de C sem coletor de lixo e sem
  erro de memória, concorrência segura.
- **Mecanismo de baixo:** posse (ownership), empréstimo
  conferido, tempo de vida, trait como contrato, sem GC.
- **Tradução Aprumo:** a Aprumo já é imutável por padrão e
  versão compartilha setor (perfil árvore) — posse explícita
  só onde houver recurso com dono (arquivo aberto, conexão):
  `posse` proposto como capacidade com fechamento garantido
  pelo escopo. Trait vira contrato declarado proposto.
- **Já temos:** imutabilidade, versão compartilhada, medição
  contra Rust no cenário grande (86,5 ms contra 780,1 ms,
  mesma memória, um cenário só).
- **Falta:** recurso com dono e fechamento garantido, contrato
  declarado.
- **Fatia proposta:** `posse` mínima sobre arquivo/conexão,
  com prova de fechamento em erro.

### Kotlin

- **Capacidade:** Android e servidor com segurança de nulo e
  concorrência legível.
- **Mecanismo de baixo:** nulo conferido no tipo, classe de
  dado, classe selada, corrotina em biblioteca (não na língua),
  `when` exaustivo.
- **Tradução Aprumo:** nulo conferido já é `Opcional` sem nulo;
  selada já é variante; `when` já é `caso`. Corrotina em
  biblioteca confirma o desenho: `aguarde` como capacidade/
  biblioteca, sem colorir a função.
- **Já temos:** `Opcional`, variantes, `caso` exaustivo.
- **Falta:** `aguarde` real, alvo Android direto.
- **Fatia proposta:** concorrência estruturada (mesma fatia);
  Android via gerador nativo quando houver demanda nomeada.

### Scala 3

- **Capacidade:** funcional e orientado a objeto na JVM, tipo
  expressivo sem custo.
- **Mecanismo de baixo:** enum como tipo algébrico, tipo opaco
  sem custo em execução, `given`/`using` (evidência implícita
  declarada), união/interseção de tipos.
- **Tradução Aprumo:** enum já é variante; tipo opaco já é
  `distinto`; evidência implícita não entra — capacidade é
  parâmetro explícito, sempre. União de tipos vira variante
  nomeada, nunca união solta.
- **Já temos:** variantes, distinto, capacidade explícita.
- **Falta:** nada novo desta fonte além de contrato declarado.
- **Fatia proposta:** nenhuma própria; contrato declarado
  cobre o que o Scala entrega aqui.

### Elixir (OTP)

- **Capacidade:** sistema que não cai: milhões de processos
  leves, tolerância a falha, atualização sem parar.
- **Mecanismo de baixo:** processo isolado com caixa de
  mensagens, casamento de padrão na recepção, supervisor que
  reinicia filho que falhou, dado imutável.
- **Tradução Aprumo:** processo vira ator dentro de `escopo`
  com caixa tipada; supervisor vira política declarada de
  reinício com limite nomeado; falha do filho é valor para o
  pai, não queda do programa.
- **Já temos:** imutabilidade, padrão exaustivo, erro como
  valor.
- **Falta:** ator/caixa/supervisão inteiros.
- **Fatia proposta:** depois da concorrência estruturada,
  supervisão mínima com reinício limitado e provado.

### Dart

- **Capacidade:** interface multiplataforma (Flutter) com uma
  língua só, recarga rápida.
- **Mecanismo de baixo:** nulo sólido conferido, `Future`/
  `Stream` sobre laço de eventos, isolate com memória separada
  e mensagem (sem memória compartilhada).
- **Tradução Aprumo:** isolate confirma ator com caixa tipada
  e nada compartilhado; `Stream` vira `fluxo` proposto;
  interface declarativa já é `Elemento` como dado na web.
- **Já temos:** página como dado, `Opcional` sem nulo.
- **Falta:** fluxo, ator, alvo de interface nativa.
- **Fatia proposta:** `fluxo` com cancelamento (mesma do
  Python) antes de qualquer alvo novo.

### GraphQL

- **Capacidade:** cliente pede exatamente o dado que precisa,
  um ponto só, esquema como contrato.
- **Mecanismo de baixo:** esquema tipado, consulta/mutação/
  assinatura, fragmento, variável, introspecção, resolvedor
  por campo.
- **Tradução Aprumo:** consulta tipada sobre registro/variante
  da casa, gerada do tipo — nunca texto de consulta solto;
  assinatura vira `fluxo` de valor tipado.
- **Já temos:** registro/variante tipados, `aprumo api` como
  contrato legível da biblioteca.
- **Falta:** consulta tipada inteira, servidor para servi-la.
- **Fatia proposta:** depois do servidor mínimo: consulta
  como dado conferido contra o tipo, resposta como registro.

### JSON / XML

- **Capacidade:** trocar dado com qualquer sistema do mundo.
- **Mecanismo de baixo:** JSON tem seis tipos, objeto sem
  ordem, número com limite de interoperabilidade (2^53), sem
  comentário nem data; XML é árvore de elemento/atributo/
  espaço de nome/texto misto, tudo texto até um esquema
  conferir.
- **Tradução Aprumo:** leitura/escrita tipada sobre registro,
  variante, `Mapa` e `Lista` — analisar devolve
  `Resultado<T, ErroDeAnálise>`, nunca mapa solto de qualquer;
  número grande não perde precisão em silêncio.
- **Já temos:** `ErroDeAnálise`, registro/variante, `Octetos`,
  texto forte.
- **Falta:** JSON/XML tipados inteiros.
- **Fatia proposta:** JSON tipado primeiro (é o que o mundo
  fala), XML depois se houver demanda nomeada.

### YAML

- **Capacidade:** configuração legível por gente, sem aspas e
  sem chave em tudo.
- **Mecanismo de baixo:** serialização legível com coleção e
  escalar, âncora/alias para reusar trecho, etiqueta e esquema
  de resolução que decide o tipo do escalar — fonte clássica
  de surpresa (`on` virando lógico).
- **Tradução Aprumo:** configuração como registro tipado em
  Aprumo mesmo, ou leitura tipada com esquema declarado;
  âncora implícita e resolução surpresa não entram.
- **Já temos:** registro tipado, constante de módulo, mapa
  literal conferido.
- **Falta:** leitura YAML tipada, se um dia fizer falta.
- **Fatia proposta:** nenhuma agora; configuração da casa
  continua registro Aprumo conferido.

## Ordem proposta das fatias (para o mantenedor julgar)

1. **Concorrência estruturada** (`escopo`/`dispare`/`aguarde`,
   canal tipado) — destrava Java, Go, Kotlin, C#, JS, Python
   e prepara Elixir/Dart.
2. **JSON tipado** — destrava troca com o mundo inteiro.
3. **Servidor mínimo** (rota, pedido tipado, resposta
   `Página`) — destrava PHP/Go/GraphQL.
4. **Fluxo com cancelamento** — Python, Dart, assinatura.
5. **Contrato declarado sem herança + posse de recurso** —
   Rust, Go, Ruby, Scala.
6. **Gerador WASM** do subconjunto — página com lógica Aprumo
   no navegador.
7. **Supervisão de ator** e **consulta tipada** — Elixir e
   GraphQL, sobre as anteriores.

## Fontes oficiais principais

- JavaScript/MDN: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model e https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Language_overview
- TypeScript: https://www.typescriptlang.org/docs/handbook/
- HTML/WHATWG: https://html.spec.whatwg.org/dev/form-control-infrastructure.html
- CSS/W3C: http://www.w3.org/Style/CSS/current-work.html (flexível: https://www.w3.org/TR/css-flexbox-1/ · grade: https://www.w3.org/TR/css-grid-1/ · mídia: https://www.w3.org/TR/mediaqueries-4/ · caixa: https://www.w3.org/TR/css-box-3/)
- WebAssembly: https://webassembly.github.io/spec/core/bikeshed/
- PHP: http://www.php.net/langref e https://www.php.net/types.type-system
- Python: https://docs.python.org/release/3.13.14/glossary.html#term-stdlib
- C#/Microsoft Learn: https://learn.microsoft.com/en-ie/dotnet/csharp/tour-of-csharp/tips-for-javascript-developers
- Java/Oracle: https://docs.oracle.com/en/java/javase/21/migrate/significant-changes-jdk-release.html e https://docs.oracle.com/javase/specs/jls/se16/preview/specs/sealed-classes-jls.html
- Go: https://go.dev/talks/2013/advconc.slide e https://go.dev/talks/2015/simplicity-is-complicated.slide
- Ruby: https://docs.ruby-lang.org/en/3.4/Fiber.html
- Rust: https://doc.rust-lang.org/1.98.1/std/primitive.reference.html
- Kotlin: https://kotlinlang.org/docs/whatsnew15.html e https://kotlinlang.org/docs/_llms/kotlin-tour-intermediate-null-safety.txt
- Scala: https://docs.scala-lang.org/scala3/new-in-scala3.html e https://docs.scala-lang.org/scala3/reference/overview.html
- Elixir: https://elixir-lang.org/learning/ e https://elixir-lang.org/blog/2024/06/12/elixir-v1-17-0-released/
- Dart: https://dart.dev/resources/glossary e https://api.dart.dev/stable/2.9.2/dart-async/dart-async-library.html
- GraphQL: https://graphql.org/learn/ e https://spec.graphql.org/September2025/
- JSON: RFC 8259 (IETF), erratas em https://errata.rfc-editor.org/search/?rfc_number=8259&status=verified_reported
- XML/W3C: https://www.w3.org/standards/history/xml/
- YAML: https://yaml.org/spec/1.2/spec.html e https://yaml.org/spec/1.2.2/ext/glossary/
