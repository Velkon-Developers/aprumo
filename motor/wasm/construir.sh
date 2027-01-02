#!/bin/sh
# Constrói o verificador da Aprumo em WebAssembly para o
# playground no navegador, sem emcc e sem servidor:
#
#   1. motor/playground.apr (importa leitor + conferidor +
#      interpretador, escritos em Aprumo) vira C pela ferramenta atual,
#      perfil árvore (texto compartilhado e contagem de
#      referência: o perfil rápido vaza por desenho e
#      estourou 1 GiB num arquivo de 9 KB, medido);
#   2. clang --target=wasm32 freestanding compila esse C
#      com o shim de motor/wasm/ (libc mínima, alocador,
#      captura de saída) e --gc-sections corta o runtime
#      que o verificador não usa (arte, rede, estrangeiras).
#
# Resultado: publicacao/aprumo-linguagem/site/aprumo-verificador.wasm
# com imports só do Math do JavaScript (env.sin/cos/... para os
# métodos transcendentes de Flutuante; página e provar.mjs
# entregam) e exports verificar/entrada_reservar/
# saida_dados/saida_tamanho/codigo_saida/memory.
# Pilha de 32 MiB e memória inicial de 64 MiB: o interpretador
# recursa com registros grandes por valor; com 8 MiB a recursão
# do programa estourava a pilha wasm antes do limite nomeado
# de profundidade (medido em Node).
# Leva alguns minutos: gerar o C do conferidor é a parte lenta.
set -eu

RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
cd "$RAIZ"

# Temporário no workspace, não em /tmp: o gcc do passo 1
# escreve assembly gigante e /tmp pode ser tmpfs pequeno
# (medido: 512 MB, estourou no perfil árvore).
TEMPORARIO=$(mktemp -d "$RAIZ/motor/wasm/.tmp-construcao.XXXXXX")
trap 'rm -rf "$TEMPORARIO"' EXIT
export TMPDIR="$TEMPORARIO"

echo "1/2 gerando C de motor/playground.apr (perfil arvore)..."
./aprumo/aprumo compilar motor/playground.apr \
    -o "$TEMPORARIO/playground" --perfil arvore

echo "2/2 compilando WebAssembly..."
mkdir -p publicacao/aprumo-linguagem/site
clang --target=wasm32 -nostdlib -Os -std=gnu11 -fno-builtin -w \
    -ffunction-sections -fdata-sections \
    -I motor/wasm/cabecalhos \
    -Wl,--no-entry \
    -Wl,--export=verificar \
    -Wl,--export=entrada_reservar \
    -Wl,--export=saida_dados \
    -Wl,--export=saida_tamanho \
    -Wl,--export=codigo_saida \
    -Wl,--export-memory \
    -Wl,--gc-sections \
    -Wl,--strip-all \
    -Wl,-z,stack-size=33554432 \
    -Wl,--initial-memory=67108864 \
    -Wl,--max-memory=1073741824 \
    "$TEMPORARIO/playground.c" motor/wasm/aprumo-wasm.c \
    -o publicacao/aprumo-linguagem/site/aprumo-verificador.wasm

ls -la publicacao/aprumo-linguagem/site/aprumo-verificador.wasm
echo "pronto: sirva publicacao/aprumo-linguagem/site/ por HTTP"
echo "e abra playground.html (fetch do .wasm não funciona em file://)"
