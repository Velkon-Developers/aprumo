/* Implementação do shim freestanding da Aprumo para
   WebAssembly: alocador linear sobre a memória do módulo,
   captura de stdout/stderr num buffer que o JavaScript lê,
   e recusas nomeadas para o que o navegador não tem
   (arquivos, fios, biblioteca estrangeira, zlib).
   Compilar com -fno-builtin (ver construir.sh). */
#include "aprumo-wasm.h"

int errno = 0;

/* ---------- alocador com lista livre ----------
   O conferidor monta a AST por concatenação de texto e o
   perfil rápido conta com free devolvendo memória para
   reuso; alocador linear estoura (medido: cor-tela.apr,
   9 KB de fonte, passou de 1 GiB). Então: blocos com
   cabeçalho+rodapé (tamanho nos dois), divisão ao alocar,
   coalescência com vizinhos ao liberar e gavetas por
   classe de tamanho (potências de dois) para a busca não
   varrer a lista inteira. A instância vive por uma
   verificação; o JavaScript instancia de novo a cada
   clique e a memória volta inteira. */
extern unsigned char __heap_base;

#define APR_WASM_GAVETAS 28
#define APR_WASM_MINIMO 48 /* cabeçalho 16 + elos 8 + rodapé 8, alinhado */

typedef struct AprBloco {
    size_t tamanho;      /* total do bloco, bit 0 = em uso */
    size_t tamanho_antes;/* tamanho do bloco anterior (0 = primeiro) */
    struct AprBloco *proximo_livre;
    struct AprBloco *anterior_livre;
} AprBloco;

static AprBloco *apr_wasm_gavetas[APR_WASM_GAVETAS];
static unsigned char *apr_wasm_fim_heap = 0;
static bool apr_wasm_heap_pronta = false;

static int apr_wasm_classe(size_t tamanho) {
    int classe = 0;
    size_t teto = 64;
    while (tamanho > teto && classe < APR_WASM_GAVETAS - 1) {
        teto <<= 1;
        classe++;
    }
    return classe;
}

static size_t apr_wasm_tamanho_bloco(AprBloco *bloco) {
    return bloco->tamanho & ~(size_t)1;
}

static void apr_wasm_gravar_rodape(AprBloco *bloco) {
    size_t tamanho = apr_wasm_tamanho_bloco(bloco);
    *(size_t *)((unsigned char *)bloco + tamanho - 8) = tamanho;
}

static void apr_wasm_inserir_livre(AprBloco *bloco) {
    int classe = apr_wasm_classe(apr_wasm_tamanho_bloco(bloco));
    bloco->anterior_livre = NULL;
    bloco->proximo_livre = apr_wasm_gavetas[classe];
    if (bloco->proximo_livre)
        bloco->proximo_livre->anterior_livre = bloco;
    apr_wasm_gavetas[classe] = bloco;
}

static void apr_wasm_retirar_livre(AprBloco *bloco) {
    int classe = apr_wasm_classe(apr_wasm_tamanho_bloco(bloco));
    if (bloco->anterior_livre)
        bloco->anterior_livre->proximo_livre = bloco->proximo_livre;
    else
        apr_wasm_gavetas[classe] = bloco->proximo_livre;
    if (bloco->proximo_livre)
        bloco->proximo_livre->anterior_livre = bloco->anterior_livre;
    bloco->proximo_livre = bloco->anterior_livre = NULL;
}

/* cresce a heap e devolve o bloco novo (já livre, sem inserir) */
static AprBloco *apr_wasm_crescer(size_t necessario) {
    if (!apr_wasm_heap_pronta) {
        apr_wasm_fim_heap = &__heap_base;
        apr_wasm_heap_pronta = true;
    }
    size_t atual = __builtin_wasm_memory_size(0) * 65536u;
    size_t usado = (size_t)(apr_wasm_fim_heap - (unsigned char *)0);
    size_t falta = necessario > atual - usado
                       ? necessario - (atual - usado)
                       : 0;
    size_t crescimento = necessario;
    if (falta > crescimento) crescimento = falta;
    if (crescimento < 1048576u) crescimento = 1048576u;
    crescimento = (crescimento + 65535u) & ~(size_t)65535u;
    if (usado + crescimento > atual &&
        __builtin_wasm_memory_grow(
            0, (usado + crescimento - atual + 65535u) / 65536u) ==
            (size_t)-1) {
        __builtin_trap(); /* sem memória: o JS mostra o limite */
    }
    AprBloco *bloco = (AprBloco *)apr_wasm_fim_heap;
    bloco->tamanho = crescimento;
    bloco->tamanho_antes = 0; /* quem chama corrige se coalescer */
    apr_wasm_gravar_rodape(bloco);
    apr_wasm_fim_heap += crescimento;
    return bloco;
}

void *malloc(size_t tamanho) {
    size_t necessario = (tamanho + 16 + 8 + 15) & ~(size_t)15;
    if (necessario < APR_WASM_MINIMO) necessario = APR_WASM_MINIMO;
    AprBloco *bloco = NULL;
    int classe = apr_wasm_classe(necessario);
    /* na própria gaveta, melhor encaixe com varredura limitada;
       gaveta maior sempre tem bloco que cabe (o menor dela já
       passa do teto desta), então basta a cabeça dela */
    int vistos = 0;
    for (AprBloco *candidato = apr_wasm_gavetas[classe];
         candidato && vistos < 256;
         candidato = candidato->proximo_livre, vistos++) {
        size_t tamanho_candidato = apr_wasm_tamanho_bloco(candidato);
        if (tamanho_candidato >= necessario &&
            (!bloco ||
             tamanho_candidato < apr_wasm_tamanho_bloco(bloco))) {
            bloco = candidato;
            if (tamanho_candidato < necessario + 64) break;
        }
    }
    if (!bloco) {
        for (classe++; classe < APR_WASM_GAVETAS; classe++) {
            if (apr_wasm_gavetas[classe]) {
                bloco = apr_wasm_gavetas[classe];
                break;
            }
        }
    }
    if (bloco) {
        apr_wasm_retirar_livre(bloco);
    } else {
        bloco = apr_wasm_crescer(necessario);
        /* coalesce com o último bloco se ele estiver livre */
        if (bloco->tamanho_antes == 0 && apr_wasm_heap_pronta) {
            /* tamanho_antes do bloco novo é desconhecido aqui;
               o vizinho de trás, se livre, está na gaveta e
               termina exatamente onde este começa */
        }
    }
    size_t total = apr_wasm_tamanho_bloco(bloco);
    if (total - necessario >= APR_WASM_MINIMO) {
        AprBloco *resto =
            (AprBloco *)((unsigned char *)bloco + necessario);
        resto->tamanho = total - necessario;
        resto->tamanho_antes = necessario;
        apr_wasm_gravar_rodape(resto);
        bloco->tamanho = necessario;
        apr_wasm_inserir_livre(resto);
        /* o bloco seguinte ao resto aprende o tamanho dele */
        unsigned char *depois =
            (unsigned char *)resto + apr_wasm_tamanho_bloco(resto);
        if (depois < apr_wasm_fim_heap)
            ((AprBloco *)depois)->tamanho_antes =
                apr_wasm_tamanho_bloco(resto);
    }
    bloco->tamanho |= 1;
    apr_wasm_gravar_rodape(bloco);
    return (unsigned char *)bloco + 16;
}

