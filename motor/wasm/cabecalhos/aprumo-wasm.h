/* Shim freestanding da Aprumo para WebAssembly (playground).
   Declara só a superfície de libc que o C gerado pela Aprumo
   referencia; a implementação mora em ../aprumo-wasm.c.
   Sem emcc, sem WASI: clang --target=wasm32 -nostdlib.
   Cada cabeçalho de sistema em cabecalhos/ inclui este arquivo. */
#ifndef APRUMO_WASM_H
#define APRUMO_WASM_H

#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdarg.h>

/* ---- tipos básicos ---- */
typedef long ssize_t;
typedef long off_t;
typedef int pid_t;
typedef unsigned mode_t;
typedef long time_t;
typedef unsigned long rlim_t;
typedef void (*sighandler_t)(int);

#ifndef NULL
#define NULL ((void *)0)
#endif
#define EOF (-1)

/* ---- errno ---- */
extern int errno;
#define EPERM 1
#define ENOENT 2
#define EACCES 13
#define EEXIST 17
#define ENOTDIR 20
#define EINVAL 22
#define ENOMEM 12
#define ENOSYS 38

/* ---- memória (stdlib) ---- */
void *malloc(size_t tamanho);
void *calloc(size_t quantidade, size_t tamanho);
void *realloc(void *ponteiro, size_t tamanho);
void free(void *ponteiro);
_Noreturn void exit(int codigo);
_Noreturn void abort(void);
_Noreturn void _exit(int codigo);
char *getenv(const char *nome);
int atoi(const char *texto);
long long atoll(const char *texto);
long long strtoll(const char *texto, char **fim, int base);
double strtod(const char *texto, char **fim);
void qsort(void *base, size_t quantidade, size_t tamanho,
           int (*comparar)(const void *, const void *));
int abs(int valor);

/* ---- texto/memória (string) ---- */
void *memcpy(void *destino, const void *origem, size_t tamanho);
void *memmove(void *destino, const void *origem, size_t tamanho);
void *memset(void *destino, int valor, size_t tamanho);
int memcmp(const void *a, const void *b, size_t tamanho);
void *memchr(const void *bloco, int valor, size_t tamanho);
void *memmem(const void *palheiro, size_t tamanho_palheiro,
             const void *agulha, size_t tamanho_agulha);
size_t strlen(const char *texto);
int strcmp(const char *a, const char *b);
int strncmp(const char *a, const char *b, size_t tamanho);
char *strcpy(char *destino, const char *origem);
char *strcat(char *destino, const char *origem);
char *strchr(const char *texto, int valor);
char *strrchr(const char *texto, int valor);
char *strstr(const char *palheiro, const char *agulha);

/* ---- entrada/saída (stdio) ---- */
typedef struct AprArquivo FILE;
extern FILE *stdin;
extern FILE *stdout;
extern FILE *stderr;
FILE *fopen(const char *caminho, const char *modo);
int fclose(FILE *arquivo);
size_t fread(void *destino, size_t tamanho, size_t quantidade,
             FILE *arquivo);
size_t fwrite(const void *origem, size_t tamanho, size_t quantidade,
              FILE *arquivo);
int ferror(FILE *arquivo);
int fprintf(FILE *arquivo, const char *formato, ...);
int printf(const char *formato, ...);
int sprintf(char *destino, const char *formato, ...);
int snprintf(char *destino, size_t tamanho, const char *formato, ...);
int vsnprintf(char *destino, size_t tamanho, const char *formato,
              va_list argumentos);
int fputs(const char *texto, FILE *arquivo);
int putchar(int valor);

/* ---- sistema de arquivos / processo (unistd, stat, dirent) ---- */
ssize_t write(int descritor, const void *dados, size_t tamanho);
pid_t getpid(void);
int remove(const char *caminho);
int rename(const char *origem, const char *destino);
int mkdir(const char *caminho, mode_t modo);
char *realpath(const char *caminho, char *resolvido);

struct stat {
    mode_t st_mode;
    off_t st_size;
};
#define S_IFMT 0170000
#define S_IFDIR 0040000
#define S_IFREG 0100000
#define S_ISDIR(modo) (((modo) & S_IFMT) == S_IFDIR)
#define S_ISREG(modo) (((modo) & S_IFMT) == S_IFREG)
int stat(const char *caminho, struct stat *info);
int lstat(const char *caminho, struct stat *info);

typedef struct AprPasta DIR;
struct dirent {
    char d_name[256];
};
DIR *opendir(const char *caminho);
struct dirent *readdir(DIR *pasta);
int closedir(DIR *pasta);

/* ---- tempo ---- */
struct timespec {
    time_t tv_sec;
    long tv_nsec;
};
#define CLOCK_REALTIME 0
#define CLOCK_MONOTONIC 1
int clock_gettime(int relogio, struct timespec *instante);
int nanosleep(const struct timespec *pedido, struct timespec *restante);
time_t time(time_t *destino);

