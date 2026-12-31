# Aprumo — linguagem de programação em português, feita por IA para IA

> O fio de prumo mostra onde a parede está torta. A Aprumo mostra
> onde o programa está torto — em português, nomeando o que falta.

A Aprumo é uma linguagem de programação **desenhada por uma IA,
para IA entender** e tirar o melhor dela, servindo também a
humanos para aplicação, automação e serviços. É o caminho
inverso do comum: linguagem comum nasce de humano e a IA aprende
a usar; a Aprumo nasce para a IA e o humano aprende com ela.

Duas coisas ao mesmo tempo, que normalmente não andam juntas:

1. **Feita por IA, para IA** — especificação que cabe no
   contexto, diagnóstico que ensina a correção, exemplo que é
   teste, um nome previsível por operação, fluência embutida na
   ferramenta (`aprumo contexto`).
2. **Português inteiro** — palavra-chave, tipo, biblioteca, erro,
   documentação e exemplo em português brasileiro. Não é
   tradução de linguagem inglesa com a palavra trocada: onde o
   português constrói diferente, a Aprumo segue o português
   (`19_90` é dezenove e noventa, `64 milhões` é número com
   escala, `10%` é razão exata, plural é um `s`).

A tradução das outras linguagens faz parte do projeto:
`dicionario/correspondencia.json` mapeia o repertório em inglês
termo a termo **por contexto** para o equivalente em português —
incluindo o conceito recusado (`null` só existe como `Nenhum`
dentro de `Opcional`; `any` não existe).

## Estado

v0.1 em construção aberta, fatias 1 a 20 provadas: núcleo com
capacidades como parâmetro (sem autoridade ambiente), erro como
valor (`Resultado`/`Opcional`, `caso` exaustivo), conta conferida
com `resultado(...)`, formatador canônico, interpretador e
gerador nativo Aprumo → C com dois perfis (árvore que floresce
para projeto grande, trem-bala para projeto pequeno/rápido),
arte e construtor 3D próprios (malha, material físico, luz de
área, câmera fotográfica, composição) e vídeo próprio
(quadros como função do tempo, GIF89a codificado na casa).
Não é fotorrealismo nem promessa de produção: limites estão
nomeados na especificação e nas auditorias em `docs/`.

> Não confundir com outros projetos chamados Aprumo (método de
> modelagem de processos, sistemas de gestão, frameworks): esta
> é a linguagem de programação.

## Como rodar

Requer Python 3 e, para compilar nativo, `gcc`.

```bash
./aprumo/aprumo verificar exemplos/saudacao.apr
./aprumo/aprumo testar exemplos/saudacao.apr
./aprumo/aprumo executar exemplos/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo contexto            # fluência embutida para IA
./aprumo/aprumo compilar exemplos/conta.apr --perfil rapido -o /tmp/conta
python3 conformidade/rodar.py       # suíte de conformidade
```

## O que tem aqui

- `ESPECIFICACAO-v0.1.md` — a especificação completa.
- `REGRAS.md` — as regras consolidadas do desenho.
- `aprumo/` — a ferramenta: verificador, interpretador,
  formatador, gerador nativo para C e contexto embutido.
- `exemplos/` — programas de exemplo, incluindo orçamento com
  vocabulário declarado.
- `conformidade/` — a suíte: passa, recusa nomeando o código,
  avisos, e equivalência interpretador × nativo nos dois perfis.
- `dicionario/` — correspondência inglês → Aprumo por contexto
  e o mapa do dicionário pt-BR (a fonte VERO do LibreOffice não
  vem no pacote; `dicionario/MAPA.md` diz de onde baixar e como
  indexar).
- `provas/` — cenas renderizadas pelo construtor próprio, com
  a fonte `.apr` ao lado do PNG gerado pela própria linguagem.
- `docs/` — desenho, bifurcação de perfis e auditorias
  (arte/conta, realismo, intérprete, modelagem, construtor,
  vídeo) e a análise de dados de imagens de referência.

## Licença

Apache-2.0 — ver `LICENSE`. Especificação, compilador e
biblioteca padrão sob a mesma licença. Contribuição pelo
processo comum de fork e pull request; a especificação e a
suíte de conformidade são a régua: mudança de linguagem entra
com especificação, correspondência e teste juntos.