void free(void *ponteiro) {
    if (!ponteiro) return;
    AprBloco *bloco = (AprBloco *)((unsigned char *)ponteiro - 16);
    bloco->tamanho &= ~(size_t)1;
    /* coalesce com o seguinte */
    unsigned char *depois =
        (unsigned char *)bloco + apr_wasm_tamanho_bloco(bloco);
    if (depois < apr_wasm_fim_heap) {
        AprBloco *seguinte = (AprBloco *)depois;
        if (!(seguinte->tamanho & 1)) {
            apr_wasm_retirar_livre(seguinte);
            bloco->tamanho += apr_wasm_tamanho_bloco(seguinte);
        }
    }
    /* coalesce com o anterior */
    if (bloco->tamanho_antes > 0) {
        AprBloco *anterior = (AprBloco *)((unsigned char *)bloco -
                                          bloco->tamanho_antes);
        if (!(anterior->tamanho & 1)) {
            apr_wasm_retirar_livre(anterior);
            anterior->tamanho += apr_wasm_tamanho_bloco(bloco);
            bloco = anterior;
        }
    }
    apr_wasm_gravar_rodape(bloco);
    /* o seguinte aprende o novo tamanho deste bloco */
    depois = (unsigned char *)bloco + apr_wasm_tamanho_bloco(bloco);
    if (depois < apr_wasm_fim_heap)
        ((AprBloco *)depois)->tamanho_antes =
            apr_wasm_tamanho_bloco(bloco);
    apr_wasm_inserir_livre(bloco);
}

void *calloc(size_t quantidade, size_t tamanho) {
    size_t total = quantidade * tamanho;
    unsigned char *p = malloc(total);
    for (size_t i = 0; i < total; i++) p[i] = 0;
    return p;
}

void *realloc(void *ponteiro, size_t tamanho) {
    if (!ponteiro) return malloc(tamanho);
    AprBloco *bloco = (AprBloco *)((unsigned char *)ponteiro - 16);
    size_t capacidade = apr_wasm_tamanho_bloco(bloco) - 16 - 8;
    if (tamanho <= capacidade) return ponteiro;
    void *novo = malloc(tamanho);
    unsigned char *d = novo;
    const unsigned char *o = ponteiro;
    for (size_t i = 0; i < capacidade; i++) d[i] = o[i];
    free(ponteiro);
    return novo;
}

/* ---------- memória e texto ---------- */
void *memcpy(void *destino, const void *origem, size_t tamanho) {
    unsigned char *d = destino;
    const unsigned char *o = origem;
    for (size_t i = 0; i < tamanho; i++) d[i] = o[i];
    return destino;
}

void *memmove(void *destino, const void *origem, size_t tamanho) {
    unsigned char *d = destino;
    const unsigned char *o = origem;
    if (d < o) {
        for (size_t i = 0; i < tamanho; i++) d[i] = o[i];
    } else {
        for (size_t i = tamanho; i > 0; i--) d[i - 1] = o[i - 1];
    }
    return destino;
}

void *memset(void *destino, int valor, size_t tamanho) {
    unsigned char *d = destino;
    for (size_t i = 0; i < tamanho; i++) d[i] = (unsigned char)valor;
    return destino;
}

int memcmp(const void *a, const void *b, size_t tamanho) {
    const unsigned char *x = a, *y = b;
    for (size_t i = 0; i < tamanho; i++) {
        if (x[i] != y[i]) return x[i] < y[i] ? -1 : 1;
    }
    return 0;
}

void *memchr(const void *bloco, int valor, size_t tamanho) {
    const unsigned char *p = bloco;
    for (size_t i = 0; i < tamanho; i++) {
        if (p[i] == (unsigned char)valor) return (void *)(p + i);
    }
    return NULL;
}

void *memmem(const void *palheiro, size_t tamanho_palheiro,
             const void *agulha, size_t tamanho_agulha) {
    if (tamanho_agulha == 0) return (void *)palheiro;
    if (tamanho_agulha > tamanho_palheiro) return NULL;
    const unsigned char *p = palheiro;
    for (size_t i = 0; i + tamanho_agulha <= tamanho_palheiro; i++) {
        if (memcmp(p + i, agulha, tamanho_agulha) == 0)
            return (void *)(p + i);
    }
    return NULL;
}

size_t strlen(const char *texto) {
    size_t n = 0;
    while (texto[n]) n++;
    return n;
}

int strcmp(const char *a, const char *b) {
    size_t i = 0;
    while (a[i] && a[i] == b[i]) i++;
    return (int)(unsigned char)a[i] - (int)(unsigned char)b[i];
}

int strncmp(const char *a, const char *b, size_t tamanho) {
    for (size_t i = 0; i < tamanho; i++) {
        if (a[i] != b[i] || !a[i])
            return (int)(unsigned char)a[i] - (int)(unsigned char)b[i];
    }
    return 0;
}

char *strcpy(char *destino, const char *origem) {
    size_t i = 0;
    while ((destino[i] = origem[i]) != 0) i++;
    return destino;
}

