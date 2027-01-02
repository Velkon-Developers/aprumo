# Domínio som procedural — biblioteca de domínio

Fora do núcleo da Aprumo, como arte, pet, banco e agente.
Manifesto em `manifesto.json`, contexto sob demanda em
`aprumo contexto dominio:som`; `aprumo contexto nucleo`
não carrega som.

- `Som` é valor imutável mono a 44100 Hz. Síntese é conta
  pura: `Som.tom` com forma nomeada, `Som.nota` em
  português com harmônicos, `Som.melodia`, `Som.ruído`
  determinístico e `Som.grãos` — partículas sonoras.
- Edição devolve valor novo: misturar, acrescentar,
  envelope ADSR, filtros de um polo, eco e reverberação.
- Saída nossa: `para_wav()` PCM 16 bits e `para_svg()`
  forma de onda; tocar na página é `Elemento.áudio`.
- Prova da casa: `casa/som.apr` gera `casa/som-aprumo.wav`;
  conformidade em `conformidade/passa/som-procedural.apr`.
- Fora nomeado: estéreo, taxa configurável, MP3/OGG,
  microfone, MIDI, FM, som nativo ao vivo e gerador
  nativo (APR603).
