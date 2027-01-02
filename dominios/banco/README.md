# Domínio banco versionado — biblioteca de domínio

Fora do núcleo da Aprumo, como arte e pet. Manifesto em
`manifesto.json`, contexto sob demanda em
`aprumo contexto dominio:banco`; `aprumo contexto nucleo`
não carrega banco.

- `BancoVersionado` é valor imutável: cada versão guarda
  pai, mensagem e só a diferença. Ramo a partir de
  qualquer versão sem copiar a história; ler versão
  antiga é viagem no tempo.
- Serviço com estado é `ServiçoDeRede.com_banco(banco,
  tratador)` com tratador puro devolvendo
  `RespostaDoBanco`; o hospedeiro só troca a referência.
- Prova da casa: `casa/banco-versionado.apr` (API JSON +
  consulta estilo GraphQL), conformidade em
  `conformidade/passa/banco-versionado.apr`, medição em
  `medicao/medir_banco.py`.
- Fora nomeado: persistência em disco, fusão de ramos,
  poda de versões, valor além de Texto, concorrência,
  TLS e gerador nativo (APR603).