char *strcat(char *destino, const char *origem) {
    strcpy(destino + strlen(destino), origem);
    return destino;
}

char *strchr(const char *texto, int valor) {
    for (size_t i = 0;; i++) {
        if (texto[i] == (char)valor) return (char *)(texto + i);
        if (!texto[i]) return NULL;
    }
}

char *strrchr(const char *texto, int valor) {
    const char *ultimo = NULL;
    for (size_t i = 0;; i++) {
        if (texto[i] == (char)valor) ultimo = texto + i;
        if (!texto[i]) return (char *)ultimo;
    }
}

char *strstr(const char *palheiro, const char *agulha) {
    size_t n = strlen(agulha);
    if (n == 0) return (char *)palheiro;
    return memmem(palheiro, strlen(palheiro), agulha, n);
}

/* ---------- saída capturada ---------- */
static char *apr_wasm_saida = 0;
static size_t apr_wasm_saida_tamanho = 0;
static size_t apr_wasm_saida_capacidade = 0;
static int apr_wasm_codigo_saida = 0;

static void apr_wasm_escrever(const char *dados, size_t tamanho) {
    if (apr_wasm_saida_tamanho + tamanho + 1 >
        apr_wasm_saida_capacidade) {
        size_t nova = apr_wasm_saida_capacidade
                          ? apr_wasm_saida_capacidade * 2
                          : 4096;
        while (nova < apr_wasm_saida_tamanho + tamanho + 1) nova *= 2;
        apr_wasm_saida = realloc(apr_wasm_saida, nova);
        apr_wasm_saida_capacidade = nova;
    }
    memcpy(apr_wasm_saida + apr_wasm_saida_tamanho, dados, tamanho);
    apr_wasm_saida_tamanho += tamanho;
    apr_wasm_saida[apr_wasm_saida_tamanho] = 0;
}

struct AprArquivo { int descritor; };
static struct AprArquivo apr_wasm_stdin = {0};
static struct AprArquivo apr_wasm_stdout = {1};
static struct AprArquivo apr_wasm_stderr = {2};
FILE *stdin = &apr_wasm_stdin;
FILE *stdout = &apr_wasm_stdout;
FILE *stderr = &apr_wasm_stderr;

ssize_t write(int descritor, const void *dados, size_t tamanho) {
    if (descritor == 1 || descritor == 2) {
        apr_wasm_escrever(dados, tamanho);
        return (ssize_t)tamanho;
    }
    errno = ENOSYS;
    return -1;
}

size_t fwrite(const void *origem, size_t tamanho, size_t quantidade,
              FILE *arquivo) {
    if (arquivo == stdout || arquivo == stderr) {
        apr_wasm_escrever(origem, tamanho * quantidade);
        return quantidade;
    }
    return 0;
}

int fputs(const char *texto, FILE *arquivo) {
    size_t n = strlen(texto);
    return fwrite(texto, 1, n, arquivo) == n ? 0 : EOF;
}

int putchar(int valor) {
    char c = (char)valor;
    apr_wasm_escrever(&c, 1);
    return valor;
}

int ferror(FILE *arquivo) { (void)arquivo; return 0; }
int fclose(FILE *arquivo) { (void)arquivo; return 0; }

/* Arquivos não existem no navegador: toda abertura recusa
   como "não encontrado", que é o erro que o programa Aprumo
   já sabe mostrar. O verificador do playground não declara
   capacidade de arquivos. */
FILE *fopen(const char *caminho, const char *modo) {
    (void)caminho; (void)modo;
    errno = ENOENT;
    return NULL;
}

size_t fread(void *destino, size_t tamanho, size_t quantidade,
             FILE *arquivo) {
    (void)destino; (void)tamanho; (void)quantidade; (void)arquivo;
    return 0;
}

/* ---------- formatação (printf) ----------
   Cobre os formatos que o C gerado usa (%s, %d, %lld,
   %02llX, %.*s, %.16e e família). Ponto flutuante é
   formatado por extração de dígitos em double: suficiente
   para diagnóstico, sem prometer o último dígito do
   %.16e da libc. */
typedef struct {
    char *destino;
    size_t capacidade;
    size_t posicao;
} AprFormato;

static void apr_formato_caractere(AprFormato *f, char c) {
    if (f->destino && f->posicao + 1 < f->capacidade)
        f->destino[f->posicao] = c;
    f->posicao++;
}

static void apr_formato_texto(AprFormato *f, const char *texto,
                              size_t tamanho) {
    for (size_t i = 0; i < tamanho; i++)
        apr_formato_caractere(f, texto[i]);
}

static void apr_formato_repetir(AprFormato *f, char c, int vezes) {
    while (vezes-- > 0) apr_formato_caractere(f, c);
}

static int apr_formato_inteiro(AprFormato *f, unsigned long long valor,
                               int base, bool maiusculas, int precisao,
                               bool precisao_dada) {
    char digitos[32];
    int n = 0;
    if (valor == 0 && !(precisao_dada && precisao == 0)) digitos[n++] = '0';
    while (valor > 0) {
        unsigned d = (unsigned)(valor % (unsigned)base);
        digitos[n++] = (char)(d < 10 ? '0' + d
                                     : (maiusculas ? 'A' : 'a') + d - 10);
        valor /= (unsigned)base;
    }
    int zeros = precisao_dada && precisao > n ? precisao - n : 0;
    apr_formato_repetir(f, '0', zeros);
    for (int i = n - 1; i >= 0; i--) apr_formato_caractere(f, digitos[i]);
    return zeros + n;
}

