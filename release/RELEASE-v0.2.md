# Aprumo v0.2 — ponto fixo, contexto em camadas e web em português

- **Ponto fixo fechado:** motor em Aprumo compila a si mesmo,
  C das gerações 1 e 2 idêntico byte a byte; `importe`
  multi-módulo, `Octetos` e `Estrangeiras` no subconjunto.
- **Conformidade 185/185** no projeto e 185/185 executáveis
  neste pacote (rodada de 02/01/2027), mais 1 prova pulada nomeada no pacote
  (`fatia22/fonte-ttf`: fontes Archivo binárias fora do
  snapshot UTF-8; roda no projeto).
- **Contexto em camadas e selos:** núcleo 25.350 B sem
  arte/3D/vídeo, som nem mundo de jogo (domínios próprios), contexto por tarefa/bloco,
  cabeçalho só de selos com vencimento. Eval cego: pass@1 6/6
  com 2.269 tokens/tarefa no contexto enxuto; comparação
  Aprumo 5/6, Rust 6/6, Go 4/6, Python 5/6, com ressalvas no
  README.
- **Web em português:** estilo tipado (89 métodos), seletor
  descendente/pseudo, ícone vetorial como dado, botão com
  filhos focável, `mostrar_e_ocultar` com aria certo.
- **Ferramentas:** mapa de origem Aprumo→C, gramática de
  editor, LSP mínimo, ABI/FFI versionada.
- Labirinto do Corvo com HUD de objetivo, marca de acerto,
  som gerado e easter egg; Vértice Private em
  `capacidades/vertice.apr` com números que somam.

- **Sandbox de agente MCP:** `aprumo mcp` por stdio,
  capacidade só com concessão do hospedeiro, fuga recusada
  nomeando (APR701/APR402/APR703/APR702), prova 14/14 com
  cliente MCP real em `capacidades/provar-mcp.py`.

- **Som procedural:** melodia em português, grãos
  (partículas sonoras), eco/reverberação e WAV PCM
  codificado pela língua (7.25); peça de 10,01 s na página.

Limites nomeados no README e em `motor/BOOTSTRAP.md`. Apache-2.0.
- **Mundo de jogo (7.26):** otimização de quadro, impacto em
  12 camadas com som gerado, missão versionada, criatura com
  aviso/vulnerabilidade, química por material/elemento e
  movimento procedural — domínio fora do núcleo, chamadas em
  português; movimento neural de terceiro só via estrangeiras.
  Labirinto realista com som gerado em código, sem arquivo.
