# Domínio jogo — mundo, impacto, missão, química, movimento

Fora do núcleo da Aprumo, como arte, pet, banco, agente e som.
Manifesto em `manifesto.json`, contexto sob demanda em
`aprumo contexto dominio:jogo`; `aprumo contexto nucleo`
não carrega jogo.

Nasceu dos seis reels que Caio mandou em 02/01/2027, mecanismo
aprendido e reescrito nosso, tudo em português:

- `Mundo` conta desenho/triângulo/pixel e otimiza por chamada
  nomeada: limitar pixel, instanciar repetido, distância de
  vista, juntar parte, atlas, detalhe por distância, sombra
  pequena, luz assada, reserva, tempo por quadro, cortar fora
  do quadro, cortar escondido e qualidade automática. Cena
  viva: brilho, pegada, coletável, evento em linha do tempo.
- `Impacto` é o mesmo golpe em 12 camadas: mira, rastro, trava,
  faísca, onda, poeira, reação, estilhaço, clarão,
  congelamento, tremor e som gerado em código.
- `Missão` em fases salva com versão; `Criatura` decide parada,
  percebeu, ruge, vai bater e guarda aberta.
- `Química` é material + elemento + estado: fogo se espalha
  sozinho, água apaga/molha, gelo congela, vento empurra,
  raio busca metal, ar quente sobe.
- `Movimento` preenche pose entre origem e destino por estilo.
  Modelo neural de movimento é estrangeiro pela intérprete,
  nunca fingido nosso.

Prova da casa: `casa/mundo-de-jogo.apr`; conformidade em
`conformidade/passa/mundo-de-jogo.apr`.
Fora nomeado: renderização 3D nova, física geral,
rede/multijogador, salvamento em disco, modelo neural e
gerador nativo (APR603).