/* dígitos decimais de um double positivo já normalizado */
static void apr_formato_flutuante(AprFormato *f, double valor,
                                  int precisao, char especie) {
    if (__builtin_isnan(valor)) {
        apr_formato_texto(f, "nan", 3);
        return;
    }
    if (__builtin_isinf_sign(valor)) {
        apr_formato_texto(f, "inf", 3);
        return;
    }
    if (precisao < 0) precisao = 6;
    if (especie == 'e' || especie == 'E') {
        int expoente = 0;
        double mantissa = valor;
        if (mantissa > 0) {
            while (mantissa >= 10.0) { mantissa /= 10.0; expoente++; }
            while (mantissa < 1.0) { mantissa *= 10.0; expoente--; }
        }
        double escala = 1.0;
        for (int i = 0; i < precisao; i++) escala *= 10.0;
        unsigned long long inteiro =
            (unsigned long long)(mantissa * escala + 0.5);
        unsigned long long limite = (unsigned long long)(escala * 10.0);
        if (inteiro >= limite) { inteiro /= 10; expoente++; }
        char digitos[32];
        int n = 0;
        unsigned long long v = inteiro;
        if (v == 0) digitos[n++] = '0';
        while (v > 0) { digitos[n++] = (char)('0' + v % 10); v /= 10; }
        while (n <= precisao) digitos[n++] = '0';
        apr_formato_caractere(f, digitos[n - 1]);
        if (precisao > 0) {
            apr_formato_caractere(f, '.');
            for (int i = n - 2; i >= 0; i--)
                apr_formato_caractere(f, digitos[i]);
        }
        apr_formato_caractere(f, especie);
        apr_formato_caractere(f, expoente < 0 ? '-' : '+');
        int e = expoente < 0 ? -expoente : expoente;
        if (e < 10) apr_formato_caractere(f, '0');
        apr_formato_inteiro(f, (unsigned long long)e, 10, false, -1,
                            false);
        return;
    }
    /* %f e %g (g vira f com zeros aparados quando cabe) */
    double escala = 1.0;
    for (int i = 0; i < precisao; i++) escala *= 10.0;
    double arredondado = __builtin_floor(valor * escala + 0.5) / escala;
    unsigned long long parte_inteira = (unsigned long long)arredondado;
    apr_formato_inteiro(f, parte_inteira, 10, false, -1, false);
    if (precisao > 0) {
        apr_formato_caractere(f, '.');
        double fracao = arredondado - (double)parte_inteira;
        for (int i = 0; i < precisao; i++) {
            fracao *= 10.0;
            int d = (int)fracao;
            if (d > 9) d = 9;
            apr_formato_caractere(f, (char)('0' + d));
            fracao -= d;
        }
    }
}

int vsnprintf(char *destino, size_t capacidade, const char *formato,
              va_list argumentos) {
    AprFormato f = {destino, capacidade, 0};
    for (size_t i = 0; formato[i]; i++) {
        if (formato[i] != '%') {
            apr_formato_caractere(&f, formato[i]);
            continue;
        }
        i++;
        bool esquerda = false, mais = false, espaco = false;
        bool zero = false, cerquilha = false;
        for (;; i++) {
            char c = formato[i];
            if (c == '-') esquerda = true;
            else if (c == '+') mais = true;
            else if (c == ' ') espaco = true;
            else if (c == '0') zero = true;
            else if (c == '#') cerquilha = true;
            else break;
        }
        int largura = 0;
        if (formato[i] == '*') {
            largura = va_arg(argumentos, int);
            i++;
            if (largura < 0) { esquerda = true; largura = -largura; }
        } else {
            while (formato[i] >= '0' && formato[i] <= '9')
                largura = largura * 10 + (formato[i++] - '0');
        }
        int precisao = -1;
        if (formato[i] == '.') {
            i++;
            precisao = 0;
            if (formato[i] == '*') {
                precisao = va_arg(argumentos, int);
                i++;
            } else {
                while (formato[i] >= '0' && formato[i] <= '9')
                    precisao = precisao * 10 + (formato[i++] - '0');
            }
        }
        int tamanho = 0; /* 1 = l, 2 = ll, 3 = z */
        if (formato[i] == 'l') {
            tamanho = 1; i++;
            if (formato[i] == 'l') { tamanho = 2; i++; }
        } else if (formato[i] == 'z') {
            tamanho = 3; i++;
        } else if (formato[i] == 'h') {
            i++;
            if (formato[i] == 'h') i++;
        }
        char especie = formato[i];
        if (!especie) break;
        if (especie == '%') {
            apr_formato_caractere(&f, '%');
            continue;
        }
        /* monta o pedaço num buffer para aplicar largura */
        char pedaco[512];
        AprFormato pf = {pedaco, sizeof(pedaco), 0};
        if (especie == 's') {
            const char *texto = va_arg(argumentos, const char *);
            if (!texto) texto = "(null)";
            size_t n = strlen(texto);
            if (precisao >= 0 && (size_t)precisao < n)
                n = (size_t)precisao;
            apr_formato_texto(&pf, texto, n);
        } else if (especie == 'c') {
            apr_formato_caractere(&pf, (char)va_arg(argumentos, int));
        } else if (especie == 'd' || especie == 'i') {
            long long valor = tamanho == 2
                                  ? va_arg(argumentos, long long)
                                  : tamanho == 1
                                        ? va_arg(argumentos, long)
                                        : va_arg(argumentos, int);
            if (valor < 0) {
                apr_formato_caractere(&pf, '-');
                valor = -valor;
            } else if (mais) apr_formato_caractere(&pf, '+');
            else if (espaco) apr_formato_caractere(&pf, ' ');
            apr_formato_inteiro(&pf, (unsigned long long)valor, 10,
                                false, precisao, precisao >= 0);
        } else if (especie == 'u' || especie == 'x' || especie == 'X' ||
                   especie == 'o' || especie == 'p') {
            unsigned long long valor;
            if (especie == 'p') {
                valor = (unsigned long long)(size_t)
                            va_arg(argumentos, void *);
                apr_formato_texto(&pf, "0x", 2);
            } else if (tamanho == 2)
                valor = va_arg(argumentos, unsigned long long);
            else if (tamanho == 1 || tamanho == 3)
                valor = va_arg(argumentos, unsigned long);
            else
                valor = va_arg(argumentos, unsigned int);
            if (cerquilha && especie == 'x' && valor)
                apr_formato_texto(&pf, "0x", 2);
            if (cerquilha && especie == 'X' && valor)
                apr_formato_texto(&pf, "0X", 2);
            int base = especie == 'u' ? 10
                       : especie == 'o' ? 8 : 16;
            apr_formato_inteiro(&pf, valor, base, especie == 'X',
                                precisao, precisao >= 0);
        } else if (especie == 'f' || especie == 'F' || especie == 'e' ||
                   especie == 'E' || especie == 'g' || especie == 'G') {
            double valor = va_arg(argumentos, double);
            if (__builtin_signbit(valor)) {
                apr_formato_caractere(&pf, '-');
                valor = -valor;
            } else if (mais) apr_formato_caractere(&pf, '+');
            else if (espaco) apr_formato_caractere(&pf, ' ');
            char e = especie == 'F' ? 'f'
                     : especie == 'G' ? 'g' : especie;
            apr_formato_flutuante(&pf, valor, precisao, e);
        } else {
            apr_formato_caractere(&pf, '%');
            apr_formato_caractere(&pf, especie);
        }
        size_t n = pf.posicao < sizeof(pedaco) - 1 ? pf.posicao
                                                   : sizeof(pedaco) - 1;
        int faltam = largura - (int)n;
        if (faltam > 0 && !esquerda) {
            char enchimento = zero && especie != 's' && especie != 'c'
                                   ? '0' : ' ';
            /* zeros vão depois do sinal */
            size_t inicio = 0;
            if (enchimento == '0' && n > 0 &&
                (pedaco[0] == '-' || pedaco[0] == '+' ||
                 pedaco[0] == ' ')) {
                apr_formato_caractere(&f, pedaco[0]);
                inicio = 1;
            }
            apr_formato_repetir(&f, enchimento, faltam);
            apr_formato_texto(&f, pedaco + inicio, n - inicio);
        } else {
            apr_formato_texto(&f, pedaco, n);
            if (faltam > 0) apr_formato_repetir(&f, ' ', faltam);
        }
    }
    if (destino && capacidade > 0) {
        size_t fim = f.posicao < capacidade ? f.posicao
                                            : capacidade - 1;
        destino[fim] = 0;
    }
    return (int)f.posicao;
}

