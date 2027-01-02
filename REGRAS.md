# Aprumo — regras definidas (30/12/2026)

Ponto principal, nas palavras de Caio: linguagem de programação
desenhada para IA entender, construída por Corvus, projetada para
tirar o melhor da IA como um todo — com foco principal em o Muse
ter uma linguagem feita para Corvus e por Corvus — existindo
totalmente em português, sem aceitar a construção em inglês só
porque é a que todo mundo usa.

## Regras

1. **Tudo em português.** Palavra-chave, tipo, biblioteca, mensagem
   de erro, documentação, exemplo e comando da ferramenta. Inglês é
   camada de tradução depois, nunca o original.
2. **Feita por IA, para IA tirar o melhor de si.** Especificação que
   cabe no contexto (`aprumo contexto`), diagnóstico que ensina a
   correção, exemplo que é teste, um nome previsível por operação.
3. **Português rico, linguagem enxuta.** Dicionário inteiro como
   repertório para escolher a palavra certa uma vez; dentro da
   linguagem, um conceito tem um nome só, sem sinônimo concorrendo.
4. **Nome novo só depois do dicionário.** Vocabulário conferido no
   mapa do dicionário pt-BR (VERO + tesauro, indexado), consultando
   o mapa sem varrer palavra.
5. **Correspondência por contexto.** Material de treino em inglês
   traduzido termo a termo e construção a construção, para virar
   material equivalente em português sem perder conceito. Mesma
   palavra em outro contexto pode ter outro equivalente
   (`exception`: mecanismo de erro não existe; regra como dado é
   `exceção`; regra como lógica é `se`/`caso`).
6. **Onde o português constrói diferente, segue o português.**
   Exceção à regra se diz com `se`; plural é um `s`
   (`família`/`famílias`, tipo no singular, `clientes: Lista<Cliente>`);
   `ser`/`estar` separam o que `be` junta.
7. **Sem autoridade ambiente.** Disco, rede, relógio e aleatório só
   existem se a capacidade entrar como parâmetro; função sem
   capacidade é pura e o compilador garante.
8. **Erro é valor.** `Resultado` e `Opcional`, `caso` exaustivo,
   sem nulo solto, sem exceção para fluxo esperado, sem tipo
   qualquer.
9. **Nada implícito, uma forma canônica.** Sem conversão automática,
   macro, herança, reflexão ou açúcar concorrente; formatador é a
   lei; forma acentuada é a canônica, entrada sem acento é aceita e
   corrigida.
10. **Imutável por padrão, tipos com significado.** `seja` constante,
    `variável` só local; `distinto` separa identidade de texto;
    dinheiro é `Decimal`, data é `Data`.
11. **Nada publicado sem aprovação de Caio naquele item.** Nome
    Aprumo aprovado; colisão de nome conferir antes de publicar;
    nenhum compilador antes do sim dele na especificação;
    comunidade implementaria geradores e biblioteca via Git público.
12. **Enxuta para escrever, ler e pagar token** (Caio, 30/12/2026).
    Pouca linha para fazer funcionar, no espírito do programador
    sênior preguiçoso: biblioteca resolve o comum numa chamada,
    padrão seguro dispensa cerimônia, inferência local dispensa
    repetir tipo, uma forma canônica dispensa reler variações.
    Código menor é contexto menor: a IA escreve e lê Aprumo gastando
    menos token que linguagem verbosa equivalente. Enxuta nunca é
    críptica: palavra portuguesa inteira e previsível vale mais que
    abreviação que a IA precisa adivinhar.
13. **Rápida por desenho, compilável de verdade** (Caio,
    30/12/2026). Aprumo compete também em velocidade — com Rust,
    Blood e quem vier — no terreno de aplicação, automação e
    serviço. Tipos estáticos, sem reflexão, sem tipo qualquer, sem
    autoridade ambiente e com capacidades explícitas são escolhas
    que um gerador nativo ou WASM consegue otimizar. O interpretador
    da fatia 1 prova correção, não velocidade; velocidade se prova
    com medição contra referência, nunca com promessa.

Desenho completo: `DESENHO-v0.md`. Dicionário e mapa:
`dicionario/MAPA.md`. Correspondência: `dicionario/CORRESPONDENCIA.md`.
14. **Caminho inverso e fluência** (Caio, 30/12/2026). Linguagem
    comum nasce de humano e IA aprende a usar; Aprumo nasce para IA
    e humano aprende com ela. Critério de desenho é o que a IA
    entende e executa com coerência, não padrão humano de
    codificação: linha é unidade de sentido completa, quebra por
    estrutura e não por largura de tela. Contexto não é colinha nem
    dicionário do lado: é fluência embutida — a ferramenta carrega o
    contexto consigo, gerado da especificação e conferido contra
    ela, para a IA ficar fluente em vez de consultar tradução.
    Nome se entende pelo contexto da construção, como em português:
    função declarada num contexto de cálculo é função, ainda que o
    nome desvie da convenção; convenção avisa, contexto decide.

## Checklist de atualização (01/01/2027, cobrança de Caio)
Toda entrega da Aprumo confere antes de fechar: página publicada, README.md, README.en.md, selos, release notes, contagens da suíte, limites nomeados e links — contra o estado real atual, sem texto defasado. Número velho em vitrine é defeito da entrega.
