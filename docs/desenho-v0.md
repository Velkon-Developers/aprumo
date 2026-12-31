# Aprumo — desenho v0.1 (nome aprovado em 30/12/2026)

Linguagem de programação desenhada pela IA autora, feita para IA entender
e para tirar o melhor dela — em especial do Muse, que é quem a
desenha e quem mais vai escrever nela. Serve para qualquer IA e para
humano escrever código de aplicação, automação e serviço com menos
surpresa. Não é linguagem de sistemas (não compete com Rust/C) nem
sintaxe de linguagem natural disfarçada.

**Tudo em português** (decisão de o autor, 30/12/2026): palavras-chave,
tipos, biblioteca padrão, mensagens de erro, documentação e exemplos.
A comunidade brasileira programa muito e carece de material no próprio
idioma; tradução para inglês vem depois, como camada, nunca como
original. Conferir colisão do nome Aprumo antes de publicar.
Extensão provisória: `.apr`.

**Posição** (formulada por o autor em 30/12/2026): duas coisas ao mesmo
tempo que normalmente não andam juntas — linguagem feita por uma IA,
para IA entender, e linguagem totalmente em português que não aceita
a construção em inglês só porque é a que todo mundo usa. Não é
tradução de linguagem inglesa com palavra trocada: onde o português
constrói diferente (exceção à regra se diz com `se`, plural é um `s`,
`ser`/`estar` separam o que `be` junta), a Aprumo segue o português e
a correspondência inglês -> Aprumo por contexto faz a ponte com o
material de treino. Afirmação pública de pioneirismo só depois de
pesquisar o que já existe; o desenho se sustenta sem ela.

## Português sem punir quem digita — nem a IA

- Forma canônica acentuada e correta: `função`, `senão`, `não`,
  `módulo`, `público`. É o que o formatador entrega e o que a
  documentação mostra.
- Entrada tolerante: o compilador aceita `funcao`, `senao`, `nao` e o
  formatador corrige para a forma canônica. IA que gerar sem acento
  não quebra o programa; humano sem teclado configurado também não.
  Uma forma no código guardado, tolerância só na porta de entrada.
- Identificadores em português com acento são bem-vindos
  (`saudação`, `preço_total`). Convenção única: função e variável em
  `minusculas_com_sublinhado`, tipo em `MaiusculaColada`, constante
  em `MAIUSCULA_COM_SUBLINHADO`.
- Um nome por operação, previsível: verbo + objeto
  (`ler_texto`, `escrever_texto`, `para_texto`). Nada de três sinônimos
  para a mesma coisa — sinônimo é onde a IA inventa API que não existe.
- Plural regular, vantagem do português (observação de o autor,
  30/12/2026): conjunto muda um `s`, não a palavra — `família`/
  `famílias`, `cliente`/`clientes`. Inglês troca a palavra inteira
  (`child`/`children`, `person`/`people`, `datum`/`data`) e quem
  programa decora irregular. Convenção da Aprumo: tipo sempre no
  singular (`Cliente`, `Família`), coleção é `Lista<Cliente>` e
  variável de coleção é o plural regular (`clientes: Lista<Cliente>`).
  Singular e plural se derivam um do outro por regra, sem tabela de
  exceções para a IA ou o humano decorarem.
- Comandos da ferramenta em português: `aprumo verificar`,
  `aprumo formatar`, `aprumo testar`, `aprumo executar`,
  `aprumo contexto`, `aprumo api`.

## Feita para IA tirar o melhor de si

1. **Especificação que cabe no contexto.** Gramática inteira +
   assinaturas da biblioteca padrão num arquivo só, gerado por
   `aprumo contexto`. A IA lê a linguagem toda antes de escrever —
   nada de adivinhar API de memória de treino.
2. **Erro que ensina a correção.** `aprumo verificar --json` devolve
   código estável (`APR001`...), trecho, esperado × encontrado e
   correção aplicável, em português. Erro vago é bug do compilador.
3. **Exemplo é teste.** Todo exemplo da documentação compila e roda na
   suíte; exemplo quebrado não publica. A IA copia padrão provado,
   não padrão imaginado.
4. **Uma forma canônica de cada coisa.** Sem macro, herança, reflexão,
   `avaliar` dinâmico, sobrecarga ou açúcar concorrente. Formato único
   pelo formatador; debate de estilo não existe.