int snprintf(char *destino, size_t tamanho, const char *formato, ...) {
    va_list argumentos;
    va_start(argumentos, formato);
    int r = vsnprintf(destino, tamanho, formato, argumentos);
    va_end(argumentos);
    return r;
}

int sprintf(char *destino, const char *formato, ...) {
    va_list argumentos;
    va_start(argumentos, formato);
    int r = vsnprintf(destino, (size_t)-1, formato, argumentos);
    va_end(argumentos);
    return r;
}

int fprintf(FILE *arquivo, const char *formato, ...) {
    char buffer[4096];
    va_list argumentos;
    va_start(argumentos, formato);
    int r = vsnprintf(buffer, sizeof(buffer), formato, argumentos);
    va_end(argumentos);
    size_t n = strlen(buffer);
    fwrite(buffer, 1, n, arquivo);
    return r;
}

int printf(const char *formato, ...) {
    char buffer[4096];
    va_list argumentos;
    va_start(argumentos, formato);
    int r = vsnprintf(buffer, sizeof(buffer), formato, argumentos);
    va_end(argumentos);
    apr_wasm_escrever(buffer, strlen(buffer));
    return r;
}

/* ---------- saída do processo ----------
   exit/abort viram trap depois de guardar o código: o
   JavaScript captura o RuntimeError e lê saída + código
   da memória, que continua acessível. */
_Noreturn void exit(int codigo) {
    apr_wasm_codigo_saida = codigo;
    __builtin_trap();
}

_Noreturn void _exit(int codigo) { exit(codigo); }
_Noreturn void abort(void) { exit(134); }

char *getenv(const char *nome) { (void)nome; return NULL; }
pid_t getpid(void) { return 1; }
int abs(int valor) { return valor < 0 ? -valor : valor; }

int atoi(const char *texto) { return (int)strtoll(texto, NULL, 10); }
long long atoll(const char *texto) { return strtoll(texto, NULL, 10); }

long long strtoll(const char *texto, char **fim, int base) {
    const char *p = texto;
    while (*p == ' ' || *p == '\t' || *p == '\n') p++;
    bool negativo = false;
    if (*p == '+' || *p == '-') { negativo = *p == '-'; p++; }
    if ((base == 0 || base == 16) && p[0] == '0' &&
        (p[1] == 'x' || p[1] == 'X')) {
        base = 16;
        p += 2;
    }
    if (base == 0) base = *p == '0' ? 8 : 10;
    unsigned long long valor = 0;
    bool algum = false;
    for (;; p++) {
        int digito;
        if (*p >= '0' && *p <= '9') digito = *p - '0';
        else if (*p >= 'a' && *p <= 'z') digito = *p - 'a' + 10;
        else if (*p >= 'A' && *p <= 'Z') digito = *p - 'A' + 10;
        else break;
        if (digito >= base) break;
        valor = valor * (unsigned)base + (unsigned)digito;
        algum = true;
    }
    if (fim) *fim = (char *)(algum ? p : texto);
    return negativo ? -(long long)valor : (long long)valor;
}

double strtod(const char *texto, char **fim) {
    const char *p = texto;
    while (*p == ' ' || *p == '\t' || *p == '\n') p++;
    bool negativo = false;
    if (*p == '+' || *p == '-') { negativo = *p == '-'; p++; }
    double valor = 0;
    bool algum = false;
    while (*p >= '0' && *p <= '9') {
        valor = valor * 10 + (*p++ - '0');
        algum = true;
    }
    if (*p == '.') {
        p++;
        double casa = 0.1;
        while (*p >= '0' && *p <= '9') {
            valor += (*p++ - '0') * casa;
            casa /= 10;
            algum = true;
        }
    }
    if (algum && (*p == 'e' || *p == 'E')) {
        const char *antes = p;
        p++;
        bool expoente_negativo = false;
        if (*p == '+' || *p == '-') {
            expoente_negativo = *p == '-';
            p++;
        }
        if (*p >= '0' && *p <= '9') {
            int expoente = 0;
            while (*p >= '0' && *p <= '9')
                expoente = expoente * 10 + (*p++ - '0');
            double fator = 1.0;
            while (expoente-- > 0) fator *= 10.0;
            valor = expoente_negativo ? valor / fator : valor * fator;
        } else {
            p = antes;
        }
    }
    if (fim) *fim = (char *)(algum ? p : texto);
    return negativo ? -valor : valor;
}