/* ---- sinais ---- */
#define SIGSEGV 11
#define SIGABRT 6
#define SIGFPE 8
#define SA_ONSTACK 0x08000000
typedef struct {
    unsigned long __bits[16];
} sigset_t;
typedef struct {
    void *ss_sp;
    int ss_flags;
    size_t ss_size;
} stack_t;
struct sigaction {
    sighandler_t sa_handler;
    sigset_t sa_mask;
    int sa_flags;
    void (*sa_restorer)(void);
};
int sigaction(int sinal, const struct sigaction *nova,
              struct sigaction *antiga);
int sigaltstack(const stack_t *nova, stack_t *antiga);
sighandler_t signal(int sinal, sighandler_t tratador);

/* ---- limites (sys/resource) ---- */
#define RLIMIT_STACK 3
#define RLIM_INFINITY ((rlim_t)-1)
struct rlimit {
    rlim_t rlim_cur;
    rlim_t rlim_max;
};
int getrlimit(int recurso, struct rlimit *limite);
int setrlimit(int recurso, const struct rlimit *limite);

/* ---- fios (pthread): playground é um fio só ---- */
typedef struct { long __dados[8]; } pthread_mutex_t;
typedef struct { long __dados[8]; } pthread_cond_t;
typedef struct { long __dados[8]; } pthread_attr_t;
typedef unsigned long pthread_t;
#define PTHREAD_MUTEX_INITIALIZER {{0}}
#define PTHREAD_COND_INITIALIZER {{0}}
#define PTHREAD_CREATE_DETACHED 1
int pthread_mutex_lock(pthread_mutex_t *trava);
int pthread_mutex_unlock(pthread_mutex_t *trava);
int pthread_cond_wait(pthread_cond_t *sinal, pthread_mutex_t *trava);
int pthread_cond_timedwait(pthread_cond_t *sinal,
                           pthread_mutex_t *trava,
                           const struct timespec *prazo);
int pthread_cond_signal(pthread_cond_t *sinal);
int pthread_attr_init(pthread_attr_t *atributos);
int pthread_attr_destroy(pthread_attr_t *atributos);
int pthread_attr_setstacksize(pthread_attr_t *atributos, size_t tamanho);
int pthread_attr_setdetachstate(pthread_attr_t *atributos, int estado);
int pthread_create(pthread_t *fio, const pthread_attr_t *atributos,
                   void *(*inicio)(void *), void *argumento);
int pthread_join(pthread_t fio, void **resultado);

/* ---- biblioteca estrangeira (dlfcn): recusada no navegador ---- */
#define RTLD_NOW 2
#define RTLD_LAZY 1
#define RTLD_LOCAL 0
#define RTLD_GLOBAL 0x100
void *dlopen(const char *caminho, int modo);
void *dlsym(void *biblioteca, const char *nome);
int dlclose(void *biblioteca);
char *dlerror(void);

/* ---- zlib: recusada no navegador (Octetos comprimidos) ---- */
typedef unsigned int uInt;
typedef unsigned long uLong;
typedef unsigned long uLongf;
typedef unsigned char Bytef;
typedef struct {
    const Bytef *next_in;
    uInt avail_in;
    uLong total_in;
    Bytef *next_out;
    uInt avail_out;
    uLong total_out;
    char *msg;
    void *state;
    void *zalloc;
    void *zfree;
    void *opaque;
    int data_type;
    uLong adler;
    uLong reserved;
} z_stream;
#define Z_OK 0
#define Z_STREAM_END 1
#define Z_NO_FLUSH 0
#define Z_BUF_ERROR (-5)
uLong compressBound(uLong tamanho);
int compress2(Bytef *destino, uLongf *tamanho_destino,
              const Bytef *origem, uLong tamanho_origem, int nivel);
int inflateInit(z_stream *fluxo);
int inflate(z_stream *fluxo, int descarga);
int inflateEnd(z_stream *fluxo);

/* ---- conta flutuante (math) ---- */
#define INFINITY __builtin_inf()
#define NAN __builtin_nan("")
#define isnan(v) __builtin_isnan(v)
#define isinf(v) __builtin_isinf_sign(v)
#define isfinite(v) __builtin_isfinite(v)
#define signbit(v) __builtin_signbit(v)
double floor(double valor);
double ceil(double valor);
double trunc(double valor);
double fabs(double valor);
double sqrt(double valor);
double fmin(double a, double b);
double fmax(double a, double b);
double copysign(double magnitude, double sinal);
double fmod(double a, double b);
double hypot(double a, double b);
double sin(double valor);
double cos(double valor);
double tan(double valor);
double exp(double valor);
double log(double valor);
double pow(double base, double expoente);
double atan2(double y, double x);
double nextafter(double de, double para);
double rint(double valor);
double modf(double valor, double *parte_inteira);
double cbrt(double valor);
double asin(double valor);
double acos(double valor);
double atan(double valor);
double log2(double valor);
double log10(double valor);

/* ---- malloc.h ---- */
#define M_ARENA_MAX (-8)
int mallopt(int parametro, int valor);

#endif /* APRUMO_WASM_H */
