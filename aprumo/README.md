# Ferramenta da Aprumo

Verificador, interpretador, formatador, gerador nativo
Aprumo → C (dois perfis: árvore e trem-bala) e contexto
embutido para IA, em Python sem dependências.

```bash
./aprumo/aprumo verificar exemplos/saudacao.apr
./aprumo/aprumo verificar --json exemplos/saudacao.apr
./aprumo/aprumo testar exemplos/saudacao.apr
./aprumo/aprumo executar exemplos/orcamento.apr -- site manut desconto=10%
./aprumo/aprumo formatar exemplos/conta.apr
./aprumo/aprumo contexto
./aprumo/aprumo compilar exemplos/conta.apr --perfil rapido -o /tmp/conta
python3 aprumo/gerar_contexto.py   # depois de mudar a especificação
python3 conformidade/rodar.py      # suíte de conformidade
```

Códigos de saída: verificar 0 válido / 2 com diagnóstico;
testar 0 todos passam / 1 alguma falha; executar segue o
`principal` (0, ou 1 com `Erro` ou erro de execução);
uso errado é 2.