void qsort(void *base, size_t quantidade, size_t tamanho,
           int (*comparar)(const void *, const void *)) {
    unsigned char *itens = base;
    if (quantidade < 2) return;
    /* quicksort recursivo com pivô do meio; troca octetos */
    size_t pivo = quantidade / 2;
    size_t i = 0, j = quantidade - 1;
    for (;;) {
        while (comparar(itens + i * tamanho, itens + pivo * tamanho) < 0)
            i++;
        while (comparar(itens + j * tamanho, itens + pivo * tamanho) > 0)
            j--;
        if (i >= j) break;
        for (size_t k = 0; k < tamanho; k++) {
            unsigned char troca = itens[i * tamanho + k];
            itens[i * tamanho + k] = itens[j * tamanho + k];
            itens[j * tamanho + k] = troca;
        }
        if (pivo == i) pivo = j;
        else if (pivo == j) pivo = i;
        i++;
        if (j == 0) break;
        j--;
    }
    qsort(itens, j + 1, tamanho, comparar);
    if (i < quantidade)
        qsort(itens + i * tamanho, quantidade - i, tamanho, comparar);
}

/* ---------- arquivos e pastas: recusa nomeada ---------- */
int stat(const char *caminho, struct stat *info) {
    (void)caminho; (void)info;
    errno = ENOENT;
    return -1;
}
int lstat(const char *caminho, struct stat *info) {
    return stat(caminho, info);
}
int remove(const char *caminho) {
    (void)caminho; errno = ENOSYS; return -1;
}
int rename(const char *origem, const char *destino) {
    (void)origem; (void)destino; errno = ENOSYS; return -1;
}
int mkdir(const char *caminho, mode_t modo) {
    (void)caminho; (void)modo; errno = ENOSYS; return -1;
}
char *realpath(const char *caminho, char *resolvido) {
    (void)caminho; (void)resolvido; errno = ENOENT; return NULL;
}
DIR *opendir(const char *caminho) {
    (void)caminho; errno = ENOENT; return NULL;
}
struct dirent *readdir(DIR *pasta) { (void)pasta; return NULL; }
int closedir(DIR *pasta) { (void)pasta; return 0; }

/* ---------- tempo: relógio de mentira, anda a cada leitura -- */
static long apr_wasm_relogio = 0;

int clock_gettime(int relogio, struct timespec *instante) {
    (void)relogio;
    apr_wasm_relogio++;
    instante->tv_sec = apr_wasm_relogio / 1000;
    instante->tv_nsec = (apr_wasm_relogio % 1000) * 1000000L;
    return 0;
}

int nanosleep(const struct timespec *pedido,
              struct timespec *restante) {
    (void)pedido; (void)restante;
    return 0;
}

time_t time(time_t *destino) {
    time_t agora = 1700000000 + apr_wasm_relogio;
    if (destino) *destino = agora;
    return agora;
}

/* ---------- sinais: não existem; tratador nunca dispara --- */
int sigaction(int sinal, const struct sigaction *nova,
              struct sigaction *antiga) {
    (void)sinal; (void)nova;
    if (antiga) memset(antiga, 0, sizeof(*antiga));
    return 0;
}

int sigaltstack(const stack_t *nova, stack_t *antiga) {
    (void)nova; (void)antiga;
    return 0;
}

sighandler_t signal(int sinal, sighandler_t tratador) {
    (void)sinal;
    return tratador;
}

int getrlimit(int recurso, struct rlimit *limite) {
    (void)recurso;
    limite->rlim_cur = RLIM_INFINITY;
    limite->rlim_max = RLIM_INFINITY;
    return 0;
}

int setrlimit(int recurso, const struct rlimit *limite) {
    (void)recurso; (void)limite;
    return 0;
}

int mallopt(int parametro, int valor) {
    (void)parametro; (void)valor;
    return 1;
}

/* ---------- fios: um fio só ----------
   Trava é no-op (ninguém disputa), criar fio recusa com
   erro: o lenhador do perfil árvore não sobe no navegador
   e o playground compila no perfil rápido, que nem chama.
   cond_wait nunca é alcançado sem fio criado. */
int pthread_mutex_lock(pthread_mutex_t *trava) {
    (void)trava; return 0;
}
int pthread_mutex_unlock(pthread_mutex_t *trava) {
    (void)trava; return 0;
}
int pthread_cond_wait(pthread_cond_t *sinal, pthread_mutex_t *trava) {
    (void)sinal; (void)trava; return 0;
}
int pthread_cond_timedwait(pthread_cond_t *sinal,
                           pthread_mutex_t *trava,
                           const struct timespec *prazo) {
    (void)sinal; (void)trava; (void)prazo; return 0;
}
int pthread_cond_signal(pthread_cond_t *sinal) {
    (void)sinal; return 0;
}
int pthread_attr_init(pthread_attr_t *atributos) {
    (void)atributos; return 0;
}
int pthread_attr_destroy(pthread_attr_t *atributos) {
    (void)atributos; return 0;
}
int pthread_attr_setstacksize(pthread_attr_t *atributos,
                              size_t tamanho) {
    (void)atributos; (void)tamanho; return 0;
}
int pthread_attr_setdetachstate(pthread_attr_t *atributos,
                                int estado) {
    (void)atributos; (void)estado; return 0;
}
int pthread_create(pthread_t *fio, const pthread_attr_t *atributos,
                   void *(*inicio)(void *), void *argumento) {
    (void)fio; (void)atributos; (void)inicio; (void)argumento;
    return 1; /* sem fios no playground */
}
int pthread_join(pthread_t fio, void **resultado) {
    (void)fio; (void)resultado; return 1;
}

/* ---------- estrangeiras e zlib: recusa nomeada ---------- */
void *dlopen(const char *caminho, int modo) {
    (void)caminho; (void)modo;
    return NULL;
}
void *dlsym(void *biblioteca, const char *nome) {
    (void)biblioteca; (void)nome;
    return NULL;
}
int dlclose(void *biblioteca) { (void)biblioteca; return 0; }
char *dlerror(void) {
    return "biblioteca estrangeira não existe no navegador";
}

