/* x1 lista em C escrito à mão, mesmo algoritmo do .apr:
   acrescentar copia a lista inteira (imutável), transformar,
   filtrar e reduzir alocam lista nova. Sem conferência de estouro. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int64_t *itens; int64_t quantidade; } Lista;

static Lista acrescentar(Lista lista, int64_t valor) {
    int64_t *novo = malloc(sizeof(int64_t) * (lista.quantidade + 1));
    memcpy(novo, lista.itens, sizeof(int64_t) * lista.quantidade);
    novo[lista.quantidade] = valor;
    return (Lista){novo, lista.quantidade + 1};
}

static int64_t processo(void) {
    Lista numeros = {NULL, 0};
    for (int64_t i = 0; i < 800; i++)
        numeros = acrescentar(numeros, i);
    int64_t *dobrados = malloc(sizeof(int64_t) * numeros.quantidade);
    for (int64_t i = 0; i < numeros.quantidade; i++)
        dobrados[i] = numeros.itens[i] * 2;
    int64_t *pares = malloc(sizeof(int64_t) * numeros.quantidade);
    int64_t n_pares = 0;
    for (int64_t i = 0; i < numeros.quantidade; i++)
        if (dobrados[i] % 4 == 0) pares[n_pares++] = dobrados[i];
    int64_t total = 0;
    for (int64_t i = 0; i < n_pares; i++) total += pares[i];
    return total;
}

int main(void) {
    int64_t acumulado = 0;
    for (int i = 0; i < 30; i++) acumulado += processo();
    printf("%lld\n", (long long)acumulado);
    return 0;
}
