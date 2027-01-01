# Tooling da Aprumo (fatia 4, início — 01/01/2027)

- **CI**: `.github/workflows/conformidade.yml` roda
  `python3 conformidade/rodar.py` em push/PR. Arquivo local;
  publicar workflow no GitHub é passo do Caio (conector não sobe
  `.github/workflows/`).
- **Editor**: `ferramentas/editor/aprumo.tmLanguage.json`
  (gramática TextMate: comentários, texto, palavras-chave,
  números, tipos, funções).
- **LSP mínimo**: `ferramentas/lsp/aprumo_lsp.py` (stdio,
  initialize/didOpen/didChange/shutdown/exit) publicando os
  diagnósticos JSON da ferramenta. Provado com APR207 real.
- **ABI/FFI**: `ferramentas/ABI-FFI.md`, versionada.
- **Sourcemap Aprumo→C**: ainda NÃO existe; o C gerado não carrega
  linha de origem por função. Fica nomeado como próximo item da
  fatia 4, não fingido.

## Mapa de origem (01/01/2027, nome português do sourcemap)

`aprumo compilar` emite, ao lado do C, `<saída>.c.mapa-de-origem.json`
(versão 1, chaves em português: `fonte`, `gerado`, `entradas[]` com
`linha_c`, `arquivo`, `linha`, `coluna`, `função`). No C gerado, cada
função e cada comando de topo carregam âncora
`/* mapa-de-origem: ... */` + diretiva `#line` para o arquivo Aprumo,
e o trecho fecha com `#line` de volta ao C gerado na linha real —
aviso do gcc fora de função Aprumo não cai no arquivo errado.
Prova: erro forçado na linha gerada do `retorne` de
`exemplos/saudacao.apr` saiu do gcc como `saudacao.apr:4` com a linha
Aprumo exibida; mapa com 9 entradas (3 funções + 6 comandos),
`linha_c` apontando a linha de código certa. Granularidade honesta:
função e comando de topo; comando aninhado em bloco-expressão herda a
âncora do comando de topo que o contém.
