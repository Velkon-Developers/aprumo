# Mapa do dicionário pt-BR — consultar o mapa, não varrer palavra

Baixado em 30/12/2026 para o projeto, para a Aprumo nascer com
vocabulário conferido em português brasileiro de verdade — e para
a IA autora consultar antes de batizar qualquer nome novo na linguagem.

## O que é

- **Fonte:** VERO (Verificador Ortográfico Livre) + tesauro pt-BR do
  LibreOffice, pasta `pt_BR` de
  https://github.com/LibreOffice/dictionaries
  (commit `79195b017e6d70151337856c59e7d13d311d6630`).
- **Licença:** LGPLv3 + Mozilla Public License (ver
  `fonte/README_pt_BR.txt`); tesauro com licença própria em
  `fonte/license-thes.readme`. Uso local de consulta; redistribuir
  exige respeitar as licenças e os créditos do projeto VERO.
- **Tamanho no mapa:** 324.548 palavras indexadas (312.368 do
  dicionário ortográfico + verbetes que só o tesauro traz) e
  123.427 grupos de sinônimos.

## Como consultar (sem abrir arquivo de palavra)

```bash
cd dicionario
python3 consultar.py função aprumo caso     # existe? de onde? sinônimos?
python3 consultar.py --prefixo funç         # palavras que começam assim
python3 consultar.py --ingles match length  # termo do treino -> Aprumo
python3 consultar.py --aprumo caso          # Aprumo -> termo em inglês
```

A correspondência inglês -> Aprumo (`correspondencia.json`, tabela
`CORRESPONDENCIA.md`) traduz o material de treino em inglês termo a
termo **por contexto**: 373 entradas, 625 termos em inglês, cada termo
num contexto com exatamente um equivalente em português — sinônimos
em inglês caem no mesmo equivalente (`length`/`size`/`count`/`len`
-> `quantidade`), e a mesma palavra em outro contexto pode ter outro
equivalente. Exemplo do projeto (30/12/2026): `exception` como mecanismo
de erro da linguagem não existe (erro esperado é `Resultado`), mas
`exception` como regra de acesso é `exceção` — dado comum, tipo
`variantes` com `ExceçãoPara(Admin)` tratado no `caso`: entrada
recusada para todos, exceção para admin. Conceito recusado também
está mapeado (`null` -> `Nenhum` só dentro de `Opcional`; `any` ->
não existe). É assim que o repertório em inglês vira repertório em
português equivalente, sem perder conceito e sem inventar sinônimo.

Consulta é busca no índice SQLite (`mapa.db`), medida em ~0,06s.
Ninguém abre `pt_BR.dic` nem `th_pt_BR.dat` na mão para responder
pergunta — igual ao Mapa do Código: indexa uma vez, consulta o mapa,
só abre a fonte para conferir um caso específico.

## Arquivos

Neste pacote público entram a correspondência e as ferramentas
(`correspondencia.json`, `CORRESPONDENCIA.md`,
`sinonimos-exemplos.json`, `consultar.py`, `indexar.py`,
`gerar_correspondencia.py`). A fonte VERO/tesauro (`fonte/`) e o
índice gerado `mapa.db` ficam fora: fonte é de terceiro com
licença própria e o índice é binário gerado. Para consultar,
baixe a pasta `pt_BR` do endereço acima para `fonte/` e rode
`python3 indexar.py` uma vez; `consultar.py` lê o `mapa.db`
gerado. A correspondência não depende disso: é texto aberto.

- `mapa.db` — índice consultável (tabelas `palavras`, `sinonimos`,
  `meta`). Gerado, não editar na mão.
- `indexar.py` — reconstrói `mapa.db` a partir de `fonte/`.
  Rodar só quando a fonte for atualizada.
- `consultar.py` — consulta palavra exata e prefixo.
- `fonte/` — arquivos originais baixados, intocados:
  `pt_BR.dic` (palavras), `pt_BR.aff` (regras de flexão),
  `th_pt_BR.dat` (sinônimos), README e licenças.

## Limites honestos

- É dicionário **ortográfico + sinônimos**, não de definições.
  Ele prova que a palavra existe e como se escreve, e ajuda a
  escolher entre sinônimos — não explica significado. Camada de
  definições (Wikcionário) pode entrar depois como tabela nova no
  mesmo mapa, sem mudar a consulta.
- Flexão não é verbete: `seja`, `retorne`, `tente`, `verifique` não
  aparecem como entrada porque nascem das regras de `pt_BR.aff`
  sobre `ser`, `retornar`, `tentar`, `verificar` — que estão no mapa.
  Ausência de forma flexionada não é erro de português.
- Baixar dicionário não treina a IA autora: nada entra no modelo. O ganho
  é consulta conferível antes de nomear palavra-chave, tipo, método
  ou mensagem de erro da Aprumo — nome inventado ou grafia torta
  aparece na consulta, não na especificação publicada.

## Conferência já feita (30/12/2026)

Vocabulário atual da Aprumo conferido no mapa: `função`, `variável`,
`verdadeiro`, `módulo`, `distinto`, `público`, `saudação`, `conteúdo`,
`relógio`, `aleatório`, `diário`, `octeto`, `lógico`, `texto`,
`inteiro`, `decimal`, `lista`, `mapa`, `opcional`, `resultado`,
`certo`, `erro`, `algum`, `nenhum`, `unidade`, `data`, `rede`,
`ambiente`, `leitura`, `escrita`, `arquivos` existem; `aprumo`,
`caso`, `registro` e `flutuante` existem pelo tesauro; imperativos
(`seja`, `retorne`, `tente`, `verifique`, `importe`) derivam de
verbos presentes; `variantes`/`octetos` são plurais regulares.
