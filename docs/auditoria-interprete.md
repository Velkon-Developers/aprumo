# Aprumo — auditoria da intérprete (fatia 17)

Data: 31/12/2026. Pedido de o autor: intérprete que conhece a língua
estrangeira e a Aprumo e traz o **sentido**, não a palavra —
exceção vira `Resultado`, nulo vira `Nenhum`, mutação vira versão
nova, recurso vira capacidade declarada. Auditoria feita antes de
implementar, contra o desenho proposto (capacidade `Estrangeiras`
como porta; `BibliotecaEstrangeira`/`FunçãoEstrangeira`/
`ValorEstrangeiro`; `declarar(nome, assinatura em texto português)`;
`chamar(Lista<ValorEstrangeiro>) -> Resultado<ValorEstrangeiro,
ErroEstrangeiro>`; construtores `de_*`, acessores `como_*`, `é_nulo`,
célula, memória, ler/escrever com deslocamento, `avançar`, conteúdo
de célula; bilhete de geração por biblioteca, `fechar` invalida;
tipos de assinatura `unidade/inteiro/inteiro32/flutuante/texto/
octetos/ponteiro`, máximo 8 parâmetros; nativo via dlopen+libffi,
interpretador via ctypes; negociação com a FreeType já instalada
para fonte na cena v4), contra a especificação (capacidades §5,
biblioteca §7, nativo §9.6, fora da v0.1 §13), a bifurcação de
perfis, a correspondência (conceitos recusados/ponte) e a auditoria
de realismo da fatia 16. Para cada família: o que falta hoje, a
contorção que a falta obriga, e a marca — **essencial agora**,
**importante** ou **fora nomeado**. Sem listinha: falta nomeada com
a consequência dela, como na auditoria anterior.

O desenho acerta a porta e o bilhete: capacidade como única
entrada é a regra central da §5.1 aplicada à fronteira, e geração
conferida antes de tocar é o bilhete do trem-bala (`BIFURCACAO.md`)
fazendo o mesmo serviço aqui — referência vencida recusada sem
tocar memória errada. O que a auditoria encontra é que o desenho,
como está, promete a tradução de sentido em quatro lugares onde só
entrega a palavra: a assinatura em texto não diz direção, posse nem
convenção de erro; `chamar` com lista heterogênea perde o tipo que
o compilador conferiria; `é_nulo` é pergunta, não `Nenhum`; e
`Estrangeiras` sem alcance declarado é chave mestra que fura todas
as outras capacidades. Cada família abaixo diz onde isso morde.

## Carregar biblioteca — essencial agora

Hoje não existe carregar nada: ponte para biblioteca externa está
fora da v0.1 por decisão (§13), e nenhum motor sabe abrir código
estrangeiro. O desenho diz `abrir`/`restritas_a`/`falsas` sem dizer
o que `abrir` recebe. Se recebe caminho, fura a regra de arquivos
da §7.6 (caminho absoluto é `ForaDoAlcance`, sempre) e o programa
passa a nomear o disco inteiro pela porta dos fundos. Se recebe
nome, quem traduz nome lógico para arquivo do sistema —
`freetype` virando `libfreetype.so.6` aqui, outro nome noutro
sistema — e com que versão? Nome sem versão carrega o que houver;
nome com versão amarra o programa a uma instalação. Também não
está dito: símbolo resolve na abertura ou na declaração (dlopen
preguiçoso adia o erro para o meio da execução, longe da causa),
dependência transitiva que falta vira qual erro, e o texto de
erro do sistema (dlerror) entra no `ErroEstrangeiro` ou não — se
entra, o mesmo programa imprime erro diferente em cada máquina e
em cada idioma do sistema, contra o precedente da §7.6, onde erro
de arquivo carrega só o que o programa escreveu, igual nos motores.
Contorção obrigada se isso não fechar antes: cada módulo
intérprete inventa sua convenção de nome e seu tratamento de
falha, e a cena v4 funciona nesta máquina por acidente de
instalação. Essencial: `abrir` recebe nome lógico, o hospedeiro
resolve, falha de abertura é variante nomeada sem texto do
sistema, e símbolo resolve na declaração, não na chamada.

Há ainda o efeito que ninguém declarou: abrir biblioteca executa
código estrangeiro (construtores da biblioteca rodam na abertura),
antes de qualquer `declarar`. Ou seja, o efeito não começa na
chamada; começa no `abrir`. Isso não invalida o desenho, mas a
capacidade tem que ser honesta sobre o que autoriza — ver
segurança, abaixo.

## Declarar e chamar — essencial agora

