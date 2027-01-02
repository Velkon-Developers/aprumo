# Capacidades multimodais — exemplos em texto

Programas completos da Aprumo além da conta: página web,
jogo, serviço, dados tipados e vídeo, todos como dado
conferido na mesma língua (seções 7.13 a 7.24 da
especificação). HTML/CSS/JS, JSON/XML/YAML e GIF são saída
gerada; escrever é sempre em português. Preços são de
demonstração. Rode da raiz do pacote com
`./aprumo/aprumo executar capacidades/<arquivo>.apr` e
confira os blocos `teste` com
`./aprumo/aprumo testar capacidades/<arquivo>.apr`.

- `pagina.apr` — página de apresentação inteira nascida em
  Aprumo (7.16): estrutura semântica, estilo/layout
  responsivo e interatividade fechada como dado; gera
  `pagina.html` ao lado do programa. O elemento de vídeo
  aponta para `video-apresentacao.mp4` ao lado da página
  gerada — troque pelo seu arquivo.
- `jogo.apr` — jogo de coleta jogável no navegador (7.19):
  tela, placar, cores e ritmo declarados; o JavaScript é
  gerado pelo construtor fechado `Interação.jogo`. Gera
  `jogo.html`; setas/WASD ou ponteiro coletam, P pausa,
  R reinicia.
- `servico.apr` — API como dado (7.18): catálogo tipado
  servido por rotas declaradas, consulta estilo GraphQL no
  corpo, pedido de cliente decodificado pelo tipo e página
  gerada. Rotear é puro; só a capacidade `Servidor` abre a
  porta local: `./aprumo/aprumo executar
  capacidades/servico.apr -- 8765 uma` atende um pedido e
  encerra (sem `uma`, serve até interromper). Sem TLS nesta
  fatia, nomeado no arquivo.
- `dados.apr` — o mesmo registro tipado sai em JSON, XML e
  YAML conferidos contra o tipo, volta de cada formato
  provando igualdade e responde consulta só com os campos
  pedidos (7.17). `dados.json`, `dados.xml` e `dados.yaml`
  ao lado são a saída dele; executar regrava os três.
- `video-velkon-rapido.apr` — peça de apresentação em vídeo
  (7.13): cena como dado se movendo no tempo, quadros como
  função pura do índice renderizados em paralelo e guardados
  só pela diferença; escreve `video-velkon-rapido.gif` ao
  lado do programa, sem gerador externo.

Fonte tipográfica verdadeira (TTF, 7.15) não tem exemplo
solto aqui porque fonte é binário: o mecanismo está na
especificação e na ferramenta (`Fonte.de(octetos)`), e a
prova em texto é `conformidade/compila/fonte-ttf.apr` — a
suíte roda essa prova quando os arquivos
`conformidade/fontes/Archivo-*.ttf` estão presentes e a pula
nomeando quando não estão.

- `banco-versionado.apr` — banco versionado com viagem no
  tempo (7.22), API HTTP JSON e consulta estilo GraphQL.
- `provar-mcp.py` — prova do sandbox de agente MCP (7.23)
  com cliente real: `python3 capacidades/provar-mcp.py`.
- `labirinto.apr` / `labirinto-realista.apr` — Labirinto do
  Corvo simples (7.20) e realista com as 24 técnicas
  nomeadas (7.24), jogáveis na página.
