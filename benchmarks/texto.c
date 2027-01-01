#define _GNU_SOURCE
/* x1 texto em C escrito à mão, mesmo algoritmo do .apr:
   concatenar aloca e copia os dois lados a cada +, quantidade
   conta pontos de código varrendo, conter procura o trecho. */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { const char *dados; int64_t tamanho; } Texto;

static Texto concatenar(Texto a, Texto b) {
    char *p = malloc(a.tamanho + b.tamanho + 1);
    memcpy(p, a.dados, a.tamanho);
    memcpy(p + a.tamanho, b.dados, b.tamanho);
    p[a.tamanho + b.tamanho] = 0;
    return (Texto){p, a.tamanho + b.tamanho};
}

static int64_t quantidade(Texto t) {
    int64_t n = 0;
    for (int64_t i = 0; i < t.tamanho; i++)
        if (((unsigned char)t.dados[i] & 0xC0) != 0x80) n++;
    return n;
}

static int64_t processo(void) {
    Texto texto = {"", 0};
    Texto pedaco = {"aprumo ", 7};
    for (int i = 0; i < 800; i++) texto = concatenar(texto, pedaco);
    bool contem = memmem(texto.dados, texto.tamanho,
                         "aprumo aprumo", 13) != NULL;
    return quantidade(texto) + (contem ? 1 : 0);
}

int main(void) {
    int64_t acumulado = 0;
    for (int i = 0; i < 40; i++) acumulado += processo();
    printf("%lld\n", (long long)acumulado);
    return 0;
}
