# Domínio pet de tela — biblioteca de domínio

Fora do núcleo da Aprumo, como arte/3D/vídeo saíram na
v0.2. Núcleo = tipos, capacidades, conta conferida e
erros; o pet de tela (`Pet`, `Cérebro`, `Corpo`,
`Plataforma`) vive aqui, com manifesto próprio
(`manifesto.json`), para a superfície do pet não atrasar
o ponto fixo do compilador nem inchar o contexto de quem
escreve programa comum.

- Contexto sob demanda: `aprumo contexto dominio:pet`
  (regras do domínio + assinaturas dos donos do domínio).
- `aprumo contexto nucleo` não carrega pet.
- Semântica não mudou: os tipos continuam conferidos pelo
  mesmo conferidor; o desacoplamento é de
  contexto/manifesto/identidade, não de execução.
  Conformidade é a prova (`conformidade/passa/corvo-pet.apr`).
- Saídas do domínio: `Pet.para_c()` (desktop Win32/X11) e
  `Pet.para_android()` (aplicativo Android), geradas dos
  runtimes da casa em `aprumo/corvo_pet_runtime.c.txt` e
  `aprumo/corvo_pet_android.kt.txt`. C e Kotlin são saída
  gerada, nunca escritos à mão pelo programa Aprumo.

## Autonomia clean-room

O mecanismo foi inspirado no Pestinha
(mille-okws/pestinha), com crédito; código, frases,
desenho e personagem são da casa, escritos do zero em
Aprumo, sem copiar código, texto ou imagem do projeto
GPL. O desenho próprio está na língua: `Pet.corvo` como
dado fechado, `Cérebro` pulsado puro e testável,
`Corpo` físico puro — a prova não é só o output C, é o
programa `.apr` conferido e testado pela suíte.
