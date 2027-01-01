# Aprumo no Windows — pacote do motor próprio

Executável nativo do motor da Aprumo (escrito em Aprumo,
compilado para Windows x86_64), **sem Python**. Nada aqui
instala sozinho: é uma pasta com o executável, um exemplo e
estas instruções. Instalar no PC é decisão do Caio, na hora.

## O que tem na pasta

- `aprumo.exe` — o motor próprio (verificar, formatar,
  contexto, api, compilar, executar). Só depende das DLLs do
  próprio Windows (UCRT/KERNEL32).
- `exemplo.apr` — programa de prova do subconjunto que o
  motor compila.
- `compat/` — cabeçalhos de compatibilidade usados na
  compilação cruzada (dlfcn, sys/resource, ffi mínima sobre a
  ABI do Windows) e o `gcc.bat` de apoio ao `compilar`.
- `LEIA-ME.md` — este arquivo.

## Prova rápida (sem instalar nada)

1. Descompacte a pasta onde quiser, por exemplo
   `C:\Aprumo`.
2. Abra o PowerShell ou o Prompt de Comando **nessa pasta**
   (Shift + botão direito → "Abrir janela do PowerShell aqui",
   ou `cd C:\Aprumo`).
3. Rode:

```bat
.\aprumo.exe verificar exemplo.apr
.\aprumo.exe contexto
.\aprumo.exe formatar exemplo.apr
```

Saída esperada do `verificar`:
`válido: exemplo.apr (manifesto: ["Argumentos", "Diário"])`.

Caminhos são relativos à pasta atual: rode da pasta do
programa e passe caminhos relativos, como no Linux.

## Compilar e executar programa (precisa de compilador C)

`verificar`, `formatar`, `contexto` e `api` funcionam só com
o `aprumo.exe`. Já `compilar` e `executar` geram C e chamam o
`gcc` do sistema, igual no Linux — o Windows não traz um.

Caminho preparado (compilar ainda não provado no Windows;
verificar/formatar/contexto provados no notebook do Caio
em 31/12/2026):

1. Instale o MSYS2 (msys2.org) e, no terminal dele:
   `pacman -S mingw-w64-x86_64-gcc mingw-w64-x86_64-zlib mingw-w64-x86_64-libffi`
2. Ponha a pasta `C:\msys64\mingw64\bin` no PATH.
3. Ponha também esta pasta do pacote no PATH, para o
   `gcc.bat` daqui ser achado primeiro: ele chama o gcc de
   verdade acrescentando os cabeçalhos de `compat\` e as
   bibliotecas `-lz -lffi`, que o C gerado usa.
4. Aí sim:

```bat
aprumo.exe compilar exemplo.apr
exemplo.exe ola mundo
aprumo.exe executar exemplo.apr -- ola
```

Saída esperada do exemplo: `Caio!, Ana!, Bia!`, `3628800`,
`erro de estouro` e os argumentos juntados com `|`.

## Limites nomeados

- O `aprumo.exe` foi gerado por compilação cruzada (zig cc,
  alvo x86_64-windows-gnu) e executado no notebook do Caio
  em 31/12/2026: verificar, formatar e contexto rodaram
  sem Python. A primeira prova caçou e corrigiu quatro
  furos da camada Windows (msvcrt não carregada, write/exit
  com nome de outro sistema, barra invertida no caminho
  seguro e alinhamento de pilha da ffi).
- `compilar`/`executar` dependem do gcc do MSYS2 e do
  `gcc.bat`; sem isso, o erro é o do motor chamando gcc
  ausente, nomeado.
- O subconjunto que o motor confere e compila é o do
  `motor/BOOTSTRAP.md`; fora dele é `APR603` nomeando o
  limite. A ferramenta completa continua sendo a de
  referência (`aprumo/aprumo.py`).
- Estouro de pilha do processo: a guarda de recursão da
  língua (APR602) continua; a pilha alternativa de sinal do
  Linux não existe no Windows.
- Nada publicado; pacote local para o Caio provar.