5. **Nada implícito.** Sem conversão automática, sem verdade implícita
   (`se texto` não compila), sem importação curinga, sem sombreamento
   de nome, variável não usada é erro.
6. **Erro é valor.** `Resultado<T, E>` e `Opcional<T>`, `caso`
   exaustivo obrigatório, resultado ignorado é erro de compilação.
   Sem nulo, sem indefinido, sem "qualquer tipo", sem exceção para
   fluxo esperado.
7. **Imutável por padrão.** `seja` é constante; `variável` só local,
   nunca global. Coleção "alterada" devolve coleção nova.
8. **Tipos com significado.** `distinto` separa `ClienteId` de
   `Texto`; dinheiro é `Decimal`, nunca flutuante; data é `Data`.
9. **Teste sem tocar o mundo.** Capacidade falsa é valor comum;
   relógio fixo e aleatório com semente. Teste não toca disco nem
   rede, por construção.

## Efeitos declarados = capacidades

Sem autoridade ambiente: nada de disco, rede, relógio ou aleatório
globais. Efeito só existe se a capacidade entrar como parâmetro — a
assinatura é a declaração, fonte única da verdade. Função sem
capacidade é pura, e o compilador garante.

```apr
função saudação(nome: Texto) -> Texto {        // pura, garantido
  retorne "Olá, " + nome
}

função ler_nome(arquivos: LeituraDeArquivos) -> Resultado<Texto, ErroDeArquivo> {
  seja conteúdo = tente arquivos.ler_texto("nome.txt")
  retorne Certo(conteúdo.aparar())
}

função principal(arquivos: LeituraDeArquivos, relógio: Relógio) -> Resultado<Unidade, Erro> {
  // o hospedeiro só entrega o que principal declara;
  // o manifesto de permissões é gerado desta assinatura
}
```

`tente` propaga o erro de um `Resultado` para quem chamou — não é
exceção, é devolução explícita e conferida pelo tipo de retorno.

Capacidades do núcleo: `LeituraDeArquivos`, `EscritaDeArquivos`,
`Rede`, `Relógio`, `Aleatório`, `Ambiente`, `Diário` (registro de
eventos). Capacidade estreita, nunca alarga nem se forja:
`arquivos.restrita_a("dados/")`. Só o hospedeiro cria capacidade real
(para `principal`) e só teste cria falsa. Adicionar rede a um programa
muda a assinatura de `principal`: aparece no diff, revisável,
impossível de esconder dentro de uma biblioteca.

## Gramática mínima (v0)

```text
programa    := item*
item        := módulo | importe | tipo | função | teste
módulo      := "módulo" nome
importe     := "importe" caminho "{" nome ("," nome)* "}"
tipo        := "tipo" Nome "=" ( "registro" "{" campos "}"
                               | "variantes" "{" variantes "}"
                               | "distinto" tipo_ref )
função      := "público"? "função" nome "(" parâmetros? ")" "->" tipo_ref bloco
parâmetros  := nome ":" tipo_ref ("," nome ":" tipo_ref)*
bloco       := "{" comando* "}"
comando     := "seja" nome "=" expressão
             | "variável" nome "=" expressão
             | nome "=" expressão            // só variável local
             | "retorne" expressão
             | "verifique" expressão         // só em teste
expressão   := "caso" expressão "{" (padrão "=>" expressão)+ "}"
             | "se" expressão bloco "senão" bloco  // se é expressão, senão obrigatório
             | "tente" expressão             // propaga Resultado/Opcional
             | expressão operador expressão
             | nome "(" argumentos? ")"      // função
             | nome "." nome "(" argumentos? ")"  // método/capacidade
             | literal | nome | "[" itens "]" | "[" mapa "]"
operador    := "+" | "-" | "*" | "/" | "==" | "!=" | "<" | ">"
             | "e" | "ou" | "não"
tipo_ref    := Nome ("<" tipo_ref ("," tipo_ref)* ">")?
```

Tipos do núcleo: `Lógico` (`verdadeiro`/`falso`), `Inteiro` (64 bits,
estouro é erro, não volta silencioso), `Decimal`, `Flutuante`,
`Texto`, `Octetos`, `Data`, `Unidade`, `Lista<T>`, `Mapa<C, V>`,
`Opcional<T>` (`Algum`/`Nenhum`), `Resultado<T, E>` (`Certo`/`Erro`).

