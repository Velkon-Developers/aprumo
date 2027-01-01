# Ferramenta da Aprumo

Verificador, interpretador, formatador, gerador nativo
Aprumo → C (dois perfis: árvore e trem-bala) e contexto
embutido para IA, em Python sem dependências. É a
implementação de referência da especificação
(`../ESPECIFICACAO-v0.1.md`); o motor escrito na própria
Aprumo mora em `../motor/` (ver `../motor/BOOTSTRAP.md`).

## Como rodar

Da raiz do pacote:

```sh
./aprumo/aprumo verificar exemplos/saudacao.apr
./aprumo/aprumo testar exemplos/saudacao.apr
./aprumo/aprumo executar exemplos/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo formatar exemplos/conta.apr   # forma canônica
./aprumo/aprumo contexto                      # fluência embutida p/ IA
./aprumo/aprumo api conformidade/auxiliar/clientes.apr
./aprumo/aprumo compilar exemplos/conta.apr -o /tmp/conta
./aprumo/aprumo compilar exemplos/conta.apr --perfil rapido -o /tmp/conta
python3 conformidade/rodar.py                 # suíte de conformidade
python3 aprumo/gerar_contexto.py              # depois de mudar a especificação
```

Sem arquivo, o comando usa o `principal` de `aprumo.toml` do
diretório atual. Códigos de saída: verificar 0 válido (aviso
APR901/APR902 não bloqueia) / 2 com diagnóstico; formatar 0 / 2
se não analisar; contexto e api 0 / 2; testar 0 todos passam /
1 alguma falha; executar segue `principal` (0, ou 1 com `Erro`
ou erro de execução `APR601`/`APR602`; módulo sem `principal`
é biblioteca válida e só barra no executar, com `APR404`);
uso errado é 2. Diagnóstico humano em português e `--json`
com códigos APR.

## O que tem

- `aprumo.py` — léxico (literal `19_90`, milhar com ponto,
  entrada sem acento), sintaxe da gramática da especificação,
  conferidor de tipos e capacidades, interpretador, biblioteca
  padrão da seção 7 inteira (conta, texto, lista/mapa/conjunto,
  arquivo, rede atrás de capacidade, imagem, cena 3D, vídeo,
  fonte TTF verdadeira, página web, dados tipados, serviço,
  jogo), formatador canônico idempotente que preserva
  comentário e corrige entrada sem acento — linha é unidade de
  sentido e quebra por estrutura, com teto de segurança de 160
  caracteres só para diff e erro —, avisos de convenção e
  plural com nome pelo contexto, e `api` pública ordenada por
  nome, humano e `--json`.
- Fluência embutida: `aprumo contexto` imprime o contexto que
  a ferramenta carrega consigo, com selo das fontes no topo,
  funcionando sem a especificação ao lado. Depois de mudar
  `ESPECIFICACAO-v0.1.md` ou `dicionario/correspondencia.json`,
  rode `python3 aprumo/gerar_contexto.py` para regenerar o
  embutido em `aprumo.py`; a suíte falha se ele divergir das
  fontes.
- `gerador_c.py` — gerador Aprumo → C (seção 9.6 da
  especificação), compilado com `gcc -O2`. Perfis:
  `--perfil arvore` (padrão, projeto grande: setores, selo
  curto, lenhador podando em paralelo) e `--perfil rapido`
  (trem-bala, projeto pequeno: arena linear, bilhete
  geração+versão, partida preguiçosa), mesma língua e mesma
  semântica. Conta de `Inteiro` conferida inline ou com prova
  de intervalo registrada no C gerado; recursão sem fim sai
  `APR602`, nunca morte muda. Fora do subconjunto nativo é
  `APR603` nomeando o limite; programa que não verifica não
  compila, com o mesmo diagnóstico. Equivalência com o
  interpretador provada em `../conformidade/compila/`.
- `gerar_contexto.py` — regenera o contexto embutido e o selo.

Programas de exemplo em `../exemplos/` e capacidades
multimodais em `../capacidades/`; a suíte completa em
`../conformidade/` (`python3 conformidade/rodar.py`).
