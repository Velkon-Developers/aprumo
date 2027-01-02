# Domínio agente — sandbox MCP

Fora do núcleo da Aprumo, como arte, pet e banco. Manifesto em
`manifesto.json`, contexto sob demanda em
`aprumo contexto dominio:agente`; `aprumo contexto nucleo`
não carrega agente.

- `CaixaDeAreia` é política como dado imutável: nasce fechada
  (só `Diário` e `Argumentos`), `permitir(nome)` abre nome a
  nome devolvendo `Resultado`, e `Estrangeiras`/`Servidor`
  nunca entram.
- `aprumo mcp` serve o Model Context Protocol por stdio
  (JSON-RPC 2.0, uma mensagem por linha), compatível com o
  handshake `initialize` e com `server/discover` da revisão
  nova. Ferramentas: `executar_aprumo`, `verificar_aprumo` e
  `contexto_aprumo`.
- A segurança mora no manifesto: capacidade declarada na
  assinatura de `principal` fora da concessão do hospedeiro
  recusa `APR701` antes de executar; usar sem declarar é
  `APR402` do conferidor; `importe` recusa `APR703`; tempo
  esgotado é `APR702`. Execução em processo filho com teto de
  tempo, memória e saída, ambiente limpo e pasta temporária.
- Concessão é do hospedeiro, nunca do modelo:
  `aprumo mcp --permitir LeituraDeArquivos:/pasta
  --permitir Rede:exemplo.com`.
- Prova da casa: `casa/provar_mcp.py` (cliente MCP real por
  stdio, fugas recusadas nomeando), conformidade em
  `conformidade/passa/agente-sandbox.apr`.
- Fora nomeado: transporte HTTP, recursos/prompts do MCP,
  concessão de estrangeiras/servidor, importe na caixa e
  gerador nativo (APR603).
