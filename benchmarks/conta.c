/* x1 conta/recursão: fib(28) em C escrito à mão */
#include <stdint.h>
#include <stdio.h>

static int64_t fib(int64_t n) {
    return n < 2 ? n : fib(n - 1) + fib(n - 2);
}

int main(void) {
    printf("%lld\n", (long long)fib(28));
    return 0;
}