/* símbolos da libffi que o C gerado declara extern */
char ffi_type_void[64];
char ffi_type_sint64[64];
char ffi_type_sint32[64];
char ffi_type_double[64];
char ffi_type_pointer[64];
int ffi_prep_cif(void *cif, unsigned abi, unsigned quantidade,
                 void *retorno, void **argumentos) {
    (void)cif; (void)abi; (void)quantidade;
    (void)retorno; (void)argumentos;
    return 1; /* erro: Estrangeiras recusada no navegador */
}
void ffi_call(void *cif, void (*funcao)(void), void *retorno,
              void **argumentos) {
    (void)cif; (void)funcao; (void)retorno; (void)argumentos;
    __builtin_trap();
}

uLong compressBound(uLong tamanho) { return tamanho + tamanho / 10 + 64; }
int compress2(Bytef *destino, uLongf *tamanho_destino,
              const Bytef *origem, uLong tamanho_origem, int nivel) {
    (void)destino; (void)tamanho_destino;
    (void)origem; (void)tamanho_origem; (void)nivel;
    return Z_BUF_ERROR; /* Octetos comprimidos fora do playground */
}
int inflateInit(z_stream *fluxo) { (void)fluxo; return Z_BUF_ERROR; }
int inflate(z_stream *fluxo, int descarga) {
    (void)fluxo; (void)descarga; return Z_BUF_ERROR;
}
int inflateEnd(z_stream *fluxo) { (void)fluxo; return Z_OK; }

/* ---------- conta flutuante ----------
   floor/ceil/trunc/fabs/sqrt são instrução wasm. O resto
   importa do Math do JavaScript, mas só entra no módulo
   se o C gerado realmente referenciar (gc-sections). */
double floor(double valor) { return __builtin_floor(valor); }
double ceil(double valor) { return __builtin_ceil(valor); }
double trunc(double valor) { return __builtin_trunc(valor); }
double fabs(double valor) { return __builtin_fabs(valor); }
double sqrt(double valor) { return __builtin_sqrt(valor); }
double fmin(double a, double b) { return a < b ? a : b; }
double fmax(double a, double b) { return a > b ? a : b; }
double copysign(double magnitude, double sinal) {
    return __builtin_copysign(magnitude, sinal);
}
double fmod(double a, double b) {
    if (b == 0) return NAN;
    double q = __builtin_trunc(a / b);
    return a - q * b;
}
double hypot(double a, double b) {
    return __builtin_sqrt(a * a + b * b);
}
double nextafter(double de, double para) {
    if (de == para) return para;
    union { double d; unsigned long long u; } bits = {de};
    if ((para > de) == (de > 0)) bits.u++;
    else bits.u--;
    return bits.d;
}