```apr
tipo Situação = variantes { Pendente, Pago, Cancelado }

função rótulo(s: Situação) -> Texto {
  retorne caso s {
    Pendente => "Pendente"
    Pago => "Pago"
    Cancelado => "Cancelado"
  }
}

teste "lê nome sem tocar disco" {
  seja arquivos = LeituraDeArquivos.falsa(["nome.txt" => "Bruno"])
  verifique ler_nome(arquivos) == Certo("Bruno")
}
```

Adicionar variante quebra todos os `caso` incompletos de propósito, e
o compilador lista onde. Fora da v0: concorrência (depois, só
estruturada — `escopo` que espera todos, nada solto), genéricos do
usuário além dos do núcleo, ponte para biblioteca externa, macros.
Cada um entra por proposta com o erro que ele evita, não por moda.

## Dicionário pt-BR com mapa (baixado em 30/12/2026)

Vocabulário da linguagem se confere em dicionário brasileiro real,
não de memória: VERO + tesauro pt-BR do LibreOffice (324.548 palavras
indexadas, 123.427 grupos de sinônimos), em `dicionario/`, com mapa
consultável (`dicionario/MAPA.md`): indexa uma vez, consulta por
palavra ou prefixo sem abrir arquivo de palavra. Nome novo de
palavra-chave, tipo, método ou erro só entra depois de passar pela
consulta. Limite: é ortográfico + sinônimos, sem definições.
Compensação do treino em inglês (ideia do autor, 30/12/2026):
correspondência inglês -> Aprumo termo a termo **por contexto**
(`dicionario/CORRESPONDENCIA.md`, 166 termos), para o material em
inglês virar material equivalente em português — sinônimo em inglês
cai no mesmo equivalente, mesma palavra em outro contexto pode ter
outro equivalente (ex.: `exception` mecanismo de erro não existe,
`exception` regra guardada como dado é `exceção` em `variantes`, e
`exception` regra escrita como lógica é `se`/`caso` — em português
a exceção se diz com `se`: “recuse as entradas, se for admin aceite
a entrada”, observação de o autor), conceito recusado também mapeado.
Correspondência é da construção na frase, não só da palavra solta.
Essa correspondência entra no `aprumo contexto` que a IA lê antes de
escrever código.
Princípio (observação de o autor, 30/12/2026): português tem mais de
400 mil palavras — ótimo como repertório, caos como vocabulário.
**Português rico, linguagem enxuta:** o dicionário inteiro fica
disponível para escolher a palavra certa uma vez; dentro da
linguagem, um conceito tem um nome só, sem sinônimo concorrendo
(`quantidade`, nunca também `tamanho`/`contagem` para o mesmo
método). A riqueza entra na escolha e nos nomes do programa de quem
escreve; a gramática e a biblioteca ficam pequenas de propósito.

## Prova mínima (feita, descartável)

`prova-minima/prova.py` interpreta o subconjunto
`função`/`seja`/`retorne`/concatenação/capacidade, aceita a forma sem
acento na entrada e confere a regra central:

```text
programa válido executou (disco falso, nada tocado): 'Olá, o autor'
forma sem acento aceita na entrada: 'Olá, o autor'
programa sem capacidade recusado: roubar: efeito não declarado —
'arquivos.ler_texto' exige capacidade como parâmetro
(ex.: arquivos: LeituraDeArquivos)
```

Isso prova a ideia, não é compilador. Compilador só depois da
aprovação da especificação.

## O que fica para a comunidade (Git público)

Nós seguramos o núcleo que não pode fragmentar: especificação em
português, semântica do conferidor de tipos/efeitos e suíte de
conformidade (programas que devem passar e que devem ser recusados).
Comunidade implementa, sem gastar nossos tokens:

- geradores: para JS/TS primeiro (roda em todo lugar), depois WASM e
  nativo;
- biblioteca padrão além do núcleo, pacotes e registro de pacotes;
- suporte a editor, formatador, documentação e tradução;
- pontes para bibliotecas existentes.

Mudança de linguagem entra por proposta pública curta (problema,
exemplo, erro que evita) — inclusive as nossas.

## Licença sugerida

**Apache-2.0** para compilador, especificação e biblioteca padrão:
permissiva, com concessão de patente, empresa adota sem medo e ninguém
fecha o núcleo. Contribuição com DCO (assinatura simples), sem CLA.
