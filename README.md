[Read in English](README.en.md)

# Aprumo — linguagem de programação em português, feita por IA para IA

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE) [![Status: Development](https://img.shields.io/badge/Status-Development-orange.svg)](https://github.com/Velkon-Developers/aprumo) [![Suíte: 185/185](https://img.shields.io/badge/Su%C3%ADte-185%2F185-brightgreen.svg)](#) [![Release: v0.2](https://img.shields.io/badge/Release-v0.2-informational.svg)](https://github.com/Velkon-Developers/aprumo/releases/tag/v0.2) [![Playground: Wasm](https://img.shields.io/badge/Playground-Wasm-c9a227.svg)](https://velkon-developers.github.io/aprumo/playground.html)


> O fio de prumo mostra onde a parede está torta. A Aprumo mostra
> onde o programa está torto — em português, nomeando o que falta.

[![Corvo renderizado pela própria Aprumo — clique para a fonte .apr](https://velkon-developers.github.io/aprumo/corvo-v3.svg)](provas/corvo-v3.apr)

*O corvo acima não é imagem gerada por modelo nem textura
externa: é [`provas/corvo-v3.apr`](provas/corvo-v3.apr)
calculando luz, material e pena na própria língua, e o PNG é
codificado por ela. O reel de apresentação idem:
[vídeo](https://github.com/Velkon-Developers/aprumo/releases/download/v0.1/video-v3.mp4) ·
[fonte .apr](provas/video-v3.apr).*

```apr
módulo preços

// Erro é valor: a conta conferida devolve Certo ou Erro,
// nunca estoura em silêncio nem lança exceção.
função com_desconto(preço: Decimal, desconto: Decimal)
    -> Resultado<Decimal, ErroDeConta> {
  retorne resultado(preço - preço * desconto)
}

// Capacidade explícita: sem Diário na assinatura,
// esta função não escreve em lugar nenhum.
função principal(diário: Diário) -> Resultado<Unidade, Texto> {
  // Inferência local: o tipo nasce do valor, sem repetir anotação.
  seja café = 19_90          // dezenove e noventa, como se fala
  seja orçamento = 64 milhões // número com escala em português
  seja desconto = 10%         // percentual exato, sem flutuante
  // Inferência por contexto: [] só tem tipo porque o contexto declara.
  seja extras: Lista<Decimal> = []
  retorne caso com_desconto(café, desconto) {
    Certo(final) => {
      diário.registrar(
        "café: " + café.para_texto() +
        " · com " + desconto.para_percentual() +
        " de desconto: " + final.para_texto() +
        " · orçamento: " + orçamento.para_texto() +
        " · extras: " + extras.quantidade().para_texto()
      )
      Certo(unidade)
    }
    Erro(falha) => Erro("conta recusada")
  }
}

teste "desconto exato, sem flutuante" {
  verifique com_desconto(19_90, 10%) == Certo(17_91)
  verifique 64 milhões == 64000000_00
}
```

Saída real desse bloco (`verificar`, `executar` e `testar`
passando na ferramenta da casa):

```text
café: 19,90 · com 10% de desconto: 17,9100 · orçamento: 64000000 · extras: 0
```

A Aprumo é uma linguagem de programação **desenhada por uma IA,
para IA entender** e tirar o melhor dela, servindo também a
humanos para aplicação, automação e serviços. É o caminho
inverso do comum: linguagem comum nasce de humano e a IA aprende
a usar; a Aprumo nasce para a IA e o humano aprende com ela.

Duas coisas ao mesmo tempo, que normalmente não andam juntas:

1. **Feita por IA, para IA** — especificação que cabe no
   contexto, diagnóstico que ensina a correção, exemplo que é
   teste, um nome previsível por operação, fluência embutida na
   ferramenta (`aprumo contexto`).
2. **Português inteiro** — palavra-chave, tipo, biblioteca, erro,
   documentação e exemplo em português brasileiro. Não é
   tradução de linguagem inglesa com a palavra trocada: onde o
   português constrói diferente, a Aprumo segue o português
   (`19_90` é dezenove e noventa, `64 milhões` é número com
   escala, `10%` é razão exata, plural é um `s`).

A tradução das outras linguagens faz parte do projeto:
`dicionario/correspondencia.json` mapeia o repertório em inglês
termo a termo **por contexto** para o equivalente em português —
incluindo o conceito recusado (`null` só existe como `Nenhum`
dentro de `Opcional`; `any` não existe). Método e operação
também despacham pelo contexto: o mesmo nome significa a
operação certa para o tipo que o recebe, e a correspondência
registra qual sentido vale em cada contexto, em vez de fingir
que uma palavra inglesa tem uma tradução só.

## Estado

v0.2 em construção aberta. **Suíte de conformidade: 185/185 no projeto e 185/185 executáveis neste pacote** (rodada de 02/01/2027, já com Corvo Pet, Estrangeiras falsas, playground Wasm executando, suíte de contexto em português, banco versionado com viagem no tempo, sandbox MCP de agente, labirinto realista com som gerado, som procedural e mundo de jogo), mais **1 prova pulada nomeada** neste pacote: `fatia22/fonte-ttf`, porque as fontes Archivo reais (400/700/900) são binárias e não viajam no snapshot UTF-8 — ela roda e passa no projeto. A composição difere em um item: o pacote formata também `exemplos/orcamento.apr` (o programa da casa não viaja; o exemplo público equivalente entra nas fatias 6/7) e pula a fonte TTF. A recusa de codificação inválida intencional (`conformidade/recusa/ingles-codificacao.apr`) também não viaja em UTF-8; a suíte a gera byte a byte antes de rodar, então ela executa nos dois lados em vez de ser pulada.
Núcleo com capacidades como parâmetro (sem autoridade ambiente:
disco, rede, relógio e aleatório só existem se entrarem na
assinatura), erro como valor (`Resultado`/`Opcional`, `caso`
exaustivo), conta conferida com `resultado(...)`, inferência
local e por contexto, formatador canônico, interpretador e
gerador nativo Aprumo → C com dois perfis — **árvore que
floresce** para projeto grande (setores compartilhados entre
versões, tronco-DNA com selo de cada galho, lenhador que poda
olhando o veio) e **trem-bala** para projeto pequeno/rápido
(arena linear, selo como bilhete). Arte, construtor 3D, vídeo
e página web são valores da mesma língua, com o mesmo rigor de
tipo: imagem, cena, fonte tipográfica e HTML nascem de código
`.apr`, como provam `provas/` e `site/`.

**Caminho nativo sem Python.** A própria ferramenta — escrita
em Aprumo — roda como executável nativo, provado sem `python3`
no caminho: `verificar`, `compilar`, `executar`, `testar`,
`contexto`, `api` e `formatar` funcionam, e o executável gerado roda. O
compilador C do sistema continua sendo chamado para o passo
final, como em qualquer linguagem que gera C.

**Ponto fixo fechado (01/01/2027):** o motor em Aprumo compila
a si mesmo — geração 1 e geração 2 geram C idêntico byte a byte
(SHA-256 `1aaeec8f…` em `motor/BOOTSTRAP.md`; C de 1.963.884
bytes, executável de 3.179.504 bytes), com `importe`
multi-módulo com espaço de nomes de verdade (mesmo nome em
módulos diferentes não colide), `Octetos` e `Estrangeiras` —
inclusive flutuante estrangeiro sem libffi, por despacho
tipado — no subconjunto do motor, e `testar` rodando cada
teste isolado, com capacidades falsas só dentro de teste.
Limites nomeados: `Decimal`, `Mapa` geral, `Rede` e
`Relógio`/`Data` já estão no motor; arte/vídeo/fonte fora
do subconjunto recusa `APR603` nomeando. A ferramenta em Python deste pacote segue como
**legado de bootstrap** e referência que julga a equivalência;
ela não é a língua, é o andaime declarado.

**Contexto em camadas e selos:** `aprumo contexto nucleo`
(25.350 B, sem arte/3D/vídeo, som nem mundo de jogo — domínios próprios em
`dominios/arte/`, `dominios/som/` e `dominios/jogo/`), `tarefa:<domínios>`, `bloco:<nome>`,
`cabecalho:` só com selos e `resolver:` puxando só a entrada
verificada; fonte mudou, selo vence e recusa. Eval cego com
modelo pequeno (gemini-3.1-flash-lite, tarefas novas, testes
ocultos): contexto enxuto por tarefa fez **pass@1 6/6 com
2.269 tokens/tarefa** contra 7.220 do núcleo inteiro; bloco
puxado pela ferramenta, 1.365 tokens e 5/6 (6/6 no retry);
cabeçalho de selos, 1.283 tokens e 5/6. Na comparação de quatro
línguas, mesmo enunciado: Aprumo 5/6, Rust 6/6, Go 4/6,
Python 5/6 — com a ressalva honesta de que língua nova paga o
contexto que as outras já têm no treino do modelo (~150
tokens/tarefa). Amostra pequena, um modelo, uma rodada: método
e número bruto, não veredito.

**Web em português:** declarações de estilo tipadas em
português (89 métodos; mapa cru só como `Estilo.legado`
nomeado), seletor descendente/pseudo sem seletor cru, ícone
vetorial como dado conferido, botão/ligação com filhos
focáveis e `Interação.mostrar_e_ocultar` com `aria-expanded`
certo nos dois sentidos. **Mapa de origem** Aprumo→C com nome
português, gramática de editor, LSP mínimo e ABI/FFI versionada
em `ferramentas/`.

**Mundo de jogo (7.26):** mecanismos de reels de jogo trazidos
como chamadas em português fora do núcleo
(`aprumo contexto dominio:jogo`, 6.311 B): otimização de
quadro (`Mundo.limitar_pixels`, instanciar repetidos, cortar
fora do quadro/escondidos, detalhe por distância, qualidade
automática), impacto em 12 camadas com som gerado, missão com
salvamento versionado, criatura com aviso de ataque e janela
de vulnerabilidade, química por material/elemento e movimento
procedural entre poses. Limite nomeado: movimento neural de
terceiro não é embutido fingindo ser nosso — só via
interpretador de estrangeiras (7.10), com licença e GPU
conferidas. O Labirinto realista da página ganhou som gerado
em código: tiro, impacto por material, vidro, item, porta,
dano, passo e ambiente de tocha, sem arquivo de áudio.

> Não confundir com outros projetos chamados Aprumo (método de
> modelagem de processos, sistemas de gestão, frameworks): esta
> é a linguagem de programação.

## Medição, com ressalva

Mesmo programa, mesmo algoritmo, mesma entrada, saída idêntica
conferida nos lados — fontes, método e script reproduzível em
[`benchmarks/`](benchmarks/README.md):

| Cenário | Aprumo | Blood | Rust |
|---|---:|---:|---:|
| Projeto grande: 6.000 versões ramificadas, consultadas e soltadas (perfil árvore) | **86,5 ms** | 108,6 ms | 780,1 ms |
| Curto: conta fib(28) / lista / texto (perfil rápido) | 2,6 / 1,6 / 1,3 ms | 3,8 / 1,1 / 1,1 ms | 3,1 / 1,3 / 1,2 ms |

Pico de memória no cenário grande: 9,2 MiB nos três.
Ressalvas sem maquiagem: é **um** cenário de projeto grande,
não veredito geral de linguagem; o Blood é **pré-alfa
(0.0.28)** e o número pode mudar; no curto, a conta é dominada
pela partida do processo e lista/texto ainda ficam atrás do
Blood por pouco. Empate no curto, vitória no grande — medição,
nunca promessa.

## Como rodar

O caminho deste pacote requer Python 3 (o bootstrap acima) e,
para compilar nativo, `gcc`.

```bash
./aprumo/aprumo verificar exemplos/saudacao.apr
./aprumo/aprumo testar exemplos/saudacao.apr
./aprumo/aprumo executar exemplos/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo contexto            # fluência embutida para IA
./aprumo/aprumo api exemplos/saudacao.apr
./aprumo/aprumo formatar exemplos/conta.apr
./aprumo/aprumo compilar exemplos/conta.apr --perfil rapido -o /tmp/conta
python3 conformidade/rodar.py       # suíte de conformidade
```

## O que tem aqui

- `ESPECIFICACAO-v0.1.md` — a especificação completa.
- `REGRAS.md` — as regras consolidadas do desenho.
- `aprumo/` — a ferramenta de bootstrap: verificador,
  interpretador, formatador, gerador nativo para C e contexto
  embutido.
- `exemplos/` — programas de exemplo, incluindo orçamento com
  vocabulário declarado.
- `conformidade/` — a suíte: passa, recusa nomeando o código,
  avisos, e equivalência interpretador × nativo nos dois perfis.
- `dicionario/` — correspondência inglês → Aprumo por contexto
  e o mapa do dicionário pt-BR (a fonte VERO do LibreOffice não
  vem no pacote; `dicionario/MAPA.md` diz de onde baixar e como
  indexar).
- `benchmarks/` — fontes exatas das medições Aprumo × Rust ×
  Blood × C, método, tabelas e script reproduzível
  (`make -C benchmarks curto|grande`).
- `provas/` — o corvo v3 e o reel v3 renderizados pela própria
  linguagem, fonte `.apr` ao lado do PNG/MP4 gerado, e cenas do
  construtor próprio. Reproduzir os quadros do vídeo exige as
  fontes Archivo ao lado da fonte, que não vêm no pacote;
  narração e montagem MP4 são passos externos nomeados no
  cabeçalho de `provas/video-v3.apr`.
- **[Corvus Pet](https://github.com/Velkon-Developers/corvuspet)** —
  aplicação real multiplataforma (Windows, Linux e Android)
  escrita em Aprumo: pet de tela com cérebro de rede neural
  pulsada de 470 neurônios, emoções e memória local que aprende
  com carinho e consequência. Inspirado no Pestinha de
  mille-okws, com crédito; código, frases e desenho nossos.
- **Banco versionado com viagem no tempo** (`capacidades/banco-versionado.apr`,
  seção 7.22) — API HTTP JSON e consulta estilo GraphQL sobre
  versões imutáveis: cada gravação é um ramo que guarda só a
  diferença, ler versão antiga é viajar no tempo. Medido em
  02/01/2027 nesta máquina, HTTP sequencial local no
  interpretador, sem x1 contra outra linguagem: 6.000 versões
  ramificadas gravadas em 5,608 s (1.070/s), 3.000 leituras de
  versões antigas conferidas em 3,113 s (964/s), RSS de
  27,0 MiB. Reproduzir: `python3 benchmarks/medir_banco.py`.
  Limites nomeados: sem persistência em disco, sem fusão de
  ramos, servidor sequencial local sem TLS, gerador nativo
  recusa nomeando (APR603).
- **Sandbox de agente MCP** (`aprumo mcp`, seção 7.23) —
  servidor Model Context Protocol por stdio com ferramentas
  `executar_aprumo`/`verificar_aprumo`/`contexto_aprumo`:
  capacidade só existe se o hospedeiro conceder
  (`--permitir Nome[:restrição]`); declarada sem concessão
  recusa `APR701` antes de executar, sem declarar é `APR402`,
  `importe` é `APR703`, tempo esgotado é `APR702`.
  `Estrangeiras`/`Servidor` nunca entram. Prova com cliente
  MCP real: `python3 capacidades/provar-mcp.py` (14/14).
  Limites nomeados: sem transporte HTTP, sem recursos/prompts
  do MCP, sem isolamento de núcleo de sistema operacional.
- **Labirinto realista** (`capacidades/labirinto-realista.apr`,
  seção 7.24) — as 30 técnicas nomeadas do reel de
  referência como mecanismo: operação booleana, chanfro,
  kit modular, triplanar, deslocamento, ambientação,
  traçado de caminhos aproximado, redução de ruído, poeira,
  anisotropia, desgaste, mira holográfica, recuo por mola,
  luz dinâmica, corpo rígido, fluidos por partícula, calor,
  paralaxe, ricochete, Voronoi, destruição procedural,
  exposição, flare anamórfico, grão de filme. Jogável na
  página, abaixo da versão simples.
- **Som procedural** (`capacidades/som.apr`, seção 7.25) —
  fecha imagem + vídeo + som 100% `.apr`, sem biblioteca
  externa: `Som.nota` em português com harmônicos,
  `Som.melodia`, `Som.grãos` (partículas sonoras),
  ruído determinístico, envelope ADSR, filtros, eco e
  reverberação; `para_wav()` codifica PCM 16 bits mono
  44100 Hz pela própria língua. Peça da casa de 10,01 s
  tocando na página; renderização medida em ~3,5 s no
  interpretador nesta máquina (mais rápido que tempo
  real). Limites nomeados: mono, sem MP3/MIDI/FM, som
  nativo ao vivo e gerador nativo fora (APR603).
- `site/` — página de apresentação gerada pela própria Aprumo
  (`site/pagina.apr` → `site/index.html`), com o selo visível
  na página.
- `ferramentas/` — mapa de origem, editor, LSP mínimo e ABI/FFI.
- `dominios/` — manifestos dos domínios arte, pet, banco, agente, som e jogo, fora do núcleo.
- `docs/` — desenho, bifurcação de perfis e auditorias
  (arte/conta, realismo, intérprete, modelagem, construtor,
  vídeo) e a análise de dados de imagens de referência.

## Licença

Apache-2.0 — ver `LICENSE`. Especificação, compilador e
biblioteca padrão sob a mesma licença. Contribuição pelo
processo comum de fork e pull request; a especificação e a
suíte de conformidade são a régua: mudança de linguagem entra
com especificação, correspondência e teste juntos.