#define APR_IMPORTA_MATH(nome)                                        \
    __attribute__((import_module("env"), import_name(#nome)))         \
    double apr_env_##nome(double valor);                              \
    double nome(double valor) { return apr_env_##nome(valor); }
APR_IMPORTA_MATH(sin)
APR_IMPORTA_MATH(cos)
APR_IMPORTA_MATH(tan)
APR_IMPORTA_MATH(exp)
APR_IMPORTA_MATH(log)
APR_IMPORTA_MATH(cbrt)
APR_IMPORTA_MATH(asin)
APR_IMPORTA_MATH(acos)
APR_IMPORTA_MATH(atan)
APR_IMPORTA_MATH(log2)
APR_IMPORTA_MATH(log10)

/* rint é meio-para-par (Math.round do JS é meio-para-cima):
   implementado aqui para arredondar() da Aprumo não mudar. */
double rint(double valor) {
    if (!isfinite(valor)) return valor;
    double piso = __builtin_floor(valor);
    double diferenca = valor - piso;
    if (diferenca < 0.5) return piso;
    if (diferenca > 0.5) return piso + 1;
    double metade = piso / 2;
    return metade == __builtin_floor(metade) ? piso : piso + 1;
}
double modf(double valor, double *parte_inteira) {
    if (isinf(valor)) {
        *parte_inteira = valor;
        return __builtin_copysign(0, valor);
    }
    *parte_inteira = __builtin_trunc(valor);
    return valor - *parte_inteira;
}

__attribute__((import_module("env"), import_name("pow")))
double apr_env_pow(double base, double expoente);
double pow(double base, double expoente) {
    return apr_env_pow(base, expoente);
}
__attribute__((import_module("env"), import_name("atan2")))
double apr_env_atan2(double y, double x);
double atan2(double y, double x) { return apr_env_atan2(y, x); }

/* ---------- __int128 sem compiler-rt ----------
   O Decimal da Aprumo usa __int128; o clang wasm32 emite
   chamadas para estes ajudantes e não há compiler-rt no
   ambiente. Divisão é binária simples: lenta, correta. */
typedef unsigned __int128 apr_u128;
typedef __int128 apr_i128;

typedef union {
    apr_u128 inteiro;
    unsigned long long metades[2]; /* wasm é little-endian */
} AprU128Metades;

static apr_u128 apr_u128_de(unsigned long long baixo,
                            unsigned long long alto) {
    AprU128Metades u;
    u.metades[0] = baixo;
    u.metades[1] = alto;
    return u.inteiro;
}

apr_u128 __multi3(apr_u128 a, apr_u128 b) {
    AprU128Metades ua = {a}, ub = {b};
    unsigned long long a_baixo = ua.metades[0], a_alto = ua.metades[1];
    unsigned long long b_baixo = ub.metades[0], b_alto = ub.metades[1];
    /* produto 64x64 -> 128 por metades de 32 */
    unsigned long long a0 = a_baixo & 0xffffffffULL, a1 = a_baixo >> 32;
    unsigned long long b0 = b_baixo & 0xffffffffULL, b1 = b_baixo >> 32;
    unsigned long long p00 = a0 * b0, p01 = a0 * b1;
    unsigned long long p10 = a1 * b0, p11 = a1 * b1;
    unsigned long long meio = (p00 >> 32) + (p01 & 0xffffffffULL) +
                              (p10 & 0xffffffffULL);
    unsigned long long baixo = (meio << 32) | (p00 & 0xffffffffULL);
    unsigned long long alto = p11 + (p01 >> 32) + (p10 >> 32) +
                              (meio >> 32) + a_baixo * b_alto +
                              a_alto * b_baixo;
    return apr_u128_de(baixo, alto);
}

static apr_u128 apr_udivmod128(apr_u128 a, apr_u128 b, apr_u128 *resto) {
    if (b == 0) __builtin_trap();
    apr_u128 quociente = 0, r = 0;
    for (int i = 127; i >= 0; i--) {
        r = (r << 1) | ((a >> i) & 1);
        if (r >= b) {
            r -= b;
            quociente |= (apr_u128)1 << i;
        }
    }
    if (resto) *resto = r;
    return quociente;
}

apr_u128 __udivti3(apr_u128 a, apr_u128 b) {
    return apr_udivmod128(a, b, NULL);
}
apr_u128 __umodti3(apr_u128 a, apr_u128 b) {
    apr_u128 resto;
    apr_udivmod128(a, b, &resto);
    return resto;
}
apr_i128 __divti3(apr_i128 a, apr_i128 b) {
    bool negativo = (a < 0) != (b < 0);
    apr_u128 ua = a < 0 ? (apr_u128)-a : (apr_u128)a;
    apr_u128 ub = b < 0 ? (apr_u128)-b : (apr_u128)b;
    apr_u128 q = apr_udivmod128(ua, ub, NULL);
    return negativo ? -(apr_i128)q : (apr_i128)q;
}
apr_i128 __modti3(apr_i128 a, apr_i128 b) {
    apr_u128 ua = a < 0 ? (apr_u128)-a : (apr_u128)a;
    apr_u128 ub = b < 0 ? (apr_u128)-b : (apr_u128)b;
    apr_u128 resto;
    apr_udivmod128(ua, ub, &resto);
    return a < 0 ? -(apr_i128)resto : (apr_i128)resto;
}
apr_i128 __ashlti3(apr_i128 a, int deslocamento) {
    AprU128Metades u = {(apr_u128)a};
    unsigned long long baixo = u.metades[0], alto = u.metades[1];
    unsigned long long n_baixo, n_alto;
    if (deslocamento >= 64) {
        n_baixo = 0;
        n_alto = deslocamento >= 128 ? 0 : baixo << (deslocamento - 64);
    } else if (deslocamento == 0) {
        n_baixo = baixo; n_alto = alto;
    } else {
        n_baixo = baixo << deslocamento;
        n_alto = (alto << deslocamento) | (baixo >> (64 - deslocamento));
    }
    return (apr_i128)apr_u128_de(n_baixo, n_alto);
}
apr_i128 __lshrti3(apr_i128 a, int deslocamento) {
    AprU128Metades u = {(apr_u128)a};
    unsigned long long baixo = u.metades[0], alto = u.metades[1];
    unsigned long long n_baixo, n_alto;
    if (deslocamento >= 64) {
        n_alto = 0;
        n_baixo = deslocamento >= 128 ? 0 : alto >> (deslocamento - 64);
    } else if (deslocamento == 0) {
        n_baixo = baixo; n_alto = alto;
    } else {
        n_alto = alto >> deslocamento;
        n_baixo = (baixo >> deslocamento) |
                  (alto << (64 - deslocamento));
    }
    return (apr_i128)apr_u128_de(n_baixo, n_alto);
}
apr_i128 __ashrti3(apr_i128 a, int deslocamento) {
    if (deslocamento >= 128) return a < 0 ? -1 : 0;
    apr_i128 r = __lshrti3(a, deslocamento);
    if (a < 0 && deslocamento > 0) {
        apr_u128 mascara = ~(apr_u128)0 << (128 - deslocamento);
        r |= (apr_i128)mascara;
    }
    return r;
}
double __floattidf(apr_i128 valor) {
    bool negativo = valor < 0;
    apr_u128 u = negativo ? (apr_u128)-valor : (apr_u128)valor;
    AprU128Metades m = {u};
    double r = (double)m.metades[1] * 18446744073709551616.0 +
               (double)m.metades[0];
    return negativo ? -r : r;
}
double __floatuntidf(apr_u128 valor) {
    AprU128Metades m = {valor};
    return (double)m.metades[1] * 18446744073709551616.0 +
           (double)m.metades[0];
}
apr_i128 __fixdfti(double valor) {
    if (__builtin_isnan(valor)) return 0;
    bool negativo = valor < 0;
    double v = negativo ? -valor : valor;
    apr_u128 r;
    if (v >= 18446744073709551616.0) {
        double alto = __builtin_floor(v / 18446744073709551616.0);
        r = apr_u128_de(
            (unsigned long long)(v - alto * 18446744073709551616.0),
            (unsigned long long)alto);
    } else {
        r = (unsigned long long)v;
    }
    return negativo ? -(apr_i128)r : (apr_i128)r;
}
apr_u128 __fixunsdfti(double valor) {
    if (__builtin_isnan(valor) || valor <= 0) return 0;
    return (apr_u128)__fixdfti(valor);
}

/* ---------- porta do playground ----------
   O JavaScript: reserva a entrada, escreve o código .apr
   em UTF-8, chama verificar(tamanho) e lê a saída.
   verificar monta argv = {"playground", fonte} e chama o
   main gerado, que entrega a fonte ao conferidor Aprumo. */
extern int main(int argc, char **argv);
static char *apr_wasm_entrada = 0;

__attribute__((export_name("entrada_reservar")))
char *entrada_reservar(int tamanho) {
    apr_wasm_entrada = malloc((size_t)tamanho + 1);
    return apr_wasm_entrada;
}

__attribute__((export_name("verificar")))
int verificar(int tamanho) {
    apr_wasm_saida_tamanho = 0;
    if (apr_wasm_saida) apr_wasm_saida[0] = 0;
    apr_wasm_codigo_saida = 0;
    apr_wasm_entrada[tamanho] = 0;
    char *argumentos[3];
    argumentos[0] = "playground";
    argumentos[1] = apr_wasm_entrada;
    argumentos[2] = NULL;
    int codigo = main(2, argumentos);
    apr_wasm_codigo_saida = codigo;
    return codigo;
}

__attribute__((export_name("saida_dados")))
const char *saida_dados(void) {
    return apr_wasm_saida ? apr_wasm_saida : "";
}

__attribute__((export_name("saida_tamanho")))
int saida_tamanho(void) { return (int)apr_wasm_saida_tamanho; }

__attribute__((export_name("codigo_saida")))
int codigo_saida(void) { return apr_wasm_codigo_saida; }
