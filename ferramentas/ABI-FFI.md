# ABI/FFI da Aprumo — versão 0.1 (01/01/2027)

Fronteira estrangeira é a capacidade `Estrangeiras` (fatia 17, a
intérprete): só entra por parâmetro, restrita a nomes exatos
(`restritas_a` compõe interseção), nunca ambiente solto.

- Assinatura declarada em português como texto, ex.
  `"inteiro32(ponteiro,texto)"`; argumento que não traduz não chama.
- Exceção/estado estrangeiro vira `Resultado`; nulo vira `Nenhum`
  (`como_ponteiro`); mutação mora em célula/memória e a leitura
  devolve versão nova.
- `fechar()` vence o bilhete de função/ponteiro/célula.
- Fronteira insegura nomeada: assinatura/planta mentida pode
  quebrar o processo e não vira `Resultado`.
- Fora nesta versão: callback, variádica, struct por valor,
  C++ mangled, Python embutido.
- Estabilidade: 0.1 experimental; mudança de assinatura de
  fronteira sobe a versão deste documento e entra no manifesto
  do domínio afetado.