Assinatura como texto em português (`"inteiro32(ponteiro,texto)"`)
é legível e combina com a casa, mas é texto: o compilador não a
confere, o formatador não a formata, o `aprumo contexto` não a
enxerga, e erro de digitação vira erro de execução. Pior: a
assinatura não diz o que a intérprete precisa saber para traduzir
sentido. Não diz direção (parâmetro de saída é célula, mas nada na
assinatura distingue célula de entrada de célula de saída), não
diz posse (quem libera o ponteiro devolvido), não diz nulabilidade
(ponteiro pode voltar nulo ou nulo é erro), não diz tamanho de
buffer que acompanha `octetos`, não diz convenção de erro (zero é
certo na FreeType; noutra biblioteca é −1 com errno, noutra é
nulo). Tudo isso mora hoje só na cabeça de quem escreve o módulo
intérprete — que é exatamente onde a Aprumo não deixa morar
efeito nem tipo: assinatura é a fonte única da verdade (§5.1).
Contorção: o módulo em Aprumo embrulha cada função estrangeira
numa função Aprumo tipada e faz a tradução na mão, função por
função. Isso é o desenho certo do plano ("um módulo por cliente
estrangeiro mostrando o que é dito dos dois lados"), mas então a
assinatura em texto é andaime interno desse módulo, e a auditoria
cobra que ela seja tratada assim: analisada na declaração com erro
nomeado para assinatura malformada, nunca interpretada de novo a
cada chamada, e o módulo embrulhador é a superfície que o resto do
programa vê — ninguém fora dele chama `chamar` com lista solta.

`chamar(Lista<ValorEstrangeiro>)` perde, por construção, a
conferência que a linguagem faz em todo o resto: quantidade errada
e tipo errado de argumento só aparecem em execução, como
`ErroEstrangeiro`. Dentro do módulo embrulhador isso é contido;
fora dele, é tipo dinâmico disfarçado — e tipo dinâmico é conceito
recusado na correspondência e na §4.1. O teto de 8 parâmetros é
arbitrário: serve para a FreeType, quebra na primeira biblioteca
com 9, e nada no desenho diz por que 8 nem o que acontece no 9º —
erro nomeado na declaração, espera-se, e não truncamento mudo.

E o ponto que precisa estar escrito sem maquiagem: **assinatura
errada não vira `Resultado`**. Se o módulo declara
`inteiro32(ponteiro)` para função que na verdade espera dois
ponteiros, o estrangeiro lê lixo da pilha e o processo morre ou
corrompe memória — não há exceção para traduzir, há comportamento
indefinido do outro lado da fronteira. A promessa "exceção vira
`Resultado`" vale para erro que o estrangeiro *reporta*; para
assinatura mentida, a fronteira é insegura por natureza, como em
toda ponte desse tipo. Essencial nomear isso na especificação:
a assinatura declarada é afirmação de quem escreve o módulo
intérprete, conferida contra o cabeçalho estrangeiro por quem
escreve, não pela linguagem; morte do processo por assinatura
errada não é `APR601` nem `Erro`, é o preço declarado da porta.
Esconder isso atrás do `Resultado` de `chamar` seria exatamente o
meia-boca que a régua da casa proíbe.

## Tradução de tipos, nos dois sentidos — essencial agora

Os tipos de assinatura do desenho cobrem o caminho feliz da
FreeType e param aí. Faltam, e cada falta obriga contorção
concreta: inteiro sem sinal (índice de glifo e código de caractere
da FreeType são sem sinal; declarar como `inteiro32` com sinal
funciona até o valor passar da metade do intervalo e virar
negativo na leitura), inteiro de 8/16 bits e flutuante de 32 bits
(campo de estrutura e biblioteca de imagem/gráfico vivem disso),
lógico estrangeiro (que em C tanto pode ser `_Bool` de um byte
quanto `int` de quatro — declarar errado desloca a pilha),
enumeração (é `inteiro32` com valores nomeados; sem nome, o módulo
espalha número mágico), e o tipo cujo tamanho depende da
plataforma — `long` e `size_t` têm 64 bits aqui e outro tamanho
noutro sistema; a FreeType devolve medida em ponto fixo 26.6 sobre
`long`, e declarar isso como `inteiro` acerta nesta máquina por
coincidência de plataforma, não por desenho. Essencial agora o
mínimo que a negociação real exige sem mentira: sem sinal de 32 e
64, flutuante32, e um nome para o inteiro do tamanho da plataforma
(ou declaração explícita de que a fatia é só esta plataforma —
ver portabilidade). O resto entra por proposta quando um cliente
real pedir.

Nos acessores, o desenho não diz o que `como_*` devolve quando o
valor não é daquele tipo ou não cabe: `de_inteiro` com valor fora
do intervalo de `inteiro32` trunca, satura ou falha? `como_texto`
sobre ponteiro que não é texto válido em UTF-8 devolve o quê —
`Resultado` com `NãoÉUtf8` como `Octetos.para_texto` (§7.1), ou
lixo? Texto estrangeiro pode não ser UTF-8 (Latin-1, UTF-16 no
mundo Windows), pode ter zero no meio (texto da Aprumo pode; texto
estrangeiro terminado em zero, não — `de_texto` com zero interno
trunca em silêncio ou recusa?), e quem libera texto devolvido pelo
estrangeiro. `octetos` sem comprimento acompanhante não atravessa:
retorno de octetos sem tamanho é ponteiro sem fim, e a assinatura
não tem como dizer "o comprimento vem no parâmetro seguinte" nem
"vem no retorno". Contorção: o módulo lê byte a byte com
deslocamento até achar o fim que ele conhece pela documentação da
biblioteca — funciona, mas é a intérprete fazendo na mão o que a
assinatura devia dizer. Essencial: todo `como_*` que pode falhar
devolve `Resultado` ou `Opcional` nomeado, conversão fora de
intervalo falha sem truncar, e leitura de octetos sempre com
comprimento explícito dado por quem chama.

Do lado Aprumo, `Decimal`, `Data`, `Lista`, `Mapa`, registro e
variantes não atravessam — e não devem atravessar crus. A
contorção é serializar na mão dentro do módulo (lista vira memória
de inteiros, registro vira campos escritos um a um). Isso é
aceitável e até desejável — a intérprete traduz, não despeja a
representação interna — mas tem que estar nomeado como limite,
para ninguém esperar que `Lista<Texto>` vire `char**` sozinha.

## Posse, bilhete e fechar — essencial agora

O bilhete de geração por biblioteca resolve o caso nomeado:
fechar invalida função e valor daquela abertura, e uso depois
disso é `BilheteVencido`, sem tocar memória descarregada. Três
furos ao redor dele. Primeiro: `BibliotecaEstrangeira`,
`FunçãoEstrangeira` e `ValorEstrangeiro` são valores comuns no
desenho — guardáveis em registro, coleção, devolvíveis de função.
Mas capacidade não se guarda nem se devolve (§5.1, `APR401`), e
biblioteca aberta *é* capacidade disfarçada de valor: quem recebe
uma `BibliotecaEstrangeira` numa função "pura" pode chamar código
estrangeiro, ler disco pelo estrangeiro e quebrar a garantia de
pureza sem a assinatura mostrar. Ou esses três tipos seguem a
regra de capacidade (só parâmetro, só passar adiante, nunca
guardar/devolver), ou a especificação declara a exceção e redefine
o que pureza promete. Não decidir é o furo; qualquer uma das duas
decisões fecha. O mesmo vale para `ValorEstrangeiro` com ponteiro
dentro: guardado num registro, ele é recurso estrangeiro morando
onde capacidade não mora.

Segundo: fechar é mutação escondida sobre valor compartilhado.
`seja` alias da mesma biblioteca, um fecha, o outro passa a falhar
— o valor velho mudou de comportamento, contra a imutabilidade da
§6.2 e contra "mutação vira versão nova". O bilhete torna isso
seguro (falha nomeada, não memória errada), mas não torna isso
imutável. É exceção declarada ao modelo, como o montador que pinta
no lugar da fatia 16 — e, como lá, precisa estar escrita como
contrato, não descoberta pelo usuário. Fechar duas vezes, fechar
com recurso estrangeiro ainda vivo (face aberta da FreeType quando
a biblioteca fecha; ordem de destruição `FT_Done_Face` antes de
`FT_Done_FreeType`), reabrir o mesmo nome depois de fechar e o
bilhete antigo apontando para endereço reusado (geração monotônica
resolve, desde que não dê a volta — dizer o tamanho da geração):
tudo isso é contrato a fechar antes, não detalhe de implementação.

Terceiro: recurso estrangeiro não tem dono. Face, contexto,
conexão estrangeiros nascem de uma chamada e morrem noutra, na mão
do módulo, em toda saída — inclusive saída por `tente` no meio do
caminho, onde o erro propaga e a destruição não acontece. Sem
escopo que garanta limpeza (um `com_recurso` que destrói ao sair,
certo ou erro), a contorção é disciplina manual em cada módulo, e
vazamento vira questão de sorte em caminho de erro. Importante
agora, essencial antes do segundo cliente estrangeiro: a FreeType
da cena v4 abre e fecha num caminho só e sobrevive à disciplina;
o desenho não.

Posse de ponteiro devolvido também não está dita: ponteiro
emprestado (o buffer do bitmap da FreeType vale até a próxima
carga de glifo) e ponteiro próprio (que o chamador deve liberar
com a função de liberação do estrangeiro) são o mesmo
`ValorEstrangeiro` no desenho. Quem lê emprestado depois da
próxima chamada lê outro glifo, sem erro nenhum. A tradução de
sentido aqui é: leitura copia para valor Aprumo na hora (versão
nova, snapshot nomeado), e ponteiro cru não sai do módulo
intérprete. Isso é regra do módulo, não da linguagem — mas a
auditoria cobra que o módulo da FreeType a siga e que a
especificação a recomende como o padrão da casa.

## Erro e exceção estrangeira — essencial agora

Em C não há exceção: há convenção de retorno, e cada biblioteca
tem a sua. A intérprete traduz a convenção do cliente para
`Resultado` dentro do módulo — isso o desenho permite. O que falta
é o vocabulário do erro da própria ponte: `ErroEstrangeiro` precisa
de variantes nomeadas para biblioteca não encontrada, símbolo não
encontrado, assinatura malformada, quantidade/tipo de argumento
errado, valor fora de intervalo, nulo onde não pode, bilhete
vencido. Sem catálogo, cada motor inventa o seu e a conformidade
não tem o que comparar. Código de erro cru do estrangeiro (o
`FT_Error`) deve atravessar como dado dentro do erro do módulo,
para diagnóstico, sem virar texto do sistema. errno, quando a
biblioteca o usa, é por fio e só vale lido imediatamente depois da
chamada — se a ponte um dia expuser errno, a leitura tem que ser
dentro da própria chamada, nunca depois; nesta fatia, melhor não
expor e deixar a convenção de cada cliente no módulo dele.

O que não vira `Resultado` de jeito nenhum, e precisa estar
nomeado: sinal (segfault, abort), `longjmp` por cima dos quadros
da Aprumo, chamada que nunca volta (estrangeiro travado não tem
timeout nem cancelamento — a Aprumo não tem como interromper sem
matar o processo). Exceção de C++ atravessando a ponte é término
do processo, não erro capturável. A frase honesta para a
especificação: erro que o estrangeiro reporta vira `Resultado`;
morte que o estrangeiro causa é morte do programa, com o mesmo
estatuto de bug que `APR601` tem para conta — só que sem
diagnóstico garantido.

## Nulo — essencial agora (pequeno)

`é_nulo` é pergunta solta: quem esquece de perguntar e lê o
ponteiro morre, e o compilador não cobra — contra o espírito de
`Resultado`/`Opcional` ignorado ser erro (`APR502`). A tradução de
sentido prometida é nulo virar `Nenhum`: falta o acessor que faz
isso, algo como `como_opcional()` devolvendo `Opcional<Valor>` —
`Nenhum` se nulo, `Algum` se não — para o módulo tratar com `caso`
e o compilador cobrar os dois braços. Também falta dizer: nulo de
que tipo (célula inicializada nula para parâmetro de saída,
função nula, ponteiro nulo são o mesmo valor?), e retorno nulo é
ausência legítima ou erro — quem decide é o módulo, mas ele só
decide bem se a ponte lhe der o `Opcional` para decidir com.
Contorção sem isso: `se é_nulo` espalhado pelo módulo, um esquecido
vira crash. Essencial e barato: fechar antes de implementar.

## Mutação e buffer — essencial agora

Célula e memória são o lugar onde a mutação estrangeira entra, e o
desenho não diz as regras da casa para ela. Memória alocada pela
Aprumo para o estrangeiro escrever: tamanho declarado, zerada ou
lixo inicial, alinhamento para o tipo que vai morar nela, quem
libera e quando, o que acontece se o estrangeiro guardar o
ponteiro para depois da chamada (callback assíncrono, fio dele) e
a Aprumo liberar. Ler/escrever com deslocamento: deslocamento em
bytes ou em elementos do tipo? `avançar` sobre ponteiro sem tipo
de elemento só pode ser em bytes — então aritmética de elemento é
multiplicação na mão no módulo, com erro de conta virando leitura
errada em silêncio. Limite: memória conhece o próprio tamanho e
recusa leitura fora dele com erro nomeado, ou ler além é crash?
Deslocamento negativo? Escrita de `inteiro32` em deslocamento não
alinhado? Cada resposta muda o contrato; não responder obriga o
módulo a torcer. Essencial: memória com tamanho conhecido e
conferido nos dois motores (leitura fora é `ErroEstrangeiro`
nomeado, nunca lixo nem crash), deslocamento em bytes dito com
todas as letras, leitura que copia para valor Aprumo (snapshot —
ler duas vezes pode dar diferente se o estrangeiro mexeu, e isso é
a mutação estrangeira aparecendo; congelar em `Octetos`/`Texto`/
número é o "versão nova" do conceito de o autor), e escrita declarada
como mutação local consentida, no mesmo estatuto do montador.

Buffer de texto mutável (o padrão "escreva aqui até N, devolvo
quantos escrevi") não tem forma no desenho: contorção é memória +
ler octetos + `para_texto`, três passos que o módulo repete.
Importante, não essencial: a FreeType não pede; a primeira
biblioteca de formatação pede.

## Estrutura, campo e deslocamento — essencial agora

Este é o furo que a prova da fatia vai pisar primeiro. A FreeType
não devolve o bitmap por função: devolve ponteiro para estrutura
(`FT_Face`), dentro dela ponteiro para outra (`face->glyph`),
dentro dela a estrutura do bitmap embutida (`glyph->bitmap`, com
linhas, largura, passo, buffer, modo de pixel), mais deslocamentos
inteiros ao lado (`bitmap_left`, `bitmap_top`) e avanço em vetor
de dois `long`. Sem declaração de estrutura na ponte, a contorção
obrigada é número mágico de deslocamento copiado do cabeçalho
desta máquina: funciona aqui, quebra em outra versão da
biblioteca, outra arquitetura, outro compilador — e quebra em
silêncio, lendo campo errado como se fosse certo. Pior: o passo do
bitmap pode ser negativo (bitmap de baixo para cima) e largura/
linhas são sem sinal; ler como inteiro com sinal e ignorar o sinal
do passo desenha a letra de cabeça para baixo ou espelhada sem
erro nenhum. A cena v4 pode sair "quase certa" por leitura torta,
que é o pior resultado possível.

O mínimo essencial agora: leitura tipada por deslocamento com
largura e sinal explícitos (ler inteiro32 com/sem sinal, ler
ponteiro, ler flutuante32, ler octetos com comprimento), e o
módulo da FreeType declarando, em comentário e constante nomeada
por campo, de onde cada deslocamento veio (cabeçalho e versão) —
número mágico sem procedência não entra. O desenho certo, logo
depois, é declaração de estrutura em português no módulo
(campos nomeados com tipo, a ponte calcula deslocamento e
alinhamento pela regra da plataforma e confere tamanho), porque é
isso que "conhece a língua estrangeira" significa para estrutura:
campo pelo nome, não pelo byte. União, campo de bits e estrutura
aninhada por valor ficam para quando um cliente pedir — nomeado,
não esquecido.

## Retorno de chamada (callback) — fora nomeado

Não existe no desenho, e metade das bibliotecas sérias pede:
comparador de ordenação, tratador de evento, decomposição de
contorno da própria FreeType, registro de log. Entregar função
Aprumo ao estrangeiro exige trampolim (closure da libffi / ctypes),
vida útil garantida enquanto o estrangeiro guardar o ponteiro,
reentrância, e resposta para as perguntas sem resposta fácil:
erro `Resultado` dentro do callback atravessa como o quê? Pânico
`APR601` desenrolando por quadros estrangeiros é comportamento
indefinido. Callback chamado de fio estrangeiro não tem contexto
Aprumo. Callback que captura capacidade esconde efeito da
assinatura que o registrou. Contorção enquanto está fora: não usar
a parte da biblioteca que pede callback (a FreeType da v4 não
pede), ou consultar por polling quando a biblioteca oferece. Fora
nomeado nesta fatia, com a contorção escrita — não fingir que
`ValorEstrangeiro` de função resolve.

## Variádica — fora nomeado

`printf` e família, `ioctl`, abertura com flags variáveis: a
assinatura em texto não tem como marcar "daqui em diante varia", e
a regra de promoção (flutuante32 vira flutuante64, inteiro pequeno
vira inteiro32) não está em lugar nenhum. A libffi sabe fazer
(chamada variádica preparada à parte), o ctypes também, mas o
desenho não expõe. Contorção: formatar texto na Aprumo e passar
pronto — que é, aliás, o que a casa já faz com tudo; a perda real
é biblioteca cuja única porta é variádica. Fora nomeado.

## Estrutura por valor — fora nomeado

Parâmetro ou retorno de estrutura por valor (vetor de dois
`long` devolvido direto, `div_t`, `timespec`, número complexo) não
cabe nos tipos de assinatura. A libffi suporta; o desenho não.
Contorção: evitar a função, usar a variante com parâmetro de
saída quando existe, ou escrever um calço em C — e calço em C
quebra o plano ("intérprete escrita em Aprumo, legível") e a
portabilidade, então não é contorção aceitável disfarçada, é
decisão separada se um dia precisar. Não confundir com estrutura
*apontada*, que é essencial e está na família acima: a FreeType
vive de estrutura apontada e não precisa de estrutura por valor
para a v4. Fora nomeado.

## C++: nome embaralhado e exceção — fora nomeado, promessa corrigida

O plano diz "Python, C, C++, etc.", mas o desenho só alcança C e
função C++ declarada `extern "C"`. Nome embaralhado (mangled) até
pode ser passado como texto para `declarar` — e aí o módulo
carrega um nome ilegível, específico de compilador e versão, que
quebra na atualização da biblioteca sem erro claro. Método tem
`this` escondido, função virtual mora em tabela, construtor e
destrutor não são funções comuns, `std::string` tem leiaute
interno que não é texto, exceção atravessando a ponte termina o
processo. Contorção honesta: calço `extern "C"` do lado de lá,
escrito por quem mantém a biblioteca — fora do alcance desta
fatia. Essencial é a correção da promessa no papel: a fatia 17
fala C (e o que se apresentar como C); C++ de verdade é projeto
próprio, nomeado fora, para a cena v4 não nascer devendo o que o
plano anunciou.

## Python embutido e GIL — fora nomeado, promessa corrigida

O mesmo vale, mais forte, para Python. Embutir o interpretador
Python é outro projeto: inicializar, importar módulo pelo caminho
de busca dele, contar referência de objeto (posse com
incremento/decremento manual), exceção Python capturada e
traduzida para `Resultado` com tipo e mensagem, dicionário/lista/
texto dinâmicos atravessando, GIL segurado e solto na hora certa,
versão e ABI da biblioteca. E há a ironia estrutural: o
interpretador da Aprumo hoje roda sobre Python via ctypes — chamar
a biblioteca do Python de dentro dele é abrir um segundo
interpretador dentro do primeiro, com GIL e estado compartilhados
de um jeito que ninguém desenhou. Contorção enquanto está fora:
nenhuma dentro da linguagem; processo separado não é capacidade
que exista. Fora nomeado, e o plano corrigido no papel pelo mesmo
motivo da família anterior: intérprete de C nesta fatia; Python e
C++ nomeados como línguas futuras com desenho próprio, não como
"etc." gratuito.

## Fios — importante (contrato), fora (mecanismo)

Concorrência da Aprumo está fora da v0.1 (§13, `escopo` futuro),
mas o estrangeiro não sabe disso: biblioteca pode criar fio
próprio, chamar de volta de outro fio, guardar estado global, e
`fechar` pode acontecer enquanto código estrangeiro ainda roda em
outro fio — bilhete conferido na entrada da chamada não protege
contra fechamento concorrente no meio dela. A FreeType tem regra
própria (biblioteca e face não são para uso simultâneo sem trava).
O desenho não precisa de fios da Aprumo; precisa do contrato
escrito: chamada estrangeira bloqueia quem chamou, pode criar fios
invisíveis como efeito declarado da capacidade, fechar só é válido
sem uso em andamento e quem garante isso é o módulo, errno é do
fio chamador. Sem contrato, o primeiro travamento ou corrupção
intermitente vira caça a fantasma. Mecanismo de fios: fora
nomeado, como já está na §13.

## Segurança, capacidade e manifesto — essencial agora

Aqui mora a decisão maior da fatia. `Estrangeiras` sem alcance é
autorização para código arbitrário: quem a recebe carrega a
biblioteca do sistema e chama o que quiser — abrir arquivo, rede,
ambiente, processo — furando `LeituraDeArquivos`, `Rede`,
`Ambiente` e toda a §5. A assinatura de `principal` continuaria
declarando efeitos, mas declararia um efeito que contém todos os
outros, e o manifesto de permissões (§5.5) diria "estrangeiras"
para um programa que na prática pode tudo. `restritas_a` no
desenho não diz restrita a quê: lista de nomes de biblioteca?
Pasta? Prefixo de nome é contornável (nome parecido, caminho com
`../`, elo simbólico — a §7.6 já resolveu esse problema para
arquivo e a lição se aplica), e mesmo nome exato não contém a
biblioteca por dentro: a FreeType abrindo fonte por caminho
(`FT_New_Face`) lê disco sem `LeituraDeArquivos` nenhuma. A prova
da v4 tem que nascer do lado certo disso: fonte lida como
`Octetos` pela capacidade de arquivos e entregue à FreeType em
memória (`FT_New_Memory_Face`) — a intérprete traduz, quem decide
o que entra é a capacidade. Se a cena v4 abrir fonte por caminho
estrangeiro, ela prova o furo, não a ponte.

Duas saídas honestas, e a fatia precisa escolher uma e escrevê-la:
ou `restritas_a` recebe lista de nomes lógicos exatos, o manifesto
passa a listar as bibliotecas declaradas (não só a capacidade —
restrição interna não entra no manifesto pela §5.5, então
biblioteca declarada tem que nascer visível na assinatura ou em
declaração de módulo conferida, senão o manifesto continua cego),
e mesmo assim se declara que biblioteca autorizada pode fazer o
que quiser por dentro, porque não há caixa de areia; ou
`Estrangeiras` é assumida como capacidade total, com nome e
manifesto dizendo isso sem eufemismo, e `restritas_a` vira só
organização, não promessa de contenção. O que não pode é o meio:
parecer restrita e não conter. Também entra aqui: símbolo declarado
não entra no manifesto (assinatura é texto de execução), então
auditar o que um programa estrangeiro chama exige ler o módulo
intérprete — mais um motivo para ele ser o único lugar que declara,
legível, como o plano manda.

## Determinismo entre motores — essencial agora

Interpretador via ctypes e nativo via dlopen+libffi têm que
concordar em tudo que é semântica da Aprumo e podem discordar só
no que é da biblioteca estrangeira — e a fronteira entre os dois
precisa estar desenhada. Semântica da Aprumo: análise da
assinatura, variantes de erro, sinal de `inteiro32` ao alargar,
arredondamento de flutuante32, texto em UTF-8 com zero interno
recusado, bilhete vencido. Isso bate igual nos dois motores e nos
dois perfis, como o resto da linguagem. Da biblioteca: versão
instalada muda resultado (hinting e rasterização da FreeType mudam
pixel entre versões), ordem de busca de biblioteca muda qual
arquivo carrega, texto de erro do sistema muda. Precedente já
existe: transcendente pode diferir no último bit entre libm dos
motores e teste dourado compara com tolerância declarada (§6.3,
§11). Para a ponte, o equivalente é: conformidade prova a ponte
com biblioteca falsa (abaixo) e com negociação real só por
propriedade — bitmap não vazio, dimensões dentro de faixa, erro
nomeado para fonte inválida — nunca pixel exato de fonte do
sistema. Dois detalhes de motor que viram semântica se ninguém
cuidar: fechar no ctypes não descarrega de verdade (a biblioteca
continua mapeada), então bilhete vencido tem que ser semântica da
Aprumo conferida por geração nos dois motores, não efeito
colateral do descarregamento; e o nativo ganha dependência nova de
ligação (libffi, dl) que o executável passa a exigir da máquina —
declarar no §9.6, junto de `-lm` e `-lz`, e `APR603` continua
valendo para o que o nativo não traduz, sem tradução errada em
silêncio. Igualdade de `ValorEstrangeiro` também precisa de
decisão: ponteiro não se compara como valor (§4.2 já recusa
igualdade para função e capacidade), endereço não se imprime em
diário (não determinístico e vaza leiaute de memória); identidade
só para a pergunta de nulo.

## Teste falso — essencial agora

`Estrangeiras.falsas` em `teste` segue o padrão da casa (§5.4,
`APR403` fora de teste), mas o desenho não diz o que a falsa
responde — e sem isso o módulo intérprete não é testável sem a
biblioteca real, que é justamente o que capacidade falsa existe
para evitar (§11: teste não toca o mundo). A falsa precisa de
roteiro: declarar símbolo que existe e que não existe, chamar e
receber retorno programado por nome de função, célula de saída
escrita pelo roteiro, retorno nulo, erro estrangeiro, fechar e
depois bilhete vencido. E precisa de memória e célula de verdade
em memória da Aprumo, para o módulo exercitar leitura de estrutura
por deslocamento contra bytes montados no teste — senão a leitura
do bitmap da FreeType só é provada na negociação real, uma vez, na
máquina que tiver a biblioteca, e regressão de deslocamento passa
na suíte. Contorção sem falsa decente: teste que depende da
biblioteca instalada (suíte verde aqui, vermelha noutra máquina) ou
módulo sem teste nenhum. Essencial desenhar a falsa junto com a
real, não depois.

## Portabilidade — importante, com declaração essencial

O desenho assume, sem dizer, Linux x86-64: extensão e nome de
biblioteca, convenção de chamada, tamanho de `long`, sinal de
`char` (com sinal aqui, sem sinal em ARM — campo de modo de pixel
lido como inteiro muda de valor), alinhamento, ordem de bytes na
leitura de octetos, disponibilidade da libffi. Nome lógico
resolvido pelo hospedeiro (família do carregar) é a peça que
permite portar depois sem mudar programa Aprumo; deslocamento de
estrutura copiado do cabeçalho é a peça que impede. Essencial
agora é só a declaração honesta de alcance — esta fatia prova
nesta plataforma, nome lógico não embute nome de arquivo, e o que
é específico de plataforma mora no hospedeiro e nas constantes
nomeadas do módulo, nunca espalhado pelo programa. Portar de
verdade: importante, quando houver segunda plataforma de verdade
pedindo.

## O que mais a fatia deve à casa

Três dívidas de consistência, baratas agora e caras depois. A
§13 lista ponte para biblioteca externa como fora da v0.1: a fatia
17 revoga isso e a especificação tem que registrar a revogação —
capacidades (§5.2) ganham `Estrangeiras`, biblioteca (§7) ganha a
seção da ponte com assinaturas e variantes de erro, nativo (§9.6)
ganha dlopen+libffi e o que continua `APR603`, catálogo de erros
(§10) ganha os códigos novos sem reusar aposentado, e a
correspondência (§12) ganha os termos da fronteira conferidos no
dicionário (ponte, bilhete já existe, célula, deslocamento,
retorno de chamada) — conceito recusado que vira mecanismo muda de
nota, não some. Sem genéricos do usuário e sem função em registro/
coleção (§4.2, §13), cada função estrangeira embrulhada é escrita
à mão no módulo; é custo aceito do desenho legível, mas nomeado:
biblioteca com cem funções são cem embrulhos, e a fatia não promete
gerador de embrulho a partir de cabeçalho estrangeiro. E a prova do
plano continua valendo como régua: suíte verde nos dois perfis e
negociação real com a FreeType na cena v4, sem gerador externo
desenhando — a intérprete traduz, a Aprumo decide, fonte entrando
por capacidade e bitmap saindo como valor Aprumo copiado.

## Corte essencial da fatia 17

1. `Estrangeiras` com alcance decidido e escrito: nome lógico
   resolvido pelo hospedeiro, `restritas_a` com semântica exata,
   manifesto enxergando as bibliotecas declaradas ou capacidade
   assumida como total sem eufemismo. Biblioteca autorizada não é
   caixa de areia, e isso está dito.
2. `BibliotecaEstrangeira`/`FunçãoEstrangeira`/`ValorEstrangeiro`
   sob regra decidida: ou seguem a regra de capacidade (`APR401`),
   ou a exceção à pureza e à imutabilidade (fechar invalida alias)
   está declarada como contrato, como o montador da fatia 16.
3. Assinatura em texto analisada na declaração, erro nomeado para
   malformada e para símbolo ausente, teto de parâmetros com erro
   nomeado; `chamar` contido no módulo intérprete embrulhador, que
   é a superfície tipada. Assinatura mentida é fronteira insegura
   nomeada, não `Resultado`.
4. Tipos que a negociação real exige sem mentira: sem sinal 32/64,
   flutuante32, inteiro do tamanho da plataforma (ou plataforma
   única declarada); `como_*` que pode falhar devolve `Resultado`/
   `Opcional`, fora de intervalo não trunca, texto com zero interno
   recusa, octetos sempre com comprimento explícito.
5. Nulo virando `Nenhum` por acessor `Opcional`, não só `é_nulo`.
6. Memória com tamanho conhecido e conferido, deslocamento em
   bytes declarado, leitura copiando para valor Aprumo (snapshot),
   escrita como mutação local consentida; célula com conteúdo
   tipado e inicialização dita.
7. Leitura tipada de campo por deslocamento (largura e sinal
   explícitos) e constantes de campo nomeadas com procedência de
   cabeçalho/versão no módulo da FreeType; passo de bitmap com
   sinal tratado. Declaração de estrutura em português logo em
   seguida, antes do segundo cliente.
8. `ErroEstrangeiro` com variantes catalogadas, código cru do
   estrangeiro como dado, sem texto do sistema; morte por sinal,
   `longjmp`, exceção de C++ e chamada que não volta nomeadas como
   fora do `Resultado`.
9. Bilhete como semântica da Aprumo igual nos dois motores (não
   dependente de descarregar de verdade), fechar idempotente ou
   erro nomeado, ordem de destruição de recurso no módulo, fonte
   da v4 entrando por `Octetos` de capacidade e bitmap saindo
   copiado — nunca caminho estrangeiro furando arquivo.
10. Falsa de teste com roteiro completo (símbolo ausente, retorno,
    célula escrita, nulo, erro, bilhete vencido) e memória/célula
    reais em memória, para estrutura se provar sem biblioteca
    instalada; conformidade da negociação real por propriedade,
    não por pixel de fonte do sistema.
11. Especificação e correspondência atualizadas na mesma leva:
    §13 revogada no ponto da ponte, §5/§7/§9.6/§10 ganhando a
    fronteira, termos novos conferidos no dicionário. Plano
    corrigido no papel: C nesta fatia; C++ e Python embutido fora
    nomeados, com desenho próprio quando entrarem.

Fora nomeado, sem maquiagem: retorno de chamada, variádica,
estrutura por valor, C++ além de `extern "C"`, Python embutido e
GIL, fios da Aprumo, caixa de areia para biblioteca autorizada,
gerador de embrulho a partir de cabeçalho, timeout de chamada
estrangeira. Nada disso entra na fatia 17; a cena v4 não pode
fingir que tem.

## Pós-escrito — ajuste de o autor no mesmo dia (31/12/2026)

o autor ajustou o conceito: negociar um **produto** que a língua
estrangeira já vende pronto e trazer para o nosso país, mirando
recurso de imagem/fotorrealismo já pronto no estrangeiro. A
prova trocou a FreeType (fonte) pelo **GraphicsMagick 1.3.46
Q16 já instalado** (realce adaptativo, nitidez, desfoque,
relevo, pintura a óleo, carvão), negociado pela intérprete em
`casa/interprete-imagem-pronta.apr` e usado na cena v4
(`casa/imagem-v4.apr`): cena/cor/ordem/força/mistura/PNG são
decisão da Aprumo; o estrangeiro executa o efeito pedido. A
auditoria acima segue valendo como foi escrita, antes de
implementar; o que ela marcava essencial entrou ou ficou fora
nomeado na especificação (§7.10).
