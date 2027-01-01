# Aprumo — fatias 1 a 7

Verificador, interpretador, ferramentas e gerador nativo do núcleo
da Aprumo v0.1, em Python, nos cortes de `../PLANO-FATIA-1.md` a
`../PLANO-FATIA-7.md`. A fatia 4 é o motor próprio: gerador
Aprumo -> C compilado com `gcc -O2`, com medição x1 em
`../medicao/` (Aprumo compilado x C à mão x interpretado).

## Como rodar

```bash
./aprumo/aprumo verificar exemplos/saudacao.apr
./aprumo/aprumo verificar --json exemplos/saudacao.apr
./aprumo/aprumo testar exemplos/saudacao.apr
./aprumo/aprumo executar exemplos/saudacao.apr   # lê nome.txt ao lado
./aprumo/aprumo formatar exemplos/saudacao.apr   # forma canônica
./aprumo/aprumo contexto                         # fluência embutida p/ IA
python3 aprumo/gerar_contexto.py                 # regenera o embutido
./aprumo/aprumo compilar medicao/conta.apr -o /tmp/conta  # C + nativo (perfil árvore)
./aprumo/aprumo compilar medicao/conta.apr --perfil rapido -o /tmp/conta  # trem-bala
./aprumo/aprumo executar casa/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo compilar casa/orcamento.apr -o /tmp/orcamento
/tmp/orcamento site manut desconto=10%  # vocabulário no nativo
./aprumo/aprumo api conformidade/auxiliar/clientes.apr
python3 medicao/medir.py                           # primeiro x1
python3 conformidade/rodar.py                    # suíte de conformidade
```

Sem arquivo, o comando usa o `principal` de `aprumo.toml` do
diretório atual. Códigos de saída: verificar 0 válido (aviso
APR901/APR902 não bloqueia) / 2 com diagnóstico; formatar 0 / 2 se
não analisar; contexto e api 0 / 2; testar
0 todos passam / 1 alguma falha; executar segue `principal`
(0, ou 1 com `Erro` ou erro de execução `APR601`/`APR602`; módulo
sem `principal` é biblioteca válida e só barra no executar, com
`APR404`); uso errado é 2.

## O que tem

- `aprumo.py` — léxico (literal `19_90`, milhar com ponto, entrada
  sem acento), sintaxe da gramática da especificação, conferidor de
  tipos e capacidades, interpretador, biblioteca padrão núcleo
  completa da seção 7, diagnóstico humano em português e `--json`
  com códigos APR. `Aleatório.falso` segue o SplitMix64 fixado na
  especificação; `Rede` real faz https atrás da capacidade e teste
  só usa `Rede.falsa`. Formatador canônico idempotente que preserva
  comentário e corrige entrada sem acento — linha é unidade de
  sentido e quebra por estrutura (coleção/assinatura/registro com
  vários itens ou papéis), com teto de segurança de 160 caracteres
  só para diff e erro; avisos de convenção e plural, com nome pelo
  contexto (`função SomarTudo` executa, só aviso `APR901`); `api`
  pública ordenada por nome, humano e `--json`.
- Fluência embutida: `aprumo contexto` imprime o contexto que a
  ferramenta carrega consigo (469 linhas, selo das fontes no topo),
  funcionando sem a especificação ao lado — ninguém fica fluente
  andando com dicionário do lado. Depois de mudar
  `ESPECIFICACAO-v0.1.md` ou `dicionario/correspondencia.json`,
  rode `python3 aprumo/gerar_contexto.py` para regenerar o
  embutido em `aprumo.py`; a suíte falha se ele divergir das fontes.
- `gerar_contexto.py` — regenera o contexto embutido e o selo.
- `../exemplos/` — os exemplos completos da especificação
  (saudação/leitura com teste de arquivo falso, regra de entrada,
  lista com função anônima, conta com `resultado(...)`).
- `../conformidade/` — `passa/`, `recusa/` e `avisos/`, um programa
  por arquivo, resultado esperado na primeira linha
  (`// espera: passa` ou `// espera: APR402`), `auxiliar/` com
  módulos importados pela suíte, e `rodar.py` (passa, recusa —
  incluindo código em inglês recusado em português —, formatar
  idempotente e por estrutura com mesmo resultado, avisos
  executando, contexto embutido contra as fontes e sozinho, api).
  Ensaio de erro com dado construído para falhar
  (`Octetos.de([255, 254])` provando `NãoÉUtf8`). Nenhum programa
  da suíte toca rede ou disco de verdade.

- `gerador_c.py` — gerador Aprumo -> C do subconjunto computacional
  das fatias 4 e 5 (seção 9.6 da especificação):
  Inteiro/Lógico/Texto/Decimal escalonado de 128 bits/Lista/Mapa/
  Conjunto/Resultado/Opcional/registro/variantes/distinto,
  `resultado(...)`/`tente`, `principal` com `Diário` e
  `Argumentos`. Fatia 7: fluência na raiz —
  `restritos_ao_vocabulario` embute só a seção conjunta do mapa do
  dicionário (tamanho medido no C gerado), percentual exato `10%`,
  `Decimal.analisar` falando português e hospedeiro recusando
  argumento byte inválido (`APR007`) nos dois motores. Conta de
  `Inteiro` conferida inline com builtin de overflow, ou direta
  com prova de intervalo registrada no C gerado. Recursão profunda
  em pilha grande; sem fim sai `APR602`. Fora do subconjunto é
  `APR603` nomeando o limite; programa que não verifica não
  compila, mesmo diagnóstico. Equivalência com o interpretador
  provada em `../conformidade/compila/`.

## Fora da fatia

Biblioteca completa e capacidades de arquivo/rede no nativo e
gerador para Rust/WASM. Bifurcação de perfis (fatia 12):
`--perfil arvore` (padrão, projeto grande: setores, selo curto,
lenhador) e `--perfil rapido` (trem-bala, projeto pequeno:
arena linear, fileira mutável amortizada, bilhete
geração+versão, partida preguiçosa), mesma língua e semântica.
Nada publicado.
