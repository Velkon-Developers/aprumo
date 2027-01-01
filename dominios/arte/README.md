# Domínio arte/3D/vídeo — biblioteca de domínio

Fora do núcleo da Aprumo (fatia 3 do plano de 01/01/2027).
Núcleo = tipos, capacidades, conta conferida e erros; arte, cena
3D, tipografia e vídeo vivem aqui, com manifesto próprio
(`manifesto.json`), para a superfície visual não atrasar o ponto
fixo do compilador nem inchar o contexto de quem escreve programa
comum.

- Contexto sob demanda: `aprumo contexto dominio:arte`
  (regras do domínio + tipos + assinaturas dos donos do domínio).
- `aprumo contexto nucleo` não carrega cena, imagem nem vídeo.
- Semântica não mudou: os tipos continuam conferidos pelo mesmo
  conferidor; o desacoplamento é de contexto/manifesto/identidade,
  não de execução. Conformidade é a prova.
