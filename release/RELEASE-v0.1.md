# Aprumo v0.1 — notas da release

Linguagem de programação em português inteiro, feita por IA
para IA tirar o melhor de si, servindo também a humanos.

## O que entra

- Núcleo com capacidades explícitas como parâmetro (sem
  autoridade ambiente), erro como valor (`Resultado`/
  `Opcional`, `caso` exaustivo), conta conferida com
  `resultado(...)`, semântica brasileira (`19_90`,
  `64 milhões`, `10%`).
- Motor próprio escrito em Aprumo (leitor, conferidor,
  gerador e linha de comando), caminho nativo sem Python:
  `verificar`, `compilar`, `executar`, `contexto`, `api`,
  `formatar`. Limite honesto: subconjunto atual, o motor
  ainda não compila a si mesmo inteiro e fora do subconjunto
  recusa `APR603` nomeando; Python fica como legado de
  bootstrap/referência e o compilador C do sistema faz o
  passo final.
- Suíte de conformidade do projeto: 166/166. No pacote
  público, 165/165 executáveis mais 1 prova pulada nomeada
  (arquivo de recusa com codificação inválida intencional,
  que não viaja em snapshot UTF-8).
- Capacidades multimodais: página web como dado, jogo,
  serviço HTTP, dados tipados JSON/XML/YAML e consulta
  estilo GraphQL, arte/construtor 3D, fonte tipográfica
  verdadeira e vídeo próprio.
- Benchmarks reprodutíveis em `benchmarks/` com ressalvas:
  empate no curto, vitória no cenário grande medido
  (86,5 ms × 108,6 ms Blood × 780,1 ms Rust, 9,2 MiB).
- Página de apresentação gerada pela própria Aprumo em
  `site/`, com vídeo em português e em inglês e playground
  WebAssembly do verificador.

## Anexos esperados

- `aprumo-windows.zip` — motor nativo para Windows x86_64,
  sem Python, com `exemplo.apr` de prova e instruções em
  português (`WINDOWS-LEIA-ME.md` nesta pasta).
  SHA-256: `e8662a2738757b7d8d31c5126e5a63121afa87f5958b1254c926115ed6e2ef1d`
- `video-v3.mp4` — reel de apresentação renderizado pela
  Aprumo. SHA-256:
  `e0178a58e1e054cb12c9739294b04cb15f6f979716c66da80828603263eb0077`
- `video-v3-en.mp4` — English cut, mesmo motor de vídeo.
  SHA-256:
  `3287f2a52918e03ce95624f46a373d8aae2f924331bc0f38d5f1f1729ed6b9fd`

Licença Apache-2.0.
