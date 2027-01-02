[Leia em português](README.md)

# Aprumo — a programming language in Portuguese, made by AI for AI

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE) [![Status: Development](https://img.shields.io/badge/Status-Development-orange.svg)](https://github.com/Velkon-Developers/aprumo) [![Suite: 185/185](https://img.shields.io/badge/Suite-185%2F185-brightgreen.svg)](#) [![Release: v0.2](https://img.shields.io/badge/Release-v0.2-informational.svg)](https://github.com/Velkon-Developers/aprumo/releases/tag/v0.2) [![Playground: Wasm](https://img.shields.io/badge/Playground-Wasm-c9a227.svg)](https://velkon-developers.github.io/aprumo/playground.html)


> A plumb line (*fio de prumo*) shows where the wall is crooked.
> Aprumo shows where the program is crooked — in Portuguese,
> naming what is missing.

[![Raven rendered by Aprumo itself — click for the .apr source](https://velkon-developers.github.io/aprumo/corvo-v3.svg)](provas/corvo-v3.apr)

*The raven above is not a model-generated image and uses no
external texture: it is [`provas/corvo-v3.apr`](provas/corvo-v3.apr)
computing light, material and feathers in the language itself,
and the PNG is encoded by it. The launch reel likewise:
[video](https://github.com/Velkon-Developers/aprumo/releases/download/v0.1/video-v3.mp4) ·
[.apr source](provas/video-v3.apr).*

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

Reading the block: `19_90` is nineteen-ninety, the way the
price is spoken; `64 milhões` is a number with a Portuguese
scale word; `10%` is an exact ratio, not a float; `seja`
bindings infer their type locally and `[]` gets its type from
context; `Diário` (journal/log) is an explicit capability in
the signature — without it, the function cannot write anywhere;
checked arithmetic returns `Resultado<…, ErroDeConta>` and the
exhaustive `caso` (match) handles both `Certo` (Ok) and `Erro`
(Err). Real output of this block (`verificar`, `executar` and
`testar` all passing on the in-house toolchain):

```text
café: 19,90 · com 10% de desconto: 17,9100 · orçamento: 64000000 · extras: 0
```

Aprumo is a programming language **designed by an AI, for AI to
understand** and get the best out of, while also serving humans
for applications, automation and services. It is the inverse of
the usual path: a common language is born from humans and the AI
learns to use it; Aprumo is born for the AI and the human learns
with it.

Two things at once, which do not usually go together:

1. **Made by AI, for AI** — a specification that fits in
   context, diagnostics that teach the fix, examples that are
   tests, one predictable name per operation, and fluency built
   into the toolchain (`aprumo contexto` prints the language
   pack an AI needs to write it without guessing).
2. **Portuguese, whole** — keywords, types, standard library,
   errors, documentation and examples in Brazilian Portuguese.
   It is not an English language with the words swapped: where
   Portuguese builds differently, Aprumo follows Portuguese
   (`19_90` is nineteen-ninety, `64 milhões` is a scaled number,
   `10%` is an exact ratio, the plural is one `s`).

Translating the other languages is part of the project:
`dicionario/correspondencia.json` maps the English repertoire
term by term **by context** to its Portuguese equivalent —
including the refused concept (`null` exists only as `Nenhum`
inside `Opcional`; `any` does not exist).

## Design vocabulary, in CS terms

- **Structural Provenance & Content-Addressable AST**
  (*tronco-DNA* / *selo*): versioned collections keep a
  provenance trunk recording how each version was built, and
  every branch carries a deterministic content seal (hash).
  A new version shares sectors with its head instead of copying
  the whole structure; seal equality short-circuits comparison,
  and a doubt about a branch is resolved seal-against-seal
  without materializing it.
- **Zero-Copy Tree Pruning** (*lenhador*, the woodcutter):
  when the last version reaching a sector is dropped, the
  sector goes to quarantine and is pruned/reused by inspecting
  the grain — shared sectors are only reclaimed when the last
  version that reaches them dies. No copying to branch, no
  accumulation of dead versions.
- **Context-Aware Semantic Dispatch**: methods and operations
  dispatch on the receiving type and context, local and
  context-driven type inference fill in what the context
  already determines (`seja`, `[]` typed by its surroundings),
  and the English→Aprumo correspondence records which sense of
  a term holds in each context instead of pretending an English
  word has a single translation.
- **Explicit Capability-Based Security**: there is no ambient
  authority. Disk, network, clock and randomness exist only if
  they enter the signature as capability parameters
  (`LeituraDeArquivos`, `Diário`, …); a function without a
  capability is pure with respect to it, and tests inject fake
  capabilities instead of touching the real disk.

Two native profiles, chosen at the start of a project: the
**tree that blooms** (*árvore*) for large projects — shared
sectors, provenance trunk, seals, woodcutter pruning — and the
**bullet train** (*trem-bala*, `--perfil rapido`) for
small/fast programs — linear arena, seal as travel ticket.

## Status

v0.2, built in the open. **Conformance suite: 185/185 in the project and 185/185 runnable in this package** (2027-01-02 run, including Corvo Pet, fake foreign capabilities, the executing Wasm playground, the Portuguese context suite, the time-travel versioned database, the MCP agent sandbox, the realistic labyrinth with generated sound, procedural sound and the game world domain), plus **1 named skipped proof** in this package: `fatia22/fonte-ttf`, because the real Archivo fonts (400/700/900) are binary and cannot travel in a UTF-8 snapshot — it runs and passes in the project. The composition differs by one item: the package also formats `exemplos/orcamento.apr` (the in-house program does not travel; the equivalent public example stands in for slices 6/7) and skips the TTF font proof. The intentionally invalid-encoding refusal (`conformidade/recusa/ingles-codificacao.apr`) also cannot travel in UTF-8; the suite generates it byte for byte before running, so it executes on both sides instead of being skipped.
Capabilities as parameters, errors as values
(`Resultado`/`Opcional`, exhaustive `caso`), checked arithmetic
via `resultado(...)`, local and context-driven inference, a
canonical formatter, an interpreter, and a native Aprumo → C
generator with the two profiles above. Art, a 3D builder,
video and web pages are values in the same language under the
same type discipline: image, scene, typeface and HTML are born
from `.apr` code, as `provas/` and `site/` demonstrate.

**Native path without Python.** The toolchain itself — written
in Aprumo — runs as a native executable, proven with no
`python3` on the path: `verificar` (check), `compilar`
(compile), `executar` (run), `testar` (test), `contexto`
(context), `api` and `formatar` (format) all work, and the generated executable
runs. The system C compiler is still invoked for the final
step, as in any language that emits C.

**Fixed point closed (2027-01-01):** the Aprumo engine compiles
itself — generations 1 and 2 emit byte-identical C (SHA-256
`1aaeec8f…` in `motor/BOOTSTRAP.md`; 1,963,884-byte C,
3,179,504-byte executable), with multi-module `importe` and a
real namespace (the same name in different modules does not
collide), `Octetos` and `Estrangeiras` — including foreign
floats without libffi, via typed dispatch — in the engine
subset, and `testar` running each test in isolation, with fake
capabilities only inside tests. Named limits: outside the
subset (`Decimal`, general `Mapa`, art/video/font, network,
clock) refuses with `APR603` naming the limit; local shadowing
of a module name and types declared after use still diverge
from the reference. The Python toolchain remains the declared
bootstrap scaffolding and equivalence reference.

**Layered context and seals:** `aprumo contexto nucleo`
(25,350 B, art/3D/video moved to their own domain in
`dominios/arte/`), per-task and per-block context, seal-only
headers and verified resolution; changed source, expired seal,
refusal. Blind eval, small model, fresh tasks, hidden tests:
per-task context scored **pass@1 6/6 at 2,269 tokens/task**
versus 7,220 for the whole core; tool-pulled blocks 1,365
tokens at 5/6 (6/6 after retry); seal headers 1,283 tokens at
5/6. Four-language comparison, same prompt: Aprumo 5/6, Rust
6/6, Go 4/6, Python 5/6 — honestly noting a new language pays
the context the others already have in model training (~150
tokens/task). Small sample, one model, one round.

**Web in Portuguese:** typed style declarations in Portuguese
(89 methods; raw maps only as named `Estilo.legado`),
descendant/pseudo selectors without raw selector text, vector
icons as checked data, focusable buttons/links with children,
and `Interação.mostrar_e_ocultar` with correct `aria-expanded`
both ways. Source map Aprumo→C (named *mapa de origem*),
editor grammar, minimal LSP and versioned ABI/FFI in
`ferramentas/`.

> Not to be confused with other projects named Aprumo (process
> modelling methods, management systems, frameworks): this is
> the programming language.

## Measurement, with caveats

Same program, same algorithm, same input, identical output
checked across sides — exact sources, method and a reproducible
script in [`benchmarks/`](benchmarks/README.md):

| Scenario | Aprumo | Blood | Rust |
|---|---:|---:|---:|
| Large project: 6,000 branched, queried and dropped versions (tree profile) | **86.5 ms** | 108.6 ms | 780.1 ms |
| Short: fib(28) arithmetic / list / text (fast profile) | 2.6 / 1.6 / 1.3 ms | 3.8 / 1.1 / 1.1 ms | 3.1 / 1.3 / 1.2 ms |

Peak memory in the large scenario: 9.2 MiB on all three sides.
Caveats, no makeup: this is **one** large-project scenario, not
a general verdict on languages; Blood is **pre-alpha (0.0.28)**
and the number can move either way; in the short programs the
arithmetic case is dominated by process startup and list/text
still trail Blood slightly. A tie on the short, a win on the
large — measurement, never a promise.

## Running it

The path in this package requires Python 3 (the bootstrap
above) and, to compile natively, `gcc`. Commands are in
Portuguese, like everything else:

```bash
./aprumo/aprumo verificar exemplos/saudacao.apr   # type/capability check
./aprumo/aprumo testar exemplos/saudacao.apr      # run test blocks, fake capabilities
./aprumo/aprumo executar exemplos/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo contexto                          # built-in fluency pack for AI
./aprumo/aprumo api exemplos/saudacao.apr         # public items with signatures
./aprumo/aprumo formatar exemplos/conta.apr       # canonical formatter
./aprumo/aprumo compilar exemplos/conta.apr --perfil rapido -o /tmp/conta
python3 conformidade/rodar.py                     # conformance suite
```

## What is here

- `ESPECIFICACAO-v0.1.md` — the full specification (Portuguese).
- `REGRAS.md` — the consolidated design rules.
- `aprumo/` — the bootstrap toolchain: checker, interpreter,
  formatter, native C generator and embedded context.
- `exemplos/` — example programs, including a quote/budget tool
  with declared vocabulary.
- `conformidade/` — the suite: pass cases, refusals naming the
  diagnostic code, warnings, and interpreter × native
  equivalence in both profiles.
- `dicionario/` — English → Aprumo correspondence by context
  and the pt-BR dictionary map (the VERO source from LibreOffice
  is not bundled; `dicionario/MAPA.md` says where to download
  it and how to index it).
- `benchmarks/` — exact sources of the Aprumo × Rust × Blood ×
  C measurements, method, tables and a reproducible script
  (`make -C benchmarks curto|grande`).
- `provas/` — the v3 raven and the v3 reel rendered by the
  language itself, `.apr` source next to the generated PNG/MP4,
  plus scenes from the in-house builder. Reproducing the video
  frames requires the Archivo fonts next to the source, which
  are not bundled; narration and MP4 assembly are external
  steps named in the header of `provas/video-v3.apr`.
- **[Corvus Pet](https://github.com/Velkon-Developers/corvuspet)** —
  a real cross-platform application (Windows, Linux and Android)
  written in Aprumo: a desktop pet with a 470-neuron spiking
  neural network brain, emotions and local memory that learns
  from affection and consequences. Inspired by mille-okws's
  Pestinha, with credit; code, lines and artwork are ours.
- **Versioned database with time travel** (`capacidades/banco-versionado.apr`,
  section 7.22) — HTTP JSON API and GraphQL-style queries over
  immutable versions: each write is a branch storing only the
  diff, reading an old version is time travel. Measured
  2027-01-02 on this machine, sequential local HTTP on the
  interpreter, no head-to-head against another language:
  6,000 branched versions written in 5.608 s (1,070/s), 3,000
  verified reads of old versions in 3.113 s (964/s), 27.0 MiB
  RSS. Reproduce: `python3 benchmarks/medir_banco.py`. Named
  limits: no disk persistence, no branch merging, sequential
  local server without TLS, native generator refuses by name
  (APR603).
- **MCP agent sandbox** (`aprumo mcp`, section 7.23) —
  Model Context Protocol server over stdio with
  `executar_aprumo`/`verificar_aprumo`/`contexto_aprumo`
  tools: a capability only exists if the host grants it
  (`--permitir Name[:restriction]`); declared without a
  grant refuses `APR701` before running, undeclared use is
  `APR402`, `importe` is `APR703`, timeout is `APR702`.
  Foreign libraries and server capability never enter.
  Proof with a real MCP client:
  `python3 capacidades/provar-mcp.py` (14/14). Named
  limits: no HTTP transport, no MCP resources/prompts, no
  OS-kernel isolation.
- **Realistic labyrinth** (`capacidades/labirinto-realista.apr`,
  section 7.24) — the 30 named techniques from the
  reference reel as mechanisms, playable on the page below
  the simple version.
- **Procedural sound** (`capacidades/som.apr`, section
  7.25) — closes image + video + sound 100% `.apr`, no
  external library: Portuguese `Som.nota` with harmonics,
  `Som.melodia`, `Som.grãos` (sound particles),
  deterministic noise, ADSR envelope, filters, echo and
  reverb; `para_wav()` encodes 16-bit PCM mono 44100 Hz
  in the language itself. A 10.01 s house piece plays on
  the page; rendering measured at ~3.5 s in the
  interpreter on this machine (faster than real time).
  Named limits: mono only, no MP3/MIDI/FM, live native
  sound and native generator out (APR603).
- `site/` — presentation page generated by Aprumo itself
  (`site/pagina.apr` → `site/index.html`), with the seal
  visible on the page.
- `docs/` — design, the profile bifurcation and audits (art /
  arithmetic, realism, interpreter, modelling, builder, video)
  plus the reference-image data analysis.

## License

Apache-2.0 — see `LICENSE`. Specification, compiler and
standard library under the same license. Contributions follow
the usual fork and pull-request process; the specification and
the conformance suite are the yardstick: a language change
lands with specification, correspondence and test together.
