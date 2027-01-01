#!/usr/bin/env python3
"""Gerador Aprumo -> C (fatias 4 e 5, motor próprio).

Reaproveita leitor e conferidor de aprumo.py: quem chama já carregou
e conferiu o módulo; aqui só traduz o subconjunto computacional do
PLANO-FATIA-4.md e PLANO-FATIA-5.md para C, compilado depois com gcc -O2. Construção
fora do subconjunto é recusada nomeando o limite, nunca traduzida
errada em silêncio.

Representações: Inteiro int64_t com conta conferida inline via
__builtin_*_overflow e prova de intervalo quando ela dispensa a
conferência (estouro fora de resultado(...) é APR601, dentro vira
Erro), Lógico bool, Decimal escalonado de 128 bits (mantissa
__int128, até 38 dígitos), Mapa e Conjunto {ponteiro + quantidade}
imutáveis por cópia, registro struct, variantes/Resultado/Opcional
struct com marca + união. Capacidades do nativo: Diário e
Argumentos (fatia 6, programa real da casa).

Fatia 13 (versão soltada avisa o lenhador): no perfil árvore,
Lista/Texto publicados carregam contagem de referências por
versão (e por galho); copiar referência soma, soltar a última
manda os setores para a quarentena do lenhador, que olha o veio
antes de podar e reaproveitar. Setor compartilhado só poda
quando a última versão que o alcança morre; metadados da versão
(índice, receita, plano) são liberáveis e voltam com ela.
Posse uniforme no gerador: expressão entrega referência própria,
quem guarda transfere ou retém, quem morre solta — fim de
escopo, sobrescrita e último uso. Perfil rápido intocado.

Fatia 12 (desenho de Caio, bifurcação e trem-bala): perfil
rápido escolhido no início do projeto (`compilar --perfil
rapido`), mesma língua e semântica; arena linear, lista/texto
em fileira mutável amortizada igual Vec/String, sem árvore,
sem lenhador, sem poda e sem congelamento com receita — ao
publicar, a fileira vira o valor plano direto. O selo vira
bilhete de viagem (geração+versão): funcionário confere
válido/vencido antes de tocar a fileira; bilhete vencido é
recusado sem tocar memória errada. Partida preguiçosa: sem
fio de pilha grande nem lenhador, pilha do processo cresce
sob demanda (limite levantado) e APR602 continua valendo.
Perfil árvore (fatias 8 a 11) continua o padrão para projeto
grande.

Fatia 11 (desenho de Caio, setores e lenhador): lista/texto em
setores contíguos grandes (256 itens/2048 bytes), selo curto
letra+versão no tronco-DNA, montador mutável dentro do setor
adotado sem cópia ao congelar, mapa de setores vivos entregue
antes ao processador com busca antecipada, e lenhador em fio
paralelo podando folha seca em duas etapas olhando o veio —
quarentena e prova de morto e sem vida antes de cortar;
espaço podado volta ao montador.

Fatia 10 (montador que congela): enquanto lista/texto estão sendo
montados localmente e nenhuma versão foi publicada, crescem em
fileira amortizada com capacidade dobrando, sem árvore nem selo
por acrescentar/concatenar. O gerador só usa montador com prova de
não-publicação (acumulador recursivo linear e cadeia local de
transformar/filtrar/reduzir); ao publicar, congela uma vez em
galhos selados com tronco-DNA. Sem prova, caminho arborizado.
Versão publicada é imutável e versão velha fica intacta.

Fatia 9 (desenho de Caio, mapa da linha): percursos seguem o
roteiro dos galhos selados no tronco, com busca antecipada da
próxima estação para o cache e galhos contíguos na arena na ordem
de construção; transformar/reduzir numérico usa ponteiros sem
aliasing e alinhamento para o compilador vetorizar onde a
semântica e a conferência de estouro permitem.

Fatia 8 (desenho de Caio, pensamento arborizado): Lista e Texto
arborizados com tronco-DNA. O tronco guarda a receita de
construção, a quantidade, o selo geral e o selo de cada galho com
endereço e início; galho selado não se reconfere item a item —
transformar/filtrar/reduzir/conter pulam galho conhecido pelo
selo (cache por galho; selo igual com galho diferente é dúvida e
compara o conteúdo antes de reusar). Dúvida resolve selo do
tronco contra selo recomputado do galho; galho perdido/corrompido
se reconstrói pela receita do tronco. Construção em sequência
cresce em fileira no galho da ponta (montador local enquanto
ninguém viu) e congela selando; versão velha fica intacta
compartilhando galhos, sem cópia da sequência inteira.
"""
import math
import os
import unicodedata
from contextlib import contextmanager
from decimal import Decimal

import aprumo as A

INT_MIN, INT_MAX = A.INT_MIN, A.INT_MAX


class ForaDoSubconjunto(Exception):
    def __init__(self, limite, no=None):
        super().__init__(limite)
        self.limite = limite
        self.no = no


def _ident(nome):
    """Nome Aprumo -> identificador C, injetivo (acento vira _uXXXX_)."""
    saida = []
    for ch in nome:
        if ch == "_":
            saida.append("__")
        elif ch.isascii() and (ch.isalnum()):
            saida.append(ch)
        else:
            saida.append(f"_u{ord(ch):04x}_")
    return "".join(saida)


def _c_texto_literal(texto):
    dados = texto.encode("utf-8")
    # escape hex fecha a string: "\x0a" "Desconto" — sem fechar,
    # o D seguinte entra no escape e muda o byte (fatia 6)
    partes, atual = [], ""
    for b in dados:
        if 32 <= b < 127 and chr(b) not in '"\\':
            atual += chr(b)
        else:
            if atual:
                partes.append(f'"{atual}"'); atual = ""
            partes.append(f'"\\x{b:02x}"')
    if atual or not partes:
        partes.append(f'"{atual}"')
    return f"(AprTexto){{{' '.join(partes)}, {len(dados)}}}"


PREAMBULO = r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <signal.h>
#include <pthread.h>
#include <unistd.h>
#include <stdatomic.h>
#include <time.h>
#include <dlfcn.h> /* fatia 17: a intérprete */
#include <sys/resource.h>
#ifdef __GLIBC__
#include <malloc.h>
#endif
/* Fatia 12 — bifurcação de perfis (desenho de Caio): 0 é a
   árvore que floresce (fatias 8 a 11, projeto grande); 1 é o
   trem-bala (projeto pequeno e rápido): arena linear, fileira
   mutável amortizada, bilhete no lugar do selo, sem lenhador.
   Mesma língua e semântica nos dois; muda a representação. */
#ifndef APR_PERFIL_RAPIDO
#define APR_PERFIL_RAPIDO 0
#endif
/* Bilhete de viagem (fatia 12): geração identifica a fileira,
   versão sobe quando o montador troca de buffer ao crescer e
   ao publicar. Conferir é comparar dois números — válido
   passa, vencido é recusado sem tocar a memória da fileira.
   Geração 0 é literal/sem dono: nunca muta, sempre válido. */
typedef struct { uint64_t geracao; uint64_t versao; } AprBilhete;
static uint64_t apr_bilhete_proxima_geracao = 1;
static AprBilhete apr_bilhete_novo(void) {
    return (AprBilhete){apr_bilhete_proxima_geracao++, 0};
}
static bool apr_bilhete_valido(AprBilhete bilhete,
                               AprBilhete atual_do_dono) {
    if (bilhete.geracao == 0) return true;
    return bilhete.geracao == atual_do_dono.geracao &&
           bilhete.versao == atual_do_dono.versao;
}

/* Fatia 13 — reter/soltar dos tipos sem coleção: identidade */
static inline int64_t apr_reter_inteiro(int64_t v) { return v; }
static inline double apr_reter_flutuante(double v) { return v; }
static inline void apr_soltar_flutuante(double v) { (void)v; }
static inline void apr_soltar_inteiro(int64_t v) { (void)v; }
static inline bool apr_reter_logico(bool v) { return v; }
static inline void apr_soltar_logico(bool v) { (void)v; }
static inline int64_t apr_reter_unidade(int64_t v) { return v; }
static inline void apr_soltar_unidade(int64_t v) { (void)v; }

/* Fatia 8 — lista e texto arborizados, tronco-DNA (desenho de
   Caio): tronco guarda receita, quantidade, selo geral e selo de
   cada galho com endereço e início; galho selado não se reconfere
   item a item. Texto plano (literal/fatia) tem tronco NULL;
   texto arborizado tem dados NULL e o tronco com os galhos. */
/* Fatia 11 — setores: galho vira setor contíguo grande, com
   selo curto letra+versão no tronco e lenhador podando folha
   seca em paralelo (registro abaixo, depois da arena). */
#define APR_SETOR_LISTA 256
#define APR_SETOR_TEXTO 2048
#define APR_GALHO_LISTA APR_SETOR_LISTA
#define APR_GALHO_TEXTO APR_SETOR_TEXTO
typedef struct AprSetor AprSetor;
typedef struct AprTroncoTexto AprTroncoTexto;
typedef struct { const char *dados; int64_t tamanho;
                 AprTroncoTexto *tronco; AprBilhete bilhete;
                 bool dados_liberavel; int64_t *referencias; }
    AprTexto;
typedef struct { __int128 mantissa; int32_t escala;
                 bool zero_negativo; } AprDecimal;
/* Fatia 15B — Intervalo: de início até fim exclusivo, de passo
   em passo; passo zero ou sentido contrário é vazio, sem erro.
   Grade<T> é struct gerada por tipo {largura, altura, dados:
   Lista<T> em ordem de leitura}; posse é a da lista de dados. */
typedef struct { int64_t inicio; int64_t fim; int64_t passo; }
    AprIntervalo;
static inline AprIntervalo apr_reter_intervalo(AprIntervalo v) {
    return v;
}
static inline void apr_soltar_intervalo(AprIntervalo v) { (void)v; }
typedef struct { AprTexto *itens; int64_t quantidade; uint64_t selo;
                 bool selado; AprSetor *setor;
                 int64_t *referencias; } AprGalhoListaTexto;
typedef struct AprReceitaListaTexto AprReceitaListaTexto;
/* Fatia 14 — índice de galhos em blocos de 16 (tronco filho
   aponta pai+diferença): versão nova copia o índice de blocos e
   só o último bloco; galho herdado não soma contagem, quem segura
   é o bloco. Selo mora no galho, selo curto no setor, início se
   deriva — sem vetores auxiliares por versão. */
#define APR_GALHOS_POR_BLOCO 16
#define APR_BLOCOS_QTD(q) (((q) + APR_GALHOS_POR_BLOCO - 1) / \
                           APR_GALHOS_POR_BLOCO)
typedef struct { int64_t *referencias; int64_t qtd;
                 AprGalhoListaTexto *galhos[APR_GALHOS_POR_BLOCO]; }
    AprBlocoListaTexto;
typedef struct { AprBlocoListaTexto **galhos;
                 int64_t quantidade;
                 int64_t galhos_qtd; uint64_t selo;
                 AprReceitaListaTexto *receita;
                 AprTexto *plano; int64_t capacidade;
                 AprBilhete bilhete;
                 int64_t *referencias; bool plano_liberavel; }
    AprListaTexto;
/* Montador local (fatia 10): fileira amortizada ainda não
   publicada. Só o gerador cria, com prova de não-publicação;
   publicar congela em galhos selados com tronco-DNA. */
typedef struct { AprTexto *itens; int64_t quantidade;
                 int64_t capacidade; AprSetor *setor;
                 AprBilhete bilhete; } AprMontadorListaTexto;
static inline AprDecimal apr_reter_decimal(AprDecimal v) { return v; }
static inline void apr_soltar_decimal(AprDecimal v) { (void)v; }
typedef struct { char *dados; int64_t tamanho; int64_t capacidade;
                 int64_t pontos; AprSetor *setor;
                 AprBilhete bilhete; } AprMontadorTexto;
struct AprReceitaListaTexto { int operacao; /* 0 origem, 1 acrescentar */
    AprListaTexto anterior; AprTexto *item; AprTexto *origem;
    int64_t origem_qtd; };
typedef struct { char *dados; int64_t tamanho;
                 int64_t pontos; uint64_t selo; bool selado;
                 AprSetor *setor; int64_t *referencias; }
    AprGalhoTexto;
typedef struct { AprTexto anterior; AprTexto acrescentado; }
    AprReceitaTexto;
typedef struct { int64_t *referencias; int64_t qtd;
                 AprGalhoTexto *galhos[APR_GALHOS_POR_BLOCO]; }
    AprBlocoTexto;
struct AprTroncoTexto { AprBlocoTexto **galhos;
    int64_t galhos_qtd; int64_t tamanho;
    int64_t pontos; uint64_t selo; AprReceitaTexto *receita;
    char *plano;
    int64_t *referencias; bool plano_liberavel; };
/* cache de galho conhecido pelo selo (fatia 8): chave mistura selo
   do galho com capturas/acumulador/item; galho é o endereço de
   origem para a dúvida selo-contra-selo comparar conteúdo quando
   o selo bate mas o galho é outro. */
typedef struct { uint64_t chave; const void *galho; void *resultado;
                 void *extra; int64_t quantidade; uint64_t selo;
                 int64_t valor; int64_t valor_entrada;
                 bool ocupado;
                 void (*soltar_galho)(void *);
                 void (*soltar_resultado)(void *);
                 void (*soltar_extra)(void *); }
    AprCacheGalho;

static int apr_modo_resultado = 0;
static int apr_erro_conta = 0; /* 1 Estouro, 2 DivisaoPorZero */

/* Fatia 9 — arena da linha: alocações nascem contíguas, na ordem
   de construção do roteiro, para galhos vizinhos morarem vizinhos
   no cache. Nada é liberado individualmente (representação
   imutável compartilhada), então a arena só avança; bloco grande
   vai direto ao malloc. Alinhamento de 16 bytes para vetor. */
/* Trem-bala: bloco menor nasce preguiçoso, só do tamanho que o
   programa pequeno pede; árvore mantém a quadra grande. */
#if APR_PERFIL_RAPIDO
#define APR_ARENA_BLOCO ((size_t)64 << 10)
#else
#define APR_ARENA_BLOCO ((size_t)4 << 20)
#endif
static _Thread_local char *apr_arena_atual = NULL;
static _Thread_local char *apr_arena_fim = NULL;
static void *apr_aloca(size_t n) {
    n = (n + 15) & ~(size_t)15;
    if (n == 0) n = 16;
    if (n > APR_ARENA_BLOCO / 2) {
        void *p = malloc(n);
        if (!p) { fprintf(stderr, "sem memória\n"); exit(1); }
        return p;
    }
    if ((size_t)(apr_arena_fim - apr_arena_atual) < n) {
        char *bloco = malloc(APR_ARENA_BLOCO);
        if (!bloco) { fprintf(stderr, "sem memória\n"); exit(1); }
        apr_arena_atual = bloco;
        apr_arena_fim = bloco + APR_ARENA_BLOCO;
    }
    void *p = apr_arena_atual;
    apr_arena_atual += n;
    return p;
}
/* Busca antecipada da próxima estação (fatia 9): enquanto o
   processador trabalha no galho atual, o seguinte do roteiro já
   viaja da RAM para o cache. Distância de uma estação: o galho
   tem 32 itens/256 bytes, trabalho bastante para cobrir a viagem
   sem expulsar o atual. Selo confirma a passagem pelo mapa do
   tronco, sem conferir conteúdo. */
#define APR_DISTANCIA_LINHA 1
/* Arena não libera individualmente: liberar é não fazer nada,
   o bloco inteiro morre com o processo. */
static inline void apr_libera(void *p) { (void)p; }
/* Fatia 13 — metadado de versão publicada é liberável: índice,
   receita, plano e galho nascem aqui e voltam quando a última
   referência da versão morre, em vez de acumular na arena.
   Trem-bala não usa: fileira plana morre com o processo. */
static inline void *apr_aloca_versao(size_t n) {
    void *p = malloc(n ? n : 16);
    if (!p) { fprintf(stderr, "sem memória\n"); exit(1); }
    return p;
}
static inline void apr_libera_versao(void *p) { free(p); }
/* Fatia 15B: vetor de quantidade vinda do programa; multiplicação
   de tamanho conferida antes de alocar (sem volta silenciosa). */
static inline void *apr_aloca_versao_qtd(size_t tamanho_item,
                                         int64_t quantidade) {
    if (quantidade < 0 ||
        (uint64_t)quantidade > (uint64_t)SIZE_MAX / tamanho_item) {
        fprintf(stderr, "sem memória\n"); exit(1);
    }
    return apr_aloca_versao(tamanho_item * (size_t)quantidade);
}
static inline int64_t *apr_contador_em_fim(void *base,
                                           size_t tamanho) {
#if APR_PERFIL_RAPIDO
    (void)base; (void)tamanho; return NULL;
#else
    int64_t *c = (int64_t *)((char *)base + tamanho);
    *c = 1;
    return c;
#endif
}
static inline int64_t *apr_contador_novo(void) {
#if APR_PERFIL_RAPIDO
    return NULL;  /* trem-bala não conta referência */
#else
    int64_t *c = apr_aloca_versao(sizeof(int64_t));
    *c = 1;
    return c;
#endif
}
/* cache de galho: entrada nova solta a velha (galho retido,
   resultado e extra) antes de ocupar o lugar */
static inline void apr_cache_soltar_entrada(AprCacheGalho *e) {
    if (!e->ocupado) return;
    if (e->soltar_galho) e->soltar_galho((void *)e->galho);
    if (e->soltar_resultado) e->soltar_resultado(e->resultado);
    if (e->soltar_extra) e->soltar_extra(e->extra);
    e->ocupado = false;
    e->galho = NULL; e->resultado = NULL; e->extra = NULL;
    e->soltar_galho = NULL; e->soltar_resultado = NULL;
    e->soltar_extra = NULL;
}
static inline void apr_busca_antecipada(const void *p) {
    if (p) __builtin_prefetch(p, 0, 3);
}

/* Fatia 11 — setores, selo curto e lenhador (desenho de Caio):
   uma estrutura só tipo lista, dividida em setores contíguos
   grandes; montador mutável dentro do setor; tronco-DNA guarda
   mapa, significado de cada letra e selo curto letra+versão
   (A07, B23 — forma de leitura; número interno é maior, sem
   estourar em 99). Lenhador em fio paralelo poda folha seca e
   grita para o tronco riscar do mapa de busca: crescer não
   espera podar. Corte errado se evita olhando o veio: poda em
   duas etapas — quarentena (riscado do mapa) e só corta depois
   de provar morto e sem vida: nenhuma referência viva, nenhum
   leitor, selo/versão conferidos, graça vencida. Setor com vida
   volta ao mapa. Espaço podado volta ao montador. Busca em selo
   riscado é desviada sem tocar memória podada. */
enum AprEstadoSetor { APR_SETOR_VIVO, APR_SETOR_QUARENTENA,
                      APR_SETOR_PODADO };
struct AprSetor {
    uint64_t id;            /* número interno, sem teto de 99 */
    char letra;             /* setor no mapa do tronco */
    uint64_t versao;        /* sobe a cada reaproveitamento */
    char selo_curto[8];     /* leitura: letra + versão % 100 */
    const char *significado;/* o que a letra representa */
    void *dados;
    size_t capacidade;
    _Atomic int estado;
    _Atomic int64_t referencias; /* versões vivas que alcançam */
    _Atomic int64_t leitores;    /* quem está lendo agora */
    uint64_t selo_conteudo;      /* veio: selo conferido na poda */
    uint64_t quarentena_epoca;
    int classe;             /* gaveta de tamanho (fatia 14) */
    AprSetor *proximo;      /* registro (mapa do tronco) */
    AprSetor *livre_proximo;/* podados reaproveitáveis */
    AprSetor *quarentena_proximo;
};
static pthread_mutex_t apr_setores_trava = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t apr_lenhador_sinal = PTHREAD_COND_INITIALIZER;
static AprSetor *apr_setores_registro = NULL;
/* Fatia 14 — gaveta por classe de tamanho (arsenal da planta do
   Blood): achar setor livre é olhar a gaveta certa, não varrer a
   lista atrás do melhor encaixe. O fio dono guarda lista local
   por classe e aloca sem trava; o lenhador devolve podado para a
   gaveta global sob trava, e o dono reabastece em lote. */
#define APR_CLASSES_SETOR 25
static AprSetor *apr_setores_livres_classe[APR_CLASSES_SETOR];
static _Thread_local AprSetor *apr_livres_locais[APR_CLASSES_SETOR];
static int apr_classe_setor(size_t tamanho) {
    int classe = 0;
    size_t teto = 2048;
    while (tamanho > teto && classe < APR_CLASSES_SETOR - 1) {
        teto <<= 1; classe++;
    }
    return classe;
}
static size_t apr_tamanho_classe(int classe) {
    return (size_t)2048 << classe;
}
static AprSetor *apr_setores_quarentena = NULL;
static uint64_t apr_setor_proximo_id = 1;
static _Atomic uint64_t apr_epoca = 1;
static _Atomic int64_t apr_setores_podados = 0;
static _Atomic int64_t apr_setores_reaproveitados = 0;
static _Atomic bool apr_lenhador_rodando = false;
#define APR_GRACA_EPOCAS 2
static void apr_setor_selo_curto_atualiza(AprSetor *s) {
    snprintf(s->selo_curto, sizeof(s->selo_curto), "%c%02llu",
             s->letra, (unsigned long long)(s->versao % 100));
}
/* Olhar o veio: morto e sem vida mesmo — quarentena, nenhuma
   referência viva, nenhum leitor, selo/versão os esperados e
   graça vencida. Qualquer vida aqui e o lenhador não corta. */
static bool apr_setor_veio_morto(AprSetor *s, uint64_t versao) {
    return atomic_load(&s->estado) == APR_SETOR_QUARENTENA &&
           s->versao == versao &&
           atomic_load(&s->referencias) == 0 &&
           atomic_load(&s->leitores) == 0 &&
           atomic_load(&apr_epoca) - s->quarentena_epoca >=
               APR_GRACA_EPOCAS;
}
static void apr_lenhador_ciclo(void) {
    pthread_mutex_lock(&apr_setores_trava);
    atomic_fetch_add(&apr_epoca, 1);
    AprSetor **elo = &apr_setores_quarentena;
    while (*elo) {
        AprSetor *s = *elo;
        if (atomic_load(&s->referencias) > 0 ||
            atomic_load(&s->leitores) > 0) {
            /* tem vida: volta ao mapa, lenhador não corta */
            *elo = s->quarentena_proximo;
            s->quarentena_proximo = NULL;
            atomic_store(&s->estado, APR_SETOR_VIVO);
            continue;
        }
        if (!apr_setor_veio_morto(s, s->versao)) {
            elo = &s->quarentena_proximo;
            continue;
        }
        /* grito do lenhador: tronco risca e o espaço volta ao
           montador reaproveitar; dados ficam para reuso */
        *elo = s->quarentena_proximo;
        s->quarentena_proximo = NULL;
        atomic_store(&s->estado, APR_SETOR_PODADO);
        s->livre_proximo = apr_setores_livres_classe[s->classe];
        apr_setores_livres_classe[s->classe] = s;
        atomic_fetch_add(&apr_setores_podados, 1);
    }
    pthread_mutex_unlock(&apr_setores_trava);
}
static void *apr_lenhador_fio(void *arg) {
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&apr_setores_trava);
        if (!apr_setores_quarentena)
            pthread_cond_wait(&apr_lenhador_sinal,
                              &apr_setores_trava);
        else {
            struct timespec prazo;
            clock_gettime(CLOCK_REALTIME, &prazo);
            prazo.tv_nsec += 1000 * 1000;
            if (prazo.tv_nsec >= 1000000000L) {
                prazo.tv_sec++; prazo.tv_nsec -= 1000000000L;
            }
            pthread_cond_timedwait(&apr_lenhador_sinal,
                                   &apr_setores_trava, &prazo);
        }
        pthread_mutex_unlock(&apr_setores_trava);
        apr_lenhador_ciclo();
    }
    return NULL;
}
static void apr_lenhador_iniciar(void) {
    if (atomic_load(&apr_lenhador_rodando)) return;
    pthread_mutex_lock(&apr_setores_trava);
    if (!atomic_load(&apr_lenhador_rodando)) {
        atomic_store(&apr_lenhador_rodando, true);
        pthread_t fio;
        pthread_attr_t atributos;
        pthread_attr_init(&atributos);
        pthread_attr_setdetachstate(&atributos,
                                    PTHREAD_CREATE_DETACHED);
        pthread_create(&fio, &atributos, apr_lenhador_fio, NULL);
        pthread_attr_destroy(&atributos);
    }
    pthread_mutex_unlock(&apr_setores_trava);
}
/* Aloca setor: reaproveita podado que caiba (versão sobe, selo
   curto muda) ou nasce novo registrado no mapa do tronco. */
static AprSetor *apr_setor_aloca(size_t tamanho,
                                 const char *significado) {
    if (tamanho == 0) tamanho = 16;
#if APR_PERFIL_RAPIDO
    /* trem-bala: sem setor registrado, sem trava, sem lenhador —
       a fileira nasce direto na arena linear e morre com o
       processo; quem guarda a referência é o bilhete */
    { AprSetor *s = apr_aloca(sizeof(AprSetor));
    s->dados = apr_aloca(tamanho);
    s->id = 0; s->letra = 'T'; s->versao = 0; s->classe = -1;
    s->significado = significado;
    s->capacidade = (tamanho + 15) & ~(size_t)15;
    atomic_init(&s->estado, APR_SETOR_VIVO);
    atomic_init(&s->referencias, 1);
    atomic_init(&s->leitores, 0);
    s->selo_conteudo = 0; s->quarentena_epoca = 0;
    s->proximo = NULL; s->livre_proximo = NULL;
    s->quarentena_proximo = NULL;
    apr_setor_selo_curto_atualiza(s);
    return s; }
#endif
    tamanho = (tamanho + 15) & ~(size_t)15;
    int classe = apr_classe_setor(tamanho);
    /* caminho comum sem trava: primeiro da gaveta local; se a
       gaveta certa está vazia, aceita até duas classes acima
       (setor maior reaproveitado, versão sobe) antes de nascer */
    for (int c = classe; c <= classe + 2 &&
             c < APR_CLASSES_SETOR; c++) {
        AprSetor *s = apr_livres_locais[c];
        if (s && s->capacidade >= tamanho) {
            apr_livres_locais[c] = s->livre_proximo;
            s->livre_proximo = NULL;
            s->versao++;
            s->significado = significado;
            atomic_store(&s->referencias, 1);
            atomic_store(&s->leitores, 0);
            atomic_store(&s->estado, APR_SETOR_VIVO);
            apr_setor_selo_curto_atualiza(s);
            atomic_fetch_add(&apr_setores_reaproveitados, 1);
            return s;
        }
    }
    /* reabastece a gaveta local em lote da global (fronteira com
       o lenhador: trava só aqui, não a cada alocação) */
    pthread_mutex_lock(&apr_setores_trava);
    for (int c = classe; c <= classe + 2 &&
             c < APR_CLASSES_SETOR; c++) {
        int movidos = 0;
        while (apr_setores_livres_classe[c] && movidos < 8) {
            AprSetor *s = apr_setores_livres_classe[c];
            apr_setores_livres_classe[c] = s->livre_proximo;
            s->livre_proximo = apr_livres_locais[c];
            apr_livres_locais[c] = s;
            movidos++;
        }
    }
    pthread_mutex_unlock(&apr_setores_trava);
    for (int c = classe; c <= classe + 2 &&
             c < APR_CLASSES_SETOR; c++) {
        AprSetor *s = apr_livres_locais[c];
        if (s && s->capacidade >= tamanho) {
            apr_livres_locais[c] = s->livre_proximo;
            s->livre_proximo = NULL;
            s->versao++;
            s->significado = significado;
            atomic_store(&s->referencias, 1);
            atomic_store(&s->leitores, 0);
            atomic_store(&s->estado, APR_SETOR_VIVO);
            apr_setor_selo_curto_atualiza(s);
            atomic_fetch_add(&apr_setores_reaproveitados, 1);
            return s;
        }
    }
    AprSetor *s = malloc(sizeof(AprSetor));
    if (!s) { fprintf(stderr, "sem memória\n"); exit(1); }
    s->capacidade = apr_tamanho_classe(classe);
    if (s->capacidade < tamanho) s->capacidade = tamanho;
    s->dados = malloc(s->capacidade);
    if (!s->dados) { fprintf(stderr, "sem memória\n"); exit(1); }
    s->classe = classe;
    s->significado = significado;
    s->versao = 0;
    s->selo_conteudo = 0;
    s->quarentena_epoca = 0;
    s->livre_proximo = NULL;
    s->quarentena_proximo = NULL;
    atomic_init(&s->estado, APR_SETOR_VIVO);
    atomic_init(&s->referencias, 1);
    atomic_init(&s->leitores, 0);
    pthread_mutex_lock(&apr_setores_trava);
    s->id = apr_setor_proximo_id++;
    s->letra = (char)('A' + (int)((s->id - 1) % 26));
    apr_setor_selo_curto_atualiza(s);
    s->proximo = apr_setores_registro;
    apr_setores_registro = s;
    pthread_mutex_unlock(&apr_setores_trava);
    return s;
}
static void apr_setor_reter(AprSetor *s) {
#if APR_PERFIL_RAPIDO
    (void)s; /* trem-bala não poda: nada a reter */
#else
    if (s) atomic_fetch_add(&s->referencias, 1);
#endif
}
/* Soltar a última referência não corta: risca do mapa
   (quarentena) e grita para o lenhador olhar o veio. */
static void apr_setor_soltar(AprSetor *s) {
    if (!s) return;
#if APR_PERFIL_RAPIDO
    return; /* trem-bala: lenhador não nasce, arena morre junta */
#endif
    if (atomic_fetch_sub(&s->referencias, 1) == 1) {
        apr_lenhador_iniciar();
        pthread_mutex_lock(&apr_setores_trava);
        if (atomic_load(&s->estado) == APR_SETOR_VIVO) {
            atomic_store(&s->estado, APR_SETOR_QUARENTENA);
            s->quarentena_epoca = atomic_load(&apr_epoca);
            s->quarentena_proximo = apr_setores_quarentena;
            apr_setores_quarentena = s;
        }
        pthread_cond_signal(&apr_lenhador_sinal);
        pthread_mutex_unlock(&apr_setores_trava);
    }
}
static bool apr_setor_leitor_entra(AprSetor *s) {
    if (!s) return false;
#if APR_PERFIL_RAPIDO
    return true;
#endif
    pthread_mutex_lock(&apr_setores_trava);
    bool vivo = atomic_load(&s->estado) == APR_SETOR_VIVO;
    if (vivo) atomic_fetch_add(&s->leitores, 1);
    pthread_mutex_unlock(&apr_setores_trava);
    return vivo;
}
static void apr_setor_leitor_sai(AprSetor *s) {
    if (!s) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (atomic_fetch_sub(&s->leitores, 1) == 1 &&
        atomic_load(&s->referencias) == 0 &&
        atomic_load(&s->estado) == APR_SETOR_VIVO) {
        /* último leitor saiu de setor sem referência: quarentena */
        pthread_mutex_lock(&apr_setores_trava);
        if (atomic_load(&s->referencias) == 0 &&
            atomic_load(&s->leitores) == 0 &&
            atomic_load(&s->estado) == APR_SETOR_VIVO) {
            atomic_store(&s->estado, APR_SETOR_QUARENTENA);
            s->quarentena_epoca = atomic_load(&apr_epoca);
            s->quarentena_proximo = apr_setores_quarentena;
            apr_setores_quarentena = s;
            pthread_cond_signal(&apr_lenhador_sinal);
        }
        pthread_mutex_unlock(&apr_setores_trava);
    }
}
/* Busca pelo selo no mapa do tronco: selo riscado (quarentena
   ou podado) ou versão velha desvia sem tocar a memória. Quem
   recebe dados entra como leitor e sai com apr_setor_leitor_sai. */
static void *apr_setor_busca(uint64_t id, uint64_t versao,
                             AprSetor **setor_fora) {
    pthread_mutex_lock(&apr_setores_trava);
    for (AprSetor *s = apr_setores_registro; s; s = s->proximo) {
        if (s->id != id) continue;
        if (s->versao != versao ||
            atomic_load(&s->estado) != APR_SETOR_VIVO) {
            pthread_mutex_unlock(&apr_setores_trava);
            return NULL;
        }
        atomic_fetch_add(&s->leitores, 1);
        if (setor_fora) *setor_fora = s;
        void *dados = s->dados;
        pthread_mutex_unlock(&apr_setores_trava);
        return dados;
    }
    pthread_mutex_unlock(&apr_setores_trava);
    return NULL;
}
static int64_t apr_setores_podados_qtd(void) {
    return atomic_load(&apr_setores_podados);
}
static int64_t apr_setores_reaproveitados_qtd(void) {
    return atomic_load(&apr_setores_reaproveitados);
}
static bool apr_setor_esperar_podados(int64_t alvo, int timeout_ms) {
    for (int i = 0; i < timeout_ms; i++) {
        if (apr_setores_podados_qtd() >= alvo) return true;
        struct timespec pausa = {0, 1000 * 1000};
        nanosleep(&pausa, NULL);
    }
    return apr_setores_podados_qtd() >= alvo;
}
__attribute__((cold, noinline))
static void apr_falha_conta(int variante, int linha, const char *detalhe) {
    if (apr_modo_resultado > 0) { apr_erro_conta = variante; return; }
    fprintf(stderr, "erro APR601, linha %d\n  conta fora de "
            "resultado(...) falhou: %s (linha %d)\n", linha, detalhe, linha);
    exit(1);
}
/* Fatia 15B — conta do Intervalo em __int128: quantidade além
   de 64 bits é estouro definido (APR601/Erro Estouro), nunca
   volta silenciosa; -1 marca o estouro para quem aloca parar. */
static int64_t apr_intervalo_quantidade(AprIntervalo v, int linha) {
    __int128 qtd = 0;
    if (v.passo > 0 && v.inicio < v.fim)
        qtd = ((__int128)v.fim - v.inicio + v.passo - 1) / v.passo;
    else if (v.passo < 0 && v.inicio > v.fim)
        qtd = ((__int128)v.inicio - v.fim - (__int128)v.passo - 1) /
              -(__int128)v.passo;
    if (qtd > INT64_MAX) {
        apr_falha_conta(1, linha,
                        "quantidade do intervalo além de 64 bits");
        return -1;
    }
    return (int64_t)qtd;
}
static bool apr_intervalo_vazio(AprIntervalo v) {
    return !((v.passo > 0 && v.inicio < v.fim) ||
             (v.passo < 0 && v.inicio > v.fim));
}
static int64_t apr_intervalo_ultimo(AprIntervalo v) {
    if (v.passo > 0) {
        __int128 teto = (__int128)v.fim - 1;
        return (int64_t)(teto - (teto - v.inicio) % v.passo);
    }
    __int128 piso = (__int128)v.fim + 1;
    return (int64_t)(piso + (v.inicio - piso) % -(__int128)v.passo);
}
static bool apr_intervalo_contem(AprIntervalo v, int64_t valor) {
    if (v.passo > 0)
        return valor >= v.inicio && valor < v.fim &&
               ((__int128)valor - v.inicio) % v.passo == 0;
    if (v.passo < 0)
        return valor <= v.inicio && valor > v.fim &&
               ((__int128)v.inicio - valor) % -(__int128)v.passo == 0;
    return false;
}
/* Selo: impressão digital do conteúdo (FNV-1a 64 com mistura).
   Selo igual com galho diferente é dúvida: compara conteúdo antes
   de reusar resultado conhecido; selo diferente é conteúdo
   diferente, sem abrir o galho. */
#define APR_SELO_BASE UINT64_C(1469598103934665603)
static uint64_t apr_selo_mistura(uint64_t selo, uint64_t valor) {
    selo ^= valor + UINT64_C(0x9e3779b97f4a7c15) + (selo << 6) +
            (selo >> 2);
    selo *= UINT64_C(1099511628211);
    return selo;
}
static uint64_t apr_selo_bytes(uint64_t selo, const char *dados,
                               int64_t tamanho) {
    int64_t i = 0;
    for (; i + 8 <= tamanho; i += 8) {
        uint64_t palavra;
        memcpy(&palavra, dados + i, 8);
        selo = apr_selo_mistura(selo, palavra);
    }
    for (; i < tamanho; i++) {
        selo ^= (unsigned char)dados[i];
        selo *= UINT64_C(1099511628211);
    }
    return apr_selo_mistura(selo, (uint64_t)tamanho);
}
static uint64_t apr_selo_inteiro(int64_t v) {
    return apr_selo_mistura(APR_SELO_BASE, (uint64_t)v);
}
static uint64_t apr_selo_intervalo(AprIntervalo v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.inicio);
    selo = apr_selo_mistura(selo, (uint64_t)v.fim);
    return apr_selo_mistura(selo, (uint64_t)v.passo);
}
static uint64_t apr_selo_logico(bool v) {
    return apr_selo_mistura(APR_SELO_BASE, v ? 1 : 0);
}
static uint64_t apr_selo_unidade(int64_t v) {
    (void)v;
    return apr_selo_mistura(APR_SELO_BASE, 0);
}
static uint64_t apr_selo_decimal(AprDecimal d) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)d.mantissa);
    selo = apr_selo_mistura(selo, (uint64_t)(d.mantissa >> 64));
    selo = apr_selo_mistura(selo, (uint64_t)(int64_t)d.escala);
    return apr_selo_mistura(selo, d.zero_negativo ? 1 : 0);
}
static uint64_t apr_selo_flutuante(double v) {
    /* -0 e 0 são iguais e selam igual; não-número sela canônico
       (igualdade continua IEEE: não-número != não-número) */
    uint64_t bits;
    if (isnan(v)) bits = 0x7ff8000000000000ULL;
    else if (v == 0) bits = 0;
    else memcpy(&bits, &v, sizeof bits);
    return apr_selo_mistura(0xf10a7aULL, bits);
}
static uint64_t apr_texto_selo(AprTexto t);
static uint64_t apr_selo_texto(AprTexto t) { return apr_texto_selo(t); }

/* Decimal escalonado de 128 bits (fatia 5): mantissa __int128 com
   até 38 dígitos significativos e escala livre (negativa inclusive),
   mesma semântica do interpretador: precisão de 38 dígitos com
   arredondamento meio-para-par, como o Decimal do Python com
   prec=38. Operação exata além de 38 dígitos arredonda; nunca volta
   silencioso fora dessa regra. */
static int apr_digitos_u128(unsigned __int128 v, char *buf) {
    char inv[48]; int n = 0;
    if (v == 0) { buf[0] = '0'; buf[1] = 0; return 1; }
    while (v > 0) { inv[n++] = (char)('0' + (int)(v % 10)); v /= 10; }
    for (int i = 0; i < n; i++) buf[i] = inv[n - 1 - i];
    buf[n] = 0;
    return n;
}
static unsigned __int128 apr_u128_de_digitos(const char *d, int n) {
    unsigned __int128 v = 0;
    for (int i = 0; i < n; i++) v = v * 10 + (unsigned)(d[i] - '0');
    return v;
}
/* Constrói Decimal de dígitos (sem sinal) e escala, arredondando
   para 38 dígitos significativos meio-para-par se passar disso. */
static AprDecimal apr_decimal_de_digitos(bool negativo, const char *digitos,
                                         int n, int32_t escala,
                                         bool zero_negativo) {
    while (n > 1 && digitos[0] == '0') { digitos++; n--; }
    if (n == 1 && digitos[0] == '0')
        return (AprDecimal){0, escala, zero_negativo};
    char buf[64];
    if (n > 38) {
        memcpy(buf, digitos, 38);
        bool sobe = false;
        if (digitos[38] > '5') sobe = true;
        else if (digitos[38] == '5') {
            bool resto = false;
            for (int i = 39; i < n; i++) if (digitos[i] != '0') resto = true;
            sobe = resto || ((buf[37] - '0') % 2 == 1);
        }
        escala -= (n - 38);
        n = 38;
        if (sobe) {
            int i = 37;
            while (i >= 0 && buf[i] == '9') { buf[i] = '0'; i--; }
            if (i < 0) { /* 999... -> 1000... com um dígito a menos */
                buf[0] = '1';
                for (int j = 1; j < 38; j++) buf[j] = '0';
                escala -= 1;
            } else buf[i]++;
        }
        digitos = buf;
    }
    unsigned __int128 m = apr_u128_de_digitos(digitos, n);
    return (AprDecimal){negativo ? -(__int128)m : (__int128)m, escala, false};
}
static AprDecimal apr_decimal_de_i128(__int128 mantissa, int32_t escala,
                                      bool zero_negativo) {
    if (mantissa == 0) return (AprDecimal){0, escala, zero_negativo};
    char buf[48];
    int n = apr_digitos_u128(mantissa < 0 ? (unsigned __int128)-mantissa
                                          : (unsigned __int128)mantissa, buf);
    return apr_decimal_de_digitos(mantissa < 0, buf, n, escala, false);
}
static bool apr_decimal_negativo(AprDecimal d) {
    return d.mantissa < 0 || d.zero_negativo;
}
/* magnitude de d como dígitos alinhados à escala alvo (acrescenta
   zeros à direita); devolve buffer alocado e comprimento */
static char *apr_decimal_alinhado(AprDecimal d, int32_t escala, int *n) {
    char buf[48];
    int nd = apr_digitos_u128(d.mantissa < 0
        ? (unsigned __int128)-d.mantissa : (unsigned __int128)d.mantissa, buf);
    int zeros = (int)(escala - d.escala);
    if (d.mantissa == 0) zeros = 0;
    char *saida = apr_aloca((size_t)(nd + zeros) + 1);
    memcpy(saida, buf, (size_t)nd);
    memset(saida + nd, '0', (size_t)zeros);
    saida[nd + zeros] = 0;
    *n = nd + zeros;
    return saida;
}
static int apr_compara_magnitude(const char *a, int na, const char *b, int nb) {
    while (na > 1 && a[0] == '0') { a++; na--; }
    while (nb > 1 && b[0] == '0') { b++; nb--; }
    if (na != nb) return na < nb ? -1 : 1;
    int c = memcmp(a, b, (size_t)na);
    return c < 0 ? -1 : c > 0 ? 1 : 0;
}
static char *apr_soma_magnitude(const char *a, int na, const char *b, int nb,
                                int *n) {
    int maior = na > nb ? na : nb;
    char *r = apr_aloca((size_t)maior + 2);
    int i = na - 1, j = nb - 1, k = maior, vai = 0;
    while (i >= 0 || j >= 0 || vai) {
        int s = vai + (i >= 0 ? a[i--] - '0' : 0) + (j >= 0 ? b[j--] - '0' : 0);
        r[k--] = (char)('0' + s % 10);
        vai = s / 10;
    }
    *n = maior + 1 - (k + 1);
    memmove(r, r + k + 1, (size_t)*n + 1);
    return r;
}
/* exige a >= b */
static char *apr_sub_magnitude(const char *a, int na, const char *b, int nb,
                               int *n) {
    char *r = apr_aloca((size_t)na + 1);
    int i = na - 1, j = nb - 1, empresta = 0;
    for (int k = na - 1; k >= 0; k--) {
        int s = (a[i--] - '0') - empresta - (j >= 0 ? b[j--] - '0' : 0);
        if (s < 0) { s += 10; empresta = 1; } else empresta = 0;
        r[k] = (char)('0' + s);
    }
    r[na] = 0;
    *n = na;
    return r;
}
static AprDecimal apr_soma_d(AprDecimal a, AprDecimal b, int linha) {
    (void)linha;
    int32_t escala = a.escala > b.escala ? a.escala : b.escala;
    int na, nb;
    char *da = apr_decimal_alinhado(a, escala, &na);
    char *db = apr_decimal_alinhado(b, escala, &nb);
    bool nega = apr_decimal_negativo(a), negb = apr_decimal_negativo(b);
    AprDecimal r;
    if (nega == negb) {
        int n; char *s = apr_soma_magnitude(da, na, db, nb, &n);
        bool zn = nega && a.mantissa == 0 && b.mantissa == 0;
        r = apr_decimal_de_digitos(nega, s, n, escala, zn);
        apr_libera(s);
    } else {
        int cmp = apr_compara_magnitude(da, na, db, nb);
        if (cmp == 0) {
            r = (AprDecimal){0, escala, false};
        } else if (cmp > 0) {
            int n; char *s = apr_sub_magnitude(da, na, db, nb, &n);
            r = apr_decimal_de_digitos(nega, s, n, escala, false);
            apr_libera(s);
        } else {
            int n; char *s = apr_sub_magnitude(db, nb, da, na, &n);
            r = apr_decimal_de_digitos(negb, s, n, escala, false);
            apr_libera(s);
        }
    }
    apr_libera(da); apr_libera(db);
    return r;
}
static AprDecimal apr_sub_d(AprDecimal a, AprDecimal b, int linha) {
    b.mantissa = -b.mantissa;
    if (b.mantissa == 0) b.zero_negativo = !b.zero_negativo;
    return apr_soma_d(a, b, linha);
}
static AprDecimal apr_mul_d(AprDecimal a, AprDecimal b, int linha) {
    (void)linha;
    bool negativo = apr_decimal_negativo(a) != apr_decimal_negativo(b);
    int32_t escala = a.escala + b.escala;
    if (a.mantissa == 0 || b.mantissa == 0)
        return (AprDecimal){0, escala, negativo};
    char da[48], db[48];
    int na = apr_digitos_u128(a.mantissa < 0 ? (unsigned __int128)-a.mantissa
                              : (unsigned __int128)a.mantissa, da);
    int nb = apr_digitos_u128(b.mantissa < 0 ? (unsigned __int128)-b.mantissa
                              : (unsigned __int128)b.mantissa, db);
    int parcial[96] = {0};
    for (int i = 0; i < na; i++)
        for (int j = 0; j < nb; j++)
            parcial[i + j + 1] += (da[i] - '0') * (db[j] - '0');
    for (int k = na + nb - 1; k > 0; k--) {
        parcial[k - 1] += parcial[k] / 10;
        parcial[k] %= 10;
    }
    char digitos[96];
    int n = 0;
    for (int k = 0; k < na + nb; k++)
        if (n || parcial[k]) digitos[n++] = (char)('0' + parcial[k]);
    return apr_decimal_de_digitos(negativo, digitos, n, escala, false);
}
static AprDecimal apr_div_d(AprDecimal a, AprDecimal b, int linha) {
    if (b.mantissa == 0) {
        apr_falha_conta(2, linha, "divisão por zero em '/'");
        return (AprDecimal){0, 0, false};
    }
    bool negativo = apr_decimal_negativo(a) != apr_decimal_negativo(b);
    int32_t preferida = a.escala - b.escala;
    if (a.mantissa == 0) return (AprDecimal){0, preferida, negativo};
    char da[48], db[48];
    int na = apr_digitos_u128(a.mantissa < 0 ? (unsigned __int128)-a.mantissa
                              : (unsigned __int128)a.mantissa, da);
    int nb = apr_digitos_u128(b.mantissa < 0 ? (unsigned __int128)-b.mantissa
                              : (unsigned __int128)b.mantissa, db);
    /* divisão longa sobre as magnitudes: gera dígitos do quociente
       de ma/mb; valor = quociente x 10^(escala_b - escala_a) */
    char quociente[128];
    int nq = 0;
    int32_t escala = 0; /* escala do quociente gerado até aqui */
    char *resto = apr_aloca((size_t)na + 64);
    memcpy(resto, da, (size_t)na + 1);
    int nr = na;
    /* parte inteira, dígito a dígito */
    {
        char *atual = apr_aloca((size_t)na + 2);
        int natual = 0;
        for (int i = 0; i < na; i++) {
            atual[natual++] = da[i]; atual[natual] = 0;
            int digito = 0;
            while (apr_compara_magnitude(atual, natual, db, nb) >= 0) {
                int n; char *s = apr_sub_magnitude(atual, natual, db, nb, &n);
                memcpy(atual, s, (size_t)n + 1); natual = n; apr_libera(s);
                digito++;
            }
            if (nq || digito) quociente[nq++] = (char)('0' + digito);
        }
        memcpy(resto, atual, (size_t)natual + 1); nr = natual;
        apr_libera(atual);
    }
    /* fração até fechar exato ou passar de 39 dígitos significativos */
    while (apr_compara_magnitude(resto, nr, "0", 1) != 0 && nq < 80) {
        resto[nr++] = '0'; resto[nr] = 0;
        escala++;
        int digito = 0;
        while (apr_compara_magnitude(resto, nr, db, nb) >= 0) {
            int n; char *s = apr_sub_magnitude(resto, nr, db, nb, &n);
            memcpy(resto, s, (size_t)n + 1); nr = n; apr_libera(s);
            digito++;
        }
        if (nq || digito) quociente[nq++] = (char)('0' + digito);
        else escala = escala; /* zero à esquerda da fração: escala já conta */
        if (nq >= 40) break;
    }
    apr_libera(resto);
    quociente[nq] = 0;
    escala += preferida;
    AprDecimal r = apr_decimal_de_digitos(negativo, quociente, nq, escala,
                                          false);
    /* exato com escala menor que a preferida ganha zeros à direita,
       como 1_00 / 2 = 0,50; nunca passa de 38 dígitos */
    if (r.escala < preferida && r.mantissa != 0) {
        char buf[48];
        int nd = apr_digitos_u128(r.mantissa < 0
            ? (unsigned __int128)-r.mantissa : (unsigned __int128)r.mantissa,
            buf);
        int faltam = (int)(preferida - r.escala);
        if (nd + faltam <= 38) {
            memset(buf + nd, '0', (size_t)faltam);
            r = apr_decimal_de_digitos(r.mantissa < 0, buf, nd + faltam,
                                       preferida, false);
        }
    }
    return r;
}
static AprDecimal apr_mod_d(AprDecimal a, AprDecimal b, int linha) {
    if (b.mantissa == 0) {
        apr_falha_conta(2, linha, "divisão por zero em '%'");
        return (AprDecimal){0, 0, false};
    }
    int32_t escala = a.escala > b.escala ? a.escala : b.escala;
    int na, nb;
    char *da = apr_decimal_alinhado(a, escala, &na);
    char *db = apr_decimal_alinhado(b, escala, &nb);
    /* quociente inteiro com mais de 38 dígitos é impossível na
       precisão da especificação, como no interpretador */
    int digitos_quociente = na - nb + 1;
    if (digitos_quociente > 38 &&
        apr_compara_magnitude(da, na, db, nb) >= 0) {
        apr_libera(da); apr_libera(db);
        apr_falha_conta(1, linha, "conta Decimal estourou");
        return (AprDecimal){0, 0, false};
    }
    char *resto = da; int nr = na;
    while (apr_compara_magnitude(resto, nr, db, nb) >= 0) {
        /* subtrai db deslocado para alinhar à esquerda do resto */
        int desloca = nr - nb;
        char *subtraendo = apr_aloca((size_t)nr + 1);
        memcpy(subtraendo, db, (size_t)nb);
        memset(subtraendo + nb, '0', (size_t)desloca);
        subtraendo[nr] = 0;
        if (apr_compara_magnitude(resto, nr, subtraendo, nr) < 0) {
            desloca--;
            subtraendo[nr - 1] = 0;
            if (desloca < 0) { apr_libera(subtraendo); break; }
        }
        int n; char *s = apr_sub_magnitude(resto, nr, subtraendo,
                                           nr - (desloca < nr - nb ? 1 : 0), &n);
        apr_libera(subtraendo);
        if (resto != da) apr_libera(resto);
        resto = s; nr = n;
        while (nr > 1 && resto[0] == '0') { memmove(resto, resto + 1, (size_t)nr); nr--; }
    }
    AprDecimal r = apr_decimal_de_digitos(apr_decimal_negativo(a), resto, nr,
                                          escala, apr_decimal_negativo(a));
    if (resto != da) apr_libera(resto);
    apr_libera(da); apr_libera(db);
    return r;
}
static AprDecimal apr_neg_d(AprDecimal a) {
    a.mantissa = -a.mantissa;
    if (a.mantissa == 0) a.zero_negativo = !a.zero_negativo;
    return a;
}
static int apr_compara_d(AprDecimal a, AprDecimal b) {
    int sa = a.mantissa > 0 ? 1 : a.mantissa < 0 ? -1 : 0;
    int sb = b.mantissa > 0 ? 1 : b.mantissa < 0 ? -1 : 0;
    if (sa != sb) return sa < sb ? -1 : 1;
    if (sa == 0) return 0;
    int32_t escala = a.escala > b.escala ? a.escala : b.escala;
    int na, nb;
    char *da = apr_decimal_alinhado(a, escala, &na);
    char *db = apr_decimal_alinhado(b, escala, &nb);
    int cmp = apr_compara_magnitude(da, na, db, nb);
    apr_libera(da); apr_libera(db);
    return sa > 0 ? cmp : -cmp;
}
static AprTexto apr_decimal_para_texto(AprDecimal d) {
    char digitos[48];
    int nd = apr_digitos_u128(d.mantissa < 0
        ? (unsigned __int128)-d.mantissa : (unsigned __int128)d.mantissa,
        digitos);
    const char *sinal = apr_decimal_negativo(d) ? "-" : "";
    int32_t escala = d.escala;
    if (d.mantissa == 0 && escala < 0) escala = 0;
    size_t tamanho = (size_t)nd + (size_t)(escala > nd ? escala : 0) +
                     (size_t)(escala < 0 ? -escala : 0) + 4;
    char *buf = apr_aloca_versao(tamanho);
    if (escala <= 0) {
        char *p = buf;
        p += sprintf(p, "%s%s", sinal, digitos);
        for (int32_t i = 0; i < -escala; i++) *p++ = '0';
        *p = 0;
    } else if (nd > escala) {
        sprintf(buf, "%s%.*s,%s", sinal, nd - (int)escala, digitos,
                digitos + nd - escala);
    } else {
        char *p = buf;
        p += sprintf(p, "%s0,", sinal);
        for (int32_t i = 0; i < escala - nd; i++) *p++ = '0';
        sprintf(p, "%s", digitos);
    }
    return (AprTexto){buf, (int64_t)strlen(buf), NULL, {0, 0}, true, apr_contador_novo()};
}

/* Texto arborizado (fatia 8): tronco-DNA com galhos selados de
   até APR_GALHO_TEXTO bytes. Concatenar copia só o índice de
   galhos e o galho da ponta (fileira do montador); galhos selados
   são compartilhados com a versão velha, intacta. */
static int64_t apr_texto_pontos_bytes(const char *dados, int64_t tamanho) {
    int64_t n = 0;
    for (int64_t i = 0; i < tamanho; i++)
        if (((unsigned char)dados[i] & 0xC0) != 0x80) n++;
    return n;
}
static uint64_t apr_texto_selo(AprTexto t) {
    if (t.tronco) return t.tronco->selo;
    return apr_selo_bytes(APR_SELO_BASE, t.dados, t.tamanho);
}
static int64_t apr_texto_pontos(AprTexto t) {
    if (t.tronco) return t.tronco->pontos;
    return apr_texto_pontos_bytes(t.dados, t.tamanho);
}
/* Fatia 13 — contagem por versão/galho de Texto: copiar
   referência soma; soltar a última manda os setores para a
   quarentena do lenhador e devolve os metadados. Texto plano
   literal/fatia não tem contador: reter/soltar não fazem nada,
   salvo dado liberável próprio (para_texto, aparar). */
static AprGalhoTexto *apr_galho_texto_reter(AprGalhoTexto *g) {
#if !APR_PERFIL_RAPIDO
    if (g && g->referencias) (*g->referencias)++;
#else
    (void)g;
#endif
    return g;
}
static void apr_galho_texto_soltar(void *p) {
    AprGalhoTexto *g = p;
    if (!g) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (g->referencias && --(*g->referencias) > 0) return;
    apr_setor_soltar(g->setor);
    apr_libera_versao(g); /* contador mora no fim da alocação */
}
static AprTexto apr_texto_reter(AprTexto t) {
#if !APR_PERFIL_RAPIDO
    if (t.tronco && t.tronco->referencias)
        (*t.tronco->referencias)++;
    else if (!t.tronco && t.referencias)
        (*t.referencias)++;
#endif
    return t;
}
static AprBlocoTexto *apr_bloco_texto_reter(AprBlocoTexto *b) {
#if !APR_PERFIL_RAPIDO
    if (b && b->referencias) (*b->referencias)++;
#else
    (void)b;
#endif
    return b;
}
static void apr_bloco_texto_soltar(AprBlocoTexto *b) {
    if (!b) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (b->referencias && --(*b->referencias) > 0) return;
    for (int64_t i = 0; i < b->qtd; i++)
        apr_galho_texto_soltar(b->galhos[i]);
    apr_libera_versao(b);
}
static AprBlocoTexto *apr_bloco_texto_novo(void) {
    AprBlocoTexto *b = apr_aloca_versao(
        sizeof(AprBlocoTexto) + sizeof(int64_t));
    b->referencias = apr_contador_em_fim(b, sizeof(AprBlocoTexto));
    b->qtd = 0;
    return b;
}
static inline AprGalhoTexto *apr_tronco_galho(AprTroncoTexto *t,
                                              int64_t i) {
    return t->galhos[i >> 4]->galhos[i & 15];
}
static void apr_texto_soltar(AprTexto t) {
#if APR_PERFIL_RAPIDO
    (void)t; return;
#endif
    if (!t.tronco) {
        if (t.referencias && --(*t.referencias) > 0) return;
        if (t.dados_liberavel) apr_libera_versao((void *)t.dados);
        apr_libera_versao(t.referencias);
        return;
    }
    AprTroncoTexto *tronco = t.tronco;
    if (tronco->referencias && --(*tronco->referencias) > 0)
        return;
    for (int64_t i = 0; i < APR_BLOCOS_QTD(tronco->galhos_qtd); i++)
        apr_bloco_texto_soltar(tronco->galhos[i]);
    if (tronco->receita) {
        apr_texto_soltar(tronco->receita->anterior);
        apr_texto_soltar(tronco->receita->acrescentado);
        apr_libera_versao(tronco->receita);
    }
    if (tronco->plano_liberavel) apr_libera_versao(tronco->plano);
    apr_libera_versao(tronco->galhos);
    apr_libera_versao(tronco->referencias);
    apr_libera_versao(tronco);
}
/* Forma plana (contígua) do texto; no arborizado, materializa uma
   vez e guarda no tronco como cache — semântica não muda. */
static inline __attribute__((always_inline)) AprTexto apr_texto_plano(AprTexto t) {
    if (!t.tronco) return t;
    AprTroncoTexto *tronco = t.tronco;
    if (!tronco->plano) {
        char *p = apr_aloca_versao((size_t)tronco->tamanho + 1);
        int64_t pos = 0;
        for (int64_t i = 0; i < tronco->galhos_qtd; i++) {
            AprGalhoTexto *g = apr_tronco_galho(tronco, i);
            if (i + APR_DISTANCIA_LINHA < tronco->galhos_qtd)
                apr_busca_antecipada(
                    apr_tronco_galho(tronco,
                                     i + APR_DISTANCIA_LINHA)->dados);
            memcpy(p + pos, g->dados, (size_t)g->tamanho);
            pos += g->tamanho;
        }
        p[tronco->tamanho] = 0;
        tronco->plano = p;
        tronco->plano_liberavel = true;
    }
    return (AprTexto){tronco->plano, tronco->tamanho, NULL};
}
/* ---- conta de verdade (fatia 15A): Flutuante é double IEEE 754
   binary64 nos dois motores. Domínio inválido devolve não-número
   ou infinito direto (seção 6.3/7.3), sem exceção; conversão para
   Inteiro/Decimal é que devolve Resultado. Função transcendente
   vem da libm do C aqui e da libm via Python no interpretador: o
   último bit pode mudar entre motores, e a conformidade compara
   com tolerância (1e-12 relativo), exato onde a matemática é
   exata. Constante nomeada evita aproximação digitada à mão
   desalinhando ângulo e anel; valores são os doubles mais
   próximos (tau é exatamente 2*pi). */
#define APR_PI 3.14159265358979311600
#define APR_TAU 6.28318530717958623200
#define APR_E 2.71828182845904523536
#define APR_PROPORCAO_AUREA 1.61803398874989484820
static double apr_flutuante_sinal(double x) {
    if (isnan(x)) return NAN;
    if (x == 0) return x;
    return copysign(1.0, x);
}
static double apr_flutuante_minimo(double a, double b) {
    /* não-número propaga: fmin esconderia o domínio inválido */
    if (isnan(a) || isnan(b)) return NAN;
    if (a == b) {
        if (a == 0 && (signbit(a) || signbit(b))) return -0.0;
        return a;
    }
    return a < b ? a : b;
}
static double apr_flutuante_maximo(double a, double b) {
    if (isnan(a) || isnan(b)) return NAN;
    if (a == b) {
        if (a == 0 && (!signbit(a) || !signbit(b))) return 0.0;
        return a;
    }
    return a > b ? a : b;
}
static double apr_flutuante_limitar(double x, double minimo,
                                    double maximo) {
    if (isnan(x) || isnan(minimo) || isnan(maximo) ||
        minimo > maximo)
        return NAN;
    return apr_flutuante_minimo(apr_flutuante_maximo(x, minimo),
                                maximo);
}
static double apr_flutuante_modulo_euclidiano(double x, double y) {
    if (y == 0 || isnan(x) || isnan(y) || isinf(x)) return NAN;
    double resto = fmod(x, y);
    if (resto < 0) {
        resto += fabs(y);
        if (resto >= fabs(y)) resto = nextafter(fabs(y), 0.0);
    }
    return resto == 0 ? 0.0 : resto;
}
static double apr_flutuante_interpolar(double a, double b,
                                       double parte) {
    return a + (b - a) * parte;
}
static double apr_flutuante_passo_suave(double borda0, double borda1,
                                        double x) {
    if (isnan(borda0) || isnan(borda1) || isnan(x)) return NAN;
    if (borda0 == borda1) {
        if (x < borda0) return 0.0;
        if (x > borda1) return 1.0;
        return 0.5;
    }
    double parte = apr_flutuante_limitar(
        (x - borda0) / (borda1 - borda0), 0.0, 1.0);
    return parte * parte * (3.0 - 2.0 * parte);
}
static double apr_flutuante_suavizar(double valor) {
    if (isnan(valor)) return NAN;
    double parte = valor < 0.0 ? 0.0 : valor > 1.0 ? 1.0 : valor;
    return parte * parte * (3.0 - 2.0 * parte);
}
static double apr_flutuante_suavizar_entrada(double valor) {
    if (isnan(valor)) return NAN;
    double parte = valor < 0.0 ? 0.0 : valor > 1.0 ? 1.0 : valor;
    return parte * parte * parte;
}
static double apr_flutuante_suavizar_saida(double valor) {
    if (isnan(valor)) return NAN;
    double parte = valor < 0.0 ? 0.0 : valor > 1.0 ? 1.0 : valor;
    double resto = 1.0 - parte;
    return 1.0 - resto * resto * resto;
}
static double apr_flutuante_suavizar_entrada_saida(double valor) {
    if (isnan(valor)) return NAN;
    double parte = valor < 0.0 ? 0.0 : valor > 1.0 ? 1.0 : valor;
    if (parte < 0.5) return 4.0 * parte * parte * parte;
    double resto = -2.0 * parte + 2.0;
    return 1.0 - resto * resto * resto / 2.0;
}
/* Ordem total de ordenar: -infinito < finito < infinito <
   não-número; -0 e 0 empatam (ordenação estável mantém a
   entrada). Comparação comum continua IEEE, sem esta ordem. */
static int apr_flutuante_compara_total(double a, double b) {
    bool na = isnan(a), nb = isnan(b);
    if (na || nb) return na == nb ? 0 : na ? 1 : -1;
    if (a < b) return -1;
    if (a > b) return 1;
    return 0;
}
/* Texto de Flutuante: representação decimal mais curta que volta
   ao mesmo double, na mesma forma do interpretador (ponto
   decimal, inf/-inf/nan, científica com expoente de dois dígitos
   fora de [1e-4, 1e16)). A busca de precisão usa %e corretamente
   arredondado e confere a volta com strtod. */
static AprTexto apr_flutuante_para_texto(double v) {
    char buf[80];
    if (isnan(v)) {
        strcpy(buf, "nan");
    } else if (isinf(v)) {
        strcpy(buf, v > 0 ? "inf" : "-inf");
    } else if (v == 0) {
        strcpy(buf, signbit(v) ? "-0.0" : "0.0");
    } else {
        char cientifico[64];
        int digitos_qtd = 17;
        for (int precisao = 1; precisao <= 17; precisao++) {
            snprintf(cientifico, sizeof cientifico, "%.*e",
                     precisao - 1, v);
            if (strtod(cientifico, NULL) == v) {
                digitos_qtd = precisao;
                break;
            }
        }
        if (digitos_qtd == 17)
            snprintf(cientifico, sizeof cientifico, "%.16e", v);
        /* cientifico: [-]d[.ddd]e±XX */
        const char *p = cientifico;
        bool negativo = *p == '-';
        if (negativo) p++;
        char digitos[20];
        int n = 0;
        digitos[n++] = *p++;
        if (*p == '.') {
            p++;
            while (*p && *p != 'e') digitos[n++] = *p++;
        }
        digitos[n] = 0;
        int expoente = atoi(p + 1);
        char *saida = buf;
        if (negativo) *saida++ = '-';
        if (expoente < -4 || expoente >= 16) {
            *saida++ = digitos[0];
            if (n > 1) {
                *saida++ = '.';
                memcpy(saida, digitos + 1, (size_t)(n - 1));
                saida += n - 1;
            }
            *saida++ = 'e';
            *saida++ = expoente < 0 ? '-' : '+';
            int e = expoente < 0 ? -expoente : expoente;
            if (e < 10) *saida++ = '0';
            saida += sprintf(saida, "%d", e);
        } else if (expoente >= 0) {
            int inteiros = expoente + 1;
            for (int i = 0; i < inteiros; i++)
                *saida++ = i < n ? digitos[i] : '0';
            *saida++ = '.';
            if (n > inteiros) {
                memcpy(saida, digitos + inteiros,
                       (size_t)(n - inteiros));
                saida += n - inteiros;
            } else {
                *saida++ = '0';
            }
        } else {
            *saida++ = '0';
            *saida++ = '.';
            for (int i = 0; i < -expoente - 1; i++) *saida++ = '0';
            memcpy(saida, digitos, (size_t)n);
            saida += n;
        }
        *saida = 0;
    }
    size_t tamanho = strlen(buf);
    char *dados = apr_aloca_versao(tamanho + 1);
    memcpy(dados, buf, tamanho + 1);
    return (AprTexto){dados, (int64_t)tamanho, NULL, {0, 0},
                      true, apr_contador_novo()};
}
/* Decimal -> Flutuante: double mais próximo do decimal exato, pelo
   texto decimal exato e strtod corretamente arredondado; magnitude
   extrema vira infinito com sinal, como no interpretador. */
static double apr_decimal_para_flutuante(AprDecimal d) {
    AprTexto texto = apr_decimal_para_texto(d);
    char *copia = apr_aloca_versao((size_t)texto.tamanho + 1);
    for (int64_t i = 0; i < texto.tamanho; i++)
        copia[i] = texto.dados[i] == ',' ? '.' : texto.dados[i];
    copia[texto.tamanho] = 0;
    double v = strtod(copia, NULL);
    apr_libera_versao(copia);
    apr_texto_soltar(texto);
    return v;
}
typedef struct { int estado; int64_t inteiro; } AprFlutuanteInteiro;
/* estado: 0 certo, 1 NãoÉInteiro (não-número), 2 Estouro */
static AprFlutuanteInteiro apr_flutuante_para_inteiro(double v) {
    if (isnan(v)) return (AprFlutuanteInteiro){1, 0};
    double truncado = trunc(v);
    if (!(truncado >= -9223372036854775808.0 &&
          truncado < 9223372036854775808.0))
        return (AprFlutuanteInteiro){2, 0};
    return (AprFlutuanteInteiro){0, (int64_t)truncado};
}
typedef struct { bool certo; AprDecimal decimal; }
    AprFlutuanteDecimal;
/* Flutuante -> Decimal pela representação decimal mais curta que
   volta ao mesmo flutuante (a de para_texto); não finito é Erro. */
static AprFlutuanteDecimal apr_flutuante_para_decimal(double v) {
    if (!isfinite(v))
        return (AprFlutuanteDecimal){false, (AprDecimal){0, 0, false}};
    AprTexto texto = apr_flutuante_para_texto(v);
    const char *p = texto.dados;
    bool negativo = *p == '-';
    if (negativo) p++;
    char digitos[40];
    int n = 0;
    int64_t escala = 0;
    bool depois_do_ponto = false;
    for (; *p && *p != 'e'; p++) {
        if (*p == '.') { depois_do_ponto = true; continue; }
        digitos[n++] = *p;
        if (depois_do_ponto) escala++;
    }
    int64_t expoente = *p == 'e' ? atoll(p + 1) : 0;
    escala -= expoente;
    AprDecimal decimal = apr_decimal_de_digitos(
        negativo, digitos, n, (int32_t)escala, negativo);
    apr_texto_soltar(texto);
    return (AprFlutuanteDecimal){true, decimal};
}
static void apr_galho_texto_selar(AprGalhoTexto *g);
static AprGalhoTexto *apr_galho_texto_novo(const char *dados,
                                           int64_t tamanho) {
    AprGalhoTexto *g = apr_aloca_versao(
        sizeof(AprGalhoTexto) + sizeof(int64_t));
    g->referencias = apr_contador_em_fim(g, sizeof(AprGalhoTexto));
    g->setor = apr_setor_aloca(APR_SETOR_TEXTO, "texto");
    g->dados = g->setor->dados;
    memcpy(g->dados, dados, (size_t)tamanho);
    g->tamanho = tamanho;
    apr_galho_texto_selar(g);
    g->setor->selo_conteudo = g->selo;
    return g;
}
/* Fatia de setor adotada: galho aponta para dentro do setor do
   montador, sem copiar os bytes; o setor é a quadra, o galho é
   a estação dentro dela. */
static AprGalhoTexto *apr_galho_texto_fatia(char *dados,
                                            int64_t tamanho,
                                            AprSetor *setor) {
    AprGalhoTexto *g = apr_aloca_versao(
        sizeof(AprGalhoTexto) + sizeof(int64_t));
    g->referencias = apr_contador_em_fim(g, sizeof(AprGalhoTexto));
    apr_setor_reter(setor);
    g->dados = dados;
    g->setor = setor;
    g->tamanho = tamanho;
    apr_galho_texto_selar(g);
    return g;
}
/* Selar numa passada só: selo e pontos juntos (fatia 14);
   ponto é byte que não é continuação UTF-8, contado por SWAR. */
static void apr_galho_texto_selar(AprGalhoTexto *g) {
    uint64_t selo = APR_SELO_BASE;
    int64_t pontos = 0;
    int64_t i = 0;
    for (; i + 8 <= g->tamanho; i += 8) {
        uint64_t palavra;
        memcpy(&palavra, g->dados + i, 8);
        selo = apr_selo_mistura(selo, palavra);
        uint64_t cont = (palavra & UINT64_C(0xC0C0C0C0C0C0C0C0)) ^
                        UINT64_C(0x8080808080808080);
        cont &= UINT64_C(0xC0C0C0C0C0C0C0C0);
        pontos += __builtin_popcountll(
            (cont | (cont >> 1)) & UINT64_C(0x4040404040404040));
    }
    for (; i < g->tamanho; i++) {
        unsigned char c = (unsigned char)g->dados[i];
        selo ^= c;
        selo *= UINT64_C(1099511628211);
        if ((c & 0xC0) != 0x80) pontos++;
    }
    g->selo = apr_selo_mistura(selo, (uint64_t)g->tamanho);
    g->pontos = pontos;
    g->selado = true;
}
/* Ponta copiada para crescer: nasce sem selar; sela uma vez no
   fim da concatenação, pontos somados só do trecho acrescentado. */
static AprGalhoTexto *apr_galho_texto_copia_sem_selo(
        AprGalhoTexto *velha) {
    AprGalhoTexto *g = apr_aloca_versao(
        sizeof(AprGalhoTexto) + sizeof(int64_t));
    g->referencias = apr_contador_em_fim(g, sizeof(AprGalhoTexto));
    g->setor = apr_setor_aloca(APR_SETOR_TEXTO, "texto");
    g->dados = g->setor->dados;
    memcpy(g->dados, velha->dados, (size_t)velha->tamanho);
    g->tamanho = velha->tamanho;
    g->pontos = velha->pontos;
    g->selo = 0;
    g->selado = false;
    return g;
}
static void apr_galho_texto_selar_selo(AprGalhoTexto *g) {
    g->selo = apr_selo_bytes(APR_SELO_BASE, g->dados, g->tamanho);
    g->selado = true;
    g->setor->selo_conteudo = g->selo;
}
/* Tronco a partir do índice de blocos pronto (posse transferida):
   tamanho/pontos/selo lidos dos galhos, sem alocar vetor auxiliar. */
static AprTexto apr_texto_de_blocos(AprBlocoTexto **blocos,
                                    int64_t galhos_qtd,
                                    AprReceitaTexto *receita) {
    AprTroncoTexto *tronco = apr_aloca_versao(sizeof(AprTroncoTexto));
    tronco->referencias = apr_contador_novo();
    tronco->plano_liberavel = false;
    tronco->galhos = blocos;
    tronco->galhos_qtd = galhos_qtd;
    tronco->tamanho = 0;
    tronco->pontos = 0;
    tronco->selo = APR_SELO_BASE;
    for (int64_t i = 0; i < galhos_qtd; i++) {
        AprGalhoTexto *g = blocos[i >> 4]->galhos[i & 15];
        tronco->tamanho += g->tamanho;
        tronco->pontos += g->pontos;
        tronco->selo = apr_selo_mistura(tronco->selo, g->selo);
    }
    tronco->selo = apr_selo_mistura(tronco->selo,
                                    (uint64_t)tronco->tamanho);
    tronco->receita = receita;
    tronco->plano = NULL;
    return (AprTexto){NULL, tronco->tamanho, tronco};
}
/* Fileira plana de galhos vira índice de blocos; posse dos galhos
   transfere para os blocos (quem chamou já reteve o herdado). */
static AprTexto apr_texto_de_galhos(AprGalhoTexto **galhos,
                                    int64_t galhos_qtd,
                                    AprReceitaTexto *receita) {
    int64_t blocos_qtd = APR_BLOCOS_QTD(galhos_qtd);
    AprBlocoTexto **blocos = apr_aloca_versao(
        sizeof(AprBlocoTexto *) * (size_t)(blocos_qtd ? blocos_qtd : 1));
    for (int64_t b = 0; b < blocos_qtd; b++) {
        AprBlocoTexto *bloco = apr_bloco_texto_novo();
        int64_t inicio = b * APR_GALHOS_POR_BLOCO;
        bloco->qtd = galhos_qtd - inicio > APR_GALHOS_POR_BLOCO
            ? APR_GALHOS_POR_BLOCO : galhos_qtd - inicio;
        memcpy(bloco->galhos, galhos + inicio,
               sizeof(AprGalhoTexto *) * (size_t)bloco->qtd);
        blocos[b] = bloco;
    }
    apr_libera_versao(galhos);
    return apr_texto_de_blocos(blocos, galhos_qtd, receita);
}
/* Índice filho: copia só o índice de blocos e retém os blocos;
   o bloco da diferença é copiado por quem muda (pai+diferença). */
static AprBlocoTexto **apr_texto_copiar_indice(
        AprTroncoTexto *tronco, int64_t blocos_qtd) {
    AprBlocoTexto **blocos = apr_aloca_versao(
        sizeof(AprBlocoTexto *) * (size_t)(blocos_qtd ? blocos_qtd : 1));
    int64_t herdados = APR_BLOCOS_QTD(tronco->galhos_qtd);
    for (int64_t i = herdados; i < blocos_qtd; i++) blocos[i] = NULL;
    for (int64_t i = 0; i < herdados && i < blocos_qtd; i++)
        blocos[i] = apr_bloco_texto_reter(tronco->galhos[i]);
    return blocos;
}
static AprBlocoTexto *apr_bloco_texto_copia(AprBlocoTexto *velho,
                                            int64_t exceto) {
    AprBlocoTexto *bloco = apr_bloco_texto_novo();
    bloco->qtd = velho->qtd;
    for (int64_t i = 0; i < velho->qtd; i++) {
        bloco->galhos[i] = velho->galhos[i];
        if (i != exceto) apr_galho_texto_reter(bloco->galhos[i]);
    }
    return bloco;
}
static AprTexto apr_concatena(AprTexto a, AprTexto b) {
    if (a.tamanho == 0) return apr_texto_reter(b);
    if (b.tamanho == 0) return apr_texto_reter(a);
#if APR_PERFIL_RAPIDO
    /* trem-bala: fileira plana nova, bilhete novo; versão velha
       intacta porque ninguém escreve na fileira publicada */
    { AprTexto pa = apr_texto_plano(a), pb = apr_texto_plano(b);
    char *dados = apr_aloca((size_t)(a.tamanho + b.tamanho) + 1);
    memcpy(dados, pa.dados, (size_t)a.tamanho);
    memcpy(dados + a.tamanho, pb.dados, (size_t)b.tamanho);
    dados[a.tamanho + b.tamanho] = 0;
    return (AprTexto){dados, a.tamanho + b.tamanho, NULL,
                      apr_bilhete_novo()}; }
#endif
    AprReceitaTexto *receita =
        apr_aloca_versao(sizeof(AprReceitaTexto));
    receita->anterior = apr_texto_reter(a);
    receita->acrescentado = apr_texto_reter(b);
    if (!a.tronco) {
        /* a plano vira galhos novos; b entra compartilhado */
        int64_t a_galhos = (a.tamanho + APR_GALHO_TEXTO - 1) /
                           APR_GALHO_TEXTO;
        int64_t b_galhos = b.tronco ? b.tronco->galhos_qtd
            : (b.tamanho + APR_GALHO_TEXTO - 1) / APR_GALHO_TEXTO;
        AprGalhoTexto **galhos = apr_aloca_versao(
            sizeof(AprGalhoTexto *) *
            (size_t)(a_galhos + b_galhos + 1));
        int64_t n = 0;
        for (int64_t pos = 0; pos < a.tamanho; ) {
            int64_t fatia = a.tamanho - pos > APR_GALHO_TEXTO
                ? APR_GALHO_TEXTO : a.tamanho - pos;
            galhos[n++] = apr_galho_texto_novo(a.dados + pos, fatia);
            pos += fatia;
        }
        if (b.tronco) {
            for (int64_t i = 0; i < b_galhos; i++)
                galhos[n++] = apr_galho_texto_reter(
                    apr_tronco_galho(b.tronco, i));
            return apr_texto_de_galhos(galhos, n, receita);
        }
        const char *dados = b.dados;
        int64_t restante = b.tamanho;
        bool ponta_nossa = true;
        while (restante > 0) {
            if (n == 0 || galhos[n - 1]->tamanho == APR_GALHO_TEXTO) {
                int64_t fatia = restante > APR_GALHO_TEXTO
                    ? APR_GALHO_TEXTO : restante;
                galhos[n++] = apr_galho_texto_novo(dados, fatia);
                dados += fatia; restante -= fatia;
                ponta_nossa = true;
                continue;
            }
            (void)ponta_nossa;
            AprGalhoTexto *ponta = galhos[n - 1];
            int64_t espaco = APR_GALHO_TEXTO - ponta->tamanho;
            int64_t fatia = restante > espaco ? espaco : restante;
            memcpy(ponta->dados + ponta->tamanho, dados,
                   (size_t)fatia);
            ponta->tamanho += fatia;
            ponta->pontos += apr_texto_pontos_bytes(dados, fatia);
            ponta->selado = false;
            dados += fatia; restante -= fatia;
        }
        for (int64_t i = 0; i < n; i++)
            if (!galhos[i]->selado)
                apr_galho_texto_selar_selo(galhos[i]);
        return apr_texto_de_galhos(galhos, n, receita);
    }
    if (b.tronco) {
        /* pai+diferença nos dois lados: índice de blocos de a,
           bloco de fronteira fundido, blocos de b compartilhados */
        int64_t a_qtd = a.tronco->galhos_qtd;
        int64_t b_qtd = b.tronco->galhos_qtd;
        int64_t total = a_qtd + b_qtd;
        int64_t blocos_qtd = APR_BLOCOS_QTD(total);
        AprBlocoTexto **blocos = apr_aloca_versao(
            sizeof(AprBlocoTexto *) * (size_t)blocos_qtd);
        int64_t a_blocos = APR_BLOCOS_QTD(a_qtd);
        int64_t fronteira = a_qtd % APR_GALHOS_POR_BLOCO;
        int64_t destino = 0;
        int64_t blocos_a_intactos = fronteira == 0
            ? a_blocos : a_blocos - 1;
        for (int64_t i = 0; i < blocos_a_intactos; i++)
            blocos[destino++] =
                apr_bloco_texto_reter(a.tronco->galhos[i]);
        int64_t consumidos_b = 0;
        if (fronteira != 0) {
            AprBlocoTexto *bloco = apr_bloco_texto_copia(
                a.tronco->galhos[a_blocos - 1], -1);
            while (bloco->qtd < APR_GALHOS_POR_BLOCO &&
                   consumidos_b < b_qtd) {
                bloco->galhos[bloco->qtd++] =
                    apr_galho_texto_reter(
                        apr_tronco_galho(b.tronco, consumidos_b++));
            }
            blocos[destino++] = bloco;
        }
        while (consumidos_b < b_qtd) {
            int64_t restante_b = b_qtd - consumidos_b;
            if (consumidos_b % APR_GALHOS_POR_BLOCO == 0 &&
                restante_b >= APR_GALHOS_POR_BLOCO) {
                blocos[destino++] = apr_bloco_texto_reter(
                    b.tronco->galhos[consumidos_b >> 4]);
                consumidos_b += APR_GALHOS_POR_BLOCO;
            } else {
                AprBlocoTexto *bloco = apr_bloco_texto_novo();
                while (bloco->qtd < APR_GALHOS_POR_BLOCO &&
                       consumidos_b < b_qtd) {
                    bloco->galhos[bloco->qtd++] =
                        apr_galho_texto_reter(apr_tronco_galho(
                            b.tronco, consumidos_b++));
                }
                blocos[destino++] = bloco;
            }
        }
        return apr_texto_de_blocos(blocos, total, receita);
    }
    /* a arborizado + trecho plano: copia índice de blocos e só o
       último bloco; ponta compartilhada é copiada antes de crescer */
    {
        int64_t a_qtd = a.tronco->galhos_qtd;
        AprGalhoTexto *ponta_velha =
            apr_tronco_galho(a.tronco, a_qtd - 1);
        int64_t novos = 0;
        int64_t restante = b.tamanho;
        int64_t espaco_ponta = APR_GALHO_TEXTO - ponta_velha->tamanho;
        if (restante > espaco_ponta) {
            restante -= espaco_ponta;
            novos = (restante + APR_GALHO_TEXTO - 1) /
                    APR_GALHO_TEXTO;
        }
        int64_t total = a_qtd + novos;
        int64_t blocos_qtd = APR_BLOCOS_QTD(total);
        AprBlocoTexto **blocos =
            apr_texto_copiar_indice(a.tronco, blocos_qtd);
        int64_t a_blocos = APR_BLOCOS_QTD(a_qtd);
        /* último bloco de a é a diferença: cópia, sem a ponta velha */
        apr_bloco_texto_soltar(blocos[a_blocos - 1]);
        AprBlocoTexto *ultimo = apr_bloco_texto_copia(
            a.tronco->galhos[a_blocos - 1],
            (a_qtd - 1) & 15);
        blocos[a_blocos - 1] = ultimo;
        AprGalhoTexto *ponta =
            apr_galho_texto_copia_sem_selo(ponta_velha);
        AprGalhoTexto *ponta_inicial = ponta;
        ultimo->galhos[(a_qtd - 1) & 15] = ponta;
        const char *dados = b.dados;
        restante = b.tamanho;
        int64_t indice = a_qtd - 1;
        while (restante > 0) {
            if (ponta->tamanho == APR_GALHO_TEXTO) {
                int64_t fatia = restante > APR_GALHO_TEXTO
                    ? APR_GALHO_TEXTO : restante;
                ponta = apr_galho_texto_novo(dados, fatia);
                indice++;
                int64_t bloco_i = indice >> 4;
                if (blocos[bloco_i] == NULL ||
                    bloco_i >= a_blocos) {
                    if (bloco_i >= a_blocos &&
                        (indice & 15) == 0)
                        blocos[bloco_i] = apr_bloco_texto_novo();
                }
                AprBlocoTexto *bloco = blocos[bloco_i];
                bloco->galhos[indice & 15] = ponta;
                if (bloco->qtd < (indice & 15) + 1)
                    bloco->qtd = (indice & 15) + 1;
                dados += fatia; restante -= fatia;
                continue;
            }
            int64_t espaco = APR_GALHO_TEXTO - ponta->tamanho;
            int64_t fatia = restante > espaco ? espaco : restante;
            memcpy(ponta->dados + ponta->tamanho, dados,
                   (size_t)fatia);
            ponta->tamanho += fatia;
            ponta->pontos += apr_texto_pontos_bytes(dados, fatia);
            dados += fatia; restante -= fatia;
        }
        apr_galho_texto_selar_selo(ponta_inicial);
        return apr_texto_de_blocos(blocos, total, receita);
    }
}

/* Montador de Texto (fatia 10): fileira amortizada com
   capacidade dobrando enquanto não publicado; concatenar não
   paga árvore nem selo. Congelar sela em galhos com tronco-DNA,
   uma vez, custo proporcional ao tamanho final. */
static AprTexto apr_concatena_soltando(AprTexto a, AprTexto b) {
    AprTexto r = apr_concatena(a, b);
    apr_texto_soltar(a);
    apr_texto_soltar(b);
    return r;
}
static AprMontadorTexto *apr_montador_texto_de(AprTexto inicial) {
    AprTexto plano = apr_texto_plano(inicial);
#if APR_PERFIL_RAPIDO
    AprMontadorTexto *m = apr_aloca(sizeof(AprMontadorTexto));
#else
    AprMontadorTexto *m = apr_aloca_versao(sizeof(AprMontadorTexto));
#endif
    m->capacidade = plano.tamanho > 16 ? plano.tamanho * 2 : 16;
#if APR_PERFIL_RAPIDO
    /* fileira do montador é do alocador comum: crescer devolve
       o vagão velho em vez de tocar página nova da arena */
    m->setor = NULL;
    m->dados = malloc((size_t)m->capacidade + 1);
    if (!m->dados) { fprintf(stderr, "sem memória\n"); exit(1); }
#else
    m->setor = apr_setor_aloca((size_t)m->capacidade + 1,
                               "montador-texto");
    m->dados = m->setor->dados;
    m->capacidade = (int64_t)m->setor->capacidade - 1;
#endif
    memcpy(m->dados, plano.dados, (size_t)plano.tamanho);
    m->tamanho = plano.tamanho;
    m->bilhete = apr_bilhete_novo();
#if APR_PERFIL_RAPIDO
    m->pontos = 0; /* trem-bala não conta ponto a cada trecho;
                      quantidade() conta uma vez no valor plano */
#else
    m->pontos = apr_texto_pontos(inicial);
#endif
    return m;
}
/* Funcionário do trem: só entrega a fileira se o bilhete ainda
   vale; vencido devolve NULL sem tocar a memória dela. */
static char *apr_montador_texto_dados(AprMontadorTexto *m,
                                      AprBilhete bilhete) {
    if (!apr_bilhete_valido(bilhete, m->bilhete)) return NULL;
    return m->dados;
}
static inline __attribute__((always_inline)) void apr_montador_texto_acrescentar(AprMontadorTexto *m,
                                           AprTexto trecho) {
    AprTexto plano = apr_texto_plano(trecho);
    if (m->tamanho + plano.tamanho > m->capacidade) {
        int64_t nova = m->capacidade ? m->capacidade : 16;
        while (nova < m->tamanho + plano.tamanho) nova *= 2;
#if APR_PERFIL_RAPIDO
        char *novo_dados = realloc(m->dados, (size_t)nova + 1);
        if (!novo_dados) {
            fprintf(stderr, "sem memória\n"); exit(1);
        }
        m->dados = novo_dados;
        m->capacidade = nova;
#else
        AprSetor *novo = apr_setor_aloca((size_t)nova + 1,
                                         "montador-texto");
        memcpy(novo->dados, m->dados, (size_t)m->tamanho);
        /* setor velho vira folha seca: lenhador olha o veio */
        apr_setor_soltar(m->setor);
        m->setor = novo;
        m->dados = novo->dados;
        m->capacidade = (int64_t)novo->capacidade - 1;
#endif
        m->bilhete.versao++; /* trocou de vagão: bilhete velho vence */
    }
    memcpy(m->dados + m->tamanho, plano.dados, (size_t)plano.tamanho);
    m->tamanho += plano.tamanho;
#if !APR_PERFIL_RAPIDO
    m->pontos += apr_texto_pontos(trecho);
#endif
}
static AprTexto apr_montador_texto_congelar(AprMontadorTexto *m) {
#if APR_PERFIL_RAPIDO
    /* trem-bala: publicar é entregar a fileira como está, com o
       bilhete carimbado — sem galho, selo nem receita */
    if (m->tamanho == 0) return (AprTexto){"", 0, NULL, {0, 0}};
    m->dados[m->tamanho] = 0;
    AprBilhete bilhete = m->bilhete;
    bilhete.versao++;
    AprTexto publicado = {m->dados, m->tamanho, NULL, bilhete};
    m->dados = NULL; m->setor = NULL;
    m->tamanho = 0; m->capacidade = 0; m->pontos = 0;
    m->bilhete.versao++; /* montador aposentado: bilhete dele vence */
    return publicado;
#endif
    /* publicar: congela em galhos selados com tronco-DNA */
    if (m->tamanho == 0) {
        apr_setor_soltar(m->setor);
        apr_libera_versao(m);
        return (AprTexto){"", 0, NULL};
    }
    int64_t galhos_qtd = (m->tamanho + APR_GALHO_TEXTO - 1) /
                         APR_GALHO_TEXTO;
    AprGalhoTexto **galhos = apr_aloca_versao(
        sizeof(AprGalhoTexto *) * (size_t)galhos_qtd);
    for (int64_t i = 0; i < galhos_qtd; i++) {
        int64_t inicio = i * APR_GALHO_TEXTO;
        int64_t fatia = m->tamanho - inicio > APR_GALHO_TEXTO
            ? APR_GALHO_TEXTO : m->tamanho - inicio;
        galhos[i] = apr_galho_texto_fatia(m->dados + inicio, fatia,
                                          m->setor);
    }
    char *origem = apr_aloca_versao((size_t)m->tamanho + 1);
    memcpy(origem, m->dados, (size_t)m->tamanho);
    origem[m->tamanho] = 0;
    AprReceitaTexto *receita =
        apr_aloca_versao(sizeof(AprReceitaTexto));
    receita->anterior = (AprTexto){"", 0, NULL};
    receita->acrescentado = (AprTexto){origem, m->tamanho, NULL,
                                       {0, 0}, true,
                                       apr_contador_novo()};
    AprTexto congelado = apr_texto_de_galhos(galhos, galhos_qtd, receita);
    /* setor adotado pelos galhos; plano é o próprio setor, sem
       materializar cópia para conter/ler */
    congelado.tronco->plano = m->dados;
    m->dados[m->tamanho] = 0;
    /* galhos retiveram o setor; a referência do montador morre */
    apr_setor_soltar(m->setor);
    apr_libera_versao(m);
    return congelado;
}

/* Dúvida em dois níveis: selo do tronco contra selo recomputado
   do galho. Bateram, resolvido sem conferir item a item. */
static bool apr_texto_verificar_galho(AprTexto t, int64_t indice) {
    if (!t.tronco || indice < 0 || indice >= t.tronco->galhos_qtd)
        return false;
    AprGalhoTexto *g = apr_tronco_galho(t.tronco, indice);
    uint64_t recomputado = apr_selo_bytes(APR_SELO_BASE, g->dados,
                                          g->tamanho);
    return recomputado == g->selo && g->selado;
}
/* Galho perdido/corrompido se reconstrói pela receita do tronco:
   a receita guarda anterior + acrescentado, então o plano volta
   da construção, sem refazer a árvore nem tocar nos outros
   galhos. Devolve texto novo compartilhando os galhos sãos. */
static AprTexto apr_texto_reconstruir_galho(AprTexto t, int64_t indice) {
    if (!t.tronco || indice < 0 || indice >= t.tronco->galhos_qtd ||
        !t.tronco->receita)
        return apr_texto_reter(t);
    AprTexto anterior = apr_texto_plano(t.tronco->receita->anterior);
    AprTexto acrescentado =
        apr_texto_plano(t.tronco->receita->acrescentado);
    char *plano = apr_aloca_versao((size_t)t.tamanho + 1);
    memcpy(plano, anterior.dados, (size_t)anterior.tamanho);
    memcpy(plano + anterior.tamanho, acrescentado.dados,
           (size_t)acrescentado.tamanho);
    plano[t.tamanho] = 0;
    int64_t inicio = 0;
    for (int64_t i = 0; i < indice; i++)
        inicio += apr_tronco_galho(t.tronco, i)->tamanho;
    int64_t tamanho = apr_tronco_galho(t.tronco, indice)->tamanho;
    int64_t blocos_qtd = APR_BLOCOS_QTD(t.tronco->galhos_qtd);
    AprBlocoTexto **blocos =
        apr_texto_copiar_indice(t.tronco, blocos_qtd);
    apr_bloco_texto_soltar(blocos[indice >> 4]);
    AprBlocoTexto *bloco = apr_bloco_texto_copia(
        t.tronco->galhos[indice >> 4], indice & 15);
    bloco->galhos[indice & 15] =
        apr_galho_texto_novo(plano + inicio, tamanho);
    blocos[indice >> 4] = bloco;
    apr_libera_versao(plano);
    AprReceitaTexto *receita =
        apr_aloca_versao(sizeof(AprReceitaTexto));
    receita->anterior = apr_texto_reter(t.tronco->receita->anterior);
    receita->acrescentado =
        apr_texto_reter(t.tronco->receita->acrescentado);
    return apr_texto_de_blocos(blocos, t.tronco->galhos_qtd,
                               receita);
}
static int64_t apr_texto_quantidade(AprTexto t) {
    return apr_texto_pontos(t);
}
static bool apr_texto_igual(AprTexto a, AprTexto b) {
    if (a.tamanho != b.tamanho) return false;
    if (a.tronco && a.tronco == b.tronco) return true;
    AprTexto pa = apr_texto_plano(a), pb = apr_texto_plano(b);
    return memcmp(pa.dados, pb.dados, (size_t)a.tamanho) == 0;
}
static int apr_texto_compara(AprTexto a, AprTexto b) {
    AprTexto pa = apr_texto_plano(a), pb = apr_texto_plano(b);
    int64_t menor = a.tamanho < b.tamanho ? a.tamanho : b.tamanho;
    int c = memcmp(pa.dados, pb.dados, (size_t)menor);
    if (c) return c;
    return a.tamanho < b.tamanho ? -1 : a.tamanho > b.tamanho ? 1 : 0;
}
/* conter pula texto conhecido pelo selo: mesmo selo e tamanhos,
   resultado conhecido sem varrer de novo. */
static AprCacheGalho apr_cache_conter_texto[256];
static bool apr_texto_conter(AprTexto t, AprTexto trecho) {
    if (trecho.tamanho == 0) return true;
#if APR_PERFIL_RAPIDO
    /* trem-bala: sem selo nem cache, procura direto na fileira */
    { AprTexto plano = apr_texto_plano(t);
    AprTexto trecho_plano = apr_texto_plano(trecho);
    return memmem(plano.dados, (size_t)plano.tamanho,
                  trecho_plano.dados,
                  (size_t)trecho_plano.tamanho) != NULL; }
#endif
    AprTexto trecho_plano = apr_texto_plano(trecho);
    /* atalho só onde paga: texto pequeno procura direto; grande
       consulta a gaveta do hash do selo (fatia 14), um slot */
    bool usa_cache = t.tamanho >= 4096;
    uint64_t chave = 0;
    AprCacheGalho *entrada = NULL;
    if (usa_cache) {
        chave = apr_selo_mistura(apr_texto_selo(t),
                                 apr_texto_selo(trecho));
        chave = apr_selo_mistura(chave, (uint64_t)t.tamanho);
        chave = apr_selo_mistura(chave, (uint64_t)trecho.tamanho);
        entrada = &apr_cache_conter_texto[chave & 255];
        if (entrada->ocupado && entrada->chave == chave)
            return entrada->quantidade != 0;
    }
    bool achou;
    if (!t.tronco) {
        achou = memmem(t.dados, (size_t)t.tamanho,
                       trecho_plano.dados,
                       (size_t)trecho_plano.tamanho) != NULL;
    } else if (trecho_plano.tamanho > 8192) {
        AprTexto plano = apr_texto_plano(t);
        achou = memmem(plano.dados, (size_t)plano.tamanho,
                       trecho_plano.dados,
                       (size_t)trecho_plano.tamanho) != NULL;
    } else {
        /* procura galho a galho sem materializar o plano inteiro:
           a fronteira entre galhos entra com a cauda do anterior */
        achou = false;
        int64_t cauda_max = trecho_plano.tamanho - 1;
        char *fronteira = apr_aloca_versao(
            (size_t)(2 * cauda_max + 1));
        int64_t cauda_qtd = 0;
        for (int64_t i = 0; i < t.tronco->galhos_qtd && !achou;
             i++) {
            AprGalhoTexto *g = apr_tronco_galho(t.tronco, i);
            if (i + APR_DISTANCIA_LINHA < t.tronco->galhos_qtd)
                apr_busca_antecipada(
                    apr_tronco_galho(t.tronco, i + APR_DISTANCIA_LINHA)->dados);
            if (cauda_qtd > 0) {
                int64_t cabeca = g->tamanho < cauda_max
                    ? g->tamanho : cauda_max;
                memcpy(fronteira + cauda_qtd, g->dados,
                       (size_t)cabeca);
                achou = memmem(fronteira,
                               (size_t)(cauda_qtd + cabeca),
                               trecho_plano.dados,
                               (size_t)trecho_plano.tamanho) != NULL;
                if (achou) break;
            }
            achou = memmem(g->dados, (size_t)g->tamanho,
                           trecho_plano.dados,
                           (size_t)trecho_plano.tamanho) != NULL;
            int64_t guarda = g->tamanho < cauda_max
                ? g->tamanho : cauda_max;
            memcpy(fronteira, g->dados + g->tamanho - guarda,
                   (size_t)guarda);
            cauda_qtd = guarda;
        }
        apr_libera_versao(fronteira);
    }
    if (usa_cache)
        *entrada = (AprCacheGalho){chave, NULL, NULL, NULL,
                                   achou ? 1 : 0, chave, 0, 0, true,
                                   NULL, NULL, NULL};
    return achou;
}
static bool apr_espaco_ascii(const char *p, int64_t restante, int *largura) {
    unsigned char c = (unsigned char)p[0];
    if (c == ' ' || (c >= '\t' && c <= '\r')) { *largura = 1; return true; }
    if (restante >= 2 && c == 0xC2 &&
        ((unsigned char)p[1] == 0xA0 || (unsigned char)p[1] == 0x85)) {
        *largura = 2; return true;
    }
    if (restante >= 3 && c == 0xE1 && (unsigned char)p[1] == 0x9A &&
        (unsigned char)p[2] == 0x80) { *largura = 3; return true; }
    if (restante >= 3 && c == 0xE2 && (unsigned char)p[1] == 0x80 &&
        (((unsigned char)p[2] >= 0x80 && (unsigned char)p[2] <= 0x8A) ||
         (unsigned char)p[2] == 0xAF)) { *largura = 3; return true; }
    if (restante >= 3 && c == 0xE2 && (unsigned char)p[1] == 0x81 &&
        (unsigned char)p[2] == 0x9F) { *largura = 3; return true; }
    if (restante >= 3 && c == 0xE3 && (unsigned char)p[1] == 0x80 &&
        (unsigned char)p[2] == 0x80) { *largura = 3; return true; }
    return false;
}
static AprTexto apr_texto_aparar(AprTexto t) {
    t = apr_texto_plano(t);
    int64_t ini = 0, fim = t.tamanho;
    int largura;
    while (ini < fim && apr_espaco_ascii(t.dados + ini, fim - ini, &largura))
        ini += largura;
    while (fim > ini) {
        int64_t j = fim - 1;
        while (j > ini && ((unsigned char)t.dados[j] & 0xC0) == 0x80) j--;
        if (!apr_espaco_ascii(t.dados + j, fim - j, &largura)) break;
        fim = j;
    }
    char *copia = apr_aloca_versao((size_t)(fim - ini) + 1);
    memcpy(copia, t.dados + ini, (size_t)(fim - ini));
    copia[fim - ini] = 0;
    return (AprTexto){copia, fim - ini, NULL, {0, 0}, true, apr_contador_novo()};
}
/* Lista<Texto> arborizada (fatia 8): tronco-DNA com galhos
   selados de até APR_GALHO_LISTA itens. Acrescentar copia só o
   índice de galhos e o galho da ponta; versão velha intacta
   compartilhando os galhos selados. */
static uint64_t apr_arb_Lista_Texto_selo_galho(AprGalhoListaTexto *g) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)g->quantidade);
    for (int64_t i = 0; i < g->quantidade; i++)
        selo = apr_selo_mistura(selo, apr_selo_texto(g->itens[i]));
    return selo;
}
static AprListaTexto apr_arb_Lista_Texto_vazia(void) {
    return (AprListaTexto){NULL, 0, 0, APR_SELO_BASE,
                       NULL, NULL, 0, {0, 0}, NULL, false};
}

static AprGalhoListaTexto *apr_arb_Lista_Texto_galho_reter(AprGalhoListaTexto *g) {
#if !APR_PERFIL_RAPIDO
    if (g && g->referencias) (*g->referencias)++;
#else
    (void)g;
#endif
    return g;
}
static void apr_arb_Lista_Texto_galho_soltar(void *p) {
    AprGalhoListaTexto *g = p;
    if (!g) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (g->referencias && --(*g->referencias) > 0) return;
    for (int64_t i = 0; i < g->quantidade; i++)
        apr_texto_soltar(g->itens[i]);
    if (g->setor) apr_setor_soltar(g->setor);
    else apr_libera_versao(g->itens);
    apr_libera_versao(g); /* contador mora no fim da alocação */
}
static AprBlocoListaTexto *apr_arb_Lista_Texto_bloco_reter(AprBlocoListaTexto *b) {
#if !APR_PERFIL_RAPIDO
    if (b && b->referencias) (*b->referencias)++;
#else
    (void)b;
#endif
    return b;
}
static void apr_arb_Lista_Texto_bloco_soltar(AprBlocoListaTexto *b) {
    if (!b) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (b->referencias && --(*b->referencias) > 0) return;
    for (int64_t i = 0; i < b->qtd; i++)
        apr_arb_Lista_Texto_galho_soltar(b->galhos[i]);
    apr_libera_versao(b);
}
static AprBlocoListaTexto *apr_arb_Lista_Texto_bloco_novo(void) {
    AprBlocoListaTexto *b = apr_aloca_versao(sizeof(AprBlocoListaTexto) +
                                    sizeof(int64_t));
    b->referencias = apr_contador_em_fim(b, sizeof(AprBlocoListaTexto));
    b->qtd = 0;
    return b;
}
static inline AprGalhoListaTexto *apr_arb_Lista_Texto_galho_em(AprListaTexto lista,
                                              int64_t i) {
    return lista.galhos[i >> 4]->galhos[i & 15];
}
/* Índice filho (pai+diferença): copia só o índice de blocos e
   retém os blocos; galho herdado não soma contagem. */
static AprBlocoListaTexto **apr_arb_Lista_Texto_copiar_indice(AprListaTexto lista,
                                             int64_t blocos_qtd) {
    AprBlocoListaTexto **blocos = apr_aloca_versao(
        sizeof(AprBlocoListaTexto *) * (size_t)(blocos_qtd ? blocos_qtd : 1));
    int64_t herdados = APR_BLOCOS_QTD(lista.galhos_qtd);
    for (int64_t i = herdados; i < blocos_qtd; i++) blocos[i] = NULL;
    for (int64_t i = 0; i < herdados && i < blocos_qtd; i++)
        blocos[i] = apr_arb_Lista_Texto_bloco_reter(lista.galhos[i]);
    return blocos;
}
static AprBlocoListaTexto *apr_arb_Lista_Texto_bloco_copia(AprBlocoListaTexto *velho,
                                          int64_t exceto) {
    AprBlocoListaTexto *bloco = apr_arb_Lista_Texto_bloco_novo();
    bloco->qtd = velho->qtd;
    for (int64_t i = 0; i < velho->qtd; i++) {
        bloco->galhos[i] = velho->galhos[i];
        if (i != exceto) apr_arb_Lista_Texto_galho_reter(bloco->galhos[i]);
    }
    return bloco;
}
static AprListaTexto apr_arb_Lista_Texto_reter(AprListaTexto lista) {
#if !APR_PERFIL_RAPIDO
    if (lista.referencias) (*lista.referencias)++;
#endif
    return lista;
}
static void apr_arb_Lista_Texto_soltar(AprListaTexto lista) {
#if APR_PERFIL_RAPIDO
    (void)lista; return;
#endif
    if (!lista.referencias) return;
    if (--(*lista.referencias) > 0) return;
    if (lista.galhos_qtd > 0) {
        for (int64_t i = 0; i < APR_BLOCOS_QTD(lista.galhos_qtd); i++)
            apr_arb_Lista_Texto_bloco_soltar(lista.galhos[i]);
    } else if (lista.plano) {
        for (int64_t i = 0; i < lista.quantidade; i++)
            apr_texto_soltar(lista.plano[i]);
    }
    if (lista.receita) {
        apr_arb_Lista_Texto_soltar(lista.receita->anterior);
        if (lista.receita->item) {
            apr_texto_soltar(*lista.receita->item);
            apr_libera_versao(lista.receita->item);
        }
        if (lista.receita->origem) {
            for (int64_t i = 0; i < lista.receita->origem_qtd; i++)
                apr_texto_soltar(lista.receita->origem[i]);
            if (lista.receita->origem != lista.plano)
                apr_libera_versao(lista.receita->origem);
        }
        apr_libera_versao(lista.receita);
    }
    if (lista.plano_liberavel) apr_libera_versao(lista.plano);
    apr_libera_versao(lista.galhos);
    apr_libera_versao(lista.referencias);
}
static AprListaTexto apr_arb_Lista_Texto_de_array_congelado_adotado(
        AprTexto *itens, int64_t quantidade, AprSetor *setor);
static AprListaTexto apr_arb_Lista_Texto_de_array_congelado(AprTexto *itens,
                                                int64_t quantidade) {
    if (quantidade == 0) return apr_arb_Lista_Texto_vazia();
#if APR_PERFIL_RAPIDO
    AprTexto *plano = apr_aloca(sizeof(AprTexto) * (size_t)quantidade);
    memcpy(plano, itens, sizeof(AprTexto) * (size_t)quantidade);
    return (AprListaTexto){NULL, quantidade, 0, 0, NULL,
                       plano, quantidade, apr_bilhete_novo(),
                       NULL, false};
#endif
    AprSetor *setor = apr_setor_aloca(sizeof(AprTexto) *
                                      (size_t)quantidade, "lista-texto");
    AprTexto *quadra = setor->dados;
    memcpy(quadra, itens, sizeof(AprTexto) * (size_t)quantidade);
    for (int64_t i = 0; i < quantidade; i++)
        apr_texto_reter(quadra[i]);
    return apr_arb_Lista_Texto_de_array_congelado_adotado(quadra, quantidade,
                                                  setor);
}
static AprListaTexto apr_arb_Lista_Texto_de_array_congelado_adotado(
        AprTexto *itens, int64_t quantidade, AprSetor *setor) {
    if (quantidade == 0) {
        apr_setor_soltar(setor);
        return apr_arb_Lista_Texto_vazia();
    }
#if APR_PERFIL_RAPIDO
    (void)setor;
    return (AprListaTexto){NULL, quantidade, 0, 0, NULL,
                       itens, quantidade, apr_bilhete_novo(),
                       NULL, false};
#endif
    /* elementos e setor vêm do montador: referências transferem
       para os galhos; receita retém a sua cópia */
    int64_t galhos_qtd = (quantidade + APR_GALHO_LISTA - 1) /
                         APR_GALHO_LISTA;
    int64_t blocos_qtd = APR_BLOCOS_QTD(galhos_qtd);
    AprBlocoListaTexto **blocos = apr_aloca_versao(
        sizeof(AprBlocoListaTexto *) * (size_t)blocos_qtd);
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)quantidade);
    for (int64_t b = 0; b < blocos_qtd; b++) {
        AprBlocoListaTexto *bloco = apr_arb_Lista_Texto_bloco_novo();
        blocos[b] = bloco;
        for (int64_t j = 0; j < APR_GALHOS_POR_BLOCO; j++) {
            int64_t i = b * APR_GALHOS_POR_BLOCO + j;
            if (i >= galhos_qtd) break;
            int64_t inicio = i * APR_GALHO_LISTA;
            if (inicio + APR_GALHO_LISTA < quantidade)
                apr_busca_antecipada(itens + inicio + APR_GALHO_LISTA);
            int64_t fatia = quantidade - inicio > APR_GALHO_LISTA
                ? APR_GALHO_LISTA : quantidade - inicio;
            AprGalhoListaTexto *g = apr_aloca_versao(sizeof(AprGalhoListaTexto) +
                                            sizeof(int64_t));
            g->referencias = apr_contador_em_fim(g, sizeof(AprGalhoListaTexto));
            g->itens = itens + inicio;
            g->setor = setor;
            apr_setor_reter(setor);
            g->quantidade = fatia;
            g->selo = apr_arb_Lista_Texto_selo_galho(g);
            g->selado = true;
            bloco->galhos[bloco->qtd++] = g;
            selo = apr_selo_mistura(selo, g->selo);
        }
    }
    apr_setor_soltar(setor); /* referência do montador morre */
    AprReceitaListaTexto *receita = apr_aloca_versao(sizeof(AprReceitaListaTexto));
    receita->operacao = 0;
    receita->anterior = apr_arb_Lista_Texto_vazia();
    receita->item = NULL;
    receita->origem = apr_aloca_versao(sizeof(AprTexto) *
                                       (size_t)quantidade);
    memcpy(receita->origem, itens, sizeof(AprTexto) * (size_t)quantidade);
    for (int64_t i = 0; i < quantidade; i++)
        apr_texto_reter(receita->origem[i]);
    receita->origem_qtd = quantidade;
    return (AprListaTexto){blocos, quantidade, galhos_qtd, selo, receita,
                       itens, quantidade, {0, 0},
                       apr_contador_novo(), false};
}
/* Fatia 10: lista plana de montagem/cadeia local, sem galho nem
   selo até publicar. Publicado em plano é imutável por cópia ao
   acrescentar; montador linear provado muta a própria fileira
   amortizada e congela uma vez ao publicar. Fatia 13: adotado
   consome as referências dos elementos e o plano liberável. */
static AprListaTexto apr_arb_Lista_Texto_de_array_adotado(AprTexto *itens,
                                              int64_t quantidade,
                                              int64_t capacidade) {
#if APR_PERFIL_RAPIDO
    if (quantidade == 0) return apr_arb_Lista_Texto_vazia();
    return (AprListaTexto){NULL, quantidade, 0, 0, NULL,
                       itens, capacidade, apr_bilhete_novo(), NULL, false};
#endif
    if (quantidade == 0) {
        apr_libera_versao(itens);
        return apr_arb_Lista_Texto_vazia();
    }
    AprReceitaListaTexto *receita = apr_aloca_versao(sizeof(AprReceitaListaTexto));
    receita->operacao = 0;
    receita->anterior = apr_arb_Lista_Texto_vazia();
    receita->item = NULL;
    receita->origem = itens;
    receita->origem_qtd = quantidade;
    for (int64_t i = 0; i < quantidade; i++)
        apr_texto_reter(itens[i]); /* referência da receita */
    return (AprListaTexto){NULL, quantidade, 0, 0,
                       receita, itens, capacidade, {0, 0},
                       apr_contador_novo(), true};
}
static AprListaTexto apr_arb_Lista_Texto_de_array(AprTexto *itens,
                                      int64_t quantidade) {
    if (quantidade == 0) return apr_arb_Lista_Texto_vazia();
#if APR_PERFIL_RAPIDO
    AprTexto *plano = apr_aloca(sizeof(AprTexto) * (size_t)quantidade);
#else
    AprTexto *plano = apr_aloca_versao(sizeof(AprTexto) *
                                       (size_t)quantidade);
#endif
    memcpy(plano, itens, sizeof(AprTexto) * (size_t)quantidade);
    return apr_arb_Lista_Texto_de_array_adotado(plano, quantidade, quantidade);
}
static AprListaTexto apr_arb_Lista_Texto_congelar(AprListaTexto lista) {
#if APR_PERFIL_RAPIDO
    return lista;
#endif
    if (lista.galhos_qtd > 0 || lista.quantidade == 0)
        return apr_arb_Lista_Texto_reter(lista);
    /* consome a referência da versão plana */
    AprListaTexto congelada =
        apr_arb_Lista_Texto_de_array_congelado(lista.plano, lista.quantidade);
    apr_arb_Lista_Texto_soltar(lista);
    return congelada;
}
static uint64_t apr_arb_Lista_Texto_selo_lista(AprListaTexto lista) {
    if (lista.selo) return lista.selo;
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)lista.quantidade);
    if (lista.plano) {
        for (int64_t i = 0; i < lista.quantidade; i++)
            selo = apr_selo_mistura(selo,
                                    apr_selo_texto(lista.plano[i]));
    } else {
        for (int64_t g = 0; g < lista.galhos_qtd; g++)
            selo = apr_selo_mistura(selo, apr_arb_Lista_Texto_galho_em(lista, g)->selo);
    }
    return selo;
}
static AprMontadorListaTexto *apr_montador_Lista_Texto_de(AprListaTexto lista) {
#if APR_PERFIL_RAPIDO
    AprMontadorListaTexto *m = apr_aloca(sizeof(AprMontadorListaTexto));
#else
    AprMontadorListaTexto *m = apr_aloca_versao(sizeof(AprMontadorListaTexto));
#endif
    m->capacidade = lista.quantidade > 8 ? lista.quantidade * 2 : 16;
#if APR_PERFIL_RAPIDO
    m->setor = NULL;
    m->itens = malloc(sizeof(AprTexto) * (size_t)m->capacidade);
    if (!m->itens) { fprintf(stderr, "sem memória\n"); exit(1); }
#else
    m->setor = apr_setor_aloca(sizeof(AprTexto) *
                               (size_t)m->capacidade, "montador-lista");
    m->itens = m->setor->dados;
    m->capacidade = (int64_t)(m->setor->capacidade /
                              sizeof(AprTexto));
#endif
    m->quantidade = lista.quantidade;
    m->bilhete = apr_bilhete_novo();
    if (lista.plano) {
        memcpy(m->itens, lista.plano,
               sizeof(AprTexto) * (size_t)lista.quantidade);
    } else {
        int64_t pos = 0;
        for (int64_t g = 0; g < lista.galhos_qtd; g++) {
            AprGalhoListaTexto *_galho = apr_arb_Lista_Texto_galho_em(lista, g);
            memcpy(m->itens + pos, _galho->itens,
                   sizeof(AprTexto) * (size_t)_galho->quantidade);
            pos += _galho->quantidade;
        }
    }
#if !APR_PERFIL_RAPIDO
    for (int64_t i = 0; i < m->quantidade; i++)
        apr_texto_reter(m->itens[i]);
#endif
    return m;
}
static inline __attribute__((always_inline)) void apr_montador_Lista_Texto_acrescentar(AprMontadorListaTexto *m,
                                             AprTexto item) {
    /* item: referência transferida para o montador */
    if (m->quantidade == m->capacidade) {
        int64_t nova = m->capacidade ? m->capacidade * 2 : 16;
#if APR_PERFIL_RAPIDO
        AprTexto *novo_itens = realloc(
            m->itens, sizeof(AprTexto) * (size_t)nova);
        if (!novo_itens) {
            fprintf(stderr, "sem memória\n"); exit(1);
        }
        m->itens = novo_itens;
        m->capacidade = nova;
#else
        AprSetor *novo = apr_setor_aloca(sizeof(AprTexto) *
                                         (size_t)nova,
                                         "montador-lista");
        memcpy(novo->dados, m->itens,
               sizeof(AprTexto) * (size_t)m->quantidade);
        apr_setor_soltar(m->setor);
        m->setor = novo;
        m->itens = novo->dados;
        m->capacidade = (int64_t)(novo->capacidade /
                                  sizeof(AprTexto));
#endif
        m->bilhete.versao++;
    }
    m->itens[m->quantidade++] = item;
}
static AprTexto *apr_montador_Lista_Texto_itens(AprMontadorListaTexto *m,
                                            AprBilhete bilhete) {
    if (!apr_bilhete_valido(bilhete, m->bilhete)) return NULL;
    return m->itens;
}
static AprListaTexto apr_montador_Lista_Texto_congelar(AprMontadorListaTexto *m) {
#if APR_PERFIL_RAPIDO
    if (m->quantidade == 0) return apr_arb_Lista_Texto_vazia();
    AprBilhete bilhete = m->bilhete;
    bilhete.versao++;
    AprListaTexto publicado = {NULL, m->quantidade, 0, 0,
                           NULL, m->itens, m->capacidade,
                           bilhete, NULL, false};
    m->itens = NULL; m->setor = NULL;
    m->quantidade = 0; m->capacidade = 0;
    m->bilhete.versao++;
    return publicado;
#endif
    AprListaTexto congelada =
        apr_arb_Lista_Texto_de_array_congelado_adotado(
            m->itens, m->quantidade, m->setor);
    apr_libera_versao(m);
    return congelada;
}
static AprListaTexto apr_arb_Lista_Texto_acrescentar(AprListaTexto lista,
                                         AprTexto item) {
    /* base emprestada; item: referência transferida */
#if APR_PERFIL_RAPIDO
    int64_t capacidade = lista.quantidade + 1 > 16
        ? (lista.quantidade + 1) * 2 : 16;
    AprTexto *plano = apr_aloca(sizeof(AprTexto) * (size_t)capacidade);
    if (lista.plano)
        memcpy(plano, lista.plano,
               sizeof(AprTexto) * (size_t)lista.quantidade);
    plano[lista.quantidade] = item;
    return apr_arb_Lista_Texto_de_array_adotado(plano, lista.quantidade + 1,
                                        capacidade);
#endif
    if (lista.plano && lista.galhos_qtd == 0 &&
        lista.quantidade >= APR_GALHO_LISTA) {
        AprListaTexto congelada = apr_arb_Lista_Texto_congelar(
            apr_arb_Lista_Texto_reter(lista));
        AprListaTexto resultado =
            apr_arb_Lista_Texto_acrescentar(congelada, item);
        apr_arb_Lista_Texto_soltar(congelada);
        return resultado;
    }
    if ((lista.plano && lista.galhos_qtd == 0) ||
        lista.quantidade == 0) {
        int64_t capacidade = lista.quantidade + 1 > 16
            ? (lista.quantidade + 1) * 2 : 16;
        AprTexto *plano = apr_aloca_versao(sizeof(AprTexto) *
                                           (size_t)capacidade);
        if (lista.plano) {
            memcpy(plano, lista.plano,
                   sizeof(AprTexto) * (size_t)lista.quantidade);
            for (int64_t i = 0; i < lista.quantidade; i++)
                apr_texto_reter(plano[i]);
        }
        plano[lista.quantidade] = item;
        return apr_arb_Lista_Texto_de_array_adotado(
            plano, lista.quantidade + 1, capacidade);
    }
    /* pai+diferença: índice de blocos copiado, só o último bloco
       é copiado e só a ponta é nova; herdado não soma contagem */
    bool ponta_cheia =
        apr_arb_Lista_Texto_galho_em(lista, lista.galhos_qtd - 1)->quantidade ==
            APR_GALHO_LISTA;
    int64_t galhos_qtd = lista.galhos_qtd + (ponta_cheia ? 1 : 0);
    int64_t blocos_qtd = APR_BLOCOS_QTD(galhos_qtd);
    AprBlocoListaTexto **blocos = apr_arb_Lista_Texto_copiar_indice(lista, blocos_qtd);
    int64_t ultimo = blocos_qtd - 1;
    AprGalhoListaTexto *ponta = apr_aloca_versao(sizeof(AprGalhoListaTexto) +
                                        sizeof(int64_t));
    ponta->referencias = apr_contador_em_fim(ponta, sizeof(AprGalhoListaTexto));
    ponta->setor = apr_setor_aloca(sizeof(AprTexto) *
                                   APR_GALHO_LISTA, "lista-texto");
    ponta->itens = ponta->setor->dados;
    if (ponta_cheia) {
        ponta->quantidade = 0;
        if ((galhos_qtd - 1) % APR_GALHOS_POR_BLOCO == 0) {
            blocos[ultimo] = apr_arb_Lista_Texto_bloco_novo();
        } else {
            apr_arb_Lista_Texto_bloco_soltar(blocos[ultimo]);
            blocos[ultimo] = apr_arb_Lista_Texto_bloco_copia(
                lista.galhos[ultimo], -1);
        }
        blocos[ultimo]->galhos[blocos[ultimo]->qtd++] = ponta;
    } else {
        AprGalhoListaTexto *velha =
            apr_arb_Lista_Texto_galho_em(lista, galhos_qtd - 1);
        memcpy(ponta->itens, velha->itens,
               sizeof(AprTexto) * (size_t)velha->quantidade);
        for (int64_t i = 0; i < velha->quantidade; i++)
            apr_texto_reter(ponta->itens[i]);
        ponta->quantidade = velha->quantidade;
        apr_arb_Lista_Texto_bloco_soltar(blocos[ultimo]);
        blocos[ultimo] = apr_arb_Lista_Texto_bloco_copia(
            lista.galhos[ultimo], (galhos_qtd - 1) & 15);
        blocos[ultimo]->galhos[(galhos_qtd - 1) & 15] = ponta;
    }
    ponta->itens[ponta->quantidade++] = item;
    ponta->selo = apr_arb_Lista_Texto_selo_galho(ponta);
    ponta->selado = true;
    AprReceitaListaTexto *receita = apr_aloca_versao(sizeof(AprReceitaListaTexto));
    receita->operacao = 1;
    receita->anterior = apr_arb_Lista_Texto_reter(lista);
    receita->item = apr_aloca_versao(sizeof(AprTexto));
    *receita->item = apr_texto_reter(item);
    receita->origem = NULL;
    receita->origem_qtd = 0;
    uint64_t selo = apr_selo_mistura(
        apr_arb_Lista_Texto_selo_lista(lista), apr_selo_texto(item));
    return (AprListaTexto){blocos, lista.quantidade + 1, galhos_qtd,
                       selo, receita, NULL, 0, {0, 0},
                       apr_contador_novo(), false};
}
static AprTexto apr_arb_Lista_Texto_item_em(AprListaTexto lista, int64_t indice) {
    if (lista.plano) return lista.plano[indice];
    /* galho arborizado é cheio, exceto a ponta: início deriva */
    return apr_arb_Lista_Texto_galho_em(lista, indice / APR_GALHO_LISTA)
        ->itens[indice % APR_GALHO_LISTA];
}
static bool apr_arb_Lista_Texto_verificar_galho(AprListaTexto lista,
                                        int64_t indice) {
    if (indice < 0 || indice >= lista.galhos_qtd) return false;
    AprGalhoListaTexto *g = apr_arb_Lista_Texto_galho_em(lista, indice);
    return apr_arb_Lista_Texto_selo_galho(g) == g->selo && g->selado;
}
static AprListaTexto apr_arb_Lista_Texto_reconstruir_galho(AprListaTexto lista,
                                               int64_t indice) {
    if (indice < 0 || indice >= lista.galhos_qtd || !lista.receita)
        return apr_arb_Lista_Texto_reter(lista);
    AprTexto *todos = apr_aloca_versao(sizeof(AprTexto) *
        (size_t)(lista.quantidade ? lista.quantidade : 1));
    if (lista.receita->operacao == 0) {
        memcpy(todos, lista.receita->origem,
               sizeof(AprTexto) * (size_t)lista.quantidade);
    } else {
        int64_t pos = lista.quantidade;
        AprListaTexto atual = lista;
        while (atual.receita && atual.receita->operacao == 1) {
            todos[--pos] = *atual.receita->item;
            atual = atual.receita->anterior;
        }
        if (atual.receita && atual.receita->operacao == 0)
            memcpy(todos, atual.receita->origem,
                   sizeof(AprTexto) * (size_t)atual.quantidade);
    }
    int64_t inicio = indice * APR_GALHO_LISTA;
    int64_t fatia = apr_arb_Lista_Texto_galho_em(lista, indice)->quantidade;
    AprGalhoListaTexto *g = apr_aloca_versao(sizeof(AprGalhoListaTexto) +
                                    sizeof(int64_t));
    g->referencias = apr_contador_em_fim(g, sizeof(AprGalhoListaTexto));
    g->setor = apr_setor_aloca(sizeof(AprTexto) * APR_GALHO_LISTA,
                               "lista-texto");
    g->itens = g->setor->dados;
    memcpy(g->itens, todos + inicio, sizeof(AprTexto) * (size_t)fatia);
    for (int64_t i = 0; i < fatia; i++)
        apr_texto_reter(g->itens[i]);
    apr_libera_versao(todos);
    g->quantidade = fatia;
    g->selo = apr_arb_Lista_Texto_selo_galho(g);
    g->selado = true;
    int64_t blocos_qtd = APR_BLOCOS_QTD(lista.galhos_qtd);
    AprBlocoListaTexto **blocos = apr_arb_Lista_Texto_copiar_indice(lista, blocos_qtd);
    apr_arb_Lista_Texto_bloco_soltar(blocos[indice >> 4]);
    blocos[indice >> 4] = apr_arb_Lista_Texto_bloco_copia(
        lista.galhos[indice >> 4], indice & 15);
    blocos[indice >> 4]->galhos[indice & 15] = g;
    AprListaTexto nova = lista;
    nova.galhos = blocos;
    nova.plano = NULL;
    nova.plano_liberavel = false;
    nova.referencias = apr_contador_novo();
    AprReceitaListaTexto *receita = apr_aloca_versao(sizeof(AprReceitaListaTexto));
    *receita = *lista.receita;
    receita->anterior = apr_arb_Lista_Texto_reter(lista.receita->anterior);
    if (receita->item) {
        AprTexto *item = apr_aloca_versao(sizeof(AprTexto));
        *item = apr_texto_reter(*lista.receita->item);
        receita->item = item;
    }
    if (receita->origem) {
        AprTexto *origem = apr_aloca_versao(sizeof(AprTexto) *
            (size_t)(receita->origem_qtd ? receita->origem_qtd : 1));
        memcpy(origem, lista.receita->origem,
               sizeof(AprTexto) * (size_t)receita->origem_qtd);
        for (int64_t i = 0; i < receita->origem_qtd; i++)
            apr_texto_reter(origem[i]);
        receita->origem = origem;
    }
    nova.receita = receita;
    return nova;
}
static AprTexto apr_texto_fatia_copia(const char *dados,
                                      int64_t tamanho) {
    char *copia = apr_aloca_versao((size_t)tamanho + 1);
    memcpy(copia, dados, (size_t)tamanho);
    copia[tamanho] = 0;
    return (AprTexto){copia, tamanho, NULL, {0, 0}, true, apr_contador_novo()};
}
static AprListaTexto apr_texto_separar(AprTexto t, AprTexto sep) {
    AprTexto plano = apr_texto_plano(t);
    AprTexto sep_plano = apr_texto_plano(sep);
    if (sep_plano.tamanho == 0) {
        AprTexto itens[1] = {apr_texto_reter(t)};
        return apr_arb_Lista_Texto_de_array(itens, 1);
    }
    int64_t capacidade = 4, n = 0, ini = 0;
    AprTexto *itens = apr_aloca_versao(sizeof(AprTexto) *
                                       (size_t)capacidade);
    for (int64_t i = 0; i + sep_plano.tamanho <= plano.tamanho; ) {
        if (memcmp(plano.dados + i, sep_plano.dados,
                   (size_t)sep_plano.tamanho) == 0) {
            if (n == capacidade) {
                capacidade *= 2;
                itens = realloc(itens, sizeof(AprTexto) *
                                (size_t)capacidade);
                if (!itens) {
                    fprintf(stderr, "sem memória\n"); exit(1);
                }
            }
            itens[n++] = apr_texto_fatia_copia(plano.dados + ini,
                                               i - ini);
            i += sep_plano.tamanho; ini = i;
        } else i++;
    }
    if (n == capacidade)
        itens = realloc(itens, sizeof(AprTexto) *
                        (size_t)(capacidade + 1));
    itens[n++] = apr_texto_fatia_copia(plano.dados + ini,
                                       plano.tamanho - ini);
    AprListaTexto resultado =
        apr_arb_Lista_Texto_de_array(itens, n);
    apr_libera_versao(itens);
    return resultado;
}
static AprTexto apr_inteiro_para_texto(int64_t v) {
    char buf[32];
    snprintf(buf, sizeof buf, "%lld", (long long)v);
    int64_t n = (int64_t)strlen(buf);
    char *copia = apr_aloca_versao((size_t)n + 1);
    memcpy(copia, buf, (size_t)n + 1);
    return (AprTexto){copia, n, NULL, {0, 0}, true, apr_contador_novo()};
}

/* Argumentos (fatia 6): argv sem o nome do programa */
static int apr_argc = 0;
static char **apr_argv = NULL;
static AprListaTexto apr_argumentos(void) {
    int64_t n = apr_argc > 1 ? apr_argc - 1 : 0;
    AprTexto *itens = apr_aloca_versao(sizeof(AprTexto) *
                                       (size_t)(n ? n : 1));
    for (int64_t i = 0; i < n; i++)
        itens[i] = (AprTexto){apr_argv[i + 1],
                              (int64_t)strlen(apr_argv[i + 1]), NULL};
    AprListaTexto resultado = apr_arb_Lista_Texto_de_array(itens, n);
    apr_libera_versao(itens);
    return resultado;
}

/* Fluência na raiz (fatia 7): vocabulário embutido gerado do mapa
   do dicionário na compilação — só a seção conjunta dos termos
   declarados (termo, forma declarada, sinônimo do sentido
   ancorado), nunca o dicionário inteiro. */
typedef struct { const char *forma; AprTexto canonico; int origem; }
    AprVocabEntrada;
typedef struct { int estado; AprListaTexto lista; AprTexto digitado;
                 AprTexto detalhe; } AprRestricao;
static bool apr_utf8_valido(const char *s) {
    const unsigned char *p = (const unsigned char *)s;
    while (*p) {
        if (*p < 0x80) { p++; continue; }
        int extras; uint32_t cp;
        if ((*p & 0xE0) == 0xC0) { extras = 1; cp = *p & 0x1F; }
        else if ((*p & 0xF0) == 0xE0) { extras = 2; cp = *p & 0x0F; }
        else if ((*p & 0xF8) == 0xF0) { extras = 3; cp = *p & 0x07; }
        else return false;
        if (cp == 0 && extras > 1) return false;
        for (int i = 1; i <= extras; i++) {
            if ((p[i] & 0xC0) != 0x80) return false;
            cp = (cp << 6) | (p[i] & 0x3F);
        }
        uint32_t minimo = extras == 1 ? 0x80 : extras == 2 ? 0x800 : 0x10000;
        if (cp < minimo || cp > 0x10FFFF ||
            (cp >= 0xD800 && cp <= 0xDFFF)) return false;
        p += extras + 1;
    }
    return true;
}
static char *apr_normaliza_termo(AprTexto t) {
    t = apr_texto_plano(t);
    char *saida = apr_aloca_versao((size_t)t.tamanho + 1);
    int64_t n = 0;
    for (int64_t i = 0; i < t.tamanho; ) {
        unsigned char c = (unsigned char)t.dados[i];
        if (c < 0x80) {
            if (c >= 'A' && c <= 'Z') c = (unsigned char)(c + 32);
            saida[n++] = (char)c; i++; continue;
        }
        uint32_t cp; int largura;
        if ((c & 0xE0) == 0xC0) { largura = 2; cp = c & 0x1F; }
        else if ((c & 0xF0) == 0xE0) { largura = 3; cp = c & 0x0F; }
        else if ((c & 0xF8) == 0xF0) { largura = 4; cp = c & 0x07; }
        else { i++; continue; }
        for (int j = 1; j < largura && i + j < t.tamanho; j++)
            cp = (cp << 6) | ((unsigned char)t.dados[i + j] & 0x3F);
        i += largura;
        char base = 0;
        if ((cp >= 0xC0 && cp <= 0xC5) || (cp >= 0xE0 && cp <= 0xE5)) base = 'a';
        else if (cp == 0xC7 || cp == 0xE7) base = 'c';
        else if ((cp >= 0xC8 && cp <= 0xCB) || (cp >= 0xE8 && cp <= 0xEB)) base = 'e';
        else if ((cp >= 0xCC && cp <= 0xCF) || (cp >= 0xEC && cp <= 0xEF)) base = 'i';
        else if (cp == 0xD1 || cp == 0xF1) base = 'n';
        else if ((cp >= 0xD2 && cp <= 0xD6) || (cp >= 0xF2 && cp <= 0xF6)) base = 'o';
        else if ((cp >= 0xD9 && cp <= 0xDC) || (cp >= 0xF9 && cp <= 0xFC)) base = 'u';
        else if (cp == 0xDD || cp == 0xFD || cp == 0xFF) base = 'y';
        else if (cp >= 0x300 && cp <= 0x36F) continue;
        if (base) saida[n++] = base;
        else { /* mantém bytes originais fora do latim comum */
            for (int j = 0; j < largura; j++)
                saida[n++] = t.dados[i - largura + j];
        }
    }
    saida[n] = 0;
    return saida;
}
static int apr_distancia(const char *a, const char *b) {
    int na = (int)strlen(a), nb = (int)strlen(b);
    int *anterior = apr_aloca_versao(sizeof(int) * (size_t)(nb + 1));
    int *atual = apr_aloca_versao(sizeof(int) * (size_t)(nb + 1));
    for (int j = 0; j <= nb; j++) anterior[j] = j;
    for (int i = 1; i <= na; i++) {
        atual[0] = i;
        for (int j = 1; j <= nb; j++) {
            int custo = a[i - 1] == b[j - 1] ? 0 : 1;
            int menor = anterior[j] + 1;
            if (atual[j - 1] + 1 < menor) menor = atual[j - 1] + 1;
            if (anterior[j - 1] + custo < menor)
                menor = anterior[j - 1] + custo;
            atual[j] = menor;
        }
        int *troca = anterior; anterior = atual; atual = troca;
    }
    int r = anterior[nb];
    apr_libera_versao(anterior); apr_libera_versao(atual);
    return r;
}
static bool apr_canonico_na_lista(AprTexto *lista, int n, AprTexto c) {
    for (int i = 0; i < n; i++)
        if (apr_texto_igual(lista[i], c)) return true;
    return false;
}
static AprTexto apr_junta_ou(AprTexto *lista, int n) {
    /* ordena por bytes (canônicos já vêm quase ordenados) */
    for (int i = 1; i < n; i++)
        for (int j = i; j > 0 &&
             apr_texto_compara(lista[j], lista[j - 1]) < 0; j--) {
            AprTexto t = lista[j]; lista[j] = lista[j - 1];
            lista[j - 1] = t;
        }
    AprTexto r = apr_texto_reter(lista[0]);
    for (int i = 1; i < n; i++) {
        AprTexto junto = apr_concatena(r, (AprTexto){" ou ", 4});
        apr_texto_soltar(r);
        r = apr_concatena(junto, lista[i]);
        apr_texto_soltar(junto);
    }
    return r;
}
/* estado: 0 canônico, 1 fora (detalhe=sugestão ou vazio), 2 ambíguo */
static int apr_canonicaliza(AprTexto digitado,
                            const AprVocabEntrada *vocab, int nvocab,
                            AprTexto *canonico, AprTexto *detalhe) {
    char *alvo = apr_normaliza_termo(digitado);
    AprTexto *achados = apr_aloca_versao(sizeof(AprTexto) *
                                  (size_t)(nvocab ? nvocab : 1));
    int n = 0;
    for (int i = 0; i < nvocab; i++)
        if (strcmp(vocab[i].forma, alvo) == 0 &&
            !apr_canonico_na_lista(achados, n, vocab[i].canonico))
            achados[n++] = vocab[i].canonico;
    if (n == 1) { *canonico = achados[0];
        apr_libera_versao(achados); apr_libera_versao(alvo);
        return 0; }
    if (n > 1) { *detalhe = apr_junta_ou(achados, n);
        apr_libera_versao(achados); apr_libera_versao(alvo);
        return 2; }
    size_t tam = strlen(alvo);
    if (tam >= 3) {
        n = 0;
        for (int i = 0; i < nvocab; i++)
            if (vocab[i].origem != 2 &&
                strncmp(vocab[i].forma, alvo, tam) == 0 &&
                strcmp(vocab[i].forma, alvo) != 0 &&
                !apr_canonico_na_lista(achados, n, vocab[i].canonico))
                achados[n++] = vocab[i].canonico;
        if (n == 1) { *canonico = achados[0];
            apr_libera_versao(achados); apr_libera_versao(alvo);
            return 0; }
        if (n > 1) { *detalhe = apr_junta_ou(achados, n);
            apr_libera_versao(achados); apr_libera_versao(alvo);
            return 2; }
    }
    AprTexto melhor = {"", 0}; int melhor_distancia = -1;
    for (int i = 0; i < nvocab; i++) {
        if (vocab[i].origem != 0) continue;
        int d = apr_distancia(alvo, vocab[i].forma);
        if (melhor_distancia < 0 || d < melhor_distancia ||
            (d == melhor_distancia &&
             apr_texto_compara(vocab[i].canonico, melhor) < 0)) {
            melhor = vocab[i].canonico; melhor_distancia = d;
        }
    }
    int limite = (int)tam / 3; if (limite < 2) limite = 2;
    *detalhe = (melhor_distancia >= 0 && melhor_distancia <= limite)
        ? melhor : (AprTexto){"", 0};
    apr_libera_versao(achados); apr_libera_versao(alvo);
    return 1;
}
static AprRestricao apr_restringir_vocabulario(
        AprListaTexto argumentos, const AprVocabEntrada *vocab,
        int nvocab) {
    AprRestricao r = {0, {NULL, 0}, {"", 0}, {"", 0}};
    AprTexto *saida = apr_aloca_versao(sizeof(AprTexto) *
        (size_t)(argumentos.quantidade ? argumentos.quantidade : 1));
    for (int64_t i = 0; i < argumentos.quantidade; i++) {
        AprTexto arg = apr_texto_plano(
            apr_arb_Lista_Texto_item_em(argumentos, i));
        const char *igual = memchr(arg.dados, '=', (size_t)arg.tamanho);
        if (igual) {
            AprTexto chave = {arg.dados, igual - arg.dados, NULL};
            AprTexto valor = {igual + 1,
                              arg.tamanho - (igual - arg.dados) - 1,
                              NULL};
            AprTexto canonica, detalhe;
            int estado = apr_canonicaliza(chave, vocab, nvocab,
                                          &canonica, &detalhe);
            if (estado != 0) {
                r.estado = estado;
                r.digitado = apr_texto_fatia_copia(chave.dados,
                                                   chave.tamanho);
                r.detalhe = detalhe;
                for (int64_t j = 0; j < i; j++)
                    apr_texto_soltar(saida[j]);
                apr_libera_versao(saida);
                return r;
            }
            AprTexto valor_canonico, detalhe_valor;
            int estado_valor = apr_canonicaliza(valor, vocab, nvocab,
                                                &valor_canonico,
                                                &detalhe_valor);
            if (estado_valor == 2) {
                r.estado = 2;
                r.digitado = apr_texto_fatia_copia(valor.dados,
                                                   valor.tamanho);
                r.detalhe = detalhe_valor;
                for (int64_t j = 0; j < i; j++)
                    apr_texto_soltar(saida[j]);
                apr_libera_versao(saida);
                return r;
            }
            if (estado_valor == 1) apr_texto_soltar(detalhe_valor);
            AprTexto junto = apr_concatena(canonica,
                                           (AprTexto){"=", 1});
            saida[i] = apr_concatena(junto, estado_valor == 0
                                     ? valor_canonico : valor);
            apr_texto_soltar(junto);
        } else {
            AprTexto canonico, detalhe;
            int estado = apr_canonicaliza(arg, vocab, nvocab,
                                          &canonico, &detalhe);
            if (estado != 0) {
                r.estado = estado;
                r.digitado = apr_texto_fatia_copia(arg.dados,
                                                   arg.tamanho);
                r.detalhe = detalhe;
                for (int64_t j = 0; j < i; j++)
                    apr_texto_soltar(saida[j]);
                apr_libera_versao(saida);
                return r;
            }
            saida[i] = apr_texto_reter(canonico);
        }
    }
    r.lista = apr_arb_Lista_Texto_de_array(saida, argumentos.quantidade);
    apr_libera_versao(saida);
    return r;
}

/* Inteiro.analisar / Decimal.analisar (fatia 6): mesma semântica do
   interpretador. estado: 0 certo, 1 FormatoInválido, 2 ForaDoIntervalo */
typedef struct { int estado; int64_t inteiro; AprDecimal decimal;
                 double flutuante; } AprAnalise;
static bool apr_espaco_simples(char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r';
}
static AprAnalise apr_inteiro_analisar(AprTexto t) {
    t = apr_texto_plano(t);
    AprAnalise r = {1, 0, {0, 0, false}, 0};
    if (t.tamanho == 0 || apr_espaco_simples(t.dados[0]) ||
        apr_espaco_simples(t.dados[t.tamanho - 1])) return r;
    int64_t i = 0; bool neg = false;
    if (t.dados[i] == '+' || t.dados[i] == '-') neg = t.dados[i++] == '-';
    if (i >= t.tamanho) return r;
    unsigned __int128 v = 0; bool grande = false;
    for (; i < t.tamanho; i++) {
        if (t.dados[i] < '0' || t.dados[i] > '9') return r;
        v = v * 10 + (unsigned)(t.dados[i] - '0');
        if (v > (unsigned __int128)INT64_MAX + 1) grande = true;
    }
    if (grande || (!neg && v > (unsigned __int128)INT64_MAX)) {
        r.estado = 2; return r;
    }
    r.estado = 0;
    r.inteiro = neg ? (v == (unsigned __int128)INT64_MAX + 1
                           ? INT64_MIN : -(int64_t)v)
                    : (int64_t)v;
    return r;
}
static AprAnalise apr_decimal_analisar_nucleo(AprTexto t) {
    t = apr_texto_plano(t);
    AprAnalise r = {1, 0, {0, 0, false}, 0};
    if (t.tamanho == 0 || apr_espaco_simples(t.dados[0]) ||
        apr_espaco_simples(t.dados[t.tamanho - 1])) return r;
    int64_t i = 0; bool neg = false;
    if (t.dados[i] == '+' || t.dados[i] == '-') neg = t.dados[i++] == '-';
    bool tem_virgula = false;
    for (int64_t j = i; j < t.tamanho; j++)
        if (t.dados[j] == ',') tem_virgula = true;
    char digitos[512]; int nd = 0; int32_t escala = 0;
    bool algum_digito = false;
    if (tem_virgula) {
        /* [+-]?(\d{1,3}(\.\d{3})+|\d+)(,\d*)? */
        int64_t ini = i;
        while (i < t.tamanho && t.dados[i] >= '0' && t.dados[i] <= '9') {
            if (nd < 500) digitos[nd++] = t.dados[i];
            i++; algum_digito = true;
        }
        if (!algum_digito) return r;
        if (i < t.tamanho && t.dados[i] == '.') {
            if (i - ini > 3) return r;
            while (i < t.tamanho && t.dados[i] == '.') {
                i++;
                int grupo = 0;
                while (i < t.tamanho && t.dados[i] >= '0' &&
                       t.dados[i] <= '9' && grupo < 3) {
                    if (nd < 500) digitos[nd++] = t.dados[i];
                    i++; grupo++;
                }
                if (grupo != 3) return r;
                if (i < t.tamanho && t.dados[i] >= '0' &&
                    t.dados[i] <= '9') return r;
            }
        }
        if (i < t.tamanho && t.dados[i] == ',') {
            i++;
            while (i < t.tamanho && t.dados[i] >= '0' &&
                   t.dados[i] <= '9') {
                if (nd < 500) digitos[nd++] = t.dados[i];
                i++; escala++;
            }
        }
        if (i != t.tamanho) return r;
    } else {
        /* [+-]?(\d+(\.\d*)?|\.\d+) */
        while (i < t.tamanho && t.dados[i] >= '0' && t.dados[i] <= '9') {
            if (nd < 500) digitos[nd++] = t.dados[i];
            i++; algum_digito = true;
        }
        if (i < t.tamanho && t.dados[i] == '.') {
            i++;
            while (i < t.tamanho && t.dados[i] >= '0' &&
                   t.dados[i] <= '9') {
                if (nd < 500) digitos[nd++] = t.dados[i];
                i++; escala++; algum_digito = true;
            }
        }
        if (!algum_digito || i != t.tamanho) return r;
    }
    int significativos = nd;
    while (significativos > 1 && digitos[nd - significativos] == '0')
        significativos--;
    if (significativos > 38) { r.estado = 2; return r; }
    bool zero = true;
    for (int j = 0; j < nd; j++) if (digitos[j] != '0') zero = false;
    r.estado = 0;
    r.decimal = apr_decimal_de_digitos(neg, digitos, nd, escala,
                                       neg && zero);
    return r;
}

/* Decimal.analisar falando português (fatia 7): 10% dividido por
   100, R$ 1.500 com milhar, 64 milhões com escala e concordância,
   10 por cento. Mesma semântica do interpretador. */
static bool apr_termina_com(AprTexto t, const char *sufixo) {
    t = apr_texto_plano(t);
    size_t n = strlen(sufixo);
    return t.tamanho >= (int64_t)n &&
        memcmp(t.dados + t.tamanho - (int64_t)n, sufixo, n) == 0;
}
static AprAnalise apr_decimal_analisar(AprTexto t) {
    t = apr_texto_plano(t);
    AprAnalise r = {1, 0, {0, 0, false}, 0};
    if (t.tamanho == 0 || apr_espaco_simples(t.dados[0]) ||
        apr_espaco_simples(t.dados[t.tamanho - 1])) return r;
    AprTexto trabalho = t;
    bool percentual = false, moeda = false;
    if (apr_termina_com(trabalho, "%")) {
        percentual = true; trabalho.tamanho--;
        while (trabalho.tamanho > 0 &&
               trabalho.dados[trabalho.tamanho - 1] == ' ')
            trabalho.tamanho--;
    } else if (apr_termina_com(trabalho, " por cento")) {
        percentual = true;
        trabalho.tamanho -= (int64_t)strlen(" por cento");
        while (trabalho.tamanho > 0 &&
               trabalho.dados[trabalho.tamanho - 1] == ' ')
            trabalho.tamanho--;
    }
    if (trabalho.tamanho >= 2 && trabalho.dados[0] == 'R' &&
        trabalho.dados[1] == '$') {
        moeda = true;
        trabalho.dados += 2; trabalho.tamanho -= 2;
        while (trabalho.tamanho > 0 && trabalho.dados[0] == ' ') {
            trabalho.dados++; trabalho.tamanho--;
        }
        if (trabalho.tamanho == 0) return r;
    }
    static const struct { const char *palavra; int expoente;
                          bool singular; } escalas[] = {
        {"mil", 3, false},
        {"milh\xc3\xa3o", 6, true}, {"milhoes", 6, false},
        {"milh\xc3\xb5" "es", 6, false},
        {"bilh\xc3\xa3o", 9, true}, {"bilhoes", 9, false},
        {"bilh\xc3\xb5" "es", 9, false},
        {"trilh\xc3\xa3o", 12, true}, {"trilhoes", 12, false},
        {"trilh\xc3\xb5" "es", 12, false},
        {"milhao", 6, true}, {"bilhao", 9, true},
        {"trilhao", 12, true},
    };
    int expoente = 0; bool tem_escala = false, escala_singular = false;
    /* última palavra depois de espaço pode ser escala */
    int64_t espaco = -1;
    for (int64_t i = trabalho.tamanho - 1; i >= 0; i--)
        if (trabalho.dados[i] == ' ') { espaco = i; break; }
    AprTexto nucleo = trabalho;
    if (espaco > 0) {
        AprTexto palavra = {trabalho.dados + espaco + 1,
                            trabalho.tamanho - espaco - 1, NULL};
        for (size_t i = 0; i < sizeof(escalas) / sizeof(escalas[0]); i++) {
            size_t n = strlen(escalas[i].palavra);
            if (palavra.tamanho == (int64_t)n &&
                memcmp(palavra.dados, escalas[i].palavra, n) == 0) {
                expoente = escalas[i].expoente;
                escala_singular = escalas[i].singular;
                tem_escala = true;
                nucleo.tamanho = espaco;
                break;
            }
        }
    }
    /* sublinhado do literal vira vírgula; moeda sem vírgula com
       ponto de milhar perde os pontos (R$ 1.500 é mil e quinhentos) */
    char *copia = NULL;
    bool tem_virgula = memchr(nucleo.dados, ',', (size_t)nucleo.tamanho)
        != NULL;
    bool tem_sublinhado = memchr(nucleo.dados, '_',
                                 (size_t)nucleo.tamanho) != NULL;
    if (tem_sublinhado || (moeda && !tem_virgula &&
        memchr(nucleo.dados, '.', (size_t)nucleo.tamanho) != NULL)) {
        copia = apr_aloca_versao((size_t)nucleo.tamanho + 1);
        int64_t n = 0;
        for (int64_t i = 0; i < nucleo.tamanho; i++) {
            char c = nucleo.dados[i];
            if (c == '_') copia[n++] = ',';
            else if (c == '.' && moeda && !tem_virgula &&
                     !tem_sublinhado) {
                /* só some se grupo de milhar: 3 dígitos depois */
                bool grupo = i + 3 < nucleo.tamanho &&
                    nucleo.dados[i + 1] >= '0' &&
                    nucleo.dados[i + 1] <= '9' &&
                    nucleo.dados[i + 2] >= '0' &&
                    nucleo.dados[i + 2] <= '9' &&
                    nucleo.dados[i + 3] >= '0' &&
                    nucleo.dados[i + 3] <= '9' &&
                    (i + 4 == nucleo.tamanho ||
                     nucleo.dados[i + 4] == '.');
                if (!grupo) copia[n++] = c;
            } else copia[n++] = c;
        }
        copia[n] = 0;
        nucleo = (AprTexto){copia, n};
    }
    AprAnalise base = apr_decimal_analisar_nucleo(nucleo);
    apr_libera_versao(copia);
    if (base.estado != 0) return base;
    if (tem_escala && expoente != 3) {
        /* concordância: singular com 0 < |mantissa| <= 1 */
        AprDecimal m = base.decimal;
        bool ate_um = m.mantissa != 0 &&
            apr_compara_d(m, (AprDecimal){1, 0, false}) <= 0 &&
            apr_compara_d(m, (AprDecimal){-1, 0, false}) >= 0;
        if (ate_um != escala_singular) return r;
    }
    base.decimal.escala -= expoente;
    if (percentual) base.decimal.escala += 2;
    return base;
}
/* Decimal.para_percentual (fatia 7): razão como percentual falado;
   grande sai em escala (64 milhões por cento), sem fileira de zeros */

/* Flutuante.analisar (fatia 15A): mesma gramática do interpretador
   — sinal opcional, dígitos com vírgula ou ponto decimal, expoente
   opcional; sem espaço nas pontas, sem inf/nan/sublinhado.
   Magnitude que vira infinito é ForaDoIntervalo; underflow para
   zero é aceito, como no interpretador. */
static AprAnalise apr_flutuante_analisar(AprTexto t) {
    t = apr_texto_plano(t);
    AprAnalise r = {1, 0, {0, 0, false}, 0};
    int64_t i = 0, n = t.tamanho;
    if (i < n && (t.dados[i] == '+' || t.dados[i] == '-')) i++;
    int64_t digitos = 0;
    while (i < n && t.dados[i] >= '0' && t.dados[i] <= '9') {
        i++; digitos++;
    }
    if (i < n && (t.dados[i] == ',' || t.dados[i] == '.')) {
        i++;
        while (i < n && t.dados[i] >= '0' && t.dados[i] <= '9') {
            i++; digitos++;
        }
    }
    if (digitos == 0) return r;
    if (i < n && (t.dados[i] == 'e' || t.dados[i] == 'E')) {
        i++;
        if (i < n && (t.dados[i] == '+' || t.dados[i] == '-')) i++;
        int64_t expoente_digitos = 0;
        while (i < n && t.dados[i] >= '0' && t.dados[i] <= '9') {
            i++; expoente_digitos++;
        }
        if (expoente_digitos == 0) return r;
    }
    if (i != n) return r;
    char *copia = apr_aloca_versao((size_t)n + 1);
    for (int64_t k = 0; k < n; k++)
        copia[k] = t.dados[k] == ',' ? '.' : t.dados[k];
    copia[n] = 0;
    double v = strtod(copia, NULL);
    apr_libera_versao(copia);
    if (isinf(v)) { r.estado = 2; return r; }
    r.estado = 0;
    r.flutuante = v;
    return r;
}
static AprTexto apr_decimal_para_percentual(AprDecimal d) {
    AprDecimal pontos = d;
    pontos.escala -= 2;
    while (pontos.mantissa != 0 && pontos.mantissa % 10 == 0 &&
           pontos.escala > 0) {
        pontos.mantissa /= 10; pontos.escala--;
    }
    AprTexto texto_dono = apr_decimal_para_texto(pontos);
    AprTexto texto = apr_texto_plano(texto_dono);
    bool negativo = texto.tamanho > 0 && texto.dados[0] == '-';
    /* magnitude >= 10000 e integral: tenta escala */
    bool integral = memchr(texto.dados, ',', (size_t)texto.tamanho)
        == NULL;
    int64_t ini = negativo ? 1 : 0;
    int64_t ndig = texto.tamanho - ini;
    if (integral && ndig >= 5) {
        static const struct { int expoente; const char *singular;
                              const char *plural; } escalas[] = {
            {12, "trilh\xc3\xa3o", "trilh\xc3\xb5" "es"},
            {9, "bilh\xc3\xa3o", "bilh\xc3\xb5" "es"},
            {6, "milh\xc3\xa3o", "milh\xc3\xb5" "es"},
            {3, "mil", "mil"},
        };
        for (size_t e = 0; e < sizeof(escalas) / sizeof(escalas[0]); e++) {
            int expoente = escalas[e].expoente;
            int64_t casas_mantissa = ndig - expoente;
            if (casas_mantissa < 1) continue;
            if (casas_mantissa > 3 && expoente != 12) continue;
            /* fração da mantissa: dígitos depois das casas inteiras,
               no máximo 3 casas significativas */
            int64_t fracao_ini = ini + casas_mantissa;
            int64_t fracao_fim = texto.tamanho;
            while (fracao_fim > fracao_ini &&
                   texto.dados[fracao_fim - 1] == '0') fracao_fim--;
            if (fracao_fim - fracao_ini > 3) continue;
            char buf[256];
            char *p = buf;
            if (negativo) *p++ = '-';
            memcpy(p, texto.dados + ini, (size_t)casas_mantissa);
            p += casas_mantissa;
            if (fracao_fim > fracao_ini) {
                *p++ = '_';
                memcpy(p, texto.dados + fracao_ini,
                       (size_t)(fracao_fim - fracao_ini));
                p += fracao_fim - fracao_ini;
            }
            bool singular = casas_mantissa == 1 &&
                texto.dados[ini] == '1' && fracao_fim == fracao_ini;
            p += sprintf(p, " %s por cento", singular
                         ? escalas[e].singular : escalas[e].plural);
            int64_t n = p - buf;
            char *saida = apr_aloca_versao((size_t)n + 1);
            memcpy(saida, buf, (size_t)n + 1);
            apr_texto_soltar(texto_dono);
            return (AprTexto){saida, n, NULL, {0, 0}, true, apr_contador_novo()};
        }
    }
    /* pequeno: milhar com ponto no inteiro + % */
    const char *virgula = memchr(texto.dados, ',',
                                 (size_t)texto.tamanho);
    int64_t fim_inteiro = virgula ? virgula - texto.dados
                                  : texto.tamanho;
    char buf[256]; char *p = buf;
    if (negativo) *p++ = '-';
    int64_t digitos = fim_inteiro - ini;
    for (int64_t i = 0; i < digitos; i++) {
        if (i > 0 && (digitos - i) % 3 == 0) *p++ = '.';
        *p++ = texto.dados[ini + i];
    }
    if (virgula) {
        int64_t resto = texto.tamanho - fim_inteiro;
        memcpy(p, virgula, (size_t)resto); p += resto;
    }
    *p++ = '%'; *p = 0;
    int64_t n = p - buf;
    char *saida = apr_aloca_versao((size_t)n + 1);
    memcpy(saida, buf, (size_t)n + 1);
    apr_texto_soltar(texto_dono);
    return (AprTexto){saida, n, NULL, {0, 0}, true, apr_contador_novo()};
}

static void apr_diario_registrar(AprTexto t) {
    t = apr_texto_plano(t);
    fwrite(t.dados, 1, (size_t)t.tamanho, stdout);
    putchar('\n');
}
static void apr_diario_avisar(AprTexto t) {
    t = apr_texto_plano(t);
    fputs("aviso: ", stdout);
    fwrite(t.dados, 1, (size_t)t.tamanho, stdout);
    putchar('\n');
}

/* Fatia 15C — cor, tela e arquivo. Canal canônico Inteiro
   0-255 (PNG 8 bits), mistura em double, arredondamento
   meio-para-cima, ângulo em radiano, y para baixo. Forma com
   antisserrilhamento por cobertura em superamostragem fixa
   4x4, composição alfa sobre o já pintado, recorte silencioso
   fora da tela. Desenhar copia os pontos uma vez (montador em
   lote) e pinta só a caixa da forma. Valor com monte (Octetos,
   Imagem, Gradiente, capacidade com estado) carrega contagem
   na árvore e bilhete nulo no trem-bala, como Lista/Texto. */
#include <errno.h>
#include <dirent.h>
#include <sys/stat.h>
#include <zlib.h>

typedef struct { int64_t vermelho; int64_t verde; int64_t azul;
                 int64_t alfa; } AprCor;
typedef struct { double posicao; AprCor cor; } AprParada;
typedef struct { bool radial; AprParada *paradas;
                 int64_t quantidade; int64_t *referencias; }
    AprGradiente;
typedef struct { double x; double y; } AprPonto;
typedef struct { double x; double y; } AprVetor;
typedef struct { double a; double b; double c; double d;
                 double e; double f; } AprTransformacao;
typedef struct { int64_t largura; int64_t altura;
                 uint8_t *dados; int64_t *referencias; } AprImagem;
typedef struct { int64_t semente; } AprRuido;
typedef struct { int64_t modo; } AprMistura;
typedef struct { AprVetor direcao; AprCor cor;
                 double intensidade; } AprLuz;
typedef struct { AprCor cor_base; double rugosidade;
                 double metalicidade; double relevo;
                 double iridescencia;
                 /* fatia 19: material físico */
                 double transmissao; double subsuperficie;
                 double anisotropia; } AprMaterial;
typedef struct { AprImagem imagem; } AprMontador;
/* Fatia 18 — construtor nosso: cena como dado, traçador de
   raios próprio. Geometria, superfície (material + textura
   procedural), luz, sombra projetada, rebote de reflexo e
   câmera traduzidos do código de baixo para a nossa língua. */
typedef struct { double x; double y; double z; } AprPonto3;
typedef struct { double x; double y; double z; } AprVetor3;
typedef struct { int64_t modo; AprCor cor1; AprCor cor2;
                 double escala; int64_t semente; } AprTextura;
typedef struct { AprMaterial material; AprTextura textura; }
    AprSuperficie;
typedef struct AprForma3 AprForma3;
struct AprForma3 { int64_t tipo; AprPonto3 a; AprPonto3 b;
                 AprPonto3 c; AprVetor3 v; double raio;
                 double altura; AprSuperficie superficie;
                 /* fatia 19: malha, grupo e objeto transformável */
                 AprForma3 *filhos; int64_t qtd_filhos;
                 AprPonto3 *vertices; AprVetor3 *normais;
                 int64_t *indices; int64_t qtd_vertices;
                 int64_t qtd_indices; AprVetor3 rotacao;
                 AprVetor3 escala; };
typedef struct { int64_t tipo; AprPonto3 posicao;
                 AprVetor3 direcao; AprCor cor;
                 double intensidade; double raio; } AprLuz3;
typedef struct { AprPonto3 posicao; AprPonto3 olhar;
                 AprVetor3 cima; double campo;
                 double abertura; double foco; } AprCamera;
typedef struct { AprCor fundo; AprForma3 *formas;
                 int64_t qtd_formas; AprLuz3 *luzes;
                 int64_t qtd_luzes; int64_t *referencias; }
    AprCena;
/* fatia 20: vídeo nosso — quadros + ritmo como dado */
typedef struct { AprImagem *quadros; int64_t qtd_quadros;
                 int64_t quadros_por_segundo;
                 int64_t *referencias; } AprVideo;
static void apr_soltar_imagem(AprImagem v);
static AprImagem apr_reter_imagem(AprImagem v);

static inline AprPonto3 apr_reter_ponto3(AprPonto3 v) { return v; }
static inline void apr_soltar_ponto3(AprPonto3 v) { (void)v; }
static inline AprVetor3 apr_reter_vetor3(AprVetor3 v) { return v; }
static inline void apr_soltar_vetor3(AprVetor3 v) { (void)v; }
static inline AprTextura apr_reter_textura(AprTextura v) { return v; }
static inline void apr_soltar_textura(AprTextura v) { (void)v; }
static inline AprSuperficie apr_reter_superficie(AprSuperficie v) {
    return v;
}
static inline void apr_soltar_superficie(AprSuperficie v) { (void)v; }
static inline AprForma3 apr_reter_forma3(AprForma3 v) { return v; }
static inline void apr_soltar_forma3(AprForma3 v) { (void)v; }
static inline AprLuz3 apr_reter_luz3(AprLuz3 v) { return v; }
static inline void apr_soltar_luz3(AprLuz3 v) { (void)v; }
static inline AprCamera apr_reter_camera(AprCamera v) { return v; }
static inline void apr_soltar_camera(AprCamera v) { (void)v; }
static AprCena apr_reter_cena(AprCena v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_cena(AprCena v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    apr_libera_versao(v.formas);
    apr_libera_versao(v.luzes);
    apr_libera_versao(v.referencias);
}
static AprVideo apr_reter_video(AprVideo v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_video(AprVideo v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    for (int64_t i = 0; i < v.qtd_quadros; i++)
        apr_soltar_imagem(v.quadros[i]);
    apr_libera_versao(v.quadros);
    apr_libera_versao(v.referencias);
}

typedef struct { uint8_t *dados; int64_t quantidade;
                 int64_t *referencias; } AprOctetos;
/* fatia 22 (7.15): fonte TTF verdadeira como dado */
typedef struct { AprOctetos octetos; } AprFonte;
typedef struct { int estado; AprFonte fonte; AprTexto detalhe; }
    AprResultadoFonte;
typedef struct { int estado; AprCor cor; } AprResultadoCor;
typedef struct { int estado; AprOctetos octetos; int64_t numero; }
    AprResultadoOctetos;
typedef struct { bool algum; int64_t valor; } AprOpcionalInteiro;
typedef struct { bool algum; AprCor cor; } AprOpcionalCor;
typedef struct { bool algum; AprTransformacao valor; }
    AprOpcionalTransformacao;
typedef struct { int estado; AprTexto texto; } AprResultadoTexto;
typedef struct { int estado; int64_t valor; }
    AprResultadoInteiroConta;

static inline AprCor apr_reter_cor(AprCor v) { return v; }
static inline void apr_soltar_cor(AprCor v) { (void)v; }
static inline AprParada apr_reter_parada(AprParada v) { return v; }
static inline void apr_soltar_parada(AprParada v) { (void)v; }
static inline AprPonto apr_reter_ponto(AprPonto v) { return v; }
static inline void apr_soltar_ponto(AprPonto v) { (void)v; }
static inline AprVetor apr_reter_vetor(AprVetor v) { return v; }
static inline void apr_soltar_vetor(AprVetor v) { (void)v; }
static inline AprTransformacao apr_reter_transformacao(
        AprTransformacao v) { return v; }
static inline void apr_soltar_transformacao(AprTransformacao v) {
    (void)v;
}
static inline AprRuido apr_reter_ruido(AprRuido v) { return v; }
static inline void apr_soltar_ruido(AprRuido v) { (void)v; }
static inline AprMistura apr_reter_mistura(AprMistura v) { return v; }
static inline void apr_soltar_mistura(AprMistura v) { (void)v; }
static inline AprLuz apr_reter_luz(AprLuz v) { return v; }
static inline void apr_soltar_luz(AprLuz v) { (void)v; }
static inline AprMaterial apr_reter_material(AprMaterial v) {
    return v;
}
static inline void apr_soltar_material(AprMaterial v) { (void)v; }

static int64_t apr_limita_canal(int64_t n) {
    return n < 0 ? 0 : n > 255 ? 255 : n;
}
static int64_t apr_canal_de_flutuante(double v) {
    return apr_limita_canal((int64_t)floor(v * 255.0 + 0.5));
}
static double apr_parte_presa(double parte) {
    if (isnan(parte)) return 0.0;
    return parte < 0.0 ? 0.0 : parte > 1.0 ? 1.0 : parte;
}
static AprCor apr_cor_rgba(int64_t r, int64_t g, int64_t b,
                           int64_t a) {
    return (AprCor){apr_limita_canal(r), apr_limita_canal(g),
                    apr_limita_canal(b), apr_limita_canal(a)};
}
static AprCor apr_cor_rgb(int64_t r, int64_t g, int64_t b) {
    return apr_cor_rgba(r, g, b, 255);
}
static AprCor apr_cor_sobre(AprCor frente, AprCor fundo) {
    double af = frente.alfa / 255.0;
    double ab = fundo.alfa / 255.0;
    double ao = af + ab * (1.0 - af);
    if (ao == 0.0) return (AprCor){0, 0, 0, 0};
    int64_t cf[3] = {frente.vermelho, frente.verde, frente.azul};
    int64_t cb[3] = {fundo.vermelho, fundo.verde, fundo.azul};
    int64_t saida[3];
    for (int i = 0; i < 3; i++)
        saida[i] = apr_canal_de_flutuante(
            (cf[i] / 255.0 * af + cb[i] / 255.0 * ab * (1.0 - af)) /
            ao);
    return (AprCor){saida[0], saida[1], saida[2],
                    apr_canal_de_flutuante(ao)};
}
static AprCor apr_cor_com_alfa(AprCor cor, int64_t alfa) {
    cor.alfa = apr_limita_canal(alfa);
    return cor;
}
static AprCor apr_cor_interpolar(AprCor a, AprCor b, double parte) {
    parte = apr_parte_presa(parte);
    int64_t ca[4] = {a.vermelho, a.verde, a.azul, a.alfa};
    int64_t cb[4] = {b.vermelho, b.verde, b.azul, b.alfa};
    int64_t saida[4];
    for (int i = 0; i < 4; i++)
        saida[i] = apr_limita_canal((int64_t)floor(
            ca[i] + (cb[i] - ca[i]) * parte + 0.5));
    return (AprCor){saida[0], saida[1], saida[2], saida[3]};
}
static bool apr_cor_igual(AprCor a, AprCor b) {
    return a.vermelho == b.vermelho && a.verde == b.verde &&
           a.azul == b.azul && a.alfa == b.alfa;
}
static uint64_t apr_selo_cor(AprCor v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)v.vermelho);
    selo = apr_selo_mistura(selo, (uint64_t)v.verde);
    selo = apr_selo_mistura(selo, (uint64_t)v.azul);
    return apr_selo_mistura(selo, (uint64_t)v.alfa);
}
static AprTexto apr_texto_copia_bytes(const char *dados,
                                      int64_t tamanho) {
    char *copia = apr_aloca_versao((size_t)tamanho + 1);
    memcpy(copia, dados, (size_t)tamanho);
    copia[tamanho] = 0;
    return (AprTexto){copia, tamanho, NULL, {0, 0}, true,
                      apr_contador_novo()};
}
static AprTexto apr_cor_para_hexadecimal(AprCor cor) {
    char buf[16];
    snprintf(buf, sizeof buf, "#%02llX%02llX%02llX%02llX",
             (long long)cor.vermelho, (long long)cor.verde,
             (long long)cor.azul, (long long)cor.alfa);
    return apr_texto_copia_bytes(buf, 9);
}
static int apr_digito_hex(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}
static AprResultadoCor apr_cor_de_hexadecimal(AprTexto texto) {
    AprTexto plano = apr_texto_plano(texto);
    AprResultadoCor r = {1, {0, 0, 0, 0}};
    if ((plano.tamanho != 7 && plano.tamanho != 9) ||
        plano.dados[0] != '#')
        return r;
    int64_t canais[4] = {0, 0, 0, 255};
    for (int i = 0; i < (plano.tamanho - 1) / 2; i++) {
        int alto = apr_digito_hex(plano.dados[1 + i * 2]);
        int baixo = apr_digito_hex(plano.dados[2 + i * 2]);
        if (alto < 0 || baixo < 0) return r;
        canais[i] = alto * 16 + baixo;
    }
    r.estado = 0;
    r.cor = (AprCor){canais[0], canais[1], canais[2], canais[3]};
    return r;
}
static AprTexto apr_cor_mostra(AprCor v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Cor.rgba(", 9},
        apr_inteiro_para_texto(v.vermelho));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.verde));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.azul));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.alfa));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static bool apr_parada_igual(AprParada a, AprParada b) {
    return a.posicao == b.posicao && apr_cor_igual(a.cor, b.cor);
}
static uint64_t apr_selo_parada(AprParada v) {
    return apr_selo_mistura(apr_selo_flutuante(v.posicao),
                            apr_selo_cor(v.cor));
}
static AprTexto apr_parada_mostra(AprParada v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Parada.de(", 10},
        apr_flutuante_para_texto(v.posicao));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_cor_mostra(v.cor));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}

/* Gradiente: paradas ordenadas (estável) com posição presa. */
static AprGradiente apr_gradiente_de_paradas_array(
        bool radial, const AprParada *paradas, int64_t quantidade) {
    AprGradiente g;
    g.radial = radial;
    g.quantidade = quantidade;
    g.paradas = apr_aloca_versao(sizeof(AprParada) *
                                 (size_t)(quantidade ? quantidade : 1));
    for (int64_t i = 0; i < quantidade; i++) {
        g.paradas[i] = paradas[i];
        g.paradas[i].posicao =
            apr_parte_presa(g.paradas[i].posicao);
    }
    for (int64_t i = 1; i < quantidade; i++) {
        AprParada atual = g.paradas[i];
        int64_t j = i - 1;
        while (j >= 0 && g.paradas[j].posicao > atual.posicao) {
            g.paradas[j + 1] = g.paradas[j];
            j--;
        }
        g.paradas[j + 1] = atual;
    }
    g.referencias = apr_contador_novo();
    return g;
}
static AprGradiente apr_gradiente_linear(AprCor de, AprCor para) {
    AprParada paradas[2] = {{0.0, de}, {1.0, para}};
    return apr_gradiente_de_paradas_array(false, paradas, 2);
}
static AprGradiente apr_gradiente_radial(AprCor de, AprCor para) {
    AprParada paradas[2] = {{0.0, de}, {1.0, para}};
    return apr_gradiente_de_paradas_array(true, paradas, 2);
}
static AprGradiente apr_reter_gradiente(AprGradiente v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_gradiente(AprGradiente v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    apr_libera_versao(v.paradas);
    apr_libera_versao(v.referencias);
}
static AprCor apr_gradiente_cor_em(AprGradiente g, double parte) {
    if (g.quantidade == 0) return (AprCor){0, 0, 0, 0};
    parte = apr_parte_presa(parte);
    if (parte < g.paradas[0].posicao) return g.paradas[0].cor;
    if (parte >= g.paradas[g.quantidade - 1].posicao)
        return g.paradas[g.quantidade - 1].cor;
    for (int64_t i = 0; i + 1 < g.quantidade; i++) {
        AprParada a = g.paradas[i], b = g.paradas[i + 1];
        if (a.posicao <= parte && parte < b.posicao) {
            double local = (parte - a.posicao) /
                           (b.posicao - a.posicao);
            return apr_cor_interpolar(a.cor, b.cor, local);
        }
    }
    return g.paradas[g.quantidade - 1].cor;
}
static bool apr_gradiente_igual(AprGradiente a, AprGradiente b) {
    if (a.radial != b.radial || a.quantidade != b.quantidade)
        return false;
    for (int64_t i = 0; i < a.quantidade; i++)
        if (!apr_parada_igual(a.paradas[i], b.paradas[i]))
            return false;
    return true;
}
static uint64_t apr_selo_gradiente(AprGradiente v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     v.radial ? 1 : 0);
    for (int64_t i = 0; i < v.quantidade; i++)
        selo = apr_selo_mistura(selo, apr_selo_parada(v.paradas[i]));
    return selo;
}
static AprTexto apr_gradiente_mostra(AprGradiente v) {
    AprTexto r = v.radial ? (AprTexto){"Gradiente.radial([", 18}
                          : (AprTexto){"Gradiente.linear([", 18};
    r = apr_texto_copia_bytes(r.dados, r.tamanho);
    for (int64_t i = 0; i < v.quantidade; i++) {
        if (i) r = apr_concatena_soltando(r, (AprTexto){", ", 2});
        r = apr_concatena_soltando(r,
                                   apr_parada_mostra(v.paradas[i]));
    }
    return apr_concatena_soltando(r, (AprTexto){"])", 2});
}

/* Ponto, Vetor e Transformação afim. */
static AprPonto apr_ponto_de(double x, double y) {
    return (AprPonto){x, y};
}
static AprVetor apr_vetor_de(double x, double y) {
    return (AprVetor){x, y};
}
static bool apr_ponto_igual(AprPonto a, AprPonto b) {
    return a.x == b.x && a.y == b.y;
}
static bool apr_vetor_igual(AprVetor a, AprVetor b) {
    return a.x == b.x && a.y == b.y;
}
static uint64_t apr_selo_ponto(AprPonto v) {
    return apr_selo_mistura(apr_selo_flutuante(v.x),
                            apr_selo_flutuante(v.y));
}
static uint64_t apr_selo_vetor(AprVetor v) {
    return apr_selo_mistura(apr_selo_flutuante(v.x) ^ 0x9e37ULL,
                            apr_selo_flutuante(v.y));
}
static AprTexto apr_ponto_mostra(AprPonto v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Ponto.de(", 9}, apr_flutuante_para_texto(v.x));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.y));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static AprTexto apr_vetor_mostra(AprVetor v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Vetor.de(", 9}, apr_flutuante_para_texto(v.x));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.y));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static AprPonto apr_ponto_somar(AprPonto p, AprVetor v) {
    return (AprPonto){p.x + v.x, p.y + v.y};
}
static AprVetor apr_ponto_diferenca(AprPonto a, AprPonto b) {
    return (AprVetor){a.x - b.x, a.y - b.y};
}
static double apr_ponto_distancia(AprPonto a, AprPonto b) {
    return hypot(a.x - b.x, a.y - b.y);
}
static AprPonto apr_ponto_interpolar(AprPonto a, AprPonto b,
                                     double parte) {
    return (AprPonto){a.x + (b.x - a.x) * parte,
                      a.y + (b.y - a.y) * parte};
}
static AprVetor apr_vetor_somar(AprVetor a, AprVetor b) {
    return (AprVetor){a.x + b.x, a.y + b.y};
}
static AprVetor apr_vetor_subtrair(AprVetor a, AprVetor b) {
    return (AprVetor){a.x - b.x, a.y - b.y};
}
static AprVetor apr_vetor_escalar(AprVetor v, double fator) {
    return (AprVetor){v.x * fator, v.y * fator};
}
static double apr_vetor_produto_escalar(AprVetor a, AprVetor b) {
    return a.x * b.x + a.y * b.y;
}
static double apr_vetor_comprimento(AprVetor v) {
    return hypot(v.x, v.y);
}
static AprVetor apr_vetor_normalizar(AprVetor v) {
    double norma = hypot(v.x, v.y);
    if (norma == 0.0) return (AprVetor){0.0, 0.0};
    if (!isfinite(norma)) return (AprVetor){NAN, NAN};
    return (AprVetor){v.x / norma, v.y / norma};
}
static AprVetor apr_vetor_girar(AprVetor v, double angulo) {
    double cosseno = cos(angulo), seno = sin(angulo);
    return (AprVetor){v.x * cosseno - v.y * seno,
                      v.x * seno + v.y * cosseno};
}
static double apr_vetor_angulo(AprVetor v) {
    return atan2(v.y, v.x);
}
static AprTransformacao apr_transformacao_identidade(void) {
    return (AprTransformacao){1, 0, 0, 1, 0, 0};
}
static AprTransformacao apr_transformacao_transladar(double dx,
                                                     double dy) {
    return (AprTransformacao){1, 0, 0, 1, dx, dy};
}
static AprTransformacao apr_transformacao_girar(double angulo) {
    double cosseno = cos(angulo), seno = sin(angulo);
    return (AprTransformacao){cosseno, -seno, seno, cosseno, 0, 0};
}
static AprTransformacao apr_transformacao_escalar(double sx,
                                                  double sy) {
    return (AprTransformacao){sx, 0, 0, sy, 0, 0};
}
static AprTransformacao apr_transformacao_cisalhar(double kx,
                                                   double ky) {
    return (AprTransformacao){1, kx, ky, 1, 0, 0};
}
static AprPonto apr_transformacao_aplicar(AprTransformacao t,
                                          AprPonto p) {
    return (AprPonto){t.a * p.x + t.b * p.y + t.e,
                      t.c * p.x + t.d * p.y + t.f};
}
static AprVetor apr_transformacao_aplicar_vetor(AprTransformacao t,
                                                AprVetor v) {
    return (AprVetor){t.a * v.x + t.b * v.y,
                      t.c * v.x + t.d * v.y};
}
static AprTransformacao apr_transformacao_compor(
        AprTransformacao t, AprTransformacao outra) {
    /* t.compor(outra): aplica outra primeiro, depois t */
    return (AprTransformacao){
        t.a * outra.a + t.b * outra.c,
        t.a * outra.b + t.b * outra.d,
        t.c * outra.a + t.d * outra.c,
        t.c * outra.b + t.d * outra.d,
        t.a * outra.e + t.b * outra.f + t.e,
        t.c * outra.e + t.d * outra.f + t.f};
}
static AprOpcionalTransformacao apr_transformacao_inverter(
        AprTransformacao t) {
    double determinante = t.a * t.d - t.b * t.c;
    AprOpcionalTransformacao r = {false, {0, 0, 0, 0, 0, 0}};
    if (determinante == 0.0 || !isfinite(determinante)) return r;
    AprTransformacao inversa = {
        t.d / determinante, -t.b / determinante,
        -t.c / determinante, t.a / determinante, 0, 0};
    AprPonto deslocado = apr_transformacao_aplicar(
        inversa, (AprPonto){t.e, t.f});
    inversa.e = -deslocado.x;
    inversa.f = -deslocado.y;
    r.algum = true;
    r.valor = inversa;
    return r;
}
static bool apr_transformacao_igual(AprTransformacao a,
                                    AprTransformacao b) {
    return a.a == b.a && a.b == b.b && a.c == b.c &&
           a.d == b.d && a.e == b.e && a.f == b.f;
}
static uint64_t apr_selo_transformacao(AprTransformacao v) {
    uint64_t selo = apr_selo_flutuante(v.a);
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.b));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.c));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.d));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.e));
    return apr_selo_mistura(selo, apr_selo_flutuante(v.f));
}
static AprTexto apr_transformacao_mostra(AprTransformacao v) {
    const char *nomes[6] = {"a: ", "b: ", "c: ",
                            "d: ", "e: ", "f: "};
    double valores[6] = {v.a, v.b, v.c, v.d, v.e, v.f};
    AprTexto r = apr_texto_copia_bytes("Transformação { ", 18);
    for (int i = 0; i < 6; i++) {
        if (i) r = apr_concatena_soltando(r, (AprTexto){", ", 2});
        r = apr_concatena_soltando(
            r, (AprTexto){nomes[i], 3});
        r = apr_concatena_soltando(
            r, apr_flutuante_para_texto(valores[i]));
    }
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}

/* Selo determinístico e bits (fatia 15C). */
static uint64_t apr_mistura64(uint64_t z) {
    z = (z ^ (z >> 30)) * UINT64_C(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94D049BB133111EB);
    return z ^ (z >> 31);
}
static int64_t apr_inteiro_selo(int64_t n) {
    return (int64_t)apr_mistura64(
        (uint64_t)n + UINT64_C(0x9E3779B97F4A7C15));
}
static int64_t apr_octetos_selo_bytes(const uint8_t *dados,
                                      int64_t quantidade) {
    uint64_t h = UINT64_C(1469598103934665603);
    for (int64_t i = 0; i < quantidade; i++)
        h = (h ^ dados[i]) * UINT64_C(1099511628211);
    return (int64_t)apr_mistura64(h);
}
static int64_t apr_texto_selo_valor(AprTexto t) {
    AprTexto plano = apr_texto_plano(t);
    return apr_octetos_selo_bytes(
        (const uint8_t *)plano.dados, plano.tamanho);
}
static int64_t apr_inteiro_e_bits(int64_t a, int64_t b) {
    return (int64_t)((uint64_t)a & (uint64_t)b);
}
static int64_t apr_inteiro_ou_bits(int64_t a, int64_t b) {
    return (int64_t)((uint64_t)a | (uint64_t)b);
}
static int64_t apr_inteiro_ou_exclusivo(int64_t a, int64_t b) {
    return (int64_t)((uint64_t)a ^ (uint64_t)b);
}
static int64_t apr_inteiro_inverter_bits(int64_t a) {
    return (int64_t)~(uint64_t)a;
}
static int64_t apr_inteiro_deslocar(int64_t valor,
                                    int64_t quantidade) {
    /* quantidade positiva: esquerda; negativa: direita
       aritmética; fora de -63..63 é definido */
    if (quantidade >= 64) return 0;
    if (quantidade <= -64) return valor < 0 ? -1 : 0;
    if (quantidade >= 0)
        return (int64_t)((uint64_t)valor << quantidade);
    return valor >> (-quantidade);
}

/* Ruído de valor 2D com semente e fBm. */
static AprRuido apr_ruido_com_semente(int64_t semente) {
    return (AprRuido){semente};
}
static double apr_ruido_celula(AprRuido r, int64_t ix, int64_t iy) {
    uint64_t h = (uint64_t)r.semente ^
        ((uint64_t)ix * UINT64_C(0x9E3779B97F4A7C15)) ^
        ((uint64_t)iy * UINT64_C(0xC2B2AE3D27D4EB4F));
    return (double)(apr_mistura64(h) >> 11) *
           (1.0 / 9007199254740992.0);
}
static double apr_ruido_valor2d(AprRuido r, double x, double y) {
    if (!isfinite(x) || !isfinite(y) ||
        fabs(x) >= 4611686018427387904.0 ||
        fabs(y) >= 4611686018427387904.0)
        return 0.0;
    int64_t ix = (int64_t)floor(x);
    int64_t iy = (int64_t)floor(y);
    double fx = x - (double)ix;
    double fy = y - (double)iy;
    double tx = fx * fx * (3.0 - 2.0 * fx);
    double ty = fy * fy * (3.0 - 2.0 * fy);
    double a = apr_ruido_celula(r, ix, iy);
    double b = apr_ruido_celula(r, ix + 1, iy);
    double c = apr_ruido_celula(r, ix, iy + 1);
    double d = apr_ruido_celula(r, ix + 1, iy + 1);
    double cima = a + (b - a) * tx;
    double baixo = c + (d - c) * tx;
    return (cima + (baixo - cima) * ty) * 2.0 - 1.0;
}
static double apr_ruido_fbm(AprRuido r, double x, double y,
                            int64_t oitavas) {
    if (oitavas <= 0) return 0.0;
    if (oitavas > 16) oitavas = 16;
    double soma = 0.0, amplitude = 1.0, total = 0.0;
    double frequencia = 1.0;
    for (int64_t i = 0; i < oitavas; i++) {
        soma += amplitude *
                apr_ruido_valor2d(r, x * frequencia,
                                  y * frequencia);
        total += amplitude;
        amplitude *= 0.5;
        frequencia *= 2.0;
    }
    return soma / total;
}
static bool apr_ruido_igual(AprRuido a, AprRuido b) {
    return a.semente == b.semente;
}
static uint64_t apr_selo_ruido(AprRuido v) {
    return apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.semente);
}
static AprTexto apr_ruido_mostra(AprRuido v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Ruído.com_semente(", 19},
        apr_inteiro_para_texto(v.semente));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}

/* Octetos operável. */
static AprOctetos apr_octetos_de_bytes(const uint8_t *dados,
                                       int64_t quantidade) {
    AprOctetos o;
    o.quantidade = quantidade;
    o.dados = apr_aloca_versao((size_t)(quantidade ? quantidade : 1));
    if (quantidade) memcpy(o.dados, dados, (size_t)quantidade);
    o.referencias = apr_contador_novo();
    return o;
}
static AprOctetos apr_reter_octetos(AprOctetos v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_octetos(AprOctetos v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    apr_libera_versao(v.dados);
    apr_libera_versao(v.referencias);
}
static bool apr_octetos_igual(AprOctetos a, AprOctetos b) {
    return a.quantidade == b.quantidade &&
           (a.quantidade == 0 ||
            memcmp(a.dados, b.dados, (size_t)a.quantidade) == 0);
}
static uint64_t apr_selo_octetos(AprOctetos v) {
    return apr_selo_bytes(APR_SELO_BASE, (const char *)v.dados,
                          v.quantidade);
}
static AprTexto apr_octetos_mostra(AprOctetos v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Octetos { quantidade: ", 22},
        apr_inteiro_para_texto(v.quantidade));
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}
static AprOpcionalInteiro apr_octetos_obter(AprOctetos o,
                                            int64_t indice) {
    AprOpcionalInteiro r = {false, 0};
    if (indice >= 0 && indice < o.quantidade) {
        r.algum = true;
        r.valor = o.dados[indice];
    }
    return r;
}
static AprOctetos apr_octetos_fatiar(AprOctetos o, int64_t inicio,
                                     int64_t fim) {
    int64_t ini = inicio < 0 ? 0 :
                  inicio > o.quantidade ? o.quantidade : inicio;
    int64_t f = fim < 0 ? 0 :
                fim > o.quantidade ? o.quantidade : fim;
    if (f <= ini) return apr_octetos_de_bytes(NULL, 0);
    return apr_octetos_de_bytes(o.dados + ini, f - ini);
}
static AprOctetos apr_octetos_concatenar(AprOctetos a, AprOctetos b) {
    AprOctetos o;
    o.quantidade = a.quantidade + b.quantidade;
    o.dados = apr_aloca_versao(
        (size_t)(o.quantidade ? o.quantidade : 1));
    if (a.quantidade)
        memcpy(o.dados, a.dados, (size_t)a.quantidade);
    if (b.quantidade)
        memcpy(o.dados + a.quantidade, b.dados,
               (size_t)b.quantidade);
    o.referencias = apr_contador_novo();
    return o;
}
static AprResultadoOctetos apr_octetos_acrescentar(AprOctetos o,
                                                   int64_t octeto) {
    AprResultadoOctetos r = {1, {NULL, 0, NULL}, octeto};
    if (octeto < 0 || octeto > 255) return r;
    r.estado = 0;
    r.octetos.quantidade = o.quantidade + 1;
    r.octetos.dados = apr_aloca_versao(
        (size_t)r.octetos.quantidade);
    if (o.quantidade)
        memcpy(r.octetos.dados, o.dados, (size_t)o.quantidade);
    r.octetos.dados[o.quantidade] = (uint8_t)octeto;
    r.octetos.referencias = apr_contador_novo();
    return r;
}
static AprOctetos apr_octetos_repetir(AprOctetos o,
                                      int64_t quantidade,
                                      int linha) {
    if (quantidade <= 0 || o.quantidade == 0)
        return apr_octetos_de_bytes(NULL, 0);
    if ((__int128)o.quantidade * quantidade > INT64_MAX) {
        apr_falha_conta(1, linha,
                        "octetos repetidos além de 64 bits");
        return apr_octetos_de_bytes(NULL, 0);
    }
    AprOctetos r;
    r.quantidade = o.quantidade * quantidade;
    r.dados = apr_aloca_versao((size_t)r.quantidade);
    for (int64_t i = 0; i < quantidade; i++)
        memcpy(r.dados + i * o.quantidade, o.dados,
               (size_t)o.quantidade);
    r.referencias = apr_contador_novo();
    return r;
}
static AprTexto apr_octetos_para_hexadecimal(AprOctetos o) {
    static const char digitos[] = "0123456789abcdef";
    char *saida = apr_aloca_versao((size_t)o.quantidade * 2 + 1);
    for (int64_t i = 0; i < o.quantidade; i++) {
        saida[i * 2] = digitos[o.dados[i] >> 4];
        saida[i * 2 + 1] = digitos[o.dados[i] & 15];
    }
    saida[o.quantidade * 2] = 0;
    return (AprTexto){saida, o.quantidade * 2, NULL, {0, 0}, true,
                      apr_contador_novo()};
}
static AprResultadoOctetos apr_octetos_de_hexadecimal(
        AprTexto texto) {
    AprTexto plano = apr_texto_plano(texto);
    AprResultadoOctetos r = {1, {NULL, 0, NULL}, 0};
    if (plano.tamanho % 2 != 0) return r;
    uint8_t *dados = apr_aloca_versao(
        (size_t)(plano.tamanho / 2 ? plano.tamanho / 2 : 1));
    for (int64_t i = 0; i < plano.tamanho / 2; i++) {
        int alto = apr_digito_hex(plano.dados[i * 2]);
        int baixo = apr_digito_hex(plano.dados[i * 2 + 1]);
        if (alto < 0 || baixo < 0) {
            apr_libera_versao(dados);
            return r;
        }
        dados[i] = (uint8_t)(alto * 16 + baixo);
    }
    r.estado = 0;
    r.octetos.dados = dados;
    r.octetos.quantidade = plano.tamanho / 2;
    r.octetos.referencias = apr_contador_novo();
    return r;
}
static AprOctetos apr_octetos_de_inteiro(int64_t tamanho,
                                         int64_t valor,
                                         bool maior_primeiro) {
    uint8_t dados[8];
    uint64_t bits = (uint64_t)valor;
    for (int64_t i = 0; i < tamanho; i++) {
        int64_t desloca = maior_primeiro
            ? (tamanho - 1 - i) * 8 : i * 8;
        dados[i] = (uint8_t)(bits >> desloca);
    }
    return apr_octetos_de_bytes(dados, tamanho);
}
static AprOpcionalInteiro apr_octetos_para_inteiro(
        AprOctetos o, int64_t tamanho, bool maior_primeiro) {
    AprOpcionalInteiro r = {false, 0};
    if (o.quantidade != tamanho) return r;
    uint64_t bits = 0;
    for (int64_t i = 0; i < tamanho; i++) {
        int64_t desloca = maior_primeiro
            ? (tamanho - 1 - i) * 8 : i * 8;
        bits |= (uint64_t)o.dados[i] << desloca;
    }
    r.algum = true;
    r.valor = (int64_t)bits;
    return r;
}
static int64_t apr_octetos_crc32(AprOctetos o) {
    uint32_t crc = 0xFFFFFFFFu;
    for (int64_t i = 0; i < o.quantidade; i++) {
        crc ^= o.dados[i];
        for (int k = 0; k < 8; k++)
            crc = (crc >> 1) ^
                  (0xEDB88320u & (uint32_t)-(int32_t)(crc & 1u));
    }
    return (int64_t)(crc ^ 0xFFFFFFFFu);
}
static uint32_t apr_crc32_bytes(const uint8_t *dados,
                                int64_t quantidade) {
    AprOctetos o = {(uint8_t *)dados, quantidade, NULL};
    return (uint32_t)apr_octetos_crc32(o);
}
static int64_t apr_octetos_adler32(AprOctetos o) {
    uint32_t a = 1, b = 0;
    for (int64_t i = 0; i < o.quantidade; i++) {
        a = (a + o.dados[i]) % 65521u;
        b = (b + a) % 65521u;
    }
    return (int64_t)((b << 16) | a);
}
static AprOctetos apr_octetos_comprimir(AprOctetos o) {
    /* DEFLATE em formato zlib (RFC 1950), nível 6 */
    uLongf destino_qtd = compressBound((uLong)o.quantidade);
    uint8_t *destino = apr_aloca_versao(
        (size_t)(destino_qtd ? destino_qtd : 1));
    if (compress2(destino, &destino_qtd, o.dados,
                  (uLong)o.quantidade, 6) != Z_OK) {
        apr_libera_versao(destino);
        return apr_octetos_de_bytes(NULL, 0);
    }
    AprOctetos r = {destino, (int64_t)destino_qtd,
                    apr_contador_novo()};
    return r;
}
static AprResultadoOctetos apr_octetos_descomprimir(AprOctetos o) {
    /* teto de 256 MiB contra bomba de descompressão */
    AprResultadoOctetos r = {1, {NULL, 0, NULL}, 0};
    const int64_t teto = (int64_t)256 * 1024 * 1024;
    int64_t capacidade = o.quantidade * 4 + 1024;
    if (capacidade > teto + 1) capacidade = teto + 1;
    uint8_t *saida = apr_aloca_versao((size_t)capacidade);
    z_stream fluxo;
    memset(&fluxo, 0, sizeof fluxo);
    if (inflateInit(&fluxo) != Z_OK) {
        apr_libera_versao(saida);
        return r;
    }
    fluxo.next_in = o.dados;
    fluxo.avail_in = (uInt)o.quantidade;
    int resultado = Z_OK;
    while (resultado == Z_OK) {
        if ((int64_t)fluxo.total_out >= capacidade) {
            if (capacidade > teto) break;
            int64_t nova = capacidade * 2;
            if (nova > teto + 1) nova = teto + 1;
            uint8_t *novo = realloc(saida, (size_t)nova);
            if (!novo) {
                inflateEnd(&fluxo);
                apr_libera_versao(saida);
                return r;
            }
            saida = novo;
            capacidade = nova;
        }
        fluxo.next_out = saida + fluxo.total_out;
        fluxo.avail_out = (uInt)(capacidade -
                                 (int64_t)fluxo.total_out);
        resultado = inflate(&fluxo, Z_NO_FLUSH);
    }
    bool certo = resultado == Z_STREAM_END &&
                 fluxo.avail_in == 0 &&
                 (int64_t)fluxo.total_out <= teto;
    int64_t total = (int64_t)fluxo.total_out;
    inflateEnd(&fluxo);
    if (!certo) {
        apr_libera_versao(saida);
        return r;
    }
    r.estado = 0;
    r.octetos.dados = saida;
    r.octetos.quantidade = total;
    r.octetos.referencias = apr_contador_novo();
    return r;
}
static bool apr_utf8_valido_bytes(const char *dados,
                                  int64_t tamanho) {
    const unsigned char *p = (const unsigned char *)dados;
    int64_t i = 0;
    while (i < tamanho) {
        if (p[i] < 0x80) { i++; continue; }
        int extras; uint32_t cp;
        if ((p[i] & 0xE0) == 0xC0) { extras = 1; cp = p[i] & 0x1F; }
        else if ((p[i] & 0xF0) == 0xE0) {
            extras = 2; cp = p[i] & 0x0F;
        } else if ((p[i] & 0xF8) == 0xF0) {
            extras = 3; cp = p[i] & 0x07;
        } else return false;
        if (i + extras >= tamanho) return false;
        for (int j = 1; j <= extras; j++) {
            if ((p[i + j] & 0xC0) != 0x80) return false;
            cp = (cp << 6) | (p[i + j] & 0x3F);
        }
        uint32_t minimo = extras == 1 ? 0x80 :
                          extras == 2 ? 0x800 : 0x10000;
        if (cp < minimo || cp > 0x10FFFF ||
            (cp >= 0xD800 && cp <= 0xDFFF))
            return false;
        i += extras + 1;
    }
    return true;
}
static AprResultadoTexto apr_octetos_para_texto(AprOctetos o) {
    AprResultadoTexto r = {1, {NULL, 0, NULL}};
    if (!apr_utf8_valido_bytes((const char *)o.dados,
                               o.quantidade))
        return r;
    r.estado = 0;
    r.texto = apr_texto_copia_bytes((const char *)o.dados,
                                    o.quantidade);
    return r;
}
static AprOctetos apr_texto_para_octetos(AprTexto t) {
    AprTexto plano = apr_texto_plano(t);
    return apr_octetos_de_bytes((const uint8_t *)plano.dados,
                                plano.tamanho);
}

/* Imagem: grade de Cor, desenho em lote com cobertura 4x4. */
static AprImagem apr_imagem_criar(int64_t largura, int64_t altura,
                                  AprCor fundo, int linha) {
    AprImagem imagem = {0, 0, NULL, NULL};
    if (largura <= 0 || altura <= 0) {
        imagem.dados = apr_aloca_versao(1);
        imagem.referencias = apr_contador_novo();
        return imagem;
    }
    if ((__int128)largura * altura > INT64_MAX) {
        apr_falha_conta(1, linha,
                        "imagem com largura x altura além de "
                        "64 bits");
        imagem.dados = apr_aloca_versao(1);
        imagem.referencias = apr_contador_novo();
        return imagem;
    }
    imagem.largura = largura;
    imagem.altura = altura;
    imagem.dados = apr_aloca_versao(
        (size_t)(largura * altura * 4));
    for (int64_t i = 0; i < largura * altura; i++) {
        imagem.dados[i * 4] = (uint8_t)fundo.vermelho;
        imagem.dados[i * 4 + 1] = (uint8_t)fundo.verde;
        imagem.dados[i * 4 + 2] = (uint8_t)fundo.azul;
        imagem.dados[i * 4 + 3] = (uint8_t)fundo.alfa;
    }
    imagem.referencias = apr_contador_novo();
    return imagem;
}
static AprImagem apr_imagem_de_cores(int64_t largura,
                                     int64_t altura,
                                     const AprCor *cores) {
    AprImagem imagem;
    imagem.largura = largura;
    imagem.altura = altura;
    int64_t qtd = largura * altura;
    imagem.dados = apr_aloca_versao((size_t)(qtd ? qtd * 4 : 1));
    for (int64_t i = 0; i < qtd; i++) {
        imagem.dados[i * 4] = (uint8_t)cores[i].vermelho;
        imagem.dados[i * 4 + 1] = (uint8_t)cores[i].verde;
        imagem.dados[i * 4 + 2] = (uint8_t)cores[i].azul;
        imagem.dados[i * 4 + 3] = (uint8_t)cores[i].alfa;
    }
    imagem.referencias = apr_contador_novo();
    return imagem;
}
static AprImagem apr_reter_imagem(AprImagem v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_imagem(AprImagem v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    apr_libera_versao(v.dados);
    apr_libera_versao(v.referencias);
}
static bool apr_imagem_igual(AprImagem a, AprImagem b) {
    return a.largura == b.largura && a.altura == b.altura &&
           (a.largura * a.altura == 0 ||
            memcmp(a.dados, b.dados,
                   (size_t)(a.largura * a.altura * 4)) == 0);
}
static uint64_t apr_selo_imagem(AprImagem v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)v.largura);
    selo = apr_selo_mistura(selo, (uint64_t)v.altura);
    return apr_selo_bytes(selo, (const char *)v.dados,
                          v.largura * v.altura * 4);
}
static AprTexto apr_imagem_mostra(AprImagem v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Imagem { largura: ", 18},
        apr_inteiro_para_texto(v.largura));
    r = apr_concatena_soltando(r, (AprTexto){", altura: ", 10});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.altura));
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}
static AprOpcionalCor apr_imagem_obter(AprImagem imagem, int64_t x,
                                       int64_t y) {
    AprOpcionalCor r = {false, {0, 0, 0, 0}};
    if (x < 0 || y < 0 || x >= imagem.largura ||
        y >= imagem.altura)
        return r;
    int64_t i = (y * imagem.largura + x) * 4;
    r.algum = true;
    r.cor = (AprCor){imagem.dados[i], imagem.dados[i + 1],
                     imagem.dados[i + 2], imagem.dados[i + 3]};
    return r;
}
static void apr_pinta_pixel(uint8_t *dados, int64_t largura,
                            int64_t x, int64_t y, AprCor cor,
                            double cobertura) {
    if (cobertura <= 0.0 || cor.alfa == 0) return;
    int64_t i = (y * largura + x) * 4;
    if (cobertura >= 1.0 && cor.alfa == 255) {
        dados[i] = (uint8_t)cor.vermelho;
        dados[i + 1] = (uint8_t)cor.verde;
        dados[i + 2] = (uint8_t)cor.azul;
        dados[i + 3] = (uint8_t)cor.alfa;
        return;
    }
    double af = cor.alfa / 255.0 * cobertura;
    double ab = dados[i + 3] / 255.0;
    double ao = af + ab * (1.0 - af);
    if (ao == 0.0) {
        dados[i] = dados[i + 1] = dados[i + 2] = dados[i + 3] = 0;
        return;
    }
    int64_t cf[3] = {cor.vermelho, cor.verde, cor.azul};
    for (int canal = 0; canal < 3; canal++) {
        double frente = cf[canal] / 255.0;
        double fundo = dados[i + canal] / 255.0;
        dados[i + canal] = (uint8_t)apr_canal_de_flutuante(
            (frente * af + fundo * ab * (1.0 - af)) / ao);
    }
    dados[i + 3] = (uint8_t)apr_canal_de_flutuante(ao);
}
static AprImagem apr_imagem_copia(AprImagem imagem) {
    AprImagem nova = imagem;
    int64_t qtd = imagem.largura * imagem.altura * 4;
    nova.dados = apr_aloca_versao((size_t)(qtd ? qtd : 1));
    if (qtd) memcpy(nova.dados, imagem.dados, (size_t)qtd);
    nova.referencias = apr_contador_novo();
    return nova;
}
static AprImagem apr_imagem_preencher(AprImagem imagem, AprCor cor) {
    AprImagem nova = apr_imagem_copia(imagem);
    for (int64_t y = 0; y < nova.altura; y++)
        for (int64_t x = 0; x < nova.largura; x++)
            apr_pinta_pixel(nova.dados, nova.largura, x, y, cor,
                            1.0);
    return nova;
}
static AprImagem apr_imagem_ponto(AprImagem imagem, int64_t x,
                                  int64_t y, AprCor cor) {
    if (x < 0 || y < 0 || x >= imagem.largura ||
        y >= imagem.altura)
        return apr_reter_imagem(imagem);
    AprImagem nova = apr_imagem_copia(imagem);
    apr_pinta_pixel(nova.dados, nova.largura, x, y, cor, 1.0);
    return nova;
}
enum AprFormaTipo {
    APR_FORMA_LINHA, APR_FORMA_RETANGULO, APR_FORMA_RETANGULO_CONTORNO,
    APR_FORMA_CIRCULO, APR_FORMA_CIRCULO_CONTORNO, APR_FORMA_ELIPSE,
    APR_FORMA_POLIGONO
};
typedef struct {
    int tipo;
    double v[8];
    const AprPonto *pontos;
    int64_t quantidade_pontos;
    double cosseno;
    double seno;
} AprForma;
static bool apr_forma_dentro(const AprForma *forma, double x,
                             double y) {
    const double *v = forma->v;
    switch (forma->tipo) {
    case APR_FORMA_LINHA: {
        double dx = v[2] - v[0], dy = v[3] - v[1];
        double comprimento2 = dx * dx + dy * dy;
        double raio = v[4] / 2.0;
        double px, py;
        if (comprimento2 == 0.0) {
            px = x - v[0]; py = y - v[1];
        } else {
            double parte = ((x - v[0]) * dx + (y - v[1]) * dy) /
                           comprimento2;
            parte = parte < 0.0 ? 0.0 : parte > 1.0 ? 1.0 : parte;
            px = x - (v[0] + parte * dx);
            py = y - (v[1] + parte * dy);
        }
        return px * px + py * py <= raio * raio;
    }
    case APR_FORMA_RETANGULO:
        return x >= v[0] && x < v[0] + v[2] &&
               y >= v[1] && y < v[1] + v[3];
    case APR_FORMA_RETANGULO_CONTORNO: {
        bool fora = x >= v[0] && x < v[0] + v[2] &&
                    y >= v[1] && y < v[1] + v[3];
        bool dentro = x >= v[0] + v[4] &&
                      x < v[0] + v[2] - v[4] &&
                      y >= v[1] + v[4] &&
                      y < v[1] + v[3] - v[4];
        return fora && !dentro;
    }
    case APR_FORMA_CIRCULO: {
        double dx = x - v[0], dy = y - v[1];
        return dx * dx + dy * dy <= v[2] * v[2];
    }
    case APR_FORMA_CIRCULO_CONTORNO: {
        double dx = x - v[0], dy = y - v[1];
        double d2 = dx * dx + dy * dy;
        double interno = v[2] - v[3];
        return d2 <= v[2] * v[2] &&
               (interno <= 0.0 || d2 > interno * interno);
    }
    case APR_FORMA_ELIPSE: {
        double dx = x - v[0], dy = y - v[1];
        double u = dx * forma->cosseno + dy * forma->seno;
        double w = -dx * forma->seno + dy * forma->cosseno;
        return (u / v[2]) * (u / v[2]) +
               (w / v[3]) * (w / v[3]) <= 1.0;
    }
    default: { /* polígono, regra par-ímpar */
        bool dentro = false;
        int64_t j = forma->quantidade_pontos - 1;
        for (int64_t i = 0; i < forma->quantidade_pontos; i++) {
            double xi = forma->pontos[i].x;
            double yi = forma->pontos[i].y;
            double xj = forma->pontos[j].x;
            double yj = forma->pontos[j].y;
            if ((yi > y) != (yj > y)) {
                double cruzamento =
                    xi + (y - yi) * (xj - xi) / (yj - yi);
                if (x < cruzamento) dentro = !dentro;
            }
            j = i;
        }
        return dentro;
    }
    }
}
static void apr_imagem_desenha_em(AprImagem imagem,
                                  double caixa_x0, double caixa_y0,
                                  double caixa_x1, double caixa_y1,
                                  const AprForma *forma,
                                  AprCor cor) {
    if (imagem.largura == 0 || cor.alfa == 0 ||
        !isfinite(caixa_x0) || !isfinite(caixa_y0) ||
        !isfinite(caixa_x1) || !isfinite(caixa_y1))
        return;
    int64_t px0 = (int64_t)floor(caixa_x0);
    int64_t py0 = (int64_t)floor(caixa_y0);
    int64_t px1 = (int64_t)ceil(caixa_x1);
    int64_t py1 = (int64_t)ceil(caixa_y1);
    if (px0 < 0) px0 = 0;
    if (py0 < 0) py0 = 0;
    if (px1 > imagem.largura) px1 = imagem.largura;
    if (py1 > imagem.altura) py1 = imagem.altura;
    if (px0 >= px1 || py0 >= py1)
        return;
    for (int64_t py = py0; py < py1; py++) {
        for (int64_t px = px0; px < px1; px++) {
            int conta = 0;
            for (int sy = 0; sy < 4; sy++) {
                double y = py + (sy + 0.5) / 4.0;
                for (int sx = 0; sx < 4; sx++)
                    if (apr_forma_dentro(
                            forma, px + (sx + 0.5) / 4.0, y))
                        conta++;
            }
            if (conta)
                apr_pinta_pixel(imagem.dados, imagem.largura,
                                px, py, cor, conta / 16.0);
        }
    }
}
static AprImagem apr_imagem_desenha(AprImagem imagem,
                                    double caixa_x0, double caixa_y0,
                                    double caixa_x1, double caixa_y1,
                                    const AprForma *forma,
                                    AprCor cor) {
    if (imagem.largura == 0 || cor.alfa == 0 ||
        !isfinite(caixa_x0) || !isfinite(caixa_y0) ||
        !isfinite(caixa_x1) || !isfinite(caixa_y1))
        return apr_reter_imagem(imagem);
    AprImagem nova = apr_imagem_copia(imagem);
    apr_imagem_desenha_em(nova, caixa_x0, caixa_y0, caixa_x1,
                          caixa_y1, forma, cor);
    return nova;
}
static AprImagem apr_imagem_linha(AprImagem imagem, AprPonto de,
                                  AprPonto para, double espessura,
                                  AprCor cor) {
    if (!isfinite(de.x) || !isfinite(de.y) || !isfinite(para.x) ||
        !isfinite(para.y) || !isfinite(espessura) ||
        espessura <= 0.0)
        return apr_reter_imagem(imagem);
    double raio = espessura / 2.0;
    AprForma forma = {APR_FORMA_LINHA,
                      {de.x, de.y, para.x, para.y, espessura},
                      NULL, 0, 0, 0};
    return apr_imagem_desenha(
        imagem,
        (de.x < para.x ? de.x : para.x) - raio,
        (de.y < para.y ? de.y : para.y) - raio,
        (de.x > para.x ? de.x : para.x) + raio,
        (de.y > para.y ? de.y : para.y) + raio, &forma, cor);
}
static AprImagem apr_imagem_retangulo(AprImagem imagem, double x,
                                      double y, double largura,
                                      double altura, AprCor cor) {
    if (!isfinite(x) || !isfinite(y) || !isfinite(largura) ||
        !isfinite(altura) || largura <= 0.0 || altura <= 0.0)
        return apr_reter_imagem(imagem);
    AprForma forma = {APR_FORMA_RETANGULO, {x, y, largura, altura},
                      NULL, 0, 0, 0};
    return apr_imagem_desenha(imagem, x, y, x + largura,
                              y + altura, &forma, cor);
}
static AprImagem apr_imagem_retangulo_contorno(
        AprImagem imagem, double x, double y, double largura,
        double altura, double espessura, AprCor cor) {
    if (!isfinite(x) || !isfinite(y) || !isfinite(largura) ||
        !isfinite(altura) || !isfinite(espessura) ||
        largura <= 0.0 || altura <= 0.0 || espessura <= 0.0)
        return apr_reter_imagem(imagem);
    AprForma forma = {APR_FORMA_RETANGULO_CONTORNO,
                      {x, y, largura, altura, espessura},
                      NULL, 0, 0, 0};
    return apr_imagem_desenha(imagem, x, y, x + largura,
                              y + altura, &forma, cor);
}
static AprImagem apr_imagem_circulo(AprImagem imagem, AprPonto centro,
                                    double raio, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio) || raio <= 0.0)
        return apr_reter_imagem(imagem);
    AprForma forma = {APR_FORMA_CIRCULO, {centro.x, centro.y, raio},
                      NULL, 0, 0, 0};
    return apr_imagem_desenha(imagem, centro.x - raio,
                              centro.y - raio, centro.x + raio,
                              centro.y + raio, &forma, cor);
}
static AprImagem apr_imagem_circulo_contorno(
        AprImagem imagem, AprPonto centro, double raio,
        double espessura, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio) || !isfinite(espessura) || raio <= 0.0 ||
        espessura <= 0.0)
        return apr_reter_imagem(imagem);
    AprForma forma = {APR_FORMA_CIRCULO_CONTORNO,
                      {centro.x, centro.y, raio, espessura},
                      NULL, 0, 0, 0};
    return apr_imagem_desenha(imagem, centro.x - raio,
                              centro.y - raio, centro.x + raio,
                              centro.y + raio, &forma, cor);
}
static AprImagem apr_imagem_elipse(AprImagem imagem, AprPonto centro,
                                   double raio_x, double raio_y,
                                   double rotacao, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio_x) || !isfinite(raio_y) ||
        !isfinite(rotacao) || raio_x <= 0.0 || raio_y <= 0.0)
        return apr_reter_imagem(imagem);
    double alcance = hypot(raio_x, raio_y);
    AprForma forma = {APR_FORMA_ELIPSE,
                      {centro.x, centro.y, raio_x, raio_y},
                      NULL, 0, cos(rotacao), sin(rotacao)};
    return apr_imagem_desenha(imagem, centro.x - alcance,
                              centro.y - alcance,
                              centro.x + alcance,
                              centro.y + alcance, &forma, cor);
}
static AprImagem apr_imagem_poligono(AprImagem imagem,
                                     const AprPonto *pontos,
                                     int64_t quantidade,
                                     AprCor cor) {
    if (quantidade < 3) return apr_reter_imagem(imagem);
    double x0 = pontos[0].x, y0 = pontos[0].y;
    double x1 = x0, y1 = y0;
    for (int64_t i = 0; i < quantidade; i++) {
        if (!isfinite(pontos[i].x) || !isfinite(pontos[i].y))
            return apr_reter_imagem(imagem);
        if (pontos[i].x < x0) x0 = pontos[i].x;
        if (pontos[i].y < y0) y0 = pontos[i].y;
        if (pontos[i].x > x1) x1 = pontos[i].x;
        if (pontos[i].y > y1) y1 = pontos[i].y;
    }
    AprForma forma = {APR_FORMA_POLIGONO, {0}, pontos, quantidade,
                      0, 0};
    return apr_imagem_desenha(imagem, x0, y0, x1, y1, &forma, cor);
}

/* Fatia 16 — potência e realismo: mistura, luz, material,
   montador público, desfoque, tom, relevo e névoa. Mesmas
   fórmulas do interpretador, canal meio-para-cima. */
static double apr_flut_seguro(double v, double padrao) {
    return isfinite(v) ? v : padrao;
}
static double apr_mistura_canal(double frente, double fundo,
                                int64_t modo) {
    switch (modo) {
    case 1: return frente * fundo;
    case 2: return 1.0 - (1.0 - frente) * (1.0 - fundo);
    case 3: return fundo < 0.5 ? 2.0 * frente * fundo
                               : 1.0 - 2.0 * (1.0 - frente) *
                                             (1.0 - fundo);
    case 4: return frente < 0.5
        ? fundo - (1.0 - 2.0 * frente) * fundo * (1.0 - fundo)
        : fundo + (2.0 * frente - 1.0) * (sqrt(fundo) - fundo);
    case 5: return fmin(1.0, frente + fundo);
    case 6: return fmin(frente, fundo);
    case 7: return fmax(frente, fundo);
    case 8: return fabs(frente - fundo);
    default: return frente;
    }
}
static AprCor apr_cor_misturar(AprCor frente, AprCor fundo,
                               AprMistura modo, double forca) {
    forca = apr_parte_presa(forca);
    double af = frente.alfa / 255.0 * forca;
    double ab = fundo.alfa / 255.0;
    double ao = af + ab * (1.0 - af);
    if (ao == 0.0) return (AprCor){0, 0, 0, 0};
    int64_t cf[3] = {frente.vermelho, frente.verde, frente.azul};
    int64_t cb[3] = {fundo.vermelho, fundo.verde, fundo.azul};
    int64_t saida[3];
    for (int i = 0; i < 3; i++) {
        double m = apr_mistura_canal(cf[i] / 255.0,
                                     cb[i] / 255.0, modo.modo);
        saida[i] = apr_canal_de_flutuante(
            (m * af + cb[i] / 255.0 * ab * (1.0 - af)) / ao);
    }
    return (AprCor){saida[0], saida[1], saida[2],
                    apr_canal_de_flutuante(ao)};
}
static double apr_cor_luminancia(AprCor cor) {
    return (0.2126 * cor.vermelho + 0.7152 * cor.verde +
            0.0722 * cor.azul) / 255.0;
}
static AprCor apr_paleta_iridescente(double parte) {
    parte = apr_flut_seguro(parte, 0.0);
    double fases[3] = {0.0, 0.33, 0.67};
    int64_t canais[3];
    for (int i = 0; i < 3; i++)
        canais[i] = apr_canal_de_flutuante(
            0.5 + 0.5 * cos(2.0 * 3.141592653589793 *
                            (parte + fases[i])));
    return (AprCor){canais[0], canais[1], canais[2], 255};
}
static AprCor apr_cor_iridescente(AprCor cor, double parte,
                                  double forca) {
    AprCor paleta = apr_paleta_iridescente(parte);
    paleta.alfa = cor.alfa;
    return apr_cor_interpolar(cor, paleta, apr_parte_presa(forca));
}
static AprCor apr_cor_gama(AprCor cor, double expoente) {
    int64_t c[3] = {cor.vermelho, cor.verde, cor.azul};
    int64_t saida[3];
    for (int i = 0; i < 3; i++)
        saida[i] = apr_canal_de_flutuante(pow(c[i] / 255.0, expoente));
    return (AprCor){saida[0], saida[1], saida[2], cor.alfa};
}
static AprCor apr_cor_para_linear(AprCor cor) {
    return apr_cor_gama(cor, 2.2);
}
static AprCor apr_cor_de_linear(AprCor cor) {
    return apr_cor_gama(cor, 1.0 / 2.2);
}
static void apr_normal3(AprVetor vetor, double saida[3]) {
    double x = apr_flut_seguro(vetor.x, 0.0);
    double y = apr_flut_seguro(vetor.y, 0.0);
    double norma2 = x * x + y * y;
    if (norma2 >= 1.0) {
        double norma = sqrt(norma2);
        saida[0] = x / norma; saida[1] = y / norma; saida[2] = 0.0;
    } else {
        saida[0] = x; saida[1] = y;
        saida[2] = sqrt(1.0 - norma2);
    }
}
static AprCor apr_cor_sombrear(AprCor cor, AprVetor normal,
                               AprVetor vista, AprLuz luz,
                               AprMaterial material) {
    double n[3], v[3], l[3];
    apr_normal3(normal, n); apr_normal3(vista, v);
    apr_normal3(luz.direcao, l);
    double difusa = fmax(0.0, n[0]*l[0] + n[1]*l[1] + n[2]*l[2]);
    double hx = l[0]+v[0], hy = l[1]+v[1], hz = l[2]+v[2];
    double hn = sqrt(hx*hx + hy*hy + hz*hz);
    if (hn == 0.0) hn = 1.0;
    double ndh = fmax(0.0, (n[0]*hx + n[1]*hy + n[2]*hz) / hn);
    double ndv = fmax(0.0, n[0]*v[0] + n[1]*v[1] + n[2]*v[2]);
    double expoente = 8.0 + (1.0 - material.rugosidade) *
                            (1.0 - material.rugosidade) * 248.0;
    double especular = pow(ndh, expoente) *
                       (1.0 - material.rugosidade * 0.75);
    double fresnel = pow(1.0 - ndv, 5.0);
    AprCor irid = apr_paleta_iridescente(fresnel * 0.7 +
                                         difusa * 0.3);
    int64_t cc[3] = {cor.vermelho, cor.verde, cor.azul};
    int64_t cl[3] = {luz.cor.vermelho, luz.cor.verde, luz.cor.azul};
    int64_t ct[3] = {material.cor_base.vermelho,
                     material.cor_base.verde,
                     material.cor_base.azul};
    int64_t ci[3] = {irid.vermelho, irid.verde, irid.azul};
    int64_t saida[3];
    for (int i = 0; i < 3; i++) {
        double albedo = cc[i] / 255.0;
        double cor_luz = cl[i] / 255.0;
        double tinta = ct[i] / 255.0;
        double espec_tinta = 0.04 * (1.0 - material.metalicidade) +
                             material.metalicidade * tinta;
        double valor = albedo * (0.08 + difusa *
                                 luz.intensidade * cor_luz);
        valor += especular * luz.intensidade * cor_luz * espec_tinta;
        valor += fresnel * material.metalicidade * albedo * 0.6;
        valor += ci[i] / 255.0 * fresnel *
                 material.iridescencia * 0.85;
        saida[i] = apr_canal_de_flutuante(
            fmin(1.0, fmax(0.0, valor)));
    }
    return (AprCor){saida[0], saida[1], saida[2], cor.alfa};
}
static AprVetor apr_vetor_refletir(AprVetor v, AprVetor normal) {
    double norma = hypot(normal.x, normal.y);
    if (norma == 0.0 || !isfinite(norma)) return v;
    double nx = normal.x / norma, ny = normal.y / norma;
    double produto = v.x * nx + v.y * ny;
    return (AprVetor){v.x - 2.0 * produto * nx,
                      v.y - 2.0 * produto * ny};
}
static AprVetor apr_ruido_gradiente(AprRuido r, double x, double y,
                                    double escala) {
    double e = 0.01;
    escala = apr_flut_seguro(escala, 1.0);
    double gx = (apr_ruido_valor2d(r, x + e, y) -
                 apr_ruido_valor2d(r, x - e, y)) / (2.0 * e);
    double gy = (apr_ruido_valor2d(r, x, y + e) -
                 apr_ruido_valor2d(r, x, y - e)) / (2.0 * e);
    return (AprVetor){gx * escala, gy * escala};
}
static double apr_ruido_crista(AprRuido r, double x, double y,
                               int64_t oitavas) {
    return (1.0 - fabs(apr_ruido_fbm(r, x, y, oitavas))) * 2.0 - 1.0;
}
static double apr_ruido_turbulencia(AprRuido r, double x, double y,
                                    int64_t oitavas) {
    return fabs(apr_ruido_fbm(r, x, y, oitavas)) * 2.0 - 1.0;
}
static double apr_ruido_fbm_torcido(AprRuido r, double x, double y,
                                    int64_t oitavas, double torcao) {
    torcao = apr_flut_seguro(torcao, 0.0);
    double qx = apr_ruido_fbm(r, x + 5.2, y + 1.3, oitavas);
    double qy = apr_ruido_fbm(r, x + 8.3, y + 2.8, oitavas);
    return apr_ruido_fbm(r, x + torcao * qx, y + torcao * qy,
                         oitavas);
}
static AprCor apr_pixel_em(AprImagem imagem, int64_t x, int64_t y) {
    int64_t i = (y * imagem.largura + x) * 4;
    return (AprCor){imagem.dados[i], imagem.dados[i+1],
                    imagem.dados[i+2], imagem.dados[i+3]};
}
static void apr_pixel_poe(uint8_t *dados, int64_t largura,
                          int64_t x, int64_t y, AprCor cor) {
    int64_t i = (y * largura + x) * 4;
    dados[i] = (uint8_t)cor.vermelho;
    dados[i+1] = (uint8_t)cor.verde;
    dados[i+2] = (uint8_t)cor.azul;
    dados[i+3] = (uint8_t)cor.alfa;
}
static AprImagem apr_imagem_misturar(AprImagem base,
                                     AprImagem camada,
                                     AprMistura modo,
                                     double opacidade) {
    AprImagem nova = apr_imagem_copia(base);
    int64_t largura = base.largura < camada.largura
                          ? base.largura : camada.largura;
    int64_t altura = base.altura < camada.altura
                         ? base.altura : camada.altura;
    for (int64_t y = 0; y < altura; y++)
        for (int64_t x = 0; x < largura; x++) {
            AprCor fundo = apr_pixel_em(nova, x, y);
            AprCor frente = apr_pixel_em(camada, x, y);
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          apr_cor_misturar(frente, fundo, modo,
                                           opacidade));
        }
    return nova;
}
static void apr_desfocar_passagem(const uint8_t *origem,
                                  uint8_t *saida, int64_t largura,
                                  int64_t altura, int64_t raio,
                                  bool horizontal) {
    int64_t externo = horizontal ? altura : largura;
    int64_t interno = horizontal ? largura : altura;
    double *prefixo = apr_aloca_versao(
        sizeof(double) * 4 * (size_t)(interno + 1));
    for (int64_t o = 0; o < externo; o++) {
        for (int c = 0; c < 4; c++) prefixo[c * (interno + 1)] = 0.0;
        for (int64_t i = 0; i < interno; i++) {
            int64_t x = horizontal ? i : o;
            int64_t y = horizontal ? o : i;
            int64_t j = (y * largura + x) * 4;
            double alfa = origem[j+3] / 255.0;
            for (int c = 0; c < 3; c++)
                prefixo[c * (interno + 1) + i + 1] =
                    prefixo[c * (interno + 1) + i] +
                    origem[j+c] / 255.0 * alfa;
            prefixo[3 * (interno + 1) + i + 1] =
                prefixo[3 * (interno + 1) + i] + alfa;
        }
        for (int64_t i = 0; i < interno; i++) {
            int64_t a = i - raio < 0 ? 0 : i - raio;
            int64_t b = i + raio + 1 > interno ? interno
                                               : i + raio + 1;
            int64_t antes = raio - i > 0 ? raio - i : 0;
            int64_t depois = i + raio + 1 - interno > 0
                                 ? i + raio + 1 - interno : 0;
            int64_t total = (b - a) + antes + depois;
            int64_t x = horizontal ? i : o;
            int64_t y = horizontal ? o : i;
            int64_t j = (y * largura + x) * 4;
            int64_t xa = horizontal ? 0 : o;
            int64_t ya = horizontal ? o : 0;
            int64_t xb = horizontal ? interno - 1 : o;
            int64_t yb = horizontal ? o : interno - 1;
            int64_t ja = (ya * largura + xa) * 4;
            int64_t jb = (yb * largura + xb) * 4;
            double alfa_soma = prefixo[3 * (interno + 1) + b] -
                               prefixo[3 * (interno + 1) + a];
            double alfa_total = alfa_soma +
                antes * origem[ja+3] / 255.0 +
                depois * origem[jb+3] / 255.0;
            double alfa_media = alfa_total / (double)total;
            for (int c = 0; c < 3; c++) {
                double soma = prefixo[c * (interno + 1) + b] -
                              prefixo[c * (interno + 1) + a];
                soma += antes * origem[ja+c] / 255.0 *
                        (origem[ja+3] / 255.0);
                soma += depois * origem[jb+c] / 255.0 *
                        (origem[jb+3] / 255.0);
                double media = soma / (double)total;
                saida[j+c] = (uint8_t)apr_canal_de_flutuante(
                    alfa_media > 0 ? media / alfa_media : 0.0);
            }
            saida[j+3] = (uint8_t)apr_canal_de_flutuante(alfa_media);
        }
    }
    apr_libera_versao(prefixo);
}
static AprImagem apr_imagem_desfocar(AprImagem imagem, double raio_d) {
    int64_t raio = (int64_t)floor(apr_flut_seguro(raio_d, 0.0) + 0.5);
    if (raio < 0) raio = 0;
    if (raio > 64) raio = 64;
    if (raio == 0 || imagem.largura == 0)
        return apr_reter_imagem(imagem);
    AprImagem nova = apr_imagem_copia(imagem);
    int64_t qtd = imagem.largura * imagem.altura * 4;
    uint8_t *meio = apr_aloca_versao((size_t)qtd);
    apr_desfocar_passagem(imagem.dados, meio, imagem.largura,
                          imagem.altura, raio, true);
    apr_desfocar_passagem(meio, nova.dados, imagem.largura,
                          imagem.altura, raio, false);
    apr_libera_versao(meio);
    return nova;
}
static AprImagem apr_imagem_brilho(AprImagem imagem, double raio,
                                   double forca) {
    AprImagem borrada = apr_imagem_desfocar(imagem, raio);
    AprImagem nova = apr_imagem_copia(imagem);
    forca = fmax(0.0, apr_flut_seguro(forca, 0.0));
    for (int64_t y = 0; y < imagem.altura; y++)
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            AprCor g = apr_pixel_em(borrada, x, y);
            double lum = apr_cor_luminancia(g);
            int64_t cc[3] = {cor.vermelho, cor.verde, cor.azul};
            int64_t cg[3] = {g.vermelho, g.verde, g.azul};
            int64_t saida[3];
            for (int i = 0; i < 3; i++) {
                double v = cc[i] / 255.0 +
                           cg[i] / 255.0 * forca * lum;
                saida[i] = apr_canal_de_flutuante(
                    fmin(1.0, fmax(0.0, v)));
            }
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          (AprCor){saida[0], saida[1], saida[2],
                                   cor.alfa});
        }
    apr_soltar_imagem(borrada);
    return nova;
}
static AprImagem apr_imagem_mapear_tom(AprImagem imagem,
                                       double exposicao,
                                       double contraste,
                                       double saturacao) {
    AprImagem nova = apr_imagem_copia(imagem);
    exposicao = fmax(0.0, apr_flut_seguro(exposicao, 1.0));
    contraste = apr_flut_seguro(contraste, 1.0);
    saturacao = fmax(0.0, apr_flut_seguro(saturacao, 1.0));
    for (int64_t y = 0; y < imagem.altura; y++)
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            double lum = apr_cor_luminancia(cor);
            int64_t cc[3] = {cor.vermelho, cor.verde, cor.azul};
            int64_t saida[3];
            for (int i = 0; i < 3; i++) {
                double v = cc[i] / 255.0;
                v = lum + (v - lum) * saturacao;
                v = 1.0 - exp(-fmax(0.0, v) * exposicao);
                v = (v - 0.5) * contraste + 0.5;
                saida[i] = apr_canal_de_flutuante(
                    fmin(1.0, fmax(0.0, v)));
            }
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          (AprCor){saida[0], saida[1], saida[2],
                                   cor.alfa});
        }
    return nova;
}
static AprImagem apr_imagem_vinheta(AprImagem imagem, double forca,
                                    double suavidade) {
    AprImagem nova = apr_imagem_copia(imagem);
    forca = apr_parte_presa(forca);
    suavidade = fmin(0.99, fmax(0.01,
                                 apr_flut_seguro(suavidade, 0.5)));
    double cx = (imagem.largura - 1) / 2.0;
    double cy = (imagem.altura - 1) / 2.0;
    double maximo = hypot(cx, cy);
    if (maximo == 0.0) maximo = 1.0;
    for (int64_t y = 0; y < imagem.altura; y++)
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            double d = hypot(x - cx, y - cy) / maximo;
            double t = fmin(1.0, fmax(0.0,
                (d - (1.0 - suavidade)) / suavidade));
            double suave = t * t * (3.0 - 2.0 * t);
            double fator = 1.0 - forca * suave;
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                (AprCor){
                    apr_canal_de_flutuante(cor.vermelho / 255.0 * fator),
                    apr_canal_de_flutuante(cor.verde / 255.0 * fator),
                    apr_canal_de_flutuante(cor.azul / 255.0 * fator),
                    cor.alfa});
        }
    return nova;
}
static AprImagem apr_imagem_reduzir(AprImagem imagem,
                                    int64_t fator) {
    if (fator < 1) fator = 1;
    if (fator > 16) fator = 16;
    if (fator == 1 || imagem.largura == 0)
        return apr_reter_imagem(imagem);
    int64_t nova_l = (imagem.largura + fator - 1) / fator;
    int64_t nova_a = (imagem.altura + fator - 1) / fator;
    AprImagem nova;
    nova.largura = nova_l; nova.altura = nova_a;
    nova.dados = apr_aloca_versao((size_t)(nova_l * nova_a * 4));
    nova.referencias = apr_contador_novo();
    for (int64_t y = 0; y < nova_a; y++)
        for (int64_t x = 0; x < nova_l; x++) {
            double somas[4] = {0.0, 0.0, 0.0, 0.0};
            int64_t conta = 0;
            for (int64_t dy = 0; dy < fator; dy++)
                for (int64_t dx = 0; dx < fator; dx++) {
                    int64_t px = x * fator + dx;
                    int64_t py = y * fator + dy;
                    if (px < imagem.largura && py < imagem.altura) {
                        AprCor cor = apr_pixel_em(imagem, px, py);
                        double alfa = cor.alfa / 255.0;
                        int64_t cc[3] = {cor.vermelho, cor.verde,
                                         cor.azul};
                        for (int c = 0; c < 3; c++)
                            somas[c] += cc[c] / 255.0 * alfa;
                        somas[3] += alfa;
                        conta++;
                    }
                }
            double alfa_media = conta ? somas[3] / conta : 0.0;
            int64_t saida[3];
            for (int c = 0; c < 3; c++) {
                double media = conta ? somas[c] / conta : 0.0;
                saida[c] = apr_canal_de_flutuante(
                    alfa_media > 0 ? media / alfa_media : 0.0);
            }
            apr_pixel_poe(nova.dados, nova_l, x, y,
                          (AprCor){saida[0], saida[1], saida[2],
                                   apr_canal_de_flutuante(alfa_media)});
        }
    return nova;
}
static AprImagem apr_imagem_textura_ruido(AprImagem imagem,
                                          AprRuido ruido,
                                          double escala,
                                          AprCor cor1, AprCor cor2,
                                          double forca,
                                          AprMistura modo) {
    AprImagem nova = apr_imagem_copia(imagem);
    if (!isfinite(escala) || escala == 0.0) escala = 1.0;
    for (int64_t y = 0; y < imagem.altura; y++)
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            double t = (apr_ruido_fbm_torcido(
                            ruido, x / escala, y / escala, 4, 1.6)
                        + 1.0) / 2.0;
            AprCor tex = apr_cor_interpolar(cor1, cor2, t);
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          apr_cor_misturar(tex, cor, modo, forca));
        }
    return nova;
}
static AprImagem apr_imagem_iluminar_relevo(AprImagem imagem,
                                            AprRuido ruido,
                                            double escala,
                                            double forca,
                                            AprLuz luz) {
    AprImagem nova = apr_imagem_copia(imagem);
    if (!isfinite(escala) || escala == 0.0) escala = 1.0;
    AprMaterial material = {{255, 255, 255, 255}, 0.55, 0.0, 1.0, 0.0};
    for (int64_t y = 0; y < imagem.altura; y++)
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            AprVetor g = apr_ruido_gradiente(
                ruido, x / escala, y / escala, 1.0);
            AprVetor normal = {-g.x * forca, -g.y * forca};
            AprCor sombreada = apr_cor_sombrear(
                cor, normal, (AprVetor){0.0, 0.0}, luz, material);
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          apr_cor_interpolar(sombreada, cor, 0.15));
        }
    return nova;
}
static AprImagem apr_imagem_nevoa(AprImagem imagem, AprCor cor_nevoa,
                                  double forca, double base) {
    AprImagem nova = apr_imagem_copia(imagem);
    forca = apr_parte_presa(forca);
    base = apr_parte_presa(base);
    for (int64_t y = 0; y < imagem.altura; y++) {
        double parte = (double)y /
                       (double)(imagem.altura - 1 > 1
                                    ? imagem.altura - 1 : 1);
        double t = fmin(1.0, fmax(0.0, (parte - base) /
                                       fmax(0.01, 1.0 - base)));
        double suave = t * t * (3.0 - 2.0 * t);
        int64_t alfa = (int64_t)floor(
            cor_nevoa.alfa * forca * suave + 0.5);
        AprCor veu = cor_nevoa;
        veu.alfa = apr_limita_canal(alfa);
        for (int64_t x = 0; x < imagem.largura; x++) {
            AprCor cor = apr_pixel_em(imagem, x, y);
            apr_pixel_poe(nova.dados, nova.largura, x, y,
                          apr_cor_sobre(veu, cor));
        }
    }
    return nova;
}
/* fatia 19: composição — fonte 5x7 embutida e camada
   sobreposta, espelho do interpretador */
typedef struct { int codigo; const char *linhas[7]; } AprGlifo;
static const AprGlifo APR_FONTE_5X7[] = {
    {65, {"01110", "10001", "10001", "11111", "10001", "10001", "10001"}},
    {66, {"11110", "10001", "10001", "11110", "10001", "10001", "11110"}},
    {67, {"01110", "10001", "10000", "10000", "10000", "10001", "01110"}},
    {68, {"11100", "10010", "10001", "10001", "10001", "10010", "11100"}},
    {69, {"11111", "10000", "10000", "11110", "10000", "10000", "11111"}},
    {70, {"11111", "10000", "10000", "11110", "10000", "10000", "10000"}},
    {71, {"01110", "10001", "10000", "10111", "10001", "10001", "01111"}},
    {72, {"10001", "10001", "10001", "11111", "10001", "10001", "10001"}},
    {73, {"01110", "00100", "00100", "00100", "00100", "00100", "01110"}},
    {74, {"00111", "00010", "00010", "00010", "00010", "10010", "01100"}},
    {75, {"10001", "10010", "10100", "11000", "10100", "10010", "10001"}},
    {76, {"10000", "10000", "10000", "10000", "10000", "10000", "11111"}},
    {77, {"10001", "11011", "10101", "10101", "10001", "10001", "10001"}},
    {78, {"10001", "11001", "10101", "10011", "10001", "10001", "10001"}},
    {79, {"01110", "10001", "10001", "10001", "10001", "10001", "01110"}},
    {80, {"11110", "10001", "10001", "11110", "10000", "10000", "10000"}},
    {81, {"01110", "10001", "10001", "10001", "10101", "10010", "01101"}},
    {82, {"11110", "10001", "10001", "11110", "10100", "10010", "10001"}},
    {83, {"01111", "10000", "10000", "01110", "00001", "00001", "11110"}},
    {84, {"11111", "00100", "00100", "00100", "00100", "00100", "00100"}},
    {85, {"10001", "10001", "10001", "10001", "10001", "10001", "01110"}},
    {86, {"10001", "10001", "10001", "10001", "10001", "01010", "00100"}},
    {87, {"10001", "10001", "10001", "10101", "10101", "11011", "10001"}},
    {88, {"10001", "01010", "00100", "00100", "00100", "01010", "10001"}},
    {89, {"10001", "01010", "00100", "00100", "00100", "00100", "00100"}},
    {90, {"11111", "00001", "00010", "00100", "01000", "10000", "11111"}},
    {97, {"00000", "00000", "01110", "00001", "01111", "10001", "01111"}},
    {98, {"10000", "10000", "10110", "11001", "10001", "10001", "11110"}},
    {99, {"00000", "00000", "01110", "10000", "10000", "10001", "01110"}},
    {100, {"00001", "00001", "01101", "10011", "10001", "10001", "01111"}},
    {101, {"00000", "00000", "01110", "10001", "11111", "10000", "01110"}},
    {102, {"00110", "01001", "01000", "11110", "01000", "01000", "01000"}},
    {103, {"00000", "01111", "10001", "10001", "01111", "00001", "01110"}},
    {104, {"10000", "10000", "10110", "11001", "10001", "10001", "10001"}},
    {105, {"00100", "00000", "01100", "00100", "00100", "00100", "01110"}},
    {106, {"00010", "00000", "00110", "00010", "00010", "10010", "01100"}},
    {107, {"10000", "10000", "10010", "10100", "11000", "10100", "10010"}},
    {108, {"01100", "00100", "00100", "00100", "00100", "00100", "01110"}},
    {109, {"00000", "00000", "11010", "10101", "10101", "10101", "10101"}},
    {110, {"00000", "00000", "10110", "11001", "10001", "10001", "10001"}},
    {111, {"00000", "00000", "01110", "10001", "10001", "10001", "01110"}},
    {112, {"00000", "00000", "11110", "10001", "11110", "10000", "10000"}},
    {113, {"00000", "00000", "01101", "10011", "01111", "00001", "00001"}},
    {114, {"00000", "00000", "10110", "11001", "10000", "10000", "10000"}},
    {115, {"00000", "00000", "01111", "10000", "01110", "00001", "11110"}},
    {116, {"01000", "01000", "11100", "01000", "01000", "01001", "00110"}},
    {117, {"00000", "00000", "10001", "10001", "10001", "10011", "01101"}},
    {118, {"00000", "00000", "10001", "10001", "10001", "01010", "00100"}},
    {119, {"00000", "00000", "10001", "10101", "10101", "10101", "01010"}},
    {120, {"00000", "00000", "10001", "01010", "00100", "01010", "10001"}},
    {121, {"00000", "00000", "10001", "10001", "01111", "00001", "01110"}},
    {122, {"00000", "00000", "11111", "00010", "00100", "01000", "11111"}},
    {48, {"01110", "10001", "10011", "10101", "11001", "10001", "01110"}},
    {49, {"00100", "01100", "00100", "00100", "00100", "00100", "01110"}},
    {50, {"01110", "10001", "00001", "00110", "01000", "10000", "11111"}},
    {51, {"11111", "00010", "00100", "00010", "00001", "10001", "01110"}},
    {52, {"00010", "00110", "01010", "10010", "11111", "00010", "00010"}},
    {53, {"11111", "10000", "11110", "00001", "00001", "10001", "01110"}},
    {54, {"00110", "01000", "10000", "11110", "10001", "10001", "01110"}},
    {55, {"11111", "00001", "00010", "00100", "01000", "01000", "01000"}},
    {56, {"01110", "10001", "10001", "01110", "10001", "10001", "01110"}},
    {57, {"01110", "10001", "10001", "01111", "00001", "00010", "01100"}},
    {32, {"00000", "00000", "00000", "00000", "00000", "00000", "00000"}},
    {46, {"00000", "00000", "00000", "00000", "00000", "01100", "01100"}},
    {44, {"00000", "00000", "00000", "00000", "01100", "00100", "01000"}},
    {58, {"00000", "01100", "01100", "00000", "01100", "01100", "00000"}},
    {59, {"00000", "01100", "01100", "00000", "01100", "00100", "01000"}},
    {33, {"00100", "00100", "00100", "00100", "00100", "00000", "00100"}},
    {63, {"01110", "10001", "00001", "00110", "00100", "00000", "00100"}},
    {45, {"00000", "00000", "00000", "01110", "00000", "00000", "00000"}},
    {95, {"00000", "00000", "00000", "00000", "00000", "00000", "11111"}},
    {47, {"00001", "00010", "00010", "00100", "01000", "01000", "10000"}},
    {40, {"00010", "00100", "01000", "01000", "01000", "00100", "00010"}},
    {41, {"01000", "00100", "00010", "00010", "00010", "00100", "01000"}},
    {39, {"00100", "00100", "01000", "00000", "00000", "00000", "00000"}},
    {8212, {"00000", "00000", "00000", "11111", "00000", "00000", "00000"}},
    {183, {"00000", "00000", "00000", "00100", "00000", "00000", "00000"}},
    {61, {"00000", "00000", "11111", "00000", "11111", "00000", "00000"}},
    {37, {"11001", "11010", "00010", "00100", "01000", "01011", "10011"}},
    {43, {"00000", "00100", "00100", "01110", "00100", "00100", "00000"}},
    {42, {"00000", "10101", "01110", "11111", "01110", "10101", "00000"}},
    {60, {"00010", "00100", "01000", "10000", "01000", "00100", "00010"}},
    {62, {"01000", "00100", "00010", "00001", "00010", "00100", "01000"}},
};
static int apr_fonte_base(int codigo) {
    switch (codigo) {
        case 225: return 97;
        case 224: return 97;
        case 226: return 97;
        case 227: return 97;
        case 228: return 97;
        case 233: return 101;
        case 232: return 101;
        case 234: return 101;
        case 235: return 101;
        case 237: return 105;
        case 236: return 105;
        case 238: return 105;
        case 239: return 105;
        case 243: return 111;
        case 242: return 111;
        case 244: return 111;
        case 245: return 111;
        case 246: return 111;
        case 250: return 117;
        case 249: return 117;
        case 251: return 117;
        case 252: return 117;
        case 231: return 99;
        case 241: return 110;
        case 193: return 65;
        case 192: return 65;
        case 194: return 65;
        case 195: return 65;
        case 196: return 65;
        case 201: return 69;
        case 200: return 69;
        case 202: return 69;
        case 203: return 69;
        case 205: return 73;
        case 204: return 73;
        case 206: return 73;
        case 207: return 73;
        case 211: return 79;
        case 210: return 79;
        case 212: return 79;
        case 213: return 79;
        case 214: return 79;
        case 218: return 85;
        case 217: return 85;
        case 219: return 85;
        case 220: return 85;
        case 199: return 67;
        case 209: return 78;
        default: return codigo;
    }
}
static AprImagem apr_imagem_sobrepor(AprImagem base, AprImagem camada,
                                     int64_t x, int64_t y,
                                     double opacidade) {
    AprImagem nova = apr_imagem_copia(base);
    opacidade = apr_parte_presa(opacidade);
    for (int64_t cy = 0; cy < camada.altura; cy++) {
        for (int64_t cx = 0; cx < camada.largura; cx++) {
            int64_t bx = x + cx, by = y + cy;
            if (bx < 0 || by < 0 || bx >= base.largura ||
                by >= base.altura)
                continue;
            AprCor frente = apr_pixel_em(camada, cx, cy);
            frente.alfa = apr_limita_canal((int64_t)floor(
                frente.alfa * opacidade + 0.5));
            apr_pixel_poe(nova.dados, nova.largura, bx, by,
                          apr_cor_sobre(frente,
                                        apr_pixel_em(base, bx, by)));
        }
    }
    return nova;
}
static AprImagem apr_imagem_texto(AprImagem imagem, AprTexto texto,
                                  int64_t x, int64_t y,
                                  int64_t tamanho, AprCor cor) {
    AprImagem nova = apr_imagem_copia(imagem);
    tamanho = tamanho < 1 ? 1 : tamanho > 16 ? 16 : tamanho;
    int64_t cursor = x;
    int64_t i = 0;
    while (i < texto.tamanho) {
        unsigned char b = (unsigned char)texto.dados[i];
        int codigo; int64_t avanco;
        if (b < 0x80) { codigo = b; avanco = 1; }
        else if ((b & 0xE0) == 0xC0 && i + 1 < texto.tamanho) {
            codigo = ((b & 0x1F) << 6) |
                     ((unsigned char)texto.dados[i+1] & 0x3F);
            avanco = 2;
        } else if ((b & 0xF0) == 0xE0 && i + 2 < texto.tamanho) {
            codigo = ((b & 0x0F) << 12) |
                     (((unsigned char)texto.dados[i+1] & 0x3F) << 6) |
                     ((unsigned char)texto.dados[i+2] & 0x3F);
            avanco = 3;
        } else { codigo = -1; avanco = 1; }
        i += avanco;
        codigo = apr_fonte_base(codigo);
        const AprGlifo *glifo = NULL;
        for (size_t g = 0;
             g < sizeof(APR_FONTE_5X7)/sizeof(APR_FONTE_5X7[0]); g++)
            if (APR_FONTE_5X7[g].codigo == codigo) {
                glifo = &APR_FONTE_5X7[g]; break;
            }
        if (glifo != NULL) {
            for (int linha = 0; linha < 7; linha++)
                for (int coluna = 0; coluna < 5; coluna++) {
                    if (glifo->linhas[linha][coluna] != '1') continue;
                    for (int64_t dy = 0; dy < tamanho; dy++)
                        for (int64_t dx = 0; dx < tamanho; dx++) {
                            int64_t px = cursor + coluna*tamanho + dx;
                            int64_t py = y + linha*tamanho + dy;
                            if (px >= 0 && py >= 0 &&
                                px < imagem.largura &&
                                py < imagem.altura)
                                apr_pinta_pixel(nova.dados,
                                                nova.largura,
                                                px, py, cor, 1.0);
                        }
                }
        }
        cursor += 6 * tamanho;
    }
    return nova;
}
/* fatia 21: tipografia vetorial e movimento — mesma fonte de
   tracos como dado, mesma cobertura suave, mesmo pixel do
   interpretador. Tabela identica byte a byte a do Python. */
static const char *APR_FONTE_VETORIAL_TABELA =
    " :24:;!:29:3w2s3w6k/3w7y3w8c;\":2r:3n2s3h40/4s2s4l40;#:48:4j2s418"
    "c/5w2s5e8c/3a4s6n4s/356g6i6g;$:3v:5s3k5n3e5h375a30512w4s2t4j2s49"
    "2u402y3s343m3b3h3j3e3s3e413g4b3j4k3n4r3t4y41544a5a4m5f4w5k565p5f"
    "5u5n605t675y6f606o616y5z7a5w7k5q7t5i805a86508a4p8c4e8c448a3u863l"
    "803f7s3b7j387c/4p2c4p8s;%:58:452w4b2x4h2z4m334r384v3e4y3m503u514"
    "2504a4z4i4w4q4t4x4p534k574e5a485c425c3w5a3r573m533i4x3e4q3c4i3a4"
    "a3a423b3u3d3m3g3e3k383o333u2z3z2x452w/6n2s458c/6n5s6t5t6z5v745z7"
    "9647c6a7f6i7h6q7i6y7i767h7e7e7m7b7t767z71836w866q886k886e8669836"
    "37z5z7t5w7m5t7e5s765s6y5s6q5u6i5x6a6164665z6b5v6h5t6n5s;&:4h:607"
    "k5t7d5j73586r4x6f4n644d5s445i3w573s4w3r4h3v41413o4a3d4l344w30573"
    "25h385n3g5p3p5o405j4c5b4n504z4o5c4e5o465z3x6a3r6l3n6w3o7b3t7p418"
    "04c874r8c558c5i855v7u657o6d7t6j846n8c;':1v:3u2s3l40;(:2i:55324z2"
    "u4s2p4l2o4f2r482x42373x3k3t403q4h3o503n5k3o643q6n3t743x7k427x488"
    "74f8d4l8g4s8f4z8a5582;):2i:2w32332u392p3g2o3n2r3t2x3z37443k49404"
    "c4h4e504e5k4e644c6n4974447k3z7x3t873n8d3g8g398f338a2w82;*:30:4a4"
    "c4a6s/3a4w5a68/5a4w3a68;+:3h:4j4g4j7k/3a605s60;,:24:437o427w4186"
    "3z8g3u8o3n8v3j90;-:2r:3a605160;.:24:3u7y3u8c;/:30:552s3e8c;0:3v:"
    "4p2s4z2u592z5h385p3k5v3y604e644w655f645y626h5y6y5s7d5l7r5d815488"
    "4u8c4l8c4b8842813u7r3n7d3h6y3d6h3a5y3a5f3b4w3f4e3j3y3q3k3y38462z"
    "4g2u4p2s;1:3v:3w3s4s304s8c/3w8c5n8c;2:3v:3n403r3r3x3e45344g2z4t2"
    "w552w5g305p375w3g5z3q5y415w4c5t4k5o4t5e58585h515s4t654k6j4c6w447"
    "93x7k3s7s3l853j893j8c/3j8c608c;3:3v:3n3k3v3d47334j2w4v2w582z5j34"
    "5q3c5v3m5w3w5t475m4i5e4s554z4v544n58/4n584w5b585e5j5k5r5s5x61606"
    "c606q5x765s7k5j7w58864w8c4i8d44893s843l7w3h7n3e7g;4:3v:5e8c5e2s3"
    "e6s696s;5:3v:5w2s3s2s3n54/3n543x504a4u4n4s504v5d505n585u5i5z5u60"
    "68606l5x6z5t7d5n7o5d7z50884n8c4a8b3x863n803h7s3e7j3c7c;6:3v:5s3o"
    "5j3g58364w304l334a3a413k3t3w3n4b3j4s3g563f5m3e613e6g3g6u3j763n7i"
    "3s7s41824c894n8c508b5d875n805u7q5z7d60705x6n5r6a5j60585u4v5s4j5s"
    "475x3v663n6c;7:3v:3e2s652s4n8c;8:3v:4p2s4x2t542w5b305h365m3e5q3m"
    "5t3w5u465t4f5s4p5o4y5k565e5d585i515m4t5o4m5o4e5m475i415d3v563r4y"
    "3n4p3m4f3l463m3w3p3m3t3e3y3644304a2w4i2t4p2s/4p5g4y5h575k5f5o5m5"
    "u5s625w6a5z6k606u60735y7d5u7m5p7u5j815b86538a4u8c4l8c4c8a44863w8"
    "13q7u3l7m3h7d3f733e6u3g6k3j6a3n623t5u405o485k4h5h4p5g;9:3v:3n7g3"
    "v7o477y4j844u81557u5e7k5m785s6t5w6c5y5y605i6153604o5z4a5w3y5s3m5"
    "n3c5e32532v4s2s4f2t422x3s343l3e3g3r3e443h4h3o4u3w54475a4k5c4w5c5"
    "8575k4y5s4s;::24:3u4w3u5a/3u7y3u8c;;:24:3u4w3u5a/437o427w41863z8"
    "g3u8o3n8v3j90;<:38:5e443j5o5e78;=:3h:3a545s54/3a6k5s6k;>:38:3e44"
    "5a5o3e78;?:3h:3j3w3n3n3t3a41304c2w4p2u512w5a325i3a5n3k5o3u5n465j"
    "4g5b4o504w4s544n5e4k5p4j5w/4j7y4j8c;@:5q:5n3063326j376x3f7a3r7k4"
    "47s4k7y51805j7z627v6j7p707f7f747r6q816b885v8c5f8c4z884k81467r3v7"
    "f3l703f6j3b623a5j3c513i4k3q44403r4d3f4r3757325n30/5n4k5v4l624o69"
    "4s6f4y6k556o5d6q5m6r5v6r656p6e6l6m6g6t6a6z63745w775o785g77597552"
    "714w6v4q6o4m6g4k674j5y4j5p4l5g6r7g7n7o;A:44:358c4u2s6i8c/3u6k5u6"
    "k;B:3v:3c2s3c8c/3c2s552s552s5d2t5k2w5q305w37613e643n663w6746664g"
    "644p614y5w555q5c5k5g5d5j555k3c5k/3c5k5a5k5a5k5h5l5o5o5v5s615z656"
    "6696f6b6o6c6y6b78697h657q617x5v845o885h8b5a8c3c8c;C:3z:5s3d5j335"
    "92w4y2s4o2t4d2x43343u3f3m3t3g493c4r3a5a3a5u3c6d3g6v3m7b3u7p43804"
    "d874o8b4y8c59885j815s7r;D:3z:3c2s3c8c/3c2s4w2s4w2s562u5f305o395v"
    "3l6140664i6850695k6864666m61745v7j5o7v5f84568a4w8c3c8c;E:3m:602s"
    "3c2s3c8c608c/3c5k5n5k;F:3h:5w2s3c2s3c8c/3c5k5j5k;G:48:5w3d5n335c"
    "2w512s4q2s4g2w45333w3e3o3r3i463d4o3a563a5p3c683f6q3l763s7l417w4b"
    "854m8a4x8c588a5i855s7w617k687567645a64;H:3z:3c2s3c8c/672s678c/3c"
    "5k675k;I:29:352s4n2s/3w2s3w8c/358c4n8c;J:3d:412s5n2s/5e2s5e705e7"
    "05d795b7i577r527y4w844p884i8b4a8c428b3u883n843h7y3c7r397i3679357"
    "03568;K:3z:3c2s3c8c/652s3q5o/4854698c;L:3h:3c2s3c8c5w8c;M:5h:3a8"
    "c3a2s5j687r2s7r8c;N:48:3c8c3c2s6g8c6g2s;O:48:4w2s572u5i2z5s38603"
    "k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7"
    "r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s;P:3v:3c2s3"
    "c8c/3c2s512s512s592t5h2w5o315v37603f643o663y6748664i644s60515v59"
    "5o5f5h5k595n515o3c5o;Q:48:4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i"
    "5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a"
    "5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/5e706i8g;R:3z:3c2s3c8c/3c2s51"
    "2s512s592t5h2w5o315v37603f643o663y6748664i644s60515v595o5f5h5k59"
    "5n515o3c5o/4w5o525z5a6f5j6w5r7a607p68826e8c;S:3q:5s3k5n3e5h375a3"
    "0512w4s2t4j2s492u402y3s343m3b3h3j3e3s3e413g4b3j4k3n4r3t4y41544a5"
    "a4m5f4w5k565p5f5u5n605t675y6f606o616y5z7a5w7k5q7t5i805a86508a4p8"
    "c4e8c448a3u863l803f7s3b7j387c;T:3v:312s6e2s/4p2s4p8c;U:44:3c2s3c"
    "6k3c6k3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b"
    "6w6c6k6c2s;V:44:332s4u8c6l2s;W:5v:312s4a8c5p4c758c8e2s;X:3v:3a2s"
    "658c/652s3a8c;Y:3z:352s4s586e2s/4s584s8c;Z:3q:3a2s602s3a8c608c;["
    ":2i:4n2s3n2s3n8c4n8c;\\:30:3e2s558c;]:2i:3e2s4e2s4e8c3e8c;^:30:3a"
    "584a405a58;_:3h:35905w90;`:1v:3l2s3w40;a:3m:5n545j4y5d4q554k4v4i"
    "4k4i4a4k404o3q4t3j503e593b5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a"
    "4n8c4x8b56885e845j7x5l7q5n7k/5n4o5n8c;b:3q:3e2s3e8c/4w4k554l5e4p"
    "5n4v5u53605d655o6860696d696q6772637e5x7p5r7x5j845a89518c4r8c4i89"
    "4a84427x3v7p3p7e3m723j6q3j6d3k603n5o3s5d3y53464v4e4p4n4l4w4k;c:3"
    "8:574y504r4s4n4k4k4c4k444n3w4s3p503j593f5k3c5w3a693a6n3c703f7c3j"
    "7n3p7w3w8444894c8c4k8c4s895085577y;d:3q:4e4k4o4l4x4p554v5c535i5d"
    "5n5o5q605r6d5r6q5p725l7e5f7p597x51844s894j8c4a8c40893s843k7x3d7p"
    "387e3472316q316d3260355o3a5d3g533o4v3w4p454l4e4k/5w2s5w8c;e:3h:5"
    "p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3"
    "g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c;f:29:4n"
    "3c4i374c30452w3z2x3u313q383o3d3n3k3n443n4e3n4q3n553n5l3n623n6i3n"
    "6z3n7e3n7s3n833n8c/33544n54;g:3m:4g4k4p4l4w4p534v5a535f5d5j5o5m6"
    "05n6d5n6q5l725h7e5d7p577x50844s894l8c4c8c44893x843q7x3k7p3g7e3c7"
    "23a6q3a6d3b603e5o3i5d3n533t4v414p484l4g4k/5n4s5n885n885n8i5m8w5j"
    "985d9i559q4w9w4m9z4b9y419w3t9q3n9i3j9c;h:3q:3e2s3e8c/3e643f5t3i5"
    "j3m593s503z4t474o4g4l4p4k4z4l574o5g4t5n505t595x5j605t6064608c;i:"
    "1v:3q4s3q8c/3q3i3q3w;j:20:454s458g458g438q41943w9g3q9n3h9s3a9u34"
    "9s309n2w9k/453i453w;k:3h:3e2s3e8c/5s4o3s6o/4a645w8c;l:1v:3q2s3q3"
    "03q3b3q3o3p423p4i3p4y3p5f3p5w3p6c3p6q3p743p7f3q7o3q873s883u883y8"
    "b448c488c;m:5m:3c4s3c8c/3c643d5t3f5j3j593o503u4t414o494l4g4k4o4l"
    "4w4o534t59505e595i5j5k5t5l645l8c/5l645m5t5o5j5s595x50634t6a4o6h4"
    "l6p4k6x4l754o7c4t7i507n597q5j7t5t7t647t8c;n:3q:3e4s3e8c/3e643f5t"
    "3i5j3m593s503z4t474o4g4l4p4k4z4l574o5g4t5n505t595x5j605t6064608c"
    ";o:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57"
    "844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w"
    "4v434p4c4l4l4k;p:3q:3e4s3e9w/4w4k554l5e4p5n4v5u53605d655o6860696"
    "d696q6772637e5x7p5r7x5j845a89518c4r8c4i894a84427x3v7p3p7e3m723j6"
    "q3j6d3k603n5o3s5d3y53464v4e4p4n4l4w4k;q:3q:4e4k4o4l4x4p554v5c535"
    "i5d5n5o5q605r6d5r6q5p725l7e5f7p597x51844s894j8c4a8c40893s843k7x3"
    "d7p387e3472316q316d3260355o3a5d3g533o4v3w4p454l4e4k/5w4s5w9w/5w9"
    "w6c9e;r:2i:3e4s3e8c/3e683f5y3g5k3j583q4z404s4a4o4k4p4t4u51505459"
    "555k555s;s:34:5a5855524z4u4s4o4j4l4a4j414k3t4o3m4t3h503e583d5g3e"
    "5o3h5v3l623s68416e4d6j4n6o4w6t546y5a745d7c5f7k5e7s5a7z54854w8a4m"
    "8d4b8d418c3r873i813c7w;t:2i:413k413t4145414j404z405g405x406e406t"
    "4076417g437y46834a864g8a4o8b4u8c/38504w50;u:3q:3e4s3e703e703f793"
    "i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s;"
    "v:3d:354s4g8c5s4s;w:54:314s418c5c5g6n8c7n4s;x:38:3a4s5j8c/5j4s3a"
    "8c;y:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k9t3b9v359"
    "w;z:34:3c4s5e4s3c8c5e8c;{:2r:4s2s4l2t4c2v4530423b413q4144414g424"
    "r41503t583j5e3e5k3j5q3t5w4164426d416o4170417e427t45844c894l8b4s8"
    "c;|:1v:3q2s3q8c;}:2r:3j2s3p2t3y2v4530483b493q4a44494g484r4a504h5"
    "84r5e4w5k4r5q4h5w4a64486d496o4a70497e487t45843y893p8b3j8c;~:3h:3"
    "5643c5v3m5i3w5c465j4h5x4s64535x5e5k5n5c5t5f5y5m605s;¡:29:3w2s3w3"
    "6/3w4k3w8c;§:3h:5j3o5e3h583751304r2w4f2v452w3x313p383l3g3k3p3n3z"
    "3s48414e4c4j4n4o4x4u57505e585i5i5k5t5j645f6d586m516s4r6w4f6x456w"
    "3x6q3q6i3l6c/5j5o5e5h585751504r4w4f4v454w3x513p583l5g3k5p3n5z3s6"
    "8416e4c6j4n6o4x6u57715e785i7g5k7o5j7w5e8356884w8c4k8d478b3w883p8"
    "23k7u3h7o;«:3z:4w4c3n5o4w70/654c4w5o6570;°:2i:412w462x4c2y4h314l"
    "354p394r3f4t3k4u3q4u3x4s424q484n4d4j4h4e4k494n444o3y4o3t4n3n4k3j"
    "4h3f4d3c483942383x383q393k3a3f3d393h353l313q2y3v2x412w;·:1v:3q5u"
    "3q66;»:3z:4n4c5w5o4n70/3e4c4n5o3e70;¿:3h:3j783n7h3t7u41844c884p8"
    "a51885a825i7u5n7k5o7a5n6y5j6o5b6g50684s604n5q4k5f4j58/4j2s4j36;À"
    ":44:358c4u2s6i8c/3u6k5u6k/5c2c4c1c;Á:44:358c4u2s6i8c/3u6k5u6k/4c"
    "2c5c1c;Â:44:358c4u2s6i8c/3u6k5u6k/412c4u1e5n2c;Ã:44:358c4u2s6i8c"
    "/3u6k5u6k/3w22411v471l4e1g4l1n4s1z4y2655215b1q5g1k5m1n5q1t5u1y;Ä"
    ":44:358c4u2s6i8c/3u6k5u6k/481u4826/5g1u5g26;Ç:3z:5s3d5j33592w4y2"
    "s4o2t4d2x43343u3f3m3t3g493c4r3a5a3a5u3c6d3g6v3m7b3u7p43804d874o8"
    "b4y8c59885j815s7r/538g508n4w8w4s944n994h9d4c9e48994592438w;È:3m:"
    "602s3c2s3c8c608c/3c5k5n5k/532c431c;É:3m:602s3c2s3c8c608c/3c5k5n5"
    "k/432c531c;Ê:3m:602s3c2s3c8c608c/3c5k5n5k/3s2c4l1e5e2c;Ë:3m:602s"
    "3c2s3c8c608c/3c5k5n5k/3z1u3z26/571u5726;Ì:29:352s4n2s/3w2s3w8c/3"
    "58c4n8c/4e2c3e1c;Í:29:352s4n2s/3w2s3w8c/358c4n8c/3e2c4e1c;Î:29:3"
    "52s4n2s/3w2s3w8c/358c4n8c/332c3w1e4p2c;Ï:29:352s4n2s/3w2s3w8c/35"
    "8c4n8c/3a1u3a26/4j1u4j26;Ñ:48:3c8c3c2s6g8c6g2s/3z22431v4a1l4g1g4"
    "n1n4u1z512657215d1q5j1k5o1n5t1t5w1y;Ò:48:4w2s572u5i2z5s38603k683"
    "y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7"
    "d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/5e2c4e1c;Ó:48:"
    "4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88"
    "528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z"
    "4l2u4w2s/4e2c5e1c;Ô:48:4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i5y6"
    "f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a5f3"
    "c4w3f4e3l3y3s3k41384b2z4l2u4w2s/432c4w1e5p2c;Õ:48:4w2s572u5i2z5s"
    "38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845"
    "813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/3z224"
    "31v4a1l4g1g4n1n4u1z512657215d1q5j1k5o1n5t1t5w1y;Ö:48:4w2s572u5i2"
    "z5s38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8"
    "845813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/4a"
    "1u4a26/5j1u5j26;Ù:44:3c2s3c6k3c6k3d6w3g783l7k3s7t408149874j8b4u8"
    "c548b5e875o815w7t637k68786b6w6c6k6c2s/5c2c4c1c;Ú:44:3c2s3c6k3c6k"
    "3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b6w6c6k"
    "6c2s/4c2c5c1c;Û:44:3c2s3c6k3c6k3d6w3g783l7k3s7t408149874j8b4u8c5"
    "48b5e875o815w7t637k68786b6w6c6k6c2s/412c4u1e5n2c;Ü:44:3c2s3c6k3c"
    "6k3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b6w6c"
    "6k6c2s/481u4826/5g1u5g26;Ý:3z:352s4s586e2s/4s584s8c/4a2c5a1c;à:3"
    "m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b5k3a5w3a6a3b6q3e"
    "743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n7k/5n4o5n8c/533u"
    "432u;á:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b5k3a5w3a"
    "6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n7k/5n4o5"
    "n8c/433u532u;â:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b"
    "5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n"
    "7k/5n4o5n8c/3s3u4l2w5e3u;ã:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q"
    "4t3j503e593b5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e"
    "845j7x5l7q5n7k/5n4o5n8c/3n3k3s3d3y33452y4c354j3h4p3o4w3j52385732"
    "5d355h3b5l3g;ä:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b"
    "5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n"
    "7k/5n4o5n8c/3z3c3z3o/573c573o;ç:38:574y504r4s4n4k4k4c4k444n3w4s3"
    "p503j593f5k3c5w3a693a6n3c703f7c3j7n3p7w3w8444894c8c4k8c4s8950855"
    "77y/4p8g4n8n4j8w4e944999439d3z9e3v993s923q8w;è:3h:5p605n5q5j5c5e"
    "50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3g753l7h3s7s40"
    "8149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/513u412u;é:3h:5p605n"
    "5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3g753l"
    "7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/413u512u;ê:3"
    "h:5p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c"
    "6s3g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/3q3u"
    "4j2w5c3u;ë:3h:5p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c"
    "5s3a643a6g3c6s3g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3"
    "c6c5p6c/3w3c3w3o/553c553o;ì:1v:3q4s3q8c/483u382u;í:1v:3q4s3q8c/3"
    "83u482u;î:1v:3q4s3q8c/2w3u3q2w4j3u;ï:1v:3q4s3q8c/333c333o/4c3c4c"
    "3o;ñ:3q:3e4s3e8c/3e643f5t3i5j3m593s503z4t474o4g4l4p4k4z4l574o5g4"
    "t5n505t595x5j605t6064608c/3q3k3u3d4133482y4e354l3h4s3o4y3j54385a"
    "325f355k3b5n3g;ò:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t72"
    "5q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b60"
    "3e5o3j5d3o533w4v434p4c4l4l4k/533u432u;ó:3m:4l4k4u4l524p5a4v5h535"
    "n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3"
    "l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/433u532u;ô:3"
    "m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57844y"
    "894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w4v43"
    "4p4c4l4l4k/3s3u4l2w5e3u;õ:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6"
    "d5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6"
    "q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/3n3k3s3d3y33452y4c354j3h4p"
    "3o4w3j523857325d355h3b5l3g;ö:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v60"
    "5w6d5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d72"
    "3a6q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/3z3c3z3o/573c573o;ù:3q:"
    "3e4s3e703e703f793i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r"
    "5x7i60796070604s/553u452u;ú:3q:3e4s3e703e703f793i7i3m7r3s7y3z844"
    "7884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s/453u552u;û:3q:3e"
    "4s3e703e703f793i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r5x"
    "7i60796070604s/3u3u4n2w5g3u;ü:3q:3e4s3e703e703f793i7i3m7r3s7y3z8"
    "447884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s/413c413o/5a3c5"
    "a3o;ý:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k9t3b9v35"
    "9w/3z3u4y2u;ÿ:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k"
    "9t3b9v359w/3u3c3u3o/533c533o;–:3h:3a605s60;—:58:35607n60;•:2i:41"
    "5m4162;…:4h:3n7y3n8c/517y518c/6e7y6e8c;€:3z:603g5r365g30552w4u2x"
    "4j3149383z3i3r3w3l4b3h4s3f5b3f5t3h6c3l6t3r783z7m497w4j834u875588"
    "5g845r7y607o/3a505a50/3a645a64";
typedef struct { int codigo; double avanco; int inicio;
                 int quantidade; } AprGlifoVetorial;
static AprGlifoVetorial *apr_fonte_glifos = NULL;
static double *apr_fonte_segmentos = NULL;
static int apr_fonte_quantidade = 0;
static int apr_de_base36(const char *texto) {
    int valores[2];
    for (int i = 0; i < 2; i++)
        valores[i] = texto[i] >= '0' && texto[i] <= '9'
                         ? texto[i] - '0'
                         : texto[i] - 'a' + 10;
    return valores[0] * 36 + valores[1];
}
static int apr_decodifica_ponto(const char *dados, int64_t tamanho,
                                int64_t *avanco) {
    unsigned char b = (unsigned char)dados[0];
    if (b < 0x80) { *avanco = 1; return b; }
    if ((b & 0xE0) == 0xC0 && tamanho > 1) {
        *avanco = 2;
        return ((b & 0x1F) << 6) |
               ((unsigned char)dados[1] & 0x3F);
    }
    if ((b & 0xF0) == 0xE0 && tamanho > 2) {
        *avanco = 3;
        return ((b & 0x0F) << 12) |
               (((unsigned char)dados[1] & 0x3F) << 6) |
               ((unsigned char)dados[2] & 0x3F);
    }
    if ((b & 0xF8) == 0xF0 && tamanho > 3) {
        *avanco = 4;
        return ((b & 0x07) << 18) |
               (((unsigned char)dados[1] & 0x3F) << 12) |
               (((unsigned char)dados[2] & 0x3F) << 6) |
               ((unsigned char)dados[3] & 0x3F);
    }
    *avanco = 1;
    return -1;
}
static void apr_fonte_vetorial_carrega(void) {
    if (apr_fonte_glifos) return;
    const char *tabela = APR_FONTE_VETORIAL_TABELA;
    int64_t comprimento = (int64_t)strlen(tabela);
    apr_fonte_glifos = apr_aloca_versao(
        sizeof(AprGlifoVetorial) * 512);
    apr_fonte_segmentos = apr_aloca_versao(
        sizeof(double) * (size_t)(comprimento + 1024));
    int64_t i = 0;
    int segmentos = 0;
    while (i < comprimento) {
        int64_t avanco_bytes;
        int codigo = apr_decodifica_ponto(
            tabela + i, comprimento - i, &avanco_bytes);
        i += avanco_bytes + 1; /* caractere e ':' */
        double avanco = apr_de_base36(tabela + i) / 200.0;
        i += 3; /* avanco e ':' */
        int inicio = segmentos;
        while (i < comprimento && tabela[i] != ';') {
            double pontos[1024];
            int quantidade_pontos = 0;
            while (i < comprimento && tabela[i] != ';' &&
                   tabela[i] != '/') {
                pontos[quantidade_pontos * 2] =
                    (apr_de_base36(tabela + i) - 100) / 200.0;
                pontos[quantidade_pontos * 2 + 1] =
                    (apr_de_base36(tabela + i + 2) - 100) / 200.0;
                quantidade_pontos++;
                i += 4;
            }
            if (quantidade_pontos == 1) {
                apr_fonte_segmentos[segmentos * 4] = pontos[0];
                apr_fonte_segmentos[segmentos * 4 + 1] =
                    pontos[1];
                apr_fonte_segmentos[segmentos * 4 + 2] = pontos[0];
                apr_fonte_segmentos[segmentos * 4 + 3] =
                    pontos[1];
                segmentos++;
            }
            for (int p = 0; p + 1 < quantidade_pontos; p++) {
                apr_fonte_segmentos[segmentos * 4] =
                    pontos[p * 2];
                apr_fonte_segmentos[segmentos * 4 + 1] =
                    pontos[p * 2 + 1];
                apr_fonte_segmentos[segmentos * 4 + 2] =
                    pontos[p * 2 + 2];
                apr_fonte_segmentos[segmentos * 4 + 3] =
                    pontos[p * 2 + 3];
                segmentos++;
            }
            if (i < comprimento && tabela[i] == '/') i++;
        }
        i++; /* ';' ou fim */
        apr_fonte_glifos[apr_fonte_quantidade] =
            (AprGlifoVetorial){codigo, avanco, inicio,
                               segmentos - inicio};
        apr_fonte_quantidade++;
    }
}
static const AprGlifoVetorial *apr_glifo_vetorial(int codigo) {
    apr_fonte_vetorial_carrega();
    for (int i = 0; i < apr_fonte_quantidade; i++)
        if (apr_fonte_glifos[i].codigo == codigo)
            return &apr_fonte_glifos[i];
    return NULL;
}
static double apr_largura_texto_vetorial(AprTexto texto,
                                         double tamanho,
                                         double espacamento) {
    if (texto.tamanho == 0 || !isfinite(tamanho) ||
        !isfinite(espacamento) || tamanho <= 0.0)
        return 0.0;
    AprTexto plano = apr_texto_plano(texto);
    double soma = 0.0;
    int64_t quantidade = 0;
    int64_t i = 0;
    while (i < plano.tamanho) {
        int64_t avanco_bytes;
        int codigo = apr_decodifica_ponto(
            plano.dados + i, plano.tamanho - i, &avanco_bytes);
        i += avanco_bytes;
        const AprGlifoVetorial *glifo =
            apr_glifo_vetorial(codigo);
        soma += glifo ? glifo->avanco : 0.70;
        quantidade++;
    }
    return soma * tamanho + espacamento * (quantidade - 1);
}
static AprImagem apr_imagem_texto_vetorial(
        AprImagem imagem, AprTexto texto, double x, double y,
        double tamanho, double peso, double espacamento,
        AprCor cor) {
    if (imagem.largura == 0 || cor.alfa == 0 ||
        texto.tamanho == 0 || !isfinite(x) || !isfinite(y) ||
        !isfinite(tamanho) || !isfinite(peso) ||
        !isfinite(espacamento) || tamanho <= 0.0)
        return apr_reter_imagem(imagem);
    peso = peso < 0.02 ? 0.02 : peso > 0.40 ? 0.40 : peso;
    double raio = peso * tamanho / 2.0;
    AprImagem nova = apr_imagem_copia(imagem);
    int64_t total = imagem.largura * imagem.altura;
    double *cobertura = apr_aloca_versao(
        sizeof(double) * (size_t)total);
    memset(cobertura, 0, sizeof(double) * (size_t)total);
    static const double desconhecido[16] = {
        0.08, 0.0, 0.62, 0.0, 0.62, 0.0, 0.62, 1.0,
        0.62, 1.0, 0.08, 1.0, 0.08, 1.0, 0.08, 0.0};
    AprTexto plano = apr_texto_plano(texto);
    double cursor = x;
    int64_t i = 0;
    while (i < plano.tamanho) {
        int64_t avanco_bytes;
        int codigo = apr_decodifica_ponto(
            plano.dados + i, plano.tamanho - i, &avanco_bytes);
        i += avanco_bytes;
        const AprGlifoVetorial *glifo =
            apr_glifo_vetorial(codigo);
        double avanco = glifo ? glifo->avanco : 0.70;
        const double *segmentos = glifo
            ? apr_fonte_segmentos + glifo->inicio * 4
            : desconhecido;
        int quantidade = glifo ? glifo->quantidade : 4;
        if (cursor + avanco * tamanho + raio >= 0.0 &&
            cursor - raio < imagem.largura) {
            for (int s = 0; s < quantidade; s++) {
                double x1 = cursor + segmentos[s * 4] * tamanho;
                double y1 = y + segmentos[s * 4 + 1] * tamanho;
                double x2 = cursor +
                            segmentos[s * 4 + 2] * tamanho;
                double y2 = y + segmentos[s * 4 + 3] * tamanho;
                int64_t px0 = (int64_t)floor(
                    (x1 < x2 ? x1 : x2) - raio - 1.0);
                int64_t py0 = (int64_t)floor(
                    (y1 < y2 ? y1 : y2) - raio - 1.0);
                int64_t px1 = (int64_t)ceil(
                    (x1 > x2 ? x1 : x2) + raio + 1.0);
                int64_t py1 = (int64_t)ceil(
                    (y1 > y2 ? y1 : y2) + raio + 1.0);
                if (px0 < 0) px0 = 0;
                if (py0 < 0) py0 = 0;
                if (px1 > imagem.largura)
                    px1 = imagem.largura;
                if (py1 > imagem.altura) py1 = imagem.altura;
                double dx = x2 - x1, dy = y2 - y1;
                double comprimento2 = dx * dx + dy * dy;
                for (int64_t py = py0; py < py1; py++) {
                    double centro_y = py + 0.5;
                    for (int64_t px = px0; px < px1; px++) {
                        double centro_x = px + 0.5;
                        double parte = 0.0;
                        if (comprimento2 != 0.0) {
                            parte = ((centro_x - x1) * dx +
                                     (centro_y - y1) * dy) /
                                    comprimento2;
                            parte = parte < 0.0 ? 0.0
                                    : parte > 1.0 ? 1.0 : parte;
                        }
                        double ex = centro_x - (x1 + parte * dx);
                        double ey = centro_y - (y1 + parte * dy);
                        double distancia =
                            sqrt(ex * ex + ey * ey);
                        double valor = raio + 0.5 - distancia;
                        if (valor <= 0.0) continue;
                        if (valor > 1.0) valor = 1.0;
                        double *alvo = &cobertura[
                            py * imagem.largura + px];
                        if (valor > *alvo) *alvo = valor;
                    }
                }
            }
        }
        cursor += avanco * tamanho + espacamento;
    }
    for (int64_t py = 0; py < imagem.altura; py++)
        for (int64_t px = 0; px < imagem.largura; px++) {
            double valor = cobertura[py * imagem.largura + px];
            if (valor > 0.0)
                apr_pinta_pixel(nova.dados, nova.largura, px, py,
                                cor, valor);
        }
    apr_libera_versao(cobertura);
    return nova;
}
/* Fatia 22 (secao 7.15) — fonte tipografica verdadeira (TTF).
   Espelho do interpretador: parser proprio (cmap formato 4,
   glyf simples e composto, hmtx, head/hhea/maxp, loca curto ou
   longo), validacao inteira na carga, ErroDeFonte nomeado com
   detalhe fixo, preenchimento nonzero, curva quadratica em 16
   segmentos fixos e superamostragem deterministica 4x4 com
   mascara de subamostras unida na cadeia inteira. Soma de
   verificacao nao conferida; hinting ignorado. */
typedef struct { double x; double y; bool na_curva; }
    AprFontePonto;
typedef struct { AprFontePonto *pontos; int64_t quantidade; }
    AprFonteContorno;
typedef struct { AprFonteContorno *contornos; int64_t quantidade; }
    AprFonteContornos;
typedef struct { int64_t bandeiras; int64_t componente;
                 int64_t arg1; int64_t arg2;
                 double a; double b; double c; double d; }
    AprFonteComponente;
typedef struct {
    const uint8_t *dados; int64_t quantidade;
    int64_t unidades_por_em; int64_t ascendente;
    int64_t descendente; int64_t linha;
    int64_t quantidade_glifos; int64_t metricas;
    int64_t hmtx; int64_t cmap_sub; int64_t cmap_seg;
    int64_t glyf; int64_t loca; int64_t formato_loca;
    int64_t *emprestadas;
} AprFonteInfo;
static AprTexto apr_fonte_texto(const char *s) {
    return (AprTexto){s, (int64_t)strlen(s)};
}
static bool apr_fonte_falha(AprResultadoFonte *r, int estado,
                            const char *detalhe) {
    r->estado = estado;
    r->fonte = (AprFonte){{NULL, 0, NULL}};
    r->detalhe = apr_fonte_texto(detalhe);
    return false;
}
static int64_t apr_fonte_u16(const uint8_t *d, int64_t pos) {
    return ((int64_t)d[pos] << 8) | d[pos + 1];
}
static int64_t apr_fonte_i16(const uint8_t *d, int64_t pos) {
    int64_t v = apr_fonte_u16(d, pos);
    return v >= 32768 ? v - 65536 : v;
}
static uint32_t apr_fonte_u32(const uint8_t *d, int64_t pos) {
    return ((uint32_t)d[pos] << 24) | ((uint32_t)d[pos + 1] << 16) |
           ((uint32_t)d[pos + 2] << 8) | (uint32_t)d[pos + 3];
}
static int64_t apr_fonte_loca(const AprFonteInfo *info, int64_t g) {
    if (info->formato_loca == 0)
        return apr_fonte_u16(info->dados, info->loca + 2 * g) * 2;
    return (int64_t)apr_fonte_u32(info->dados, info->loca + 4 * g);
}
static void apr_fonte_contornos_libera(AprFonteContornos c) {
    for (int64_t i = 0; i < c.quantidade; i++)
        apr_libera_versao(c.contornos[i].pontos);
    apr_libera_versao(c.contornos);
}
/* tipo: 0 vazio, 1 simples (contornos), 2 composto (componentes) */
static bool apr_fonte_glifo_bruto(const AprFonteInfo *info,
                                  int64_t glifo, int *tipo,
                                  AprFonteContornos *simples,
                                  AprFonteComponente **componentes,
                                  int64_t *quantidade_componentes,
                                  AprResultadoFonte *erro) {
    const uint8_t *d = info->dados;
    int64_t inicio = apr_fonte_loca(info, glifo);
    int64_t fim = apr_fonte_loca(info, glifo + 1);
    *simples = (AprFonteContornos){NULL, 0};
    *componentes = NULL;
    *quantidade_componentes = 0;
    if (inicio == fim) { *tipo = 0; return true; }
    int64_t pos = info->glyf + inicio;
    int64_t limite = info->glyf + fim;
    if (fim - inicio < 10)
        return apr_fonte_falha(erro, 4, "glyf");
    int64_t contornos_qtd = apr_fonte_i16(d, pos);
    if (contornos_qtd < -1)
        return apr_fonte_falha(erro, 4, "glyf");
    if (contornos_qtd >= 0) {
        *tipo = 1;
        if (contornos_qtd == 0) return true;
        if (pos + 10 + 2 * contornos_qtd + 2 > limite)
            return apr_fonte_falha(erro, 4, "glyf");
        int64_t *fins = apr_aloca_versao_qtd(
            sizeof(int64_t), contornos_qtd);
        for (int64_t i = 0; i < contornos_qtd; i++)
            fins[i] = apr_fonte_u16(d, pos + 10 + 2 * i);
        for (int64_t i = 1; i < contornos_qtd; i++)
            if (fins[i] <= fins[i - 1]) {
                apr_libera_versao(fins);
                return apr_fonte_falha(erro, 4, "glyf");
            }
        int64_t pontos_qtd = fins[contornos_qtd - 1] + 1;
        int64_t cursor = pos + 10 + 2 * contornos_qtd;
        int64_t instrucoes = apr_fonte_u16(d, cursor);
        cursor += 2 + instrucoes;
        if (cursor > limite) {
            apr_libera_versao(fins);
            return apr_fonte_falha(erro, 4, "glyf");
        }
        uint8_t *bandeiras = apr_aloca_versao_qtd(
            sizeof(uint8_t), pontos_qtd);
        int64_t lidas = 0;
        while (lidas < pontos_qtd) {
            if (cursor >= limite) {
                apr_libera_versao(fins);
                apr_libera_versao(bandeiras);
                return apr_fonte_falha(erro, 4, "glyf");
            }
            uint8_t bandeira = d[cursor++];
            bandeiras[lidas++] = bandeira;
            if (bandeira & 0x08) {
                if (cursor >= limite) {
                    apr_libera_versao(fins);
                    apr_libera_versao(bandeiras);
                    return apr_fonte_falha(erro, 4, "glyf");
                }
                int64_t repete = d[cursor++];
                for (int64_t i = 0; i < repete; i++) {
                    if (lidas >= pontos_qtd) {
                        apr_libera_versao(fins);
                        apr_libera_versao(bandeiras);
                        return apr_fonte_falha(erro, 4, "glyf");
                    }
                    bandeiras[lidas++] = bandeira;
                }
            }
        }
        double *xs = apr_aloca_versao_qtd(sizeof(double), pontos_qtd);
        double *ys = apr_aloca_versao_qtd(sizeof(double), pontos_qtd);
        int64_t x = 0, y = 0;
        for (int64_t i = 0; i < pontos_qtd; i++) {
            uint8_t bandeira = bandeiras[i];
            if (bandeira & 0x02) {
                if (cursor >= limite) goto simples_invalido;
                int64_t delta = d[cursor++];
                x += (bandeira & 0x10) ? delta : -delta;
            } else if (!(bandeira & 0x10)) {
                if (cursor + 2 > limite) goto simples_invalido;
                x += apr_fonte_i16(d, cursor);
                cursor += 2;
            }
            xs[i] = (double)x;
        }
        for (int64_t i = 0; i < pontos_qtd; i++) {
            uint8_t bandeira = bandeiras[i];
            if (bandeira & 0x04) {
                if (cursor >= limite) goto simples_invalido;
                int64_t delta = d[cursor++];
                y += (bandeira & 0x20) ? delta : -delta;
            } else if (!(bandeira & 0x20)) {
                if (cursor + 2 > limite) goto simples_invalido;
                y += apr_fonte_i16(d, cursor);
                cursor += 2;
            }
            ys[i] = (double)y;
        }
        simples->contornos = apr_aloca_versao_qtd(
            sizeof(AprFonteContorno), contornos_qtd);
        simples->quantidade = contornos_qtd;
        int64_t comeco = 0;
        for (int64_t c = 0; c < contornos_qtd; c++) {
            int64_t qtd = fins[c] - comeco + 1;
            simples->contornos[c].pontos = apr_aloca_versao_qtd(
                sizeof(AprFontePonto), qtd);
            simples->contornos[c].quantidade = qtd;
            for (int64_t i = 0; i < qtd; i++)
                simples->contornos[c].pontos[i] =
                    (AprFontePonto){xs[comeco + i], ys[comeco + i],
                                    (bandeiras[comeco + i] & 0x01) != 0};
            comeco = fins[c] + 1;
        }
        apr_libera_versao(fins);
        apr_libera_versao(bandeiras);
        apr_libera_versao(xs);
        apr_libera_versao(ys);
        return true;
    simples_invalido:
        apr_libera_versao(fins);
        apr_libera_versao(bandeiras);
        apr_libera_versao(xs);
        apr_libera_versao(ys);
        return apr_fonte_falha(erro, 4, "glyf");
    }
    *tipo = 2;
    int64_t cursor = pos + 10;
    int64_t capacidade = 0;
    while (true) {
        if (cursor + 4 > limite) goto composto_invalido;
        int64_t bandeiras = apr_fonte_u16(d, cursor);
        int64_t componente = apr_fonte_u16(d, cursor + 2);
        cursor += 4;
        if (componente >= info->quantidade_glifos)
            goto composto_invalido;
        int64_t arg1, arg2;
        if (bandeiras & 0x0001) {
            if (cursor + 4 > limite) goto composto_invalido;
            arg1 = apr_fonte_i16(d, cursor);
            arg2 = apr_fonte_i16(d, cursor + 2);
            cursor += 4;
        } else {
            if (cursor + 2 > limite) goto composto_invalido;
            if (bandeiras & 0x0002) {
                arg1 = d[cursor] >= 128 ? (int64_t)d[cursor] - 256
                                        : d[cursor];
                arg2 = d[cursor + 1] >= 128
                           ? (int64_t)d[cursor + 1] - 256
                           : d[cursor + 1];
            } else {
                arg1 = d[cursor];
                arg2 = d[cursor + 1];
            }
            cursor += 2;
        }
        double a = 1.0, b = 0.0, c = 0.0, dd = 1.0;
        if (bandeiras & 0x0008) {
            if (cursor + 2 > limite) goto composto_invalido;
            a = dd = apr_fonte_i16(d, cursor) / 16384.0;
            cursor += 2;
        } else if (bandeiras & 0x0040) {
            if (cursor + 4 > limite) goto composto_invalido;
            a = apr_fonte_i16(d, cursor) / 16384.0;
            dd = apr_fonte_i16(d, cursor + 2) / 16384.0;
            cursor += 4;
        } else if (bandeiras & 0x0080) {
            if (cursor + 8 > limite) goto composto_invalido;
            a = apr_fonte_i16(d, cursor) / 16384.0;
            b = apr_fonte_i16(d, cursor + 2) / 16384.0;
            c = apr_fonte_i16(d, cursor + 4) / 16384.0;
            dd = apr_fonte_i16(d, cursor + 6) / 16384.0;
            cursor += 8;
        }
        if (*quantidade_componentes == capacidade) {
            capacidade = capacidade ? capacidade * 2 : 4;
            AprFonteComponente *novo = realloc(
                *componentes,
                sizeof(AprFonteComponente) * (size_t)capacidade);
            if (!novo) { fprintf(stderr, "sem memória\n"); exit(1); }
            *componentes = novo;
        }
        (*componentes)[(*quantidade_componentes)++] =
            (AprFonteComponente){bandeiras, componente, arg1, arg2,
                                 a, b, c, dd};
        if (!(bandeiras & 0x0020)) break;
    }
    for (int64_t i = 0; i < *quantidade_componentes; i++) {
        if ((*componentes)[i].bandeiras & 0x0100) {
            if (cursor + 2 > limite) goto composto_invalido;
            int64_t instrucoes = apr_fonte_u16(d, cursor);
            if (cursor + 2 + instrucoes > limite)
                goto composto_invalido;
            break;
        }
    }
    return true;
composto_invalido:
    apr_libera_versao(*componentes);
    *componentes = NULL;
    *quantidade_componentes = 0;
    return apr_fonte_falha(erro, 4, "glyf");
}
static bool apr_fonte_contagem(AprFonteInfo *info, int64_t glifo,
                               int64_t *contagens, int64_t *pilha,
                               int64_t profundidade,
                               AprResultadoFonte *erro) {
    if (contagens[glifo] >= 0) return true;
    if (profundidade > 16)
        return apr_fonte_falha(
            erro, 4, "glyf: composto cíclico ou fundo demais");
    for (int64_t i = 0; i < profundidade; i++)
        if (pilha[i] == glifo)
            return apr_fonte_falha(
                erro, 4, "glyf: composto cíclico ou fundo demais");
    int tipo;
    AprFonteContornos simples;
    AprFonteComponente *componentes;
    int64_t quantidade_componentes;
    if (!apr_fonte_glifo_bruto(info, glifo, &tipo, &simples,
                               &componentes,
                               &quantidade_componentes, erro))
        return false;
    int64_t total = 0;
    if (tipo == 1) {
        for (int64_t i = 0; i < simples.quantidade; i++)
            total += simples.contornos[i].quantidade;
        apr_fonte_contornos_libera(simples);
    } else if (tipo == 2) {
        pilha[profundidade] = glifo;
        for (int64_t i = 0; i < quantidade_componentes; i++) {
            AprFonteComponente comp = componentes[i];
            if (!apr_fonte_contagem(info, comp.componente, contagens,
                                    pilha, profundidade + 1, erro)) {
                apr_libera_versao(componentes);
                return false;
            }
            int64_t pontos = contagens[comp.componente];
            if (!(comp.bandeiras & 0x0002)) {
                if (comp.arg1 < 0 || comp.arg1 >= total ||
                    comp.arg2 < 0 || comp.arg2 >= pontos) {
                    apr_libera_versao(componentes);
                    return apr_fonte_falha(
                        erro, 4,
                        "glyf: ponto de encaixe fora do glifo");
                }
            }
            if ((comp.bandeiras & 0x0200) &&
                info->emprestadas[glifo] < 0)
                info->emprestadas[glifo] = comp.componente;
            total += pontos;
        }
        apr_libera_versao(componentes);
    }
    contagens[glifo] = total;
    return true;
}
static bool apr_fonte_analisa(AprOctetos octetos,
                              AprFonteInfo *info,
                              AprResultadoFonte *erro) {
    const uint8_t *d = octetos.dados;
    int64_t quantidade = octetos.quantidade;
    memset(info, 0, sizeof(*info));
    info->dados = d;
    info->quantidade = quantidade;
    if (quantidade < 12)
        return apr_fonte_falha(erro, 1, "cabeçalho curto");
    uint32_t assinatura = apr_fonte_u32(d, 0);
    if (assinatura == 0x4F54544Fu)
        return apr_fonte_falha(
            erro, 2, "contorno CFF (OTTO) fora desta fatia");
    if (assinatura == 0x74746366u)
        return apr_fonte_falha(
            erro, 2, "coleção de fontes (ttcf) fora desta fatia");
    if (assinatura != 0x00010000u && assinatura != 0x74727565u)
        return apr_fonte_falha(erro, 1, "assinatura desconhecida");
    int64_t quantidade_tabelas = apr_fonte_u16(d, 4);
    if (quantidade_tabelas == 0 ||
        12 + 16 * quantidade_tabelas > quantidade)
        return apr_fonte_falha(erro, 1,
                               "diretório de tabelas cortado");
    char (*etiquetas)[5] = apr_aloca_versao_qtd(
        sizeof(char[5]), quantidade_tabelas);
    int64_t *deslocamentos = apr_aloca_versao_qtd(
        sizeof(int64_t), quantidade_tabelas);
    int64_t *comprimentos = apr_aloca_versao_qtd(
        sizeof(int64_t), quantidade_tabelas);
    for (int64_t i = 0; i < quantidade_tabelas; i++) {
        int64_t pos = 12 + 16 * i;
        for (int j = 0; j < 4; j++) {
            if (d[pos + j] < 0x20 || d[pos + j] > 0x7E) {
                apr_libera_versao(etiquetas);
                apr_libera_versao(deslocamentos);
                apr_libera_versao(comprimentos);
                return apr_fonte_falha(
                    erro, 1, "etiqueta de tabela inválida");
            }
            etiquetas[i][j] = (char)d[pos + j];
        }
        etiquetas[i][4] = '\0';
        for (int64_t j = 0; j < i; j++)
            if (strcmp(etiquetas[j], etiquetas[i]) == 0) {
                apr_libera_versao(etiquetas);
                apr_libera_versao(deslocamentos);
                apr_libera_versao(comprimentos);
                return apr_fonte_falha(
                    erro, 1, "tabela repetida no diretório");
            }
        deslocamentos[i] = (int64_t)apr_fonte_u32(d, pos + 8);
        comprimentos[i] = (int64_t)apr_fonte_u32(d, pos + 12);
        if (deslocamentos[i] > quantidade ||
            comprimentos[i] > quantidade - deslocamentos[i]) {
            apr_libera_versao(etiquetas);
            apr_libera_versao(deslocamentos);
            apr_libera_versao(comprimentos);
            return apr_fonte_falha(erro, 1,
                                   "tabela fora dos octetos");
        }
    }
    static const char *necessarias[7] = {
        "head", "hhea", "maxp", "hmtx", "cmap", "glyf", "loca"};
    int64_t tabela_pos[7], tabela_len[7];
    for (int n = 0; n < 7; n++) {
        tabela_pos[n] = -1;
        tabela_len[n] = 0;
        for (int64_t i = 0; i < quantidade_tabelas; i++)
            if (strcmp(etiquetas[i], necessarias[n]) == 0) {
                tabela_pos[n] = deslocamentos[i];
                tabela_len[n] = comprimentos[i];
            }
        if (tabela_pos[n] < 0) {
            apr_libera_versao(etiquetas);
            apr_libera_versao(deslocamentos);
            apr_libera_versao(comprimentos);
            return apr_fonte_falha(erro, 3, necessarias[n]);
        }
    }
    apr_libera_versao(etiquetas);
    apr_libera_versao(deslocamentos);
    apr_libera_versao(comprimentos);
    int64_t head = tabela_pos[0], hhea = tabela_pos[1];
    int64_t maxp = tabela_pos[2];
    info->hmtx = tabela_pos[3];
    info->glyf = tabela_pos[5];
    info->loca = tabela_pos[6];
    if (tabela_len[0] < 54 ||
        apr_fonte_u32(d, head + 12) != 0x5F0F3CF5u)
        return apr_fonte_falha(erro, 4, "head");
    info->unidades_por_em = apr_fonte_u16(d, head + 18);
    if (info->unidades_por_em < 16 ||
        info->unidades_por_em > 16384)
        return apr_fonte_falha(erro, 4, "head");
    info->formato_loca = apr_fonte_i16(d, head + 50);
    if ((info->formato_loca != 0 && info->formato_loca != 1) ||
        apr_fonte_i16(d, head + 52) != 0)
        return apr_fonte_falha(erro, 4, "head");
    if (tabela_len[2] < 6)
        return apr_fonte_falha(erro, 4, "maxp");
    info->quantidade_glifos = apr_fonte_u16(d, maxp + 4);
    if (info->quantidade_glifos == 0)
        return apr_fonte_falha(erro, 4, "maxp");
    if (tabela_len[1] < 36)
        return apr_fonte_falha(erro, 4, "hhea");
    info->ascendente = apr_fonte_i16(d, hhea + 4);
    info->descendente = apr_fonte_i16(d, hhea + 6);
    info->linha = apr_fonte_i16(d, hhea + 8);
    info->metricas = apr_fonte_u16(d, hhea + 34);
    if (info->metricas < 1 ||
        info->metricas > info->quantidade_glifos)
        return apr_fonte_falha(erro, 4, "hhea");
    if (tabela_len[3] < 4 * info->metricas +
            2 * (info->quantidade_glifos - info->metricas))
        return apr_fonte_falha(erro, 4, "hmtx");
    int64_t passo = info->formato_loca == 0 ? 2 : 4;
    if (tabela_len[6] < passo * (info->quantidade_glifos + 1))
        return apr_fonte_falha(erro, 4, "loca");
    int64_t anterior = -1;
    for (int64_t g = 0; g <= info->quantidade_glifos; g++) {
        int64_t valor = apr_fonte_loca(info, g);
        if (valor > tabela_len[5] || valor < anterior)
            return apr_fonte_falha(erro, 4, "loca");
        anterior = valor;
    }
    /* cmap: escolhe formato 4, preferindo (3,1), depois (0,*) */
    int64_t cmap = tabela_pos[4], cmap_len = tabela_len[4];
    if (cmap_len < 4 || apr_fonte_u16(d, cmap) != 0)
        return apr_fonte_falha(erro, 4, "cmap");
    int64_t registros = apr_fonte_u16(d, cmap + 2);
    if (cmap_len < 4 + 8 * registros)
        return apr_fonte_falha(erro, 4, "cmap");
    int64_t melhor_prioridade = 99, melhor_sub = -1;
    for (int64_t i = 0; i < registros; i++) {
        int64_t pos = cmap + 4 + 8 * i;
        int64_t plataforma = apr_fonte_u16(d, pos);
        int64_t codificacao = apr_fonte_u16(d, pos + 2);
        int64_t deslocamento = (int64_t)apr_fonte_u32(d, pos + 4);
        if (deslocamento + 2 > cmap_len)
            return apr_fonte_falha(erro, 4, "cmap");
        if (apr_fonte_u16(d, cmap + deslocamento) != 4) continue;
        int64_t prioridade = plataforma == 3 && codificacao == 1
                                 ? 0
                                 : plataforma == 0 ? 1
                                 : plataforma == 3 ? 2 : 3;
        if (prioridade < melhor_prioridade) {
            melhor_prioridade = prioridade;
            melhor_sub = cmap + deslocamento;
        }
    }
    if (melhor_sub < 0)
        return apr_fonte_falha(erro, 2,
                               "cmap sem formato 4 (BMP)");
    int64_t sub = melhor_sub;
    if (sub + 16 > cmap + cmap_len)
        return apr_fonte_falha(erro, 4, "cmap");
    int64_t comprimento = apr_fonte_u16(d, sub + 2);
    if (comprimento < 16 || sub + comprimento > cmap + cmap_len)
        return apr_fonte_falha(erro, 4, "cmap");
    int64_t seg_x2 = apr_fonte_u16(d, sub + 6);
    if (seg_x2 == 0 || seg_x2 % 2 != 0)
        return apr_fonte_falha(erro, 4, "cmap");
    int64_t seg = seg_x2 / 2;
    if (16 + 8 * seg > comprimento)
        return apr_fonte_falha(erro, 4, "cmap");
    info->cmap_sub = sub;
    info->cmap_seg = seg;
    if (apr_fonte_u16(d, sub + 14 + 2 * (seg - 1)) != 0xFFFF)
        return apr_fonte_falha(erro, 4, "cmap");
    for (int64_t i = 0; i < seg; i++) {
        int64_t fim_seg = apr_fonte_u16(d, sub + 14 + 2 * i);
        int64_t inicio_seg =
            apr_fonte_u16(d, sub + 16 + 2 * seg + 2 * i);
        int64_t desvio =
            apr_fonte_u16(d, sub + 16 + 6 * seg + 2 * i);
        if (inicio_seg > fim_seg)
            return apr_fonte_falha(erro, 4, "cmap");
        if (i > 0) {
            int64_t fim_anterior =
                apr_fonte_u16(d, sub + 14 + 2 * (i - 1));
            if (inicio_seg <= fim_anterior)
                return apr_fonte_falha(erro, 4, "cmap");
        }
        if (desvio) {
            int64_t endereco = 16 + 6 * seg + 2 * i + desvio +
                               2 * (fim_seg - inicio_seg);
            if (endereco + 2 > comprimento)
                return apr_fonte_falha(erro, 4, "cmap");
        }
    }
    info->emprestadas = apr_aloca_versao_qtd(
        sizeof(int64_t), info->quantidade_glifos);
    int64_t *contagens = apr_aloca_versao_qtd(
        sizeof(int64_t), info->quantidade_glifos);
    for (int64_t g = 0; g < info->quantidade_glifos; g++) {
        info->emprestadas[g] = -1;
        contagens[g] = -1;
    }
    int64_t pilha[32];
    for (int64_t g = 0; g < info->quantidade_glifos; g++) {
        if (!apr_fonte_contagem(info, g, contagens, pilha, 0,
                                erro)) {
            apr_libera_versao(contagens);
            apr_libera_versao(info->emprestadas);
            info->emprestadas = NULL;
            return false;
        }
    }
    apr_libera_versao(contagens);
    return true;
}
static void apr_fonte_info_libera(AprFonteInfo *info) {
    apr_libera_versao(info->emprestadas);
    info->emprestadas = NULL;
}
static int64_t apr_fonte_glifo_de(const AprFonteInfo *info,
                                  int64_t codigo) {
    if (codigo > 0xFFFF || codigo < 0) return 0;
    const uint8_t *d = info->dados;
    int64_t sub = info->cmap_sub, seg = info->cmap_seg;
    int64_t lo = 0, hi = seg - 1;
    while (lo <= hi) {
        int64_t meio = (lo + hi) / 2;
        int64_t fim_seg = apr_fonte_u16(d, sub + 14 + 2 * meio);
        int64_t inicio_seg =
            apr_fonte_u16(d, sub + 16 + 2 * seg + 2 * meio);
        if (codigo > fim_seg) {
            lo = meio + 1;
        } else if (codigo < inicio_seg) {
            hi = meio - 1;
        } else {
            int64_t delta =
                apr_fonte_i16(d, sub + 16 + 4 * seg + 2 * meio);
            int64_t desvio =
                apr_fonte_u16(d, sub + 16 + 6 * seg + 2 * meio);
            int64_t glifo;
            if (desvio == 0) {
                glifo = (codigo + delta) % 65536;
                if (glifo < 0) glifo += 65536;
            } else {
                int64_t pos = sub + 16 + 6 * seg + 2 * meio +
                              desvio + 2 * (codigo - inicio_seg);
                glifo = apr_fonte_u16(d, pos);
                if (glifo) {
                    glifo = (glifo + delta) % 65536;
                    if (glifo < 0) glifo += 65536;
                }
            }
            return glifo < info->quantidade_glifos ? glifo : 0;
        }
    }
    return 0;
}
static int64_t apr_fonte_avanco(const AprFonteInfo *info,
                                int64_t glifo) {
    int64_t emprestado = info->emprestadas[glifo];
    if (emprestado >= 0) return apr_fonte_avanco(info, emprestado);
    int64_t indice = glifo < info->metricas - 1
                         ? glifo
                         : info->metricas - 1;
    return apr_fonte_u16(info->dados, info->hmtx + 4 * indice);
}
static AprFonteContornos apr_fonte_contornos(
        const AprFonteInfo *info, int64_t glifo) {
    int tipo;
    AprFonteContornos simples;
    AprFonteComponente *componentes;
    int64_t quantidade_componentes;
    AprResultadoFonte erro;
    /* fonte ja validada na carga: bruto nao falha aqui */
    apr_fonte_glifo_bruto(info, glifo, &tipo, &simples,
                          &componentes, &quantidade_componentes,
                          &erro);
    if (tipo != 2) return simples;
    AprFonteContornos montados = {NULL, 0};
    int64_t capacidade = 0;
    AprFontePonto *acumulado = NULL;
    int64_t acumulado_qtd = 0, acumulado_cap = 0;
    for (int64_t i = 0; i < quantidade_componentes; i++) {
        AprFonteComponente comp = componentes[i];
        AprFonteContornos do_componente =
            apr_fonte_contornos(info, comp.componente);
        int64_t planos_qtd = 0;
        for (int64_t c = 0; c < do_componente.quantidade; c++)
            planos_qtd += do_componente.contornos[c].quantidade;
        AprFontePonto *planos = apr_aloca_versao_qtd(
            sizeof(AprFontePonto), planos_qtd ? planos_qtd : 1);
        int64_t p = 0;
        for (int64_t c = 0; c < do_componente.quantidade; c++)
            for (int64_t j = 0;
                 j < do_componente.contornos[c].quantidade; j++) {
                AprFontePonto ponto =
                    do_componente.contornos[c].pontos[j];
                planos[p++] = (AprFontePonto){
                    comp.a * ponto.x + comp.b * ponto.y,
                    comp.c * ponto.x + comp.d * ponto.y,
                    ponto.na_curva};
            }
        double dx, dy;
        if (comp.bandeiras & 0x0002) {
            dx = (double)comp.arg1;
            dy = (double)comp.arg2;
        } else {
            dx = acumulado[comp.arg1].x - planos[comp.arg2].x;
            dy = acumulado[comp.arg1].y - planos[comp.arg2].y;
        }
        p = 0;
        for (int64_t c = 0; c < do_componente.quantidade; c++) {
            int64_t qtd = do_componente.contornos[c].quantidade;
            if (montados.quantidade == capacidade) {
                capacidade = capacidade ? capacidade * 2 : 4;
                AprFonteContorno *novo = realloc(
                    montados.contornos,
                    sizeof(AprFonteContorno) * (size_t)capacidade);
                if (!novo) {
                    fprintf(stderr, "sem memória\n");
                    exit(1);
                }
                montados.contornos = novo;
            }
            AprFonteContorno contorno;
            contorno.pontos = apr_aloca_versao_qtd(
                sizeof(AprFontePonto), qtd ? qtd : 1);
            contorno.quantidade = qtd;
            for (int64_t j = 0; j < qtd; j++) {
                contorno.pontos[j] = (AprFontePonto){
                    planos[p].x + dx, planos[p].y + dy,
                    planos[p].na_curva};
                p++;
                if (acumulado_qtd == acumulado_cap) {
                    acumulado_cap = acumulado_cap
                                        ? acumulado_cap * 2 : 16;
                    AprFontePonto *novo = realloc(
                        acumulado, sizeof(AprFontePonto) *
                                       (size_t)acumulado_cap);
                    if (!novo) {
                        fprintf(stderr, "sem memória\n");
                        exit(1);
                    }
                    acumulado = novo;
                }
                acumulado[acumulado_qtd++] = contorno.pontos[j];
            }
            montados.contornos[montados.quantidade++] = contorno;
        }
        apr_libera_versao(planos);
        apr_fonte_contornos_libera(do_componente);
    }
    apr_libera_versao(acumulado);
    apr_libera_versao(componentes);
    return montados;
}
static AprResultadoFonte apr_fonte_de(AprOctetos octetos) {
    AprFonteInfo info;
    AprResultadoFonte resultado;
    if (!apr_fonte_analisa(octetos, &info, &resultado))
        return resultado;
    apr_fonte_info_libera(&info);
    resultado.estado = 0;
    resultado.fonte.octetos = apr_reter_octetos(octetos);
    resultado.detalhe = apr_fonte_texto("");
    return resultado;
}
static AprFonte apr_reter_fonte(AprFonte v) {
    v.octetos = apr_reter_octetos(v.octetos);
    return v;
}
static void apr_soltar_fonte(AprFonte v) {
    apr_soltar_octetos(v.octetos);
}
static bool apr_fonte_igual(AprFonte a, AprFonte b) {
    return apr_octetos_igual(a.octetos, b.octetos);
}
static uint64_t apr_selo_fonte(AprFonte v) {
    return apr_selo_octetos(v.octetos);
}
static AprTexto apr_fonte_mostra(AprFonte v) {
    AprFonteInfo info;
    AprResultadoFonte erro;
    int64_t glifos = 0, unidades = 0;
    if (apr_fonte_analisa(v.octetos, &info, &erro)) {
        glifos = info.quantidade_glifos;
        unidades = info.unidades_por_em;
        apr_fonte_info_libera(&info);
    }
    AprTexto r = apr_concatena_soltando(
        apr_fonte_texto("Fonte { quantidade_glifos: "),
        apr_inteiro_para_texto(glifos));
    r = apr_concatena_soltando(
        r, apr_fonte_texto(", unidades_por_em: "));
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(unidades));
    return apr_concatena_soltando(r, apr_fonte_texto(" }"));
}
static double apr_fonte_largura(AprFonte fonte, AprTexto texto,
                                double tamanho) {
    if (texto.tamanho == 0 || !isfinite(tamanho) ||
        tamanho <= 0.0)
        return 0.0;
    AprFonteInfo info;
    AprResultadoFonte erro;
    if (!apr_fonte_analisa(fonte.octetos, &info, &erro)) return 0.0;
    AprTexto plano = apr_texto_plano(texto);
    int64_t soma = 0;
    int64_t i = 0;
    while (i < plano.tamanho) {
        int64_t avanco_bytes;
        int codigo = apr_decodifica_ponto(
            plano.dados + i, plano.tamanho - i, &avanco_bytes);
        i += avanco_bytes;
        soma += apr_fonte_avanco(
            &info, apr_fonte_glifo_de(&info, codigo));
    }
    double resultado = (double)soma *
                       (tamanho / (double)info.unidades_por_em);
    apr_fonte_info_libera(&info);
    return resultado;
}
static double apr_fonte_medida(AprFonte fonte, double tamanho,
                               int qual) {
    if (!isfinite(tamanho) || tamanho <= 0.0) return 0.0;
    AprFonteInfo info;
    AprResultadoFonte erro;
    if (!apr_fonte_analisa(fonte.octetos, &info, &erro)) return 0.0;
    double escala = tamanho / (double)info.unidades_por_em;
    double resultado;
    if (qual == 0)
        resultado = (double)info.ascendente * escala;
    else if (qual == 1)
        resultado = (double)(-info.descendente) * escala;
    else
        resultado = (double)(info.ascendente - info.descendente +
                             info.linha) * escala;
    apr_fonte_info_libera(&info);
    return resultado;
}
static int64_t apr_fonte_quantidade_glifos(AprFonte fonte) {
    AprFonteInfo info;
    AprResultadoFonte erro;
    if (!apr_fonte_analisa(fonte.octetos, &info, &erro)) return 0;
    int64_t resultado = info.quantidade_glifos;
    apr_fonte_info_libera(&info);
    return resultado;
}
static int64_t apr_fonte_unidades_por_em(AprFonte fonte) {
    AprFonteInfo info;
    AprResultadoFonte erro;
    if (!apr_fonte_analisa(fonte.octetos, &info, &erro)) return 0;
    int64_t resultado = info.unidades_por_em;
    apr_fonte_info_libera(&info);
    return resultado;
}
typedef struct { double x; double y; } AprFonteXY;
typedef struct { AprFonteXY *pontos; int64_t quantidade; }
    AprFontePoligono;
static AprFontePoligono apr_fonte_achata(
        const AprFonteContorno *contorno, double cursor, double y,
        double escala) {
    AprFontePoligono poligono = {NULL, 0};
    int64_t n = contorno->quantidade;
    if (n == 0) return poligono;
    AprFontePonto *pontos = apr_aloca_versao_qtd(
        sizeof(AprFontePonto), n);
    for (int64_t i = 0; i < n; i++)
        pontos[i] = (AprFontePonto){
            cursor + contorno->pontos[i].x * escala,
            y - contorno->pontos[i].y * escala,
            contorno->pontos[i].na_curva};
    AprFontePonto comeco;
    int64_t resto_inicio, resto_qtd;
    if (pontos[0].na_curva) {
        comeco = pontos[0];
        resto_inicio = 1;
        resto_qtd = n - 1;
    } else if (pontos[n - 1].na_curva) {
        comeco = pontos[n - 1];
        resto_inicio = 0;
        resto_qtd = n - 1;
    } else {
        comeco = (AprFontePonto){
            (pontos[0].x + pontos[n - 1].x) / 2.0,
            (pontos[0].y + pontos[n - 1].y) / 2.0, true};
        resto_inicio = 0;
        resto_qtd = n;
    }
    int64_t capacidade = resto_qtd * 16 + 1;
    poligono.pontos = apr_aloca_versao_qtd(
        sizeof(AprFonteXY), capacidade);
    poligono.pontos[poligono.quantidade++] =
        (AprFonteXY){comeco.x, comeco.y};
    AprFontePonto atual = comeco;
    int64_t i = 0;
    while (i < resto_qtd) {
        AprFontePonto ponto = pontos[resto_inicio + i];
        if (ponto.na_curva) {
            poligono.pontos[poligono.quantidade++] =
                (AprFonteXY){ponto.x, ponto.y};
            atual = ponto;
            i += 1;
        } else {
            AprFontePonto seguinte = i + 1 < resto_qtd
                ? pontos[resto_inicio + i + 1] : comeco;
            AprFontePonto destino;
            if (seguinte.na_curva) {
                destino = seguinte;
                i += 2;
            } else {
                destino = (AprFontePonto){
                    (ponto.x + seguinte.x) / 2.0,
                    (ponto.y + seguinte.y) / 2.0, true};
                i += 1;
            }
            for (int64_t passo = 1; passo <= 16; passo++) {
                double t = (double)passo / 16.0;
                double u = 1.0 - t;
                poligono.pontos[poligono.quantidade++] =
                    (AprFonteXY){
                        u * u * atual.x + 2.0 * u * t * ponto.x +
                            t * t * destino.x,
                        u * u * atual.y + 2.0 * u * t * ponto.y +
                            t * t * destino.y};
            }
            atual = destino;
        }
    }
    apr_libera_versao(pontos);
    return poligono;
}
typedef struct { double x; int64_t direcao; } AprFonteCruzamento;
static int apr_fonte_cruzamento_compara(const void *a,
                                        const void *b) {
    const AprFonteCruzamento *ca = a, *cb = b;
    if (ca->x < cb->x) return -1;
    if (ca->x > cb->x) return 1;
    if (ca->direcao < cb->direcao) return -1;
    if (ca->direcao > cb->direcao) return 1;
    return 0;
}
static AprImagem apr_imagem_texto_fonte(
        AprImagem imagem, AprFonte fonte, AprTexto texto,
        double x, double y, double tamanho, AprCor cor) {
    if (imagem.largura == 0 || cor.alfa == 0 ||
        texto.tamanho == 0 || !isfinite(x) || !isfinite(y) ||
        !isfinite(tamanho) || tamanho <= 0.0)
        return apr_reter_imagem(imagem);
    AprFonteInfo info;
    AprResultadoFonte erro;
    if (!apr_fonte_analisa(fonte.octetos, &info, &erro))
        return apr_reter_imagem(imagem);
    double escala = tamanho / (double)info.unidades_por_em;
    AprFontePoligono *poligonos = NULL;
    int64_t poligonos_qtd = 0, poligonos_cap = 0;
    AprTexto plano = apr_texto_plano(texto);
    double cursor = x;
    int64_t i = 0;
    while (i < plano.tamanho) {
        int64_t avanco_bytes;
        int codigo = apr_decodifica_ponto(
            plano.dados + i, plano.tamanho - i, &avanco_bytes);
        i += avanco_bytes;
        int64_t glifo = apr_fonte_glifo_de(&info, codigo);
        AprFonteContornos contornos =
            apr_fonte_contornos(&info, glifo);
        for (int64_t c = 0; c < contornos.quantidade; c++) {
            AprFontePoligono poligono = apr_fonte_achata(
                &contornos.contornos[c], cursor, y, escala);
            if (poligono.quantidade >= 2) {
                if (poligonos_qtd == poligonos_cap) {
                    poligonos_cap = poligonos_cap
                                        ? poligonos_cap * 2 : 16;
                    AprFontePoligono *novo = realloc(
                        poligonos, sizeof(AprFontePoligono) *
                                       (size_t)poligonos_cap);
                    if (!novo) {
                        fprintf(stderr, "sem memória\n");
                        exit(1);
                    }
                    poligonos = novo;
                }
                poligonos[poligonos_qtd++] = poligono;
            } else {
                apr_libera_versao(poligono.pontos);
            }
        }
        apr_fonte_contornos_libera(contornos);
        cursor += (double)apr_fonte_avanco(&info, glifo) * escala;
    }
    apr_fonte_info_libera(&info);
    if (poligonos_qtd == 0) {
        apr_libera_versao(poligonos);
        return apr_reter_imagem(imagem);
    }
    double x0 = poligonos[0].pontos[0].x;
    double x1 = x0, y0 = poligonos[0].pontos[0].y, y1 = y0;
    for (int64_t p = 0; p < poligonos_qtd; p++)
        for (int64_t j = 0; j < poligonos[p].quantidade; j++) {
            double px = poligonos[p].pontos[j].x;
            double py = poligonos[p].pontos[j].y;
            if (px < x0) x0 = px;
            if (px > x1) x1 = px;
            if (py < y0) y0 = py;
            if (py > y1) y1 = py;
        }
    if (!isfinite(x0) || !isfinite(x1) || !isfinite(y0) ||
        !isfinite(y1)) {
        for (int64_t p = 0; p < poligonos_qtd; p++)
            apr_libera_versao(poligonos[p].pontos);
        apr_libera_versao(poligonos);
        return apr_reter_imagem(imagem);
    }
    int64_t px0 = (int64_t)floor(x0);
    int64_t py0 = (int64_t)floor(y0);
    int64_t px1 = (int64_t)ceil(x1);
    int64_t py1 = (int64_t)ceil(y1);
    if (px0 < 0) px0 = 0;
    if (py0 < 0) py0 = 0;
    if (px1 > imagem.largura) px1 = imagem.largura;
    if (py1 > imagem.altura) py1 = imagem.altura;
    if (px0 >= px1 || py0 >= py1) {
        for (int64_t p = 0; p < poligonos_qtd; p++)
            apr_libera_versao(poligonos[p].pontos);
        apr_libera_versao(poligonos);
        return apr_reter_imagem(imagem);
    }
    int64_t largura_caixa = px1 - px0;
    int64_t altura_caixa = py1 - py0;
    uint16_t *mascara = apr_aloca_versao_qtd(
        sizeof(uint16_t), largura_caixa * altura_caixa);
    memset(mascara, 0,
           sizeof(uint16_t) * (size_t)(largura_caixa * altura_caixa));
    int64_t sub_linhas = altura_caixa * 4;
    AprFonteCruzamento **cruzamentos = apr_aloca_versao_qtd(
        sizeof(AprFonteCruzamento *), sub_linhas);
    int64_t *cruz_qtd = apr_aloca_versao_qtd(
        sizeof(int64_t), sub_linhas);
    int64_t *cruz_cap = apr_aloca_versao_qtd(
        sizeof(int64_t), sub_linhas);
    memset(cruzamentos, 0,
           sizeof(AprFonteCruzamento *) * (size_t)sub_linhas);
    memset(cruz_qtd, 0, sizeof(int64_t) * (size_t)sub_linhas);
    memset(cruz_cap, 0, sizeof(int64_t) * (size_t)sub_linhas);
    for (int64_t p = 0; p < poligonos_qtd; p++) {
        AprFontePoligono poligono = poligonos[p];
        for (int64_t j = 0; j < poligono.quantidade; j++) {
            AprFonteXY a = poligono.pontos[j];
            AprFonteXY b =
                poligono.pontos[(j + 1) % poligono.quantidade];
            if (a.y == b.y) continue;
            int64_t direcao = b.y > a.y ? 1 : -1;
            double menor = a.y < b.y ? a.y : b.y;
            double maior = a.y < b.y ? b.y : a.y;
            int64_t k0 = (int64_t)ceil(4.0 * menor - 0.5);
            int64_t k1 = (int64_t)ceil(4.0 * maior - 0.5) - 1;
            if (k0 < py0 * 4) k0 = py0 * 4;
            if (k1 > py1 * 4 - 1) k1 = py1 * 4 - 1;
            for (int64_t k = k0; k <= k1; k++) {
                double ys = ((double)k + 0.5) / 4.0;
                double xc = a.x + (ys - a.y) * (b.x - a.x) /
                                      (b.y - a.y);
                int64_t indice = k - py0 * 4;
                if (cruz_qtd[indice] == cruz_cap[indice]) {
                    cruz_cap[indice] = cruz_cap[indice]
                                           ? cruz_cap[indice] * 2
                                           : 8;
                    AprFonteCruzamento *novo = realloc(
                        cruzamentos[indice],
                        sizeof(AprFonteCruzamento) *
                            (size_t)cruz_cap[indice]);
                    if (!novo) {
                        fprintf(stderr, "sem memória\n");
                        exit(1);
                    }
                    cruzamentos[indice] = novo;
                }
                cruzamentos[indice][cruz_qtd[indice]++] =
                    (AprFonteCruzamento){xc, direcao};
            }
        }
    }
    for (int64_t indice = 0; indice < sub_linhas; indice++) {
        if (cruz_qtd[indice] == 0) continue;
        qsort(cruzamentos[indice], (size_t)cruz_qtd[indice],
              sizeof(AprFonteCruzamento),
              apr_fonte_cruzamento_compara);
        int64_t k = py0 * 4 + indice;
        int64_t py = k / 4;
        int64_t sy = k % 4;
        int64_t enrolamento = 0;
        double anterior = 0.0;
        bool tem_anterior = false;
        for (int64_t j = 0; j < cruz_qtd[indice]; j++) {
            double xc = cruzamentos[indice][j].x;
            int64_t direcao = cruzamentos[indice][j].direcao;
            if (tem_anterior && enrolamento != 0 && xc > anterior) {
                int64_t inicio = (int64_t)floor(anterior);
                int64_t fim = (int64_t)ceil(xc);
                if (inicio < px0) inicio = px0;
                if (fim > px1) fim = px1;
                for (int64_t px = inicio; px < fim; px++) {
                    int64_t bits = 0;
                    for (int64_t sx = 0; sx < 4; sx++) {
                        double xs = (double)px +
                                    ((double)sx + 0.5) / 4.0;
                        if (anterior <= xs && xs < xc)
                            bits |= 1 << sx;
                    }
                    if (bits)
                        mascara[(py - py0) * largura_caixa +
                                (px - px0)] |=
                            (uint16_t)(bits << (sy * 4));
                }
            }
            enrolamento += direcao;
            anterior = xc;
            tem_anterior = true;
        }
    }
    AprImagem nova = apr_imagem_copia(imagem);
    for (int64_t py = py0; py < py1; py++)
        for (int64_t px = px0; px < px1; px++) {
            uint16_t bits =
                mascara[(py - py0) * largura_caixa + (px - px0)];
            if (bits)
                apr_pinta_pixel(
                    nova.dados, nova.largura, px, py, cor,
                    (double)__builtin_popcount(bits) / 16.0);
        }
    for (int64_t indice = 0; indice < sub_linhas; indice++)
        apr_libera_versao(cruzamentos[indice]);
    apr_libera_versao(cruzamentos);
    apr_libera_versao(cruz_qtd);
    apr_libera_versao(cruz_cap);
    apr_libera_versao(mascara);
    for (int64_t p = 0; p < poligonos_qtd; p++)
        apr_libera_versao(poligonos[p].pontos);
    apr_libera_versao(poligonos);
    return nova;
}
static double apr_distancia_arredondado(
        double centro_x, double centro_y, double x, double y,
        double largura, double altura, double raio) {
    double qx = fabs(centro_x - (x + largura / 2.0)) -
                (largura / 2.0 - raio);
    double qy = fabs(centro_y - (y + altura / 2.0)) -
                (altura / 2.0 - raio);
    double ax = qx > 0.0 ? qx : 0.0;
    double ay = qy > 0.0 ? qy : 0.0;
    double maior = qx > qy ? qx : qy;
    return sqrt(ax * ax + ay * ay) +
           (maior < 0.0 ? maior : 0.0) - raio;
}
static double apr_raio_preso(double raio, double largura,
                             double altura) {
    if (!isfinite(raio) || raio < 0.0) return 0.0;
    double teto = largura / 2.0 < altura / 2.0
                      ? largura / 2.0 : altura / 2.0;
    return raio < teto ? raio : teto;
}
static void apr_pinta_arredondado(AprImagem imagem, double x,
                                  double y, double largura,
                                  double altura, double raio,
                                  AprCor cor) {
    int64_t px0 = (int64_t)floor(x - 1.0);
    int64_t py0 = (int64_t)floor(y - 1.0);
    int64_t px1 = (int64_t)ceil(x + largura + 1.0);
    int64_t py1 = (int64_t)ceil(y + altura + 1.0);
    if (px0 < 0) px0 = 0;
    if (py0 < 0) py0 = 0;
    if (px1 > imagem.largura) px1 = imagem.largura;
    if (py1 > imagem.altura) py1 = imagem.altura;
    for (int64_t py = py0; py < py1; py++)
        for (int64_t px = px0; px < px1; px++) {
            double distancia = apr_distancia_arredondado(
                px + 0.5, py + 0.5, x, y, largura, altura, raio);
            double valor = 0.5 - distancia;
            if (valor > 0.0)
                apr_pinta_pixel(imagem.dados, imagem.largura, px,
                                py, cor,
                                valor > 1.0 ? 1.0 : valor);
        }
}
static AprImagem apr_imagem_retangulo_arredondado(
        AprImagem imagem, double x, double y, double largura,
        double altura, double raio, AprCor cor) {
    if (imagem.largura == 0 || cor.alfa == 0 || !isfinite(x) ||
        !isfinite(y) || !isfinite(largura) ||
        !isfinite(altura) || largura <= 0.0 || altura <= 0.0)
        return apr_reter_imagem(imagem);
    raio = apr_raio_preso(raio, largura, altura);
    AprImagem nova = apr_imagem_copia(imagem);
    apr_pinta_arredondado(nova, x, y, largura, altura, raio, cor);
    return nova;
}
static AprImagem apr_imagem_cartao(AprImagem imagem, double x,
                                   double y, double largura,
                                   double altura, double raio,
                                   AprCor cor, AprCor sombra) {
    if (imagem.largura == 0 || !isfinite(x) || !isfinite(y) ||
        !isfinite(largura) || !isfinite(altura) ||
        largura <= 0.0 || altura <= 0.0)
        return apr_reter_imagem(imagem);
    raio = apr_raio_preso(raio, largura, altura);
    AprImagem nova = apr_imagem_copia(imagem);
    if (sombra.alfa > 0) {
        double suavidade = raio * 0.6 > 3.0 ? raio * 0.6 : 3.0;
        double deslocamento =
            raio * 0.4 > 2.0 ? raio * 0.4 : 2.0;
        double sy = y + deslocamento;
        int64_t px0 = (int64_t)floor(x - suavidade - 1.0);
        int64_t py0 = (int64_t)floor(sy - suavidade - 1.0);
        int64_t px1 = (int64_t)ceil(
            x + largura + suavidade + 1.0);
        int64_t py1 = (int64_t)ceil(
            sy + altura + suavidade + 1.0);
        if (px0 < 0) px0 = 0;
        if (py0 < 0) py0 = 0;
        if (px1 > imagem.largura) px1 = imagem.largura;
        if (py1 > imagem.altura) py1 = imagem.altura;
        for (int64_t py = py0; py < py1; py++)
            for (int64_t px = px0; px < px1; px++) {
                double distancia = apr_distancia_arredondado(
                    px + 0.5, py + 0.5, x, sy, largura, altura,
                    raio);
                double parte =
                    0.5 - distancia / (2.0 * suavidade);
                if (parte <= 0.0) continue;
                if (parte > 1.0) parte = 1.0;
                double valor =
                    parte * parte * (3.0 - 2.0 * parte);
                apr_pinta_pixel(nova.dados, nova.largura, px, py,
                                sombra, valor);
            }
    }
    if (cor.alfa > 0)
        apr_pinta_arredondado(nova, x, y, largura, altura, raio,
                              cor);
    return nova;
}
static AprImagem apr_imagem_gradiente_vertical(
        AprImagem imagem, AprCor cor_cima, AprCor cor_baixo) {
    if (imagem.largura == 0) return apr_reter_imagem(imagem);
    AprImagem nova = apr_imagem_copia(imagem);
    for (int64_t py = 0; py < imagem.altura; py++) {
        double parte = imagem.altura > 1
                           ? (double)py / (imagem.altura - 1)
                           : 0.0;
        AprCor cor = apr_cor_interpolar(cor_cima, cor_baixo,
                                        parte);
        if (cor.alfa == 255) {
            for (int64_t px = 0; px < imagem.largura; px++) {
                int64_t j = (py * imagem.largura + px) * 4;
                nova.dados[j] = (uint8_t)cor.vermelho;
                nova.dados[j + 1] = (uint8_t)cor.verde;
                nova.dados[j + 2] = (uint8_t)cor.azul;
                nova.dados[j + 3] = (uint8_t)cor.alfa;
            }
        } else if (cor.alfa > 0) {
            for (int64_t px = 0; px < imagem.largura; px++)
                apr_pinta_pixel(nova.dados, nova.largura, px, py,
                                cor, 1.0);
        }
    }
    return nova;
}
static AprImagem apr_imagem_gradiente_retangulo(
        AprImagem imagem, double x, double y, double largura,
        double altura, AprCor cor_cima, AprCor cor_baixo) {
    if (imagem.largura == 0 || !isfinite(x) || !isfinite(y) ||
        !isfinite(largura) || !isfinite(altura) ||
        largura <= 0.0 || altura <= 0.0)
        return apr_reter_imagem(imagem);
    AprImagem nova = apr_imagem_copia(imagem);
    int64_t px0 = (int64_t)floor(x - 1.0);
    int64_t py0 = (int64_t)floor(y - 1.0);
    int64_t px1 = (int64_t)ceil(x + largura + 1.0);
    int64_t py1 = (int64_t)ceil(y + altura + 1.0);
    if (px0 < 0) px0 = 0;
    if (py0 < 0) py0 = 0;
    if (px1 > imagem.largura) px1 = imagem.largura;
    if (py1 > imagem.altura) py1 = imagem.altura;
    for (int64_t py = py0; py < py1; py++) {
        double centro_y = py + 0.5;
        double parte = (centro_y - y) / altura;
        parte = parte < 0.0 ? 0.0 : parte > 1.0 ? 1.0 : parte;
        AprCor cor = apr_cor_interpolar(cor_cima, cor_baixo,
                                        parte);
        if (cor.alfa == 0) continue;
        for (int64_t px = px0; px < px1; px++) {
            double centro_x = px + 0.5;
            double borda = centro_x - x;
            if (x + largura - centro_x < borda)
                borda = x + largura - centro_x;
            if (centro_y - y < borda) borda = centro_y - y;
            if (y + altura - centro_y < borda)
                borda = y + altura - centro_y;
            double valor = borda + 0.5;
            if (valor > 0.0)
                apr_pinta_pixel(nova.dados, nova.largura, px, py,
                                cor, valor > 1.0 ? 1.0 : valor);
        }
    }
    return nova;
}
static AprImagem apr_imagem_transicionar(AprImagem imagem,
                                         AprImagem outra,
                                         double parte) {
    parte = apr_parte_presa(parte);
    if (imagem.largura == 0 || parte == 0.0)
        return apr_reter_imagem(imagem);
    if (parte == 1.0 && outra.largura == imagem.largura &&
        outra.altura == imagem.altura)
        return apr_reter_imagem(outra);
    AprImagem nova = apr_imagem_copia(imagem);
    for (int64_t py = 0; py < imagem.altura; py++)
        for (int64_t px = 0; px < imagem.largura; px++) {
            AprCor base = apr_pixel_em(imagem, px, py);
            AprCor frente = (px < outra.largura &&
                             py < outra.altura)
                                ? apr_pixel_em(outra, px, py)
                                : (AprCor){0, 0, 0, 0};
            AprCor resultado =
                apr_cor_interpolar(base, frente, parte);
            int64_t j = (py * imagem.largura + px) * 4;
            nova.dados[j] = (uint8_t)resultado.vermelho;
            nova.dados[j + 1] = (uint8_t)resultado.verde;
            nova.dados[j + 2] = (uint8_t)resultado.azul;
            nova.dados[j + 3] = (uint8_t)resultado.alfa;
        }
    return nova;
}
/* Montador público: pinta no lugar sobre a imagem guardada,
   congelar copia uma vez. Alias compartilhado é o contrato. */
static AprMontador apr_imagem_montador(AprImagem imagem) {
    AprMontador m;
    m.imagem = apr_imagem_copia(imagem);
    return m;
}
static AprMontador apr_reter_montador(AprMontador v) {
    v.imagem = apr_reter_imagem(v.imagem);
    return v;
}
static void apr_soltar_montador(AprMontador v) {
    apr_soltar_imagem(v.imagem);
}
static bool apr_montador_igual(AprMontador a, AprMontador b) {
    return a.imagem.dados == b.imagem.dados;
}
static uint64_t apr_selo_montador(AprMontador v) {
    return apr_selo_imagem(v.imagem);
}
static AprTexto apr_montador_mostra(AprMontador v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"MontadorDeImagem { largura: ", 28},
        apr_inteiro_para_texto(v.imagem.largura));
    r = apr_concatena_soltando(r, (AprTexto){", altura: ", 10});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.imagem.altura));
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}
static AprImagem apr_montador_congelar(AprMontador m) {
    return apr_imagem_copia(m.imagem);
}
static AprMontador apr_montador_camada(AprMontador m,
                                       AprImagem camada,
                                       AprMistura modo,
                                       double opacidade) {
    int64_t largura = m.imagem.largura < camada.largura
                          ? m.imagem.largura : camada.largura;
    int64_t altura = m.imagem.altura < camada.altura
                         ? m.imagem.altura : camada.altura;
    for (int64_t y = 0; y < altura; y++)
        for (int64_t x = 0; x < largura; x++) {
            AprCor fundo = apr_pixel_em(m.imagem, x, y);
            AprCor frente = apr_pixel_em(camada, x, y);
            apr_pixel_poe(m.imagem.dados, m.imagem.largura, x, y,
                          apr_cor_misturar(frente, fundo, modo,
                                           opacidade));
        }
    return m;
}
static bool apr_mistura_igual(AprMistura a, AprMistura b) {
    return a.modo == b.modo;
}
static uint64_t apr_selo_mistura_valor(AprMistura v) {
    return apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.modo);
}
static AprTexto apr_mistura_nome(AprMistura v) {
    static const char *nomes[9] = {
        "normal", "multiplicar", "tela", "sobrepor", "luz_suave",
        "adicionar", "escurecer", "clarear", "diferença"};
    static const int64_t tamanhos[9] = {6, 11, 4, 8, 9, 9, 9, 7, 10};
    int64_t modo = v.modo < 0 || v.modo > 8 ? 0 : v.modo;
    return (AprTexto){nomes[modo], tamanhos[modo]};
}
static AprTexto apr_mistura_mostra(AprMistura v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Mistura.", 8}, apr_mistura_nome(v));
    return apr_concatena_soltando(r, (AprTexto){"()", 2});
}
static bool apr_luz_igual(AprLuz a, AprLuz b) {
    return apr_vetor_igual(a.direcao, b.direcao) &&
           apr_cor_igual(a.cor, b.cor) &&
           a.intensidade == b.intensidade;
}
static uint64_t apr_selo_luz(AprLuz v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     apr_selo_vetor(v.direcao));
    selo = apr_selo_mistura(selo, apr_selo_cor(v.cor));
    return apr_selo_mistura(selo, apr_selo_flutuante(v.intensidade));
}
static AprTexto apr_luz_mostra(AprLuz v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Luz.direcional(", 15}, apr_vetor_mostra(v.direcao));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_cor_mostra(v.cor));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.intensidade));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static bool apr_material_igual(AprMaterial a, AprMaterial b) {
    return apr_cor_igual(a.cor_base, b.cor_base) &&
           a.rugosidade == b.rugosidade &&
           a.metalicidade == b.metalicidade &&
           a.relevo == b.relevo &&
           a.iridescencia == b.iridescencia &&
           a.transmissao == b.transmissao &&
           a.subsuperficie == b.subsuperficie &&
           a.anisotropia == b.anisotropia;
}
static uint64_t apr_selo_material(AprMaterial v) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     apr_selo_cor(v.cor_base));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.rugosidade));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.metalicidade));
    selo = apr_selo_mistura(selo, apr_selo_flutuante(v.relevo));
    selo = apr_selo_mistura(selo,
                            apr_selo_flutuante(v.iridescencia));
    selo = apr_selo_mistura(selo,
                            apr_selo_flutuante(v.transmissao));
    selo = apr_selo_mistura(selo,
                            apr_selo_flutuante(v.subsuperficie));
    return apr_selo_mistura(selo,
                            apr_selo_flutuante(v.anisotropia));
}
static AprTexto apr_material_mostra(AprMaterial v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Material.de(", 12}, apr_cor_mostra(v.cor_base));
    double valores[4] = {v.rugosidade, v.metalicidade, v.relevo,
                         v.iridescencia};
    for (int i = 0; i < 4; i++) {
        r = apr_concatena_soltando(r, (AprTexto){", ", 2});
        r = apr_concatena_soltando(
            r, apr_flutuante_para_texto(valores[i]));
    }
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static AprLuz apr_luz_direcional(AprVetor direcao, AprCor cor,
                                 double intensidade) {
    AprLuz luz;
    luz.direcao = direcao; luz.cor = cor;
    luz.intensidade = fmax(0.0, apr_flut_seguro(intensidade, 0.0));
    return luz;
}
static AprMaterial apr_material_de(AprCor cor_base, double rugosidade,
                                   double metalicidade, double relevo,
                                   double iridescencia) {
    AprMaterial material;
    material.cor_base = cor_base;
    material.rugosidade = apr_parte_presa(rugosidade);
    material.metalicidade = apr_parte_presa(metalicidade);
    material.relevo = apr_parte_presa(relevo);
    material.iridescencia = apr_parte_presa(iridescencia);
    material.transmissao = 0.0;
    material.subsuperficie = 0.0;
    material.anisotropia = 0.0;
    return material;
}
static AprMaterial apr_material_fisico(AprCor cor_base,
        double rugosidade, double metalicidade, double relevo,
        double iridescencia, double transmissao,
        double subsuperficie, double anisotropia) {
    AprMaterial material = apr_material_de(
        cor_base, rugosidade, metalicidade, relevo, iridescencia);
    material.transmissao = apr_parte_presa(transmissao);
    material.subsuperficie = apr_parte_presa(subsuperficie);
    material.anisotropia = apr_parte_presa(anisotropia);
    return material;
}
static AprMaterial apr_material_receita(AprCor cor, int64_t qual) {
    /* 0 vidro, 1 pele, 2 cabelo, 3 tecido, 4 metal gasto */
    static const double receitas[5][7] = {
        {0.06, 0.0, 0.0, 0.1, 0.92, 0.0, 0.0},
        {0.55, 0.0, 0.35, 0.0, 0.0, 0.65, 0.0},
        {0.42, 0.1, 0.5, 0.25, 0.0, 0.1, 0.85},
        {0.92, 0.0, 0.7, 0.0, 0.0, 0.15, 0.2},
        {0.48, 0.9, 0.65, 0.05, 0.0, 0.0, 0.45}};
    const double *r = receitas[qual < 0 || qual > 4 ? 0 : qual];
    return apr_material_fisico(cor, r[0], r[1], r[2], r[3],
                               r[4], r[5], r[6]);
}

/* ---- construtor nosso (fatia 18): conta vetorial, textura,
   interseção, sombra, rebote e renderização ---- */
typedef struct { double x; double y; double z; } AprV3;
static AprV3 apr_v3(double x, double y, double z) {
    return (AprV3){x, y, z};
}
static AprV3 apr_v3_ponto(AprPonto3 p) { return apr_v3(p.x, p.y, p.z); }
static AprV3 apr_v3_vetor(AprVetor3 v) { return apr_v3(v.x, v.y, v.z); }
static AprV3 apr_v3_soma(AprV3 a, AprV3 b) {
    return apr_v3(a.x+b.x, a.y+b.y, a.z+b.z);
}
static AprV3 apr_v3_sub(AprV3 a, AprV3 b) {
    return apr_v3(a.x-b.x, a.y-b.y, a.z-b.z);
}
static AprV3 apr_v3_esc(AprV3 a, double f) {
    return apr_v3(a.x*f, a.y*f, a.z*f);
}
static double apr_v3_dot(AprV3 a, AprV3 b) {
    return a.x*b.x + a.y*b.y + a.z*b.z;
}
static AprV3 apr_v3_cruz(AprV3 a, AprV3 b) {
    return apr_v3(a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z,
                  a.x*b.y-a.y*b.x);
}
static double apr_v3_norma(AprV3 a) { return sqrt(apr_v3_dot(a, a)); }
static AprV3 apr_v3_normaliza(AprV3 a) {
    double n = apr_v3_norma(a);
    if (n == 0.0 || !isfinite(n)) return apr_v3(0.0, 0.0, 0.0);
    return apr_v3(a.x/n, a.y/n, a.z/n);
}
static bool apr_ponto3_igual(AprPonto3 a, AprPonto3 b) {
    return a.x == b.x && a.y == b.y && a.z == b.z;
}
static bool apr_vetor3_igual(AprVetor3 a, AprVetor3 b) {
    return a.x == b.x && a.y == b.y && a.z == b.z;
}
static uint64_t apr_selo_ponto3(AprPonto3 v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE,
                                  apr_selo_flutuante(v.x));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.y));
    return apr_selo_mistura(s, apr_selo_flutuante(v.z));
}
static uint64_t apr_selo_vetor3(AprVetor3 v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE,
                                  apr_selo_flutuante(v.x));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.y));
    return apr_selo_mistura(s, apr_selo_flutuante(v.z));
}
static AprTexto apr_ponto3_mostra(AprPonto3 v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Ponto3.de(", 10}, apr_flutuante_para_texto(v.x));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.y));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.z));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static AprTexto apr_vetor3_mostra(AprVetor3 v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Vetor3.de(", 10}, apr_flutuante_para_texto(v.x));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.y));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.z));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static AprTextura apr_textura_cria(int64_t modo, AprCor cor1,
                                   AprCor cor2, double escala,
                                   int64_t semente) {
    AprTextura t;
    t.modo = modo; t.cor1 = cor1; t.cor2 = cor2;
    escala = apr_flut_seguro(escala, 1.0);
    t.escala = escala > 0.0 ? escala : 1.0;
    t.semente = semente;
    return t;
}
static bool apr_textura_igual(AprTextura a, AprTextura b) {
    return a.modo == b.modo && apr_cor_igual(a.cor1, b.cor1) &&
           apr_cor_igual(a.cor2, b.cor2) && a.escala == b.escala &&
           a.semente == b.semente;
}
static uint64_t apr_selo_textura(AprTextura v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.modo);
    s = apr_selo_mistura(s, apr_selo_cor(v.cor1));
    s = apr_selo_mistura(s, apr_selo_cor(v.cor2));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.escala));
    return apr_selo_mistura(s, (uint64_t)v.semente);
}
static AprTexto apr_textura_mostra(AprTextura v) {
    static const char *nomes[5] = {
        "Textura.lisa", "Textura.xadrez", "Textura.listras",
        "Textura.ruído", "Textura.pontos"};
    int64_t modo = v.modo < 0 || v.modo > 4 ? 0 : v.modo;
    return apr_texto_copia_bytes(nomes[modo],
                                 (int64_t)strlen(nomes[modo]));
}
static bool apr_superficie_igual(AprSuperficie a, AprSuperficie b) {
    return apr_material_igual(a.material, b.material) &&
           apr_textura_igual(a.textura, b.textura);
}
static uint64_t apr_selo_superficie(AprSuperficie v) {
    return apr_selo_mistura(apr_selo_material(v.material),
                            apr_selo_textura(v.textura));
}
static AprTexto apr_superficie_mostra(AprSuperficie v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Superfície.de(", 15},
        apr_material_mostra(v.material));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_textura_mostra(v.textura));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static bool apr_forma3_igual(AprForma3 a, AprForma3 b) {
    if (!(a.tipo == b.tipo && apr_ponto3_igual(a.a, b.a) &&
          apr_ponto3_igual(a.b, b.b) && apr_ponto3_igual(a.c, b.c) &&
          apr_vetor3_igual(a.v, b.v) && a.raio == b.raio &&
          a.altura == b.altura &&
          apr_superficie_igual(a.superficie, b.superficie) &&
          a.qtd_filhos == b.qtd_filhos &&
          a.qtd_vertices == b.qtd_vertices &&
          a.qtd_indices == b.qtd_indices &&
          apr_vetor3_igual(a.rotacao, b.rotacao) &&
          apr_vetor3_igual(a.escala, b.escala)))
        return false;
    for (int64_t i = 0; i < a.qtd_filhos; i++)
        if (!apr_forma3_igual(a.filhos[i], b.filhos[i]))
            return false;
    for (int64_t i = 0; i < a.qtd_vertices; i++)
        if (!apr_ponto3_igual(a.vertices[i], b.vertices[i]))
            return false;
    for (int64_t i = 0; i < a.qtd_indices; i++)
        if (a.indices[i] != b.indices[i]) return false;
    return true;
}
static uint64_t apr_selo_forma3(AprForma3 v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.tipo);
    s = apr_selo_mistura(s, apr_selo_ponto3(v.a));
    s = apr_selo_mistura(s, apr_selo_ponto3(v.b));
    s = apr_selo_mistura(s, apr_selo_ponto3(v.c));
    s = apr_selo_mistura(s, apr_selo_vetor3(v.v));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.raio));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.altura));
    s = apr_selo_mistura(s, apr_selo_superficie(v.superficie));
    for (int64_t i = 0; i < v.qtd_filhos; i++)
        s = apr_selo_mistura(s, apr_selo_forma3(v.filhos[i]));
    for (int64_t i = 0; i < v.qtd_vertices; i++)
        s = apr_selo_mistura(s, apr_selo_ponto3(v.vertices[i]));
    for (int64_t i = 0; i < v.qtd_indices; i++)
        s = apr_selo_mistura(s, (uint64_t)v.indices[i]);
    s = apr_selo_mistura(s, apr_selo_vetor3(v.rotacao));
    return apr_selo_mistura(s, apr_selo_vetor3(v.escala));
}
static AprTexto apr_forma3_mostra(AprForma3 v) {
    static const char *nomes[9] = {
        "Forma.esfera", "Forma.elipsoide", "Forma.caixa",
        "Forma.plano", "Forma.cilindro", "Forma.triângulo",
        "Forma.malha", "Forma.grupo", "Forma.transformada"};
    int64_t tipo = v.tipo < 0 || v.tipo > 8 ? 0 : v.tipo;
    return apr_texto_copia_bytes(nomes[tipo],
                                 (int64_t)strlen(nomes[tipo]));
}
static bool apr_luz3_igual(AprLuz3 a, AprLuz3 b) {
    return a.tipo == b.tipo && apr_ponto3_igual(a.posicao, b.posicao) &&
           apr_vetor3_igual(a.direcao, b.direcao) &&
           apr_cor_igual(a.cor, b.cor) &&
           a.intensidade == b.intensidade && a.raio == b.raio;
}
static uint64_t apr_selo_luz3(AprLuz3 v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE, (uint64_t)v.tipo);
    s = apr_selo_mistura(s, apr_selo_ponto3(v.posicao));
    s = apr_selo_mistura(s, apr_selo_vetor3(v.direcao));
    s = apr_selo_mistura(s, apr_selo_cor(v.cor));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.intensidade));
    return apr_selo_mistura(s, apr_selo_flutuante(v.raio));
}
static AprTexto apr_luz3_mostra(AprLuz3 v) {
    static const char *nomes[4] = {
        "Luz3.pontual", "Luz3.direcional", "Luz3.ambiente",
        "Luz3.área"};
    int64_t tipo = v.tipo < 0 || v.tipo > 3 ? 0 : v.tipo;
    return apr_texto_copia_bytes(nomes[tipo],
                                 (int64_t)strlen(nomes[tipo]));
}
static bool apr_camera_igual(AprCamera a, AprCamera b) {
    return apr_ponto3_igual(a.posicao, b.posicao) &&
           apr_ponto3_igual(a.olhar, b.olhar) &&
           apr_vetor3_igual(a.cima, b.cima) && a.campo == b.campo &&
           a.abertura == b.abertura && a.foco == b.foco;
}
static uint64_t apr_selo_camera(AprCamera v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE,
                                  apr_selo_ponto3(v.posicao));
    s = apr_selo_mistura(s, apr_selo_ponto3(v.olhar));
    s = apr_selo_mistura(s, apr_selo_vetor3(v.cima));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.campo));
    s = apr_selo_mistura(s, apr_selo_flutuante(v.abertura));
    return apr_selo_mistura(s, apr_selo_flutuante(v.foco));
}
static AprTexto apr_camera_mostra(AprCamera v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Câmera.de(", 11}, apr_ponto3_mostra(v.posicao));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_ponto3_mostra(v.olhar));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_vetor3_mostra(v.cima));
    r = apr_concatena_soltando(r, (AprTexto){", ", 2});
    r = apr_concatena_soltando(r, apr_flutuante_para_texto(v.campo));
    return apr_concatena_soltando(r, (AprTexto){")", 1});
}
static bool apr_cena_igual(AprCena a, AprCena b) {
    if (!apr_cor_igual(a.fundo, b.fundo) ||
        a.qtd_formas != b.qtd_formas || a.qtd_luzes != b.qtd_luzes)
        return false;
    for (int64_t i = 0; i < a.qtd_formas; i++)
        if (!apr_forma3_igual(a.formas[i], b.formas[i])) return false;
    for (int64_t i = 0; i < a.qtd_luzes; i++)
        if (!apr_luz3_igual(a.luzes[i], b.luzes[i])) return false;
    return true;
}
static uint64_t apr_selo_cena(AprCena v) {
    uint64_t s = apr_selo_mistura(APR_SELO_BASE, apr_selo_cor(v.fundo));
    for (int64_t i = 0; i < v.qtd_formas; i++)
        s = apr_selo_mistura(s, apr_selo_forma3(v.formas[i]));
    for (int64_t i = 0; i < v.qtd_luzes; i++)
        s = apr_selo_mistura(s, apr_selo_luz3(v.luzes[i]));
    return s;
}
static AprTexto apr_cena_mostra(AprCena v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Cena { formas: ", 15},
        apr_inteiro_para_texto(v.qtd_formas));
    r = apr_concatena_soltando(r, (AprTexto){", luzes: ", 9});
    r = apr_concatena_soltando(r, apr_inteiro_para_texto(v.qtd_luzes));
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}
static bool apr_video_igual(AprVideo a, AprVideo b) {
    if (a.qtd_quadros != b.qtd_quadros ||
        a.quadros_por_segundo != b.quadros_por_segundo)
        return false;
    for (int64_t i = 0; i < a.qtd_quadros; i++)
        if (!apr_imagem_igual(a.quadros[i], b.quadros[i]))
            return false;
    return true;
}
static uint64_t apr_selo_video(AprVideo v) {
    uint64_t s = apr_selo_mistura(
        APR_SELO_BASE, (uint64_t)v.quadros_por_segundo);
    for (int64_t i = 0; i < v.qtd_quadros; i++)
        s = apr_selo_mistura(s, apr_selo_imagem(v.quadros[i]));
    return s;
}
static AprTexto apr_video_mostra(AprVideo v) {
    AprTexto r = apr_concatena_soltando(
        (AprTexto){"Vídeo { quadros: ", 18},
        apr_inteiro_para_texto(v.qtd_quadros));
    r = apr_concatena_soltando(
        r, (AprTexto){", quadros_por_segundo: ", 23});
    r = apr_concatena_soltando(
        r, apr_inteiro_para_texto(v.quadros_por_segundo));
    return apr_concatena_soltando(r, (AprTexto){" }", 2});
}
static AprVideo apr_video_de(AprImagem *quadros, int64_t qtd,
                             int64_t quadros_por_segundo) {
    AprVideo video;
    for (int64_t i = 0; i < qtd; i++)
        quadros[i] = apr_reter_imagem(quadros[i]);
    video.quadros = quadros;
    video.qtd_quadros = qtd;
    video.quadros_por_segundo = quadros_por_segundo < 1 ? 1
        : quadros_por_segundo > 60 ? 60 : quadros_por_segundo;
    video.referencias = apr_contador_novo();
    return video;
}
static AprCena apr_cena_de(AprCor fundo) {
    AprCena cena;
    cena.fundo = fundo;
    cena.formas = apr_aloca_versao(sizeof(AprForma3));
    cena.qtd_formas = 0;
    cena.luzes = apr_aloca_versao(sizeof(AprLuz3));
    cena.qtd_luzes = 0;
    cena.referencias = apr_contador_novo();
    return cena;
}
static AprCena apr_cena_com_forma(AprCena cena, AprForma3 forma) {
    AprCena nova;
    nova.fundo = cena.fundo;
    nova.qtd_formas = cena.qtd_formas + 1;
    nova.formas = apr_aloca_versao_qtd(sizeof(AprForma3),
                                       nova.qtd_formas);
    memcpy(nova.formas, cena.formas,
           sizeof(AprForma3) * (size_t)cena.qtd_formas);
    nova.formas[cena.qtd_formas] = forma;
    nova.qtd_luzes = cena.qtd_luzes;
    nova.luzes = apr_aloca_versao_qtd(sizeof(AprLuz3),
                                      nova.qtd_luzes ? nova.qtd_luzes : 1);
    memcpy(nova.luzes, cena.luzes,
           sizeof(AprLuz3) * (size_t)cena.qtd_luzes);
    nova.referencias = apr_contador_novo();
    return nova;
}
static AprCena apr_cena_com_luz(AprCena cena, AprLuz3 luz) {
    AprCena nova;
    nova.fundo = cena.fundo;
    nova.qtd_formas = cena.qtd_formas;
    nova.formas = apr_aloca_versao_qtd(
        sizeof(AprForma3), nova.qtd_formas ? nova.qtd_formas : 1);
    memcpy(nova.formas, cena.formas,
           sizeof(AprForma3) * (size_t)cena.qtd_formas);
    nova.qtd_luzes = cena.qtd_luzes + 1;
    nova.luzes = apr_aloca_versao_qtd(sizeof(AprLuz3), nova.qtd_luzes);
    memcpy(nova.luzes, cena.luzes,
           sizeof(AprLuz3) * (size_t)cena.qtd_luzes);
    nova.luzes[cena.qtd_luzes] = luz;
    nova.referencias = apr_contador_novo();
    return nova;
}
static AprCor apr_textura_cor(AprTextura textura, AprV3 local) {
    double e = textura.escala;
    if (textura.modo == 0) return textura.cor1;
    if (textura.modo == 1) {
        int64_t soma = (int64_t)floor(local.x*e) +
                       (int64_t)floor(local.y*e) +
                       (int64_t)floor(local.z*e);
        return soma % 2 == 0 ? textura.cor1 : textura.cor2;
    }
    if (textura.modo == 2)
        return (int64_t)floor(local.x*e) % 2 == 0
            ? textura.cor1 : textura.cor2;
    AprRuido ruido = {textura.semente};
    if (textura.modo == 3) {
        double n = apr_ruido_fbm(ruido, local.x*e,
                                 (local.y+local.z)*e, 4);
        return apr_cor_interpolar(textura.cor1, textura.cor2,
                                  (n+1.0)*0.5);
    }
    double n = apr_ruido_valor2d(ruido, (local.x+local.z)*e,
                                 local.y*e);
    return apr_cor_interpolar(textura.cor1, textura.cor2,
                              (n-0.2)/0.5);
}
typedef struct { bool acertou; double t; AprV3 normal; AprV3 local;
                 AprForma3 folha; }
    AprAcerto3;
static void apr_forma3_envolvente(AprForma3 forma, AprV3 *centro,
                                  double *raio);
static AprAcerto3 apr_sem_acerto(void) {
    AprAcerto3 acerto;
    memset(&acerto, 0, sizeof(acerto));
    return acerto;
}
static AprAcerto3 apr_forma3_intersecao_primitiva(
        AprForma3 forma, AprV3 origem, AprV3 direcao) {
    if (forma.tipo == 0) {  /* esfera */
        if (!isfinite(forma.raio) || forma.raio <= 0.0)
            return apr_sem_acerto();
        AprV3 centro = apr_v3_ponto(forma.a);
        AprV3 oc = apr_v3_sub(origem, centro);
        double b = apr_v3_dot(oc, direcao);
        double c = apr_v3_dot(oc, oc) - forma.raio*forma.raio;
        double disc = b*b - c;
        if (disc < 0.0) return apr_sem_acerto();
        double raiz = sqrt(disc);
        double t = -b - raiz;
        if (t <= 1e-4) t = -b + raiz;
        if (t <= 1e-4) return apr_sem_acerto();
        AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
        AprV3 normal = apr_v3_esc(apr_v3_sub(p, centro),
                                  1.0/forma.raio);
        return (AprAcerto3){true, t, normal, normal};
    }
    if (forma.tipo == 1) {  /* elipsoide */
        AprV3 raios = apr_v3_vetor(forma.v);
        if (!isfinite(raios.x) || !isfinite(raios.y) ||
            !isfinite(raios.z) || raios.x <= 0.0 || raios.y <= 0.0 ||
            raios.z <= 0.0)
            return apr_sem_acerto();
        AprV3 centro = apr_v3_ponto(forma.a);
        AprV3 oc = apr_v3((origem.x-centro.x)/raios.x,
                          (origem.y-centro.y)/raios.y,
                          (origem.z-centro.z)/raios.z);
        AprV3 d = apr_v3(direcao.x/raios.x, direcao.y/raios.y,
                         direcao.z/raios.z);
        double a = apr_v3_dot(d, d), b = apr_v3_dot(oc, d);
        double c = apr_v3_dot(oc, oc) - 1.0;
        double disc = b*b - a*c;
        if (disc < 0.0 || a == 0.0) return apr_sem_acerto();
        double raiz = sqrt(disc);
        double t = (-b - raiz)/a;
        if (t <= 1e-4) t = (-b + raiz)/a;
        if (t <= 1e-4) return apr_sem_acerto();
        AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
        AprV3 local = apr_v3((p.x-centro.x)/raios.x,
                             (p.y-centro.y)/raios.y,
                             (p.z-centro.z)/raios.z);
        AprV3 normal = apr_v3_normaliza(apr_v3(
            (p.x-centro.x)/(raios.x*raios.x),
            (p.y-centro.y)/(raios.y*raios.y),
            (p.z-centro.z)/(raios.z*raios.z)));
        return (AprAcerto3){true, t, normal, local};
    }
    if (forma.tipo == 2) {  /* caixa */
        AprV3 centro = apr_v3_ponto(forma.a);
        AprV3 meias = apr_v3_vetor(forma.v);
        double cv[3] = {centro.x, centro.y, centro.z};
        double mv[3] = {meias.x, meias.y, meias.z};
        double ov[3] = {origem.x, origem.y, origem.z};
        double dv[3] = {direcao.x, direcao.y, direcao.z};
        for (int i = 0; i < 3; i++)
            if (!isfinite(mv[i]) || mv[i] <= 0.0)
                return apr_sem_acerto();
        double t_perto = -INFINITY, t_longe = INFINITY;
        int eixo_perto = -1; double sinal_perto = 0.0;
        for (int i = 0; i < 3; i++) {
            double lo = cv[i]-mv[i], hi = cv[i]+mv[i];
            if (fabs(dv[i]) < 1e-12) {
                if (ov[i] < lo || ov[i] > hi) return apr_sem_acerto();
                continue;
            }
            double t1 = (lo-ov[i])/dv[i], t2 = (hi-ov[i])/dv[i];
            double sinal = -1.0;
            if (t1 > t2) { double tmp = t1; t1 = t2; t2 = tmp;
                           sinal = 1.0; }
            if (t1 > t_perto) {
                t_perto = t1; eixo_perto = i; sinal_perto = sinal;
            }
            if (t2 < t_longe) t_longe = t2;
            if (t_perto > t_longe) return apr_sem_acerto();
        }
        double t = t_perto > 1e-4 ? t_perto : t_longe;
        if (t <= 1e-4 || eixo_perto < 0) return apr_sem_acerto();
        AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
        double nv[3] = {0.0, 0.0, 0.0};
        nv[eixo_perto] = t == t_perto ? sinal_perto : -sinal_perto;
        return (AprAcerto3){true, t, apr_v3(nv[0], nv[1], nv[2]),
                            apr_v3_sub(p, centro)};
    }
    if (forma.tipo == 3) {  /* plano */
        AprV3 normal = apr_v3_normaliza(apr_v3_vetor(forma.v));
        if (normal.x == 0.0 && normal.y == 0.0 && normal.z == 0.0)
            return apr_sem_acerto();
        double denom = apr_v3_dot(direcao, normal);
        if (fabs(denom) < 1e-12) return apr_sem_acerto();
        double t = apr_v3_dot(
            apr_v3_sub(apr_v3_ponto(forma.a), origem), normal)/denom;
        if (t <= 1e-4) return apr_sem_acerto();
        AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
        return (AprAcerto3){true, t, normal,
                            apr_v3_sub(p, apr_v3_ponto(forma.a))};
    }
    if (forma.tipo == 4) {  /* cilindro finito com tampas */
        if (!isfinite(forma.raio) || !isfinite(forma.altura) ||
            forma.raio <= 0.0 || forma.altura <= 0.0)
            return apr_sem_acerto();
        AprV3 base = apr_v3_ponto(forma.a);
        AprV3 eixo = apr_v3_normaliza(apr_v3_vetor(forma.v));
        if (eixo.x == 0.0 && eixo.y == 0.0 && eixo.z == 0.0)
            return apr_sem_acerto();
        AprV3 oc = apr_v3_sub(origem, base);
        AprV3 d_perp = apr_v3_sub(direcao,
            apr_v3_esc(eixo, apr_v3_dot(direcao, eixo)));
        AprV3 oc_perp = apr_v3_sub(oc,
            apr_v3_esc(eixo, apr_v3_dot(oc, eixo)));
        double a = apr_v3_dot(d_perp, d_perp);
        double b = apr_v3_dot(oc_perp, d_perp);
        double c = apr_v3_dot(oc_perp, oc_perp) -
                   forma.raio*forma.raio;
        AprAcerto3 melhor = apr_sem_acerto();
        double disc = b*b - a*c;
        if (disc >= 0.0 && a > 1e-12) {
            double raiz = sqrt(disc);
            double ts[2] = {(-b-raiz)/a, (-b+raiz)/a};
            for (int i = 0; i < 2; i++) {
                double t = ts[i];
                if (t <= 1e-4) continue;
                AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
                double h = apr_v3_dot(apr_v3_sub(p, base), eixo);
                if (h >= 0.0 && h <= forma.altura) {
                    AprV3 radial = apr_v3_sub(apr_v3_sub(p, base),
                                              apr_v3_esc(eixo, h));
                    melhor = (AprAcerto3){true, t,
                        apr_v3_normaliza(radial),
                        apr_v3(radial.x, h, radial.z)};
                    break;
                }
            }
        }
        double denom = apr_v3_dot(direcao, eixo);
        if (fabs(denom) > 1e-12) {
            double alturas[2] = {0.0, forma.altura};
            double sinais[2] = {-1.0, 1.0};
            for (int i = 0; i < 2; i++) {
                AprV3 centro_tampa = apr_v3_soma(
                    base, apr_v3_esc(eixo, alturas[i]));
                double t = apr_v3_dot(
                    apr_v3_sub(centro_tampa, origem), eixo)/denom;
                if (t <= 1e-4) continue;
                AprV3 p = apr_v3_soma(origem, apr_v3_esc(direcao, t));
                if (apr_v3_norma(apr_v3_sub(p, centro_tampa)) <=
                        forma.raio &&
                    (!melhor.acertou || t < melhor.t)) {
                    AprV3 local = apr_v3_sub(p, base);
                    melhor = (AprAcerto3){true, t,
                        apr_v3_esc(eixo, sinais[i]),
                        apr_v3(local.x, alturas[i], local.z)};
                }
            }
        }
        return melhor;
    }
    /* triângulo (Möller–Trumbore) */
    AprV3 a_p = apr_v3_ponto(forma.a), b_p = apr_v3_ponto(forma.b);
    AprV3 c_p = apr_v3_ponto(forma.c);
    AprV3 e1 = apr_v3_sub(b_p, a_p), e2 = apr_v3_sub(c_p, a_p);
    AprV3 normal_bruta = apr_v3_cruz(e1, e2);
    if (apr_v3_norma(normal_bruta) == 0.0) return apr_sem_acerto();
    AprV3 pvec = apr_v3_cruz(direcao, e2);
    double det = apr_v3_dot(e1, pvec);
    if (fabs(det) < 1e-12) return apr_sem_acerto();
    double inv = 1.0/det;
    AprV3 tvec = apr_v3_sub(origem, a_p);
    double u = apr_v3_dot(tvec, pvec)*inv;
    if (u < 0.0 || u > 1.0) return apr_sem_acerto();
    AprV3 qvec = apr_v3_cruz(tvec, e1);
    double v = apr_v3_dot(direcao, qvec)*inv;
    if (v < 0.0 || u+v > 1.0) return apr_sem_acerto();
    double t = apr_v3_dot(e2, qvec)*inv;
    if (t <= 1e-4) return apr_sem_acerto();
    return (AprAcerto3){true, t, apr_v3_normaliza(normal_bruta),
                        apr_v3(u, v, 0.0)};
}
/* fatia 19: malha, grupo e transformada no traçador */
static AprV3 apr_gira3(AprV3 vetor, AprV3 rotacao) {
    double x = vetor.x, y = vetor.y, z = vetor.z;
    double cx = cos(rotacao.x), sx = sin(rotacao.x);
    double y1 = y*cx - z*sx, z1 = y*sx + z*cx;
    y = y1; z = z1;
    double cy = cos(rotacao.y), sy = sin(rotacao.y);
    double x1 = x*cy + z*sy, z2 = -x*sy + z*cy;
    x = x1; z = z2;
    double cz = cos(rotacao.z), sz = sin(rotacao.z);
    double x2 = x*cz - y*sz, y2 = x*sz + y*cz;
    return apr_v3(x2, y2, z);
}
static AprV3 apr_gira3_inverso(AprV3 vetor, AprV3 rotacao) {
    double x = vetor.x, y = vetor.y, z = vetor.z;
    double cz = cos(rotacao.z), sz = sin(rotacao.z);
    double x1 = x*cz + y*sz, y1 = -x*sz + y*cz;
    x = x1; y = y1;
    double cy = cos(rotacao.y), sy = sin(rotacao.y);
    double x2 = x*cy - z*sy, z1 = x*sy + z*cy;
    x = x2; z = z1;
    double cx = cos(rotacao.x), sx = sin(rotacao.x);
    double y2 = y*cx + z*sx, z2 = -y*sx + z*cx;
    return apr_v3(x, y2, z2);
}
static AprAcerto3 apr_forma3_intersecao(AprForma3 forma,
                                        AprV3 origem,
                                        AprV3 direcao) {
    if (forma.tipo >= 6) {
        AprV3 centro; double raio;
        apr_forma3_envolvente(forma, &centro, &raio);
        if (isfinite(raio)) {
            AprV3 oc = apr_v3_sub(origem, centro);
            double b = apr_v3_dot(oc, direcao);
            double c = apr_v3_dot(oc, oc) - raio*raio;
            if (c > 0.0 && (b > 0.0 || b*b < c))
                return apr_sem_acerto();
        }
    }
    if (forma.tipo == 6) {  /* malha triangular, normal suave */
        AprAcerto3 melhor = apr_sem_acerto();
        for (int64_t i = 0; i + 2 < forma.qtd_indices; i += 3) {
            int64_t ia = forma.indices[i], ib = forma.indices[i+1],
                    ic = forma.indices[i+2];
            if (ia < 0 || ia >= forma.qtd_vertices || ib < 0 ||
                ib >= forma.qtd_vertices || ic < 0 ||
                ic >= forma.qtd_vertices)
                continue;
            AprV3 a = apr_v3_ponto(forma.vertices[ia]);
            AprV3 b = apr_v3_ponto(forma.vertices[ib]);
            AprV3 c = apr_v3_ponto(forma.vertices[ic]);
            AprV3 e1 = apr_v3_sub(b, a), e2 = apr_v3_sub(c, a);
            AprV3 normal_bruta = apr_v3_cruz(e1, e2);
            if (apr_v3_norma(normal_bruta) == 0.0) continue;
            AprV3 pvec = apr_v3_cruz(direcao, e2);
            double det = apr_v3_dot(e1, pvec);
            if (fabs(det) < 1e-12) continue;
            double inv = 1.0/det;
            AprV3 tvec = apr_v3_sub(origem, a);
            double u = apr_v3_dot(tvec, pvec)*inv;
            if (u < 0.0 || u > 1.0) continue;
            AprV3 qvec = apr_v3_cruz(tvec, e1);
            double v = apr_v3_dot(direcao, qvec)*inv;
            if (v < 0.0 || u+v > 1.0) continue;
            double t = apr_v3_dot(e2, qvec)*inv;
            if (t <= 1e-4) continue;
            if (melhor.acertou && t >= melhor.t) continue;
            double w = 1.0 - u - v;
            AprV3 normal = apr_v3_normaliza(apr_v3_soma(
                apr_v3_esc(apr_v3_vetor(forma.normais[ia]), w),
                apr_v3_soma(
                    apr_v3_esc(apr_v3_vetor(forma.normais[ib]), u),
                    apr_v3_esc(apr_v3_vetor(forma.normais[ic]),
                               v))));
            if (normal.x == 0.0 && normal.y == 0.0 &&
                normal.z == 0.0)
                normal = apr_v3_normaliza(normal_bruta);
            AprV3 local = apr_v3_soma(apr_v3_esc(a, w),
                apr_v3_soma(apr_v3_esc(b, u), apr_v3_esc(c, v)));
            melhor = (AprAcerto3){true, t, normal, local, forma};
        }
        return melhor;
    }
    if (forma.tipo == 7) {  /* grupo: objeto reutilizável */
        AprAcerto3 melhor = apr_sem_acerto();
        for (int64_t i = 0; i < forma.qtd_filhos; i++) {
            AprAcerto3 candidato = apr_forma3_intersecao(
                forma.filhos[i], origem, direcao);
            if (candidato.acertou &&
                (!melhor.acertou || candidato.t < melhor.t))
                melhor = candidato;
        }
        return melhor;
    }
    if (forma.tipo == 8) {  /* transformada: instância */
        if (forma.qtd_filhos < 1) return apr_sem_acerto();
        AprV3 posicao = apr_v3_ponto(forma.a);
        AprV3 rotacao = apr_v3_vetor(forma.rotacao);
        AprV3 escala = apr_v3_vetor(forma.escala);
        if (!isfinite(posicao.x) || !isfinite(posicao.y) ||
            !isfinite(posicao.z) || !isfinite(rotacao.x) ||
            !isfinite(rotacao.y) || !isfinite(rotacao.z) ||
            !isfinite(escala.x) || !isfinite(escala.y) ||
            !isfinite(escala.z) || escala.x == 0.0 ||
            escala.y == 0.0 || escala.z == 0.0)
            return apr_sem_acerto();
        AprV3 sem_giro = apr_gira3_inverso(
            apr_v3_sub(origem, posicao), rotacao);
        AprV3 origem_local = apr_v3(sem_giro.x/escala.x,
                                    sem_giro.y/escala.y,
                                    sem_giro.z/escala.z);
        AprV3 dir_sem_giro = apr_gira3_inverso(direcao, rotacao);
        AprV3 direcao_local = apr_v3_normaliza(apr_v3(
            dir_sem_giro.x/escala.x, dir_sem_giro.y/escala.y,
            dir_sem_giro.z/escala.z));
        if (direcao_local.x == 0.0 && direcao_local.y == 0.0 &&
            direcao_local.z == 0.0)
            return apr_sem_acerto();
        AprAcerto3 acerto = apr_forma3_intersecao(
            forma.filhos[0], origem_local, direcao_local);
        if (!acerto.acertou) return apr_sem_acerto();
        AprV3 ponto_local = apr_v3_soma(
            origem_local, apr_v3_esc(direcao_local, acerto.t));
        AprV3 ponto = apr_v3_soma(posicao, apr_gira3(apr_v3(
            ponto_local.x*escala.x, ponto_local.y*escala.y,
            ponto_local.z*escala.z), rotacao));
        double t = apr_v3_dot(apr_v3_sub(ponto, origem), direcao);
        if (t <= 1e-4) return apr_sem_acerto();
        AprV3 normal = apr_v3_normaliza(apr_gira3(apr_v3(
            acerto.normal.x/escala.x, acerto.normal.y/escala.y,
            acerto.normal.z/escala.z), rotacao));
        if (normal.x == 0.0 && normal.y == 0.0 && normal.z == 0.0)
            return apr_sem_acerto();
        return (AprAcerto3){true, t, normal, acerto.local,
                            acerto.folha};
    }
    AprAcerto3 acerto = apr_forma3_intersecao_primitiva(
        forma, origem, direcao);
    if (acerto.acertou) acerto.folha = forma;
    return acerto;
}
static bool apr_cena_acerta(AprCena cena, AprV3 origem, AprV3 direcao,
                            double t_maximo, AprAcerto3 *acerto,
                            AprForma3 *forma) {
    bool achou = false;
    double melhor_t = t_maximo;
    for (int64_t i = 0; i < cena.qtd_formas; i++) {
        AprAcerto3 candidato = apr_forma3_intersecao(
            cena.formas[i], origem, direcao);
        if (candidato.acertou && candidato.t < melhor_t) {
            melhor_t = candidato.t;
            *acerto = candidato;
            *forma = candidato.folha;
            achou = true;
        }
    }
    return achou;
}
typedef struct { double r; double g; double b; } AprCorLinear;
static AprCorLinear apr_cena_cor(AprCena cena, AprV3 origem,
                                 AprV3 direcao, int profundidade) {
    AprAcerto3 acerto; AprForma3 forma;
    if (!apr_cena_acerta(cena, origem, direcao, INFINITY,
                         &acerto, &forma))
        return (AprCorLinear){cena.fundo.vermelho/255.0,
                              cena.fundo.verde/255.0,
                              cena.fundo.azul/255.0};
    AprV3 ponto = apr_v3_soma(origem, apr_v3_esc(direcao, acerto.t));
    AprV3 normal = acerto.normal;
    AprMaterial material = forma.superficie.material;
    AprTextura textura = forma.superficie.textura;
    AprCor cor_textura = apr_textura_cor(textura, acerto.local);
    int64_t canais_textura[3] = {cor_textura.vermelho,
                                 cor_textura.verde, cor_textura.azul};
    int64_t canais_base[3] = {material.cor_base.vermelho,
                              material.cor_base.verde,
                              material.cor_base.azul};
    double albedo[3];
    for (int i = 0; i < 3; i++)
        albedo[i] = canais_textura[i]/255.0 * canais_base[i]/255.0;
    if (material.relevo > 0.0) {
        AprRuido ruido = {textura.semente >= 0 ? textura.semente : 7};
        AprVetor grad = apr_ruido_gradiente(
            ruido, ponto.x*textura.escala, ponto.z*textura.escala,
            1.0);
        AprV3 ajuda = fabs(normal.y) < 0.9 ? apr_v3(0.0, 1.0, 0.0)
                                           : apr_v3(1.0, 0.0, 0.0);
        AprV3 tangente = apr_v3_normaliza(apr_v3_cruz(ajuda, normal));
        AprV3 bitangente = apr_v3_cruz(normal, tangente);
        AprV3 perturbada = apr_v3_soma(normal, apr_v3_soma(
            apr_v3_esc(tangente, grad.x*material.relevo*0.35),
            apr_v3_esc(bitangente, grad.y*material.relevo*0.35)));
        normal = apr_v3_normaliza(perturbada);
        if (normal.x == 0.0 && normal.y == 0.0 && normal.z == 0.0)
            normal = apr_v3(0.0, 1.0, 0.0);
    }
    AprV3 vista = apr_v3_esc(direcao, -1.0);
    double ndv = fmax(0.0, apr_v3_dot(normal, vista));
    double fresnel = pow(1.0-ndv, 5.0);
    double valor[3] = {albedo[0]*0.05, albedo[1]*0.05,
                       albedo[2]*0.05};
    for (int64_t li = 0; li < cena.qtd_luzes; li++) {
        AprLuz3 luz = cena.luzes[li];
        double cor_luz[3] = {luz.cor.vermelho/255.0,
                             luz.cor.verde/255.0,
                             luz.cor.azul/255.0};
        if (luz.tipo == 2) {
            for (int i = 0; i < 3; i++)
                valor[i] += albedo[i]*cor_luz[i]*luz.intensidade;
            continue;
        }
        AprV3 direcao_luz; double atenuacao; double t_sombra;
        if (luz.tipo == 0 || luz.tipo == 3) {
            AprV3 para_luz = apr_v3_sub(apr_v3_ponto(luz.posicao),
                                        ponto);
            double distancia = apr_v3_norma(para_luz);
            if (distancia == 0.0) continue;
            direcao_luz = apr_v3_esc(para_luz, 1.0/distancia);
            atenuacao = luz.intensidade /
                        (1.0 + 0.05*distancia*distancia);
            t_sombra = distancia;
        } else {
            direcao_luz = apr_v3_normaliza(apr_v3_vetor(luz.direcao));
            if (direcao_luz.x == 0.0 && direcao_luz.y == 0.0 &&
                direcao_luz.z == 0.0)
                continue;
            atenuacao = luz.intensidade;
            t_sombra = INFINITY;
        }
        double ndl = apr_v3_dot(normal, direcao_luz);
        double difusa = fmax(0.0, ndl);
        if (material.subsuperficie > 0.0) {
            double abraco = 0.6 * material.subsuperficie;
            difusa = fmax(0.0, (ndl + abraco) / (1.0 + abraco));
        }
        if (difusa == 0.0 && material.metalicidade == 0.0 &&
            material.subsuperficie == 0.0)
            continue;
        AprV3 origem_sombra = apr_v3_soma(ponto,
                                          apr_v3_esc(normal, 1e-4));
        AprAcerto3 sombra_acerto; AprForma3 sombra_forma;
        if (luz.tipo == 3 && luz.raio > 0.0) {
            /* sombra suave: fração visível da janela */
            static const double desloc[6][3] = {
                {1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1},{0,0,-1}};
            int visiveis = 0;
            for (int d = 0; d < 6; d++) {
                AprV3 alvo = apr_v3_soma(
                    apr_v3_ponto(luz.posicao),
                    apr_v3_esc(apr_v3(desloc[d][0], desloc[d][1],
                                      desloc[d][2]), luz.raio));
                AprV3 para_alvo = apr_v3_sub(alvo, ponto);
                double distancia_alvo = apr_v3_norma(para_alvo);
                if (distancia_alvo == 0.0) { visiveis++; continue; }
                if (!apr_cena_acerta(
                        cena, origem_sombra,
                        apr_v3_esc(para_alvo, 1.0/distancia_alvo),
                        distancia_alvo - 1e-4, &sombra_acerto,
                        &sombra_forma))
                    visiveis++;
            }
            double fracao = visiveis / 6.0;
            if (fracao == 0.0) continue;
            atenuacao *= fracao;
        } else if (apr_cena_acerta(cena, origem_sombra, direcao_luz,
                            t_sombra - 1e-4, &sombra_acerto,
                            &sombra_forma))
            continue;
        AprV3 meio = apr_v3_normaliza(apr_v3_soma(direcao_luz, vista));
        double ndh = fmax(0.0, apr_v3_dot(normal, meio));
        double expoente = 8.0 + (1.0-material.rugosidade) *
                                (1.0-material.rugosidade) * 248.0;
        double especular = pow(ndh, expoente) *
                           (1.0 - material.rugosidade*0.75);
        if (material.anisotropia > 0.0) {
            AprV3 ajuda_a = fabs(normal.y) < 0.9
                                ? apr_v3(0.0, 1.0, 0.0)
                                : apr_v3(1.0, 0.0, 0.0);
            AprV3 tangente_a = apr_v3_normaliza(
                apr_v3_cruz(ajuda_a, normal));
            double ao_longo = fabs(apr_v3_dot(meio, tangente_a));
            especular *= (1.0 - material.anisotropia * 0.45 +
                          material.anisotropia * ao_longo);
        }
        double contra = fmax(0.0, apr_v3_dot(
            apr_v3_esc(direcao_luz, -1.0), vista));
        double vazamento = contra * contra * contra *
                           material.subsuperficie;
        AprCor irid = apr_paleta_iridescente(fresnel*0.7 +
                                             difusa*0.3);
        int64_t canais_irid[3] = {irid.vermelho, irid.verde,
                                  irid.azul};
        for (int i = 0; i < 3; i++) {
            double tinta = canais_base[i]/255.0;
            double espec_tinta = 0.04*(1.0-material.metalicidade) +
                                 material.metalicidade*tinta;
            valor[i] += albedo[i]*difusa*atenuacao*cor_luz[i];
            valor[i] += especular*atenuacao*cor_luz[i]*espec_tinta;
            valor[i] += canais_irid[i]/255.0*fresnel*
                        material.iridescencia*0.85*atenuacao;
            valor[i] += albedo[i]*vazamento*atenuacao*cor_luz[i];
        }
    }
    double peso = fresnel*(0.04+material.metalicidade) +
        (1.0-material.rugosidade)*(1.0-material.rugosidade) *
        (0.25 + 0.75*material.metalicidade);
    peso = fmin(0.9, fmax(0.0, peso));
    if (profundidade < 2 && peso > 0.01) {
        AprV3 refletida = apr_v3_sub(direcao, apr_v3_esc(
            normal, 2.0*apr_v3_dot(direcao, normal)));
        AprV3 origem_rebote = apr_v3_soma(ponto,
                                          apr_v3_esc(normal, 1e-4));
        AprCorLinear rebote = apr_cena_cor(
            cena, origem_rebote, apr_v3_normaliza(refletida),
            profundidade+1);
        double canais_rebote[3] = {rebote.r, rebote.g, rebote.b};
        for (int i = 0; i < 3; i++) {
            double tinta = canais_base[i]/255.0;
            double fator = (1.0-material.metalicidade)*0.25 +
                           material.metalicidade*tinta;
            valor[i] += canais_rebote[i]*peso*fator*2.0;
        }
    }
    if (material.transmissao > 0.0 && profundidade < 2) {
        int entrando = apr_v3_dot(direcao, normal) < 0.0;
        AprV3 normal_vidro = entrando ? normal
                                      : apr_v3_esc(normal, -1.0);
        double razao = entrando ? (1.0/1.5) : 1.5;
        double cosseno = -apr_v3_dot(direcao, normal_vidro);
        double k = 1.0 - razao*razao*(1.0 - cosseno*cosseno);
        if (k >= 0.0) {
            AprV3 refratada = apr_v3_normaliza(apr_v3_soma(
                apr_v3_esc(direcao, razao),
                apr_v3_esc(normal_vidro,
                           razao*cosseno - sqrt(k))));
            AprV3 origem_vidro = apr_v3_soma(
                ponto, apr_v3_esc(refratada, 1e-4));
            AprCorLinear atraves = apr_cena_cor(
                cena, origem_vidro, refratada, profundidade+1);
            double canais_atraves[3] = {atraves.r, atraves.g,
                                        atraves.b};
            double peso_vidro = material.transmissao *
                                (1.0 - fresnel);
            for (int i = 0; i < 3; i++) {
                double tinta = canais_base[i]/255.0;
                valor[i] = valor[i]*(1.0 - peso_vidro) +
                    canais_atraves[i]*peso_vidro*
                        (0.25 + 0.75*tinta);
            }
        }
    }
    return (AprCorLinear){valor[0], valor[1], valor[2]};
}
static AprImagem apr_cena_renderizar(AprCena cena, AprCamera camera,
                                     int64_t largura, int64_t altura,
                                     int64_t amostras, int linha) {
    if (largura <= 0 || altura <= 0)
        return apr_imagem_criar(0, 0, cena.fundo, linha);
    AprImagem imagem = apr_imagem_criar(largura, altura, cena.fundo,
                                        linha);
    if (imagem.largura == 0) return imagem;
    amostras = amostras < 1 ? 1 : amostras > 4 ? 4 : amostras;
    double campo = apr_flut_seguro(camera.campo, 0.9);
    campo = fmin(2.8, fmax(0.05, campo));
    AprV3 posicao = apr_v3_ponto(camera.posicao);
    AprV3 frente = apr_v3_normaliza(apr_v3_sub(
        apr_v3_ponto(camera.olhar), posicao));
    if (frente.x == 0.0 && frente.y == 0.0 && frente.z == 0.0)
        frente = apr_v3(0.0, 0.0, -1.0);
    AprV3 direita = apr_v3_normaliza(apr_v3_cruz(
        frente, apr_v3_vetor(camera.cima)));
    if (direita.x == 0.0 && direita.y == 0.0 && direita.z == 0.0)
        direita = apr_v3(1.0, 0.0, 0.0);
    AprV3 cima = apr_v3_cruz(direita, frente);
    double tangente = tan(campo/2.0);
    double aspecto = (double)largura/(double)altura;
    for (int64_t py = 0; py < altura; py++) {
        for (int64_t px = 0; px < largura; px++) {
            double soma[3] = {0.0, 0.0, 0.0};
            for (int64_t sy = 0; sy < amostras; sy++) {
                for (int64_t sx = 0; sx < amostras; sx++) {
                    double u = (px + (sx+0.5)/amostras)/largura;
                    double v = (py + (sy+0.5)/amostras)/altura;
                    double x = (2.0*u-1.0)*aspecto*tangente;
                    double y = (1.0-2.0*v)*tangente;
                    AprV3 direcao = apr_v3_normaliza(apr_v3_soma(
                        frente, apr_v3_soma(apr_v3_esc(direita, x),
                                            apr_v3_esc(cima, y))));
                    AprV3 origem_raio = posicao;
                    if (camera.abertura > 0.0 && camera.foco > 0.0 &&
                        amostras > 1) {
                        int64_t indice = sy*amostras + sx;
                        int64_t total_amostras = amostras*amostras;
                        double angulo = indice * 2.399963;
                        double raio_lente = camera.abertura * sqrt(
                            (indice + 0.5) /
                            (double)total_amostras);
                        origem_raio = apr_v3_soma(posicao,
                            apr_v3_soma(
                                apr_v3_esc(direita,
                                    cos(angulo)*raio_lente),
                                apr_v3_esc(cima,
                                    sin(angulo)*raio_lente)));
                        AprV3 ponto_foco = apr_v3_soma(
                            posicao, apr_v3_esc(direcao,
                                                camera.foco));
                        direcao = apr_v3_normaliza(
                            apr_v3_sub(ponto_foco, origem_raio));
                    }
                    AprCorLinear cor = apr_cena_cor(
                        cena, origem_raio, direcao, 0);
                    soma[0] += cor.r; soma[1] += cor.g;
                    soma[2] += cor.b;
                }
            }
            double total = (double)(amostras*amostras);
            int64_t j = (py*largura+px)*4;
            for (int i = 0; i < 3; i++)
                imagem.dados[j+i] = (uint8_t)apr_canal_de_flutuante(
                    fmin(1.0, fmax(0.0, soma[i]/total)));
            imagem.dados[j+3] = 255;
        }
    }
    return imagem;
}

/* fatia 20: GIF89a nosso — pontilhamento Floyd-Steinberg
   determinístico e LZW próprio, espelho do interpretador
   byte a byte; paleta adaptativa na fatia 21 */
typedef struct { uint8_t *dados; int64_t qtd; int64_t capacidade; }
    AprBuf;
static void apr_buf_poe(AprBuf *b, uint8_t byte) {
    if (b->qtd >= b->capacidade) {
        b->capacidade = b->capacidade ? b->capacidade * 2 : 4096;
        b->dados = realloc(b->dados, (size_t)b->capacidade);
        if (!b->dados) { fprintf(stderr, "sem memória\n"); exit(1); }
    }
    b->dados[b->qtd++] = byte;
}
static void apr_buf_bytes(AprBuf *b, const void *dados, int64_t qtd) {
    const uint8_t *p = dados;
    for (int64_t i = 0; i < qtd; i++) apr_buf_poe(b, p[i]);
}
static void apr_gif_lzw(AprBuf *saida, const uint8_t *pixels,
                        int64_t qtd) {
    /* tabela (prefixo, pixel) -> código, sondagem linear */
    static int32_t chaves[16384];
    static int32_t codigos[16384];
    for (int i = 0; i < 16384; i++) chaves[i] = -1;
    uint32_t acumulador = 0;
    int bits = 0;
    int tamanho = 9;
    int proximo = 258;
    /* emite código com tamanho corrente */
    #define APR_EMITE(codigo) do { \
        acumulador |= (uint32_t)(codigo) << bits; \
        bits += tamanho; \
        while (bits >= 8) { \
            apr_buf_poe(saida, (uint8_t)(acumulador & 0xff)); \
            acumulador >>= 8; bits -= 8; \
        } \
    } while (0)
    APR_EMITE(256);
    int prefixo = pixels[0];
    for (int64_t i = 1; i < qtd; i++) {
        int pixel = pixels[i];
        int32_t chave = (prefixo << 8) | pixel;
        int32_t pos = (chave * 2654435761u >> 18) & 16383;
        while (chaves[pos] != -1 && chaves[pos] != chave)
            pos = (pos + 1) & 16383;
        if (chaves[pos] == chave) {
            prefixo = codigos[pos];
        } else {
            APR_EMITE(prefixo);
            if (proximo < 4096) {
                chaves[pos] = chave;
                codigos[pos] = proximo;
                proximo++;
                if (proximo - 1 == (1 << tamanho) && tamanho < 12)
                    tamanho++;
            } else {
                APR_EMITE(256);
                for (int j = 0; j < 16384; j++) chaves[j] = -1;
                proximo = 258;
                tamanho = 9;
            }
            prefixo = pixel;
        }
    }
    APR_EMITE(prefixo);
    APR_EMITE(257);
    if (bits > 0) apr_buf_poe(saida, (uint8_t)(acumulador & 0xff));
    #undef APR_EMITE
}
/* fatia 21: paleta adaptativa de 255 cores por corte mediano
   deterministico sobre amostra dos quadros, mesma conta
   inteira do interpretador, indice 255 reservado ao
   transparente da diferenca entre quadros; pontilhamento
   Floyd-Steinberg sobre a cor mais proxima da paleta */
typedef struct { uint8_t vermelho; uint8_t verde; uint8_t azul;
                 int64_t contagem; } AprCorAmostra;
typedef struct { int inicio; int quantidade;
                 int64_t populacao; int amplitude; }
    AprCaixaCor;
static int apr_gif_canal;
static int apr_gif_compara_cor(const void *a, const void *b) {
    const AprCorAmostra *ca = a, *cb = b;
    int va[3] = {ca->vermelho, ca->verde, ca->azul};
    int vb[3] = {cb->vermelho, cb->verde, cb->azul};
    if (va[apr_gif_canal] != vb[apr_gif_canal])
        return va[apr_gif_canal] - vb[apr_gif_canal];
    for (int c = 0; c < 3; c++)
        if (va[c] != vb[c]) return va[c] - vb[c];
    return 0;
}
static int apr_gif_compara_amostra(const void *a, const void *b) {
    uint32_t va = *(const uint32_t *)a;
    uint32_t vb = *(const uint32_t *)b;
    return va < vb ? -1 : va > vb ? 1 : 0;
}
static void apr_gif_resumo(AprCorAmostra *cores, AprCaixaCor *caixa) {
    caixa->populacao = 0;
    caixa->amplitude = 0;
    int minimo[3] = {255, 255, 255};
    int maximo[3] = {0, 0, 0};
    for (int i = 0; i < caixa->quantidade; i++) {
        AprCorAmostra cor = cores[caixa->inicio + i];
        int valores[3] = {cor.vermelho, cor.verde, cor.azul};
        caixa->populacao += cor.contagem;
        for (int c = 0; c < 3; c++) {
            if (valores[c] < minimo[c]) minimo[c] = valores[c];
            if (valores[c] > maximo[c]) maximo[c] = valores[c];
        }
    }
    for (int c = 0; c < 3; c++)
        if (maximo[c] - minimo[c] > caixa->amplitude)
            caixa->amplitude = maximo[c] - minimo[c];
}
static void apr_gif_paleta(AprVideo video, int64_t largura,
                           int64_t altura, int64_t quadros,
                           uint8_t paleta[256][3]) {
    int64_t total = quadros * largura * altura;
    int64_t passo = total <= 65536
                        ? 1 : (total + 65535) / 65536;
    uint32_t *amostra = apr_aloca_versao(
        sizeof(uint32_t) * 65537);
    int64_t quantidade_amostra = 0;
    int64_t indice = 0;
    for (int64_t q = 0; q < quadros; q++) {
        AprImagem quadro = video.qtd_quadros
            ? video.quadros[q]
            : (AprImagem){1, 1, NULL, NULL};
        for (int64_t y = 0; y < altura; y++)
            for (int64_t x = 0; x < largura; x++) {
                if (indice % passo == 0) {
                    uint32_t cor = 0;
                    if (x < quadro.largura &&
                        y < quadro.altura && quadro.dados) {
                        int64_t j =
                            (y * quadro.largura + x) * 4;
                        cor = ((uint32_t)quadro.dados[j] << 16) |
                              ((uint32_t)quadro.dados[j + 1]
                               << 8) |
                              quadro.dados[j + 2];
                    }
                    amostra[quantidade_amostra++] = cor;
                }
                indice++;
            }
    }
    qsort(amostra, (size_t)quantidade_amostra, sizeof(uint32_t),
          apr_gif_compara_amostra);
    AprCorAmostra *cores = apr_aloca_versao(
        sizeof(AprCorAmostra) *
        (size_t)(quantidade_amostra ? quantidade_amostra : 1));
    int quantidade_cores = 0;
    for (int64_t i = 0; i < quantidade_amostra; i++) {
        if (quantidade_cores > 0) {
            AprCorAmostra *ultima =
                &cores[quantidade_cores - 1];
            uint32_t empacotada =
                ((uint32_t)ultima->vermelho << 16) |
                ((uint32_t)ultima->verde << 8) | ultima->azul;
            if (empacotada == amostra[i]) {
                ultima->contagem++;
                continue;
            }
        }
        cores[quantidade_cores] = (AprCorAmostra){
            (uint8_t)(amostra[i] >> 16),
            (uint8_t)(amostra[i] >> 8), (uint8_t)amostra[i], 1};
        quantidade_cores++;
    }
    apr_libera_versao(amostra);
    AprCaixaCor caixas[256];
    int quantidade_caixas = 0;
    if (quantidade_cores > 0) {
        caixas[0] = (AprCaixaCor){0, quantidade_cores, 0, 0};
        apr_gif_resumo(cores, &caixas[0]);
        quantidade_caixas = 1;
    }
    while (quantidade_caixas < 255) {
        int melhor = -1;
        for (int i = 0; i < quantidade_caixas; i++) {
            if (caixas[i].quantidade < 2 ||
                caixas[i].amplitude == 0)
                continue;
            if (melhor < 0 ||
                caixas[i].populacao >
                    caixas[melhor].populacao ||
                (caixas[i].populacao ==
                     caixas[melhor].populacao &&
                 caixas[i].amplitude >
                     caixas[melhor].amplitude))
                melhor = i;
        }
        if (melhor < 0) break;
        AprCaixaCor caixa = caixas[melhor];
        int minimo[3] = {255, 255, 255};
        int maximo[3] = {0, 0, 0};
        for (int i = 0; i < caixa.quantidade; i++) {
            AprCorAmostra cor = cores[caixa.inicio + i];
            int valores[3] = {cor.vermelho, cor.verde, cor.azul};
            for (int c = 0; c < 3; c++) {
                if (valores[c] < minimo[c]) minimo[c] = valores[c];
                if (valores[c] > maximo[c]) maximo[c] = valores[c];
            }
        }
        apr_gif_canal = 0;
        int maior = -1;
        for (int c = 0; c < 3; c++)
            if (maximo[c] - minimo[c] > maior) {
                maior = maximo[c] - minimo[c];
                apr_gif_canal = c;
            }
        qsort(cores + caixa.inicio, (size_t)caixa.quantidade,
              sizeof(AprCorAmostra), apr_gif_compara_cor);
        int64_t acumulado = 0;
        int corte = caixa.quantidade - 1;
        for (int i = 0; i < caixa.quantidade; i++) {
            acumulado += cores[caixa.inicio + i].contagem;
            if (acumulado * 2 >= caixa.populacao) {
                corte = i + 1;
                break;
            }
        }
        if (corte < 1) corte = 1;
        if (corte > caixa.quantidade - 1)
            corte = caixa.quantidade - 1;
        caixas[melhor] = (AprCaixaCor){caixa.inicio, corte, 0, 0};
        apr_gif_resumo(cores, &caixas[melhor]);
        caixas[quantidade_caixas] = (AprCaixaCor){
            caixa.inicio + corte, caixa.quantidade - corte, 0, 0};
        apr_gif_resumo(cores, &caixas[quantidade_caixas]);
        quantidade_caixas++;
    }
    for (int i = 0; i < 256; i++) {
        if (i >= quantidade_caixas) {
            paleta[i][0] = paleta[i][1] = paleta[i][2] = 0;
            continue;
        }
        int64_t somas[3] = {0, 0, 0};
        for (int j = 0; j < caixas[i].quantidade; j++) {
            AprCorAmostra cor = cores[caixas[i].inicio + j];
            somas[0] += (int64_t)cor.vermelho * cor.contagem;
            somas[1] += (int64_t)cor.verde * cor.contagem;
            somas[2] += (int64_t)cor.azul * cor.contagem;
        }
        for (int c = 0; c < 3; c++)
            paleta[i][c] = (uint8_t)(
                (2 * somas[c] + caixas[i].populacao) /
                (2 * caixas[i].populacao));
    }
    apr_libera_versao(cores);
}
typedef struct { uint32_t chave; int indice; bool ocupado; }
    AprGifCache;
static AprOctetos apr_video_para_gif(AprVideo video) {
    int64_t largura = video.qtd_quadros
                          ? video.quadros[0].largura : 0;
    int64_t altura = video.qtd_quadros
                         ? video.quadros[0].altura : 0;
    if (largura <= 0 || altura <= 0) { largura = 1; altura = 1; }
    int64_t quadros = video.qtd_quadros ? video.qtd_quadros : 1;
    uint8_t paleta[256][3];
    apr_gif_paleta(video, largura, altura, quadros, paleta);
    AprBuf dados = {NULL, 0, 0};
    apr_buf_bytes(&dados, "GIF89a", 6);
    apr_buf_poe(&dados, (uint8_t)(largura & 0xff));
    apr_buf_poe(&dados, (uint8_t)((largura >> 8) & 0xff));
    apr_buf_poe(&dados, (uint8_t)(altura & 0xff));
    apr_buf_poe(&dados, (uint8_t)((altura >> 8) & 0xff));
    apr_buf_poe(&dados, 0xf7);
    apr_buf_poe(&dados, 0);
    apr_buf_poe(&dados, 0);
    for (int i = 0; i < 256; i++) {
        apr_buf_poe(&dados, paleta[i][0]);
        apr_buf_poe(&dados, paleta[i][1]);
        apr_buf_poe(&dados, paleta[i][2]);
    }
    apr_buf_bytes(&dados,
                  "\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00", 19);
    int64_t atraso = (int64_t)(100.0 / video.quadros_por_segundo
                               + 0.5);
    if (atraso < 2) atraso = 2;
    double *erros = apr_aloca_versao(
        sizeof(double) * (size_t)(largura * altura * 3));
    uint8_t *indices = apr_aloca_versao(
        (size_t)(largura * altura));
    uint8_t *anterior = apr_aloca_versao(
        (size_t)(largura * altura));
    uint8_t *recorte = apr_aloca_versao(
        (size_t)(largura * altura));
    AprGifCache *cache = apr_aloca_versao(
        sizeof(AprGifCache) * 262144);
    memset(cache, 0, sizeof(AprGifCache) * 262144);
    for (int64_t q = 0; q < quadros; q++) {
        AprImagem quadro = video.qtd_quadros
            ? video.quadros[q]
            : (AprImagem){1, 1, NULL, NULL};
        memset(erros, 0,
               sizeof(double) * (size_t)(largura * altura * 3));
        for (int64_t y = 0; y < altura; y++) {
            for (int64_t x = 0; x < largura; x++) {
                double valores[3] = {0.0, 0.0, 0.0};
                if (x < quadro.largura && y < quadro.altura &&
                    quadro.dados) {
                    int64_t j = (y * quadro.largura + x) * 4;
                    valores[0] = quadro.dados[j];
                    valores[1] = quadro.dados[j + 1];
                    valores[2] = quadro.dados[j + 2];
                }
                double *erro = &erros[(y * largura + x) * 3];
                int ajustados[3];
                for (int c = 0; c < 3; c++) {
                    valores[c] += erro[c];
                    int ajustado =
                        (int)floor(valores[c] + 0.5);
                    ajustados[c] = ajustado < 0 ? 0
                                   : ajustado > 255 ? 255
                                                     : ajustado;
                }
                uint32_t chave =
                    ((uint32_t)ajustados[0] << 16) |
                    ((uint32_t)ajustados[1] << 8) |
                    (uint32_t)ajustados[2];
                int posicao = (int)(
                    (chave * 2654435761u >> 14) & 262143);
                int escolhido = -1;
                int tentativas;
                for (tentativas = 0; tentativas < 128;
                     tentativas++) {
                    int pos = (posicao + tentativas) & 262143;
                    if (!cache[pos].ocupado) break;
                    if (cache[pos].chave == chave) {
                        escolhido = cache[pos].indice;
                        break;
                    }
                }
                if (escolhido < 0) {
                    int melhor = -1;
                    escolhido = 0;
                    /* so as 255 cores: 255 e o transparente */
                    for (int i = 0; i < 255; i++) {
                        int dr = ajustados[0] - paleta[i][0];
                        int dg = ajustados[1] - paleta[i][1];
                        int db = ajustados[2] - paleta[i][2];
                        int distancia = dr * dr + dg * dg +
                                        db * db;
                        if (melhor < 0 || distancia < melhor) {
                            melhor = distancia;
                            escolhido = i;
                        }
                    }
                    int pos = tentativas < 128
                        ? (posicao + tentativas) & 262143
                        : posicao;
                    cache[pos].chave = chave;
                    cache[pos].indice = escolhido;
                    cache[pos].ocupado = true;
                }
                indices[y * largura + x] =
                    (uint8_t)escolhido;
                double resto[3] = {
                    valores[0] - paleta[escolhido][0],
                    valores[1] - paleta[escolhido][1],
                    valores[2] - paleta[escolhido][2]};
                static const int dxs[4] = {1, -1, 0, 1};
                static const int dys[4] = {0, 1, 1, 1};
                static const double pesos[4] = {
                    7.0/16, 3.0/16, 5.0/16, 1.0/16};
                for (int d = 0; d < 4; d++) {
                    int64_t nx = x + dxs[d], ny = y + dys[d];
                    if (nx < 0 || nx >= largura || ny >= altura)
                        continue;
                    double *alvo = &erros[(ny * largura + nx) * 3];
                    for (int c = 0; c < 3; c++)
                        alvo[c] += resto[c] * pesos[d];
                }
            }
        }
        /* diferenca contra o quadro anterior ja quantizado:
           primeiro inteiro sem transparente; seguintes
           recortados na caixa envolvente do que mudou, igual
           dentro dela vira transparente 255, sem mudanca um
           ponto transparente de 1x1 guardando o atraso;
           disposal 1 mantem o anterior para compor sobre */
        int64_t x0 = 0, y0 = 0;
        int64_t largura_recorte = largura;
        int64_t altura_recorte = altura;
        uint8_t *pixels = indices;
        int64_t qtd_pixels = largura * altura;
        uint8_t pacote = 0x04, transparente = 0;
        if (q > 0) {
            int64_t x1 = -1, y1 = -1;
            x0 = largura; y0 = altura;
            for (int64_t y = 0; y < altura; y++)
                for (int64_t x = 0; x < largura; x++)
                    if (indices[y * largura + x] !=
                        anterior[y * largura + x]) {
                        if (x < x0) x0 = x;
                        if (x > x1) x1 = x;
                        if (y < y0) y0 = y;
                        if (y > y1) y1 = y;
                    }
            pacote = 0x05; transparente = 255;
            if (x1 < 0) {
                x0 = 0; y0 = 0;
                largura_recorte = 1; altura_recorte = 1;
                recorte[0] = 255;
                pixels = recorte; qtd_pixels = 1;
            } else {
                largura_recorte = x1 - x0 + 1;
                altura_recorte = y1 - y0 + 1;
                int64_t pos = 0;
                for (int64_t y = y0; y <= y1; y++)
                    for (int64_t x = x0; x <= x1; x++)
                        recorte[pos++] =
                            indices[y * largura + x] ==
                                    anterior[y * largura + x]
                                ? 255
                                : indices[y * largura + x];
                pixels = recorte;
                qtd_pixels = largura_recorte * altura_recorte;
            }
        }
        memcpy(anterior, indices, (size_t)(largura * altura));
        apr_buf_bytes(&dados, "\x21\xf9\x04", 3);
        apr_buf_poe(&dados, pacote);
        apr_buf_poe(&dados, (uint8_t)(atraso & 0xff));
        apr_buf_poe(&dados, (uint8_t)((atraso >> 8) & 0xff));
        apr_buf_poe(&dados, transparente);
        apr_buf_poe(&dados, 0);
        apr_buf_poe(&dados, 0x2c);
        apr_buf_poe(&dados, (uint8_t)(x0 & 0xff));
        apr_buf_poe(&dados, (uint8_t)((x0 >> 8) & 0xff));
        apr_buf_poe(&dados, (uint8_t)(y0 & 0xff));
        apr_buf_poe(&dados, (uint8_t)((y0 >> 8) & 0xff));
        apr_buf_poe(&dados,
                    (uint8_t)(largura_recorte & 0xff));
        apr_buf_poe(&dados,
                    (uint8_t)((largura_recorte >> 8) & 0xff));
        apr_buf_poe(&dados,
                    (uint8_t)(altura_recorte & 0xff));
        apr_buf_poe(&dados,
                    (uint8_t)((altura_recorte >> 8) & 0xff));
        apr_buf_poe(&dados, 0);
        apr_buf_poe(&dados, 8);
        AprBuf comprimido = {NULL, 0, 0};
        apr_gif_lzw(&comprimido, pixels, qtd_pixels);
        for (int64_t i = 0; i < comprimido.qtd; i += 255) {
            int64_t bloco = comprimido.qtd - i > 255
                                ? 255 : comprimido.qtd - i;
            apr_buf_poe(&dados, (uint8_t)bloco);
            apr_buf_bytes(&dados, comprimido.dados + i, bloco);
        }
        apr_buf_poe(&dados, 0);
        apr_libera_versao(comprimido.dados);
    }
    apr_buf_poe(&dados, 0x3b);
    apr_libera_versao(erros);
    apr_libera_versao(indices);
    apr_libera_versao(anterior);
    apr_libera_versao(recorte);
    apr_libera_versao(cache);
    AprOctetos resultado = apr_octetos_de_bytes(dados.dados,
                                                dados.qtd);
    apr_libera_versao(dados.dados);
    return resultado;
}
static AprPonto3 apr_ponto3_somar(AprPonto3 p, AprVetor3 v) {
    return (AprPonto3){p.x+v.x, p.y+v.y, p.z+v.z};
}
static AprVetor3 apr_ponto3_diferenca(AprPonto3 a, AprPonto3 b) {
    return (AprVetor3){a.x-b.x, a.y-b.y, a.z-b.z};
}
static double apr_ponto3_distancia(AprPonto3 a, AprPonto3 b) {
    return apr_v3_norma(apr_v3_sub(apr_v3_ponto(a), apr_v3_ponto(b)));
}
static AprPonto3 apr_ponto3_interpolar(AprPonto3 a, AprPonto3 b,
                                       double parte) {
    parte = apr_parte_presa(parte);
    return (AprPonto3){a.x+(b.x-a.x)*parte, a.y+(b.y-a.y)*parte,
                       a.z+(b.z-a.z)*parte};
}
static AprVetor3 apr_vetor3_somar(AprVetor3 a, AprVetor3 b) {
    return (AprVetor3){a.x+b.x, a.y+b.y, a.z+b.z};
}
static AprVetor3 apr_vetor3_subtrair(AprVetor3 a, AprVetor3 b) {
    return (AprVetor3){a.x-b.x, a.y-b.y, a.z-b.z};
}
static AprVetor3 apr_vetor3_escalar(AprVetor3 a, double f) {
    return (AprVetor3){a.x*f, a.y*f, a.z*f};
}
static double apr_vetor3_produto_escalar(AprVetor3 a, AprVetor3 b) {
    return a.x*b.x + a.y*b.y + a.z*b.z;
}
static AprVetor3 apr_vetor3_produto_vetorial(AprVetor3 a,
                                             AprVetor3 b) {
    AprV3 r = apr_v3_cruz(apr_v3_vetor(a), apr_v3_vetor(b));
    return (AprVetor3){r.x, r.y, r.z};
}
static double apr_vetor3_comprimento(AprVetor3 a) {
    return apr_v3_norma(apr_v3_vetor(a));
}
static AprVetor3 apr_vetor3_normalizar(AprVetor3 a) {
    AprV3 r = apr_v3_normaliza(apr_v3_vetor(a));
    return (AprVetor3){r.x, r.y, r.z};
}
static AprVetor3 apr_vetor3_refletir(AprVetor3 a, AprVetor3 normal) {
    AprV3 n = apr_v3_normaliza(apr_v3_vetor(normal));
    AprV3 v = apr_v3_vetor(a);
    AprV3 r = apr_v3_sub(v, apr_v3_esc(n, 2.0*apr_v3_dot(v, n)));
    return (AprVetor3){r.x, r.y, r.z};
}
static AprPonto3 apr_ponto3_de(double x, double y, double z) {
    return (AprPonto3){x, y, z};
}
static AprVetor3 apr_vetor3_de(double x, double y, double z) {
    return (AprVetor3){x, y, z};
}
static AprForma3 apr_forma3_cria(int64_t tipo, AprPonto3 a,
                                 AprPonto3 b, AprPonto3 c,
                                 AprVetor3 v, double raio,
                                 double altura,
                                 AprSuperficie superficie) {
    AprForma3 forma;
    memset(&forma, 0, sizeof(forma));
    forma.tipo = tipo; forma.a = a; forma.b = b; forma.c = c;
    forma.v = v; forma.raio = raio; forma.altura = altura;
    forma.superficie = superficie;
    return forma;
}
/* fatia 19: malha com normal suave, grupo e objeto
   transformável — dado explícito das imagens de Caio */
static void apr_forma3_envolvente(AprForma3 forma, AprV3 *centro,
                                  double *raio) {
    if (forma.tipo == 0) {
        *centro = apr_v3_ponto(forma.a);
        *raio = forma.raio > 0.0 ? forma.raio : 0.0;
    } else if (forma.tipo == 1) {
        AprV3 raios = apr_v3_vetor(forma.v);
        *centro = apr_v3_ponto(forma.a);
        *raio = fmax(raios.x, fmax(raios.y, raios.z));
    } else if (forma.tipo == 2) {
        *centro = apr_v3_ponto(forma.a);
        *raio = apr_v3_norma(apr_v3_vetor(forma.v));
    } else if (forma.tipo == 3) {
        *centro = apr_v3(0.0, 0.0, 0.0);
        *raio = INFINITY;
    } else if (forma.tipo == 4) {
        AprV3 eixo = apr_v3_normaliza(apr_v3_vetor(forma.v));
        *centro = apr_v3_soma(apr_v3_ponto(forma.a),
                              apr_v3_esc(eixo, forma.altura/2.0));
        *raio = sqrt(forma.raio*forma.raio +
                     (forma.altura/2.0)*(forma.altura/2.0));
    } else if (forma.tipo == 5) {
        AprV3 pontos[3] = {apr_v3_ponto(forma.a),
                           apr_v3_ponto(forma.b),
                           apr_v3_ponto(forma.c)};
        *centro = apr_v3((pontos[0].x+pontos[1].x+pontos[2].x)/3.0,
                         (pontos[0].y+pontos[1].y+pontos[2].y)/3.0,
                         (pontos[0].z+pontos[1].z+pontos[2].z)/3.0);
        *raio = 0.0;
        for (int i = 0; i < 3; i++) {
            double d = apr_v3_norma(
                apr_v3_sub(pontos[i], *centro));
            if (d > *raio) *raio = d;
        }
    } else if (forma.tipo == 6 || forma.tipo == 7) {
        *centro = apr_v3_ponto(forma.a);
        *raio = forma.raio;
    } else if (forma.qtd_filhos < 1) {
        *centro = apr_v3(0.0, 0.0, 0.0);
        *raio = 0.0;
    } else {
        AprV3 centro_filho; double raio_filho;
        apr_forma3_envolvente(forma.filhos[0], &centro_filho,
                              &raio_filho);
        if (!isfinite(raio_filho)) {
            *centro = apr_v3(0.0, 0.0, 0.0);
            *raio = INFINITY;
            return;
        }
        AprV3 escala = apr_v3_vetor(forma.escala);
        *centro = apr_v3_soma(apr_v3_ponto(forma.a), apr_gira3(
            apr_v3(centro_filho.x*escala.x,
                   centro_filho.y*escala.y,
                   centro_filho.z*escala.z),
            apr_v3_vetor(forma.rotacao)));
        *raio = raio_filho * fmax(fabs(escala.x),
                                  fmax(fabs(escala.y),
                                       fabs(escala.z)));
    }
}
static AprForma3 apr_forma3_malha(AprPonto3 *vertices,
                                  int64_t qtd_vertices,
                                  int64_t *indices,
                                  int64_t qtd_indices,
                                  AprSuperficie superficie) {
    AprForma3 forma;
    memset(&forma, 0, sizeof(forma));
    forma.tipo = 6;
    forma.superficie = superficie;
    if (qtd_vertices > 0) {
        double minimo[3] = {vertices[0].x, vertices[0].y,
                            vertices[0].z};
        double maximo[3] = {vertices[0].x, vertices[0].y,
                            vertices[0].z};
        for (int64_t i = 1; i < qtd_vertices; i++) {
            double p[3] = {vertices[i].x, vertices[i].y,
                           vertices[i].z};
            for (int e = 0; e < 3; e++) {
                if (p[e] < minimo[e]) minimo[e] = p[e];
                if (p[e] > maximo[e]) maximo[e] = p[e];
            }
        }
        forma.a = (AprPonto3){(minimo[0]+maximo[0])/2.0,
                              (minimo[1]+maximo[1])/2.0,
                              (minimo[2]+maximo[2])/2.0};
        double raio = 0.0;
        for (int64_t i = 0; i < qtd_vertices; i++) {
            double d = apr_v3_norma(apr_v3_sub(
                apr_v3_ponto(vertices[i]), apr_v3_ponto(forma.a)));
            if (d > raio) raio = d;
        }
        forma.raio = raio;
    }
    forma.vertices = vertices;
    forma.qtd_vertices = qtd_vertices;
    forma.indices = indices;
    forma.qtd_indices = qtd_indices;
    forma.normais = apr_aloca_versao(
        sizeof(AprVetor3) * (size_t)(qtd_vertices ? qtd_vertices : 1));
    for (int64_t i = 0; i < qtd_vertices; i++)
        forma.normais[i] = (AprVetor3){0.0, 0.0, 0.0};
    for (int64_t i = 0; i + 2 < qtd_indices; i += 3) {
        int64_t ia = indices[i], ib = indices[i+1],
                ic = indices[i+2];
        if (ia < 0 || ia >= qtd_vertices || ib < 0 ||
            ib >= qtd_vertices || ic < 0 || ic >= qtd_vertices)
            continue;
        AprV3 a = apr_v3_ponto(vertices[ia]);
        AprV3 normal = apr_v3_cruz(
            apr_v3_sub(apr_v3_ponto(vertices[ib]), a),
            apr_v3_sub(apr_v3_ponto(vertices[ic]), a));
        int64_t cantos[3] = {ia, ib, ic};
        for (int k = 0; k < 3; k++) {
            forma.normais[cantos[k]].x += normal.x;
            forma.normais[cantos[k]].y += normal.y;
            forma.normais[cantos[k]].z += normal.z;
        }
    }
    for (int64_t i = 0; i < qtd_vertices; i++) {
        AprV3 n = apr_v3_normaliza(
            apr_v3_vetor(forma.normais[i]));
        forma.normais[i] = (AprVetor3){n.x, n.y, n.z};
    }
    return forma;
}
static AprForma3 apr_forma3_grupo(AprForma3 *filhos,
                                  int64_t qtd_filhos) {
    AprForma3 forma;
    memset(&forma, 0, sizeof(forma));
    forma.tipo = 7;
    forma.filhos = filhos;
    forma.qtd_filhos = qtd_filhos;
    AprV3 centro = apr_v3(0.0, 0.0, 0.0);
    double raio = 0.0;
    for (int64_t i = 0; i < qtd_filhos; i++) {
        AprV3 centro_filho; double raio_filho;
        apr_forma3_envolvente(filhos[i], &centro_filho,
                              &raio_filho);
        if (!isfinite(raio_filho)) { raio = INFINITY; break; }
        double distancia = apr_v3_norma(
            apr_v3_sub(centro_filho, centro));
        if (distancia + raio_filho <= raio) continue;
        if (raio == 0.0) {
            centro = centro_filho; raio = raio_filho;
            continue;
        }
        double novo_raio = (distancia + raio + raio_filho) / 2.0;
        double parte = distancia > 0.0
            ? (novo_raio - raio) / distancia : 0.0;
        centro = apr_v3_soma(centro, apr_v3_esc(
            apr_v3_sub(centro_filho, centro), parte));
        raio = novo_raio;
    }
    forma.a = (AprPonto3){centro.x, centro.y, centro.z};
    forma.raio = raio;
    return forma;
}
static AprForma3 apr_forma3_transformada(AprForma3 objeto,
                                         AprPonto3 posicao,
                                         AprVetor3 rotacao,
                                         AprVetor3 escala) {
    AprForma3 forma;
    memset(&forma, 0, sizeof(forma));
    forma.tipo = 8;
    forma.a = posicao;
    forma.rotacao = rotacao;
    forma.escala = escala;
    forma.filhos = apr_aloca_versao(sizeof(AprForma3));
    forma.filhos[0] = objeto;
    forma.qtd_filhos = 1;
    return forma;
}
static AprLuz3 apr_luz3_cria(int64_t tipo, AprPonto3 posicao,
                             AprVetor3 direcao, AprCor cor,
                             double intensidade) {
    AprLuz3 luz;
    luz.tipo = tipo; luz.posicao = posicao; luz.direcao = direcao;
    luz.cor = cor;
    luz.intensidade = fmax(0.0, apr_flut_seguro(intensidade, 0.0));
    luz.raio = 0.0;
    return luz;
}
static AprLuz3 apr_luz3_area(AprPonto3 posicao, AprCor cor,
                             double intensidade, double raio) {
    AprLuz3 luz = apr_luz3_cria(3, posicao,
                                (AprVetor3){0.0, 0.0, 0.0}, cor,
                                intensidade);
    raio = apr_flut_seguro(raio, 0.0);
    luz.raio = raio > 0.0 ? raio : 0.0;
    return luz;
}
static AprCamera apr_camera_cria(AprPonto3 posicao, AprPonto3 olhar,
                                 AprVetor3 cima, double campo,
                                 double abertura, double foco) {
    AprCamera camera;
    camera.posicao = posicao; camera.olhar = olhar;
    camera.cima = cima; camera.campo = campo;
    abertura = apr_flut_seguro(abertura, 0.0);
    camera.abertura = abertura > 0.0 ? abertura : 0.0;
    foco = apr_flut_seguro(foco, 0.0);
    camera.foco = foco > 0.0 ? foco : 0.0;
    return camera;
}


static AprMontador apr_montador_preencher(AprMontador m, AprCor cor) {
    for (int64_t y = 0; y < m.imagem.altura; y++)
        for (int64_t x = 0; x < m.imagem.largura; x++)
            apr_pinta_pixel(m.imagem.dados, m.imagem.largura,
                            x, y, cor, 1.0);
    return m;
}
static AprMontador apr_montador_ponto(AprMontador m, int64_t x,
                                      int64_t y, AprCor cor) {
    if (x >= 0 && y >= 0 && x < m.imagem.largura &&
        y < m.imagem.altura)
        apr_pinta_pixel(m.imagem.dados, m.imagem.largura, x, y,
                        cor, 1.0);
    return m;
}
static AprMontador apr_montador_linha(AprMontador m, AprPonto de,
                                      AprPonto para,
                                      double espessura, AprCor cor) {
    if (!isfinite(de.x) || !isfinite(de.y) || !isfinite(para.x) ||
        !isfinite(para.y) || !isfinite(espessura) ||
        espessura <= 0.0)
        return m;
    double raio = espessura / 2.0;
    AprForma forma = {APR_FORMA_LINHA,
                      {de.x, de.y, para.x, para.y, espessura},
                      NULL, 0, 0, 0};
    apr_imagem_desenha_em(m.imagem,
        (de.x < para.x ? de.x : para.x) - raio,
        (de.y < para.y ? de.y : para.y) - raio,
        (de.x > para.x ? de.x : para.x) + raio,
        (de.y > para.y ? de.y : para.y) + raio, &forma, cor);
    return m;
}
static AprMontador apr_montador_retangulo(AprMontador m, double x,
                                          double y, double largura,
                                          double altura, AprCor cor) {
    if (!isfinite(x) || !isfinite(y) || !isfinite(largura) ||
        !isfinite(altura) || largura <= 0.0 || altura <= 0.0)
        return m;
    AprForma forma = {APR_FORMA_RETANGULO, {x, y, largura, altura},
                      NULL, 0, 0, 0};
    apr_imagem_desenha_em(m.imagem, x, y, x + largura,
                          y + altura, &forma, cor);
    return m;
}
static AprMontador apr_montador_retangulo_contorno(
        AprMontador m, double x, double y, double largura,
        double altura, double espessura, AprCor cor) {
    if (!isfinite(x) || !isfinite(y) || !isfinite(largura) ||
        !isfinite(altura) || !isfinite(espessura) ||
        largura <= 0.0 || altura <= 0.0 || espessura <= 0.0)
        return m;
    AprForma forma = {APR_FORMA_RETANGULO_CONTORNO,
                      {x, y, largura, altura, espessura},
                      NULL, 0, 0, 0};
    apr_imagem_desenha_em(m.imagem, x, y, x + largura,
                          y + altura, &forma, cor);
    return m;
}
static AprMontador apr_montador_circulo(AprMontador m, AprPonto centro,
                                        double raio, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio) || raio <= 0.0)
        return m;
    AprForma forma = {APR_FORMA_CIRCULO, {centro.x, centro.y, raio},
                      NULL, 0, 0, 0};
    apr_imagem_desenha_em(m.imagem, centro.x - raio,
                          centro.y - raio, centro.x + raio,
                          centro.y + raio, &forma, cor);
    return m;
}
static AprMontador apr_montador_circulo_contorno(
        AprMontador m, AprPonto centro, double raio,
        double espessura, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio) || !isfinite(espessura) || raio <= 0.0 ||
        espessura <= 0.0)
        return m;
    AprForma forma = {APR_FORMA_CIRCULO_CONTORNO,
                      {centro.x, centro.y, raio, espessura},
                      NULL, 0, 0, 0};
    apr_imagem_desenha_em(m.imagem, centro.x - raio,
                          centro.y - raio, centro.x + raio,
                          centro.y + raio, &forma, cor);
    return m;
}
static AprMontador apr_montador_elipse(AprMontador m, AprPonto centro,
                                       double raio_x, double raio_y,
                                       double rotacao, AprCor cor) {
    if (!isfinite(centro.x) || !isfinite(centro.y) ||
        !isfinite(raio_x) || !isfinite(raio_y) ||
        !isfinite(rotacao) || raio_x <= 0.0 || raio_y <= 0.0)
        return m;
    double alcance = hypot(raio_x, raio_y);
    AprForma forma = {APR_FORMA_ELIPSE,
                      {centro.x, centro.y, raio_x, raio_y},
                      NULL, 0, cos(rotacao), sin(rotacao)};
    apr_imagem_desenha_em(m.imagem, centro.x - alcance,
                          centro.y - alcance, centro.x + alcance,
                          centro.y + alcance, &forma, cor);
    return m;
}
static AprMontador apr_montador_poligono(AprMontador m,
                                         const AprPonto *pontos,
                                         int64_t quantidade,
                                         AprCor cor) {
    if (quantidade < 3) return m;
    double x0 = pontos[0].x, y0 = pontos[0].y;
    double x1 = x0, y1 = y0;
    for (int64_t i = 0; i < quantidade; i++) {
        if (!isfinite(pontos[i].x) || !isfinite(pontos[i].y))
            return m;
        if (pontos[i].x < x0) x0 = pontos[i].x;
        if (pontos[i].y < y0) y0 = pontos[i].y;
        if (pontos[i].x > x1) x1 = pontos[i].x;
        if (pontos[i].y > y1) y1 = pontos[i].y;
    }
    AprForma forma = {APR_FORMA_POLIGONO, {0}, pontos, quantidade,
                      0, 0};
    apr_imagem_desenha_em(m.imagem, x0, y0, x1, y1, &forma, cor);
    return m;
}

static AprMontador apr_montador_aplica(AprMontador m,
                                       AprImagem resultado) {
    int64_t quantidade = m.imagem.largura * m.imagem.altura * 4;
    if (quantidade)
        memcpy(m.imagem.dados, resultado.dados,
               (size_t)quantidade);
    apr_soltar_imagem(resultado);
    return m;
}
static AprMontador apr_montador_texto_vetorial(
        AprMontador m, AprTexto texto, double x, double y,
        double tamanho, double peso, double espacamento,
        AprCor cor) {
    return apr_montador_aplica(m, apr_imagem_texto_vetorial(
        m.imagem, texto, x, y, tamanho, peso, espacamento, cor));
}
static AprMontador apr_montador_texto_fonte(
        AprMontador m, AprFonte fonte, AprTexto texto, double x,
        double y, double tamanho, AprCor cor) {
    return apr_montador_aplica(m, apr_imagem_texto_fonte(
        m.imagem, fonte, texto, x, y, tamanho, cor));
}
static AprMontador apr_montador_gradiente_vertical(
        AprMontador m, AprCor cor_cima, AprCor cor_baixo) {
    return apr_montador_aplica(m, apr_imagem_gradiente_vertical(
        m.imagem, cor_cima, cor_baixo));
}
static AprMontador apr_montador_gradiente_retangulo(
        AprMontador m, double x, double y, double largura,
        double altura, AprCor cor_cima, AprCor cor_baixo) {
    return apr_montador_aplica(
        m, apr_imagem_gradiente_retangulo(
               m.imagem, x, y, largura, altura, cor_cima,
               cor_baixo));
}
static AprMontador apr_montador_retangulo_arredondado(
        AprMontador m, double x, double y, double largura,
        double altura, double raio, AprCor cor) {
    return apr_montador_aplica(
        m, apr_imagem_retangulo_arredondado(
               m.imagem, x, y, largura, altura, raio, cor));
}
static AprMontador apr_montador_cartao(
        AprMontador m, double x, double y, double largura,
        double altura, double raio, AprCor cor, AprCor sombra) {
    return apr_montador_aplica(m, apr_imagem_cartao(
        m.imagem, x, y, largura, altura, raio, cor, sombra));
}
static AprMontador apr_montador_transicionar(
        AprMontador m, AprImagem outra, double parte) {
    return apr_montador_aplica(
        m, apr_imagem_transicionar(m.imagem, outra, parte));
}

static AprOctetos apr_imagem_para_png(AprImagem imagem) {
    /* PNG 8 bits RGBA, filtro nenhum, zlib nível 6; imagem
       vazia devolve Octetos vazio. Byte pode diferir entre
       motores pela zlib; pixel decodificado é o mesmo. */
    if (imagem.largura == 0 || imagem.altura == 0)
        return apr_octetos_de_bytes(NULL, 0);
    int64_t passo = imagem.largura * 4;
    int64_t bruto_qtd = imagem.altura * (passo + 1);
    uint8_t *bruto = apr_aloca_versao((size_t)bruto_qtd);
    for (int64_t y = 0; y < imagem.altura; y++) {
        bruto[y * (passo + 1)] = 0;
        memcpy(bruto + y * (passo + 1) + 1,
               imagem.dados + y * passo, (size_t)passo);
    }
    AprOctetos idat_dados = apr_octetos_comprimir(
        (AprOctetos){bruto, bruto_qtd, NULL});
    apr_libera_versao(bruto);
    int64_t total = 8 + (12 + 13) + (12 + idat_dados.quantidade) +
                    12;
    uint8_t *saida = apr_aloca_versao((size_t)total);
    int64_t pos = 0;
    memcpy(saida, "\x89PNG\r\n\x1a\n", 8);
    pos = 8;
    uint8_t ihdr[13];
    ihdr[0] = (uint8_t)(imagem.largura >> 24);
    ihdr[1] = (uint8_t)(imagem.largura >> 16);
    ihdr[2] = (uint8_t)(imagem.largura >> 8);
    ihdr[3] = (uint8_t)imagem.largura;
    ihdr[4] = (uint8_t)(imagem.altura >> 24);
    ihdr[5] = (uint8_t)(imagem.altura >> 16);
    ihdr[6] = (uint8_t)(imagem.altura >> 8);
    ihdr[7] = (uint8_t)imagem.altura;
    ihdr[8] = 8; ihdr[9] = 6;
    ihdr[10] = ihdr[11] = ihdr[12] = 0;
    const struct { const char *tipo; const uint8_t *dados;
                   int64_t quantidade; } pedacos[3] = {
        {"IHDR", ihdr, 13},
        {"IDAT", idat_dados.dados, idat_dados.quantidade},
        {"IEND", NULL, 0}};
    for (int i = 0; i < 3; i++) {
        int64_t qtd = pedacos[i].quantidade;
        saida[pos++] = (uint8_t)(qtd >> 24);
        saida[pos++] = (uint8_t)(qtd >> 16);
        saida[pos++] = (uint8_t)(qtd >> 8);
        saida[pos++] = (uint8_t)qtd;
        int64_t inicio_crc = pos;
        memcpy(saida + pos, pedacos[i].tipo, 4);
        pos += 4;
        if (qtd) memcpy(saida + pos, pedacos[i].dados, (size_t)qtd);
        pos += qtd;
        uint32_t crc = apr_crc32_bytes(saida + inicio_crc,
                                       4 + qtd);
        saida[pos++] = (uint8_t)(crc >> 24);
        saida[pos++] = (uint8_t)(crc >> 16);
        saida[pos++] = (uint8_t)(crc >> 8);
        saida[pos++] = (uint8_t)crc;
    }
    apr_soltar_octetos(idat_dados);
    AprOctetos r = {saida, total, apr_contador_novo()};
    return r;
}

/* Aleatório nativo: SplitMix64 contratual, mesma semente =
   mesma sequência nos motores. Hospedeiro pode fixar a semente
   por APRUMO_SEMENTE_ALEATORIO para reproduzir; sem ela, a
   semente vem do sistema. */
typedef struct { uint64_t estado; int64_t *referencias; }
    AprAleatorioEstado;
typedef struct { AprAleatorioEstado *estado; } AprAleatorio;
static AprAleatorio apr_aleatorio_criar(void) {
    AprAleatorioEstado *estado =
        apr_aloca_versao(sizeof(AprAleatorioEstado));
    const char *semente_texto =
        getenv("APRUMO_SEMENTE_ALEATORIO");
    bool fixada = false;
    if (semente_texto && *semente_texto) {
        char *fim = NULL;
        long long valor = strtoll(semente_texto, &fim, 10);
        if (fim && *fim == 0) {
            estado->estado = (uint64_t)(int64_t)valor;
            fixada = true;
        }
    }
    if (!fixada) {
        uint64_t semente = 0;
        FILE *urandom = fopen("/dev/urandom", "rb");
        if (urandom) {
            if (fread(&semente, 1, sizeof semente, urandom) !=
                sizeof semente)
                semente = 0;
            fclose(urandom);
        }
        if (!semente)
            semente = (uint64_t)time(NULL) * 1000003ULL ^
                      (uint64_t)getpid();
        estado->estado = semente;
    }
    estado->referencias = apr_contador_novo();
    return (AprAleatorio){estado};
}
static AprAleatorio apr_reter_aleatorio(AprAleatorio v) {
    if (v.estado && v.estado->referencias)
        (*v.estado->referencias)++;
    return v;
}
static void apr_soltar_aleatorio(AprAleatorio v) {
    if (!v.estado || !v.estado->referencias) return;
    if (--(*v.estado->referencias) > 0) return;
    apr_libera_versao(v.estado->referencias);
    apr_libera_versao(v.estado);
}
static uint64_t apr_aleatorio_proximo(AprAleatorio v) {
    v.estado->estado += UINT64_C(0x9E3779B97F4A7C15);
    return apr_mistura64(v.estado->estado);
}
static AprResultadoInteiroConta apr_aleatorio_inteiro_entre(
        AprAleatorio v, int64_t minimo, int64_t maximo) {
    AprResultadoInteiroConta r = {1, 0};
    if (minimo > maximo) return r;
    __uint128_t faixa128 = (__uint128_t)((__int128)maximo -
                                         minimo + 1);
    uint64_t faixa = (uint64_t)faixa128;
    /* faixa 2^64 (minimo..maximo inteiros): todo sorteio vale */
    /* faixa potência de dois: resto zero, limite é 2^64 e
       nenhum sorteio é descartado */
    __uint128_t limite = faixa == 0 ? 0 :
        (((__uint128_t)1 << 64) -
         (((__uint128_t)1 << 64) % faixa));
    uint64_t sorteio;
    do {
        sorteio = apr_aleatorio_proximo(v);
    } while (faixa != 0 && limite != ((__uint128_t)1 << 64) &&
             sorteio >= (uint64_t)limite);
    uint64_t deslocamento = faixa == 0 ? sorteio : sorteio % faixa;
    r.estado = 0;
    r.valor = (int64_t)((uint64_t)minimo + deslocamento);
    return r;
}
static double apr_aleatorio_flutuante(AprAleatorio v) {
    return (double)(apr_aleatorio_proximo(v) >> 11) *
           (1.0 / 9007199254740992.0);
}

/* Arquivo nativo restrito: raiz é a pasta atual do executável
   (hospedeiro); restrita_a estreita e nunca alarga. Caminho
   absoluto, .. que escapa e elo simbólico para fora são
   ForaDoAlcance, com conferência real do ancestral existente. */
typedef struct { char *raiz; int64_t *referencias; } AprArquivos;
typedef struct {
    int estado; /* 0 certo, 1 NãoEncontrado, 2 SemPermissão,
                   3 ForaDoAlcance, 4 NãoÉTexto,
                   5 FalhaDoSistema */
    AprTexto texto;
    AprOctetos octetos;
    AprListaTexto lista;
    bool existe;
} AprResultadoArquivo;
static char *apr_copia_texto_c(const char *s) {
    size_t n = strlen(s);
    char *copia = apr_aloca_versao(n + 1);
    memcpy(copia, s, n + 1);
    return copia;
}
static AprArquivos apr_arquivos_criar(void) {
    AprArquivos a = {apr_copia_texto_c("."),
                     apr_contador_novo()};
    return a;
}
static AprArquivos apr_reter_arquivos(AprArquivos v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_arquivos(AprArquivos v) {
    if (!v.referencias) return;
    if (--(*v.referencias) > 0) return;
    apr_libera_versao(v.raiz);
    apr_libera_versao(v.referencias);
}
static char *apr_normaliza_relativo(const char *caminho) {
    /* devolve caminho normalizado sem .. ou NULL se escapa;
       "" é a própria raiz */
    if (caminho[0] == '/') return NULL;
    size_t capacidade = strlen(caminho) + 2;
    char **partes = apr_aloca_versao(sizeof(char *) *
                                     (capacidade / 2 + 2));
    int64_t qtd = 0;
    const char *p = caminho;
    while (*p) {
        while (*p == '/') p++;
        if (!*p) break;
        const char *inicio = p;
        while (*p && *p != '/') p++;
        size_t n = (size_t)(p - inicio);
        if (n == 1 && inicio[0] == '.') continue;
        if (n == 2 && inicio[0] == '.' && inicio[1] == '.') {
            if (qtd == 0) {
                for (int64_t i = 0; i < qtd; i++)
                    apr_libera_versao(partes[i]);
                apr_libera_versao(partes);
                return NULL;
            }
            apr_libera_versao(partes[--qtd]);
            continue;
        }
        char *parte = apr_aloca_versao(n + 1);
        memcpy(parte, inicio, n);
        parte[n] = 0;
        partes[qtd++] = parte;
    }
    size_t total = 1;
    for (int64_t i = 0; i < qtd; i++)
        total += strlen(partes[i]) + 1;
    char *saida = apr_aloca_versao(total);
    saida[0] = 0;
    for (int64_t i = 0; i < qtd; i++) {
        if (i) strcat(saida, "/");
        strcat(saida, partes[i]);
        apr_libera_versao(partes[i]);
    }
    apr_libera_versao(partes);
    return saida;
}
static char *apr_junta_caminho(const char *raiz,
                               const char *relativo) {
    if (!relativo[0]) return apr_copia_texto_c(raiz);
    size_t n = strlen(raiz) + 1 + strlen(relativo) + 1;
    char *saida = apr_aloca_versao(n);
    snprintf(saida, n, "%s/%s", raiz, relativo);
    return saida;
}
static char *apr_resolve_ancestral(const char *caminho) {
    /* realpath do ancestral existente + resto, para elo
       simbólico não escapar da raiz */
    char *atual = apr_copia_texto_c(caminho);
    char *resto = apr_copia_texto_c("");
    for (;;) {
        struct stat info;
        if (lstat(atual, &info) == 0) break;
        char *barra = strrchr(atual, '/');
        if (!barra) break;
        const char *nome = barra + 1;
        size_t n = strlen(nome) + 1 + strlen(resto) + 1;
        char *novo_resto = apr_aloca_versao(n);
        if (resto[0])
            snprintf(novo_resto, n, "%s/%s", nome, resto);
        else
            snprintf(novo_resto, n, "%s", nome);
        apr_libera_versao(resto);
        resto = novo_resto;
        if (barra == atual) {
            atual[1] = 0;
            break;
        }
        *barra = 0;
    }
    char *real = realpath(atual, NULL);
    if (!real) real = apr_copia_texto_c(atual);
    char *saida = resto[0] ? apr_junta_caminho(real, resto)
                           : apr_copia_texto_c(real);
    if (real != atual) free(real);
    apr_libera_versao(atual);
    apr_libera_versao(resto);
    return saida;
}
static char *apr_caminho_seguro(AprArquivos arquivos,
                                AprTexto caminho) {
    if (!arquivos.raiz) return NULL;
    AprTexto plano = apr_texto_plano(caminho);
    char *texto = apr_aloca_versao((size_t)plano.tamanho + 1);
    memcpy(texto, plano.dados, (size_t)plano.tamanho);
    texto[plano.tamanho] = 0;
    char *relativo = apr_normaliza_relativo(texto);
    apr_libera_versao(texto);
    if (!relativo) return NULL;
    char *alvo = apr_junta_caminho(arquivos.raiz, relativo);
    apr_libera_versao(relativo);
    char *raiz_resolvida = apr_resolve_ancestral(arquivos.raiz);
    char *alvo_resolvido = apr_resolve_ancestral(alvo);
    size_t n = strlen(raiz_resolvida);
    bool dentro = strcmp(alvo_resolvido, raiz_resolvida) == 0 ||
        (strncmp(alvo_resolvido, raiz_resolvida, n) == 0 &&
         alvo_resolvido[n] == '/');
    apr_libera_versao(raiz_resolvida);
    apr_libera_versao(alvo_resolvido);
    if (!dentro) {
        apr_libera_versao(alvo);
        return NULL;
    }
    return alvo;
}
static AprArquivos apr_arquivos_restrita_a(AprArquivos arquivos,
                                           AprTexto pasta) {
    AprArquivos nova = {NULL, apr_contador_novo()};
    if (!arquivos.raiz) return nova;
    AprTexto plano = apr_texto_plano(pasta);
    char *texto = apr_aloca_versao((size_t)plano.tamanho + 1);
    memcpy(texto, plano.dados, (size_t)plano.tamanho);
    texto[plano.tamanho] = 0;
    char *relativo = apr_normaliza_relativo(texto);
    apr_libera_versao(texto);
    if (!relativo) return nova;
    nova.raiz = apr_junta_caminho(arquivos.raiz, relativo);
    apr_libera_versao(relativo);
    return nova;
}
static int apr_estado_errno(int erro) {
    if (erro == ENOENT || erro == ENOTDIR) return 1;
    if (erro == EACCES || erro == EPERM) return 2;
    return 5;
}
static AprResultadoArquivo apr_arquivo_resultado(int estado) {
    AprResultadoArquivo r;
    memset(&r, 0, sizeof r);
    r.estado = estado;
    return r;
}
static AprResultadoArquivo apr_arquivos_ler_octetos(
        AprArquivos arquivos, AprTexto caminho, bool como_texto) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    if (!alvo) return apr_arquivo_resultado(3);
    struct stat info;
    if (stat(alvo, &info) != 0) {
        int estado = apr_estado_errno(errno);
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(estado);
    }
    if (S_ISDIR(info.st_mode)) {
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(5);
    }
    FILE *arquivo = fopen(alvo, "rb");
    if (!arquivo) {
        int estado = apr_estado_errno(errno);
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(estado);
    }
    int64_t capacidade = info.st_size > 0 ? info.st_size : 1024;
    uint8_t *dados = apr_aloca_versao((size_t)capacidade);
    int64_t total = 0;
    for (;;) {
        if (total == capacidade) {
            capacidade *= 2;
            uint8_t *novo = realloc(dados, (size_t)capacidade);
            if (!novo) {
                fclose(arquivo);
                apr_libera_versao(dados);
                apr_libera_versao(alvo);
                return apr_arquivo_resultado(5);
            }
            dados = novo;
        }
        size_t lidos = fread(dados + total, 1,
                             (size_t)(capacidade - total),
                             arquivo);
        total += (int64_t)lidos;
        if (lidos == 0) break;
    }
    bool erro_leitura = ferror(arquivo) != 0;
    fclose(arquivo);
    apr_libera_versao(alvo);
    if (erro_leitura) {
        apr_libera_versao(dados);
        return apr_arquivo_resultado(5);
    }
    AprResultadoArquivo r = apr_arquivo_resultado(0);
    if (como_texto) {
        if (!apr_utf8_valido_bytes((const char *)dados, total)) {
            apr_libera_versao(dados);
            return apr_arquivo_resultado(4);
        }
        r.texto = apr_texto_copia_bytes((const char *)dados, total);
        apr_libera_versao(dados);
    } else {
        r.octetos.dados = dados;
        r.octetos.quantidade = total;
        r.octetos.referencias = apr_contador_novo();
    }
    return r;
}
static AprResultadoArquivo apr_arquivos_existe(
        AprArquivos arquivos, AprTexto caminho) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    AprResultadoArquivo r = apr_arquivo_resultado(0);
    if (!alvo) {
        r.existe = false;
        return r;
    }
    struct stat info;
    r.existe = stat(alvo, &info) == 0;
    apr_libera_versao(alvo);
    return r;
}
static int apr_compara_texto_c(const void *a, const void *b) {
    return strcmp(*(char *const *)a, *(char *const *)b);
}
static AprResultadoArquivo apr_arquivos_listar(
        AprArquivos arquivos, AprTexto caminho) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    if (!alvo) return apr_arquivo_resultado(3);
    DIR *pasta = opendir(alvo);
    if (!pasta) {
        int estado = apr_estado_errno(errno);
        /* listar arquivo (não pasta) é FalhaDoSistema, como
           no interpretador */
        if (estado == 1) {
            struct stat info;
            if (stat(alvo, &info) == 0) estado = 5;
        }
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(estado);
    }
    apr_libera_versao(alvo);
    int64_t qtd = 0, capacidade = 16;
    char **nomes = apr_aloca_versao(sizeof(char *) *
                                    (size_t)capacidade);
    struct dirent *entrada;
    while ((entrada = readdir(pasta)) != NULL) {
        if (strcmp(entrada->d_name, ".") == 0 ||
            strcmp(entrada->d_name, "..") == 0)
            continue;
        if (!apr_utf8_valido_bytes(
                entrada->d_name,
                (int64_t)strlen(entrada->d_name)))
            continue;
        if (qtd == capacidade) {
            capacidade *= 2;
            nomes = realloc(nomes, sizeof(char *) *
                                   (size_t)capacidade);
        }
        nomes[qtd++] = apr_copia_texto_c(entrada->d_name);
    }
    closedir(pasta);
    qsort(nomes, (size_t)qtd, sizeof(char *), apr_compara_texto_c);
    AprTexto *itens = apr_aloca_versao(sizeof(AprTexto) *
                                       (size_t)(qtd ? qtd : 1));
    for (int64_t i = 0; i < qtd; i++) {
        itens[i] = apr_texto_copia_bytes(
            nomes[i], (int64_t)strlen(nomes[i]));
        apr_libera_versao(nomes[i]);
    }
    apr_libera_versao(nomes);
    AprResultadoArquivo r = apr_arquivo_resultado(0);
    r.lista = apr_arb_Lista_Texto_de_array_adotado(itens, qtd, qtd);
    return r;
}
static AprResultadoArquivo apr_arquivos_escrever(
        AprArquivos arquivos, AprTexto caminho,
        const uint8_t *dados, int64_t quantidade) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    if (!alvo) return apr_arquivo_resultado(3);
    struct stat info;
    if (stat(alvo, &info) == 0 && S_ISDIR(info.st_mode)) {
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(5);
    }
    FILE *arquivo = fopen(alvo, "wb");
    if (!arquivo) {
        int estado = apr_estado_errno(errno);
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(estado);
    }
    bool certo = quantidade == 0 ||
        fwrite(dados, 1, (size_t)quantidade, arquivo) ==
            (size_t)quantidade;
    if (fclose(arquivo) != 0) certo = false;
    apr_libera_versao(alvo);
    return apr_arquivo_resultado(certo ? 0 : 5);
}
static AprResultadoArquivo apr_arquivos_escrever_texto(
        AprArquivos arquivos, AprTexto caminho,
        AprTexto conteudo) {
    AprTexto plano = apr_texto_plano(conteudo);
    return apr_arquivos_escrever(
        arquivos, caminho, (const uint8_t *)plano.dados,
        plano.tamanho);
}
static AprResultadoArquivo apr_arquivos_escrever_octetos(
        AprArquivos arquivos, AprTexto caminho,
        AprOctetos conteudo) {
    return apr_arquivos_escrever(arquivos, caminho,
                                 conteudo.dados,
                                 conteudo.quantidade);
}
static AprResultadoArquivo apr_arquivos_apagar(
        AprArquivos arquivos, AprTexto caminho) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    if (!alvo) return apr_arquivo_resultado(3);
    struct stat info;
    if (stat(alvo, &info) != 0) {
        int estado = apr_estado_errno(errno);
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(estado);
    }
    if (S_ISDIR(info.st_mode)) {
        apr_libera_versao(alvo);
        return apr_arquivo_resultado(5);
    }
    int resultado = remove(alvo);
    int estado = resultado == 0 ? 0 : apr_estado_errno(errno);
    apr_libera_versao(alvo);
    return apr_arquivo_resultado(estado);
}
static AprResultadoArquivo apr_arquivos_criar_pasta(
        AprArquivos arquivos, AprTexto caminho) {
    char *alvo = apr_caminho_seguro(arquivos, caminho);
    if (!alvo) return apr_arquivo_resultado(3);
    /* cria a pasta e as mães; já existir como pasta é certo */
    char *trabalho = apr_copia_texto_c(alvo);
    int estado = 0;
    for (char *p = trabalho + 1; ; p++) {
        if (*p == '/' || *p == 0) {
            char guardado = *p;
            *p = 0;
            if (mkdir(trabalho, 0777) != 0 && errno != EEXIST) {
                estado = apr_estado_errno(errno);
                *p = guardado;
                break;
            }
            *p = guardado;
            if (!guardado) break;
        }
    }
    apr_libera_versao(trabalho);
    if (estado == 0) {
        struct stat info;
        if (stat(alvo, &info) != 0 || !S_ISDIR(info.st_mode))
            estado = 5;
    }
    apr_libera_versao(alvo);
    return apr_arquivo_resultado(estado);
}
static AprResultadoArquivo apr_arquivos_mudar_nome(
        AprArquivos arquivos, AprTexto origem, AprTexto destino) {
    char *alvo_origem = apr_caminho_seguro(arquivos, origem);
    if (!alvo_origem) return apr_arquivo_resultado(3);
    char *alvo_destino = apr_caminho_seguro(arquivos, destino);
    if (!alvo_destino) {
        apr_libera_versao(alvo_origem);
        /* estado 6: destino fora do alcance (erro nomeia o
           destino, quem gera sabe) */
        return apr_arquivo_resultado(6);
    }
    int resultado = rename(alvo_origem, alvo_destino);
    int estado = resultado == 0 ? 0 : apr_estado_errno(errno);
    apr_libera_versao(alvo_origem);
    apr_libera_versao(alvo_destino);
    return apr_arquivo_resultado(estado);
}


/* A intérprete (fatia 17): ponte para biblioteca estrangeira.
   Não traduz palavra, traz sentido — assinatura declarada em
   português, argumento que não traduz não chama, nulo volta
   nulo para a intérprete em Aprumo virar Nenhum, mutação mora
   em célula/memória e a leitura devolve versão nova, recurso
   só entra pela capacidade Estrangeiras. Bilhete: fechar sobe
   a geração da biblioteca; função/ponteiro velhos são
   recusados sem tocar a biblioteca fechada. Chamada dinâmica
   via libffi do sistema (dlopen/dlsym); declaração mínima da
   ABI da libffi aqui porque o cabeçalho pode não estar
   instalado — tipos e cif são os da libffi 3.x em x86_64. */
typedef struct AprFfiTipo { size_t tamanho; unsigned short alinhamento;
    unsigned short tipo; struct AprFfiTipo **elementos; } AprFfiTipo;
typedef struct { unsigned abi; unsigned qtd; AprFfiTipo **params;
    AprFfiTipo *retorno; unsigned bytes; unsigned bandeiras; }
    AprFfiCif;
extern AprFfiTipo ffi_type_void, ffi_type_sint64, ffi_type_sint32,
    ffi_type_double, ffi_type_pointer;
extern int ffi_prep_cif(AprFfiCif *, unsigned, unsigned,
                        AprFfiTipo *, AprFfiTipo **);
extern void ffi_call(AprFfiCif *, void (*)(void), void *, void **);
#define APR_FFI_ABI_PADRAO 2 /* FFI_UNIX64 */

typedef struct { char *nome; void *handle; uint64_t geracao;
    bool aberta; bool falsa; int64_t *referencias; }
    AprBibliotecaEstrangeiraEstado;
typedef struct { AprBibliotecaEstrangeiraEstado *estado; }
    AprBibliotecaEstrangeira;
typedef struct { AprBibliotecaEstrangeiraEstado *biblioteca;
    uint64_t geracao; void *endereco; char *nome; char *assinatura;
    int retorno; int params[8]; int qtd_params; }
    AprFuncaoEstrangeira;
/* tipo do valor: 0 unidade, 1 inteiro, 2 flutuante, 3 texto,
   4 octetos, 5 ponteiro, 6 nulo, 7 célula, 8 memória */
typedef struct { int tipo; int64_t inteiro; double flutuante;
    AprTexto texto; AprOctetos octetos; void *ponteiro;
    void *buffer; int64_t buffer_qtd;
    AprBibliotecaEstrangeiraEstado *biblioteca; uint64_t geracao; }
    AprValorEstrangeiro;
typedef struct { AprTexto *permitidas; int64_t qtd; bool restrita;
    int64_t *referencias; } AprEstrangeiras;
/* estado: 0 certo, 1 BibliotecaNãoEncontrada,
   2 SímboloNãoEncontrado, 3 AssinaturaInválida,
   4 ArgumentoInválido, 5 BilheteVencido, 6 ForaDoAlcance,
   7 FalhaEstrangeira */
typedef struct { int estado; AprTexto detalhe;
    AprBibliotecaEstrangeira biblioteca;
    AprFuncaoEstrangeira funcao; AprValorEstrangeiro valor;
    int64_t inteiro; double flutuante; AprTexto texto;
    AprOctetos octetos; } AprResultadoEstrangeiro;
typedef struct { bool algum; double valor; } AprOpcionalFlutuante;
typedef struct { bool algum; AprTexto valor; } AprOpcionalTextoEst;
typedef struct { bool algum; AprOctetos valor; } AprOpcionalOctetos;

static AprResultadoEstrangeiro apr_est_erro(int estado,
                                            const char *detalhe) {
    AprResultadoEstrangeiro r;
    memset(&r, 0, sizeof r);
    r.estado = estado;
    r.detalhe = apr_texto_copia_bytes(detalhe,
                                      (int64_t)strlen(detalhe));
    return r;
}
static AprResultadoEstrangeiro apr_est_certo(void) {
    AprResultadoEstrangeiro r;
    memset(&r, 0, sizeof r);
    return r;
}
static char *apr_est_copia_aprtexto(AprTexto texto) {
    AprTexto plano = apr_texto_plano(texto);
    char *copia = apr_aloca_versao((size_t)plano.tamanho + 1);
    memcpy(copia, plano.dados, (size_t)plano.tamanho);
    copia[plano.tamanho] = 0;
    return copia;
}
static AprEstrangeiras apr_estrangeiras_criar(void) {
    return (AprEstrangeiras){NULL, 0, false, apr_contador_novo()};
}
static AprEstrangeiras apr_reter_estrangeiras(AprEstrangeiras v) {
    if (v.referencias) (*v.referencias)++;
    return v;
}
static void apr_soltar_estrangeiras(AprEstrangeiras v) {
    if (!v.referencias || --(*v.referencias) > 0) return;
    if (v.permitidas) {
        for (int64_t i = 0; i < v.qtd; i++)
            apr_texto_soltar(v.permitidas[i]);
        apr_libera_versao(v.permitidas);
    }
    apr_libera_versao(v.referencias);
}
static AprEstrangeiras apr_estrangeiras_restritas_a(
        AprEstrangeiras cap, AprListaTexto nomes) {
    /* estreitar compõe interseção, nunca alarga */
    AprTexto *permitidas = apr_aloca_versao(
        sizeof(AprTexto) * (size_t)(nomes.quantidade ?
                                    nomes.quantidade : 1));
    int64_t qtd = 0;
    for (int64_t i = 0; i < nomes.quantidade; i++) {
        AprTexto nome = apr_arb_Lista_Texto_item_em(nomes, i);
        bool dentro = !cap.restrita;
        for (int64_t j = 0; !dentro && j < cap.qtd; j++)
            dentro = apr_texto_igual(cap.permitidas[j], nome);
        if (dentro) permitidas[qtd++] = apr_texto_reter(nome);
    }
    return (AprEstrangeiras){permitidas, qtd, true,
                             apr_contador_novo()};
}
static AprResultadoEstrangeiro apr_estrangeiras_abrir(
        AprEstrangeiras cap, AprTexto nome_apr) {
    char *nome = apr_est_copia_aprtexto(nome_apr);
    bool simples = nome[0] != 0 && !strstr(nome, "..");
    for (const char *p = nome; simples && *p; p++) {
        char c = *p;
        simples = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
            (c >= '0' && c <= '9') || c == '.' || c == '_' ||
            c == '+' || c == '-';
    }
    if (!simples) {
        AprResultadoEstrangeiro r = apr_est_erro(6, nome);
        apr_libera_versao(nome);
        return r;
    }
    if (cap.restrita) {
        bool dentro = false;
        for (int64_t i = 0; i < cap.qtd; i++) {
            char *permitida = apr_est_copia_aprtexto(cap.permitidas[i]);
            dentro = dentro || strcmp(permitida, nome) == 0;
            apr_libera_versao(permitida);
        }
        if (!dentro) {
            AprResultadoEstrangeiro r = apr_est_erro(6, nome);
            apr_libera_versao(nome);
            return r;
        }
    }
    char candidatos[4][512];
    snprintf(candidatos[0], 512, "%s", nome);
    snprintf(candidatos[1], 512, "lib%s", nome);
    snprintf(candidatos[2], 512, "lib%s.so", nome);
    snprintf(candidatos[3], 512, "lib%s.so.6", nome);
    void *handle = NULL;
    const char *ultimo = nome;
    for (int i = 0; i < 4 && !handle; i++) {
        handle = dlopen(candidatos[i], RTLD_NOW | RTLD_LOCAL);
        if (!handle) ultimo = dlerror();
    }
    if (!handle) {
        (void)ultimo; /* detalhe é o nome escrito, sem texto
                         do sistema: igual nos motores */
        AprResultadoEstrangeiro r = apr_est_erro(1, nome);
        apr_libera_versao(nome);
        return r;
    }
    AprBibliotecaEstrangeiraEstado *estado =
        apr_aloca_versao(sizeof *estado);
    estado->nome = nome;
    estado->handle = handle;
    estado->geracao = 1;
    estado->aberta = true;
    estado->falsa = false;
    estado->referencias = apr_contador_novo();
    AprResultadoEstrangeiro r = apr_est_certo();
    r.biblioteca = (AprBibliotecaEstrangeira){estado};
    return r;
}
static AprBibliotecaEstrangeira apr_reter_biblioteca_estrangeira(
        AprBibliotecaEstrangeira v) {
    if (v.estado && v.estado->referencias)
        (*v.estado->referencias)++;
    return v;
}
static void apr_soltar_biblioteca_estrangeira(
        AprBibliotecaEstrangeira v) {
    /* soltar a referência não fecha: fechar é gesto da
       intérprete (fechar()), que invalida o bilhete */
    if (!v.estado || !v.estado->referencias) return;
    if (--(*v.estado->referencias) > 0) return;
    apr_libera_versao(v.estado->referencias);
    apr_libera_versao(v.estado->nome);
    apr_libera_versao(v.estado);
}
static AprFuncaoEstrangeira apr_reter_funcao_estrangeira(
        AprFuncaoEstrangeira v) { return v; }
static void apr_soltar_funcao_estrangeira(AprFuncaoEstrangeira v) {
    (void)v;
}
static AprValorEstrangeiro apr_reter_valor_estrangeiro(
        AprValorEstrangeiro v) {
    if (v.tipo == 3) v.texto = apr_texto_reter(v.texto);
    if (v.tipo == 4) v.octetos = apr_reter_octetos(v.octetos);
    return v;
}
static void apr_soltar_valor_estrangeiro(AprValorEstrangeiro v) {
    if (v.tipo == 3) apr_texto_soltar(v.texto);
    if (v.tipo == 4) apr_soltar_octetos(v.octetos);
    /* célula/memória: buffer é da negociação, morre com o
       processo (arena); bilhete é quem protege a leitura */
}
static bool apr_biblioteca_igual(AprBibliotecaEstrangeira a,
                                 AprBibliotecaEstrangeira b) {
    return a.estado == b.estado;
}
static bool apr_funcao_estrangeira_igual(AprFuncaoEstrangeira a,
                                         AprFuncaoEstrangeira b) {
    return a.biblioteca == b.biblioteca && a.geracao == b.geracao &&
        a.endereco == b.endereco;
}
static bool apr_valor_estrangeiro_igual(AprValorEstrangeiro a,
                                        AprValorEstrangeiro b) {
    if (a.tipo != b.tipo || a.geracao != b.geracao) return false;
    switch (a.tipo) {
    case 1: return a.inteiro == b.inteiro;
    case 2: return a.flutuante == b.flutuante;
    case 3: return apr_texto_igual(a.texto, b.texto);
    case 4: return apr_octetos_igual(a.octetos, b.octetos);
    case 5: return a.ponteiro == b.ponteiro;
    case 7: case 8: return a.buffer == b.buffer;
    default: return true;
    }
}
static AprTexto apr_biblioteca_mostra(AprBibliotecaEstrangeira v) {
    char buf[512];
    snprintf(buf, sizeof buf, "BibliotecaEstrangeira { nome: %s }",
             v.estado ? v.estado->nome : "?");
    return apr_texto_copia_bytes(buf, (int64_t)strlen(buf));
}
static AprTexto apr_funcao_estrangeira_mostra(AprFuncaoEstrangeira v) {
    char buf[1024];
    snprintf(buf, sizeof buf,
             "FunçãoEstrangeira { nome: %s, assinatura: %s }",
             v.nome ? v.nome : "?", v.assinatura ? v.assinatura : "?");
    return apr_texto_copia_bytes(buf, (int64_t)strlen(buf));
}
static AprTexto apr_valor_estrangeiro_mostra(AprValorEstrangeiro v) {
    static const char *nomes[] = {"unidade", "inteiro", "flutuante",
        "texto", "octetos", "ponteiro", "nulo", "célula", "memória"};
    if (v.tipo == 6)
        return apr_texto_copia_bytes("ValorEstrangeiro.nulo()", 23);
    char buf[256];
    snprintf(buf, sizeof buf, "ValorEstrangeiro { tipo: %s }",
             nomes[v.tipo >= 0 && v.tipo <= 8 ? v.tipo : 0]);
    return apr_texto_copia_bytes(buf, (int64_t)strlen(buf));
}
static uint64_t apr_selo_biblioteca_estrangeira(
        AprBibliotecaEstrangeira v) {
    return apr_selo_mistura(APR_SELO_BASE,
        (uint64_t)(uintptr_t)v.estado);
}
static uint64_t apr_selo_funcao_estrangeira(AprFuncaoEstrangeira v) {
    return apr_selo_mistura(
        apr_selo_mistura(APR_SELO_BASE,
                         (uint64_t)(uintptr_t)v.endereco),
        v.geracao);
}
static uint64_t apr_selo_valor_estrangeiro(AprValorEstrangeiro v) {
    uint64_t base = (uint64_t)v.tipo;
    if (v.tipo == 1) base = apr_selo_inteiro(v.inteiro);
    if (v.tipo == 2) base = apr_selo_flutuante(v.flutuante);
    if (v.tipo == 3) base = apr_selo_texto(v.texto);
    if (v.tipo == 4) base = apr_selo_octetos(v.octetos);
    if (v.tipo == 5) base = (uint64_t)(uintptr_t)v.ponteiro;
    if (v.tipo == 7 || v.tipo == 8)
        base = (uint64_t)(uintptr_t)v.buffer;
    return apr_selo_mistura(base, v.geracao);
}
static AprTexto apr_biblioteca_nome(AprBibliotecaEstrangeira v) {
    const char *nome = v.estado ? v.estado->nome : "";
    return apr_texto_copia_bytes(nome, (int64_t)strlen(nome));
}
static bool apr_biblioteca_esta_aberta(AprBibliotecaEstrangeira v) {
    return v.estado && v.estado->aberta;
}
static int64_t apr_biblioteca_fechar(AprBibliotecaEstrangeira v) {
    if (v.estado && v.estado->aberta) {
        v.estado->aberta = false;
        v.estado->geracao++;
        /* sem dlclose: fechar invalida o bilhete; arrancar o
           código com referência viva seria o corte errado */
    }
    return 0;
}
/* tipo de assinatura: 0 unidade, 1 inteiro, 2 inteiro32,
   3 flutuante, 4 texto, 5 octetos, 6 ponteiro */
static int apr_est_tipo(const char *nome, int64_t tamanho) {
    static const char *nomes[] = {"unidade", "inteiro", "inteiro32",
        "flutuante", "texto", "octetos", "ponteiro"};
    for (int i = 0; i < 7; i++)
        if ((int64_t)strlen(nomes[i]) == tamanho &&
            memcmp(nome, nomes[i], (size_t)tamanho) == 0)
            return i;
    return -1;
}
static AprResultadoEstrangeiro apr_biblioteca_declarar(
        AprBibliotecaEstrangeira biblioteca, AprTexto nome_apr,
        AprTexto assinatura_apr) {
    if (!biblioteca.estado || !biblioteca.estado->aberta)
        return apr_est_erro(5, "biblioteca fechada");
    char *nome = apr_est_copia_aprtexto(nome_apr);
    char *assinatura = apr_est_copia_aprtexto(assinatura_apr);
    char *abre = strchr(assinatura, '(');
    char *fecha = strrchr(assinatura, ')');
    int retorno = -1, params[8], qtd = 0;
    bool valida = abre && fecha && fecha > abre &&
        fecha[1] == 0;
    if (valida) {
        retorno = apr_est_tipo(assinatura, abre - assinatura);
        valida = retorno >= 0 && retorno != 5;
    }
    if (valida && fecha > abre + 1) {
        const char *p = abre + 1;
        for (;;) {
            const char *virgula = strchr(p, ',');
            const char *fim = virgula ? virgula : fecha;
            while (p < fim && *p == ' ') p++;
            const char *fim_limpo = fim;
            while (fim_limpo > p && fim_limpo[-1] == ' ') fim_limpo--;
            int tipo = apr_est_tipo(p, fim_limpo - p);
            if (tipo <= 0 || qtd >= 8) { valida = false; break; }
            params[qtd++] = tipo;
            if (!virgula) break;
            p = virgula + 1;
        }
    }
    if (!valida) {
        char detalhe[1024];
        snprintf(detalhe, sizeof detalhe,
                 "%s: esperado retorno(parâmetros) com unidade/"
                 "inteiro/inteiro32/flutuante/texto/octetos/"
                 "ponteiro, até 8 parâmetros, sem retorno octetos",
                 assinatura);
        apr_libera_versao(nome);
        apr_libera_versao(assinatura);
        return apr_est_erro(3, detalhe);
    }
    dlerror();
    void *endereco = dlsym(biblioteca.estado->handle, nome);
    if (!endereco) {
        char detalhe[1024];
        snprintf(detalhe, sizeof detalhe, "%s.%s",
                 biblioteca.estado->nome, nome);
        apr_libera_versao(nome);
        apr_libera_versao(assinatura);
        return apr_est_erro(2, detalhe);
    }
    AprResultadoEstrangeiro r = apr_est_certo();
    r.funcao.biblioteca = biblioteca.estado;
    r.funcao.geracao = biblioteca.estado->geracao;
    r.funcao.endereco = endereco;
    r.funcao.nome = nome;
    r.funcao.assinatura = assinatura;
    r.funcao.retorno = retorno;
    r.funcao.qtd_params = qtd;
    memcpy(r.funcao.params, params, sizeof params);
    return r;
}
static AprTexto apr_funcao_nome(AprFuncaoEstrangeira v) {
    const char *nome = v.nome ? v.nome : "";
    return apr_texto_copia_bytes(nome, (int64_t)strlen(nome));
}
static AprTexto apr_funcao_assinatura(AprFuncaoEstrangeira v) {
    const char *a = v.assinatura ? v.assinatura : "";
    return apr_texto_copia_bytes(a, (int64_t)strlen(a));
}
static AprValorEstrangeiro apr_valor_de_inteiro(int64_t n) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 1; v.inteiro = n; return v;
}
static AprValorEstrangeiro apr_valor_de_flutuante(double n) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 2; v.flutuante = n; return v;
}
static AprValorEstrangeiro apr_valor_de_texto(AprTexto texto) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 3; v.texto = texto; return v;
}
static AprValorEstrangeiro apr_valor_de_octetos(AprOctetos octetos) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 4; v.octetos = octetos; return v;
}
static AprValorEstrangeiro apr_valor_nulo(void) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 6; return v;
}
static AprValorEstrangeiro apr_valor_unidade(void) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    return v;
}
static AprValorEstrangeiro apr_valor_celula(void) {
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 7; v.buffer = apr_aloca_versao(8);
    memset(v.buffer, 0, 8); v.buffer_qtd = 8; return v;
}
static AprValorEstrangeiro apr_valor_memoria(int64_t quantidade) {
    if (quantidade < 0) quantidade = 0;
    AprValorEstrangeiro v; memset(&v, 0, sizeof v);
    v.tipo = 8;
    v.buffer = apr_aloca_versao((size_t)(quantidade ? quantidade : 1));
    memset(v.buffer, 0, (size_t)(quantidade ? quantidade : 1));
    v.buffer_qtd = quantidade; return v;
}
static bool apr_valor_bilhete_vencido(AprValorEstrangeiro v) {
    return v.biblioteca &&
        (!v.biblioteca->aberta || v.geracao != v.biblioteca->geracao);
}
static void *apr_valor_endereco(AprValorEstrangeiro v, bool *tem) {
    *tem = true;
    if (v.tipo == 6) return NULL;
    if (v.tipo == 5) return v.ponteiro;
    if (v.tipo == 7 || v.tipo == 8) return v.buffer;
    *tem = false;
    return NULL;
}
static AprResultadoEstrangeiro apr_funcao_chamar(
        AprFuncaoEstrangeira funcao, AprValorEstrangeiro *argumentos,
        int64_t qtd_argumentos) {
    if (!funcao.biblioteca || !funcao.biblioteca->aberta ||
            funcao.geracao != funcao.biblioteca->geracao) {
        char detalhe[1024];
        snprintf(detalhe, sizeof detalhe, "%s.%s: biblioteca fechada",
                 funcao.biblioteca ? funcao.biblioteca->nome : "?",
                 funcao.nome ? funcao.nome : "?");
        return apr_est_erro(5, detalhe);
    }
    if (qtd_argumentos != funcao.qtd_params) {
        char detalhe[1024];
        snprintf(detalhe, sizeof detalhe,
                 "%s espera %d argumento(s) na assinatura %s, "
                 "recebeu %lld", funcao.nome, funcao.qtd_params,
                 funcao.assinatura, (long long)qtd_argumentos);
        return apr_est_erro(4, detalhe);
    }
    AprFfiTipo *tipos_ffi[8];
    void *valores[8];
    int64_t inteiros[8]; int32_t inteiros32[8];
    double flutuantes[8]; void *ponteiros[8];
    char *textos[8] = {0};
    for (int i = 0; i < funcao.qtd_params; i++) {
        AprValorEstrangeiro valor = argumentos[i];
        if (apr_valor_bilhete_vencido(valor))
            return apr_est_erro(5, "argumento com bilhete vencido");
        int tipo = funcao.params[i];
        char detalhe[1024];
        if (tipo == 1) {
            if (valor.tipo != 1) goto argumento_invalido;
            inteiros[i] = valor.inteiro;
            tipos_ffi[i] = &ffi_type_sint64;
            valores[i] = &inteiros[i];
        } else if (tipo == 2) {
            if (valor.tipo != 1 ||
                    valor.inteiro < INT32_MIN ||
                    valor.inteiro > INT32_MAX)
                goto argumento_invalido;
            inteiros32[i] = (int32_t)valor.inteiro;
            tipos_ffi[i] = &ffi_type_sint32;
            valores[i] = &inteiros32[i];
        } else if (tipo == 3) {
            if (valor.tipo != 2) goto argumento_invalido;
            flutuantes[i] = valor.flutuante;
            tipos_ffi[i] = &ffi_type_double;
            valores[i] = &flutuantes[i];
        } else if (tipo == 4) {
            if (valor.tipo == 6) {
                ponteiros[i] = NULL;
            } else if (valor.tipo == 3) {
                AprTexto plano = apr_texto_plano(valor.texto);
                if (memchr(plano.dados, 0, (size_t)plano.tamanho))
                    goto argumento_invalido;
                textos[i] = apr_est_copia_aprtexto(valor.texto);
                ponteiros[i] = textos[i];
            } else goto argumento_invalido;
            tipos_ffi[i] = &ffi_type_pointer;
            valores[i] = &ponteiros[i];
        } else if (tipo == 5) {
            if (valor.tipo == 6) ponteiros[i] = NULL;
            else if (valor.tipo == 4)
                ponteiros[i] = valor.octetos.dados;
            else if (valor.tipo == 7 || valor.tipo == 8)
                ponteiros[i] = valor.buffer;
            else goto argumento_invalido;
            tipos_ffi[i] = &ffi_type_pointer;
            valores[i] = &ponteiros[i];
        } else { /* ponteiro */
            bool tem = false;
            ponteiros[i] = apr_valor_endereco(valor, &tem);
            if (!tem) goto argumento_invalido;
            tipos_ffi[i] = &ffi_type_pointer;
            valores[i] = &ponteiros[i];
        }
        continue;
    argumento_invalido:
        snprintf(detalhe, sizeof detalhe,
                 "%s: argumento %d não traduz para a assinatura %s; "
                 "mutação estrangeira mora em célula/memória",
                 funcao.nome, i + 1, funcao.assinatura);
        for (int j = 0; j < 8; j++)
            if (textos[j]) apr_libera_versao(textos[j]);
        return apr_est_erro(4, detalhe);
    }
    AprFfiTipo *tipo_retorno = &ffi_type_void;
    if (funcao.retorno == 1) tipo_retorno = &ffi_type_sint64;
    if (funcao.retorno == 2) tipo_retorno = &ffi_type_sint32;
    if (funcao.retorno == 3) tipo_retorno = &ffi_type_double;
    if (funcao.retorno >= 4) tipo_retorno = &ffi_type_pointer;
    AprFfiCif cif;
    if (ffi_prep_cif(&cif, APR_FFI_ABI_PADRAO,
                     (unsigned)funcao.qtd_params, tipo_retorno,
                     tipos_ffi) != 0)
        return apr_est_erro(7, "libffi recusou a assinatura");
    union { int64_t i64; int32_t i32; double f; void *p; } retorno;
    memset(&retorno, 0, sizeof retorno);
    ffi_call(&cif, (void (*)(void))funcao.endereco,
             funcao.retorno == 0 ? NULL : &retorno, valores);
    for (int j = 0; j < 8; j++)
        if (textos[j]) apr_libera_versao(textos[j]);
    for (int i = 0; i < funcao.qtd_params; i++)
        if (argumentos[i].tipo == 7 || argumentos[i].tipo == 8) {
            /* a célula que negociou carrega o bilhete daqui:
               conteúdo depois do fechar é recusado */
            argumentos[i].biblioteca = funcao.biblioteca;
            argumentos[i].geracao = funcao.geracao;
        }
    AprResultadoEstrangeiro r = apr_est_certo();
    if (funcao.retorno == 0) {
        r.valor = apr_valor_unidade();
    } else if (funcao.retorno == 1) {
        r.valor = apr_valor_de_inteiro(retorno.i64);
    } else if (funcao.retorno == 2) {
        r.valor = apr_valor_de_inteiro(retorno.i32);
    } else if (funcao.retorno == 3) {
        r.valor = apr_valor_de_flutuante(retorno.f);
    } else if (funcao.retorno == 4) {
        if (!retorno.p) {
            char detalhe[1024];
            snprintf(detalhe, sizeof detalhe,
                     "%s.%s devolveu nulo onde a assinatura promete "
                     "texto; declare ponteiro e trate o nulo como "
                     "Nenhum na intérprete",
                     funcao.biblioteca->nome, funcao.nome);
            return apr_est_erro(7, detalhe);
        }
        const char *texto = retorno.p;
        if (!apr_utf8_valido(texto))
            return apr_est_erro(7, "texto estrangeiro não é UTF-8");
        r.valor = apr_valor_de_texto(
            apr_texto_copia_bytes(texto, (int64_t)strlen(texto)));
    } else {
        if (!retorno.p) {
            r.valor = apr_valor_nulo();
        } else {
            r.valor.tipo = 5;
            r.valor.ponteiro = retorno.p;
        }
        r.valor.biblioteca = funcao.biblioteca;
        r.valor.geracao = funcao.geracao;
    }
    return r;
}
static AprOpcionalInteiro apr_valor_como_inteiro(
        AprValorEstrangeiro v) {
    return (AprOpcionalInteiro){v.tipo == 1, v.inteiro};
}
static AprOpcionalFlutuante apr_valor_como_flutuante(
        AprValorEstrangeiro v) {
    return (AprOpcionalFlutuante){v.tipo == 2, v.flutuante};
}
static AprOpcionalTextoEst apr_valor_como_texto(
        AprValorEstrangeiro v) {
    if (v.tipo == 3)
        return (AprOpcionalTextoEst){true, apr_texto_reter(v.texto)};
    if (v.tipo == 5 && v.ponteiro &&
            !apr_valor_bilhete_vencido(v) &&
            apr_utf8_valido((const char *)v.ponteiro))
        return (AprOpcionalTextoEst){true, apr_texto_copia_bytes(
            v.ponteiro, (int64_t)strlen(v.ponteiro))};
    return (AprOpcionalTextoEst){false, {0}};
}
static AprOpcionalOctetos apr_valor_como_octetos(
        AprValorEstrangeiro v) {
    if (v.tipo == 4)
        return (AprOpcionalOctetos){true, apr_reter_octetos(v.octetos)};
    if (v.tipo == 7 || v.tipo == 8)
        return (AprOpcionalOctetos){true,
            apr_octetos_de_bytes(v.buffer, v.buffer_qtd)};
    return (AprOpcionalOctetos){false, {0}};
}
typedef struct { bool algum; AprValorEstrangeiro valor; }
    AprOpcionalValorEstrangeiro;
static AprOpcionalValorEstrangeiro apr_valor_como_ponteiro(
        AprValorEstrangeiro v) {
    /* nulo estrangeiro vira Nenhum de verdade: caso cobrado */
    if (v.tipo == 6 || apr_valor_bilhete_vencido(v))
        return (AprOpcionalValorEstrangeiro){false, {0}};
    if (v.tipo == 5 || v.tipo == 7 || v.tipo == 8)
        return (AprOpcionalValorEstrangeiro){true,
            apr_reter_valor_estrangeiro(v)};
    return (AprOpcionalValorEstrangeiro){false, {0}};
}
static bool apr_valor_e_nulo(AprValorEstrangeiro v) {
    return v.tipo == 6;
}
static bool apr_valor_e_ponteiro(AprValorEstrangeiro v) {
    return v.tipo == 5 || v.tipo == 7 || v.tipo == 8;
}
static int64_t apr_valor_selo(AprValorEstrangeiro v) {
    return (int64_t)apr_selo_valor_estrangeiro(v);
}
static AprResultadoEstrangeiro apr_valor_conteudo(
        AprValorEstrangeiro v) {
    if (apr_valor_bilhete_vencido(v))
        return apr_est_erro(5, "célula de biblioteca fechada");
    if (v.tipo != 7)
        return apr_est_erro(4, "conteúdo é de célula");
    void *guardado = NULL;
    memcpy(&guardado, v.buffer, sizeof guardado);
    AprResultadoEstrangeiro r = apr_est_certo();
    if (!guardado) r.valor = apr_valor_nulo();
    else { r.valor.tipo = 5; r.valor.ponteiro = guardado; }
    r.valor.biblioteca = v.biblioteca;
    r.valor.geracao = v.geracao;
    return r;
}
static AprResultadoEstrangeiro apr_valor_avancar(
        AprValorEstrangeiro v, int64_t deslocamento) {
    if (apr_valor_bilhete_vencido(v))
        return apr_est_erro(5, "ponteiro de biblioteca fechada");
    bool tem = false;
    void *endereco = apr_valor_endereco(v, &tem);
    if (!tem || !endereco)
        return apr_est_erro(4, "avançar sobre valor sem ponteiro vivo");
    AprResultadoEstrangeiro r = apr_est_certo();
    r.valor.tipo = 5;
    r.valor.ponteiro = (char *)endereco + deslocamento;
    r.valor.biblioteca = v.biblioteca;
    r.valor.geracao = v.geracao;
    return r;
}
static void *apr_valor_para_ler(AprValorEstrangeiro v,
                                int64_t deslocamento,
                                AprResultadoEstrangeiro *erro) {
    if (apr_valor_bilhete_vencido(v)) {
        *erro = apr_est_erro(5, "valor de biblioteca fechada");
        return NULL;
    }
    bool tem = false;
    void *endereco = apr_valor_endereco(v, &tem);
    if (!tem || !endereco) {
        *erro = apr_est_erro(4, "leitura sobre valor sem ponteiro vivo");
        return NULL;
    }
    return (char *)endereco + deslocamento;
}
static AprResultadoEstrangeiro apr_valor_ler_inteiro(
        AprValorEstrangeiro v, int64_t deslocamento, int64_t tamanho) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    if (tamanho != 1 && tamanho != 2 && tamanho != 4 && tamanho != 8)
        return apr_est_erro(4, "tamanho esperado 1, 2, 4 ou 8 octetos");
    uint64_t bruto = 0;
    memcpy(&bruto, p, (size_t)tamanho);
    if (tamanho < 8 && (bruto >> (tamanho * 8 - 1)) & 1)
        bruto |= ~0ULL << (tamanho * 8);
    AprResultadoEstrangeiro r = apr_est_certo();
    r.inteiro = (int64_t)bruto;
    return r;
}
static AprResultadoEstrangeiro apr_valor_ler_flutuante(
        AprValorEstrangeiro v, int64_t deslocamento) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    AprResultadoEstrangeiro r = apr_est_certo();
    memcpy(&r.flutuante, p, sizeof(double));
    return r;
}
static AprResultadoEstrangeiro apr_valor_ler_texto(
        AprValorEstrangeiro v, int64_t deslocamento) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    const char *texto = p;
    if (!apr_utf8_valido(texto))
        return apr_est_erro(7, "texto estrangeiro não é UTF-8");
    AprResultadoEstrangeiro r = apr_est_certo();
    r.texto = apr_texto_copia_bytes(texto, (int64_t)strlen(texto));
    return r;
}
static AprResultadoEstrangeiro apr_valor_ler_octetos(
        AprValorEstrangeiro v, int64_t deslocamento,
        int64_t quantidade) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    if (quantidade < 0)
        return apr_est_erro(4, "quantidade negativa");
    AprResultadoEstrangeiro r = apr_est_certo();
    r.octetos = apr_octetos_de_bytes(p, quantidade);
    return r;
}
static AprResultadoEstrangeiro apr_valor_escrever_inteiro(
        AprValorEstrangeiro v, int64_t deslocamento, int64_t tamanho,
        int64_t valor) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    if (tamanho != 1 && tamanho != 2 && tamanho != 4 && tamanho != 8)
        return apr_est_erro(4, "tamanho esperado 1, 2, 4 ou 8 octetos");
    uint64_t bruto = (uint64_t)valor;
    memcpy(p, &bruto, (size_t)tamanho);
    return apr_est_certo();
}
static AprResultadoEstrangeiro apr_valor_escrever_octetos(
        AprValorEstrangeiro v, int64_t deslocamento,
        AprOctetos octetos) {
    AprResultadoEstrangeiro erro;
    void *p = apr_valor_para_ler(v, deslocamento, &erro);
    if (!p) return erro;
    memcpy(p, octetos.dados, (size_t)octetos.quantidade);
    return apr_est_certo();
}


"""


_MODELO_AJUDANTES_LISTA = r"""
static uint64_t __PREFIXO___selo_galho(__GALHO__ *g) {
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)g->quantidade);
    for (int64_t i = 0; i < g->quantidade; i++)
        selo = apr_selo_mistura(selo, __SELO_ELEM__(g->itens[i]));
    return selo;
}
static __LISTA__ __PREFIXO___vazia(void) {
    return (__LISTA__){NULL, 0, 0, APR_SELO_BASE,
                       NULL, NULL, 0, {0, 0}, NULL, false};
}

static __GALHO__ *__PREFIXO___galho_reter(__GALHO__ *g) {
#if !APR_PERFIL_RAPIDO
    if (g && g->referencias) (*g->referencias)++;
#else
    (void)g;
#endif
    return g;
}
static void __PREFIXO___galho_soltar(void *p) {
    __GALHO__ *g = p;
    if (!g) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (g->referencias && --(*g->referencias) > 0) return;
    for (int64_t i = 0; i < g->quantidade; i++)
        __SOLTAR_ELEM__(g->itens[i]);
    if (g->setor) apr_setor_soltar(g->setor);
    else apr_libera_versao(g->itens);
    apr_libera_versao(g); /* contador mora no fim da alocação */
}
static __BLOCO__ *__PREFIXO___bloco_reter(__BLOCO__ *b) {
#if !APR_PERFIL_RAPIDO
    if (b && b->referencias) (*b->referencias)++;
#else
    (void)b;
#endif
    return b;
}
static void __PREFIXO___bloco_soltar(__BLOCO__ *b) {
    if (!b) return;
#if APR_PERFIL_RAPIDO
    return;
#endif
    if (b->referencias && --(*b->referencias) > 0) return;
    for (int64_t i = 0; i < b->qtd; i++)
        __PREFIXO___galho_soltar(b->galhos[i]);
    apr_libera_versao(b);
}
static __BLOCO__ *__PREFIXO___bloco_novo(void) {
    __BLOCO__ *b = apr_aloca_versao(sizeof(__BLOCO__) +
                                    sizeof(int64_t));
    b->referencias = apr_contador_em_fim(b, sizeof(__BLOCO__));
    b->qtd = 0;
    return b;
}
static inline __GALHO__ *__PREFIXO___galho_em(__LISTA__ lista,
                                              int64_t i) {
    return lista.galhos[i >> 4]->galhos[i & 15];
}
/* Índice filho (pai+diferença): copia só o índice de blocos e
   retém os blocos; galho herdado não soma contagem. */
static __BLOCO__ **__PREFIXO___copiar_indice(__LISTA__ lista,
                                             int64_t blocos_qtd) {
    __BLOCO__ **blocos = apr_aloca_versao(
        sizeof(__BLOCO__ *) * (size_t)(blocos_qtd ? blocos_qtd : 1));
    int64_t herdados = APR_BLOCOS_QTD(lista.galhos_qtd);
    for (int64_t i = herdados; i < blocos_qtd; i++) blocos[i] = NULL;
    for (int64_t i = 0; i < herdados && i < blocos_qtd; i++)
        blocos[i] = __PREFIXO___bloco_reter(lista.galhos[i]);
    return blocos;
}
static __BLOCO__ *__PREFIXO___bloco_copia(__BLOCO__ *velho,
                                          int64_t exceto) {
    __BLOCO__ *bloco = __PREFIXO___bloco_novo();
    bloco->qtd = velho->qtd;
    for (int64_t i = 0; i < velho->qtd; i++) {
        bloco->galhos[i] = velho->galhos[i];
        if (i != exceto) __PREFIXO___galho_reter(bloco->galhos[i]);
    }
    return bloco;
}
static __LISTA__ __PREFIXO___reter(__LISTA__ lista) {
#if !APR_PERFIL_RAPIDO
    if (lista.referencias) (*lista.referencias)++;
#endif
    return lista;
}
static void __PREFIXO___soltar(__LISTA__ lista) {
#if APR_PERFIL_RAPIDO
    (void)lista; return;
#endif
    if (!lista.referencias) return;
    if (--(*lista.referencias) > 0) return;
    if (lista.galhos_qtd > 0) {
        for (int64_t i = 0; i < APR_BLOCOS_QTD(lista.galhos_qtd); i++)
            __PREFIXO___bloco_soltar(lista.galhos[i]);
    } else if (lista.plano) {
        for (int64_t i = 0; i < lista.quantidade; i++)
            __SOLTAR_ELEM__(lista.plano[i]);
    }
    if (lista.receita) {
        __PREFIXO___soltar(lista.receita->anterior);
        if (lista.receita->item) {
            __SOLTAR_ELEM__(*lista.receita->item);
            apr_libera_versao(lista.receita->item);
        }
        if (lista.receita->origem) {
            for (int64_t i = 0; i < lista.receita->origem_qtd; i++)
                __SOLTAR_ELEM__(lista.receita->origem[i]);
            if (lista.receita->origem != lista.plano)
                apr_libera_versao(lista.receita->origem);
        }
        apr_libera_versao(lista.receita);
    }
    if (lista.plano_liberavel) apr_libera_versao(lista.plano);
    apr_libera_versao(lista.galhos);
    apr_libera_versao(lista.referencias);
}
static __LISTA__ __PREFIXO___de_array_congelado_adotado(
        __ELEM__ *itens, int64_t quantidade, AprSetor *setor);
static __LISTA__ __PREFIXO___de_array_congelado(__ELEM__ *itens,
                                                int64_t quantidade) {
    if (quantidade == 0) return __PREFIXO___vazia();
#if APR_PERFIL_RAPIDO
    __ELEM__ *plano = apr_aloca(sizeof(__ELEM__) * (size_t)quantidade);
    memcpy(plano, itens, sizeof(__ELEM__) * (size_t)quantidade);
    return (__LISTA__){NULL, quantidade, 0, 0, NULL,
                       plano, quantidade, apr_bilhete_novo(),
                       NULL, false};
#endif
    AprSetor *setor = apr_setor_aloca(sizeof(__ELEM__) *
                                      (size_t)quantidade, "__SIGNIFICADO__");
    __ELEM__ *quadra = setor->dados;
    memcpy(quadra, itens, sizeof(__ELEM__) * (size_t)quantidade);
    for (int64_t i = 0; i < quantidade; i++)
        __RETER_ELEM__(quadra[i]);
    return __PREFIXO___de_array_congelado_adotado(quadra, quantidade,
                                                  setor);
}
static __LISTA__ __PREFIXO___de_array_congelado_adotado(
        __ELEM__ *itens, int64_t quantidade, AprSetor *setor) {
    if (quantidade == 0) {
        apr_setor_soltar(setor);
        return __PREFIXO___vazia();
    }
#if APR_PERFIL_RAPIDO
    (void)setor;
    return (__LISTA__){NULL, quantidade, 0, 0, NULL,
                       itens, quantidade, apr_bilhete_novo(),
                       NULL, false};
#endif
    /* elementos e setor vêm do montador: referências transferem
       para os galhos; receita retém a sua cópia */
    int64_t galhos_qtd = (quantidade + APR_GALHO_LISTA - 1) /
                         APR_GALHO_LISTA;
    int64_t blocos_qtd = APR_BLOCOS_QTD(galhos_qtd);
    __BLOCO__ **blocos = apr_aloca_versao(
        sizeof(__BLOCO__ *) * (size_t)blocos_qtd);
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)quantidade);
    for (int64_t b = 0; b < blocos_qtd; b++) {
        __BLOCO__ *bloco = __PREFIXO___bloco_novo();
        blocos[b] = bloco;
        for (int64_t j = 0; j < APR_GALHOS_POR_BLOCO; j++) {
            int64_t i = b * APR_GALHOS_POR_BLOCO + j;
            if (i >= galhos_qtd) break;
            int64_t inicio = i * APR_GALHO_LISTA;
            if (inicio + APR_GALHO_LISTA < quantidade)
                apr_busca_antecipada(itens + inicio + APR_GALHO_LISTA);
            int64_t fatia = quantidade - inicio > APR_GALHO_LISTA
                ? APR_GALHO_LISTA : quantidade - inicio;
            __GALHO__ *g = apr_aloca_versao(sizeof(__GALHO__) +
                                            sizeof(int64_t));
            g->referencias = apr_contador_em_fim(g, sizeof(__GALHO__));
            g->itens = itens + inicio;
            g->setor = setor;
            apr_setor_reter(setor);
            g->quantidade = fatia;
            g->selo = __PREFIXO___selo_galho(g);
            g->selado = true;
            bloco->galhos[bloco->qtd++] = g;
            selo = apr_selo_mistura(selo, g->selo);
        }
    }
    apr_setor_soltar(setor); /* referência do montador morre */
    __RECEITA__ *receita = apr_aloca_versao(sizeof(__RECEITA__));
    receita->operacao = 0;
    receita->anterior = __PREFIXO___vazia();
    receita->item = NULL;
    receita->origem = apr_aloca_versao(sizeof(__ELEM__) *
                                       (size_t)quantidade);
    memcpy(receita->origem, itens, sizeof(__ELEM__) * (size_t)quantidade);
    for (int64_t i = 0; i < quantidade; i++)
        __RETER_ELEM__(receita->origem[i]);
    receita->origem_qtd = quantidade;
    return (__LISTA__){blocos, quantidade, galhos_qtd, selo, receita,
                       itens, quantidade, {0, 0},
                       apr_contador_novo(), false};
}
/* Fatia 10: lista plana de montagem/cadeia local, sem galho nem
   selo até publicar. Publicado em plano é imutável por cópia ao
   acrescentar; montador linear provado muta a própria fileira
   amortizada e congela uma vez ao publicar. Fatia 13: adotado
   consome as referências dos elementos e o plano liberável. */
static __LISTA__ __PREFIXO___de_array_adotado(__ELEM__ *itens,
                                              int64_t quantidade,
                                              int64_t capacidade) {
#if APR_PERFIL_RAPIDO
    if (quantidade == 0) return __PREFIXO___vazia();
    return (__LISTA__){NULL, quantidade, 0, 0, NULL,
                       itens, capacidade, apr_bilhete_novo(), NULL, false};
#endif
    if (quantidade == 0) {
        apr_libera_versao(itens);
        return __PREFIXO___vazia();
    }
    __RECEITA__ *receita = apr_aloca_versao(sizeof(__RECEITA__));
    receita->operacao = 0;
    receita->anterior = __PREFIXO___vazia();
    receita->item = NULL;
    receita->origem = itens;
    receita->origem_qtd = quantidade;
    for (int64_t i = 0; i < quantidade; i++)
        __RETER_ELEM__(itens[i]); /* referência da receita */
    return (__LISTA__){NULL, quantidade, 0, 0,
                       receita, itens, capacidade, {0, 0},
                       apr_contador_novo(), true};
}
static __LISTA__ __PREFIXO___de_array(__ELEM__ *itens,
                                      int64_t quantidade) {
    if (quantidade == 0) return __PREFIXO___vazia();
#if APR_PERFIL_RAPIDO
    __ELEM__ *plano = apr_aloca(sizeof(__ELEM__) * (size_t)quantidade);
#else
    __ELEM__ *plano = apr_aloca_versao(sizeof(__ELEM__) *
                                       (size_t)quantidade);
#endif
    memcpy(plano, itens, sizeof(__ELEM__) * (size_t)quantidade);
    return __PREFIXO___de_array_adotado(plano, quantidade, quantidade);
}
static __LISTA__ __PREFIXO___congelar(__LISTA__ lista) {
#if APR_PERFIL_RAPIDO
    return lista;
#endif
    if (lista.galhos_qtd > 0 || lista.quantidade == 0)
        return __PREFIXO___reter(lista);
    /* consome a referência da versão plana */
    __LISTA__ congelada =
        __PREFIXO___de_array_congelado(lista.plano, lista.quantidade);
    __PREFIXO___soltar(lista);
    return congelada;
}
static uint64_t __PREFIXO___selo_lista(__LISTA__ lista) {
    if (lista.selo) return lista.selo;
    uint64_t selo = apr_selo_mistura(APR_SELO_BASE,
                                     (uint64_t)lista.quantidade);
    if (lista.plano) {
        for (int64_t i = 0; i < lista.quantidade; i++)
            selo = apr_selo_mistura(selo,
                                    __SELO_ELEM__(lista.plano[i]));
    } else {
        for (int64_t g = 0; g < lista.galhos_qtd; g++)
            selo = apr_selo_mistura(selo, __PREFIXO___galho_em(lista, g)->selo);
    }
    return selo;
}
static __MONTADOR__ *__MONTADOR_PREFIXO___de(__LISTA__ lista) {
#if APR_PERFIL_RAPIDO
    __MONTADOR__ *m = apr_aloca(sizeof(__MONTADOR__));
#else
    __MONTADOR__ *m = apr_aloca_versao(sizeof(__MONTADOR__));
#endif
    m->capacidade = lista.quantidade > 8 ? lista.quantidade * 2 : 16;
#if APR_PERFIL_RAPIDO
    m->setor = NULL;
    m->itens = malloc(sizeof(__ELEM__) * (size_t)m->capacidade);
    if (!m->itens) { fprintf(stderr, "sem memória\n"); exit(1); }
#else
    m->setor = apr_setor_aloca(sizeof(__ELEM__) *
                               (size_t)m->capacidade, "montador-lista");
    m->itens = m->setor->dados;
    m->capacidade = (int64_t)(m->setor->capacidade /
                              sizeof(__ELEM__));
#endif
    m->quantidade = lista.quantidade;
    m->bilhete = apr_bilhete_novo();
    if (lista.plano) {
        memcpy(m->itens, lista.plano,
               sizeof(__ELEM__) * (size_t)lista.quantidade);
    } else {
        int64_t pos = 0;
        for (int64_t g = 0; g < lista.galhos_qtd; g++) {
            __GALHO__ *_galho = __PREFIXO___galho_em(lista, g);
            memcpy(m->itens + pos, _galho->itens,
                   sizeof(__ELEM__) * (size_t)_galho->quantidade);
            pos += _galho->quantidade;
        }
    }
#if !APR_PERFIL_RAPIDO
    for (int64_t i = 0; i < m->quantidade; i++)
        __RETER_ELEM__(m->itens[i]);
#endif
    return m;
}
static inline __attribute__((always_inline)) void __MONTADOR_PREFIXO___acrescentar(__MONTADOR__ *m,
                                             __ELEM__ item) {
    /* item: referência transferida para o montador */
    if (m->quantidade == m->capacidade) {
        int64_t nova = m->capacidade ? m->capacidade * 2 : 16;
#if APR_PERFIL_RAPIDO
        __ELEM__ *novo_itens = realloc(
            m->itens, sizeof(__ELEM__) * (size_t)nova);
        if (!novo_itens) {
            fprintf(stderr, "sem memória\n"); exit(1);
        }
        m->itens = novo_itens;
        m->capacidade = nova;
#else
        AprSetor *novo = apr_setor_aloca(sizeof(__ELEM__) *
                                         (size_t)nova,
                                         "montador-lista");
        memcpy(novo->dados, m->itens,
               sizeof(__ELEM__) * (size_t)m->quantidade);
        apr_setor_soltar(m->setor);
        m->setor = novo;
        m->itens = novo->dados;
        m->capacidade = (int64_t)(novo->capacidade /
                                  sizeof(__ELEM__));
#endif
        m->bilhete.versao++;
    }
    m->itens[m->quantidade++] = item;
}
static __ELEM__ *__MONTADOR_PREFIXO___itens(__MONTADOR__ *m,
                                            AprBilhete bilhete) {
    if (!apr_bilhete_valido(bilhete, m->bilhete)) return NULL;
    return m->itens;
}
static __LISTA__ __MONTADOR_PREFIXO___congelar(__MONTADOR__ *m) {
#if APR_PERFIL_RAPIDO
    if (m->quantidade == 0) return __PREFIXO___vazia();
    AprBilhete bilhete = m->bilhete;
    bilhete.versao++;
    __LISTA__ publicado = {NULL, m->quantidade, 0, 0,
                           NULL, m->itens, m->capacidade,
                           bilhete, NULL, false};
    m->itens = NULL; m->setor = NULL;
    m->quantidade = 0; m->capacidade = 0;
    m->bilhete.versao++;
    return publicado;
#endif
    __LISTA__ congelada =
        __PREFIXO___de_array_congelado_adotado(
            m->itens, m->quantidade, m->setor);
    apr_libera_versao(m);
    return congelada;
}
static __LISTA__ __PREFIXO___acrescentar(__LISTA__ lista,
                                         __ELEM__ item) {
    /* base emprestada; item: referência transferida */
#if APR_PERFIL_RAPIDO
    int64_t capacidade = lista.quantidade + 1 > 16
        ? (lista.quantidade + 1) * 2 : 16;
    __ELEM__ *plano = apr_aloca(sizeof(__ELEM__) * (size_t)capacidade);
    if (lista.plano)
        memcpy(plano, lista.plano,
               sizeof(__ELEM__) * (size_t)lista.quantidade);
    plano[lista.quantidade] = item;
    return __PREFIXO___de_array_adotado(plano, lista.quantidade + 1,
                                        capacidade);
#endif
    if (lista.plano && lista.galhos_qtd == 0 &&
        lista.quantidade >= APR_GALHO_LISTA) {
        __LISTA__ congelada = __PREFIXO___congelar(
            __PREFIXO___reter(lista));
        __LISTA__ resultado =
            __PREFIXO___acrescentar(congelada, item);
        __PREFIXO___soltar(congelada);
        return resultado;
    }
    if ((lista.plano && lista.galhos_qtd == 0) ||
        lista.quantidade == 0) {
        int64_t capacidade = lista.quantidade + 1 > 16
            ? (lista.quantidade + 1) * 2 : 16;
        __ELEM__ *plano = apr_aloca_versao(sizeof(__ELEM__) *
                                           (size_t)capacidade);
        if (lista.plano) {
            memcpy(plano, lista.plano,
                   sizeof(__ELEM__) * (size_t)lista.quantidade);
            for (int64_t i = 0; i < lista.quantidade; i++)
                __RETER_ELEM__(plano[i]);
        }
        plano[lista.quantidade] = item;
        return __PREFIXO___de_array_adotado(
            plano, lista.quantidade + 1, capacidade);
    }
    /* pai+diferença: índice de blocos copiado, só o último bloco
       é copiado e só a ponta é nova; herdado não soma contagem */
    bool ponta_cheia =
        __PREFIXO___galho_em(lista, lista.galhos_qtd - 1)->quantidade ==
            APR_GALHO_LISTA;
    int64_t galhos_qtd = lista.galhos_qtd + (ponta_cheia ? 1 : 0);
    int64_t blocos_qtd = APR_BLOCOS_QTD(galhos_qtd);
    __BLOCO__ **blocos = __PREFIXO___copiar_indice(lista, blocos_qtd);
    int64_t ultimo = blocos_qtd - 1;
    __GALHO__ *ponta = apr_aloca_versao(sizeof(__GALHO__) +
                                        sizeof(int64_t));
    ponta->referencias = apr_contador_em_fim(ponta, sizeof(__GALHO__));
    ponta->setor = apr_setor_aloca(sizeof(__ELEM__) *
                                   APR_GALHO_LISTA, "__SIGNIFICADO__");
    ponta->itens = ponta->setor->dados;
    if (ponta_cheia) {
        ponta->quantidade = 0;
        if ((galhos_qtd - 1) % APR_GALHOS_POR_BLOCO == 0) {
            blocos[ultimo] = __PREFIXO___bloco_novo();
        } else {
            __PREFIXO___bloco_soltar(blocos[ultimo]);
            blocos[ultimo] = __PREFIXO___bloco_copia(
                lista.galhos[ultimo], -1);
        }
        blocos[ultimo]->galhos[blocos[ultimo]->qtd++] = ponta;
    } else {
        __GALHO__ *velha =
            __PREFIXO___galho_em(lista, galhos_qtd - 1);
        memcpy(ponta->itens, velha->itens,
               sizeof(__ELEM__) * (size_t)velha->quantidade);
        for (int64_t i = 0; i < velha->quantidade; i++)
            __RETER_ELEM__(ponta->itens[i]);
        ponta->quantidade = velha->quantidade;
        __PREFIXO___bloco_soltar(blocos[ultimo]);
        blocos[ultimo] = __PREFIXO___bloco_copia(
            lista.galhos[ultimo], (galhos_qtd - 1) & 15);
        blocos[ultimo]->galhos[(galhos_qtd - 1) & 15] = ponta;
    }
    ponta->itens[ponta->quantidade++] = item;
    ponta->selo = __PREFIXO___selo_galho(ponta);
    ponta->selado = true;
    __RECEITA__ *receita = apr_aloca_versao(sizeof(__RECEITA__));
    receita->operacao = 1;
    receita->anterior = __PREFIXO___reter(lista);
    receita->item = apr_aloca_versao(sizeof(__ELEM__));
    *receita->item = __RETER_ELEM__(item);
    receita->origem = NULL;
    receita->origem_qtd = 0;
    uint64_t selo = apr_selo_mistura(
        __PREFIXO___selo_lista(lista), __SELO_ELEM__(item));
    return (__LISTA__){blocos, lista.quantidade + 1, galhos_qtd,
                       selo, receita, NULL, 0, {0, 0},
                       apr_contador_novo(), false};
}
static __ELEM__ __PREFIXO___item_em(__LISTA__ lista, int64_t indice) {
    if (lista.plano) return lista.plano[indice];
    /* galho arborizado é cheio, exceto a ponta: início deriva */
    return __PREFIXO___galho_em(lista, indice / APR_GALHO_LISTA)
        ->itens[indice % APR_GALHO_LISTA];
}
static bool __PREFIXO___verificar_galho(__LISTA__ lista,
                                        int64_t indice) {
    if (indice < 0 || indice >= lista.galhos_qtd) return false;
    __GALHO__ *g = __PREFIXO___galho_em(lista, indice);
    return __PREFIXO___selo_galho(g) == g->selo && g->selado;
}
static __LISTA__ __PREFIXO___reconstruir_galho(__LISTA__ lista,
                                               int64_t indice) {
    if (indice < 0 || indice >= lista.galhos_qtd || !lista.receita)
        return __PREFIXO___reter(lista);
    __ELEM__ *todos = apr_aloca_versao(sizeof(__ELEM__) *
        (size_t)(lista.quantidade ? lista.quantidade : 1));
    if (lista.receita->operacao == 0) {
        memcpy(todos, lista.receita->origem,
               sizeof(__ELEM__) * (size_t)lista.quantidade);
    } else {
        int64_t pos = lista.quantidade;
        __LISTA__ atual = lista;
        while (atual.receita && atual.receita->operacao == 1) {
            todos[--pos] = *atual.receita->item;
            atual = atual.receita->anterior;
        }
        if (atual.receita && atual.receita->operacao == 0)
            memcpy(todos, atual.receita->origem,
                   sizeof(__ELEM__) * (size_t)atual.quantidade);
    }
    int64_t inicio = indice * APR_GALHO_LISTA;
    int64_t fatia = __PREFIXO___galho_em(lista, indice)->quantidade;
    __GALHO__ *g = apr_aloca_versao(sizeof(__GALHO__) +
                                    sizeof(int64_t));
    g->referencias = apr_contador_em_fim(g, sizeof(__GALHO__));
    g->setor = apr_setor_aloca(sizeof(__ELEM__) * APR_GALHO_LISTA,
                               "__SIGNIFICADO__");
    g->itens = g->setor->dados;
    memcpy(g->itens, todos + inicio, sizeof(__ELEM__) * (size_t)fatia);
    for (int64_t i = 0; i < fatia; i++)
        __RETER_ELEM__(g->itens[i]);
    apr_libera_versao(todos);
    g->quantidade = fatia;
    g->selo = __PREFIXO___selo_galho(g);
    g->selado = true;
    int64_t blocos_qtd = APR_BLOCOS_QTD(lista.galhos_qtd);
    __BLOCO__ **blocos = __PREFIXO___copiar_indice(lista, blocos_qtd);
    __PREFIXO___bloco_soltar(blocos[indice >> 4]);
    blocos[indice >> 4] = __PREFIXO___bloco_copia(
        lista.galhos[indice >> 4], indice & 15);
    blocos[indice >> 4]->galhos[indice & 15] = g;
    __LISTA__ nova = lista;
    nova.galhos = blocos;
    nova.plano = NULL;
    nova.plano_liberavel = false;
    nova.referencias = apr_contador_novo();
    __RECEITA__ *receita = apr_aloca_versao(sizeof(__RECEITA__));
    *receita = *lista.receita;
    receita->anterior = __PREFIXO___reter(lista.receita->anterior);
    if (receita->item) {
        __ELEM__ *item = apr_aloca_versao(sizeof(__ELEM__));
        *item = __RETER_ELEM__(*lista.receita->item);
        receita->item = item;
    }
    if (receita->origem) {
        __ELEM__ *origem = apr_aloca_versao(sizeof(__ELEM__) *
            (size_t)(receita->origem_qtd ? receita->origem_qtd : 1));
        memcpy(origem, lista.receita->origem,
               sizeof(__ELEM__) * (size_t)receita->origem_qtd);
        for (int64_t i = 0; i < receita->origem_qtd; i++)
            __RETER_ELEM__(origem[i]);
        receita->origem = origem;
    }
    nova.receita = receita;
    return nova;
}
"""
def _ancora_origem(arquivo, linha, coluna, funcao):
    """Mapa de origem (nome português do sourcemap): âncora em
    comentário + diretiva #line, para o gcc e o depurador
    apontarem a linha Aprumo, não a linha do C gerado."""
    arq = arquivo.replace("\\", "/").replace('"', "")
    return (f"/* mapa-de-origem: arquivo={arq} linha={linha} "
            f"coluna={coluna} função={funcao} */\n"
            f'#line {linha} "{arq}"')

def mapa_de_origem(codigo_c, fonte, gerado):
    """Lê as âncoras do C gerado e monta o mapa de origem:
    linha do C -> arquivo/linha/coluna/função na Aprumo."""
    entradas = []
    for i, linha_c in enumerate(codigo_c.split("\n"), 1):
        if "mapa-de-origem:" not in linha_c:
            continue
        campos = {}
        for parte in linha_c.split("mapa-de-origem:", 1)[1].split("*/")[0].split():
            if "=" in parte:
                k, v = parte.split("=", 1)
                campos[k] = v
        entradas.append({
            "linha_c": i + 2,
            "arquivo": campos.get("arquivo", ""),
            "linha": int(campos.get("linha", 0)),
            "coluna": int(campos.get("coluna", 0)),
            "função": campos.get("função", "")})
    return {"versão": 1, "nome": "mapa de origem",
            "fonte": fonte, "gerado": gerado,
            "entradas": entradas}

class Gerador:
    def __init__(self, modulo, perfil="arvore", gerado="gerado.c"):
        self.gerado = gerado
        if perfil not in ("arvore", "rapido"):
            raise ValueError(f"perfil desconhecido: {perfil}")
        self.perfil = perfil
        # fatia 15B: importe no nativo — módulos alcançáveis a
        # partir do principal, principal é o índice 0 e mantém os
        # nomes C de sempre; importado ganha sufixo _m<índice>.
        # Tipo de usuário canonizado carrega o caminho do dono:
        # ("usuario", nome, caminho), erro do núcleo com caminho
        # vazio — tipo homônimo de módulos diferentes não colide.
        self.modulo_principal = modulo
        self.modulos = []
        self.modulos_por_caminho = {}
        self.modulos_ordem_geracao = []
        def visita(mod):
            chave = os.path.abspath(mod.caminho)
            if chave in self.modulos_por_caminho:
                return
            self.modulos_por_caminho[chave] = mod
            self.modulos.append(mod)
            for outro in mod.importados.values():
                visita(outro)
            self.modulos_ordem_geracao.append(mod)
        visita(modulo)
        self.indice_modulo = {
            os.path.abspath(mod.caminho): i
            for i, mod in enumerate(self.modulos)}
        self.conferidores = {}
        for mod in self.modulos:
            conferidor = A.Conferidor(mod, lambda alvo, de: None)
            conferidor.usados_importe = set()
            self.conferidores[os.path.abspath(mod.caminho)] = conferidor
        self.m = modulo
        self.conferidor = self.conferidores[os.path.abspath(modulo.caminho)]
        self.tipos_c = {}       # tipo (tupla) -> nome C
        self.definicoes = {}    # nome C -> definição struct
        self.dependencias = {}  # nome C -> set(nomes C por valor)
        self.igualdades = {}    # tipo -> nome da função de igualdade
        self.mostras = {}       # tipo -> nome da função mostra
        self.anonimas = []      # (nome_c, params, retorno, bloco,
                                #  capturas, intervalos, caminho)
        self.selos = {}         # tipo -> função de selo (fatia 8)
        self.retencoes = {}     # tipo -> (reter, soltar) (fatia 13)
        self.caixas = {}        # tipo -> soltar caixa do cache
        self.escopos = []       # quadros nome->tipo com posse
        self.lacos = []         # profundidade de escopos do item
                                # de cada para cada vivo (15B)
        self._decls_pendentes = []  # temporários de argumento
        self.caches = []        # caches de galho por ponto de chamada
        self.contador = 0
        self.tipos_c[A.T("Lista", A.T("Texto"))] = "AprListaTexto"
        self.tipos_c[A.T("Intervalo")] = "AprIntervalo"
        self.assinaturas = {}
        for mod in self.modulos:
            with self._contexto(mod):
                for nome, item in mod.funcoes.items():
                    if nome in mod.importados:
                        continue
                    params, retorno = self.conferidor.assinatura(item)
                    self.assinaturas[self._chave_item(mod, nome)] = (
                        [(n, self._canon(t, mod)) for n, t in params],
                        self._canon(retorno, mod))
        # intervalos conhecidos de nomes Inteiro no ponto atual da
        # geração (prova de intervalo da fatia 5); vazio = desconhecido
        self.intervalos = {}
        self.intervalos_constantes = {}
        # fatia 10: funções acumuladoras com prova de não-publicação
        self.montadores = {}
        for mod in self.modulos:
            with self._contexto(mod):
                for nome, item in mod.funcoes.items():
                    if nome in mod.importados:
                        continue
                    prova = self.detectar_montador(mod, nome, item)
                    if prova:
                        self.montadores[self._chave_item(mod, nome)] = prova
                for nome, item in mod.constantes.items():
                    if nome in mod.importados:
                        continue
                    intervalo = self.intervalo_de(item[6])
                    if intervalo is not None:
                        self.intervalos_constantes[
                            self._chave_item(mod, nome)] = intervalo

    # ---------- módulos, dono e tipo canonizado (fatia 15B) ----------
    def _chave_item(self, modulo, nome):
        return (os.path.abspath(modulo.caminho), nome)

    def _dono(self, nome, modulo=None):
        modulo = modulo or self.m
        return modulo.importados.get(nome, modulo)

    @contextmanager
    def _contexto(self, modulo):
        salvo_m, salvo_c = self.m, self.conferidor
        self.m = modulo
        self.conferidor = self.conferidores[os.path.abspath(modulo.caminho)]
        try:
            yield
        finally:
            self.m, self.conferidor = salvo_m, salvo_c

    def _canon(self, tipo, modulo=None):
        tipo = A.resolve(tipo, {})
        if tipo[0] == "usuario":
            if len(tipo) > 2:
                return tipo
            if tipo[1] in A.ERROS_NUCLEO:
                return ("usuario", tipo[1], "")
            dono = self._dono(tipo[1], modulo)
            return ("usuario", tipo[1], os.path.abspath(dono.caminho))
        if tipo[0] == "funcao":
            return ("funcao",
                    tuple(self._canon(t, modulo) for t in tipo[1]),
                    self._canon(tipo[2], modulo))
        if tipo[0] in ("capacidade", "var"):
            return tipo
        return (tipo[0],) + tuple(self._canon(t, modulo)
                                   for t in tipo[1:])

    def tipo_ref(self, ref, modulo=None):
        modulo = modulo or self.m
        with self._contexto(modulo):
            return self._canon(self.conferidor.tipo_de_ref(ref), modulo)

    def _modulo_do_tipo(self, tipo):
        if len(tipo) > 2 and tipo[2]:
            return self.modulos_por_caminho[tipo[2]]
        if len(tipo) > 2:
            return self.modulo_principal
        return self._dono(tipo[1])

    def _sufixo_modulos(self, tipo):
        indices = set()
        def coleta(t):
            if not isinstance(t, tuple) or not t:
                return
            if t[0] == "usuario" and len(t) > 2 and t[2]:
                indice = self.indice_modulo.get(t[2], 0)
                if indice:
                    indices.add(indice)
                return
            for parte in t[1:]:
                if isinstance(parte, tuple):
                    coleta(parte)
        coleta(tipo)
        return "".join(f"_m{i}" for i in sorted(indices))

    def _nome_c_item(self, prefixo, modulo, nome):
        indice = self.indice_modulo[os.path.abspath(modulo.caminho)]
        meio = f"m{indice}_" if indice else ""
        return f"{prefixo}_{meio}{_ident(nome)}"

    def nome_c_funcao(self, modulo, nome):
        return self._nome_c_item("apr_fn", modulo, nome)

    def nome_c_constante(self, modulo, nome):
        return self._nome_c_item("apr_const", modulo, nome)

    def assinatura_de(self, modulo, nome):
        return self.assinaturas[self._chave_item(modulo, nome)]


    # ---------- montador que congela (fatia 10) ----------
    def _contar_nos(self, no, tipo, valor=None):
        if isinstance(no, tuple):
            total = 1 if no and no[0] == tipo and (
                valor is None or (len(no) > 3 and no[3] == valor)) else 0
            return total + sum(self._contar_nos(x, tipo, valor)
                               for x in no[1:])
        if isinstance(no, list):
            return sum(self._contar_nos(x, tipo, valor) for x in no)
        return 0

    def detectar_montador(self, modulo, nome, item):
        """Prova de não-publicação de acumulador recursivo.

        Só entra função com um parâmetro Lista<T>/Texto, retorno do
        mesmo tipo, corpo `retorne se cond { acumulador } senão {
        ela mesma(..., acumulador.acrescentar(item)) }` (ou
        acumulador + trecho), acumulador ocorrendo exatamente duas
        vezes (ramo base e base do acrescentar/concatenar) e uma só
        chamada recursiva, em cauda. Qualquer outro uso — publicar
        no meio, ramificar, guardar, passar adiante — invalida a
        prova e o caminho é o arborizado atual."""
        params, retorno = self.assinatura_de(modulo, nome)
        if retorno != A.T("Texto") and not (
                isinstance(retorno, tuple) and retorno[0] == "Lista"):
            return None
        candidatos = [i for i, (_, tipo) in enumerate(params)
                      if tipo == retorno]
        if len(candidatos) != 1:
            return None
        indice = candidatos[0]
        acumulador = params[indice][0]
        bloco = item[7]
        if len(bloco[3]) != 1 or bloco[3][0][0] != "retorne":
            return None
        se = bloco[3][0][3]
        if se[0] != "se":
            return None
        if self._contar_nos(bloco, "nome", acumulador) != 2:
            return None
        if self._contar_nos(bloco, "chamada", nome) != 1:
            return None
        for ramo_base, ramo_rec in ((se[4], se[5]), (se[5], se[4])):
            if len(ramo_base[3]) != 1 or len(ramo_rec[3]) != 1:
                continue
            base = ramo_base[3][0]
            rec = ramo_rec[3][0]
            if base[0] != "expr_cmd" or rec[0] != "expr_cmd":
                continue
            if base[3][0] != "nome" or base[3][3] != acumulador:
                continue
            chamada = rec[3]
            if chamada[0] != "chamada" or chamada[3] != nome:
                continue
            if len(chamada[4]) != len(params):
                continue
            arg_acum = chamada[4][indice]
            item_expr = None
            if retorno == A.T("Texto"):
                if arg_acum[0] == "binaria" and arg_acum[3] == "+" \
                        and arg_acum[4][0] == "nome" \
                        and arg_acum[4][3] == acumulador:
                    item_expr = arg_acum[5]
            else:
                if arg_acum[0] == "metodo" \
                        and arg_acum[3][0] == "nome" \
                        and arg_acum[3][3] == acumulador \
                        and arg_acum[4] == "acrescentar" \
                        and len(arg_acum[5]) == 1:
                    item_expr = arg_acum[5][0]
            if item_expr is None:
                continue
            return {"indice": indice, "acumulador": acumulador,
                    "condicao": se[3],
                    "base_primeiro": ramo_base is se[4],
                    "args": chamada[4], "item": item_expr}
        return None

    def gerar_montador(self, modulo, nome, item):
        """Interna muta montador local; wrapper congela ao publicar."""
        params, retorno = self.assinatura_de(modulo, nome)
        prova = self.montadores[self._chave_item(modulo, nome)]
        indice = prova["indice"]
        env = {n: t for n, t in params}
        if retorno == A.T("Texto"):
            montador_c = "AprMontadorTexto"
            de = "apr_montador_texto_de"
            acrescentar = "apr_montador_texto_acrescentar"
            congelar = "apr_montador_texto_congelar"
            tipo_item = A.T("Texto")
        else:
            montador_c = ("AprMontadorListaTexto" if retorno ==
                          A.T("Lista", A.T("Texto")) else
                          self.nome_c_tipo(retorno) + "_Montador")
            if retorno == A.T("Lista", A.T("Texto")):
                de = "apr_montador_Lista_Texto_de"
                acrescentar = "apr_montador_Lista_Texto_acrescentar"
                congelar = "apr_montador_Lista_Texto_congelar"
            else:
                prefixo = self.prefixo_arb(retorno)
                de = prefixo + "_montador_de"
                acrescentar = prefixo + "_montador_acrescentar"
                congelar = prefixo + "_montador_congelar"
            tipo_item = retorno[1]
        interna = self._nome_c_item("apr_montador_fn", modulo, nome)
        params_internos = ", ".join(
            f"{montador_c} *_montador" if i == indice else
            f"{self.nome_c_tipo(t)} {_ident(n)}"
            for i, (n, t) in enumerate(params))
        assinatura_interna = f"static void {interna}({params_internos})"
        escopos_salvos = self.escopos
        self.escopos = [dict(env)]
        cond_c, _ = self.expr(prova["condicao"], env, A.T("Lógico"),
                              retorno)
        # avalia argumentos na ordem original; o do acumulador vira
        # avaliação do item/trecho, sem publicar versão nenhuma
        linhas = []
        args_internos = []
        for i, (arg, (nome_param, tipo_param)) in enumerate(
                zip(prova["args"], params)):
            if i == indice:
                codigo, _ = self.expr(prova["item"], env, tipo_item,
                                      retorno)
                linhas.append(
                    f"        {self.nome_c_tipo(tipo_item)} _item = "
                    f"{codigo};")
                args_internos.append("_montador")
            else:
                codigo, _ = self.expr(arg, env, tipo_param, retorno)
                temp = f"_arg{i}"
                linhas.append(
                    f"        {self.nome_c_tipo(tipo_param)} {temp} = "
                    f"{codigo};")
                args_internos.append(temp)
        linhas.append(f"        {acrescentar}(_montador, _item);")
        linhas.append(f"        {interna}({', '.join(args_internos)});")
        for i, (_, tipo_param) in enumerate(params):
            if i != indice:
                soltura = self.soltar_codigo(tipo_param, f"_arg{i}")
                if soltura:
                    linhas.append(f"        {soltura}")
        self.escopos = escopos_salvos
        if prova["base_primeiro"]:
            corpo_interno = (f"    if ({cond_c}) return;\n"
                             f"    {{\n" + "\n".join(linhas) + "\n    }")
        else:
            corpo_interno = (f"    if (!({cond_c})) return;\n"
                             f"    {{\n" + "\n".join(linhas) + "\n    }")
        # wrapper: assinatura original, congela uma vez ao publicar
        assinatura = self.assinatura_c(self.nome_c_funcao(modulo, nome),
                                       params, retorno)
        args_wrapper = ", ".join(
            "_montador" if i == indice else _ident(n)
            for i, (n, _) in enumerate(params))
        solturas_wrapper = []
        for i, (n, tipo_param) in enumerate(params):
            if i == indice:
                continue
            soltura = self.soltar_codigo(tipo_param, _ident(n))
            if soltura:
                solturas_wrapper.append(f"    {soltura}\n")
        corpo_wrapper = (
            f"    /* montador que congela (fatia 10): prova de "
            f"não-publicação do acumulador; fileira amortizada "
            f"enquanto não publicado, galhos selados com "
            f"tronco-DNA ao publicar */\n"
            f"    {montador_c} *_montador = "
            f"{de}({_ident(prova['acumulador'])});\n"
            + (f"    {self.soltar_codigo(retorno, _ident(prova['acumulador']))}\n"
               if self.soltar_codigo(retorno,
                                     _ident(prova["acumulador"]))
               else "")
            + f"    {interna}({args_wrapper});\n"
            + "".join(solturas_wrapper)
            + f"    return {congelar}(_montador);")
        return (assinatura_interna + ";", assinatura + ";",
                f"{assinatura_interna} {{\n{corpo_interno}\n}}",
                f"{assinatura} {{\n{corpo_wrapper}\n}}")

    # ---------- prova de intervalo (fatia 5) ----------
    def intervalo_de(self, no):
        """(mínimo, máximo) provado para expressão Inteiro, ou None.

        Só entra o que se prova da construção: literal, nome com
        intervalo conhecido (seja, constante, guarda de comparação),
        quantidade (nunca negativa; exata em literal), conta entre
        intervalos conhecidos, ramos de se/caso quando os dois
        provam. Desconhecido é None e a conta paga a conferência
        inline — prova errada seria bug de segurança."""
        tipo_no = no[0]
        if tipo_no == "literal" and no[3] == "Inteiro":
            return (no[4], no[4])
        if tipo_no == "nome":
            if no[3] in self.intervalos:
                return self.intervalos[no[3]]
            dono = self._dono(no[3])
            return self.intervalos_constantes.get(
                self._chave_item(dono, no[3]))
        if tipo_no == "unaria" and no[3] == "-":
            intervalo = self.intervalo_de(no[4])
            if intervalo is None:
                return None
            return (-intervalo[1], -intervalo[0])
        if tipo_no == "binaria":
            e = self.intervalo_de(no[4])
            d = self.intervalo_de(no[5])
            if e is None or d is None:
                return None
            return self.intervalo_conta(no[3], e, d)
        if tipo_no == "se":
            guardas_sim = self.guardas_de(no[3], True)
            guardas_nao = self.guardas_de(no[3], False)
            salvo = self.intervalos
            self.intervalos = {**salvo, **guardas_sim}
            um = self.intervalo_bloco(no[4])
            self.intervalos = {**salvo, **guardas_nao}
            dois = self.intervalo_bloco(no[5])
            self.intervalos = salvo
            if um is None or dois is None:
                return None
            return (min(um[0], dois[0]), max(um[1], dois[1]))
        if tipo_no == "caso":
            examinado = self.intervalo_de(no[3])
            resultado = None
            for padrao, corpo in no[4]:
                ligacoes = {}
                self._ligacoes_intervalo(padrao, examinado, ligacoes)
                salvo = self.intervalos
                self.intervalos = {**salvo, **ligacoes}
                intervalo = self.intervalo_bloco(corpo)
                self.intervalos = salvo
                if intervalo is None:
                    return None
                resultado = intervalo if resultado is None else (
                    min(resultado[0], intervalo[0]),
                    max(resultado[1], intervalo[1]))
            return resultado
        if tipo_no == "metodo" and no[4] == "quantidade":
            base = no[3]
            if base[0] == "lista":
                return (len(base[3]), len(base[3]))
            if base[0] == "mapa":
                return (len(base[3]), len(base[3]))
            if base[0] == "literal" and base[3] == "Texto":
                n = len(base[4])
                return (n, n)
            return (0, INT_MAX)
        if tipo_no == "chamada" and len(no[4]) == 1 and \
                no[3] in self.m.tipos and \
                self.corpo_tipo(no[3])[0] == "distinto":
            return self.intervalo_de(no[4][0])
        if tipo_no == "campo" and no[3][0] == "registro_literal":
            for campo, expr_no in no[3][4]:
                if campo == no[4]:
                    return self.intervalo_de(expr_no)
            return None
        return None

    def _ligacoes_intervalo(self, padrao, examinado, ligacoes):
        if padrao[0] == "pad_nome" and examinado is not None:
            ligacoes[padrao[3]] = examinado
        elif padrao[0] == "pad_variante":
            for sub in padrao[5]:
                if sub[0] == "pad_literal" and sub[3] == "Inteiro":
                    continue
                self._ligacoes_intervalo(sub, None, ligacoes)

    def intervalo_bloco(self, bloco):
        salvo = self.intervalos
        self.intervalos = dict(salvo)
        resultado = None
        for cmd in bloco[3]:
            if cmd[0] in ("seja", "variável"):
                intervalo = self.intervalo_de(cmd[5])
                if intervalo is not None:
                    self.intervalos[cmd[3]] = intervalo
                else:
                    self.intervalos.pop(cmd[3], None)
                resultado = None
            elif cmd[0] == "atribuicao":
                intervalo = self.intervalo_de(cmd[4])
                if intervalo is not None:
                    self.intervalos[cmd[3]] = intervalo
                else:
                    self.intervalos.pop(cmd[3], None)
                resultado = None
            elif cmd[0] == "expr_cmd":
                resultado = self.intervalo_de(cmd[3])
            else:
                resultado = None
        self.intervalos = salvo
        return resultado

    def intervalo_conta(self, op, e, d):
        if op == "+":
            return (e[0] + d[0], e[1] + d[1])
        if op == "-":
            return (e[0] - d[1], e[1] - d[0])
        if op == "*":
            produtos = [a * b for a in e for b in d]
            return (min(produtos), max(produtos))
        if op == "/":
            if d[0] <= 0 <= d[1]:
                return None
            def trunc(a, b):
                q = abs(a) // abs(b)
                return q if (a < 0) == (b < 0) else -q
            quocientes = [trunc(a, b) for a in e for b in d]
            return (min(quocientes), max(quocientes))
        if op == "%":
            if d[0] <= 0 <= d[1]:
                return None
            teto = max(abs(d[0]), abs(d[1])) - 1
            if e[0] >= 0:
                return (0, min(e[1], teto))
            if e[1] <= 0:
                return (max(e[0], -teto), 0)
            return (-teto, teto)
        return None

    def guardas_de(self, cond, verdade):
        """Intervalos que a condição prova num ramo do se."""
        if cond[0] == "e" and verdade:
            return {**self.guardas_de(cond[3], True),
                    **self.guardas_de(cond[4], True)}
        if cond[0] == "ou" and not verdade:
            return {**self.guardas_de(cond[3], False),
                    **self.guardas_de(cond[4], False)}
        if cond[0] != "comparacao":
            return {}
        op = cond[3]
        if not verdade:
            op = {"<": ">=", "<=": ">", ">": "<=", ">=": "<",
                  "==": "!=", "!=": "=="}[op]
        if op == "!=":
            return {}
        for nome_no, outro_no, invertido in ((cond[4], cond[5], False),
                                             (cond[5], cond[4], True)):
            if nome_no[0] != "nome":
                continue
            outro = self.intervalo_de(outro_no)
            if outro is None:
                continue
            atual = self.intervalos.get(nome_no[3], (INT_MIN, INT_MAX))
            lo, hi = atual
            operacao = op
            if invertido:
                operacao = {"<": ">", "<=": ">=", ">": "<",
                            ">=": "<=", "==": "=="}[op]
            if operacao == "<":
                hi = min(hi, outro[1] - 1)
            elif operacao == "<=":
                hi = min(hi, outro[1])
            elif operacao == ">":
                lo = max(lo, outro[0] + 1)
            elif operacao == ">=":
                lo = max(lo, outro[0])
            elif operacao == "==":
                lo, hi = max(lo, outro[0]), min(hi, outro[1])
            if lo <= hi:
                return {nome_no[3]: (lo, hi)}
            return {}
        return {}

    def conta_inteiro_c(self, op, e_codigo, d_codigo, e_intervalo,
                        d_intervalo, linha):
        """Conta Inteiro: direta com prova registrada, ou conferida
        inline com builtin de overflow (uma instrução com aviso)."""
        a, b, r = self.temp(), self.temp(), self.temp()
        resultado = None
        if e_intervalo is not None and d_intervalo is not None:
            resultado = self.intervalo_conta(op, e_intervalo, d_intervalo)
        prova = resultado is not None and \
            INT_MIN <= resultado[0] and resultado[1] <= INT_MAX and \
            (op not in ("/", "%") or
             not (d_intervalo[0] <= 0 <= d_intervalo[1]))
        if prova:
            return (f"({{ int64_t {a} = {e_codigo}; int64_t {b} = {d_codigo}; "
                    f"/* prova de intervalo: {list(e_intervalo)} {op} "
                    f"{list(d_intervalo)} = {list(resultado)}, dentro de "
                    f"64 bits, sem estouro */ {a} {op} {b}; }})")
        if op in ("+", "-", "*"):
            builtin = {"+": "__builtin_add_overflow",
                       "-": "__builtin_sub_overflow",
                       "*": "__builtin_mul_overflow"}[op]
            return (f"({{ int64_t {a} = {e_codigo}; int64_t {b} = {d_codigo}; "
                    f"int64_t {r}; "
                    f"if (__builtin_expect({builtin}({a}, {b}, &{r}), 0)) {{ "
                    f"apr_falha_conta(1, {linha}, "
                    f"\"conta Inteiro estourou 64 bits\"); {r} = 0; }} "
                    f"{r}; }})")
        if op == "/":
            return (f"({{ int64_t {a} = {e_codigo}; int64_t {b} = {d_codigo}; "
                    f"int64_t {r}; "
                    f"if (__builtin_expect({b} == 0, 0)) {{ "
                    f"apr_falha_conta(2, {linha}, "
                    f"\"divisão por zero em '/'\"); {r} = 0; }} "
                    f"else if (__builtin_expect({a} == INT64_MIN && "
                    f"{b} == -1, 0)) {{ apr_falha_conta(1, {linha}, "
                    f"\"conta Inteiro estourou 64 bits\"); {r} = 0; }} "
                    f"else {r} = {a} / {b}; {r}; }})")
        return (f"({{ int64_t {a} = {e_codigo}; int64_t {b} = {d_codigo}; "
                f"int64_t {r}; "
                f"if (__builtin_expect({b} == 0, 0)) {{ "
                f"apr_falha_conta(2, {linha}, "
                f"\"divisão por zero em '%'\"); {r} = 0; }} "
                f"else {r} = ({a} == INT64_MIN && {b} == -1) ? 0 : {a} % {b}; "
                f"{r}; }})")

    # ---------- tipos ----------
    def fora(self, limite, no=None):
        raise ForaDoSubconjunto(limite, no)

    def corpo_tipo(self, tipo_ou_nome):
        if isinstance(tipo_ou_nome, tuple):
            modulo = self._modulo_do_tipo(tipo_ou_nome)
            return modulo.tipos[tipo_ou_nome[1]][0]
        return self._dono(tipo_ou_nome).tipos[tipo_ou_nome][0]

    def campos_tipo(self, tipo):
        dono = self._modulo_do_tipo(tipo)
        return [(campo, self.tipo_ref(ref, dono))
                for campo, ref in self.corpo_tipo(tipo)[1]]

    def interno_tipo(self, tipo):
        return self.tipo_ref(self.corpo_tipo(tipo)[1],
                             self._modulo_do_tipo(tipo))

    def tipo_suportado(self, tipo, no=None):
        tipo = self._canon(tipo)
        nome = tipo[0]
        if nome in ("Inteiro", "Lógico", "Texto", "Decimal",
                    "Flutuante", "Unidade", "Intervalo", "Octetos",
                    "Cor", "Gradiente", "Parada", "Ponto", "Vetor",
                    "Transformação", "Imagem", "Ruído", "Mistura",
                    "Luz", "Material", "MontadorDeImagem", "Ponto3",
                    "Vetor3", "Textura", "Superfície", "Forma",
                    "Luz3", "Câmera", "Cena", "Vídeo", "Fonte",
                    "BibliotecaEstrangeira", "FunçãoEstrangeira",
                    "ValorEstrangeiro"):
            return tipo
        if nome == "capacidade":
            if tipo[1] in ("Diário", "Argumentos", "Aleatório",
                           "LeituraDeArquivos",
                           "EscritaDeArquivos", "Estrangeiras"):
                return tipo
            self.fora(f"capacidade {tipo[1]} no nativo (nativo tem "
                      "Diário, Argumentos, Aleatório, arquivos "
                      "restritos e Estrangeiras; rede/relógio/"
                      "ambiente ficam fora)", no)
        if nome in ("Lista", "Opcional", "Conjunto", "Grade"):
            self.tipo_suportado(tipo[1], no)
            return tipo
        if nome == "Mapa":
            self.tipo_suportado(tipo[1], no)
            self.tipo_suportado(tipo[2], no)
            return tipo
        if nome == "Resultado":
            self.tipo_suportado(tipo[1], no)
            self.tipo_suportado(tipo[2], no)
            return tipo
        if nome == "usuario":
            corpo = self.corpo_tipo(tipo)
            dono = self._modulo_do_tipo(tipo)
            if corpo[0] == "registro":
                for _, ref in corpo[1]:
                    self.tipo_suportado(self.tipo_ref(ref, dono), no)
            elif corpo[0] == "variantes":
                for _, args in corpo[1]:
                    for ref in args:
                        self.tipo_suportado(
                            self.tipo_ref(ref, dono), no)
            elif corpo[0] == "distinto":
                self.tipo_suportado(self.tipo_ref(corpo[1], dono), no)
            return tipo
        self.fora(f"tipo {A.nome_tipo(tipo)} no gerador nativo "
                  "(subconjunto nativo: Inteiro, Lógico, Texto, "
                  "Decimal, Flutuante, Unidade, Lista, Mapa, "
                  "Conjunto, Resultado, Opcional, Intervalo, "
                  "Grade, Octetos, Cor, Gradiente, Parada, Ponto, "
                  "Vetor, Transformação, Imagem, Ruído, registro, "
                  "variantes, distinto)", no)

    def nome_c_tipo(self, tipo):
        tipo = self.tipo_suportado(tipo)
        if tipo in self.tipos_c:
            return self.tipos_c[tipo]
        base = {"Inteiro": "int64_t", "Lógico": "bool", "Texto": "AprTexto",
                "Decimal": "AprDecimal", "Flutuante": "double",
                "Unidade": "int64_t", "Intervalo": "AprIntervalo",
                "Octetos": "AprOctetos", "Cor": "AprCor",
                "Gradiente": "AprGradiente", "Parada": "AprParada",
                "Ponto": "AprPonto", "Vetor": "AprVetor",
                "Transformação": "AprTransformacao",
                "Imagem": "AprImagem", "Ruído": "AprRuido",
                "Mistura": "AprMistura", "Luz": "AprLuz",
                "Material": "AprMaterial", "Ponto3": "AprPonto3",
                "Vetor3": "AprVetor3", "Textura": "AprTextura",
                "Superfície": "AprSuperficie", "Forma": "AprForma3",
                "Luz3": "AprLuz3", "Câmera": "AprCamera",
                "Cena": "AprCena", "Vídeo": "AprVideo", "Fonte": "AprFonte",
                "MontadorDeImagem": "AprMontador",
                "BibliotecaEstrangeira": "AprBibliotecaEstrangeira",
                "FunçãoEstrangeira": "AprFuncaoEstrangeira",
                "ValorEstrangeiro": "AprValorEstrangeiro"}
        if tipo[0] in base:
            return base[tipo[0]]
        if tipo[0] == "capacidade":
            # Diário: marcador sem estado; Argumentos: a própria
            # lista; Aleatório/arquivos: estado com contagem
            if tipo[1] == "Argumentos":
                return "AprListaTexto"
            if tipo[1] == "Aleatório":
                return "AprAleatorio"
            if tipo[1] in ("LeituraDeArquivos",
                           "EscritaDeArquivos"):
                return "AprArquivos"
            if tipo[1] == "Estrangeiras":
                return "AprEstrangeiras"
            return "int64_t"
        nome = "AprT_" + _ident(A.nome_tipo(tipo).replace("<", "_")
                                 .replace(">", "").replace(", ", "_")) \
            + self._sufixo_modulos(tipo)
        if nome in self.definicoes or nome in self.tipos_c.values():
            self.contador += 1
            nome = f"{nome}_{self.contador}"
        self.tipos_c[tipo] = nome
        self.definicoes[nome] = None  # reserva contra recursão
        deps = set()
        if tipo[0] == "Lista":
            # fatia 8: tronco-DNA — galhos selados compartilhados,
            # selos e inícios no tronco, receita de construção.
            # Elemento atrás de ponteiro no galho/receita: sem
            # dependência por valor (recursão atrás de Lista vale).
            elem = self.nome_c_tipo(tipo[1])
            if tipo[1][0] == "usuario" and \
                    self.corpo_tipo(tipo[1])[0] == "distinto":
                self._dep_valor(deps, tipo[1])
            definicao = (
                f"typedef struct {nome} {nome};\n"
                f"typedef struct {{ {elem} *itens; int64_t quantidade; "
                f"uint64_t selo; bool selado; AprSetor *setor; "
                f"int64_t *referencias; }} "
                f"{nome}_Galho;\n"
                f"typedef struct {{ int64_t *referencias; "
                f"int64_t qtd; {nome}_Galho "
                f"*galhos[APR_GALHOS_POR_BLOCO]; }} {nome}_Bloco;\n"
                f"typedef struct {nome}_Receita {nome}_Receita;\n"
                f"struct {nome} {{ {nome}_Bloco **galhos; "
                f"int64_t quantidade; int64_t galhos_qtd; "
                f"uint64_t selo; {nome}_Receita *receita; "
                f"{elem} *plano; int64_t capacidade; "
                f"AprBilhete bilhete; "
                f"int64_t *referencias; bool plano_liberavel; }};\n"
                f"typedef struct {{ {elem} *itens; "
                f"int64_t quantidade; int64_t capacidade; "
                f"AprSetor *setor; AprBilhete bilhete; }} "
                f"{nome}_Montador;\n"
                f"struct {nome}_Receita {{ int operacao; {nome} anterior; "
                f"{elem} *item; {elem} *origem; "
                f"int64_t origem_qtd; }};")
        elif tipo[0] == "Grade":
            # fatia 15B: grade é largura × altura + dados Lista<T>
            # em ordem de leitura; posse/contagem é a da lista
            lista_dados = A.T("Lista", tipo[1])
            dados_c = self.nome_c_tipo(lista_dados)
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ int64_t largura; "
                         f"int64_t altura; {dados_c} dados; }};")
            self._dep_valor(deps, lista_dados)
        elif tipo[0] == "Conjunto":
            elem = self.nome_c_tipo(tipo[1])
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ {elem} *itens; "
                         f"int64_t quantidade; "
                         f"int64_t *referencias; }};")
        elif tipo[0] == "Mapa":
            chave_c = self.nome_c_tipo(tipo[1])
            valor_c = self.nome_c_tipo(tipo[2])
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ struct {{ {chave_c} chave; "
                         f"{valor_c} valor; }} *itens; "
                         f"int64_t quantidade; "
                         f"int64_t *referencias; }};")
            self._dep_valor(deps, tipo[1])
            self._dep_valor(deps, tipo[2])
        elif tipo[0] in ("Opcional", "Resultado"):
            if tipo[0] == "Opcional":
                variantes = [("Algum", [tipo[1]]), ("Nenhum", [])]
            else:
                variantes = [("Certo", [tipo[1]]), ("Erro", [tipo[2]])]
            definicao = self._definicao_variantes(nome, variantes, deps)
        elif tipo[0] == "usuario":
            corpo = self.corpo_tipo(tipo)
            dono = self._modulo_do_tipo(tipo)
            if corpo[0] == "registro":
                campos = []
                for campo, ct in self.campos_tipo(tipo):
                    campos.append(f"    {self.nome_c_tipo(ct)} "
                                  f"{_ident(campo)};")
                    self._dep_valor(deps, ct)
                definicao = (f"typedef struct {nome} {nome};\n"
                             f"struct {nome} {{\n" + "\n".join(campos) +
                             "\n};")
            elif corpo[0] == "variantes":
                variantes = [(v, [self.tipo_ref(a, dono)
                                  for a in args])
                             for v, args in corpo[1]]
                definicao = self._definicao_variantes(nome, variantes, deps)
            else:  # distinto: mesmo C do tipo interno
                interno = self.tipo_ref(corpo[1], dono)
                definicao = (f"typedef {self.nome_c_tipo(interno)} {nome};")
                self._dep_valor(deps, interno)
        self.definicoes[nome] = definicao
        self.dependencias[nome] = deps
        return nome

    def _dep_valor(self, deps, tipo):
        # contêiner também é struct por valor no campo: Pedido com
        # Lista<Item> exige a definição da lista antes (fatia 6).
        # O elemento da lista fica atrás de ponteiro e não entra.
        nome = self.nome_c_tipo(tipo)
        if nome.startswith("AprT_"):
            deps.add(nome)

    def _definicao_variantes(self, nome, variantes, deps):
        partes = [f"typedef struct {nome} {nome};",
                  f"struct {nome} {{ int64_t marca; union {{"]
        for variante, args in variantes:
            campo = _ident(variante)
            if not args:
                partes.append(f"    int64_t {campo};")
            elif len(args) == 1:
                partes.append(f"    {self.nome_c_tipo(args[0])} {campo};")
                self._dep_valor(deps, args[0])
            else:
                dentro = "; ".join(
                    f"{self.nome_c_tipo(a)} _{i}" for i, a in enumerate(args))
                partes.append(f"    struct {{ {dentro}; }} {campo};")
                for a in args:
                    self._dep_valor(deps, a)
        partes.append("} u; };")
        return "\n".join(partes)

    def variantes_de(self, tipo):
        """[(construtor, [tipos])] de variantes/Opcional/Resultado."""
        if tipo[0] == "Opcional":
            return [("Algum", [tipo[1]]), ("Nenhum", [])]
        if tipo[0] == "Resultado":
            return [("Certo", [tipo[1]]), ("Erro", [tipo[2]])]
        corpo = self.corpo_tipo(tipo)
        dono = self._modulo_do_tipo(tipo)
        return [(v, [self.tipo_ref(a, dono) for a in args])
                for v, args in corpo[1]]

    def marca(self, tipo, construtor):
        for i, (v, _) in enumerate(self.variantes_de(tipo)):
            if v == construtor:
                return i
        self.fora(f"construtor {construtor} fora de {A.nome_tipo(tipo)}")

    def construtor_c(self, tipo, construtor, args_c):
        nome_c = self.nome_c_tipo(tipo)
        marca = self.marca(tipo, construtor)
        campo = _ident(construtor)
        if not args_c:
            return f"({nome_c}){{.marca = {marca}}}"
        if len(args_c) == 1:
            return (f"({nome_c}){{.marca = {marca}, "
                    f".u.{campo} = {args_c[0]}}}")
        dentro = ", ".join(f"._ {i} = {a}".replace("._ ", "._")
                           for i, a in enumerate(args_c))
        return (f"({nome_c}){{.marca = {marca}, "
                f".u.{campo} = {{{dentro}}}}}")


    # ---------- fatia 8: selo e ajudantes arborizados ----------
    def prefixo_arb(self, tipo_lista):
        import re as _re
        partes = _re.split(r"[<, >]+", A.nome_tipo(tipo_lista))
        return "apr_arb_" + "_".join(_ident(parte)
                                     for parte in partes if parte) \
            + self._sufixo_modulos(tipo_lista)

    def selo_fn(self, tipo):
        tipo = self.tipo_suportado(tipo)
        base = {"Inteiro": "apr_selo_inteiro", "Texto": "apr_selo_texto",
                "Decimal": "apr_selo_decimal",
                "Flutuante": "apr_selo_flutuante",
                "Lógico": "apr_selo_logico",
                "Unidade": "apr_selo_unidade",
                "Intervalo": "apr_selo_intervalo",
                "Octetos": "apr_selo_octetos",
                "Cor": "apr_selo_cor",
                "Gradiente": "apr_selo_gradiente",
                "Parada": "apr_selo_parada",
                "Ponto": "apr_selo_ponto",
                "Vetor": "apr_selo_vetor",
                "Transformação": "apr_selo_transformacao",
                "Imagem": "apr_selo_imagem",
                "Ruído": "apr_selo_ruido",
                "Mistura": "apr_selo_mistura_valor",
                "Luz": "apr_selo_luz",
                "Material": "apr_selo_material",
                "Ponto3": "apr_selo_ponto3",
                "Vetor3": "apr_selo_vetor3",
                "Textura": "apr_selo_textura",
                "Superfície": "apr_selo_superficie",
                "Forma": "apr_selo_forma3",
                "Luz3": "apr_selo_luz3",
                "Câmera": "apr_selo_camera",
                "Cena": "apr_selo_cena", "Vídeo": "apr_selo_video",
                "Fonte": "apr_selo_fonte",
                "MontadorDeImagem": "apr_selo_montador",
                "BibliotecaEstrangeira":
                    "apr_selo_biblioteca_estrangeira",
                "FunçãoEstrangeira": "apr_selo_funcao_estrangeira",
                "ValorEstrangeiro": "apr_selo_valor_estrangeiro"}
        if tipo[0] in base:
            return base[tipo[0]]
        if tipo in self.selos:
            return self.selos[tipo]
        nome = "apr_selo_" + _ident(
            A.nome_tipo(tipo).replace("<", "_").replace(">", "")
            .replace(", ", "_")) + self._sufixo_modulos(tipo)
        if nome in self.selos.values():
            self.contador += 1
            nome = f"{nome}_{self.contador}"
        self.selos[tipo] = nome
        return nome

    def corpo_selo(self, tipo):
        nome = self.selo_fn(tipo)
        c = self.nome_c_tipo(tipo)
        cab = f"static uint64_t {nome}({c} v)"
        if tipo[0] == "Lista":
            corpo = (f"return {self.prefixo_arb(tipo)}_selo_lista(v);"
                     if tipo != A.T("Lista", A.T("Texto")) else
                     "return apr_arb_Lista_Texto_selo_lista(v);")
        elif tipo[0] == "Grade":
            corpo = ("uint64_t selo = apr_selo_mistura(APR_SELO_BASE, "
                     "(uint64_t)v.largura);\n"
                     "    selo = apr_selo_mistura(selo, "
                     "(uint64_t)v.altura);\n"
                     f"    return apr_selo_mistura(selo, "
                     f"{self.selo_fn(A.T('Lista', tipo[1]))}(v.dados));")
        elif tipo[0] == "Mapa":
            corpo = ("uint64_t selo = apr_selo_mistura(APR_SELO_BASE, "
                     "(uint64_t)v.quantidade);\n"
                     "    for (int64_t i = 0; i < v.quantidade; i++) {\n"
                     f"        selo = apr_selo_mistura(selo, "
                     f"{self.selo_fn(tipo[1])}(v.itens[i].chave));\n"
                     f"        selo = apr_selo_mistura(selo, "
                     f"{self.selo_fn(tipo[2])}(v.itens[i].valor));\n"
                     "    }\n    return selo;")
        elif tipo[0] == "Grade":
            # fatia 15B: grade é largura × altura + dados Lista<T>
            # em ordem de leitura; posse/contagem é a da lista
            lista_dados = A.T("Lista", tipo[1])
            dados_c = self.nome_c_tipo(lista_dados)
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ int64_t largura; "
                         f"int64_t altura; {dados_c} dados; }};")
            self._dep_valor(deps, lista_dados)
        elif tipo[0] == "Conjunto":
            corpo = ("uint64_t selo = apr_selo_mistura(APR_SELO_BASE, "
                     "(uint64_t)v.quantidade);\n"
                     "    for (int64_t i = 0; i < v.quantidade; i++)\n"
                     f"        selo = apr_selo_mistura(selo, "
                     f"{self.selo_fn(tipo[1])}(v.itens[i]));\n"
                     "    return selo;")
        elif tipo[0] == "capacidade":
            corpo = "(void)v; return APR_SELO_BASE;"
        elif tipo[0] == "usuario" and \
                self.corpo_tipo(tipo)[0] == "registro":
            linhas = ["uint64_t selo = APR_SELO_BASE;"]
            for campo, ct in self.campos_tipo(tipo):
                linhas.append(
                    f"selo = apr_selo_mistura(selo, "
                    f"{self.selo_fn(ct)}(v.{_ident(campo)}));")
            linhas.append("return selo;")
            corpo = "\n    ".join(linhas)
        elif tipo[0] == "usuario" and \
                self.corpo_tipo(tipo)[0] == "distinto":
            interno = self.interno_tipo(tipo)
            corpo = f"return {self.selo_fn(interno)}(v);"
        else:  # variantes / Opcional / Resultado
            casos = []
            for i, (v, args) in enumerate(self.variantes_de(tipo)):
                campo = _ident(v)
                expr = f"apr_selo_mistura(APR_SELO_BASE, {i})"
                if len(args) == 1:
                    expr = (f"apr_selo_mistura({expr}, "
                            f"{self.selo_fn(args[0])}(v.u.{campo}))")
                else:
                    for j, a in enumerate(args):
                        expr = (f"apr_selo_mistura({expr}, "
                                f"{self.selo_fn(a)}(v.u.{campo}._{j}))")
                casos.append(f"    case {i}: return {expr};")
            corpo = ("switch (v.marca) {\n" + "\n".join(casos) +
                     "\n    }\n    return APR_SELO_BASE;")
        return f"{cab} {{\n    {corpo}\n}}"

    def corpo_ajudantes_lista(self, tipo):
        """Ajudantes do tronco-DNA para Lista<T> (fatia 8).
        Lista<Texto> já vem no preâmbulo com o mesmo desenho."""
        if tipo == A.T("Lista", A.T("Texto")):
            return ""
        lista_c = self.nome_c_tipo(tipo)
        elem_c = self.nome_c_tipo(tipo[1])
        texto = _MODELO_AJUDANTES_LISTA
        return (texto.replace("__LISTA__", lista_c)
                .replace("__BLOCO__", lista_c + "_Bloco")
                .replace("__GALHO__", lista_c + "_Galho")
                .replace("__RECEITA__", lista_c + "_Receita")
                .replace("__PREFIXO__", self.prefixo_arb(tipo))
                .replace("__SELO_ELEM__", self.selo_fn(tipo[1]))
                .replace("__RETER_ELEM__", self.reter_fn(tipo[1]))
                .replace("__SOLTAR_ELEM__", self.soltar_fn(tipo[1]))
                .replace("__MONTADOR_PREFIXO__",
                         self.prefixo_arb(tipo) + "_montador")
                .replace("__MONTADOR__", lista_c + "_Montador")
                .replace("__ELEM__", elem_c))

    # ---------- fatia 13: posse e contagem por versão ----------
    def contem_colecao(self, tipo, vistos=None):
        tipo = self._canon(tipo)
        if tipo[0] in ("Texto", "Lista", "Mapa", "Conjunto",
                       "Grade", "Octetos", "Imagem", "Gradiente",
                       "MontadorDeImagem", "Cena", "Vídeo", "Fonte",
                       "BibliotecaEstrangeira",
                       "FunçãoEstrangeira", "ValorEstrangeiro"):
            return True
        if tipo[0] == "capacidade":
            return tipo[1] in ("Argumentos", "Aleatório",
                               "LeituraDeArquivos",
                               "EscritaDeArquivos", "Estrangeiras")
        if tipo[0] in ("Opcional", "Resultado"):
            return any(self.contem_colecao(t, vistos)
                       for t in tipo[1:])
        if tipo[0] == "usuario":
            vistos = vistos or set()
            if tipo in vistos:
                return False
            vistos = vistos | {tipo}
            corpo = self.corpo_tipo(tipo)
            dono = self._modulo_do_tipo(tipo)
            if corpo[0] == "registro":
                return any(self.contem_colecao(ct, vistos)
                           for _, ct in self.campos_tipo(tipo))
            if corpo[0] == "variantes":
                return any(self.contem_colecao(
                    self.tipo_ref(a, dono), vistos)
                    for _, args in corpo[1] for a in args)
            return self.contem_colecao(self.interno_tipo(tipo), vistos)
        return False

    def reter_fn(self, tipo):
        tipo = A.resolve(tipo, {})
        base = {"Inteiro": "apr_reter_inteiro",
                "Lógico": "apr_reter_logico",
                "Unidade": "apr_reter_unidade",
                "Decimal": "apr_reter_decimal",
                "Flutuante": "apr_reter_flutuante",
                "Intervalo": "apr_reter_intervalo",
                "Texto": "apr_texto_reter",
                "Octetos": "apr_reter_octetos",
                "Cor": "apr_reter_cor",
                "Gradiente": "apr_reter_gradiente",
                "Parada": "apr_reter_parada",
                "Ponto": "apr_reter_ponto",
                "Vetor": "apr_reter_vetor",
                "Transformação": "apr_reter_transformacao",
                "Imagem": "apr_reter_imagem",
                "Ruído": "apr_reter_ruido",
                "Mistura": "apr_reter_mistura",
                "Luz": "apr_reter_luz",
                "Material": "apr_reter_material",
                "Ponto3": "apr_reter_ponto3",
                "Vetor3": "apr_reter_vetor3",
                "Textura": "apr_reter_textura",
                "Superfície": "apr_reter_superficie",
                "Forma": "apr_reter_forma3",
                "Luz3": "apr_reter_luz3",
                "Câmera": "apr_reter_camera",
                "Cena": "apr_reter_cena", "Vídeo": "apr_reter_video",
                "Fonte": "apr_reter_fonte",
                "MontadorDeImagem": "apr_reter_montador",
                "BibliotecaEstrangeira":
                    "apr_reter_biblioteca_estrangeira",
                "FunçãoEstrangeira": "apr_reter_funcao_estrangeira",
                "ValorEstrangeiro": "apr_reter_valor_estrangeiro"}
        if tipo[0] in base:
            return base[tipo[0]]
        if tipo[0] == "Lista":
            return self.prefixo_arb(tipo) + "_reter"
        if tipo[0] == "capacidade":
            return {"Argumentos": "apr_arb_Lista_Texto_reter",
                    "Aleatório": "apr_reter_aleatorio",
                    "LeituraDeArquivos": "apr_reter_arquivos",
                    "EscritaDeArquivos": "apr_reter_arquivos",
                    "Estrangeiras": "apr_reter_estrangeiras",
                    }.get(tipo[1], "apr_reter_inteiro")
        if tipo not in self.retencoes:
            sufixo = _ident(A.nome_tipo(tipo).replace("<", "_")
                            .replace(">", "").replace(", ", "_")) \
                + self._sufixo_modulos(tipo)
            nome = "apr_reter_" + sufixo
            if nome in [r for r, _ in self.retencoes.values()]:
                self.contador += 1
                nome = f"{nome}_{self.contador}"
            self.retencoes[tipo] = (nome, "apr_soltar_" + sufixo
                                    if nome == "apr_reter_" + sufixo
                                    else nome.replace("apr_reter_",
                                                      "apr_soltar_"))
        return self.retencoes[tipo][0]

    def soltar_fn(self, tipo):
        tipo = A.resolve(tipo, {})
        base = {"Inteiro": "apr_soltar_inteiro",
                "Lógico": "apr_soltar_logico",
                "Unidade": "apr_soltar_unidade",
                "Decimal": "apr_soltar_decimal",
                "Flutuante": "apr_soltar_flutuante",
                "Intervalo": "apr_soltar_intervalo",
                "Texto": "apr_texto_soltar",
                "Octetos": "apr_soltar_octetos",
                "Cor": "apr_soltar_cor",
                "Gradiente": "apr_soltar_gradiente",
                "Parada": "apr_soltar_parada",
                "Ponto": "apr_soltar_ponto",
                "Vetor": "apr_soltar_vetor",
                "Transformação": "apr_soltar_transformacao",
                "Imagem": "apr_soltar_imagem",
                "Ruído": "apr_soltar_ruido",
                "Mistura": "apr_soltar_mistura",
                "Luz": "apr_soltar_luz",
                "Material": "apr_soltar_material",
                "Ponto3": "apr_soltar_ponto3",
                "Vetor3": "apr_soltar_vetor3",
                "Textura": "apr_soltar_textura",
                "Superfície": "apr_soltar_superficie",
                "Forma": "apr_soltar_forma3",
                "Luz3": "apr_soltar_luz3",
                "Câmera": "apr_soltar_camera",
                "Cena": "apr_soltar_cena", "Vídeo": "apr_soltar_video",
                "Fonte": "apr_soltar_fonte",
                "MontadorDeImagem": "apr_soltar_montador",
                "BibliotecaEstrangeira":
                    "apr_soltar_biblioteca_estrangeira",
                "FunçãoEstrangeira": "apr_soltar_funcao_estrangeira",
                "ValorEstrangeiro": "apr_soltar_valor_estrangeiro"}
        if tipo[0] in base:
            return base[tipo[0]]
        if tipo[0] == "Lista":
            return self.prefixo_arb(tipo) + "_soltar"
        if tipo[0] == "capacidade":
            return {"Argumentos": "apr_arb_Lista_Texto_soltar",
                    "Aleatório": "apr_soltar_aleatorio",
                    "LeituraDeArquivos": "apr_soltar_arquivos",
                    "EscritaDeArquivos": "apr_soltar_arquivos",
                    "Estrangeiras": "apr_soltar_estrangeiras",
                    }.get(tipo[1], "apr_soltar_inteiro")
        self.reter_fn(tipo)
        return self.retencoes[tipo][1]

    def galho_soltar_fn(self, tipo_lista):
        return self.prefixo_arb(tipo_lista) + "_galho_soltar"

    def reter_codigo(self, tipo, codigo):
        if self.perfil != "arvore" or not self.contem_colecao(tipo):
            return codigo
        return f"{self.reter_fn(tipo)}({codigo})"

    def soltar_codigo(self, tipo, codigo):
        if self.perfil != "arvore" or not self.contem_colecao(tipo):
            return ""
        return f"{self.soltar_fn(tipo)}({codigo}); "

    def soltar_caixa_fn(self, tipo):
        if tipo not in self.caixas:
            sufixo = _ident(A.nome_tipo(tipo).replace("<", "_")
                            .replace(">", "").replace(", ", "_")) \
                + self._sufixo_modulos(tipo)
            nome = "apr_soltar_caixa_" + sufixo
            if nome in self.caixas.values():
                self.contador += 1
                nome = f"{nome}_{self.contador}"
            self.caixas[tipo] = nome
        return self.caixas[tipo]

    def corpo_retencao(self, tipo):
        reter, soltar = self.retencoes[tipo]
        c = self.nome_c_tipo(tipo)
        if tipo[0] == "Grade":
            lista_dados = A.T("Lista", tipo[1])
            corpo_reter = (f"v.dados = {self.reter_fn(lista_dados)}"
                           f"(v.dados);\n    return v;")
            corpo_soltar = f"{self.soltar_fn(lista_dados)}(v.dados);"
        elif tipo[0] == "Mapa":
            chave, valor = tipo[1], tipo[2]
            corpo_reter = ("if (v.referencias) (*v.referencias)++;\n"
                           "    return v;")
            corpo_soltar = (
                "if (!v.referencias) return;\n"
                "    if (--(*v.referencias) > 0) return;\n"
                "    for (int64_t i = 0; i < v.quantidade; i++) {\n"
                f"        {self.soltar_fn(chave)}(v.itens[i].chave);\n"
                f"        {self.soltar_fn(valor)}(v.itens[i].valor);\n"
                "    }\n"
                "    apr_libera_versao(v.itens);\n"
                "    apr_libera_versao(v.referencias);")
        elif tipo[0] == "Conjunto":
            elem = tipo[1]
            corpo_reter = ("if (v.referencias) (*v.referencias)++;\n"
                           "    return v;")
            corpo_soltar = (
                "if (!v.referencias) return;\n"
                "    if (--(*v.referencias) > 0) return;\n"
                "    for (int64_t i = 0; i < v.quantidade; i++)\n"
                f"        {self.soltar_fn(elem)}(v.itens[i]);\n"
                "    apr_libera_versao(v.itens);\n"
                "    apr_libera_versao(v.referencias);")
        elif tipo[0] == "usuario" and \
                self.corpo_tipo(tipo)[0] == "registro":
            linhas_r, linhas_s = [], []
            for campo, ct in self.campos_tipo(tipo):
                linhas_r.append(
                    f"v.{_ident(campo)} = "
                    f"{self.reter_fn(ct)}(v.{_ident(campo)});")
                linhas_s.append(
                    f"{self.soltar_fn(ct)}(v.{_ident(campo)});")
            corpo_reter = "\n    ".join(linhas_r + ["return v;"])
            corpo_soltar = "\n    ".join(linhas_s) or "(void)v;"
        elif tipo[0] == "usuario" and \
                self.corpo_tipo(tipo)[0] == "distinto":
            interno = self.interno_tipo(tipo)
            corpo_reter = f"return {self.reter_fn(interno)}(v);"
            corpo_soltar = f"{self.soltar_fn(interno)}(v);"
        else:  # variantes / Opcional / Resultado
            casos_r, casos_s = [], []
            for i, (v, args) in enumerate(self.variantes_de(tipo)):
                campo = _ident(v)
                if not args:
                    casos_r.append(f"    case {i}: break;")
                    casos_s.append(f"    case {i}: break;")
                elif len(args) == 1:
                    casos_r.append(
                        f"    case {i}: v.u.{campo} = "
                        f"{self.reter_fn(args[0])}(v.u.{campo}); break;")
                    casos_s.append(
                        f"    case {i}: "
                        f"{self.soltar_fn(args[0])}(v.u.{campo}); break;")
                else:
                    ret = " ".join(
                        f"v.u.{campo}._{j} = "
                        f"{self.reter_fn(a)}(v.u.{campo}._{j});"
                        for j, a in enumerate(args))
                    sol = " ".join(
                        f"{self.soltar_fn(a)}(v.u.{campo}._{j});"
                        for j, a in enumerate(args))
                    casos_r.append(f"    case {i}: {ret} break;")
                    casos_s.append(f"    case {i}: {sol} break;")
            corpo_reter = ("switch (v.marca) {\n" +
                           "\n".join(casos_r) +
                           "\n    }\n    return v;")
            corpo_soltar = ("switch (v.marca) {\n" +
                            "\n".join(casos_s) + "\n    }")
        return (f"static {c} {reter}({c} v) {{\n    {corpo_reter}\n}}\n"
                f"static void {soltar}({c} v) {{\n    {corpo_soltar}\n}}")

    def _nome_c_escopo(self, nome):
        # chave marcada com \0 é temporário C já pronto (coleção/
        # item do para cada); nome Aprumo passa por _ident
        return nome[1:] if nome.startswith("\0") else _ident(nome)

    def soltar_escopos_codigo(self, desde=0):
        """Soltar quadros vivos de `desde` para dentro (retorno
        solta tudo; pare/continue soltam do item do laço para
        dentro, sem soltar a coleção)."""
        partes = []
        for quadro in reversed(self.escopos[desde:]):
            for nome, tipo in reversed(list(quadro.items())):
                partes.append(self.soltar_codigo(
                    tipo, self._nome_c_escopo(nome)))
        return "".join(partes)

    def _nomes_usados_em(self, no, usados):
        if isinstance(no, tuple):
            if no and no[0] == "nome":
                usados.add(no[3])
            for parte in no[1:]:
                self._nomes_usados_em(parte, usados)
        elif isinstance(no, list):
            for parte in no:
                self._nomes_usados_em(parte, usados)

    def busca_proxima_estacao(self, t, prefixo):
        """Mapa da linha (fatia 9): busca antecipada do próximo
        galho do roteiro (cabeçalho e itens) enquanto o atual é
        processado; selo no tronco confirma a passagem."""
        return (f"if (_g + APR_DISTANCIA_LINHA < {t}.galhos_qtd) {{ "
                f"apr_busca_antecipada({prefixo}_galho_em({t}, _g + "
                f"APR_DISTANCIA_LINHA)); "
                f"apr_busca_antecipada({prefixo}_galho_em({t}, _g + "
                f"APR_DISTANCIA_LINHA)->itens); }} ")

    def novo_cache(self):
        self.contador += 1
        nome = f"apr_cache_{self.contador}"
        self.caches.append(nome)
        return nome

    def selo_capturas(self, codigos, tipos):
        expr = "APR_SELO_BASE"
        for codigo, tipo in zip(codigos, tipos):
            expr = (f"apr_selo_mistura({expr}, "
                    f"{self.selo_fn(tipo)}({codigo}))")
        return expr

    def galho_igual_expr(self, tipo_elem, galho_a, galho_b):
        """Dúvida selo-contra-selo: conteúdo do galho confere?"""
        ig = self.igualdade(tipo_elem)
        return (f"({{ typeof({galho_a}) _ga = {galho_a}; "
                f"typeof({galho_b}) _gb = {galho_b}; "
                f"bool _igual = _ga->quantidade == _gb->quantidade; "
                f"for (int64_t _k = 0; _igual && "
                f"_k < _ga->quantidade; _k++) "
                f"_igual = {ig}(_ga->itens[_k], _gb->itens[_k]); "
                f"_igual; }})")

    def contem_lista(self, tipo, vistos=None):
        tipo = self._canon(tipo)
        if tipo[0] in ("Lista", "Grade"):
            return True
        if tipo[0] in ("Mapa",):
            return (self.contem_lista(tipo[1], vistos) or
                    self.contem_lista(tipo[2], vistos))
        if tipo[0] in ("Conjunto", "Opcional"):
            return self.contem_lista(tipo[1], vistos)
        if tipo[0] == "Resultado":
            return (self.contem_lista(tipo[1], vistos) or
                    self.contem_lista(tipo[2], vistos))
        if tipo[0] == "usuario":
            vistos = vistos or set()
            if tipo in vistos:
                return False
            vistos = vistos | {tipo}
            corpo = self.corpo_tipo(tipo)
            dono = self._modulo_do_tipo(tipo)
            if corpo[0] == "registro":
                return any(self.contem_lista(ct, vistos)
                           for _, ct in self.campos_tipo(tipo))
            if corpo[0] == "variantes":
                return any(self.contem_lista(
                    self.tipo_ref(a, dono), vistos)
                    for _, args in corpo[1] for a in args)
            return self.contem_lista(self.interno_tipo(tipo), vistos)
        return False

    # ---------- igualdade e mostra ----------
    def igualdade(self, tipo):
        tipo = self.tipo_suportado(tipo)
        if tipo in self.igualdades:
            return self.igualdades[tipo]
        nome = "apr_igual_" + _ident(A.nome_tipo(tipo).replace("<", "_")
                                      .replace(">", "")
                                      .replace(", ", "_")) \
            + self._sufixo_modulos(tipo)
        if nome in self.igualdades.values():
            self.contador += 1
            nome = f"{nome}_{self.contador}"
        self.igualdades[tipo] = nome
        return nome

    def corpo_igualdade(self, tipo):
        nome = self.igualdade(tipo)
        c = self.nome_c_tipo(tipo)
        cab = f"static bool {nome}({c} a, {c} b)"
        if tipo[0] in ("Inteiro", "Lógico", "Unidade", "Flutuante"):
            # Flutuante: igualdade IEEE (não-número != si mesmo,
            # -0 == 0), como no interpretador
            corpo = "return a == b;"
        elif tipo[0] == "Intervalo":
            corpo = ("return a.inicio == b.inicio && a.fim == b.fim && "
                     "a.passo == b.passo;")
        elif tipo[0] == "Grade":
            ig = self.igualdade(A.T("Lista", tipo[1]))
            corpo = ("return a.largura == b.largura && "
                     "a.altura == b.altura && "
                     f"{ig}(a.dados, b.dados);")
        elif tipo[0] == "Texto":
            corpo = "return apr_texto_igual(a, b);"
        elif tipo[0] == "Decimal":
            corpo = "return apr_compara_d(a, b) == 0;"
        elif tipo[0] == "Lista":
            ig = self.igualdade(tipo[1])
            corpo = ("if (a.quantidade != b.quantidade) return false;\n"
                     "    if (a.plano && a.plano == b.plano) return true;\n"
                     "    if (a.galhos == b.galhos && a.galhos) "
                     "return true;\n"
                     f"    if (a.plano || b.plano) {{\n"
                     f"        for (int64_t i = 0; i < a.quantidade; i++)\n"
                     f"            if (!{ig}({self.prefixo_arb(tipo)}_item_em(a, i), "
                     f"{self.prefixo_arb(tipo)}_item_em(b, i))) "
                     "return false;\n        return true;\n    }\n"
                     "    int64_t ga = 0, gb = 0, ia = 0, ib = 0;\n"
                     "    while (ga < a.galhos_qtd && gb < b.galhos_qtd) {\n"
                     "        if (ia == 0 && ga + APR_DISTANCIA_LINHA < "
                     "a.galhos_qtd) { apr_busca_antecipada("
                     f"{self.prefixo_arb(tipo)}_galho_em(a, ga + APR_DISTANCIA_LINHA)->itens); }}\n"
                     "        if (ib == 0 && gb + APR_DISTANCIA_LINHA < "
                     "b.galhos_qtd) { apr_busca_antecipada("
                     f"{self.prefixo_arb(tipo)}_galho_em(b, gb + APR_DISTANCIA_LINHA)->itens); }}\n"
                     f"        if (!{ig}({self.prefixo_arb(tipo)}_galho_em(a, ga)->itens[ia], "
                     f"{self.prefixo_arb(tipo)}_galho_em(b, gb)->itens[ib])) return false;\n"
                     f"        if (++ia == {self.prefixo_arb(tipo)}_galho_em(a, ga)->quantidade) "
                     "{ ga++; ia = 0; }\n"
                     f"        if (++ib == {self.prefixo_arb(tipo)}_galho_em(b, gb)->quantidade) "
                     "{ gb++; ib = 0; }\n"
                     "    }\n    return true;")
        elif tipo[0] == "Mapa":
            ig_chave = self.igualdade(tipo[1])
            ig_valor = self.igualdade(tipo[2])
            corpo = ("if (a.quantidade != b.quantidade) return false;\n"
                     "    for (int64_t i = 0; i < a.quantidade; i++) {\n"
                     "        bool achou = false;\n"
                     "        for (int64_t j = 0; j < b.quantidade; j++)\n"
                     f"            if ({ig_chave}(a.itens[i].chave, "
                     "b.itens[j].chave)) {\n"
                     f"                achou = {ig_valor}(a.itens[i].valor, "
                     "b.itens[j].valor); break; }\n"
                     "        if (!achou) return false;\n"
                     "    }\n    return true;")
        elif tipo[0] == "Grade":
            # fatia 15B: grade é largura × altura + dados Lista<T>
            # em ordem de leitura; posse/contagem é a da lista
            lista_dados = A.T("Lista", tipo[1])
            dados_c = self.nome_c_tipo(lista_dados)
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ int64_t largura; "
                         f"int64_t altura; {dados_c} dados; }};")
            self._dep_valor(deps, lista_dados)
        elif tipo[0] == "Conjunto":
            ig = self.igualdade(tipo[1])
            corpo = ("if (a.quantidade != b.quantidade) return false;\n"
                     "    for (int64_t i = 0; i < a.quantidade; i++) {\n"
                     "        bool achou = false;\n"
                     "        for (int64_t j = 0; j < b.quantidade; j++)\n"
                     f"            if ({ig}(a.itens[i], b.itens[j])) "
                     "{ achou = true; break; }\n"
                     "        if (!achou) return false;\n"
                     "    }\n    return true;")
        elif tipo[0] in ("Octetos", "Cor", "Gradiente", "Parada",
                         "Ponto", "Vetor", "Transformação",
                         "Imagem", "Ruído", "Mistura", "Luz",
                         "Material", "MontadorDeImagem", "Ponto3",
                         "Vetor3", "Textura", "Superfície", "Forma",
                         "Luz3", "Câmera", "Cena", "Vídeo", "Fonte",
                         "BibliotecaEstrangeira", "FunçãoEstrangeira",
                         "ValorEstrangeiro"):
            ajudante = {"Octetos": "apr_octetos_igual",
                        "Cor": "apr_cor_igual",
                        "Gradiente": "apr_gradiente_igual",
                        "Parada": "apr_parada_igual",
                        "Ponto": "apr_ponto_igual",
                        "Vetor": "apr_vetor_igual",
                        "Transformação": "apr_transformacao_igual",
                        "Imagem": "apr_imagem_igual",
                        "Ruído": "apr_ruido_igual",
                        "Mistura": "apr_mistura_igual",
                        "Luz": "apr_luz_igual",
                        "Material": "apr_material_igual",
                        "Ponto3": "apr_ponto3_igual",
                        "Vetor3": "apr_vetor3_igual",
                        "Textura": "apr_textura_igual",
                        "Superfície": "apr_superficie_igual",
                        "Forma": "apr_forma3_igual",
                        "Luz3": "apr_luz3_igual",
                        "Câmera": "apr_camera_igual",
                        "Cena": "apr_cena_igual", "Vídeo": "apr_video_igual",
                        "Fonte": "apr_fonte_igual",
                        "BibliotecaEstrangeira": "apr_biblioteca_igual",
                        "FunçãoEstrangeira":
                            "apr_funcao_estrangeira_igual",
                        "ValorEstrangeiro":
                            "apr_valor_estrangeiro_igual",
                        "MontadorDeImagem": "apr_montador_igual"}[tipo[0]]
            corpo = f"return {ajudante}(a, b);"
        elif tipo[0] == "usuario" and self.corpo_tipo(tipo)[0] == "registro":
            partes = []
            for campo, ct in self.campos_tipo(tipo):
                partes.append(f"{self.igualdade(ct)}(a.{_ident(campo)}, "
                              f"b.{_ident(campo)})")
            corpo = "return " + (" && ".join(partes) or "true") + ";"
        elif tipo[0] == "usuario" and self.corpo_tipo(tipo)[0] == "distinto":
            interno = self.interno_tipo(tipo)
            corpo = f"return {self.igualdade(interno)}(a, b);"
        else:  # variantes / Opcional / Resultado
            casos = []
            for i, (v, args) in enumerate(self.variantes_de(tipo)):
                campo = _ident(v)
                if not args:
                    cond = "true"
                elif len(args) == 1:
                    cond = (f"{self.igualdade(args[0])}(a.u.{campo}, "
                            f"b.u.{campo})")
                else:
                    cond = " && ".join(
                        f"{self.igualdade(a)}(a.u.{campo}._{j}, "
                        f"b.u.{campo}._{j})" for j, a in enumerate(args))
                casos.append(f"    case {i}: return {cond};")
            corpo = ("if (a.marca != b.marca) return false;\n"
                     "    switch (a.marca) {\n" + "\n".join(casos) +
                     "\n    }\n    return false;")
        return f"{cab} {{\n    {corpo}\n}}"

    def mostra(self, tipo):
        tipo = self.tipo_suportado(tipo)
        if tipo in self.mostras:
            return self.mostras[tipo]
        nome = "apr_mostra_" + _ident(A.nome_tipo(tipo).replace("<", "_")
                                       .replace(">", "")
                                       .replace(", ", "_")) \
            + self._sufixo_modulos(tipo)
        if nome in self.mostras.values():
            self.contador += 1
            nome = f"{nome}_{self.contador}"
        self.mostras[tipo] = nome
        return nome

    def corpo_mostra(self, tipo):
        nome = self.mostra(tipo)
        c = self.nome_c_tipo(tipo)
        cab = f"static AprTexto {nome}({c} v)"
        if tipo[0] == "Texto":
            corpo = "return apr_texto_reter(v);"
        elif tipo[0] == "Inteiro":
            corpo = "return apr_inteiro_para_texto(v);"
        elif tipo[0] == "Decimal":
            corpo = "return apr_decimal_para_texto(v);"
        elif tipo[0] == "Flutuante":
            corpo = "return apr_flutuante_para_texto(v);"
        elif tipo[0] == "Lógico":
            corpo = ('return v ? (AprTexto){"verdadeiro", 10} : '
                     '(AprTexto){"falso", 5};')
        elif tipo[0] == "Unidade":
            corpo = 'return (AprTexto){"unidade", 7};'
        elif tipo[0] == "Intervalo":
            corpo = (
                "AprTexto r = apr_concatena_soltando("
                "(AprTexto){\"Intervalo.\", 10}, "
                "apr_concatena_soltando("
                "(v.passo == 1 ? (AprTexto){\"de(\", 3} : "
                "(AprTexto){\"com_passo(\", 10}), "
                "apr_inteiro_para_texto(v.inicio)));\n"
                "    r = apr_concatena_soltando(r, (AprTexto){\", \", 2});\n"
                "    r = apr_concatena_soltando(r, "
                "apr_inteiro_para_texto(v.fim));\n"
                "    if (v.passo != 1) {\n"
                "        r = apr_concatena_soltando(r, "
                "(AprTexto){\", \", 2});\n"
                "        r = apr_concatena_soltando(r, "
                "apr_inteiro_para_texto(v.passo));\n    }\n"
                "    return apr_concatena_soltando(r, "
                "(AprTexto){\")\", 1});")
        elif tipo[0] == "Grade":
            m_dados = self.mostra(A.T("Lista", tipo[1]))
            corpo = (
                "AprTexto r = {\"Grade { largura: \", 17};\n"
                "    r = apr_concatena_soltando(r, "
                "apr_inteiro_para_texto(v.largura));\n"
                "    r = apr_concatena_soltando(r, "
                "(AprTexto){\", altura: \", 10});\n"
                "    r = apr_concatena_soltando(r, "
                "apr_inteiro_para_texto(v.altura));\n"
                "    r = apr_concatena_soltando(r, "
                "(AprTexto){\", dados: \", 9});\n"
                f"    r = apr_concatena_soltando(r, {m_dados}(v.dados));\n"
                "    return apr_concatena_soltando(r, "
                "(AprTexto){\" }\", 2});")
        elif tipo[0] == "Lista":
            m = self.mostra(tipo[1])
            corpo = ("AprTexto r = {\"[\", 1};\n"
                     "    int64_t i = 0;\n"
                     "    if (v.plano) {\n"
                     "        for (int64_t k = 0; k < v.quantidade; "
                     "k++, i++) {\n"
                     "            if (i) r = apr_concatena_soltando(r, "
                     "(AprTexto){\", \", 2});\n"
                     f"            r = apr_concatena_soltando(r, {m}(v.plano[k]));\n"
                     "        }\n"
                     "        return apr_concatena_soltando(r, "
                     "(AprTexto){\"]\", 1});\n    }\n"
                     "    for (int64_t g = 0; g < v.galhos_qtd; g++)\n"
                     "        for (int64_t k = 0; "
                     f"k < {self.prefixo_arb(tipo)}_galho_em(v, g)->quantidade; k++, i++) {{\n"
                     "            if (i) r = apr_concatena_soltando(r, "
                     "(AprTexto){\", \", 2});\n"
                     f"            r = apr_concatena_soltando(r, "
                     f"{m}({self.prefixo_arb(tipo)}_galho_em(v, g)->itens[k]));\n"
                     "        }\n"
                     "    return apr_concatena_soltando(r, (AprTexto){\"]\", 1});")
        elif tipo[0] == "Mapa":
            m_chave = self.mostra(tipo[1])
            m_valor = self.mostra(tipo[2])
            corpo = ("AprTexto r = {\"[\", 1};\n"
                     "    for (int64_t i = 0; i < v.quantidade; i++) {\n"
                     "        if (i) r = apr_concatena_soltando(r, "
                     "(AprTexto){\", \", 2});\n"
                     f"        r = apr_concatena_soltando(r, {m_chave}(v.itens[i].chave));\n"
                     "        r = apr_concatena_soltando(r, (AprTexto){\" => \", 4});\n"
                     f"        r = apr_concatena_soltando(r, {m_valor}(v.itens[i].valor));\n"
                     "    }\n"
                     "    return apr_concatena_soltando(r, (AprTexto){\"]\", 1});")
        elif tipo[0] == "Grade":
            # fatia 15B: grade é largura × altura + dados Lista<T>
            # em ordem de leitura; posse/contagem é a da lista
            lista_dados = A.T("Lista", tipo[1])
            dados_c = self.nome_c_tipo(lista_dados)
            definicao = (f"typedef struct {nome} {nome};\n"
                         f"struct {nome} {{ int64_t largura; "
                         f"int64_t altura; {dados_c} dados; }};")
            self._dep_valor(deps, lista_dados)
        elif tipo[0] == "Conjunto":
            m = self.mostra(tipo[1])
            corpo = ("AprTexto r = {\"{\", 1};\n"
                     "    for (int64_t i = 0; i < v.quantidade; i++) {\n"
                     "        if (i) r = apr_concatena_soltando(r, "
                     "(AprTexto){\", \", 2});\n"
                     f"        r = apr_concatena_soltando(r, {m}(v.itens[i]));\n"
                     "    }\n"
                     "    return apr_concatena_soltando(r, (AprTexto){\"}\", 1});")
        elif tipo[0] in ("Octetos", "Cor", "Gradiente", "Parada",
                         "Ponto", "Vetor", "Transformação",
                         "Imagem", "Ruído", "Mistura", "Luz",
                         "Material", "MontadorDeImagem", "Ponto3",
                         "Vetor3", "Textura", "Superfície", "Forma",
                         "Luz3", "Câmera", "Cena", "Vídeo", "Fonte",
                         "BibliotecaEstrangeira", "FunçãoEstrangeira",
                         "ValorEstrangeiro"):
            ajudante = {"Octetos": "apr_octetos_mostra",
                        "Cor": "apr_cor_mostra",
                        "Gradiente": "apr_gradiente_mostra",
                        "Parada": "apr_parada_mostra",
                        "Ponto": "apr_ponto_mostra",
                        "Vetor": "apr_vetor_mostra",
                        "Transformação": "apr_transformacao_mostra",
                        "Imagem": "apr_imagem_mostra",
                        "Ruído": "apr_ruido_mostra",
                        "Mistura": "apr_mistura_mostra",
                        "Luz": "apr_luz_mostra",
                        "Material": "apr_material_mostra",
                        "Ponto3": "apr_ponto3_mostra",
                        "Vetor3": "apr_vetor3_mostra",
                        "Textura": "apr_textura_mostra",
                        "Superfície": "apr_superficie_mostra",
                        "Forma": "apr_forma3_mostra",
                        "Luz3": "apr_luz3_mostra",
                        "Câmera": "apr_camera_mostra",
                        "Cena": "apr_cena_mostra", "Vídeo": "apr_video_mostra",
                        "Fonte": "apr_fonte_mostra",
                        "BibliotecaEstrangeira": "apr_biblioteca_mostra",
                        "FunçãoEstrangeira":
                            "apr_funcao_estrangeira_mostra",
                        "ValorEstrangeiro":
                            "apr_valor_estrangeiro_mostra",
                        "MontadorDeImagem": "apr_montador_mostra"}[tipo[0]]
            corpo = f"return {ajudante}(v);"
        elif tipo[0] == "usuario" and self.corpo_tipo(tipo)[0] == "registro":
            partes = [f'AprTexto r = {{"{tipo[1]} {{ ", '
                      f'{len(tipo[1]) + 3}}};']
            for i, (campo, ct) in enumerate(self.campos_tipo(tipo)):
                if i:
                    partes.append('r = apr_concatena_soltando(r, (AprTexto){", ", 2});')
                partes.append(f'r = apr_concatena_soltando(r, '
                              f'(AprTexto){{"{campo}: ", {len(campo) + 2}}});')
                partes.append(f"r = apr_concatena_soltando(r, "
                              f"{self.mostra(ct)}(v.{_ident(campo)}));")
            partes.append('return apr_concatena_soltando(r, (AprTexto){" }", 2});')
            corpo = "\n    ".join(partes)
        elif tipo[0] == "usuario" and self.corpo_tipo(tipo)[0] == "distinto":
            interno = self.interno_tipo(tipo)
            corpo = (f'return apr_concatena_soltando((AprTexto){{"{tipo[1]}(", '
                     f'{len(tipo[1].encode()) + 1}}}, apr_concatena_soltando('
                     f'{self.mostra(interno)}(v), (AprTexto){{")", 1}}));')
        else:
            casos = []
            for i, (v, args) in enumerate(self.variantes_de(tipo)):
                campo = _ident(v)
                if not args:
                    expr = f'(AprTexto){{"{v}", {len(v.encode())}}}'
                elif len(args) == 1:
                    expr = (f'apr_concatena_soltando((AprTexto){{"{v}(", '
                            f'{len(v.encode()) + 1}}}, apr_concatena_soltando('
                            f'{self.mostra(args[0])}(v.u.{campo}), '
                            f'(AprTexto){{")", 1}}))')
                else:
                    expr = f'(AprTexto){{"{v}(", {len(v.encode()) + 1}}}'
                    for j, a in enumerate(args):
                        if j:
                            expr = (f'apr_concatena_soltando({expr}, '
                                    f'(AprTexto){{", ", 2}})')
                        expr = (f'apr_concatena_soltando({expr}, '
                                f'{self.mostra(a)}(v.u.{campo}._{j}))')
                    expr = f'apr_concatena_soltando({expr}, (AprTexto){{")", 1}})'
                casos.append(f"    case {i}: return {expr};")
            corpo = ("switch (v.marca) {\n" + "\n".join(casos) +
                     '\n    }\n    return (AprTexto){"?", 1};')
        return f"{cab} {{\n    {corpo}\n}}"

    # ---------- expressões ----------
    def temp(self):
        self.contador += 1
        return f"_t{self.contador}"

    def tipo_constante(self, nome, modulo=None):
        dono = self._dono(nome, modulo)
        item = dono.constantes[nome]
        if len(item) > 7:
            return self._canon(item[7], dono)
        anot = item[5]
        return self.tipo_ref(anot, dono) if anot else None

    def expr(self, no, env, esperado=None, retorno_fn=None):
        """(código C, tipo) com posse: o resultado é referência
        própria de quem chama (fatia 13) — guardar transfere,
        descartar solta, copiar de nome retém. Perfil rápido não
        emite contagem nenhuma."""
        if esperado is not None:
            esperado = self._canon(esperado)
        if retorno_fn is not None:
            retorno_fn = self._canon(retorno_fn)
        codigo, tipo = self._expr(no, env, esperado, retorno_fn)
        if no[0] == "nome":
            codigo = self.reter_codigo(tipo, codigo)
        return codigo, tipo

    def _expr(self, no, env, esperado=None, retorno_fn=None):
        """(código C, tipo). env: nome -> tipo."""
        tipo_no = no[0]
        if tipo_no == "literal":
            # número com escala que cabe em Inteiro, mas o contexto
            # pede Decimal: gera Decimal de 128 bits
            if len(no) > 5 and esperado == A.T("Decimal") and \
                    no[3] == "Inteiro":
                return self.decimal_literal(no[5][3], no), A.T("Decimal")
            tipo = A.T(no[3])
            if tipo[0] == "Texto":
                return _c_texto_literal(no[4]), tipo
            if tipo[0] == "Inteiro":
                v = no[4]
                return (f"INT64_C({v})" if v != INT_MIN
                        else "INT64_MIN"), tipo
            if tipo[0] == "Lógico":
                return ("true" if no[4] else "false"), tipo
            if tipo[0] == "Unidade":
                return "0", tipo
            if tipo[0] == "Decimal":
                return self.decimal_literal(no[4], no), tipo
            if tipo[0] == "Flutuante":
                v = no[4]
                if math.isinf(v):
                    return ("INFINITY" if v > 0 else "-INFINITY"), tipo
                return repr(v), tipo
            self.fora(f"literal {tipo[0]} no gerador nativo", no)
        if tipo_no == "nome":
            nome = no[3]
            if nome in env:
                return _ident(nome), env[nome]
            if nome in self.m.constantes:
                dono = self._dono(nome)
                tipo = self.tipo_constante(nome)
                nome_c = self.nome_c_constante(dono, nome)
                if self.contem_lista(tipo):
                    return f"{nome_c}()", tipo
                return nome_c, tipo
            if nome in self.m.funcoes:
                self.fora(f"função '{nome}' como valor (nativo só aceita "
                          "função anônima ou nomeada direto em método de "
                          "lista)", no)
            # construtor de variante sem conteúdo
            tipo = esperado
            if tipo is None:
                donos = [self._canon(("usuario", n))
                         for n, (corpo, _) in self.m.tipos.items()
                         if corpo[0] == "variantes" and
                         any(v == nome for v, _ in corpo[1])]
                if len(donos) != 1:
                    self.fora(f"construtor '{nome}' sem tipo esperado "
                              "conhecido no gerador", no)
                tipo = donos[0]
            return self.construtor_c(tipo, nome, []), tipo
        if tipo_no == "chamada":
            return self.chamada(no, env, esperado, retorno_fn)
        if tipo_no == "campo":
            base = no[3]
            if base[0] == "nome" and base[3][:1].isupper() and \
               base[3] not in env:
                tipo = self._canon(("usuario", base[3]))
                return self.construtor_c(tipo, no[4], []), tipo
            codigo, tipo_base = self.expr(base, env, None, retorno_fn)
            campos_nucleo = {
                "Cor": {"vermelho": ("vermelho", A.T("Inteiro")),
                        "verde": ("verde", A.T("Inteiro")),
                        "azul": ("azul", A.T("Inteiro")),
                        "alfa": ("alfa", A.T("Inteiro"))},
                "Ponto": {"x": ("x", A.T("Flutuante")),
                          "y": ("y", A.T("Flutuante"))},
                "Vetor": {"x": ("x", A.T("Flutuante")),
                          "y": ("y", A.T("Flutuante"))},
                "Parada": {"posição": ("posicao", A.T("Flutuante")),
                           "cor": ("cor", A.T("Cor"))},
                "Luz": {"direção": ("direcao", A.T("Vetor")),
                        "cor": ("cor", A.T("Cor")),
                        "intensidade": ("intensidade",
                                        A.T("Flutuante"))},
                "Material": {
                    "cor_base": ("cor_base", A.T("Cor")),
                    "rugosidade": ("rugosidade", A.T("Flutuante")),
                    "metalicidade": ("metalicidade",
                                     A.T("Flutuante")),
                    "relevo": ("relevo", A.T("Flutuante")),
                    "iridescência": ("iridescencia",
                                     A.T("Flutuante")),
                    "transmissão": ("transmissao",
                                    A.T("Flutuante")),
                    "subsuperfície": ("subsuperficie",
                                      A.T("Flutuante")),
                    "anisotropia": ("anisotropia",
                                    A.T("Flutuante"))},
                "Ponto3": {"x": ("x", A.T("Flutuante")),
                           "y": ("y", A.T("Flutuante")),
                           "z": ("z", A.T("Flutuante"))},
                "Vetor3": {"x": ("x", A.T("Flutuante")),
                           "y": ("y", A.T("Flutuante")),
                           "z": ("z", A.T("Flutuante"))}}
            if tipo_base[0] in campos_nucleo and \
                    no[4] in campos_nucleo[tipo_base[0]]:
                campo_c, ct = campos_nucleo[tipo_base[0]][no[4]]
                t = self.temp(); r = self.temp()
                return (f"({{ {self.nome_c_tipo(tipo_base)} {t} = "
                        f"{codigo}; {self.nome_c_tipo(ct)} {r} = "
                        f"{t}.{campo_c}; "
                        + self.soltar_codigo(tipo_base, t)
                        + f"{r}; }})", ct)
            if tipo_base[0] == "usuario":
                corpo = self.corpo_tipo(tipo_base)
                if corpo[0] == "registro":
                    for campo, ct in self.campos_tipo(tipo_base):
                        if campo == no[4]:
                            t = self.temp(); r = self.temp()
                            return (f"({{ {self.nome_c_tipo(tipo_base)} "
                                    f"{t} = {codigo}; "
                                    f"{self.nome_c_tipo(ct)} {r} = "
                                    + self.reter_codigo(
                                        ct, f"{t}.{_ident(campo)}")
                                    + "; "
                                    + self.soltar_codigo(tipo_base, t)
                                    + f"{r}; }})", ct)
                if corpo[0] == "distinto" and no[4] == "valor":
                    return codigo, self.interno_tipo(tipo_base)
            self.fora(f"campo '{no[4]}' em {A.nome_tipo(tipo_base)}", no)
        if tipo_no == "metodo":
            return self.metodo(no, env, esperado, retorno_fn)
        if tipo_no == "registro_literal":
            tipo = self._canon(("usuario", no[3]))
            declarados = dict(self.campos_tipo(tipo))
            campos = []
            for campo, expr_no in no[4]:
                ct = declarados[campo]
                codigo, _ = self.expr(expr_no, env, ct, retorno_fn)
                campos.append(f".{_ident(campo)} = {codigo}")
            return (f"({self.nome_c_tipo(tipo)}){{"
                    + ", ".join(campos) + "}", tipo)
        if tipo_no == "com":
            codigo, tipo = self.expr(no[3], env, esperado, retorno_fn)
            declarados = dict(self.campos_tipo(tipo))
            t = self.temp(); b = self.temp()
            trocados = {campo for campo, _ in no[4]}
            retencoes = []
            for campo, ct in self.campos_tipo(tipo):
                if campo not in trocados:
                    if self.contem_colecao(ct):
                        retencoes.append(
                            f"{t}.{_ident(campo)} = "
                            + self.reter_codigo(
                                ct, f"{t}.{_ident(campo)}") + ";")
            trocas = []
            for campo, expr_no in no[4]:
                ct = declarados[campo]
                cod, _ = self.expr(expr_no, env, ct, retorno_fn)
                trocas.append(f"{t}.{_ident(campo)} = {cod};")
            return (f"({{ {self.nome_c_tipo(tipo)} {b} = {codigo}; "
                    f"{self.nome_c_tipo(tipo)} {t} = {b}; "
                    + " ".join(retencoes + trocas) + " "
                    + self.soltar_codigo(tipo, b)
                    + f"{t}; }})", tipo)
        if tipo_no == "lista":
            itens = no[3]
            primeiro = None
            if esperado is not None and esperado[0] == "Lista":
                elem = esperado[1]
            elif itens:
                primeiro, elem = self.expr(itens[0], env, None,
                                           retorno_fn)
            else:
                self.fora("lista vazia sem tipo esperado no gerador", no)
            tipo = A.T("Lista", elem)
            nome_c = self.nome_c_tipo(tipo)
            elem_c = self.nome_c_tipo(elem)
            if not itens:
                return f"{self.prefixo_arb(tipo)}_vazia()", tipo
            codigos = [primeiro if primeiro is not None else
                       self.expr(itens[0], env, elem, retorno_fn)[0]]
            codigos += [self.expr(i, env, elem, retorno_fn)[0]
                        for i in itens[1:]]
            t = self.temp()
            return (f"({{ {elem_c} {t}_itens[] = {{"
                    + ", ".join(codigos) + "}; "
                    f"{self.prefixo_arb(tipo)}_de_array({t}_itens, "
                    f"{len(itens)}); }})", tipo)
        if tipo_no == "mapa":
            pares = no[3]
            primeiro = None
            if esperado is not None and esperado[0] == "Mapa":
                tipo = esperado
            elif pares:
                chave_c0, tipo_chave = self.expr(pares[0][0], env,
                                                 None, retorno_fn)
                valor_c0, tipo_valor = self.expr(pares[0][1], env,
                                                 None, retorno_fn)
                primeiro = (chave_c0, valor_c0)
                tipo = A.T("Mapa", tipo_chave, tipo_valor)
            else:
                self.fora("mapa vazio sem tipo esperado no gerador", no)
            nome_c = self.nome_c_tipo(tipo)
            codigos = []
            for i, (chave_no, valor_no) in enumerate(pares):
                if i == 0 and primeiro is not None:
                    chave_c, valor_c = primeiro
                else:
                    chave_c, _ = self.expr(chave_no, env, tipo[1],
                                           retorno_fn)
                    valor_c, _ = self.expr(valor_no, env, tipo[2],
                                           retorno_fn)
                codigos.append(f"{{{chave_c}, {valor_c}}}")
            t_temp = self.temp()
            contador = ("apr_contador_novo()" if self.perfil == "arvore"
                        else "NULL")
            return (f"({{ typeof((({nome_c}){{0}}).itens) {t_temp} = "
                    f"apr_aloca_versao(sizeof(*{t_temp}) * {len(pares)}); "
                    + " ".join(f"{t_temp}[{i}] = (typeof(*{t_temp}))"
                               f"{codigo};"
                               for i, codigo in enumerate(codigos))
                    + f" ({nome_c}){{{t_temp}, {len(pares)}, "
                    f"{contador}}}; }})", tipo)
        if tipo_no == "se":
            cond, _ = self.expr(no[3], env, A.T("Lógico"), retorno_fn)
            guardas_sim = self.guardas_de(no[3], True)
            guardas_nao = self.guardas_de(no[3], False)
            salvo = self.intervalos
            self.intervalos = {**salvo, **guardas_sim}
            cod1, tipo = self.bloco_expr(no[4], env, esperado, retorno_fn)
            self.intervalos = {**salvo, **guardas_nao}
            cod2, _ = self.bloco_expr(no[5], env, esperado or tipo,
                                      retorno_fn)
            self.intervalos = salvo
            return f"({cond} ? {cod1} : {cod2})", tipo
        if tipo_no == "caso":
            return self.caso(no, env, esperado, retorno_fn)
        if tipo_no == "tente":
            codigo, tipo = self.expr(no[3], env, None, retorno_fn)
            t = self.temp()
            nome_c = self.nome_c_tipo(tipo)
            marca_erro = 1  # Erro em Resultado, Nenhum em Opcional
            campo = "Erro" if tipo[0] == "Resultado" else "Nenhum"
            valor_campo = "Certo" if tipo[0] == "Resultado" else "Algum"
            retorno_c = self.nome_c_tipo(retorno_fn)
            return (f"({{ {nome_c} {t} = {codigo}; "
                    f"if ({t}.marca == {marca_erro}) {{ "
                    f"{retorno_c} _e; _e.marca = {marca_erro}; "
                    + (f"_e.u.Erro = {t}.u.Erro; " if tipo[0] == "Resultado" else "")
                    + self.soltar_escopos_codigo()
                    + f"return _e; }} "
                    f"{t}.u.{valor_campo}; }})", tipo[1])
        if tipo_no == "resultado":
            codigo, tipo = self.expr(no[3], env, None, retorno_fn)
            t = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeConta"))
            tipo_res = A.T("Resultado", tipo, tipo_erro)
            nome_c = self.nome_c_tipo(tipo_res)
            erro_c = self.nome_c_tipo(tipo_erro)
            salvo = self.temp()
            return (f"({{ int {salvo} = apr_erro_conta; "
                    f"apr_modo_resultado++; apr_erro_conta = 0; "
                    f"{self.nome_c_tipo(tipo)} {t} = {codigo}; "
                    f"apr_modo_resultado--; int _erro_{salvo} = apr_erro_conta; "
                    f"apr_erro_conta = {salvo}; "
                    f"_erro_{salvo} ? ({nome_c}){{.marca = 1, .u.Erro = "
                    f"({erro_c}){{.marca = _erro_{salvo} == 2 ? 1 : "
                    f"_erro_{salvo} == 3 ? 3 : 0}}}} "
                    f": ({nome_c}){{.marca = 0, .u.Certo = {t}}}; }})",
                    tipo_res)
        if tipo_no == "anonima":
            self.fora("função anônima fora de método de lista "
                      "(transformar/filtrar/buscar/reduzir)", no)
        if tipo_no in ("e", "ou"):
            e, _ = self.expr(no[3], env, A.T("Lógico"), retorno_fn)
            d, _ = self.expr(no[4], env, A.T("Lógico"), retorno_fn)
            op = "&&" if tipo_no == "e" else "||"
            return f"({e} {op} {d})", A.T("Lógico")
        if tipo_no == "unaria":
            codigo, tipo = self.expr(no[4], env, esperado, retorno_fn)
            if no[3] == "não":
                return f"(!{codigo})", A.T("Lógico")
            if tipo == A.T("Inteiro"):
                intervalo = self.intervalo_de(no[4])
                a = self.temp()
                if intervalo is not None and intervalo[0] > INT_MIN:
                    return (f"({{ int64_t {a} = {codigo}; "
                            f"/* prova de intervalo: -{list(intervalo)} "
                            f"dentro de 64 bits, sem estouro */ -{a}; }})"), tipo
                return (f"({{ int64_t {a} = {codigo}; "
                        f"if (__builtin_expect({a} == INT64_MIN, 0)) {{ "
                        f"apr_falha_conta(1, {no[1]}, "
                        f"\"conta Inteiro estourou 64 bits\"); {a} = 0; "
                        f"}} else {a} = -{a}; {a}; }})"), tipo
            if tipo == A.T("Decimal"):
                return f"apr_neg_d({codigo})", tipo
            if tipo == A.T("Flutuante"):
                return f"(-{codigo})", tipo
            self.fora(f"negação de {A.nome_tipo(tipo)} no gerador", no)
        if tipo_no == "binaria":
            return self.binaria(no, env, retorno_fn)
        if tipo_no == "comparacao":
            return self.comparacao(no, env, retorno_fn)
        self.fora(f"construção '{tipo_no}' no gerador nativo", no)

    def decimal_literal(self, valor, no):
        sinal, digitos, expoente = valor.as_tuple()
        mantissa = int("".join(str(d) for d in digitos) or "0")
        escala = -expoente
        if escala < 0:
            mantissa *= 10 ** (-escala)
            escala = 0
        if len(str(mantissa)) > 38:
            self.fora("Decimal além de 38 dígitos no gerador nativo", no)
        zero_neg = "true" if mantissa == 0 and sinal else "false"
        # mantissa de até 38 dígitos como constante __int128 em dois
        # pedaços de 19 dígitos (cabe em inicializador constante)
        texto = str(mantissa)
        if len(texto) <= 19:
            expr_mantissa = f"(__int128){texto}ULL"
        else:
            alto, baixo = texto[:-19], texto[-19:]
            expr_mantissa = (f"((__int128){alto}ULL * "
                             f"(__int128)10000000000000000000ULL + "
                             f"(__int128){baixo}ULL)")
        if sinal and mantissa:
            expr_mantissa = f"-{expr_mantissa}"
        return f"(AprDecimal){{{expr_mantissa}, {escala}, {zero_neg}}}"

    def binaria(self, no, env, retorno_fn):
        op = no[3]
        e_intervalo = self.intervalo_de(no[4])
        d_intervalo = self.intervalo_de(no[5])
        e, tipo_e = self.expr(no[4], env, None, retorno_fn)
        d, tipo_d = self.expr(no[5], env, tipo_e, retorno_fn)
        linha = no[1]
        if tipo_e == A.T("Texto") and op == "+":
            te, td, r = self.temp(), self.temp(), self.temp()
            return (f"({{ AprTexto {te} = {e}; AprTexto {td} = {d}; "
                    f"AprTexto {r} = apr_concatena({te}, {td}); "
                    + self.soltar_codigo(tipo_e, te)
                    + self.soltar_codigo(tipo_d, td)
                    + f"{r}; }})", A.T("Texto"))
        if tipo_e == A.T("Inteiro"):
            return self.conta_inteiro_c(op, e, d, e_intervalo,
                                        d_intervalo, linha), tipo_e
        if tipo_e == A.T("Decimal"):
            fn = {"+": "apr_soma_d", "-": "apr_sub_d",
                  "*": "apr_mul_d", "/": "apr_div_d",
                  "%": "apr_mod_d"}[op]
            return f"{fn}({e}, {d}, {linha})", tipo_e
        if tipo_e == A.T("Flutuante"):
            # conta direta IEEE: divisão por zero e domínio
            # inválido devolvem infinito/não-número (seção 6.3);
            # % é fmod, como no interpretador
            te, td = self.temp(), self.temp()
            expressao = (f"fmod({te}, {td})" if op == "%"
                         else f"({te} {op} {td})")
            return (f"({{ double {te} = {e}; double {td} = {d}; "
                    f"{expressao}; }})"), tipo_e
        self.fora(f"conta '{op}' entre {A.nome_tipo(tipo_e)} e "
                  f"{A.nome_tipo(tipo_d)} no gerador nativo", no)

    def comparacao(self, no, env, retorno_fn):
        op = no[3]
        e, tipo_e = self.expr(no[4], env, None, retorno_fn)
        d, tipo_d = self.expr(no[5], env, tipo_e, retorno_fn)
        te, td, r = self.temp(), self.temp(), self.temp()
        ce, cd = self.nome_c_tipo(tipo_e), self.nome_c_tipo(tipo_d)
        def fecha(expressao):
            return (f"({{ {ce} {te} = {e}; {cd} {td} = {d}; "
                    f"bool {r} = {expressao}; "
                    + self.soltar_codigo(tipo_e, te)
                    + self.soltar_codigo(tipo_d, td)
                    + f"{r}; }})", A.T("Lógico"))
        if op in ("==", "!="):
            ig = self.igualdade(tipo_e)
            codigo = f"{ig}({te}, {td})"
            return fecha(f"(!{codigo})" if op == "!=" else codigo)
        # ordenação: distinto compara pelo valor interno (mesma C)
        interno = tipo_e
        while interno[0] == "usuario" and \
                self.corpo_tipo(interno)[0] == "distinto":
            interno = self.interno_tipo(interno)
        if interno == A.T("Texto"):
            return fecha(f"(apr_texto_compara({te}, {td}) {op} 0)")
        if interno == A.T("Decimal"):
            return fecha(f"(apr_compara_d({te}, {td}) {op} 0)")
        if interno in (A.T("Inteiro"), A.T("Flutuante")):
            return fecha(f"({te} {op} {td})")
        self.fora(f"comparação '{op}' de {A.nome_tipo(tipo_e)} no "
                  "gerador nativo", no)

    def chamada(self, no, env, esperado, retorno_fn):
        nome, args = no[3], no[4]
        if nome in env:
            self.fora(f"chamada de função guardada em '{nome}' "
                      "(nativo não tem fechamento como valor)", no)
        if nome in self.m.funcoes:
            dono = self._dono(nome)
            params, retorno = self.assinatura_de(dono, nome)
            codigos = []
            for arg, (_, tipo_param) in zip(args, params):
                if tipo_param[0] == "capacidade":
                    if tipo_param[1] == "Diário":
                        codigos.append("0")
                    elif tipo_param[1] in (
                            "Argumentos", "Aleatório",
                            "LeituraDeArquivos",
                            "EscritaDeArquivos", "Estrangeiras"):
                        codigos.append(self.expr(arg, env, tipo_param,
                                                 retorno_fn)[0])
                    else:
                        self.fora(f"capacidade {tipo_param[1]} no nativo "
                                  "(rede/relógio/ambiente ficam "
                                  "fora)", no)
                else:
                    codigos.append(self.expr(arg, env, tipo_param,
                                             retorno_fn)[0])
            return (f"{self.nome_c_funcao(dono, nome)}"
                    f"({', '.join(codigos)})", retorno)
        # construtor
        if nome in ("Certo", "Erro"):
            if esperado is None or esperado[0] != "Resultado":
                self.fora(f"construtor {nome} sem tipo Resultado esperado "
                          "conhecido no gerador", no)
            tipo = esperado
            arg_tipo = tipo[1] if nome == "Certo" else tipo[2]
            codigo, _ = self.expr(args[0], env, arg_tipo, retorno_fn)
            return self.construtor_c(tipo, nome, [codigo]), tipo
        if nome in ("Algum", "Nenhum"):
            if esperado is None or esperado[0] != "Opcional":
                self.fora(f"construtor {nome} sem tipo Opcional esperado "
                          "conhecido no gerador", no)
            tipo = esperado
            codigos = [self.expr(args[0], env, tipo[1], retorno_fn)[0]] \
                if args else []
            return self.construtor_c(tipo, nome, codigos), tipo
        if nome in self.m.tipos and \
                self.corpo_tipo(nome)[0] == "distinto":
            tipo = self._canon(("usuario", nome))
            interno = self.interno_tipo(tipo)
            codigo, _ = self.expr(args[0], env, interno, retorno_fn)
            return codigo, tipo
        donos = [self._canon(("usuario", n))
                 for n, (corpo, _) in self.m.tipos.items()
                 if corpo[0] == "variantes" and
                 any(v == nome for v, _ in corpo[1])]
        if len(donos) == 1:
            tipo = esperado if esperado is not None and \
                esperado[0] == "usuario" else donos[0]
            variantes = dict(self.variantes_de(tipo))
            codigos = [self.expr(a, env, t, retorno_fn)[0]
                       for a, t in zip(args, variantes[nome])]
            return self.construtor_c(tipo, nome, codigos), tipo
        self.fora(f"chamada '{nome}' no gerador nativo", no)

    def bloco_expr(self, bloco, env, esperado, retorno_fn,
                   ligacoes=None):
        """Bloco como expressão GNU ({ ...; valor; }). Locais e
        ligações seguram posse e soltam depois do último uso —
        lote de versões morre antes da recursão seguinte, não no
        fim do quadro (fatia 13)."""
        env = dict(env)
        salvo = self.intervalos
        self.intervalos = dict(salvo)
        comandos = bloco[3]
        quadro = dict(ligacoes or {})
        self.escopos.append(quadro)
        partes = []
        tipo_final = A.T("Unidade")
        for i, cmd in enumerate(comandos):
            ultimo = i == len(comandos) - 1
            if ultimo and cmd[0] == "expr_cmd":
                codigo, tipo_final = self.expr(
                    cmd[3], env, esperado, retorno_fn)
                r = self.temp()
                partes.append(f"{self.nome_c_tipo(tipo_final)} {r} = "
                              f"{codigo};")
                for nome_l, tipo_l in reversed(list(quadro.items())):
                    partes.append(self.soltar_codigo(
                        tipo_l, self._nome_c_escopo(nome_l)))
                quadro.clear()
                partes.append(f"{r};")
                break
            codigo, tipo_final = self.comando(
                cmd, env, esperado if ultimo else None, retorno_fn,
                ultimo)
            partes.append(codigo)
            restantes = set()
            for resto in comandos[i + 1:]:
                self._nomes_usados_em(resto, restantes)
            for nome_l, tipo_l in list(quadro.items()):
                if nome_l not in restantes:
                    partes.append(self.soltar_codigo(
                        tipo_l, self._nome_c_escopo(nome_l)))
                    del quadro[nome_l]
        if not comandos or comandos[-1][0] != "expr_cmd":
            for nome_l, tipo_l in reversed(list(quadro.items())):
                partes.append(self.soltar_codigo(tipo_l,
                                                 self._nome_c_escopo(nome_l)))
            quadro.clear()
            partes.append("0;")
            tipo_final = A.T("Unidade")
        self.escopos.pop()
        self.intervalos = salvo
        return "({ " + " ".join(partes) + " })", tipo_final

    def comando(self, cmd, env, esperado, retorno_fn, ultimo=False):
        if cmd[0] in ("seja", "variável"):
            nome, anot, expr_no = cmd[3], cmd[4], cmd[5]
            anot_tipo = self.tipo_ref(anot) if anot else None
            intervalo = self.intervalo_de(expr_no)
            codigo, tipo = self.expr(expr_no, env, anot_tipo, retorno_fn)
            tipo = anot_tipo or tipo
            env[nome] = tipo
            if self.escopos:
                self.escopos[-1][nome] = tipo
            if intervalo is not None and tipo == A.T("Inteiro"):
                self.intervalos[nome] = intervalo
            else:
                self.intervalos.pop(nome, None)
            return (f"{self.nome_c_tipo(tipo)} {_ident(nome)} = {codigo};",
                    A.T("Unidade"))
        if cmd[0] == "atribuicao":
            nome = cmd[3]
            intervalo = self.intervalo_de(cmd[4])
            codigo, _ = self.expr(cmd[4], env, env.get(nome), retorno_fn)
            if intervalo is not None:
                self.intervalos[nome] = intervalo
            else:
                self.intervalos.pop(nome, None)
            t = self.temp()
            tipo = env.get(nome, A.T("Unidade"))
            return (f"{{ {self.nome_c_tipo(tipo)} {t} = {codigo}; "
                    + self.soltar_codigo(tipo, _ident(nome))
                    + f"{_ident(nome)} = {t}; }}", A.T("Unidade"))
        if cmd[0] == "retorne":
            codigo, tipo = self.expr(cmd[3], env, retorno_fn, retorno_fn)
            t = self.temp()
            return (f"{{ {self.nome_c_tipo(tipo)} {t} = {codigo}; "
                    + self.soltar_escopos_codigo()
                    + f"return {t}; }}", A.T("Unidade"))
        if cmd[0] in ("pare", "continue"):
            if not self.lacos:
                self.fora(f"{cmd[0]} fora de para cada no gerador",
                          cmd)
            palavra = "break" if cmd[0] == "pare" else "continue"
            return ("{ " + self.soltar_escopos_codigo(self.lacos[-1])
                    + f"{palavra}; }}", A.T("Unidade"))
        if cmd[0] == "para_cada":
            return self.comando_para_cada(cmd, env, retorno_fn)
        if cmd[0] == "verifique":
            self.fora("verifique fora de teste no gerador nativo", cmd)
        # expr_cmd
        codigo, tipo = self.expr(cmd[3], env,
                                 esperado if ultimo else None, retorno_fn)
        if ultimo:
            return f"{codigo};", tipo
        t = self.temp()
        return (f"{{ {self.nome_c_tipo(tipo)} {t} = {codigo}; "
                + self.soltar_codigo(tipo, t) + "}", tipo)

    def comando_para_cada(self, cmd, env, retorno_fn):
        # fatia 15B: para cada nome[, índice] em coleção { ... }
        # Lista entrega elemento, Intervalo entrega Inteiro,
        # Grade entrega linha Lista<T> (índice = y). Nome/índice
        # são constantes locais com posse própria por volta;
        # coleção avaliada uma vez e solta no fim do laço.
        _, linha, _, nome, indice, colecao_no, bloco = cmd
        codigo_colecao, tipo_colecao = self.expr(
            colecao_no, env, None, retorno_fn)
        if tipo_colecao[0] == "Lista":
            tipo_item = tipo_colecao[1]
        elif tipo_colecao == A.T("Intervalo"):
            tipo_item = A.T("Inteiro")
        elif tipo_colecao[0] == "Grade":
            tipo_item = A.T("Lista", tipo_colecao[1])
        else:
            self.fora(f"para cada em {A.nome_tipo(tipo_colecao)} "
                      "no gerador nativo", cmd)
        tc = self.temp()
        item_c = _ident(nome) if nome != "_" else self.temp()
        indice_c = (_ident(indice) if indice and indice != "_"
                    else self.temp())
        env_corpo = dict(env)
        quadro_item = {}
        if nome != "_":
            env_corpo[nome] = tipo_item
            quadro_item[nome] = tipo_item
        else:
            quadro_item["\0" + item_c] = tipo_item
        if indice:
            if indice != "_":
                env_corpo[indice] = A.T("Inteiro")
                quadro_item[indice] = A.T("Inteiro")
            else:
                quadro_item["\0" + indice_c] = A.T("Inteiro")
        salvo_intervalos = self.intervalos
        self.intervalos = dict(salvo_intervalos)
        if nome != "_":
            self.intervalos.pop(nome, None)
        if indice and indice != "_":
            self.intervalos[indice] = (0, INT_MAX)
        self.escopos.append({"\0" + tc: tipo_colecao})
        self.escopos.append(quadro_item)
        self.lacos.append(len(self.escopos) - 1)
        try:
            corpo, _ = self.bloco_expr(bloco, env_corpo, None,
                                       retorno_fn)
        finally:
            self.lacos.pop()
            self.escopos.pop()
            self.escopos.pop()
            self.intervalos = dict(salvo_intervalos)
        # corpo pode executar zero vezes: variável atribuída no
        # laço perde a prova de intervalo depois dele
        atribuidas = set()
        def coleta(no):
            if isinstance(no, tuple):
                if no and no[0] == "anonima":
                    return
                if no and no[0] == "atribuicao":
                    atribuidas.add(no[3])
                for parte in no[1:]:
                    coleta(parte)
            elif isinstance(no, list):
                for parte in no:
                    coleta(parte)
        coleta(bloco)
        for nome_atribuido in atribuidas:
            self.intervalos.pop(nome_atribuido, None)
        item_decl = f"{self.nome_c_tipo(tipo_item)} {item_c}"
        indice_decl = (f"int64_t {indice_c} = " if indice else "")
        solta_item = self.soltar_codigo(tipo_item, item_c)
        if tipo_colecao[0] == "Lista":
            tp = self.temp()
            prefixo = self.prefixo_arb(tipo_colecao)
            laco = (
                f"for (int64_t {tp} = 0; {tp} < {tc}.quantidade; "
                f"{tp}++) {{ {item_decl} = "
                + self.reter_codigo(
                    tipo_item, f"{prefixo}_item_em({tc}, {tp})")
                + "; "
                + (f"{indice_decl}{tp}; " if indice else "")
                + f"(void){corpo}; {solta_item}}} ")
        elif tipo_colecao[0] == "Grade":
            ty, tx, tarr = self.temp(), self.temp(), self.temp()
            elem = tipo_colecao[1]
            prefixo_dados = self.prefixo_arb(A.T("Lista", elem))
            prefixo_linha = self.prefixo_arb(tipo_item)
            laco = (
                f"for (int64_t {ty} = 0; {ty} < {tc}.altura; "
                f"{ty}++) {{ {self.nome_c_tipo(elem)} *{tarr} = "
                f"apr_aloca_versao_qtd(sizeof({self.nome_c_tipo(elem)}), "
                f"{tc}.largura); "
                f"for (int64_t {tx} = 0; {tx} < {tc}.largura; "
                f"{tx}++) {tarr}[{tx}] = "
                + self.reter_codigo(
                    elem,
                    f"{prefixo_dados}_item_em({tc}.dados, "
                    f"{ty} * {tc}.largura + {tx})")
                + f"; {item_decl} = {prefixo_linha}_de_array_adotado"
                f"({tarr}, {tc}.largura, {tc}.largura); "
                + (f"{indice_decl}{ty}; " if indice else "")
                + f"(void){corpo}; {solta_item}}} ")
        else:  # Intervalo
            ta, tpos = self.temp(), self.temp()
            laco = (
                f"for (__int128 {ta} = {tc}.inicio, {tpos} = 0; "
                f"({tc}.passo > 0 ? {ta} < {tc}.fim : "
                f"{tc}.passo < 0 ? {ta} > {tc}.fim : false); "
                f"{ta} += {tc}.passo, {tpos}++) {{ "
                f"if ({tpos} > INT64_MAX) {{ "
                f"apr_falha_conta(1, {linha}, "
                f"\"índice do para cada estourou 64 bits\"); "
                f"break; }} {item_decl} = (int64_t){ta}; "
                + (f"{indice_decl}(int64_t){tpos}; " if indice else "")
                + f"(void){corpo}; {solta_item}}} ")
        return ("{ " + f"{self.nome_c_tipo(tipo_colecao)} {tc} = "
                f"{codigo_colecao}; " + laco
                + self.soltar_codigo(tipo_colecao, tc) + "}",
                A.T("Unidade"))

    def caso(self, no, env, esperado, retorno_fn):
        codigo, tipo = self.expr(no[3], env, None, retorno_fn)
        t = self.temp()
        nome_c = self.nome_c_tipo(tipo)
        resultado = self.temp()
        tipo_final = esperado
        bracos_c = []
        examinado_intervalo = self.intervalo_de(no[3])
        for padrao, corpo in no[4]:
            ligacoes = {}
            cond = self.condicao_padrao(padrao, t, tipo, ligacoes)
            ligacoes_intervalo = {}
            self._ligacoes_intervalo(padrao, examinado_intervalo,
                                     ligacoes_intervalo)
            env_braco = dict(env)
            decls = []
            for nome_lig, (acesso, tipo_lig) in ligacoes.items():
                env_braco[nome_lig] = tipo_lig
                decls.append(f"{self.nome_c_tipo(tipo_lig)} "
                             f"{_ident(nome_lig)} = "
                             + self.reter_codigo(tipo_lig, acesso)
                             + ";")
            salvo = self.intervalos
            self.intervalos = {**salvo, **ligacoes_intervalo}
            cod_corpo, tipo_corpo = self.bloco_expr(
                corpo, env_braco, esperado, retorno_fn,
                ligacoes={n: t for n, (_, t) in ligacoes.items()})
            self.intervalos = salvo
            if tipo_final is None:
                tipo_final = tipo_corpo
            bracos_c.append((cond, decls, cod_corpo))
        if tipo_final is None:
            tipo_final = A.T("Unidade")
        partes = [f"{nome_c} {t} = {codigo};",
                  f"{self.nome_c_tipo(tipo_final)} {resultado};"]
        for i, (cond, decls, cod_corpo) in enumerate(bracos_c):
            prefixo = "if" if i == 0 else "else if"
            if cond == "true" and i == len(bracos_c) - 1 and i > 0:
                prefixo = "else"
                partes.append(f"{prefixo} {{ " + " ".join(decls) +
                              f" {resultado} = {cod_corpo}; }}")
            else:
                partes.append(f"{prefixo} ({cond}) {{ " + " ".join(decls) +
                              f" {resultado} = {cod_corpo}; }}")
        partes.append(self.soltar_codigo(tipo, t))
        partes.append(f"{resultado};")
        return "({ " + " ".join(partes) + " })", tipo_final

    def condicao_padrao(self, padrao, acesso, tipo, ligacoes):
        if padrao[0] == "pad_curinga":
            return "true"
        if padrao[0] == "pad_nome":
            ligacoes[padrao[3]] = (acesso, tipo)
            return "true"
        if padrao[0] == "pad_literal":
            lit_tipo = A.T(padrao[3])
            if lit_tipo == A.T("Texto"):
                lit = _c_texto_literal(padrao[4])
            elif lit_tipo == A.T("Lógico"):
                lit = "true" if padrao[4] else "false"
            elif lit_tipo == A.T("Decimal"):
                lit = self.decimal_literal(padrao[4], padrao)
            else:
                lit = f"INT64_C({padrao[4]})"
            return f"{self.igualdade(tipo)}({acesso}, {lit})"
        if padrao[0] == "pad_variante":
            construtor, subs = padrao[4], padrao[5]
            if tipo == A.T("Lógico"):
                return f"({acesso} == {'true' if construtor == 'verdadeiro' else 'false'})"
            marca = self.marca(tipo, construtor)
            variantes = dict(self.variantes_de(tipo))
            args_tipos = variantes[construtor]
            conds = [f"{acesso}.marca == {marca}"]
            campo = _ident(construtor)
            for i, (sub, sub_tipo) in enumerate(zip(subs, args_tipos)):
                sub_acesso = f"{acesso}.u.{campo}" if len(args_tipos) == 1 \
                    else f"{acesso}.u.{campo}._{i}"
                conds.append(self.condicao_padrao(sub, sub_acesso,
                                                  sub_tipo, ligacoes))
            return "(" + " && ".join(conds) + ")"
        self.fora(f"padrão '{padrao[0]}' no gerador nativo", padrao)

    # ---------- métodos ----------
    def callback(self, no_arg, env, retorno_fn):
        """(nome_c, [códigos de captura], params, retorno) de anônima
        ou função nomeada usada em método de lista."""
        if no_arg[0] == "nome" and no_arg[3] in self.m.funcoes:
            dono = self._dono(no_arg[3])
            params, retorno = self.assinatura_de(dono, no_arg[3])
            return (self.nome_c_funcao(dono, no_arg[3]), [], params,
                    retorno, [])
        if no_arg[0] != "anonima":
            self.fora("argumento de função em método de lista só pode ser "
                      "função anônima ou nomeada", no_arg)
        params = [(nome, self.tipo_ref(ref))
                  for nome, ref, _, _ in no_arg[3]]
        retorno = self.tipo_ref(no_arg[4])
        nomes_params = {n for n, _ in params}
        usados = set()
        self._nomes_usados(no_arg[5], usados)
        capturas = [(n, env[n]) for n in sorted(usados)
                    if n in env and n not in nomes_params]
        intervalos_captura = {n: self.intervalos[n] for n, _ in capturas
                              if n in self.intervalos}
        self.contador += 1
        nome_c = f"apr_anon_{self.contador}"
        self.anonimas.append((nome_c, params, retorno, no_arg[5], capturas,
                              intervalos_captura,
                              os.path.abspath(self.m.caminho)))
        return (nome_c, [_ident(n) for n, _ in capturas], params,
                retorno, [t for _, t in capturas])

    def _nomes_usados(self, no, usados):
        if isinstance(no, tuple):
            if no and no[0] == "nome":
                usados.add(no[3])
            for parte in no[1:]:
                self._nomes_usados(parte, usados)
        elif isinstance(no, list):
            for parte in no:
                self._nomes_usados(parte, usados)

    def _chamada_callback(self, fn, capturas, capturas_tipos, args_c):
        caps = [self.reter_codigo(tipo_cap, cap)
                for cap, tipo_cap in zip(capturas, capturas_tipos)]
        return f"{fn}({', '.join(caps + list(args_c))})"

    def restringir_vocabulario(self, no, t, envolver, args):
        """Fluência na raiz (fatia 7): consulta o mapa do dicionário
        na compilação e embute só a seção conjunta dos termos
        declarados no C gerado, com tamanho medido em comentário.
        Vocabulário precisa ser literal declarado (mapa de texto
        para lista de textos), direto ou constante de módulo."""
        arg = args[0]
        if arg[0] == "nome" and arg[3] in self.m.constantes:
            arg = self._dono(arg[3]).constantes[arg[3]][6]
        if arg[0] != "mapa":
            self.fora("vocabulário de restritos_ao_vocabulario "
                      "precisa ser mapa literal declarado na "
                      "compilação (fluência na raiz embute a seção "
                      "conjunta do mapa do dicionário)", no)
        vocabulario = {}
        for chave_no, valor_no in arg[3]:
            if chave_no[0] != "literal" or chave_no[3] != "Texto" or \
                    valor_no[0] != "lista" or any(
                        item[0] != "literal" or item[3] != "Texto"
                        for item in valor_no[3]):
                self.fora("vocabulário de restritos_ao_vocabulario "
                          "precisa ser mapa literal de Texto para "
                          "Lista<Texto>", no)
            vocabulario[chave_no[4]] = [item[4] for item in valor_no[3]]
        secao, tamanho = A.secao_vocabulario(vocabulario)
        origem = {"termo": 0, "declarada": 1, "sinônimo": 2}
        entradas = ", ".join(
            "{" + f'"{forma}", {_c_texto_literal(termo)}, '
            f'{origem[orig]}' + "}"
            for forma, termo, orig in secao)
        tipo_erro = self._canon(("usuario", "ErroDeArgumento"))
        tipo_res = A.T("Resultado", A.T("Lista", A.T("Texto")),
                       tipo_erro)
        tr, tv = self.temp(), self.temp()
        corpo = (
            f"/* vocabulário embutido (fatia 7): {len(secao)} entradas, "
            f"{tamanho} bytes de seção conjunta do mapa do "
            f"dicionário; dicionário inteiro fora do executável */ "
            f"static const AprVocabEntrada {tv}[] = {{{entradas}}}; "
            f"AprRestricao {tr} = apr_restringir_vocabulario({t}, {tv}, "
            f"{len(secao)}); "
            f"{tr}.estado == 0 ? "
            f"{self.construtor_c(tipo_res, 'Certo', [f'{tr}.lista'])} : "
            f"{tr}.estado == 2 ? "
            f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'Ambíguo', [f'{tr}.digitado', f'{tr}.detalhe'])])} : "
            f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'ForaDoVocabulário', [f'{tr}.digitado', f'{tr}.detalhe'])])}")
        return envolver(corpo, tipo_res), tipo_res

    def arg_temp(self, arg, env, tipo, retorno_fn):
        """Temporário próprio de argumento: declaração fica
        pendente e o envolver a emite fora do corpo, para poder
        soltar depois do resultado (fatia 13)."""
        codigo, _ = self.expr(arg, env, tipo, retorno_fn)
        temp = self.temp()
        self._decls_pendentes.append(
            f"{self.nome_c_tipo(tipo)} {temp} = {codigo}; ")
        return "", temp

    # ---------- fatia 15C: cor, tela e arquivo ----------
    def _args_temps(self, args, tipos, env, retorno_fn):
        """(declarações, [temps], extras p/ soltar) de argumentos."""
        decls, temps, extras = [], [], []
        for arg, tipo in zip(args, tipos):
            decl, temp = self.arg_temp(arg, env, tipo, retorno_fn)
            decls.append(decl)
            temps.append(temp)
            extras.append((tipo, temp))
        return "".join(decls), temps, extras

    def _resultado_simples(self, tipo_valor, tipo_erro, estado_c,
                           valor_c, erro_c):
        tipo_res = A.T("Resultado", tipo_valor, tipo_erro)
        return (f"{estado_c} == 0 ? "
                f"{self.construtor_c(tipo_res, 'Certo', [valor_c])} : "
                f"{self.construtor_c(tipo_res, 'Erro', [erro_c])}",
                tipo_res)

    def metodo_tipo_arte(self, no, base_nome, nome, args, env,
                         esperado, retorno_fn):
        """Construtores de tipo da 15C; None se não é da fatia."""
        marca_pendentes = len(self._decls_pendentes)
        inteiro, flut = A.T("Inteiro"), A.T("Flutuante")
        texto, logico = A.T("Texto"), A.T("Lógico")
        cor, ponto = A.T("Cor"), A.T("Ponto")
        simples = {
            ("Cor", "rgba"): ([inteiro] * 4, "apr_cor_rgba", cor),
            ("Cor", "rgb"): ([inteiro] * 3, "apr_cor_rgb", cor),
            ("Gradiente", "linear"): ([cor, cor],
                                      "apr_gradiente_linear",
                                      A.T("Gradiente")),
            ("Gradiente", "radial"): ([cor, cor],
                                      "apr_gradiente_radial",
                                      A.T("Gradiente")),
            ("Parada", "de"): ([flut, cor], None, A.T("Parada")),
            ("Ponto", "de"): ([flut, flut], "apr_ponto_de", ponto),
            ("Ponto", "origem"): ([], None, ponto),
            ("Vetor", "de"): ([flut, flut], "apr_vetor_de",
                              A.T("Vetor")),
            ("Vetor", "zero"): ([], None, A.T("Vetor")),
            ("Transformação", "identidade"):
                ([], "apr_transformacao_identidade",
                 A.T("Transformação")),
            ("Transformação", "transladar"):
                ([flut, flut], "apr_transformacao_transladar",
                 A.T("Transformação")),
            ("Transformação", "girar"):
                ([flut], "apr_transformacao_girar",
                 A.T("Transformação")),
            ("Transformação", "escalar"):
                ([flut, flut], "apr_transformacao_escalar",
                 A.T("Transformação")),
            ("Transformação", "cisalhar"):
                ([flut, flut], "apr_transformacao_cisalhar",
                 A.T("Transformação")),
            ("Ruído", "com_semente"): ([inteiro],
                                       "apr_ruido_com_semente",
                                       A.T("Ruído")),
            ("Imagem", "largura_texto_vetorial"):
                ([texto, flut, flut],
                 "apr_largura_texto_vetorial", flut),
            ("Mistura", "normal"): ([], None, A.T("Mistura")),
            ("Mistura", "multiplicar"): ([], None, A.T("Mistura")),
            ("Mistura", "tela"): ([], None, A.T("Mistura")),
            ("Mistura", "sobrepor"): ([], None, A.T("Mistura")),
            ("Mistura", "luz_suave"): ([], None, A.T("Mistura")),
            ("Mistura", "adicionar"): ([], None, A.T("Mistura")),
            ("Mistura", "escurecer"): ([], None, A.T("Mistura")),
            ("Mistura", "clarear"): ([], None, A.T("Mistura")),
            ("Mistura", "diferença"): ([], None, A.T("Mistura")),
            ("Luz", "direcional"): ([A.T("Vetor"), cor, flut],
                                    "apr_luz_direcional",
                                    A.T("Luz")),
            ("Material", "de"): ([cor, flut, flut, flut, flut],
                                 "apr_material_de",
                                 A.T("Material")),
            ("Material", "físico"): ([cor, flut, flut, flut, flut,
                                      flut, flut, flut],
                                     "apr_material_fisico",
                                     A.T("Material")),
            ("Material", "vidro"): ([cor], None, A.T("Material")),
            ("Material", "pele"): ([cor], None, A.T("Material")),
            ("Material", "cabelo"): ([cor], None, A.T("Material")),
            ("Material", "tecido"): ([cor], None, A.T("Material")),
            ("Material", "metal_gasto"): ([cor], None,
                                          A.T("Material")),
            ("Ponto3", "de"): ([flut, flut, flut], None,
                               A.T("Ponto3")),
            ("Ponto3", "origem"): ([], None, A.T("Ponto3")),
            ("Vetor3", "de"): ([flut, flut, flut], None,
                               A.T("Vetor3")),
            ("Vetor3", "zero"): ([], None, A.T("Vetor3")),
            ("Textura", "lisa"): ([cor], None, A.T("Textura")),
            ("Textura", "xadrez"): ([cor, cor, flut], None,
                                    A.T("Textura")),
            ("Textura", "listras"): ([cor, cor, flut], None,
                                     A.T("Textura")),
            ("Textura", "ruído"): ([A.T("Ruído"), cor, cor, flut],
                                   None, A.T("Textura")),
            ("Textura", "pontos"): ([cor, cor, flut], None,
                                    A.T("Textura")),
            ("Superfície", "de"): ([A.T("Material"), A.T("Textura")],
                                   None, A.T("Superfície")),
            ("Forma", "esfera"): ([A.T("Ponto3"), flut,
                                   A.T("Superfície")], None,
                                  A.T("Forma")),
            ("Forma", "elipsoide"): ([A.T("Ponto3"), A.T("Vetor3"),
                                      A.T("Superfície")], None,
                                     A.T("Forma")),
            ("Forma", "caixa"): ([A.T("Ponto3"), A.T("Vetor3"),
                                  A.T("Superfície")], None,
                                 A.T("Forma")),
            ("Forma", "plano"): ([A.T("Ponto3"), A.T("Vetor3"),
                                  A.T("Superfície")], None,
                                 A.T("Forma")),
            ("Forma", "cilindro"): ([A.T("Ponto3"), A.T("Vetor3"),
                                     flut, flut, A.T("Superfície")],
                                    None, A.T("Forma")),
            ("Forma", "triângulo"): ([A.T("Ponto3"), A.T("Ponto3"),
                                      A.T("Ponto3"),
                                      A.T("Superfície")], None,
                                     A.T("Forma")),
            ("Luz3", "pontual"): ([A.T("Ponto3"), cor, flut], None,
                                  A.T("Luz3")),
            ("Luz3", "direcional"): ([A.T("Vetor3"), cor, flut],
                                     None, A.T("Luz3")),
            ("Luz3", "ambiente"): ([cor, flut], None, A.T("Luz3")),
            ("Luz3", "área"): ([A.T("Ponto3"), cor, flut, flut],
                               None, A.T("Luz3")),
            ("Câmera", "de"): ([A.T("Ponto3"), A.T("Ponto3"),
                                A.T("Vetor3"), flut], None,
                               A.T("Câmera")),
            ("Câmera", "fotográfica"): ([A.T("Ponto3"), A.T("Ponto3"),
                                         A.T("Vetor3"), flut, flut,
                                         flut], None,
                                        A.T("Câmera")),
            ("Cena", "de"): ([cor], None, A.T("Cena")),
        }
        chave = (base_nome, nome)
        if chave in simples:
            tipos, fn, tipo = simples[chave]
            decls, temps, extras = self._args_temps(
                args, tipos, env, retorno_fn)
            # argumentos de tipo simples não guardam referência;
            # solturas entram mesmo assim por uniformidade
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            if fn is not None:
                corpo = f"{fn}({', '.join(temps)})"
            elif chave == ("Parada", "de"):
                corpo = f"(AprParada){{{temps[0]}, {temps[1]}}}"
            elif chave == ("Ponto", "origem"):
                corpo = "(AprPonto){0.0, 0.0}"
            elif chave == ("Ponto3", "de"):
                corpo = (f"apr_ponto3_de({temps[0]}, {temps[1]}, "
                         f"{temps[2]})")
            elif chave == ("Ponto3", "origem"):
                corpo = "(AprPonto3){0.0, 0.0, 0.0}"
            elif chave == ("Vetor3", "de"):
                corpo = (f"apr_vetor3_de({temps[0]}, {temps[1]}, "
                         f"{temps[2]})")
            elif chave == ("Vetor3", "zero"):
                corpo = "(AprVetor3){0.0, 0.0, 0.0}"
            elif chave[0] == "Textura":
                modos = {"lisa": 0, "xadrez": 1, "listras": 2,
                         "ruído": 3, "pontos": 4}
                if chave[1] == "lisa":
                    corpo = (f"apr_textura_cria(0, {temps[0]}, "
                             f"{temps[0]}, 1.0, -1)")
                elif chave[1] == "ruído":
                    corpo = (f"apr_textura_cria(3, {temps[1]}, "
                             f"{temps[2]}, {temps[3]}, "
                             f"{temps[0]}.semente)")
                else:
                    semente = 7 if chave[1] == "pontos" else -1
                    corpo = (f"apr_textura_cria({modos[chave[1]]}, "
                             f"{temps[0]}, {temps[1]}, {temps[2]}, "
                             f"{semente})")
            elif chave == ("Superfície", "de"):
                corpo = f"(AprSuperficie){{{temps[0]}, {temps[1]}}}"
            elif chave[0] == "Forma":
                zero_p = "(AprPonto3){0.0, 0.0, 0.0}"
                zero_v = "(AprVetor3){0.0, 0.0, 0.0}"
                if chave[1] == "esfera":
                    corpo = (f"apr_forma3_cria(0, {temps[0]}, "
                             f"{zero_p}, {zero_p}, {zero_v}, "
                             f"{temps[1]}, 0.0, {temps[2]})")
                elif chave[1] in ("elipsoide", "caixa", "plano"):
                    tipo_f = {"elipsoide": 1, "caixa": 2,
                              "plano": 3}[chave[1]]
                    corpo = (f"apr_forma3_cria({tipo_f}, {temps[0]}, "
                             f"{zero_p}, {zero_p}, {temps[1]}, "
                             f"0.0, 0.0, {temps[2]})")
                elif chave[1] == "cilindro":
                    corpo = (f"apr_forma3_cria(4, {temps[0]}, "
                             f"{zero_p}, {zero_p}, {temps[1]}, "
                             f"{temps[2]}, {temps[3]}, {temps[4]})")
                else:
                    corpo = (f"apr_forma3_cria(5, {temps[0]}, "
                             f"{temps[1]}, {temps[2]}, {zero_v}, "
                             f"0.0, 0.0, {temps[3]})")
            elif chave[0] == "Material":
                receitas = {"vidro": 0, "pele": 1, "cabelo": 2,
                            "tecido": 3, "metal_gasto": 4}
                corpo = (f"apr_material_receita({temps[0]}, "
                         f"{receitas[chave[1]]})")
            elif chave[0] == "Luz3":
                zero_p = "(AprPonto3){0.0, 0.0, 0.0}"
                zero_v = "(AprVetor3){0.0, 0.0, 0.0}"
                if chave[1] == "pontual":
                    corpo = (f"apr_luz3_cria(0, {temps[0]}, {zero_v}, "
                             f"{temps[1]}, {temps[2]})")
                elif chave[1] == "direcional":
                    corpo = (f"apr_luz3_cria(1, {zero_p}, {temps[0]}, "
                             f"{temps[1]}, {temps[2]})")
                elif chave[1] == "área":
                    corpo = (f"apr_luz3_area({temps[0]}, {temps[1]}, "
                             f"{temps[2]}, {temps[3]})")
                else:
                    corpo = (f"apr_luz3_cria(2, {zero_p}, {zero_v}, "
                             f"{temps[0]}, {temps[1]})")
            elif chave == ("Câmera", "de"):
                corpo = (f"apr_camera_cria({temps[0]}, {temps[1]}, "
                         f"{temps[2]}, {temps[3]}, 0.0, 0.0)")
            elif chave == ("Câmera", "fotográfica"):
                corpo = (f"apr_camera_cria({temps[0]}, {temps[1]}, "
                         f"{temps[2]}, {temps[3]}, {temps[4]}, "
                         f"{temps[5]})")
            elif chave == ("Cena", "de"):
                corpo = f"apr_cena_de({temps[0]})"
            elif chave[0] == "Mistura":
                modos = ["normal", "multiplicar", "tela",
                         "sobrepor", "luz_suave", "adicionar",
                         "escurecer", "clarear", "diferença"]
                corpo = f"(AprMistura){{{modos.index(chave[1])}}}"
            else:
                corpo = "(AprVetor){0.0, 0.0}"
            # decls pendentes de arg_temp precisam sair antes
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            r = self.temp()
            return (f"({{ {pendentes}{self.nome_c_tipo(tipo)} {r} = "
                    f"{corpo}; {solturas}{r}; }})", tipo)
        if chave == ("Cor", "de_hexadecimal"):
            decls, temps, extras = self._args_temps(
                args, [texto], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeAnálise"))
            erro = self.construtor_c(
                tipo_erro, "FormatoInválido",
                [self.reter_codigo(texto, temps[0])])
            corpo, tipo_res = self._resultado_simples(
                cor, tipo_erro, f"{tr}.estado", f"{tr}.cor", erro)
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprResultadoCor {tr} = "
                    f"apr_cor_de_hexadecimal({temps[0]}); "
                    f"{self.nome_c_tipo(tipo_res)} {r} = {corpo}; "
                    f"{solturas}{r}; }})", tipo_res)
        if chave == ("Fonte", "de"):
            decls, temps, extras = self._args_temps(
                args, [A.T("Octetos")], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeFonte"))
            tipo_res = A.T("Resultado", A.T("Fonte"), tipo_erro)
            variantes = ["DadosInválidos", "FormatoNãoAceito",
                         "TabelaAusente", "TabelaInválida"]
            erro = f"{tr}.estado == 1 ? " + \
                self.construtor_c(tipo_erro, variantes[0],
                                  [f"{tr}.detalhe"])
            for estado in (2, 3):
                erro += f" : {tr}.estado == {estado} ? " + \
                    self.construtor_c(tipo_erro,
                                      variantes[estado - 1],
                                      [f"{tr}.detalhe"])
            erro += " : " + self.construtor_c(
                tipo_erro, variantes[3], [f"{tr}.detalhe"])
            corpo = (f"{tr}.estado == 0 ? "
                     f"{self.construtor_c(tipo_res, 'Certo', [f'{tr}.fonte'])} : "
                     f"{self.construtor_c(tipo_res, 'Erro', [erro])}")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprResultadoFonte {tr} = "
                    f"apr_fonte_de({temps[0]}); "
                    f"{self.nome_c_tipo(tipo_res)} {r} = {corpo}; "
                    f"{solturas}{r}; }})", tipo_res)
        if chave == ("Forma", "malha"):
            tipo_vertices = A.T("Lista", A.T("Ponto3"))
            tipo_indices = A.T("Lista", inteiro)
            decls, temps, extras = self._args_temps(
                args, [tipo_vertices, tipo_indices,
                       A.T("Superfície")], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tvert, tind, ti = self.temp(), self.temp(), self.temp()
            pref_v = self.prefixo_arb(tipo_vertices)
            pref_i = self.prefixo_arb(tipo_indices)
            corpo = (
                f"AprPonto3 *{tvert} = apr_aloca_versao("
                f"sizeof(AprPonto3) * ({temps[0]}.quantidade ? "
                f"{temps[0]}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.quantidade; {ti}++) "
                f"{tvert}[{ti}] = {pref_v}_item_em({temps[0]}, "
                f"{ti}); "
                f"int64_t *{tind} = apr_aloca_versao("
                f"sizeof(int64_t) * ({temps[1]}.quantidade ? "
                f"{temps[1]}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[1]}.quantidade; {ti}++) "
                f"{tind}[{ti}] = {pref_i}_item_em({temps[1]}, "
                f"{ti}); "
                f"apr_forma3_malha({tvert}, {temps[0]}.quantidade, "
                f"{tind}, {temps[1]}.quantidade, {temps[2]})")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprForma3 {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})",
                    A.T("Forma"))
        if chave == ("Forma", "grupo"):
            tipo_lista = A.T("Lista", A.T("Forma"))
            decls, temps, extras = self._args_temps(
                args, [tipo_lista], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tarr, ti = self.temp(), self.temp()
            prefixo = self.prefixo_arb(tipo_lista)
            corpo = (
                f"AprForma3 *{tarr} = apr_aloca_versao("
                f"sizeof(AprForma3) * ({temps[0]}.quantidade ? "
                f"{temps[0]}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.quantidade; {ti}++) "
                f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                f"{ti}); "
                f"apr_forma3_grupo({tarr}, {temps[0]}.quantidade)")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprForma3 {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})",
                    A.T("Forma"))
        if chave == ("Vídeo", "de"):
            tipo_lista = A.T("Lista", A.T("Imagem"))
            decls, temps, extras = self._args_temps(
                args, [tipo_lista, inteiro], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tarr, ti = self.temp(), self.temp()
            prefixo = self.prefixo_arb(tipo_lista)
            corpo = (
                f"AprImagem *{tarr} = apr_aloca_versao("
                f"sizeof(AprImagem) * ({temps[0]}.quantidade ? "
                f"{temps[0]}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.quantidade; {ti}++) "
                f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                f"{ti}); "
                f"apr_video_de({tarr}, {temps[0]}.quantidade, "
                f"{temps[1]})")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprVideo {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})",
                    A.T("Vídeo"))
        if chave == ("Gradiente", "de_paradas"):
            tipo_lista = A.T("Lista", A.T("Parada"))
            decls, temps, extras = self._args_temps(
                args, [tipo_lista], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tarr, ti = self.temp(), self.temp()
            prefixo = self.prefixo_arb(tipo_lista)
            corpo = (
                f"AprParada *{tarr} = apr_aloca_versao("
                f"sizeof(AprParada) * ({temps[0]}.quantidade ? "
                f"{temps[0]}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.quantidade; {ti}++) "
                f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                f"{ti}); "
                f"AprGradiente _g = "
                f"apr_gradiente_de_paradas_array(false, {tarr}, "
                f"{temps[0]}.quantidade); "
                f"apr_libera_versao({tarr}); _g")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprGradiente {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})",
                    A.T("Gradiente"))
        if chave == ("Imagem", "criar"):
            decls, temps, extras = self._args_temps(
                args, [inteiro, inteiro, cor], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprImagem {r} = "
                    f"apr_imagem_criar({temps[0]}, {temps[1]}, "
                    f"{temps[2]}, {no[1]}); {solturas}{r}; }})",
                    A.T("Imagem"))
        if chave == ("Imagem", "de_grade"):
            tipo_grade = A.T("Grade", cor)
            decls, temps, extras = self._args_temps(
                args, [tipo_grade], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tipo_dados = A.T("Lista", cor)
            prefixo = self.prefixo_arb(tipo_dados)
            tarr, ti = self.temp(), self.temp()
            corpo = (
                f"AprCor *{tarr} = apr_aloca_versao(sizeof(AprCor) * "
                f"({temps[0]}.dados.quantidade ? "
                f"{temps[0]}.dados.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.dados.quantidade; {ti}++) "
                f"{tarr}[{ti}] = {prefixo}_item_em("
                f"{temps[0]}.dados, {ti}); "
                f"AprImagem _im = apr_imagem_de_cores("
                f"{temps[0]}.largura, {temps[0]}.altura, {tarr}); "
                f"apr_libera_versao({tarr}); _im")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprImagem {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})",
                    A.T("Imagem"))
        if base_nome == "Octetos" and nome in (
                "de_inteiro16", "de_inteiro32", "de_inteiro64"):
            tamanho = {"de_inteiro16": 2, "de_inteiro32": 4,
                       "de_inteiro64": 8}[nome]
            decls, temps, extras = self._args_temps(
                args, [inteiro, logico], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprOctetos {r} = "
                    f"apr_octetos_de_inteiro({tamanho}, {temps[0]}, "
                    f"{temps[1]}); {solturas}{r}; }})",
                    A.T("Octetos"))
        if chave == ("Octetos", "de_hexadecimal"):
            decls, temps, extras = self._args_temps(
                args, [texto], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeAnálise"))
            erro = self.construtor_c(
                tipo_erro, "FormatoInválido",
                [self.reter_codigo(texto, temps[0])])
            corpo, tipo_res = self._resultado_simples(
                A.T("Octetos"), tipo_erro, f"{tr}.estado",
                f"{tr}.octetos", erro)
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}AprResultadoOctetos {tr} = "
                    f"apr_octetos_de_hexadecimal({temps[0]}); "
                    f"{self.nome_c_tipo(tipo_res)} {r} = {corpo}; "
                    f"{solturas}{r}; }})", tipo_res)
        if chave == ("Octetos", "de"):
            tipo_lista = A.T("Lista", inteiro)
            decls, temps, extras = self._args_temps(
                args, [tipo_lista], env, retorno_fn)
            pendentes = "".join(
                self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            prefixo = self.prefixo_arb(tipo_lista)
            tarr, ti, testado, tnum = (self.temp(), self.temp(),
                                       self.temp(), self.temp())
            tipo_erro = self._canon(("usuario", "ErroDeTexto"))
            tipo_res = A.T("Resultado", A.T("Octetos"), tipo_erro)
            corpo = (
                f"uint8_t *{tarr} = apr_aloca_versao("
                f"{temps[0]}.quantidade ? {temps[0]}.quantidade "
                f": 1); int {testado} = 0; int64_t {tnum} = 0; "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{temps[0]}.quantidade; {ti}++) {{ "
                f"int64_t _n = {prefixo}_item_em({temps[0]}, "
                f"{ti}); "
                f"if (_n < 0 || _n > 255) {{ {testado} = 1; "
                f"{tnum} = _n; break; }} "
                f"{tarr}[{ti}] = (uint8_t)_n; }} "
                f"{self.nome_c_tipo(tipo_res)} _r = {testado} == 0 ? "
                f"{self.construtor_c(tipo_res, 'Certo', [f'apr_octetos_de_bytes({tarr}, {temps[0]}.quantidade)'])} : "
                f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'ForaDoIntervalo', [tnum])])}; "
                f"apr_libera_versao({tarr}); _r")
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            r = self.temp()
            return (f"({{ {pendentes}{self.nome_c_tipo(tipo_res)} "
                    f"{r} = ({{ {corpo}; }}); {solturas}{r}; }})",
                    tipo_res)
        return None

    def metodo_arte(self, no, t, envolver, tipo_base, env,
                    esperado, retorno_fn):
        """Métodos de instância da 15C sobre base já em `t`."""
        nome, args = no[4], no[5]
        inteiro, flut = A.T("Inteiro"), A.T("Flutuante")
        texto, logico = A.T("Texto"), A.T("Lógico")
        cor, ponto, vetor = A.T("Cor"), A.T("Ponto"), A.T("Vetor")
        octetos, imagem = A.T("Octetos"), A.T("Imagem")

        def simples(tipos, corpo_fn, tipo_resultado):
            decls, temps, extras = self._args_temps(
                args, tipos, env, retorno_fn)
            return (envolver(decls + corpo_fn(temps),
                             tipo_resultado, extras=extras),
                    tipo_resultado)

        if tipo_base == texto:
            if nome == "selo":
                return (envolver(f"apr_texto_selo_valor({t})",
                                 inteiro), inteiro)
            if nome == "para_octetos":
                return (envolver(f"apr_texto_para_octetos({t})",
                                 octetos), octetos)
        if tipo_base == inteiro:
            bits = {"e_bits": "apr_inteiro_e_bits",
                    "ou_bits": "apr_inteiro_ou_bits",
                    "ou_exclusivo": "apr_inteiro_ou_exclusivo"}
            if nome in bits:
                return simples([inteiro],
                               lambda a: f"{bits[nome]}({t}, {a[0]})",
                               inteiro)
            if nome == "inverter_bits":
                return (envolver(f"apr_inteiro_inverter_bits({t})",
                                 inteiro), inteiro)
            if nome == "deslocar_esquerda":
                return simples(
                    [inteiro],
                    lambda a: f"apr_inteiro_deslocar({t}, {a[0]})",
                    inteiro)
            if nome == "deslocar_direita":
                return simples(
                    [inteiro],
                    lambda a: (f"apr_inteiro_deslocar({t}, "
                           f"({a[0]} == INT64_MIN ? -64 : "
                           f"-({a[0]})))"),
                    inteiro)
            if nome == "selo":
                return (envolver(f"apr_inteiro_selo({t})", inteiro),
                        inteiro)
        if tipo_base == cor:
            if nome == "sobre":
                return simples([cor],
                               lambda a: f"apr_cor_sobre({t}, {a[0]})",
                               cor)
            if nome == "com_alfa":
                return simples(
                    [inteiro],
                    lambda a: f"apr_cor_com_alfa({t}, {a[0]})", cor)
            if nome == "interpolar":
                return simples(
                    [cor, flut],
                    lambda a: f"apr_cor_interpolar({t}, {a[0]}, "
                              f"{a[1]})", cor)
            if nome == "para_hexadecimal":
                return (envolver(f"apr_cor_para_hexadecimal({t})",
                                 texto), texto)
            if nome == "misturar":
                return simples(
                    [cor, A.T("Mistura"), flut],
                    lambda a: f"apr_cor_misturar({t}, {a[0]}, "
                              f"{a[1]}, {a[2]})", cor)
            if nome == "luminância":
                return (envolver(f"apr_cor_luminancia({t})", flut),
                        flut)
            if nome == "iridescente":
                return simples(
                    [flut, flut],
                    lambda a: f"apr_cor_iridescente({t}, {a[0]}, "
                              f"{a[1]})", cor)
            if nome == "sombrear":
                return simples(
                    [vetor, vetor, A.T("Luz"), A.T("Material")],
                    lambda a: f"apr_cor_sombrear({t}, {a[0]}, "
                              f"{a[1]}, {a[2]}, {a[3]})", cor)
            if nome == "para_linear":
                return (envolver(f"apr_cor_para_linear({t})", cor),
                        cor)
            if nome == "de_linear":
                return (envolver(f"apr_cor_de_linear({t})", cor),
                        cor)
        if tipo_base == A.T("Gradiente"):
            if nome == "cor_em":
                return simples(
                    [flut],
                    lambda a: f"apr_gradiente_cor_em({t}, {a[0]})",
                    cor)
            if nome == "é_radial":
                return (envolver(f"{t}.radial", logico), logico)
        if tipo_base == ponto:
            if nome == "somar":
                return simples([vetor],
                               lambda a: f"apr_ponto_somar({t}, "
                                         f"{a[0]})", ponto)
            if nome == "diferença":
                return simples([ponto],
                               lambda a: f"apr_ponto_diferenca({t}, "
                                         f"{a[0]})", vetor)
            if nome == "distância":
                return simples([ponto],
                               lambda a: f"apr_ponto_distancia({t}, "
                                         f"{a[0]})", flut)
            if nome == "interpolar":
                return simples(
                    [ponto, flut],
                    lambda a: f"apr_ponto_interpolar({t}, {a[0]}, "
                              f"{a[1]})", ponto)
        if tipo_base == A.T("Ponto3"):
            p3, v3 = A.T("Ponto3"), A.T("Vetor3")
            if nome == "somar":
                return simples([v3], lambda a:
                               f"apr_ponto3_somar({t}, {a[0]})", p3)
            if nome == "diferença":
                return simples([p3], lambda a:
                               f"apr_ponto3_diferenca({t}, {a[0]})",
                               v3)
            if nome == "distância":
                return simples([p3], lambda a:
                               f"apr_ponto3_distancia({t}, {a[0]})",
                               flut)
            if nome == "interpolar":
                return simples([p3, flut], lambda a:
                               f"apr_ponto3_interpolar({t}, {a[0]}, "
                               f"{a[1]})", p3)
        if tipo_base == A.T("Vetor3"):
            v3 = A.T("Vetor3")
            if nome == "somar":
                return simples([v3], lambda a:
                               f"apr_vetor3_somar({t}, {a[0]})", v3)
            if nome == "subtrair":
                return simples([v3], lambda a:
                               f"apr_vetor3_subtrair({t}, {a[0]})",
                               v3)
            if nome == "escalar":
                return simples([flut], lambda a:
                               f"apr_vetor3_escalar({t}, {a[0]})", v3)
            if nome == "produto_escalar":
                return simples([v3], lambda a:
                               f"apr_vetor3_produto_escalar({t}, "
                               f"{a[0]})", flut)
            if nome == "produto_vetorial":
                return simples([v3], lambda a:
                               f"apr_vetor3_produto_vetorial({t}, "
                               f"{a[0]})", v3)
            if nome == "comprimento":
                return (envolver(f"apr_vetor3_comprimento({t})",
                                 flut), flut)
            if nome == "normalizar":
                return (envolver(f"apr_vetor3_normalizar({t})", v3),
                        v3)
            if nome == "refletir":
                return simples([v3], lambda a:
                               f"apr_vetor3_refletir({t}, {a[0]})",
                               v3)
        if tipo_base == A.T("Forma"):
            if nome == "transformada":
                return simples(
                    [A.T("Ponto3"), A.T("Vetor3"), A.T("Vetor3")],
                    lambda a: f"apr_forma3_transformada({t}, "
                              f"{a[0]}, {a[1]}, {a[2]})",
                    A.T("Forma"))
        if tipo_base == A.T("Cena"):
            cena = A.T("Cena")
            if nome == "com_forma":
                return simples([A.T("Forma")], lambda a:
                               f"apr_cena_com_forma({t}, {a[0]})",
                               cena)
            if nome == "com_luz":
                return simples([A.T("Luz3")], lambda a:
                               f"apr_cena_com_luz({t}, {a[0]})", cena)
            if nome == "quantidade_formas":
                return (envolver(f"{t}.qtd_formas", inteiro),
                        inteiro)
            if nome == "quantidade_luzes":
                return (envolver(f"{t}.qtd_luzes", inteiro), inteiro)
            if nome == "renderizar":
                return simples(
                    [A.T("Câmera"), inteiro, inteiro, inteiro],
                    lambda a: f"apr_cena_renderizar({t}, {a[0]}, "
                              f"{a[1]}, {a[2]}, {a[3]}, {no[1]})",
                    imagem)
        if tipo_base == A.T("Vídeo"):
            if nome == "quantidade_quadros":
                return (envolver(f"{t}.qtd_quadros", inteiro),
                        inteiro)
            if nome == "largura":
                return (envolver(
                    f"({t}.qtd_quadros ? {t}.quadros[0].largura : 0)",
                    inteiro), inteiro)
            if nome == "altura":
                return (envolver(
                    f"({t}.qtd_quadros ? {t}.quadros[0].altura : 0)",
                    inteiro), inteiro)
            if nome == "duração":
                return (envolver(
                    f"((double){t}.qtd_quadros / "
                    f"(double){t}.quadros_por_segundo)",
                    A.T("Flutuante")), A.T("Flutuante"))
            if nome == "para_gif":
                return simples([], lambda a:
                               f"apr_video_para_gif({t})",
                               A.T("Octetos"))
            if nome == "quadro":
                tipo_op = A.T("Opcional", imagem)
                decls, temps, extras = self._args_temps(
                    args, [inteiro], env, retorno_fn)
                corpo = (
                    decls +
                    f"({temps[0]} >= 0 && "
                    f"{temps[0]} < {t}.qtd_quadros) ? "
                    f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(imagem, f'{t}.quadros[{temps[0]}]')])} : "
                    f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
                return (envolver(corpo, tipo_op, extras=extras),
                        tipo_op)
        if tipo_base == A.T("Fonte"):
            if nome == "largura":
                return simples(
                    [texto, flut],
                    lambda a: f"apr_fonte_largura({t}, {a[0]}, "
                              f"{a[1]})", flut)
            if nome in ("ascendente", "descendente",
                        "altura_linha"):
                qual = {"ascendente": 0, "descendente": 1,
                        "altura_linha": 2}[nome]
                return simples(
                    [flut],
                    lambda a: f"apr_fonte_medida({t}, {a[0]}, "
                              f"{qual})", flut)
            if nome == "quantidade_glifos":
                return (envolver(
                    f"apr_fonte_quantidade_glifos({t})", inteiro),
                    inteiro)
            if nome == "unidades_por_em":
                return (envolver(
                    f"apr_fonte_unidades_por_em({t})", inteiro),
                    inteiro)
            if nome == "selo":
                return (envolver(
                    f"apr_octetos_selo_bytes({t}.octetos.dados, "
                    f"{t}.octetos.quantidade)", inteiro), inteiro)
        if tipo_base == vetor:
            if nome == "somar":
                return simples([vetor],
                               lambda a: f"apr_vetor_somar({t}, "
                                         f"{a[0]})", vetor)
            if nome == "subtrair":
                return simples([vetor],
                               lambda a: f"apr_vetor_subtrair({t}, "
                                         f"{a[0]})", vetor)
            if nome == "escalar":
                return simples([flut],
                               lambda a: f"apr_vetor_escalar({t}, "
                                         f"{a[0]})", vetor)
            if nome == "produto_escalar":
                return simples(
                    [vetor],
                    lambda a: f"apr_vetor_produto_escalar({t}, "
                              f"{a[0]})", flut)
            if nome == "comprimento":
                return (envolver(f"apr_vetor_comprimento({t})",
                                 flut), flut)
            if nome == "normalizar":
                return (envolver(f"apr_vetor_normalizar({t})",
                                 vetor), vetor)
            if nome == "girar":
                return simples([flut],
                               lambda a: f"apr_vetor_girar({t}, "
                                         f"{a[0]})", vetor)
            if nome == "ângulo":
                return (envolver(f"apr_vetor_angulo({t})", flut),
                        flut)
            if nome == "refletir":
                return simples(
                    [vetor],
                    lambda a: f"apr_vetor_refletir({t}, {a[0]})",
                    vetor)
            if nome == "perpendicular":
                return (envolver(
                    f"(AprVetor){{-({t}).y, ({t}).x}}", vetor),
                    vetor)
            if nome == "produto_cruzado":
                return simples(
                    [vetor],
                    lambda a: f"(({t}).x * {a[0]}.y - "
                              f"({t}).y * {a[0]}.x)", flut)
        if tipo_base == A.T("Transformação"):
            if nome == "compor":
                return simples(
                    [A.T("Transformação")],
                    lambda a: f"apr_transformacao_compor({t}, "
                              f"{a[0]})", A.T("Transformação"))
            if nome == "aplicar":
                return simples(
                    [ponto],
                    lambda a: f"apr_transformacao_aplicar({t}, "
                              f"{a[0]})", ponto)
            if nome == "aplicar_vetor":
                return simples(
                    [vetor],
                    lambda a: f"apr_transformacao_aplicar_vetor("
                              f"{t}, {a[0]})", vetor)
            if nome == "inverter":
                tipo_op = A.T("Opcional", A.T("Transformação"))
                tr = self.temp()
                corpo = (
                    f"AprOpcionalTransformacao {tr} = "
                    f"apr_transformacao_inverter({t}); "
                    f"{tr}.algum ? "
                    f"{self.construtor_c(tipo_op, 'Algum', [f'{tr}.valor'])} : "
                    f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
                return envolver(corpo, tipo_op), tipo_op
        if tipo_base == A.T("Ruído"):
            if nome == "valor2d":
                return simples([flut, flut],
                               lambda a: f"apr_ruido_valor2d({t}, "
                                         f"{a[0]}, {a[1]})", flut)
            if nome == "fbm":
                return simples([flut, flut, inteiro],
                               lambda a: f"apr_ruido_fbm({t}, "
                                         f"{a[0]}, {a[1]}, {a[2]})",
                               flut)
            if nome == "semente":
                return (envolver(f"{t}.semente", inteiro), inteiro)
            if nome == "gradiente":
                return simples(
                    [flut, flut, flut],
                    lambda a: f"apr_ruido_gradiente({t}, {a[0]}, "
                              f"{a[1]}, {a[2]})", vetor)
            if nome == "crista":
                return simples(
                    [flut, flut, inteiro],
                    lambda a: f"apr_ruido_crista({t}, {a[0]}, "
                              f"{a[1]}, {a[2]})", flut)
            if nome == "turbulência":
                return simples(
                    [flut, flut, inteiro],
                    lambda a: f"apr_ruido_turbulencia({t}, {a[0]}, "
                              f"{a[1]}, {a[2]})", flut)
            if nome == "fbm_torcido":
                return simples(
                    [flut, flut, inteiro, flut],
                    lambda a: f"apr_ruido_fbm_torcido({t}, {a[0]}, "
                              f"{a[1]}, {a[2]}, {a[3]})", flut)
        if tipo_base == octetos:
            return self.metodo_octetos(no, t, envolver, env,
                                       retorno_fn)
        if tipo_base == A.T("Mistura"):
            if nome == "nome":
                return (envolver(f"apr_mistura_nome({t})", texto),
                        texto)
        if tipo_base == imagem:
            return self.metodo_imagem(no, t, envolver, env,
                                      retorno_fn)
        if tipo_base == A.T("MontadorDeImagem"):
            return self.metodo_montador(no, t, envolver, env,
                                        retorno_fn)
        if tipo_base[0] == "capacidade" and \
                tipo_base[1] == "Aleatório":
            return self.metodo_aleatorio(no, t, envolver, env,
                                         esperado, retorno_fn)
        if tipo_base[0] == "capacidade" and tipo_base[1] in (
                "LeituraDeArquivos", "EscritaDeArquivos"):
            return self.metodo_arquivos(no, t, envolver, tipo_base,
                                        env, retorno_fn)
        self.fora(f"{A.nome_tipo(tipo_base)}.{nome} no gerador "
                  "nativo", no)

    def metodo_octetos(self, no, t, envolver, env, retorno_fn):
        nome, args = no[4], no[5]
        inteiro, texto = A.T("Inteiro"), A.T("Texto")
        logico, octetos = A.T("Lógico"), A.T("Octetos")

        def simples(tipos, corpo_fn, tipo_resultado):
            decls, temps, extras = self._args_temps(
                args, tipos, env, retorno_fn)
            return (envolver(decls + corpo_fn(temps),
                             tipo_resultado, extras=extras),
                    tipo_resultado)

        if nome == "quantidade":
            return envolver(f"{t}.quantidade", inteiro), inteiro
        if nome == "está_vazio":
            return envolver(f"({t}.quantidade == 0)", logico), logico
        if nome == "obter":
            tipo_op = A.T("Opcional", inteiro)
            decls, temps, extras = self._args_temps(
                args, [inteiro], env, retorno_fn)
            tr = self.temp()
            corpo = (decls +
                     f"AprOpcionalInteiro {tr} = "
                     f"apr_octetos_obter({t}, {temps[0]}); "
                     f"{tr}.algum ? "
                     f"{self.construtor_c(tipo_op, 'Algum', [f'{tr}.valor'])} : "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return envolver(corpo, tipo_op, extras=extras), tipo_op
        if nome == "fatiar":
            return simples(
                [inteiro, inteiro],
                lambda a: f"apr_octetos_fatiar({t}, {a[0]}, {a[1]})",
                octetos)
        if nome == "concatenar":
            return simples(
                [octetos],
                lambda a: f"apr_octetos_concatenar({t}, {a[0]})",
                octetos)
        if nome == "acrescentar":
            decls, temps, extras = self._args_temps(
                args, [inteiro], env, retorno_fn)
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeTexto"))
            erro = self.construtor_c(tipo_erro, "ForaDoIntervalo",
                                     [f"{tr}.numero"])
            corpo_res, tipo_res = self._resultado_simples(
                octetos, tipo_erro, f"{tr}.estado",
                f"{tr}.octetos", erro)
            corpo = (decls +
                     f"AprResultadoOctetos {tr} = "
                     f"apr_octetos_acrescentar({t}, {temps[0]}); "
                     + corpo_res)
            return envolver(corpo, tipo_res, extras=extras), tipo_res
        if nome == "repetir":
            return simples(
                [inteiro],
                lambda a: f"apr_octetos_repetir({t}, {a[0]}, "
                          f"{no[1]})", octetos)
        if nome == "para_lista":
            tipo_lista = A.T("Lista", inteiro)
            prefixo = self.prefixo_arb(tipo_lista)
            tarr, ti = self.temp(), self.temp()
            corpo = (
                f"int64_t *{tarr} = apr_aloca_versao("
                f"sizeof(int64_t) * ({t}.quantidade ? "
                f"{t}.quantidade : 1)); "
                f"for (int64_t {ti} = 0; {ti} < {t}.quantidade; "
                f"{ti}++) {tarr}[{ti}] = {t}.dados[{ti}]; "
                f"{prefixo}_de_array_adotado({tarr}, "
                f"{t}.quantidade, {t}.quantidade)")
            return envolver(corpo, tipo_lista), tipo_lista
        if nome == "para_hexadecimal":
            return (envolver(f"apr_octetos_para_hexadecimal({t})",
                             texto), texto)
        if nome in ("para_inteiro16", "para_inteiro32",
                    "para_inteiro64"):
            tamanho = {"para_inteiro16": 2, "para_inteiro32": 4,
                       "para_inteiro64": 8}[nome]
            tipo_op = A.T("Opcional", inteiro)
            decls, temps, extras = self._args_temps(
                args, [logico], env, retorno_fn)
            tr = self.temp()
            corpo = (decls +
                     f"AprOpcionalInteiro {tr} = "
                     f"apr_octetos_para_inteiro({t}, {tamanho}, "
                     f"{temps[0]}); {tr}.algum ? "
                     f"{self.construtor_c(tipo_op, 'Algum', [f'{tr}.valor'])} : "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return envolver(corpo, tipo_op, extras=extras), tipo_op
        if nome == "para_texto":
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeTexto"))
            erro = self.construtor_c(tipo_erro, "NãoÉUtf8", [])
            corpo_res, tipo_res = self._resultado_simples(
                texto, tipo_erro, f"{tr}.estado", f"{tr}.texto",
                erro)
            corpo = (f"AprResultadoTexto {tr} = "
                     f"apr_octetos_para_texto({t}); " + corpo_res)
            return envolver(corpo, tipo_res), tipo_res
        if nome == "crc32":
            return envolver(f"apr_octetos_crc32({t})", inteiro), \
                inteiro
        if nome == "adler32":
            return envolver(f"apr_octetos_adler32({t})", inteiro), \
                inteiro
        if nome == "comprimir":
            return (envolver(f"apr_octetos_comprimir({t})", octetos),
                    octetos)
        if nome == "descomprimir":
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeCompressão"))
            erro = self.construtor_c(tipo_erro, "DadosInválidos", [])
            corpo_res, tipo_res = self._resultado_simples(
                octetos, tipo_erro, f"{tr}.estado",
                f"{tr}.octetos", erro)
            corpo = (f"AprResultadoOctetos {tr} = "
                     f"apr_octetos_descomprimir({t}); " + corpo_res)
            return envolver(corpo, tipo_res), tipo_res
        if nome == "selo":
            return (envolver(
                f"apr_octetos_selo_bytes({t}.dados, "
                f"{t}.quantidade)", inteiro), inteiro)
        self.fora(f"Octetos.{nome} no gerador nativo", no)

    def metodo_imagem(self, no, t, envolver, env, retorno_fn):
        nome, args = no[4], no[5]
        inteiro, flut = A.T("Inteiro"), A.T("Flutuante")
        logico, cor, ponto = A.T("Lógico"), A.T("Cor"), A.T("Ponto")
        imagem, octetos = A.T("Imagem"), A.T("Octetos")

        def simples(tipos, corpo_fn, tipo_resultado=imagem):
            decls, temps, extras = self._args_temps(
                args, tipos, env, retorno_fn)
            return (envolver(decls + corpo_fn(temps),
                             tipo_resultado, extras=extras),
                    tipo_resultado)

        if nome == "largura":
            return envolver(f"{t}.largura", inteiro), inteiro
        if nome == "altura":
            return envolver(f"{t}.altura", inteiro), inteiro
        if nome == "quantidade":
            return (envolver(f"({t}.largura * {t}.altura)", inteiro),
                    inteiro)
        if nome == "está_vazio":
            return (envolver(f"({t}.largura == 0)", logico), logico)
        if nome == "obter":
            tipo_op = A.T("Opcional", cor)
            decls, temps, extras = self._args_temps(
                args, [inteiro, inteiro], env, retorno_fn)
            tr = self.temp()
            corpo = (decls +
                     f"AprOpcionalCor {tr} = apr_imagem_obter({t}, "
                     f"{temps[0]}, {temps[1]}); {tr}.algum ? "
                     f"{self.construtor_c(tipo_op, 'Algum', [f'{tr}.cor'])} : "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return envolver(corpo, tipo_op, extras=extras), tipo_op
        if nome == "preencher":
            return simples([cor],
                           lambda a: f"apr_imagem_preencher({t}, "
                                     f"{a[0]})")
        if nome == "ponto":
            return simples([inteiro, inteiro, cor],
                           lambda a: f"apr_imagem_ponto({t}, {a[0]}, "
                                     f"{a[1]}, {a[2]})")
        if nome == "linha":
            return simples([ponto, ponto, flut, cor],
                           lambda a: f"apr_imagem_linha({t}, {a[0]}, "
                                     f"{a[1]}, {a[2]}, {a[3]})")
        if nome == "retângulo":
            return simples([flut, flut, flut, flut, cor],
                           lambda a: f"apr_imagem_retangulo({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]}, {a[4]})")
        if nome == "retângulo_contorno":
            return simples([flut, flut, flut, flut, flut, cor],
                           lambda a: f"apr_imagem_retangulo_contorno"
                                     f"({t}, {a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]}, {a[4]}, {a[5]})")
        if nome == "círculo":
            return simples([ponto, flut, cor],
                           lambda a: f"apr_imagem_circulo({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]})")
        if nome == "círculo_contorno":
            return simples([ponto, flut, flut, cor],
                           lambda a: f"apr_imagem_circulo_contorno"
                                     f"({t}, {a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]})")
        if nome == "elipse":
            return simples([ponto, flut, flut, flut, cor],
                           lambda a: f"apr_imagem_elipse({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]}, {a[4]})")
        if nome == "triângulo":
            decls, temps, extras = self._args_temps(
                args, [ponto, ponto, ponto, cor], env, retorno_fn)
            tarr = self.temp()
            corpo = (decls +
                     f"AprPonto {tarr}[3] = {{{temps[0]}, "
                     f"{temps[1]}, {temps[2]}}}; "
                     f"apr_imagem_poligono({t}, {tarr}, 3, "
                     f"{temps[3]})")
            return envolver(corpo, imagem, extras=extras), imagem
        if nome == "polígono":
            tipo_lista = A.T("Lista", ponto)
            decls, temps, extras = self._args_temps(
                args, [tipo_lista, cor], env, retorno_fn)
            prefixo = self.prefixo_arb(tipo_lista)
            tarr, ti = self.temp(), self.temp()
            corpo = (decls +
                     f"AprPonto *{tarr} = apr_aloca_versao("
                     f"sizeof(AprPonto) * ({temps[0]}.quantidade ? "
                     f"{temps[0]}.quantidade : 1)); "
                     f"for (int64_t {ti} = 0; {ti} < "
                     f"{temps[0]}.quantidade; {ti}++) "
                     f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                     f"{ti}); "
                     f"AprImagem _im = apr_imagem_poligono({t}, "
                     f"{tarr}, {temps[0]}.quantidade, {temps[1]}); "
                     f"apr_libera_versao({tarr}); _im")
            return envolver(corpo, imagem, extras=extras), imagem
        if nome == "montador":
            montador = A.T("MontadorDeImagem")
            return (envolver(f"apr_imagem_montador({t})", montador),
                    montador)
        if nome == "misturar":
            return simples(
                [imagem, A.T("Mistura"), flut],
                lambda a: f"apr_imagem_misturar({t}, {a[0]}, "
                          f"{a[1]}, {a[2]})")
        if nome == "desfocar":
            return simples(
                [flut],
                lambda a: f"apr_imagem_desfocar({t}, {a[0]})")
        if nome == "brilho":
            return simples(
                [flut, flut],
                lambda a: f"apr_imagem_brilho({t}, {a[0]}, {a[1]})")
        if nome == "mapear_tom":
            return simples(
                [flut, flut, flut],
                lambda a: f"apr_imagem_mapear_tom({t}, {a[0]}, "
                          f"{a[1]}, {a[2]})")
        if nome == "vinheta":
            return simples(
                [flut, flut],
                lambda a: f"apr_imagem_vinheta({t}, {a[0]}, {a[1]})")
        if nome == "reduzir":
            return simples(
                [inteiro],
                lambda a: f"apr_imagem_reduzir({t}, {a[0]})")
        if nome == "textura_ruído":
            return simples(
                [A.T("Ruído"), flut, cor, cor, flut,
                 A.T("Mistura")],
                lambda a: f"apr_imagem_textura_ruido({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]}, {a[4]}, {a[5]})")
        if nome == "iluminar_relevo":
            return simples(
                [A.T("Ruído"), flut, flut, A.T("Luz")],
                lambda a: f"apr_imagem_iluminar_relevo({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]})")
        if nome == "névoa":
            return simples(
                [cor, flut, flut],
                lambda a: f"apr_imagem_nevoa({t}, {a[0]}, {a[1]}, "
                          f"{a[2]})")
        if nome == "sobrepor":
            return simples(
                [imagem, inteiro, inteiro, flut],
                lambda a: f"apr_imagem_sobrepor({t}, {a[0]}, {a[1]}, "
                          f"{a[2]}, {a[3]})")
        if nome == "texto":
            return simples(
                [A.T("Texto"), inteiro, inteiro, inteiro, cor],
                lambda a: f"apr_imagem_texto({t}, {a[0]}, {a[1]}, "
                          f"{a[2]}, {a[3]}, {a[4]})")
        if nome == "texto_vetorial":
            return simples(
                [A.T("Texto"), flut, flut, flut, flut, flut, cor],
                lambda a: f"apr_imagem_texto_vetorial({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]}, {a[4]}, "
                          f"{a[5]}, {a[6]})")
        if nome == "texto_fonte":
            return simples(
                [A.T("Fonte"), A.T("Texto"), flut, flut, flut, cor],
                lambda a: f"apr_imagem_texto_fonte({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]}, {a[4]}, "
                          f"{a[5]})")
        if nome == "gradiente_vertical":
            return simples(
                [cor, cor],
                lambda a: f"apr_imagem_gradiente_vertical({t}, "
                          f"{a[0]}, {a[1]})")
        if nome == "gradiente_retângulo":
            return simples(
                [flut, flut, flut, flut, cor, cor],
                lambda a: f"apr_imagem_gradiente_retangulo({t}, "
                          f"{a[0]}, {a[1]}, {a[2]}, {a[3]}, "
                          f"{a[4]}, {a[5]})")
        if nome == "retângulo_arredondado":
            return simples(
                [flut, flut, flut, flut, flut, cor],
                lambda a: f"apr_imagem_retangulo_arredondado({t}, "
                          f"{a[0]}, {a[1]}, {a[2]}, {a[3]}, "
                          f"{a[4]}, {a[5]})")
        if nome == "cartão":
            return simples(
                [flut, flut, flut, flut, flut, cor, cor],
                lambda a: f"apr_imagem_cartao({t}, {a[0]}, {a[1]}, "
                          f"{a[2]}, {a[3]}, {a[4]}, {a[5]}, "
                          f"{a[6]})")
        if nome == "transicionar":
            return simples(
                [imagem, flut],
                lambda a: f"apr_imagem_transicionar({t}, {a[0]}, "
                          f"{a[1]})")
        if nome == "para_grade":
            tipo_grade = A.T("Grade", cor)
            tipo_dados = A.T("Lista", cor)
            prefixo = self.prefixo_arb(tipo_dados)
            tarr, ti = self.temp(), self.temp()
            corpo = (
                f"AprCor *{tarr} = apr_aloca_versao(sizeof(AprCor) * "
                f"({t}.largura * {t}.altura ? "
                f"{t}.largura * {t}.altura : 1)); "
                f"for (int64_t {ti} = 0; {ti} < "
                f"{t}.largura * {t}.altura; {ti}++) "
                f"{tarr}[{ti}] = (AprCor){{{t}.dados[{ti} * 4], "
                f"{t}.dados[{ti} * 4 + 1], {t}.dados[{ti} * 4 + 2], "
                f"{t}.dados[{ti} * 4 + 3]}}; "
                f"({self.nome_c_tipo(tipo_grade)}){{{t}.largura, "
                f"{t}.altura, {prefixo}_de_array_adotado({tarr}, "
                f"{t}.largura * {t}.altura, "
                f"{t}.largura * {t}.altura)}}")
            return envolver(corpo, tipo_grade), tipo_grade
        if nome == "para_png":
            return (envolver(f"apr_imagem_para_png({t})", octetos),
                    octetos)
        self.fora(f"Imagem.{nome} no gerador nativo", no)

    def metodo_montador(self, no, t, envolver, env, retorno_fn):
        nome, args = no[4], no[5]
        inteiro, flut = A.T("Inteiro"), A.T("Flutuante")
        cor, ponto = A.T("Cor"), A.T("Ponto")
        imagem = A.T("Imagem")
        montador = A.T("MontadorDeImagem")

        def simples(tipos, corpo_fn, tipo_resultado=A.T("Unidade")):
            decls, temps, extras = self._args_temps(
                args, tipos, env, retorno_fn)
            # montador consome a referência da base e devolve a
            # mesma posse: envolver não solta a base de novo
            return (envolver(decls + corpo_fn(temps) + "; 0",
                             tipo_resultado, extras=extras,
                             transferir_base=True),
                    tipo_resultado)

        if nome == "largura":
            return envolver(f"{t}.imagem.largura", inteiro), inteiro
        if nome == "altura":
            return envolver(f"{t}.imagem.altura", inteiro), inteiro
        if nome == "congelar":
            return (envolver(f"apr_montador_congelar({t})", imagem),
                    imagem)
        if nome == "camada":
            return simples(
                [imagem, A.T("Mistura"), flut],
                lambda a: f"apr_montador_camada({t}, {a[0]}, "
                          f"{a[1]}, {a[2]})")
        if nome == "preencher":
            return simples([cor],
                           lambda a: f"apr_montador_preencher({t}, "
                                     f"{a[0]})")
        if nome == "ponto":
            return simples([inteiro, inteiro, cor],
                           lambda a: f"apr_montador_ponto({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]})")
        if nome == "linha":
            return simples([ponto, ponto, flut, cor],
                           lambda a: f"apr_montador_linha({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]})")
        if nome == "retângulo":
            return simples([flut, flut, flut, flut, cor],
                           lambda a: f"apr_montador_retangulo({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]}, {a[4]})")
        if nome == "retângulo_contorno":
            return simples(
                [flut, flut, flut, flut, flut, cor],
                lambda a: f"apr_montador_retangulo_contorno"
                          f"({t}, {a[0]}, {a[1]}, {a[2]}, "
                          f"{a[3]}, {a[4]}, {a[5]})")
        if nome == "círculo":
            return simples([ponto, flut, cor],
                           lambda a: f"apr_montador_circulo({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]})")
        if nome == "círculo_contorno":
            return simples(
                [ponto, flut, flut, cor],
                lambda a: f"apr_montador_circulo_contorno"
                          f"({t}, {a[0]}, {a[1]}, {a[2]}, {a[3]})")
        if nome == "elipse":
            return simples([ponto, flut, flut, flut, cor],
                           lambda a: f"apr_montador_elipse({t}, "
                                     f"{a[0]}, {a[1]}, {a[2]}, "
                                     f"{a[3]}, {a[4]})")
        if nome == "triângulo":
            decls, temps, extras = self._args_temps(
                args, [ponto, ponto, ponto, cor], env, retorno_fn)
            tarr = self.temp()
            corpo = (decls +
                     f"AprPonto {tarr}[3] = {{{temps[0]}, "
                     f"{temps[1]}, {temps[2]}}}; "
                     f"apr_montador_poligono({t}, {tarr}, 3, "
                     f"{temps[3]})")
            return (envolver(corpo + "; 0", A.T("Unidade"),
                             extras=extras,
                             transferir_base=True), A.T("Unidade"))
        if nome == "polígono":
            tipo_lista = A.T("Lista", ponto)
            decls, temps, extras = self._args_temps(
                args, [tipo_lista, cor], env, retorno_fn)
            prefixo = self.prefixo_arb(tipo_lista)
            tarr, ti = self.temp(), self.temp()
            corpo = (decls +
                     f"AprPonto *{tarr} = apr_aloca_versao("
                     f"sizeof(AprPonto) * ({temps[0]}.quantidade ? "
                     f"{temps[0]}.quantidade : 1)); "
                     f"for (int64_t {ti} = 0; {ti} < "
                     f"{temps[0]}.quantidade; {ti}++) "
                     f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                     f"{ti}); "
                     f"AprMontador _m = apr_montador_poligono({t}, "
                     f"{tarr}, {temps[0]}.quantidade, {temps[1]}); "
                     f"apr_libera_versao({tarr}); _m")
            return (envolver(corpo + "; 0", A.T("Unidade"),
                             extras=extras,
                             transferir_base=True), A.T("Unidade"))
        if nome == "texto_vetorial":
            return simples(
                [A.T("Texto"), flut, flut, flut, flut, flut, cor],
                lambda a: f"apr_montador_texto_vetorial({t}, "
                          f"{a[0]}, {a[1]}, {a[2]}, {a[3]}, "
                          f"{a[4]}, {a[5]}, {a[6]})")
        if nome == "texto_fonte":
            return simples(
                [A.T("Fonte"), A.T("Texto"), flut, flut, flut, cor],
                lambda a: f"apr_montador_texto_fonte({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]}, {a[4]}, "
                          f"{a[5]})")
        if nome == "gradiente_vertical":
            return simples(
                [cor, cor],
                lambda a: f"apr_montador_gradiente_vertical({t}, "
                          f"{a[0]}, {a[1]})")
        if nome == "gradiente_retângulo":
            return simples(
                [flut, flut, flut, flut, cor, cor],
                lambda a: f"apr_montador_gradiente_retangulo({t}, "
                          f"{a[0]}, {a[1]}, {a[2]}, {a[3]}, "
                          f"{a[4]}, {a[5]})")
        if nome == "retângulo_arredondado":
            return simples(
                [flut, flut, flut, flut, flut, cor],
                lambda a: f"apr_montador_retangulo_arredondado"
                          f"({t}, {a[0]}, {a[1]}, {a[2]}, "
                          f"{a[3]}, {a[4]}, {a[5]})")
        if nome == "cartão":
            return simples(
                [flut, flut, flut, flut, flut, cor, cor],
                lambda a: f"apr_montador_cartao({t}, {a[0]}, "
                          f"{a[1]}, {a[2]}, {a[3]}, {a[4]}, "
                          f"{a[5]}, {a[6]})")
        if nome == "transicionar":
            return simples(
                [imagem, flut],
                lambda a: f"apr_montador_transicionar({t}, {a[0]}, "
                          f"{a[1]})")
        self.fora(f"MontadorDeImagem.{nome} no gerador nativo", no)

    def metodo_aleatorio(self, no, t, envolver, env, esperado,
                         retorno_fn):
        nome, args = no[4], no[5]
        inteiro, flut = A.T("Inteiro"), A.T("Flutuante")
        if nome == "flutuante":
            return (envolver(f"apr_aleatorio_flutuante({t})", flut),
                    flut)
        if nome == "inteiro_entre":
            decls, temps, extras = self._args_temps(
                args, [inteiro, inteiro], env, retorno_fn)
            tr = self.temp()
            tipo_erro = self._canon(("usuario", "ErroDeConta"))
            erro = self.construtor_c(tipo_erro, "IntervaloVazio", [])
            corpo_res, tipo_res = self._resultado_simples(
                inteiro, tipo_erro, f"{tr}.estado", f"{tr}.valor",
                erro)
            corpo = (decls +
                     f"AprResultadoInteiroConta {tr} = "
                     f"apr_aleatorio_inteiro_entre({t}, {temps[0]}, "
                     f"{temps[1]}); " + corpo_res)
            return envolver(corpo, tipo_res, extras=extras), tipo_res
        if nome in ("escolher", "embaralhar"):
            # elemento vem do argumento (lista já conferida)
            codigo_lista, tipo_lista = self.expr(
                args[0], env, None, retorno_fn)
            elem = tipo_lista[1]
            elem_c = self.nome_c_tipo(elem)
            prefixo = self.prefixo_arb(tipo_lista)
            tl = self.temp()
            decl_lista = (f"{self.nome_c_tipo(tipo_lista)} {tl} = "
                          f"{codigo_lista}; ")
            if nome == "escolher":
                tipo_op = A.T("Opcional", elem)
                tr, tres = self.temp(), self.temp()
                item = self.reter_codigo(
                    elem, f"{prefixo}_item_em({tl}, {tr}.valor)")
                corpo = (decl_lista +
                         f"{self.nome_c_tipo(tipo_op)} {tres} = "
                         f"{tl}.quantidade == 0 ? "
                         f"{self.construtor_c(tipo_op, 'Nenhum', [])} : "
                         f"({{ AprResultadoInteiroConta {tr} = "
                         f"apr_aleatorio_inteiro_entre({t}, 0, "
                         f"{tl}.quantidade - 1); "
                         f"{self.construtor_c(tipo_op, 'Algum', [item])}; }}); "
                         + self.soltar_codigo(tipo_lista, tl)
                         + tres)
                return envolver(corpo, tipo_op), tipo_op
            tarr, ti, tj, tres = (self.temp(), self.temp(),
                                  self.temp(), self.temp())
            corpo = (decl_lista +
                     f"{elem_c} *{tarr} = apr_aloca_versao("
                     f"sizeof({elem_c}) * ({tl}.quantidade ? "
                     f"{tl}.quantidade : 1)); "
                     f"for (int64_t {ti} = 0; {ti} < "
                     f"{tl}.quantidade; {ti}++) "
                     f"{tarr}[{ti}] = "
                     + self.reter_codigo(
                         elem, f"{prefixo}_item_em({tl}, {ti})")
                     + f"; "
                     f"for (int64_t {ti} = {tl}.quantidade - 1; "
                     f"{ti} > 0; {ti}--) {{ "
                     f"int64_t {tj} = apr_aleatorio_inteiro_entre("
                     f"{t}, 0, {ti}).valor; "
                     f"{elem_c} _troca = {tarr}[{ti}]; "
                     f"{tarr}[{ti}] = {tarr}[{tj}]; "
                     f"{tarr}[{tj}] = _troca; }} "
                     f"{self.nome_c_tipo(tipo_lista)} {tres} = "
                     f"{prefixo}_de_array_adotado({tarr}, "
                     f"{tl}.quantidade, {tl}.quantidade); "
                     + self.soltar_codigo(tipo_lista, tl)
                     + tres)
            return envolver(corpo, tipo_lista), tipo_lista
        self.fora(f"Aleatório.{nome} no gerador nativo", no)

    def metodo_arquivos(self, no, t, envolver, tipo_base, env,
                        retorno_fn):
        nome, args = no[4], no[5]
        texto, logico = A.T("Texto"), A.T("Lógico")
        octetos, unidade = A.T("Octetos"), A.T("Unidade")
        if nome == "restrita_a":
            decls, temps, extras = self._args_temps(
                args, [texto], env, retorno_fn)
            return (envolver(
                decls + f"apr_arquivos_restrita_a({t}, {temps[0]})",
                tipo_base, extras=extras), tipo_base)
        if nome == "existe":
            decls, temps, extras = self._args_temps(
                args, [texto], env, retorno_fn)
            return (envolver(
                decls + f"apr_arquivos_existe({t}, {temps[0]})"
                        ".existe",
                logico, extras=extras), logico)
        # operações com Resultado<_, ErroDeArquivo>
        operacoes = {
            "ler_texto": ([texto], texto, "texto",
                          f"apr_arquivos_ler_octetos({t}, {{0}}, "
                          "true)"),
            "ler_octetos": ([texto], octetos, "octetos",
                            f"apr_arquivos_ler_octetos({t}, {{0}}, "
                            "false)"),
            "listar": ([texto], A.T("Lista", texto), "lista",
                       f"apr_arquivos_listar({t}, {{0}})"),
            "escrever_texto": ([texto, texto], unidade, None,
                               f"apr_arquivos_escrever_texto({t}, "
                               "{0}, {1})"),
            "escrever_octetos": ([texto, octetos], unidade, None,
                                 f"apr_arquivos_escrever_octetos("
                                 f"{t}, {{0}}, {{1}})"),
            "apagar": ([texto], unidade, None,
                       f"apr_arquivos_apagar({t}, {{0}})"),
            "criar_pasta": ([texto], unidade, None,
                            f"apr_arquivos_criar_pasta({t}, {{0}})"),
            "mudar_nome": ([texto, texto], unidade, None,
                           f"apr_arquivos_mudar_nome({t}, {{0}}, "
                           "{1})"),
        }
        if nome not in operacoes:
            self.fora(f"{tipo_base[1]}.{nome} no gerador nativo",
                      no)
        tipos, tipo_valor, campo, chamada = operacoes[nome]
        decls, temps, extras = self._args_temps(
            args, tipos, env, retorno_fn)
        tr = self.temp()
        tipo_erro = self._canon(("usuario", "ErroDeArquivo"))
        tipo_res = A.T("Resultado", tipo_valor, tipo_erro)
        # erro nomeia o caminho original; destino de mudar_nome
        # fora do alcance (estado 6) nomeia o destino
        caminho = self.reter_codigo(texto, temps[0])
        if nome == "mudar_nome":
            caminho = (f"({tr}.estado == 6 ? "
                       f"{self.reter_codigo(texto, temps[1])} : "
                       f"{caminho})")
        variantes = ["NãoEncontrado", "SemPermissão",
                     "ForaDoAlcance", "NãoÉTexto",
                     "FalhaDoSistema"]
        erro_expr = self.construtor_c(
            tipo_erro, "FalhaDoSistema", [caminho])
        for estado in range(5, 0, -1):
            variante = ("ForaDoAlcance" if estado == 3
                        else variantes[estado - 1])
            erro_expr = (
                f"({tr}.estado == {estado} || "
                f"{tr}.estado == 6 && {estado} == 3 ? "
                f"{self.construtor_c(tipo_erro, variante, [caminho])} : "
                f"{erro_expr})")
        valor_c = f"{tr}.{campo}" if campo else "0"
        corpo = (decls +
                 f"AprResultadoArquivo {tr} = "
                 f"{chamada.format(*temps)}; "
                 f"{tr}.estado == 0 ? "
                 f"{self.construtor_c(tipo_res, 'Certo', [valor_c])} : "
                 f"{self.construtor_c(tipo_res, 'Erro', [erro_expr])}")
        return envolver(corpo, tipo_res, extras=extras), tipo_res

    def _resultado_estrangeiro(self, envolver, corpo_chamada,
                               tipo_valor, campo, extras=(),
                               prefixo=""):
        # AprResultadoEstrangeiro -> Resultado<_, ErroEstrangeiro>:
        # estado 1..7 vira variante nomeada com o detalhe
        tr = self.temp()
        tipo_erro = self._canon(("usuario", "ErroEstrangeiro"))
        tipo_res = A.T("Resultado", tipo_valor, tipo_erro)
        variantes = ["BibliotecaNãoEncontrada",
                     "SímboloNãoEncontrado", "AssinaturaInválida",
                     "ArgumentoInválido", "BilheteVencido",
                     "ForaDoAlcance", "FalhaEstrangeira"]
        erro_expr = self.construtor_c(
            tipo_erro, "FalhaEstrangeira", [f"{tr}.detalhe"])
        for estado in range(7, 0, -1):
            erro_expr = (
                f"({tr}.estado == {estado} ? "
                f"{self.construtor_c(tipo_erro, variantes[estado-1], [f'{tr}.detalhe'])} : "
                f"{erro_expr})")
        valor_c = f"{tr}.{campo}" if campo else "0"
        corpo = (prefixo +
                 f"AprResultadoEstrangeiro {tr} = {corpo_chamada}; "
                 f"{tr}.estado == 0 ? "
                 f"{self.construtor_c(tipo_res, 'Certo', [valor_c])} : "
                 f"{self.construtor_c(tipo_res, 'Erro', [erro_expr])}")
        return envolver(corpo, tipo_res, extras=extras), tipo_res

    def metodo_estrangeira(self, no, t, envolver, tipo_base, env,
                           retorno_fn):
        # fatia 17: a intérprete no nativo — mesma semântica do
        # interpretador, bilhete e tradução conferidos na ponte
        nome, args = no[4], no[5]
        texto, inteiro = A.T("Texto"), A.T("Inteiro")
        flut, logico = A.T("Flutuante"), A.T("Lógico")
        octetos, unidade = A.T("Octetos"), A.T("Unidade")
        valor_est = A.T("ValorEstrangeiro")
        if tipo_base == ("capacidade", "Estrangeiras"):
            if nome == "restritas_a":
                decls, temps, extras = self._args_temps(
                    args, [A.T("Lista", texto)], env, retorno_fn)
                return (envolver(
                    decls + f"apr_estrangeiras_restritas_a({t}, "
                            f"{temps[0]})",
                    tipo_base, extras=extras), tipo_base)
            if nome == "abrir":
                decls, temps, extras = self._args_temps(
                    args, [texto], env, retorno_fn)
                return self._resultado_estrangeiro(
                    envolver,
                    f"apr_estrangeiras_abrir({t}, {temps[0]})",
                    A.T("BibliotecaEstrangeira"), "biblioteca",
                    extras=extras, prefixo=decls)
        if tipo_base[0] == "BibliotecaEstrangeira":
            if nome == "declarar":
                decls, temps, extras = self._args_temps(
                    args, [texto, texto], env, retorno_fn)
                return self._resultado_estrangeiro(
                    envolver,
                    f"apr_biblioteca_declarar({t}, "
                            f"{temps[0]}, {temps[1]})",
                    A.T("FunçãoEstrangeira"), "funcao",
                    extras=extras, prefixo=decls)
            simples = {"nome": (f"apr_biblioteca_nome({t})", texto),
                       "está_aberta":
                           (f"apr_biblioteca_esta_aberta({t})", logico),
                       "fechar":
                           (f"apr_biblioteca_fechar({t})", unidade)}
            if nome in simples:
                corpo, tipo = simples[nome]
                return envolver(corpo, tipo), tipo
        if tipo_base[0] == "FunçãoEstrangeira":
            if nome in ("nome", "assinatura"):
                return (envolver(f"apr_funcao_{nome}({t})", texto),
                        texto)
            if nome == "chamar":
                tipo_lista = A.T("Lista", valor_est)
                decls, temps, extras = self._args_temps(
                    args, [tipo_lista], env, retorno_fn)
                prefixo = self.prefixo_arb(tipo_lista)
                tarr, ti = self.temp(), self.temp()
                corpo = (
                    f"AprValorEstrangeiro *{tarr} = apr_aloca_versao("
                    f"sizeof(AprValorEstrangeiro) * "
                    f"({temps[0]}.quantidade ? {temps[0]}.quantidade "
                    f": 1)); "
                    f"for (int64_t {ti} = 0; {ti} < "
                    f"{temps[0]}.quantidade; {ti}++) "
                    f"{tarr}[{ti}] = {prefixo}_item_em({temps[0]}, "
                    f"{ti}); "
                    f"apr_funcao_chamar({t}, {tarr}, "
                    f"{temps[0]}.quantidade)")
                # célula/memória negociada volta com bilhete: a
                # lista do chamador não é reescrita (valor), quem
                # guarda a célula lê conteúdo() — bilhete da
                # célula original segue sem biblioteca até fechar
                # ser conferido pelo conteúdo devolvido
                return self._resultado_estrangeiro(
                    envolver, f"({{ {corpo}; }})", valor_est, "valor",
                    extras=extras, prefixo=decls)
        if tipo_base[0] == "ValorEstrangeiro":
            if nome in ("é_nulo", "é_ponteiro"):
                fn = "apr_valor_e_nulo" if nome == "é_nulo"                     else "apr_valor_e_ponteiro"
                return envolver(f"{fn}({t})", logico), logico
            if nome == "selo":
                return envolver(f"apr_valor_selo({t})", inteiro), inteiro
            opcionais = {
                "como_inteiro": ("apr_valor_como_inteiro", inteiro),
                "como_flutuante": ("apr_valor_como_flutuante", flut),
                "como_texto": ("apr_valor_como_texto", texto),
                "como_octetos": ("apr_valor_como_octetos", octetos),
                "como_ponteiro": ("apr_valor_como_ponteiro", valor_est)}
            if nome in opcionais:
                fn, tipo_valor = opcionais[nome]
                tipo_opc = A.T("Opcional", tipo_valor)
                to = self.temp()
                corpo = (
                    f"typeof({fn}({t})) {to} = {fn}({t}); "
                    f"{to}.algum ? "
                    f"{self.construtor_c(tipo_opc, 'Algum', [f'{to}.valor'])} : "
                    f"{self.construtor_c(tipo_opc, 'Nenhum', [])}")
                return envolver(corpo, tipo_opc), tipo_opc
            operacoes = {
                "ler_inteiro": ([inteiro, inteiro], inteiro,
                                "inteiro",
                                f"apr_valor_ler_inteiro({t}, {{0}}, "
                                "{1})"),
                "ler_flutuante": ([inteiro], flut, "flutuante",
                                  f"apr_valor_ler_flutuante({t}, "
                                  "{0})"),
                "ler_texto": ([inteiro], texto, "texto",
                              f"apr_valor_ler_texto({t}, {{0}})"),
                "ler_octetos": ([inteiro, inteiro], octetos,
                                "octetos",
                                f"apr_valor_ler_octetos({t}, {{0}}, "
                                "{1})"),
                "escrever_inteiro": ([inteiro, inteiro, inteiro],
                                     unidade, None,
                                     f"apr_valor_escrever_inteiro({t}, "
                                     "{0}, {1}, {2})"),
                "escrever_octetos": ([inteiro, octetos], unidade,
                                     None,
                                     f"apr_valor_escrever_octetos({t}, "
                                     "{0}, {1})"),
                "avançar": ([inteiro], valor_est, "valor",
                            f"apr_valor_avancar({t}, {{0}})"),
                "conteúdo": ([], valor_est, "valor",
                             f"apr_valor_conteudo({t})"),
            }
            if nome in operacoes:
                tipos, tipo_valor, campo, chamada = operacoes[nome]
                decls, temps, extras = self._args_temps(
                    args, tipos, env, retorno_fn)
                return self._resultado_estrangeiro(
                    envolver, decls + chamada.format(*temps),
                    tipo_valor, campo, extras=extras, prefixo=decls)
        self.fora(f"{A.nome_tipo(tipo_base)}.{nome} no gerador "
                  "nativo", no)

    def metodo(self, no, env, esperado, retorno_fn):
        base, nome, args = no[3], no[4], no[5]
        marca_pendentes = len(self._decls_pendentes)
        # Tipo.metodo(...) estático: coleção vazia e Conjunto.de;
        # o resto da biblioteca fica fora do subconjunto nativo
        if base[0] == "nome" and base[3][:1].isupper() and \
           base[3] not in env and base[3] not in self.m.constantes:
            if nome in ("vazia", "vazio") and \
                    base[3] in ("Lista", "Mapa", "Conjunto"):
                if esperado is None or esperado[0] != base[3]:
                    self.fora(f"{base[3]}.{nome}() sem tipo esperado "
                              "conhecido no gerador", no)
                if base[3] == "Lista":
                    return (f"{self.prefixo_arb(esperado)}_vazia()",
                            esperado)
                return (f"({self.nome_c_tipo(esperado)})"
                        f"{{NULL, 0, NULL}}", esperado)
            if base[3] == "Conjunto" and nome == "de":
                codigo_lista, tipo_lista = self.expr(args[0], env, None,
                                                     retorno_fn)
                elem = tipo_lista[1]
                tipo = A.T("Conjunto", elem)
                nome_c = self.nome_c_tipo(tipo)
                elem_c = self.nome_c_tipo(elem)
                ig = self.igualdade(elem)
                lista_c = self.nome_c_tipo(tipo_lista)
                temp = self.temp()
                contador = ("apr_contador_novo()"
                            if self.perfil == "arvore" else "NULL")
                corpo = (
                    f"{{ {lista_c} {temp}_lista = {codigo_lista}; "
                    f"{elem_c} *{temp} = apr_aloca_versao(sizeof({elem_c}) * "
                    f"({temp}_lista.quantidade ? {temp}_lista.quantidade : 1)); "
                    f"int64_t {temp}_n = 0; "
                    f"for (int64_t _i = 0; _i < {temp}_lista.quantidade; _i++) {{ "
                    f"{elem_c} _item = {self.prefixo_arb(tipo_lista)}_item_em({temp}_lista, _i); "
                    f"bool _ja = false; "
                    f"for (int64_t _j = 0; _j < {temp}_n; _j++) "
                    f"if ({ig}({temp}[_j], _item)) "
                    f"{{ _ja = true; break; }} "
                    f"if (!_ja) {temp}[{temp}_n++] = "
                    + self.reter_codigo(elem, "_item") + "; } "
                    + self.soltar_codigo(tipo_lista, f"{temp}_lista")
                    + f"({nome_c}){{{temp}, {temp}_n, {contador}}}; }}")
                return f"({corpo})", tipo
            if base[3] == "Flutuante" and nome in (
                    "pi", "tau", "e", "proporção_áurea", "infinito",
                    "não_número"):
                constante = {"pi": "APR_PI", "tau": "APR_TAU",
                             "e": "APR_E",
                             "proporção_áurea": "APR_PROPORCAO_AUREA",
                             "infinito": "INFINITY",
                             "não_número": "NAN"}[nome]
                return constante, A.T("Flutuante")
            if base[3] == "Flutuante" and nome in ("interpolar",
                                                   "passo_suave"):
                codigos = [self.expr(a, env, A.T("Flutuante"),
                                     retorno_fn)[0] for a in args]
                temps = [self.temp() for _ in codigos]
                decls = "".join(f"double {tmp} = {cod}; "
                                for tmp, cod in zip(temps, codigos))
                fn = ("apr_flutuante_interpolar"
                      if nome == "interpolar"
                      else "apr_flutuante_passo_suave")
                return (f"({{ {decls}{fn}({', '.join(temps)}); }})",
                        A.T("Flutuante"))
            if nome == "analisar" and base[3] in ("Inteiro", "Decimal",
                                                  "Flutuante"):
                tipo_valor = A.T(base[3])
                tipo_erro = self._canon(("usuario", "ErroDeAnálise"))
                tipo_res = A.T("Resultado", tipo_valor, tipo_erro)
                arg, _ = self.expr(args[0], env, A.T("Texto"), retorno_fn)
                tt, ta = self.temp(), self.temp()
                campo = {"Inteiro": "inteiro", "Decimal": "decimal",
                         "Flutuante": "flutuante"}[base[3]]
                fn = {"Inteiro": "apr_inteiro_analisar",
                      "Decimal": "apr_decimal_analisar",
                      "Flutuante": "apr_flutuante_analisar"}[base[3]]
                tr = self.temp()
                corpo = (
                    f"AprTexto {tt} = {arg}; AprAnalise {ta} = {fn}({tt}); "
                    f"{self.nome_c_tipo(tipo_res)} {tr} = "
                    f"{ta}.estado == 0 ? "
                    f"{self.construtor_c(tipo_res, 'Certo', [f'{ta}.{campo}'])} : "
                    f"{ta}.estado == 2 ? "
                    f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'ForaDoIntervalo', [tt])])} : "
                    f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'FormatoInválido', [tt])])}; "
                    f"if ({ta}.estado == 0) {{ "
                    + self.soltar_codigo(A.T("Texto"), tt)
                    + f"}} {tr}")
                return f"({{ {corpo}; }})", tipo_res
            if base[3] == "Intervalo" and nome in ("de", "com_passo"):
                codigos = [self.expr(a, env, A.T("Inteiro"),
                                     retorno_fn)[0] for a in args]
                temps = [self.temp() for _ in codigos]
                decls = "".join(f"int64_t {tmp} = {cod}; "
                                for tmp, cod in zip(temps, codigos))
                passo = temps[2] if nome == "com_passo" else "1"
                return (f"({{ {decls}(AprIntervalo){{{temps[0]}, "
                        f"{temps[1]}, {passo}}}; }})",
                        A.T("Intervalo"))
            if base[3] == "Lista" and nome == "gerar":
                codigo_qtd, _ = self.expr(args[0], env, A.T("Inteiro"),
                                          retorno_fn)
                fn, capturas, params, retorno, capturas_tipos = \
                    self.callback(args[1], env, retorno_fn)
                tipo = A.T("Lista", retorno)
                prefixo = self.prefixo_arb(tipo)
                tq, tarr, ti, tr = (self.temp(), self.temp(),
                                    self.temp(), self.temp())
                chamada = self._chamada_callback(
                    fn, capturas, capturas_tipos, [ti])
                corpo = (
                    f"int64_t {tq} = {codigo_qtd}; "
                    f"{self.nome_c_tipo(tipo)} {tr}; "
                    f"if ({tq} <= 0) {tr} = {prefixo}_vazia(); "
                    f"else {{ {self.nome_c_tipo(retorno)} *{tarr} = "
                    f"apr_aloca_versao_qtd("
                    f"sizeof({self.nome_c_tipo(retorno)}), {tq}); "
                    f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) "
                    f"{tarr}[{ti}] = {chamada}; "
                    f"{tr} = {prefixo}_de_array_adotado({tarr}, {tq}, "
                    f"{tq}); }} {tr}")
                return f"({{ {corpo}; }})", tipo
            if base[3] == "Lista" and nome == "repetir":
                elem_esperado = (esperado[1] if esperado is not None
                                 and esperado[0] == "Lista" else None)
                codigo_valor, elem = self.expr(
                    args[0], env, elem_esperado, retorno_fn)
                codigo_qtd, _ = self.expr(args[1], env, A.T("Inteiro"),
                                          retorno_fn)
                tipo = A.T("Lista", elem)
                prefixo = self.prefixo_arb(tipo)
                tv, tq, tarr, ti, tr = (self.temp(), self.temp(),
                                        self.temp(), self.temp(),
                                        self.temp())
                corpo = (
                    f"{self.nome_c_tipo(elem)} {tv} = {codigo_valor}; "
                    f"int64_t {tq} = {codigo_qtd}; "
                    f"{self.nome_c_tipo(tipo)} {tr}; "
                    f"if ({tq} <= 0) {{ "
                    + self.soltar_codigo(elem, tv)
                    + f"{tr} = {prefixo}_vazia(); }} else {{ "
                    f"{self.nome_c_tipo(elem)} *{tarr} = "
                    f"apr_aloca_versao_qtd("
                    f"sizeof({self.nome_c_tipo(elem)}), {tq}); "
                    f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) "
                    f"{tarr}[{ti}] = "
                    + self.reter_codigo(elem, tv)
                    + "; "
                    + self.soltar_codigo(elem, tv)
                    + f"{tr} = {prefixo}_de_array_adotado({tarr}, "
                    f"{tq}, {tq}); }} {tr}")
                return f"({{ {corpo}; }})", tipo
            if base[3] == "Grade" and nome == "criar":
                elem_esperado = (esperado[1] if esperado is not None
                                 and esperado[0] == "Grade" else None)
                codigo_larg, _ = self.expr(args[0], env, A.T("Inteiro"),
                                           retorno_fn)
                codigo_alt, _ = self.expr(args[1], env, A.T("Inteiro"),
                                          retorno_fn)
                codigo_valor, elem = self.expr(
                    args[2], env, elem_esperado, retorno_fn)
                tipo = A.T("Grade", elem)
                tipo_dados = A.T("Lista", elem)
                prefixo = self.prefixo_arb(tipo_dados)
                tl, ta, tv, tq, tarr, ti, tr = (
                    self.temp(), self.temp(), self.temp(), self.temp(),
                    self.temp(), self.temp(), self.temp())
                vazia = (f"({self.nome_c_tipo(tipo)})"
                         f"{{0, 0, {prefixo}_vazia()}}")
                corpo = (
                    f"int64_t {tl} = {codigo_larg}; "
                    f"int64_t {ta} = {codigo_alt}; "
                    f"{self.nome_c_tipo(elem)} {tv} = {codigo_valor}; "
                    f"{self.nome_c_tipo(tipo)} {tr}; "
                    f"if ({tl} <= 0 || {ta} <= 0) {{ "
                    + self.soltar_codigo(elem, tv)
                    + f"{tr} = {vazia}; }} else if "
                    f"((__int128){tl} * {ta} > INT64_MAX) {{ "
                    f"apr_falha_conta(1, {no[1]}, "
                    f"\"quantidade da grade além de 64 bits\"); "
                    + self.soltar_codigo(elem, tv)
                    + f"{tr} = {vazia}; }} else {{ "
                    f"int64_t {tq} = {tl} * {ta}; "
                    f"{self.nome_c_tipo(elem)} *{tarr} = "
                    f"apr_aloca_versao_qtd("
                    f"sizeof({self.nome_c_tipo(elem)}), {tq}); "
                    f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) "
                    f"{tarr}[{ti}] = "
                    + self.reter_codigo(elem, tv)
                    + "; "
                    + self.soltar_codigo(elem, tv)
                    + f"{tr} = ({self.nome_c_tipo(tipo)})"
                    f"{{{tl}, {ta}, {prefixo}_de_array_adotado"
                    f"({tarr}, {tq}, {tq})}}; }} {tr}")
                return f"({{ {corpo}; }})", tipo
            if base[3] == "Grade" and nome == "gerar":
                codigo_larg, _ = self.expr(args[0], env, A.T("Inteiro"),
                                           retorno_fn)
                codigo_alt, _ = self.expr(args[1], env, A.T("Inteiro"),
                                          retorno_fn)
                fn, capturas, params, retorno, capturas_tipos = \
                    self.callback(args[2], env, retorno_fn)
                tipo = A.T("Grade", retorno)
                tipo_dados = A.T("Lista", retorno)
                prefixo = self.prefixo_arb(tipo_dados)
                tl, ta, tq, tarr, tx, ty, tr = (
                    self.temp(), self.temp(), self.temp(), self.temp(),
                    self.temp(), self.temp(), self.temp())
                vazia = (f"({self.nome_c_tipo(tipo)})"
                         f"{{0, 0, {prefixo}_vazia()}}")
                chamada = self._chamada_callback(
                    fn, capturas, capturas_tipos, [tx, ty])
                corpo = (
                    f"int64_t {tl} = {codigo_larg}; "
                    f"int64_t {ta} = {codigo_alt}; "
                    f"{self.nome_c_tipo(tipo)} {tr}; "
                    f"if ({tl} <= 0 || {ta} <= 0) {tr} = {vazia}; "
                    f"else if ((__int128){tl} * {ta} > INT64_MAX) {{ "
                    f"apr_falha_conta(1, {no[1]}, "
                    f"\"quantidade da grade além de 64 bits\"); "
                    f"{tr} = {vazia}; }} else {{ "
                    f"int64_t {tq} = {tl} * {ta}; "
                    f"{self.nome_c_tipo(retorno)} *{tarr} = "
                    f"apr_aloca_versao_qtd("
                    f"sizeof({self.nome_c_tipo(retorno)}), {tq}); "
                    f"for (int64_t {ty} = 0; {ty} < {ta}; {ty}++) "
                    f"for (int64_t {tx} = 0; {tx} < {tl}; {tx}++) "
                    f"{tarr}[{ty} * {tl} + {tx}] = {chamada}; "
                    f"{tr} = ({self.nome_c_tipo(tipo)})"
                    f"{{{tl}, {ta}, {prefixo}_de_array_adotado"
                    f"({tarr}, {tq}, {tq})}}; }} {tr}")
                return f"({{ {corpo}; }})", tipo
            if base[3] == "ValorEstrangeiro":
                construtores = {
                    "de_inteiro": (A.T("Inteiro"),
                                   "apr_valor_de_inteiro"),
                    "de_flutuante": (A.T("Flutuante"),
                                     "apr_valor_de_flutuante"),
                    "de_texto": (A.T("Texto"), "apr_valor_de_texto"),
                    "de_octetos": (A.T("Octetos"),
                                   "apr_valor_de_octetos"),
                    "memória": (A.T("Inteiro"), "apr_valor_memoria")}
                if nome in ("nulo", "unidade", "célula"):
                    fn = {"nulo": "apr_valor_nulo",
                          "unidade": "apr_valor_unidade",
                          "célula": "apr_valor_celula"}[nome]
                    return f"{fn}()", A.T("ValorEstrangeiro")
                if nome in construtores:
                    tipo_arg, fn = construtores[nome]
                    codigo, _ = self.expr(args[0], env, tipo_arg,
                                          retorno_fn)
                    t = self.temp()
                    return (f"({{ {self.nome_c_tipo(tipo_arg)} {t} = "
                            f"{codigo}; {fn}({t}); }})",
                            A.T("ValorEstrangeiro"))
            arte = self.metodo_tipo_arte(no, base[3], nome, args,
                                         env, esperado, retorno_fn)
            if arte is not None:
                return arte
            if base[3] in self.m.tipos and \
                    self.corpo_tipo(base[3])[0] == "variantes" and \
                    nome in dict(self.variantes_de(
                        self._canon(("usuario", base[3])))):
                tipo = self._canon(("usuario", base[3]))
                tipos_args = dict(self.variantes_de(tipo))[nome]
                codigos = [self.expr(a, env, tipo_arg, retorno_fn)[0]
                           for a, tipo_arg in zip(args, tipos_args)]
                return self.construtor_c(tipo, nome, codigos), tipo
            self.fora(f"método de tipo {base[3]}.{nome} no gerador "
                      "nativo (fora do subconjunto nativo: biblioteca "
                      "completa fica fora)", no)
        codigo_base, tipo_base = self.expr(base, env, None, retorno_fn)
        t = self.temp()
        base_c = self.nome_c_tipo(tipo_base)

        def envolver(corpo, tipo_resultado, extras=(),
                     transferir_base=False):
            r = self.temp()
            decls = "".join(self._decls_pendentes[marca_pendentes:])
            del self._decls_pendentes[marca_pendentes:]
            solturas = "".join(self.soltar_codigo(tipo_e, temp_e)
                               for tipo_e, temp_e in extras)
            if not transferir_base:
                solturas += self.soltar_codigo(tipo_base, t)
            return (f"({{ {base_c} {t} = {codigo_base}; {decls}"
                    f"{self.nome_c_tipo(tipo_resultado)} {r} = "
                    f"({{ {corpo}; }}); {solturas}{r}; }})")
        if tipo_base[0] in ("BibliotecaEstrangeira",
                            "FunçãoEstrangeira",
                            "ValorEstrangeiro") or \
                tipo_base == ("capacidade", "Estrangeiras"):
            return self.metodo_estrangeira(no, t, envolver,
                                           tipo_base, env,
                                           retorno_fn)
        if tipo_base[0] in ("Octetos", "Cor", "Gradiente",
                            "Parada", "Ponto", "Vetor",
                            "Transformação", "Imagem", "Ruído", "Mistura",
                    "Luz", "Material", "MontadorDeImagem",
                    "Ponto3", "Vetor3", "Textura", "Superfície",
                    "Forma", "Luz3", "Câmera", "Cena", "Vídeo", "Fonte") or \
                (tipo_base == A.T("Texto") and
                 nome in ("selo", "para_octetos")) or \
                (tipo_base == A.T("Inteiro") and nome in (
                    "e_bits", "ou_bits", "ou_exclusivo",
                    "inverter_bits", "deslocar_esquerda",
                    "deslocar_direita", "selo")) or \
                (tipo_base[0] == "capacidade" and tipo_base[1] in (
                    "Aleatório", "LeituraDeArquivos",
                    "EscritaDeArquivos")):
            return self.metodo_arte(no, t, envolver, tipo_base,
                                    env, esperado, retorno_fn)
        if tipo_base[0] == "capacidade":
            if tipo_base[1] == "Argumentos" and nome == "lista":
                return (envolver(t, A.T("Lista", A.T("Texto")),
                                 transferir_base=True),
                        A.T("Lista", A.T("Texto")))
            if tipo_base[1] == "Argumentos" and \
                    nome == "restritos_ao_vocabulario":
                return self.restringir_vocabulario(no, t, envolver,
                                                   args)
            if tipo_base[1] == "Diário" and nome in ("registrar", "avisar"):
                decl, arg = self.arg_temp(args[0], env, A.T("Texto"),
                                          retorno_fn)
                return (envolver(
                    decl + f"apr_diario_{nome}({arg}); 0",
                    A.T("Unidade"), extras=[(A.T("Texto"), arg)]),
                    A.T("Unidade"))
            self.fora(f"capacidade {tipo_base[1]}.{nome} no nativo "
                      "(nativo só tem Diário.registrar/avisar e "
                      "Argumentos.lista)", no)
        if tipo_base == A.T("Texto"):
            if nome == "quantidade":
                return (envolver(f"apr_texto_quantidade({t})",
                                 A.T("Inteiro")), A.T("Inteiro"))
            if nome == "está_vazio":
                return (envolver(f"({t}.tamanho == 0)", A.T("Lógico")),
                        A.T("Lógico"))
            if nome == "aparar":
                return (envolver(f"apr_texto_aparar({t})", A.T("Texto")),
                        A.T("Texto"))
            if nome == "conter":
                decl, arg = self.arg_temp(args[0], env, A.T("Texto"),
                                          retorno_fn)
                return (envolver(decl + f"apr_texto_conter({t}, {arg})",
                                 A.T("Lógico"),
                                 extras=[(A.T("Texto"), arg)]),
                        A.T("Lógico"))
            if nome == "separar":
                decl, arg = self.arg_temp(args[0], env, A.T("Texto"),
                                          retorno_fn)
                self.nome_c_tipo(A.T("Lista", A.T("Texto")))
                return (envolver(decl + f"apr_texto_separar({t}, {arg})",
                                 A.T("Lista", A.T("Texto")),
                                 extras=[(A.T("Texto"), arg)]),
                        A.T("Lista", A.T("Texto")))
            self.fora(f"Texto.{nome} no gerador nativo", no)
        if tipo_base[0] == "Lista":
            return self.metodo_lista(no, t, envolver, tipo_base, env,
                                     esperado, retorno_fn)
        if tipo_base[0] == "Mapa":
            return self.metodo_mapa(no, t, envolver, tipo_base, env,
                                    retorno_fn)
        if tipo_base[0] == "Conjunto":
            return self.metodo_conjunto(no, t, envolver, tipo_base, env,
                                        retorno_fn)
        if tipo_base == A.T("Intervalo"):
            return self.metodo_intervalo(no, t, envolver, env,
                                         retorno_fn)
        if tipo_base[0] == "Grade":
            return self.metodo_grade(no, t, envolver, tipo_base, env,
                                     retorno_fn)
        # conta de verdade (fatia 15A): método do valor, mesma
        # semântica do interpretador; domínio inválido de
        # Flutuante devolve não-número/infinito direto (libm),
        # conversão devolve Resultado
        if tipo_base == A.T("Flutuante"):
            flut = A.T("Flutuante")
            simples = {"seno": "sin", "cosseno": "cos",
                       "tangente": "tan", "arco_seno": "asin",
                       "arco_cosseno": "acos",
                       "arco_tangente": "atan",
                       "exponencial": "exp", "logaritmo": "log",
                       "logaritmo10": "log10", "logaritmo2": "log2",
                       "raiz_quadrada": "sqrt",
                       "raiz_cúbica": "cbrt", "absoluto": "fabs",
                       "sinal": "apr_flutuante_sinal",
                       "piso": "floor", "teto": "ceil",
                       "arredondar": "rint", "truncar": "trunc",
                       "suavizar": "apr_flutuante_suavizar",
                       "suavizar_entrada":
                           "apr_flutuante_suavizar_entrada",
                       "suavizar_saída":
                           "apr_flutuante_suavizar_saida",
                       "suavizar_entrada_saída":
                           "apr_flutuante_suavizar_entrada_saida"}
            if nome in simples:
                return (envolver(f"{simples[nome]}({t})", flut), flut)
            if nome == "fração":
                corpo = (f"(isfinite({t}) ? "
                         f"({{ double _inteira; "
                         f"modf({t}, &_inteira); }}) : NAN)")
                return envolver(corpo, flut), flut
            if nome in ("é_finito", "é_infinito", "é_não_número"):
                fn = {"é_finito": "isfinite", "é_infinito": "isinf",
                      "é_não_número": "isnan"}[nome]
                return (envolver(f"({fn}({t}) != 0)", A.T("Lógico")),
                        A.T("Lógico"))
            if nome in ("arco_tangente2", "potência", "hipotenusa",
                        "mínimo", "máximo", "módulo_euclidiano"):
                decl, arg = self.arg_temp(args[0], env, flut,
                                          retorno_fn)
                fn = {"arco_tangente2": "atan2", "potência": "pow",
                      "hipotenusa": "hypot",
                      "mínimo": "apr_flutuante_minimo",
                      "máximo": "apr_flutuante_maximo",
                      "módulo_euclidiano":
                          "apr_flutuante_modulo_euclidiano"}[nome]
                return (envolver(decl + f"{fn}({t}, {arg})", flut,
                                 extras=[(flut, arg)]), flut)
            if nome == "limitar":
                decl1, arg1 = self.arg_temp(args[0], env, flut,
                                            retorno_fn)
                decl2, arg2 = self.arg_temp(args[1], env, flut,
                                            retorno_fn)
                return (envolver(
                    decl1 + decl2 +
                    f"apr_flutuante_limitar({t}, {arg1}, {arg2})",
                    flut, extras=[(flut, arg1), (flut, arg2)]), flut)
            if nome in ("para_inteiro", "para_decimal"):
                tipo_valor = (A.T("Inteiro") if nome == "para_inteiro"
                              else A.T("Decimal"))
                tipo_erro = self._canon(("usuario", "ErroDeConta"))
                tipo_res = A.T("Resultado", tipo_valor, tipo_erro)
                nome_c = self.nome_c_tipo(tipo_res)
                if nome == "para_inteiro":
                    conv = self.temp()
                    corpo = (
                        f"AprFlutuanteInteiro {conv} = "
                        f"apr_flutuante_para_inteiro({t}); "
                        f"{conv}.estado == 0 ? "
                        f"{self.construtor_c(tipo_res, 'Certo', [conv + '.inteiro'])} : "
                        f"{conv}.estado == 1 ? "
                        f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'NãoÉInteiro', [])])} : "
                        f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'Estouro', [])])}")
                else:
                    conv = self.temp()
                    corpo = (
                        f"AprFlutuanteDecimal {conv} = "
                        f"apr_flutuante_para_decimal({t}); "
                        f"{conv}.certo ? "
                        f"{self.construtor_c(tipo_res, 'Certo', [conv + '.decimal'])} : "
                        f"{self.construtor_c(tipo_res, 'Erro', [self.construtor_c(tipo_erro, 'NãoÉDecimal', [])])}")
                return envolver(corpo, tipo_res), tipo_res
        if tipo_base == A.T("Inteiro"):
            inteiro = A.T("Inteiro")
            if nome == "para_flutuante":
                return (envolver(f"((double){t})", A.T("Flutuante")),
                        A.T("Flutuante"))
            if nome == "absoluto":
                corpo = (
                    f"if (__builtin_expect({t} == INT64_MIN, 0)) {{ "
                    f"apr_falha_conta(1, {no[1]}, "
                    f"\"absoluto de -9223372036854775808 estoura "
                    f"64 bits\"); {t} = 0; }} "
                    f"{t} < 0 ? -{t} : {t}")
                return envolver(corpo, inteiro), inteiro
            if nome == "sinal":
                return (envolver(f"(({t} > 0) - ({t} < 0))", inteiro),
                        inteiro)
            if nome in ("mínimo", "máximo"):
                decl, arg = self.arg_temp(args[0], env, inteiro,
                                          retorno_fn)
                op = "<" if nome == "mínimo" else ">"
                return (envolver(decl + f"({t} {op} {arg} ? {t} : {arg})",
                                 inteiro,
                                 extras=[(inteiro, arg)]), inteiro)
            if nome == "limitar":
                decl1, arg1 = self.arg_temp(args[0], env, inteiro,
                                            retorno_fn)
                decl2, arg2 = self.arg_temp(args[1], env, inteiro,
                                            retorno_fn)
                corpo = (
                    decl1 + decl2 +
                    f"if ({arg1} > {arg2}) "
                    f"apr_falha_conta(3, {no[1]}, "
                    f"\"limitar com mínimo maior que o máximo\"); "
                    f"({t} < {arg1} ? {arg1} : "
                    f"{t} > {arg2} ? {arg2} : {t})")
                return (envolver(corpo, inteiro,
                                 extras=[(inteiro, arg1),
                                         (inteiro, arg2)]), inteiro)
            if nome == "módulo_euclidiano":
                decl, arg = self.arg_temp(args[0], env, inteiro,
                                          retorno_fn)
                corpo = (
                    decl +
                    f"if ({arg} == 0) "
                    f"apr_falha_conta(2, {no[1]}, "
                    f"\"módulo euclidiano por zero\"); "
                    f"({arg} == 0 ? 0 : (int64_t)((__int128){t} % "
                    f"({arg} < 0 ? -(__int128){arg} : (__int128){arg})"
                    f" + (((__int128){t} % "
                    f"({arg} < 0 ? -(__int128){arg} : (__int128){arg}))"
                    f" < 0 ? ({arg} < 0 ? -(__int128){arg} : "
                    f"(__int128){arg}) : 0)))")
                return (envolver(corpo, inteiro,
                                 extras=[(inteiro, arg)]), inteiro)
        if tipo_base == A.T("Decimal") and nome == "para_flutuante":
            return (envolver(f"apr_decimal_para_flutuante({t})",
                             A.T("Flutuante")), A.T("Flutuante"))
        if nome == "para_percentual" and tipo_base == A.T("Decimal"):
            return (envolver(f"apr_decimal_para_percentual({t})",
                             A.T("Texto")), A.T("Texto"))
        if nome == "para_texto":
            if tipo_base == A.T("Inteiro"):
                return (envolver(f"apr_inteiro_para_texto({t})",
                                 A.T("Texto")), A.T("Texto"))
            if tipo_base == A.T("Decimal"):
                return (envolver(f"apr_decimal_para_texto({t})",
                                 A.T("Texto")), A.T("Texto"))
            if tipo_base == A.T("Flutuante"):
                return (envolver(f"apr_flutuante_para_texto({t})",
                                 A.T("Texto")), A.T("Texto"))
            if tipo_base == A.T("Lógico"):
                return (envolver(f'({t} ? (AprTexto){{"verdadeiro", 10}} : '
                                 f'(AprTexto){{"falso", 5}})',
                                 A.T("Texto")), A.T("Texto"))
            self.fora(f"{A.nome_tipo(tipo_base)}.para_texto no gerador", no)
        if tipo_base == A.T("Inteiro") and nome == "para_decimal":
            return (envolver(f"(AprDecimal){{{t}, 0, false}}",
                             A.T("Decimal")), A.T("Decimal"))
        if tipo_base == A.T("Decimal") and nome == "para_inteiro":
            tipo_res = A.T("Resultado", A.T("Inteiro"),
                           self._canon(("usuario", "ErroDeConta")))
            nome_c = self.nome_c_tipo(tipo_res)
            erro_c = self.nome_c_tipo(
                self._canon(("usuario", "ErroDeConta")))
            corpo = (
                f"__int128 _valor = {t}.mantissa; "
                f"bool _fracao = false; "
                f"for (int32_t _i = 0; _i < {t}.escala; _i++) {{ "
                f"if (_valor % 10 != 0) _fracao = true; _valor /= 10; }} "
                f"bool _grande = _valor != 0 && {t}.escala < -38; "
                f"for (int32_t _i = 0; !_grande && _i < -{t}.escala; _i++) "
                f"_valor *= 10; "
                f"_fracao ? ({nome_c}){{.marca = 1, .u.Erro = "
                f"({erro_c}){{.marca = 2}}}} : "
                f"(_grande || _valor > INT64_MAX || _valor < INT64_MIN) ? "
                f"({nome_c}){{.marca = 1, .u.Erro = "
                f"({erro_c}){{.marca = 0}}}} : "
                f"({nome_c}){{.marca = 0, .u.Certo = (int64_t)_valor}}")
            return envolver(corpo, tipo_res), tipo_res
        self.fora(f"método {A.nome_tipo(tipo_base)}.{nome} no gerador "
                  "nativo (fora do subconjunto nativo)", no)

    def interno_comparavel(self, tipo):
        interno = self._canon(tipo)
        while interno[0] == "usuario" and \
                self.corpo_tipo(interno)[0] == "distinto":
            interno = self.interno_tipo(interno)
        return interno if interno in (A.T("Inteiro"), A.T("Texto"),
                                      A.T("Decimal"),
                                      A.T("Flutuante")) else None

    def compara_expr(self, tipo, a, b):
        interno = self.interno_comparavel(tipo)
        if interno == A.T("Texto"):
            return f"apr_texto_compara({a}, {b})"
        if interno == A.T("Decimal"):
            return f"apr_compara_d({a}, {b})"
        if interno == A.T("Flutuante"):
            return f"apr_flutuante_compara_total({a}, {b})"
        return f"(({a} > {b}) - ({a} < {b}))"

    def metodo_mapa(self, no, t, envolver, tipo_base, env, retorno_fn):
        nome, args = no[4], no[5]
        chave, valor = tipo_base[1], tipo_base[2]
        mapa_c = self.nome_c_tipo(tipo_base)
        contador = ("apr_contador_novo()" if self.perfil == "arvore"
                    else "NULL")
        if nome == "quantidade":
            return envolver(f"{t}.quantidade", A.T("Inteiro")), \
                A.T("Inteiro")
        if nome == "está_vazio":
            return envolver(f"({t}.quantidade == 0)", A.T("Lógico")), \
                A.T("Lógico")
        if nome in ("obter", "conter"):
            decl, arg = self.arg_temp(args[0], env, chave, retorno_fn)
            ig = self.igualdade(chave)
            busca = (decl +
                     f"int64_t _i = 0; "
                     f"while (_i < {t}.quantidade && "
                     f"!{ig}({t}.itens[_i].chave, {arg})) _i++; ")
            if nome == "conter":
                return (envolver(busca + f"(_i < {t}.quantidade)",
                                 A.T("Lógico"),
                                 extras=[(chave, arg)]), A.T("Lógico"))
            tipo_op = A.T("Opcional", valor)
            corpo = busca + (
                f"_i < {t}.quantidade ? "
                f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(valor, f'{t}.itens[_i].valor')])} : "
                f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return (envolver(corpo, tipo_op, extras=[(chave, arg)]),
                    tipo_op)
        if nome == "definir":
            decl_c, arg_chave = self.arg_temp(args[0], env, chave,
                                              retorno_fn)
            decl_v, arg_valor = self.arg_temp(args[1], env, valor,
                                              retorno_fn)
            ig = self.igualdade(chave)
            corpo = (
                decl_c + decl_v +
                f"typeof({t}.itens) _novo = apr_aloca_versao(sizeof(*_novo) * "
                f"({t}.quantidade + 1)); "
                f"memcpy(_novo, {t}.itens, sizeof(*_novo) * {t}.quantidade); "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) {{ "
                f"_novo[_i].chave = "
                + self.reter_codigo(chave, "_novo[_i].chave") + "; "
                f"_novo[_i].valor = "
                + self.reter_codigo(valor, "_novo[_i].valor") + "; } "
                f"int64_t _n = {t}.quantidade; bool _trocou = false; "
                f"for (int64_t _i = 0; _i < _n; _i++) "
                f"if ({ig}(_novo[_i].chave, {arg_chave})) "
                f"{{ "
                + self.soltar_codigo(valor, "_novo[_i].valor")
                + self.soltar_codigo(chave, arg_chave)
                + f"_novo[_i].valor = {arg_valor}; _trocou = true; break; }} "
                f"if (!_trocou) {{ _novo[_n].chave = {arg_chave}; "
                f"_novo[_n].valor = {arg_valor}; _n++; }} "
                f"({mapa_c}){{_novo, _n, {contador}}}")
            return envolver(corpo, tipo_base), tipo_base
        if nome == "remover":
            decl, arg = self.arg_temp(args[0], env, chave, retorno_fn)
            ig = self.igualdade(chave)
            corpo = (
                decl +
                f"typeof({t}.itens) _novo = apr_aloca_versao(sizeof(*_novo) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"int64_t _n = 0; "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"if (!{ig}({t}.itens[_i].chave, {arg})) {{ "
                f"_novo[_n] = {t}.itens[_i]; "
                f"_novo[_n].chave = "
                + self.reter_codigo(chave, "_novo[_n].chave") + "; "
                f"_novo[_n].valor = "
                + self.reter_codigo(valor, "_novo[_n].valor") + "; "
                f"_n++; }} "
                f"({mapa_c}){{_novo, _n, {contador}}}")
            return (envolver(corpo, tipo_base, extras=[(chave, arg)]),
                    tipo_base)
        if nome in ("chaves", "valores"):
            if self.interno_comparavel(chave) is None:
                self.fora(f"Mapa.{nome} com chave "
                          f"{A.nome_tipo(chave)} não comparável no "
                          "gerador nativo", no)
            tipo_lista = A.T("Lista", chave if nome == "chaves" else valor)
            elem_c = self.nome_c_tipo(tipo_lista[1])
            campo = "chave" if nome == "chaves" else "valor"
            corpo = (
                f"typeof({t}.itens) _pares = apr_aloca_versao(sizeof(*_pares) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"memcpy(_pares, {t}.itens, sizeof(*_pares) * {t}.quantidade); "
                f"for (int64_t _i = 1; _i < {t}.quantidade; _i++) {{ "
                f"typeof(*_pares) _atual = _pares[_i]; int64_t _j = _i - 1; "
                f"while (_j >= 0 && {self.compara_expr(chave, '_pares[_j].chave', '_atual.chave')} > 0) "
                f"{{ _pares[_j + 1] = _pares[_j]; _j--; }} "
                f"_pares[_j + 1] = _atual; }} "
                f"{elem_c} *_novo = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"_novo[_i] = "
                + self.reter_codigo(tipo_lista[1], f"_pares[_i].{campo}")
                + "; apr_libera_versao(_pares); "
                f"{self.prefixo_arb(tipo_lista)}_de_array_adotado(_novo, "
                f"{t}.quantidade, {t}.quantidade)")
            return envolver(corpo, tipo_lista), tipo_lista
        self.fora(f"Mapa.{nome} no gerador nativo", no)

    def metodo_conjunto(self, no, t, envolver, tipo_base, env, retorno_fn):
        nome, args = no[4], no[5]
        elem = tipo_base[1]
        elem_c = self.nome_c_tipo(elem)
        conjunto_c = self.nome_c_tipo(tipo_base)
        contador = ("apr_contador_novo()" if self.perfil == "arvore"
                    else "NULL")
        if nome == "quantidade":
            return envolver(f"{t}.quantidade", A.T("Inteiro")), \
                A.T("Inteiro")
        if nome == "está_vazio":
            return envolver(f"({t}.quantidade == 0)", A.T("Lógico")), \
                A.T("Lógico")
        if nome == "conter":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            ig = self.igualdade(elem)
            corpo = (decl + f"bool _achou = false; "
                     f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                     f"if ({ig}({t}.itens[_i], {arg})) "
                     f"{{ _achou = true; break; }} _achou")
            return (envolver(corpo, A.T("Lógico"),
                             extras=[(elem, arg)]), A.T("Lógico"))
        if nome == "acrescentar":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            ig = self.igualdade(elem)
            corpo = (
                decl +
                f"{elem_c} *_novo = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade + 1)); "
                f"memcpy(_novo, {t}.itens, sizeof({elem_c}) * {t}.quantidade); "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"_novo[_i] = " + self.reter_codigo(elem, "_novo[_i]")
                + "; "
                f"int64_t _n = {t}.quantidade; bool _ja = false; "
                f"for (int64_t _i = 0; _i < _n; _i++) "
                f"if ({ig}(_novo[_i], {arg})) {{ _ja = true; break; }} "
                f"if (!_ja) _novo[_n++] = {arg}; else {{ "
                + self.soltar_codigo(elem, arg) + "} "
                + f"({conjunto_c}){{_novo, _n, {contador}}}")
            return envolver(corpo, tipo_base), tipo_base
        if nome == "remover":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            ig = self.igualdade(elem)
            corpo = (
                decl +
                f"{elem_c} *_novo = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"int64_t _n = 0; "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"if (!{ig}({t}.itens[_i], {arg})) "
                f"_novo[_n++] = "
                + self.reter_codigo(elem, f"{t}.itens[_i]") + "; "
                f"({conjunto_c}){{_novo, _n, {contador}}}")
            return (envolver(corpo, tipo_base, extras=[(elem, arg)]),
                    tipo_base)
        if nome == "para_lista":
            if self.interno_comparavel(elem) is None:
                self.fora(f"Conjunto.para_lista com elemento "
                          f"{A.nome_tipo(elem)} não comparável no "
                          "gerador nativo", no)
            tipo_lista = A.T("Lista", elem)
            corpo = (
                f"{elem_c} *_novo = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"memcpy(_novo, {t}.itens, sizeof({elem_c}) * {t}.quantidade); "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"_novo[_i] = " + self.reter_codigo(elem, "_novo[_i]")
                + "; "
                f"for (int64_t _i = 1; _i < {t}.quantidade; _i++) {{ "
                f"{elem_c} _atual = _novo[_i]; int64_t _j = _i - 1; "
                f"while (_j >= 0 && {self.compara_expr(elem, '_novo[_j]', '_atual')} > 0) "
                f"{{ _novo[_j + 1] = _novo[_j]; _j--; }} "
                f"_novo[_j + 1] = _atual; }} "
                f"{self.prefixo_arb(tipo_lista)}_de_array_adotado(_novo, "
                f"{t}.quantidade, {t}.quantidade)")
            return envolver(corpo, tipo_lista), tipo_lista
        self.fora(f"Conjunto.{nome} no gerador nativo", no)

    def metodo_lista(self, no, t, envolver, tipo_base, env, esperado,
                     retorno_fn):
        # fatia 8: métodos descem pelos galhos selados do tronco;
        # montador em fileira local congela em galhos novos.
        nome, args = no[4], no[5]
        elem = tipo_base[1]
        elem_c = self.nome_c_tipo(elem)
        lista_c = self.nome_c_tipo(tipo_base)
        prefixo = self.prefixo_arb(tipo_base)
        if nome == "quantidade":
            return envolver(f"{t}.quantidade", A.T("Inteiro")), \
                A.T("Inteiro")
        if nome == "está_vazio":
            return envolver(f"({t}.quantidade == 0)", A.T("Lógico")), \
                A.T("Lógico")
        if nome in ("primeiro", "último"):
            tipo_op = A.T("Opcional", elem)
            indice = "0" if nome == "primeiro" else f"{t}.quantidade - 1"
            corpo = (f"{t}.quantidade == 0 ? "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])} : "
                     f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(elem, f'{prefixo}_item_em({t}, {indice})')])}")
            return envolver(corpo, tipo_op), tipo_op
        if nome == "obter":
            decl, arg = self.arg_temp(args[0], env, A.T("Inteiro"),
                                      retorno_fn)
            tipo_op = A.T("Opcional", elem)
            corpo = (decl +
                     f"({arg} >= 0 && {arg} < {t}.quantidade) ? "
                     f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(elem, f'{prefixo}_item_em({t}, {arg})')])} : "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return envolver(corpo, tipo_op), tipo_op
        if nome == "conter":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            ig = self.igualdade(elem)
            cache = self.novo_cache()
            galho_c = lista_c + "_Galho" \
                if tipo_base != A.T("Lista", A.T("Texto")) \
                else "AprGalhoListaTexto"
            corpo = (
                decl +
                f"{elem_c} _procurado = {arg}; "
                f"bool _r_conter = false; "
                f"if ({t}.plano) {{ "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"if ({ig}({t}.plano[_i], _procurado)) "
                f"{{ _r_conter = true; break; }} }} else {{ "
                f"uint64_t _selo_item = {self.selo_fn(elem)}(_procurado); "
                f"bool _achou = false; "
                f"for (int64_t _g = 0; !_achou && _g < {t}.galhos_qtd; "
                f"_g++) {{ {galho_c} *_galho = {prefixo}_galho_em({t}, _g); "
                f"{self.busca_proxima_estacao(t, prefixo)}"
                f"uint64_t _chave = apr_selo_mistura(_galho->selo, "
                f"_selo_item); "
                f"AprCacheGalho *_e = &{cache}[_chave & 511]; "
                f"if (_galho->quantidade >= 64 && _e->ocupado && "
                f"_e->chave == _chave && (_e->galho == _galho || "
                f"{self.galho_igual_expr(elem, f'({galho_c} *)_e->galho', '_galho')})) "
                f"{{ _achou = _e->quantidade != 0; continue; }} "
                f"bool _neste = false; "
                f"for (int64_t _k = 0; _k < _galho->quantidade; _k++) "
                f"if ({ig}(_galho->itens[_k], _procurado)) "
                f"{{ _neste = true; break; }} "
                f"if (_galho->quantidade >= 64) {{ "
                f"apr_cache_soltar_entrada(_e); "
                f"*_e = (AprCacheGalho){{_chave, "
                f"{prefixo}_galho_reter(_galho), NULL, NULL, "
                f"_neste ? 1 : 0, _chave, 0, 0, true, "
                f"{self.galho_soltar_fn(tipo_base)}, NULL, NULL}}; }} "
                f"_achou = _neste; }} _r_conter = _achou; }} _r_conter")
            return (envolver(corpo, A.T("Lógico"),
                             extras=[(elem, arg)]), A.T("Lógico"))
        if nome == "acrescentar":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            return (envolver(decl + f"{prefixo}_acrescentar({t}, {arg})",
                             tipo_base), tipo_base)
        if nome == "remover":
            decl, arg = self.arg_temp(args[0], env, elem, retorno_fn)
            ig = self.igualdade(elem)
            corpo = (
                decl +
                f"{elem_c} *_flat = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"{elem_c} _procurado = {arg}; "
                f"int64_t _n = 0; bool _tirou = false; "
                f"{self.nome_c_tipo(tipo_base)} _r_remover; "
                f"if ({t}.plano) {{ "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) {{ "
                f"{elem_c} _item = {t}.plano[_i]; "
                f"if (!_tirou && {ig}(_item, _procurado)) "
                f"{{ _tirou = true; continue; }} "
                f"_flat[_n++] = "
                + self.reter_codigo(elem, "_item") + "; } "
                f"_r_remover = {prefixo}_de_array_adotado(_flat, _n, "
                f"{t}.quantidade ? {t}.quantidade : 1); }} else {{ "
                f"for (int64_t _g = 0; _g < {t}.galhos_qtd; _g++) {{ "
                f"{self.busca_proxima_estacao(t, prefixo)}"
                f"for (int64_t _k = 0; _k < {prefixo}_galho_em({t}, _g)->quantidade; "
                f"_k++) {{ {elem_c} _item = {prefixo}_galho_em({t}, _g)->itens[_k]; "
                f"if (!_tirou && {ig}(_item, _procurado)) "
                f"{{ _tirou = true; continue; }} "
                f"_flat[_n++] = "
                + self.reter_codigo(elem, "_item") + "; } } "
                f"_r_remover = {prefixo}_de_array_adotado(_flat, _n, "
                f"{t}.quantidade ? {t}.quantidade : 1); }} _r_remover")
            return (envolver(corpo, tipo_base, extras=[(elem, arg)]),
                    tipo_base)
        if nome in ("transformar", "filtrar", "buscar", "reduzir"):
            return self.metodo_lista_funcao(no, t, envolver, tipo_base,
                                            env, retorno_fn)
        if nome == "ordenar":
            interno = elem
            while interno[0] == "usuario" and \
                    self.corpo_tipo(interno)[0] == "distinto":
                interno = self.interno_tipo(interno)
            if interno not in (A.T("Inteiro"), A.T("Texto"),
                               A.T("Decimal"), A.T("Flutuante")):
                self.fora(f"ordenar Lista<{A.nome_tipo(elem)}> no gerador "
                          "nativo (só Inteiro, Texto, Decimal ou "
                          "Flutuante)", no)
            cmp_nome = (f"apr_cmp_{_ident(A.nome_tipo(elem))}"
                        + self._sufixo_modulos(elem))
            if not hasattr(self, "_comparadores"):
                self._comparadores = {}
            if cmp_nome not in self._comparadores:
                if interno == A.T("Texto"):
                    expr_cmp = "apr_texto_compara(*a, *b)"
                elif interno == A.T("Decimal"):
                    expr_cmp = "apr_compara_d(*a, *b)"
                elif interno == A.T("Flutuante"):
                    expr_cmp = "apr_flutuante_compara_total(*a, *b)"
                else:
                    expr_cmp = "(*a > *b) - (*a < *b)"
                self._comparadores[cmp_nome] = (
                    f"static int {cmp_nome}(const void *pa, "
                    f"const void *pb) {{ const {elem_c} *a = pa; "
                    f"const {elem_c} *b = pb; return {expr_cmp}; }}")
            corpo = (
                f"{elem_c} *_flat = apr_aloca_versao(sizeof({elem_c}) * "
                f"({t}.quantidade ? {t}.quantidade : 1)); "
                f"int64_t _n = 0; "
                f"if ({t}.plano) {{ memcpy(_flat, {t}.plano, "
                f"sizeof({elem_c}) * (size_t){t}.quantidade); "
                f"_n = {t}.quantidade; }} else "
                f"for (int64_t _g = 0; _g < {t}.galhos_qtd; _g++) {{ "
                f"{self.busca_proxima_estacao(t, prefixo)}"
                f"memcpy(_flat + _n, {prefixo}_galho_em({t}, _g)->itens, "
                f"sizeof({elem_c}) * "
                f"(size_t){prefixo}_galho_em({t}, _g)->quantidade); "
                f"_n += {prefixo}_galho_em({t}, _g)->quantidade; }} "
                f"for (int64_t _i = 0; _i < _n; _i++) "
                f"_flat[_i] = " + self.reter_codigo(elem, "_flat[_i]")
                + "; " +
                (f"{elem_c} *_aux = apr_aloca_versao(sizeof({elem_c}) * "
                 f"({t}.quantidade ? {t}.quantidade : 1)); "
                 f"for (int64_t _largura = 1; _largura < {t}.quantidade; "
                 f"_largura *= 2) {{ "
                 f"for (int64_t _ini = 0; _ini < {t}.quantidade; "
                 f"_ini += 2 * _largura) {{ "
                 f"int64_t _meio = _ini + _largura < {t}.quantidade ? "
                 f"_ini + _largura : {t}.quantidade; "
                 f"int64_t _fim = _ini + 2 * _largura < {t}.quantidade ? "
                 f"_ini + 2 * _largura : {t}.quantidade; "
                 f"int64_t _a = _ini, _b = _meio, _k = _ini; "
                 f"while (_a < _meio && _b < _fim) "
                 f"_aux[_k++] = apr_flutuante_compara_total(_flat[_a], "
                 f"_flat[_b]) <= 0 ? _flat[_a++] : _flat[_b++]; "
                 f"while (_a < _meio) _aux[_k++] = _flat[_a++]; "
                 f"while (_b < _fim) _aux[_k++] = _flat[_b++]; }} "
                 f"memcpy(_flat, _aux, sizeof({elem_c}) * "
                 f"(size_t){t}.quantidade); }} "
                 f"apr_libera_versao(_aux); "
                 if interno == A.T("Flutuante") else
                 f"qsort(_flat, (size_t){t}.quantidade, "
                 f"sizeof({elem_c}), {cmp_nome}); ") +
                f"{prefixo}_de_array_adotado(_flat, {t}.quantidade, "
                f"{t}.quantidade ? {t}.quantidade : 1)")
            return envolver(corpo, tipo_base), tipo_base
        if nome == "fatiar":
            _, arg_ini = self.arg_temp(args[0], env, A.T("Inteiro"),
                                       retorno_fn)
            _, arg_fim = self.arg_temp(args[1], env, A.T("Inteiro"),
                                       retorno_fn)
            tini, tfim, tn, tarr, ti = (self.temp(), self.temp(),
                                        self.temp(), self.temp(),
                                        self.temp())
            corpo = (
                f"int64_t {tini} = {arg_ini} < 0 ? 0 : "
                f"{arg_ini} > {t}.quantidade ? {t}.quantidade : "
                f"{arg_ini}; "
                f"int64_t {tfim} = {arg_fim} < 0 ? 0 : "
                f"{arg_fim} > {t}.quantidade ? {t}.quantidade : "
                f"{arg_fim}; "
                f"int64_t {tn} = {tfim} > {tini} ? {tfim} - {tini} : 0; "
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), {tn}); "
                f"for (int64_t {ti} = 0; {ti} < {tn}; {ti}++) "
                f"{tarr}[{ti}] = "
                + self.reter_codigo(
                    elem, f"{prefixo}_item_em({t}, {tini} + {ti})")
                + f"; {prefixo}_de_array_adotado({tarr}, {tn}, "
                f"{tn} ? {tn} : 1)")
            return envolver(corpo, tipo_base), tipo_base
        if nome == "inverter":
            tarr, ti = self.temp(), self.temp()
            corpo = (
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), {t}.quantidade); "
                f"for (int64_t {ti} = 0; {ti} < {t}.quantidade; "
                f"{ti}++) {tarr}[{ti}] = "
                + self.reter_codigo(
                    elem,
                    f"{prefixo}_item_em({t}, {t}.quantidade - 1 - {ti})")
                + f"; {prefixo}_de_array_adotado({tarr}, "
                f"{t}.quantidade, {t}.quantidade ? {t}.quantidade : 1)")
            return envolver(corpo, tipo_base), tipo_base
        if nome == "concatenar":
            _, arg = self.arg_temp(args[0], env, tipo_base, retorno_fn)
            tn, tarr, ti, tr = (self.temp(), self.temp(), self.temp(),
                                self.temp())
            corpo = (
                f"{lista_c} {tr}; "
                f"if ((__int128){t}.quantidade + {arg}.quantidade "
                f"> INT64_MAX) {{ apr_falha_conta(1, {no[1]}, "
                f"\"quantidade da lista além de 64 bits\"); "
                f"{tr} = {prefixo}_vazia(); }} else {{ "
                f"int64_t {tn} = {t}.quantidade + {arg}.quantidade; "
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), {tn}); "
                f"for (int64_t {ti} = 0; {ti} < {t}.quantidade; "
                f"{ti}++) {tarr}[{ti}] = "
                + self.reter_codigo(elem, f"{prefixo}_item_em({t}, {ti})")
                + f"; for (int64_t {ti} = 0; {ti} < {arg}.quantidade; "
                f"{ti}++) {tarr}[{t}.quantidade + {ti}] = "
                + self.reter_codigo(
                    elem, f"{prefixo}_item_em({arg}, {ti})")
                + f"; {tr} = {prefixo}_de_array_adotado({tarr}, {tn}, "
                f"{tn} ? {tn} : 1); }} {tr}")
            return (envolver(corpo, tipo_base,
                             extras=[(tipo_base, arg)]), tipo_base)
        if nome in ("definir", "inserir", "remover_em"):
            _, arg_indice = self.arg_temp(args[0], env, A.T("Inteiro"),
                                          retorno_fn)
            tipo_op = A.T("Opcional", tipo_base)
            op_c = self.nome_c_tipo(tipo_op)
            tn, tarr, ti, tr = (self.temp(), self.temp(), self.temp(),
                                self.temp())
            if nome == "remover_em":
                corpo = (
                    f"{op_c} {tr}; "
                    f"if ({arg_indice} < 0 || "
                    f"{arg_indice} >= {t}.quantidade) "
                    f"{tr} = {self.construtor_c(tipo_op, 'Nenhum', [])}; "
                    f"else {{ int64_t {tn} = {t}.quantidade - 1; "
                    f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                    f"sizeof({elem_c}), {tn}); "
                    f"int64_t _k_{tn} = 0; "
                    f"for (int64_t {ti} = 0; {ti} < {t}.quantidade; "
                    f"{ti}++) if ({ti} != {arg_indice}) "
                    f"{tarr}[_k_{tn}++] = "
                    + self.reter_codigo(
                        elem, f"{prefixo}_item_em({t}, {ti})")
                    + f"; {tr} = "
                    + self.construtor_c(
                        tipo_op, "Algum",
                        [f"{prefixo}_de_array_adotado({tarr}, {tn}, "
                         f"{tn} ? {tn} : 1)"])
                    + f"; }} {tr}")
                return envolver(corpo, tipo_op), tipo_op
            _, arg_valor = self.arg_temp(args[1], env, elem, retorno_fn)
            if nome == "definir":
                corpo = (
                    f"{op_c} {tr}; "
                    f"if ({arg_indice} < 0 || "
                    f"{arg_indice} >= {t}.quantidade) {{ "
                    + self.soltar_codigo(elem, arg_valor)
                    + f"{tr} = "
                    + self.construtor_c(tipo_op, "Nenhum", [])
                    + f"; }} else {{ {elem_c} *{tarr} = "
                    f"apr_aloca_versao_qtd(sizeof({elem_c}), "
                    f"{t}.quantidade); "
                    f"for (int64_t {ti} = 0; {ti} < {t}.quantidade; "
                    f"{ti}++) {tarr}[{ti}] = {ti} == {arg_indice} ? "
                    f"{arg_valor} : "
                    + self.reter_codigo(
                        elem, f"{prefixo}_item_em({t}, {ti})")
                    + f"; {tr} = "
                    + self.construtor_c(
                        tipo_op, "Algum",
                        [f"{prefixo}_de_array_adotado({tarr}, "
                         f"{t}.quantidade, {t}.quantidade)"])
                    + f"; }} {tr}")
                return envolver(corpo, tipo_op), tipo_op
            # inserir
            corpo = (
                f"{op_c} {tr}; "
                f"if ({arg_indice} < 0 || "
                f"{arg_indice} > {t}.quantidade) {{ "
                + self.soltar_codigo(elem, arg_valor)
                + f"{tr} = "
                + self.construtor_c(tipo_op, "Nenhum", [])
                + f"; }} else if ({t}.quantidade == INT64_MAX) {{ "
                f"apr_falha_conta(1, {no[1]}, "
                f"\"quantidade da lista além de 64 bits\"); "
                + self.soltar_codigo(elem, arg_valor)
                + f"{tr} = "
                + self.construtor_c(tipo_op, "Nenhum", [])
                + f"; }} else {{ int64_t {tn} = {t}.quantidade + 1; "
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), {tn}); "
                f"for (int64_t {ti} = 0; {ti} < {tn}; {ti}++) "
                f"{tarr}[{ti}] = {ti} < {arg_indice} ? "
                + self.reter_codigo(elem, f"{prefixo}_item_em({t}, {ti})")
                + f" : {ti} == {arg_indice} ? {arg_valor} : "
                + self.reter_codigo(
                    elem, f"{prefixo}_item_em({t}, {ti} - 1)")
                + f"; {tr} = "
                + self.construtor_c(
                    tipo_op, "Algum",
                    [f"{prefixo}_de_array_adotado({tarr}, {tn}, {tn})"])
                + f"; }} {tr}")
            return envolver(corpo, tipo_op), tipo_op
        if nome == "juntar":
            if elem != A.T("Texto"):
                self.fora("juntar só em Lista<Texto>", no)
            decl, arg = self.arg_temp(args[0], env, A.T("Texto"),
                                      retorno_fn)
            sep = arg
            # juntar monta em fileira amortizada e congela ao publicar
            corpo = (decl +
                     f"AprMontadorTexto *_m = apr_montador_texto_de("
                     f"(AprTexto){{\"\" , 0, NULL}}); "
                     f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) {{ "
                     f"if (_i) apr_montador_texto_acrescentar(_m, {sep}); "
                     f"apr_montador_texto_acrescentar(_m, "
                     f"{prefixo}_item_em({t}, _i)); }} "
                     f"apr_montador_texto_congelar(_m)")
            return (envolver(corpo, A.T("Texto"),
                             extras=[(A.T("Texto"), arg)]),
                    A.T("Texto"))
        self.fora(f"Lista.{nome} no gerador nativo", no)

    def _cache_galho_saida(self, cache, tipo_saida, galho_entrada,
                           chave):
        """Busca galho de saída conhecido pelo selo; dúvida
        (selo igual, galho outro) compara conteúdo."""
        lista_saida_c = self.nome_c_tipo(tipo_saida)
        galho_saida_c = lista_saida_c + "_Galho" \
            if tipo_saida != A.T("Lista", A.T("Texto")) \
            else "AprGalhoListaTexto"
        return galho_saida_c

    def metodo_lista_funcao(self, no, t, envolver, tipo_base, env,
                            retorno_fn):
        # fatia 8: transformar/filtrar/reduzir pulam galho conhecido
        # pelo selo (cache por ponto de chamada, chave com selo das
        # capturas e do acumulador); dúvida compara conteúdo.
        nome, args = no[4], no[5]
        elem = tipo_base[1]
        elem_c = self.nome_c_tipo(elem)
        lista_c = self.nome_c_tipo(tipo_base)
        galho_c = lista_c + "_Galho" \
            if tipo_base != A.T("Lista", A.T("Texto")) \
            else "AprGalhoListaTexto"
        if nome == "reduzir":
            acc_codigo, acc_tipo = self.expr(args[0], env, None, retorno_fn)
            fn, capturas, params, retorno, capturas_tipos = \
                self.callback(args[1], env, retorno_fn)
            acc_c = self.nome_c_tipo(acc_tipo)
            ig_acc = self.igualdade(acc_tipo)
            cache = self.novo_cache()
            selo_cap = self.selo_capturas(capturas, capturas_tipos)
            caps = [self.reter_codigo(tipo_cap, cap)
                    for cap, tipo_cap in zip(capturas, capturas_tipos)]
            chamada = (f"{fn}({', '.join(caps + ['_acc', self.reter_codigo(elem, '_item')])})")
            # vetor onde couber (fatia 9): reduzir Inteiro sobre
            # galho contíguo com ponteiro sem aliasing e alinhado;
            # ordem e conferência de estouro ficam as mesmas, o
            # compilador só vetoriza se provar a semântica
            if acc_tipo == A.T("Inteiro") and elem == A.T("Inteiro"):
                chamada_vetor = (f"{fn}({', '.join(caps + ['_acc', '_itens[_k]'])})")
                laco = (f"{{ int64_t *restrict _itens = "
                        f"__builtin_assume_aligned(_galho->itens, 16); "
                        f"for (int64_t _k = 0; _k < _galho->quantidade; "
                        f"_k++) _acc = {chamada_vetor}; }} ")
            else:
                laco = (f"for (int64_t _k = 0; _k < _galho->quantidade; "
                        f"_k++) {{ {elem_c} _item = _galho->itens[_k]; "
                        f"_acc = {chamada}; }} ")
            chamada_plano = (f"{fn}({', '.join(caps + ['_acc', self.reter_codigo(elem, f'{t}.plano[_i]')])})")
            # fatia 14: acumulador escalar mora no slot do cache,
            # sem caixa alocada/soltada a cada substituição
            acc_escalar = acc_tipo in (A.T("Inteiro"), A.T("Lógico"),
                                       A.T("Unidade"))
            if acc_escalar:
                ig_entrada = f"_e->valor_entrada == _acc"
                res_codigo = "_e->valor"
                guardar = (f"apr_cache_soltar_entrada(_e); "
                           f"*_e = (AprCacheGalho){{_chave, "
                           f"{self.prefixo_arb(tipo_base)}_galho_reter(_galho), "
                           f"NULL, NULL, 0, _chave, _acc, "
                           f"_acc_entrada, true, "
                           f"{self.galho_soltar_fn(tipo_base)}, "
                           f"NULL, NULL}}; ")
            else:
                ig_entrada = (f"{ig_acc}(*({acc_c} *)_e->extra, "
                              f"_acc)")
                res_codigo = f"*({acc_c} *)_e->resultado"
                guardar = (f"{{ {acc_c} *_res = "
                           f"apr_aloca_versao(sizeof({acc_c})); "
                           f"*_res = "
                           + self.reter_codigo(acc_tipo, "_acc")
                           + f"; {acc_c} *_ent = "
                           f"apr_aloca_versao(sizeof({acc_c})); "
                           f"*_ent = "
                           + self.reter_codigo(acc_tipo,
                                               "_acc_entrada")
                           + f"; apr_cache_soltar_entrada(_e); "
                           f"*_e = (AprCacheGalho){{_chave, "
                           f"{self.prefixo_arb(tipo_base)}_galho_reter(_galho), "
                           f"_res, _ent, 0, _chave, 0, 0, true, "
                           f"{self.galho_soltar_fn(tipo_base)}, "
                           f"{self.soltar_caixa_fn(acc_tipo)}, "
                           f"{self.soltar_caixa_fn(acc_tipo)}}}; }} ")
            corpo = (
                f"{acc_c} _acc = {acc_codigo}; "
                f"if ({t}.plano) {{ "
                f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
                f"_acc = {chamada_plano}; }} else {{ "
                f"uint64_t _selo_cap = {selo_cap}; "
                f"for (int64_t _g = 0; _g < {t}.galhos_qtd; _g++) {{ "
                f"{galho_c} *_galho = {self.prefixo_arb(tipo_base)}_galho_em({t}, _g); "
                f"{self.busca_proxima_estacao(t, self.prefixo_arb(tipo_base))}"
                f"uint64_t _chave = apr_selo_mistura(_galho->selo, "
                f"apr_selo_mistura(_selo_cap, "
                f"{self.selo_fn(acc_tipo)}(_acc))); "
                f"AprCacheGalho *_e = &{cache}[_chave & 511]; "
                f"if (_galho->quantidade >= 64 && _e->ocupado && "
                f"_e->chave == _chave && (_e->galho == _galho || "
                f"{self.galho_igual_expr(elem, f'({galho_c} *)_e->galho', '_galho')}) && "
                f"{ig_entrada}) {{ "
                + self.soltar_codigo(acc_tipo, "_acc")
                + f"_acc = "
                + self.reter_codigo(acc_tipo, res_codigo)
                + "; continue; } "
                f"{acc_c} _acc_entrada = _acc; "
                f"{laco}"
                f"if (_galho->quantidade >= 64) {{ {guardar}}} "
                f"}} }} _acc")
            return envolver(corpo, acc_tipo), acc_tipo
        fn, capturas, params, retorno, capturas_tipos = self.callback(
            args[0], env, retorno_fn)
        selo_cap = self.selo_capturas(capturas, capturas_tipos)
        caps = [self.reter_codigo(tipo_cap, cap)
                for cap, tipo_cap in zip(capturas, capturas_tipos)]
        chamada = (f"{fn}({', '.join(caps + [self.reter_codigo(elem, '_item')])})")
        if nome == "buscar":
            tipo_op = A.T("Opcional", elem)
            op_c = self.nome_c_tipo(tipo_op)
            corpo = (
                f"{op_c} _r = {self.construtor_c(tipo_op, 'Nenhum', [])}; "
                f"bool _achou = false; "
                f"if ({t}.plano) {{ "
                f"for (int64_t _i = 0; !_achou && _i < {t}.quantidade; "
                f"_i++) {{ {elem_c} _item = {t}.plano[_i]; "
                f"if ({chamada}) {{ _r = "
                f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(elem, '_item')])}; "
                f"_achou = true; }} }} }} else {{ "
                f"for (int64_t _g = 0; !_achou && _g < {t}.galhos_qtd; "
                f"_g++) {{ {self.busca_proxima_estacao(t, self.prefixo_arb(tipo_base))}"
                f"for (int64_t _k = 0; !_achou && "
                f"_k < {self.prefixo_arb(tipo_base)}_galho_em({t}, _g)->quantidade; _k++) "
                f"{{ {elem_c} _item = {self.prefixo_arb(tipo_base)}_galho_em({t}, _g)->itens[_k]; "
                f"if ({chamada}) {{ _r = "
                f"{self.construtor_c(tipo_op, 'Algum', [self.reter_codigo(elem, '_item')])}; "
                f"_achou = true; }} }} }} }} _r")
            return envolver(corpo, tipo_op), tipo_op
        # transformar / filtrar: montador em fileira, cache por galho
        if nome == "transformar":
            tipo_saida = A.T("Lista", retorno)
            ret_c = self.nome_c_tipo(retorno)
        else:
            tipo_saida = tipo_base
            ret_c = elem_c
        prefixo_saida = self.prefixo_arb(tipo_saida)
        galho_saida_c = self._cache_galho_saida(None, tipo_saida,
                                                None, None)
        cache = self.novo_cache()
        if nome == "transformar" and elem == A.T("Inteiro") \
                and retorno == A.T("Inteiro"):
            # vetor onde couber (fatia 9): origem e destino sem
            # aliasing (galho selado e montador são alocações
            # distintas da arena), alinhados; conferência de
            # estouro da conta continua em cada item
            chamada_vetor = (f"{fn}({', '.join(caps + ['_itens[_k]'])})")
            laco = (f"{{ int64_t *restrict _itens = "
                    f"__builtin_assume_aligned(_galho->itens, 16); "
                    f"int64_t *restrict _destino = "
                    f"__builtin_assume_aligned(_flat + _ini, 16); "
                    f"for (int64_t _k = 0; _k < _galho->quantidade; "
                    f"_k++) _destino[_k] = {chamada_vetor}; "
                    f"_n += _galho->quantidade; }} ")
        elif nome == "transformar":
            laco = (f"for (int64_t _k = 0; _k < _galho->quantidade; "
                    f"_k++) {{ {elem_c} _item = _galho->itens[_k]; "
                    f"_flat[_n++] = {chamada}; }} ")
        else:
            laco = (f"for (int64_t _k = 0; _k < _galho->quantidade; "
                    f"_k++) {{ {elem_c} _item = _galho->itens[_k]; "
                    f"if ({chamada}) _flat[_n++] = "
                    + self.reter_codigo(elem, "_item") + "; } ")
        corpo = (
            f"{ret_c} *_flat = apr_aloca_versao(sizeof({ret_c}) * "
            f"({t}.quantidade ? {t}.quantidade : 1)); "
            f"int64_t _n = 0; "
            f"{self.nome_c_tipo(tipo_saida)} _r_saida; "
            f"if ({t}.plano) {{ " +
            (f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
             f"{{ {elem_c} _item = {t}.plano[_i]; "
             f"_flat[_n++] = {chamada}; }} "
             if nome == "transformar" else
             f"for (int64_t _i = 0; _i < {t}.quantidade; _i++) "
             f"{{ {elem_c} _item = {t}.plano[_i]; "
             f"if ({chamada}) _flat[_n++] = "
             + self.reter_codigo(elem, "_item") + "; } ") +
            f"_r_saida = {prefixo_saida}_de_array_adotado(_flat, _n, "
            f"{t}.quantidade ? {t}.quantidade : 1); "
            f"}} else {{ uint64_t _selo_cap = {selo_cap}; "
            f"for (int64_t _g = 0; _g < {t}.galhos_qtd; _g++) {{ "
            f"{galho_c} *_galho = {self.prefixo_arb(tipo_base)}_galho_em({t}, _g); "
            f"{self.busca_proxima_estacao(t, self.prefixo_arb(tipo_base))}"
            f"uint64_t _chave = apr_selo_mistura(_galho->selo, "
            f"_selo_cap); {galho_saida_c} *_conhecido = NULL; "
            f"AprCacheGalho *_e = &{cache}[_chave & 511]; "
            f"if (_galho->quantidade >= 64 && _e->ocupado && "
            f"_e->chave == _chave && (_e->galho == _galho || "
            f"{self.galho_igual_expr(elem, f'({galho_c} *)_e->galho', '_galho')})) "
            f"_conhecido = ({galho_saida_c} *)_e->resultado; "
            f"if (_conhecido) {{ "
            f"memcpy(_flat + _n, _conhecido->itens, "
            f"sizeof({ret_c}) * (size_t)_conhecido->quantidade); "
            f"for (int64_t _k = 0; _k < _conhecido->quantidade; _k++) "
            f"_flat[_n + _k] = "
            + self.reter_codigo(retorno if nome == "transformar"
                                else elem, "_flat[_n + _k]") + "; "
            f"_n += _conhecido->quantidade; continue; }} "
            f"int64_t _ini = _n; "
            f"{laco}"
            f"if (_galho->quantidade >= 64) "
            f"{{ {galho_saida_c} *_saida = "
            f"apr_aloca_versao(sizeof({galho_saida_c}) + "
            f"sizeof(int64_t)); "
            f"_saida->referencias = apr_contador_em_fim(_saida, "
            f"sizeof({galho_saida_c})); "
            f"_saida->setor = NULL; "
            f"_saida->itens = apr_aloca_versao(sizeof({ret_c}) * "
            f"APR_GALHO_LISTA); "
            f"memcpy(_saida->itens, _flat + _ini, "
            f"sizeof({ret_c}) * (size_t)(_n - _ini)); "
            f"for (int64_t _k = 0; _k < _n - _ini; _k++) "
            f"_saida->itens[_k] = "
            + self.reter_codigo(retorno if nome == "transformar"
                                else elem, "_saida->itens[_k]") + "; "
            f"_saida->quantidade = _n - _ini; "
            f"_saida->selo = {prefixo_saida}_selo_galho(_saida); "
            f"_saida->selado = true; "
            f"apr_cache_soltar_entrada(_e); "
            f"*_e = (AprCacheGalho){{_chave, "
            f"{self.prefixo_arb(tipo_base)}_galho_reter(_galho), "
            f"_saida, NULL, _saida->quantidade, _saida->selo, "
            f"0, 0, true, "
            f"{self.galho_soltar_fn(tipo_base)}, "
            f"{self.galho_soltar_fn(tipo_saida)}, NULL}}; }} }} "
            f"_r_saida = {prefixo_saida}_de_array_adotado(_flat, _n, "
            f"{t}.quantidade ? {t}.quantidade : 1); }} _r_saida")
        return envolver(corpo, tipo_saida), tipo_saida


    def metodo_intervalo(self, no, t, envolver, env, retorno_fn):
        nome, args = no[4], no[5]
        inteiro = A.T("Inteiro")
        if nome in ("início", "fim", "passo"):
            campo = {"início": "inicio", "fim": "fim",
                     "passo": "passo"}[nome]
            return envolver(f"{t}.{campo}", inteiro), inteiro
        if nome == "quantidade":
            tq = self.temp()
            corpo = (f"int64_t {tq} = apr_intervalo_quantidade"
                     f"({t}, {no[1]}); {tq} < 0 ? 0 : {tq}")
            return envolver(corpo, inteiro), inteiro
        if nome == "está_vazio":
            return (envolver(f"apr_intervalo_vazio({t})", A.T("Lógico")),
                    A.T("Lógico"))
        if nome == "conter":
            _, arg = self.arg_temp(args[0], env, inteiro, retorno_fn)
            return (envolver(f"apr_intervalo_contem({t}, {arg})",
                             A.T("Lógico")), A.T("Lógico"))
        if nome in ("primeiro", "último"):
            tipo_op = A.T("Opcional", inteiro)
            valor = (f"{t}.inicio" if nome == "primeiro"
                     else f"apr_intervalo_ultimo({t})")
            corpo = (f"apr_intervalo_vazio({t}) ? "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])} : "
                     f"{self.construtor_c(tipo_op, 'Algum', [valor])}")
            return envolver(corpo, tipo_op), tipo_op
        if nome in ("para_lista", "transformar", "filtrar"):
            if nome == "para_lista":
                elem_saida = inteiro
                fn = capturas = capturas_tipos = None
            else:
                fn, capturas, params, retorno, capturas_tipos = \
                    self.callback(args[0], env, retorno_fn)
                elem_saida = retorno if nome == "transformar" else inteiro
            tipo_saida = A.T("Lista", elem_saida)
            prefixo = self.prefixo_arb(tipo_saida)
            tq, tarr, ti, tatual, tn, tr = (
                self.temp(), self.temp(), self.temp(), self.temp(),
                self.temp(), self.temp())
            if nome == "para_lista":
                item = f"(int64_t){tatual}"
            elif nome == "transformar":
                item = self._chamada_callback(
                    fn, capturas, capturas_tipos, [f"(int64_t){tatual}"])
            else:
                item = None
            if nome == "filtrar":
                chamada = self._chamada_callback(
                    fn, capturas, capturas_tipos, [f"(int64_t){tatual}"])
                laco = (
                    f"int64_t {tn} = 0; "
                    f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) {{ "
                    f"if ({chamada}) {tarr}[{tn}++] = (int64_t){tatual}; "
                    f"{tatual} += {t}.passo; }} "
                    f"{tr} = {prefixo}_de_array_adotado({tarr}, {tn}, "
                    f"{tq} ? {tq} : 1);")
            else:
                laco = (
                    f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) {{ "
                    f"{tarr}[{ti}] = {item}; {tatual} += {t}.passo; }} "
                    f"{tr} = {prefixo}_de_array_adotado({tarr}, {tq}, "
                    f"{tq} ? {tq} : 1);")
            corpo = (
                f"int64_t {tq} = apr_intervalo_quantidade({t}, {no[1]}); "
                f"{self.nome_c_tipo(tipo_saida)} {tr}; "
                f"if ({tq} < 0) {tr} = {prefixo}_vazia(); else {{ "
                f"{self.nome_c_tipo(elem_saida)} *{tarr} = "
                f"apr_aloca_versao_qtd("
                f"sizeof({self.nome_c_tipo(elem_saida)}), {tq}); "
                f"__int128 {tatual} = {t}.inicio; {laco} }} {tr}")
            return envolver(corpo, tipo_saida), tipo_saida
        if nome == "reduzir":
            codigo_acc, tipo_acc = self.expr(args[0], env, None,
                                             retorno_fn)
            fn, capturas, params, retorno, capturas_tipos = \
                self.callback(args[1], env, retorno_fn)
            tacc, tatual = self.temp(), self.temp()
            chamada = self._chamada_callback(
                fn, capturas, capturas_tipos,
                [tacc, f"(int64_t){tatual}"])
            corpo = (
                f"{self.nome_c_tipo(tipo_acc)} {tacc} = {codigo_acc}; "
                f"for (__int128 {tatual} = {t}.inicio; "
                f"({t}.passo > 0 ? {tatual} < {t}.fim : "
                f"{t}.passo < 0 ? {tatual} > {t}.fim : false); "
                f"{tatual} += {t}.passo) {tacc} = {chamada}; {tacc}")
            return envolver(corpo, tipo_acc), tipo_acc
        self.fora(f"Intervalo.{nome} no gerador nativo", no)

    def metodo_grade(self, no, t, envolver, tipo_base, env, retorno_fn):
        nome, args = no[4], no[5]
        elem = tipo_base[1]
        elem_c = self.nome_c_tipo(elem)
        grade_c = self.nome_c_tipo(tipo_base)
        tipo_dados = A.T("Lista", elem)
        prefixo_dados = self.prefixo_arb(tipo_dados)
        inteiro = A.T("Inteiro")
        if nome in ("largura", "altura"):
            return envolver(f"{t}.{nome}", inteiro), inteiro
        if nome == "quantidade":
            return (envolver(f"({t}.largura * {t}.altura)", inteiro),
                    inteiro)
        if nome == "está_vazio":
            return (envolver(f"({t}.largura == 0 || {t}.altura == 0)",
                             A.T("Lógico")), A.T("Lógico"))
        if nome == "para_lista":
            return (envolver(self.reter_codigo(tipo_dados, f"{t}.dados"),
                             tipo_dados), tipo_dados)
        if nome == "obter":
            _, arg_x = self.arg_temp(args[0], env, inteiro, retorno_fn)
            _, arg_y = self.arg_temp(args[1], env, inteiro, retorno_fn)
            tipo_op = A.T("Opcional", elem)
            dentro = (f"({arg_x} >= 0 && {arg_x} < {t}.largura && "
                      f"{arg_y} >= 0 && {arg_y} < {t}.altura)")
            item = self.reter_codigo(
                elem,
                f"{prefixo_dados}_item_em({t}.dados, "
                f"{arg_y} * {t}.largura + {arg_x})")
            corpo = (f"{dentro} ? "
                     f"{self.construtor_c(tipo_op, 'Algum', [item])} : "
                     f"{self.construtor_c(tipo_op, 'Nenhum', [])}")
            return envolver(corpo, tipo_op), tipo_op
        if nome == "definir":
            _, arg_x = self.arg_temp(args[0], env, inteiro, retorno_fn)
            _, arg_y = self.arg_temp(args[1], env, inteiro, retorno_fn)
            _, arg_valor = self.arg_temp(args[2], env, elem, retorno_fn)
            tipo_op = A.T("Opcional", tipo_base)
            op_c = self.nome_c_tipo(tipo_op)
            tq, tpos, tarr, ti, tr = (self.temp(), self.temp(),
                                      self.temp(), self.temp(),
                                      self.temp())
            corpo = (
                f"{op_c} {tr}; "
                f"if ({arg_x} < 0 || {arg_x} >= {t}.largura || "
                f"{arg_y} < 0 || {arg_y} >= {t}.altura) {{ "
                + self.soltar_codigo(elem, arg_valor)
                + f"{tr} = {self.construtor_c(tipo_op, 'Nenhum', [])}; "
                f"}} else {{ int64_t {tq} = {t}.largura * {t}.altura; "
                f"int64_t {tpos} = {arg_y} * {t}.largura + {arg_x}; "
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), {tq}); "
                f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) "
                f"{tarr}[{ti}] = {ti} == {tpos} ? {arg_valor} : "
                + self.reter_codigo(
                    elem, f"{prefixo_dados}_item_em({t}.dados, {ti})")
                + f"; {tr} = "
                + self.construtor_c(
                    tipo_op, "Algum",
                    [f"({grade_c}){{{t}.largura, {t}.altura, "
                     f"{prefixo_dados}_de_array_adotado({tarr}, {tq}, "
                     f"{tq})}}"])
                + f"; }} {tr}")
            return envolver(corpo, tipo_op), tipo_op
        if nome == "transformar":
            fn, capturas, params, retorno, capturas_tipos = \
                self.callback(args[0], env, retorno_fn)
            tipo_saida = A.T("Grade", retorno)
            prefixo_saida = self.prefixo_arb(A.T("Lista", retorno))
            tq, tarr, ti = self.temp(), self.temp(), self.temp()
            chamada = self._chamada_callback(
                fn, capturas, capturas_tipos,
                [self.reter_codigo(
                    elem, f"{prefixo_dados}_item_em({t}.dados, {ti})")])
            corpo = (
                f"int64_t {tq} = {t}.largura * {t}.altura; "
                f"{self.nome_c_tipo(retorno)} *{tarr} = "
                f"apr_aloca_versao_qtd("
                f"sizeof({self.nome_c_tipo(retorno)}), {tq}); "
                f"for (int64_t {ti} = 0; {ti} < {tq}; {ti}++) "
                f"{tarr}[{ti}] = {chamada}; "
                f"({self.nome_c_tipo(tipo_saida)})"
                f"{{{t}.largura, {t}.altura, "
                f"{prefixo_saida}_de_array_adotado({tarr}, {tq}, "
                f"{tq} ? {tq} : 1)}}")
            return envolver(corpo, tipo_saida), tipo_saida
        if nome == "vizinhos":
            _, arg_x = self.arg_temp(args[0], env, inteiro, retorno_fn)
            _, arg_y = self.arg_temp(args[1], env, inteiro, retorno_fn)
            tarr, tn, tr = self.temp(), self.temp(), self.temp()
            def vizinho(cond, pos):
                return (f"if ({cond}) {tarr}[{tn}++] = "
                        + self.reter_codigo(
                            elem,
                            f"{prefixo_dados}_item_em({t}.dados, {pos})")
                        + "; ")
            corpo = (
                f"{self.nome_c_tipo(tipo_dados)} {tr}; "
                f"if ({arg_x} < 0 || {arg_x} >= {t}.largura || "
                f"{arg_y} < 0 || {arg_y} >= {t}.altura) "
                f"{tr} = {prefixo_dados}_vazia(); else {{ "
                f"{elem_c} *{tarr} = apr_aloca_versao_qtd("
                f"sizeof({elem_c}), 4); int64_t {tn} = 0; "
                + vizinho(f"{arg_y} > 0",
                          f"({arg_y} - 1) * {t}.largura + {arg_x}")
                + vizinho(f"{arg_x} > 0",
                          f"{arg_y} * {t}.largura + {arg_x} - 1")
                + vizinho(f"{arg_x} + 1 < {t}.largura",
                          f"{arg_y} * {t}.largura + {arg_x} + 1")
                + vizinho(f"{arg_y} + 1 < {t}.altura",
                          f"({arg_y} + 1) * {t}.largura + {arg_x}")
                + f"{tr} = {prefixo_dados}_de_array_adotado"
                f"({tarr}, {tn}, 4); }} {tr}")
            return envolver(corpo, tipo_dados), tipo_dados
        self.fora(f"Grade.{nome} no gerador nativo", no)

    # ---------- módulo ----------
    def gerar(self):
        # fatia 15B: importe no nativo — gera todos os módulos
        # alcançáveis; principal precisa ser do módulo principal
        principal = self.modulo_principal
        if "principal" not in principal.funcoes or \
                principal.importados.get("principal") is not None:
            raise A.Diagnostico(
                "APR404", "módulo executável sem função principal",
                1, 1, "principal", arquivo=principal.caminho)
        params_principal, retorno_principal = \
            self.assinatura_de(principal, "principal")
        for nome_param, tipo_param in params_principal:
            if tipo_param not in (("capacidade", "Diário"),
                                  ("capacidade", "Argumentos"),
                                  ("capacidade", "Aleatório"),
                                  ("capacidade",
                                   "LeituraDeArquivos"),
                                  ("capacidade",
                                   "EscritaDeArquivos"),
                                  ("capacidade", "Estrangeiras")):
                self.fora(f"principal com capacidade "
                          f"{A.nome_tipo(tipo_param)} no nativo ("
                          "tem Diário, Argumentos, Aleatório e "
                          "arquivos restritos; rede/relógio/"
                          "ambiente ficam fora)")
        # constantes próprias de todos os módulos, importados
        # antes do importador (pós-ordem)
        constantes_c = []
        for modulo in self.modulos_ordem_geracao:
            with self._contexto(modulo):
                for nome, item in modulo.constantes.items():
                    if modulo.importados.get(nome) is not None:
                        continue
                    tipo = self.tipo_constante(nome, modulo)
                    if tipo is None:
                        _, tipo = self.expr(item[6], {}, None, None)
                    nome_const = self.nome_c_constante(modulo, nome)
                    if self.contem_lista(tipo):
                        # constante com lista/grade congela uma vez
                        codigo, _ = self.expr(item[6], {}, tipo, None)
                        nome_c = self.nome_c_tipo(tipo)
                        constantes_c.append(
                            f"static {nome_c} {nome_const}(void) {{\n"
                            f"    static {nome_c} valor;\n"
                            f"    static bool pronto = false;\n"
                            f"    if (!pronto) {{ valor = {codigo}; "
                            f"pronto = true; }}\n"
                            f"    return valor;\n}}")
                        continue
                    codigo = self.constante_c(item[6], tipo)
                    constantes_c.append(
                        f"static const {self.nome_c_tipo(tipo)} "
                        f"{nome_const} = {codigo};")
        # funções próprias de todos os módulos
        prototipos = []
        corpos = []
        for modulo in self.modulos_ordem_geracao:
            with self._contexto(modulo):
                for nome, item in modulo.funcoes.items():
                    if modulo.importados.get(nome) is not None:
                        continue
                    params, retorno = self.assinatura_de(modulo, nome)
                    if self._chave_item(modulo, nome) in self.montadores:
                        proto_int, proto, corpo_int, corpo = \
                            self.gerar_montador(modulo, nome, item)
                        prototipos.append(proto_int)
                        prototipos.append(proto)
                        ancora = _ancora_origem(modulo.caminho,
                                                item[1], item[2], nome)
                        corpos.append(ancora + "\n" + corpo_int + "\n/* fim-mapa-de-origem */")
                        corpos.append(ancora + "\n" + corpo + "\n/* fim-mapa-de-origem */")
                        continue
                    env = {n: t for n, t in params}
                    assinatura = self.assinatura_c(
                        self.nome_c_funcao(modulo, nome), params, retorno)
                    prototipos.append(assinatura + ";")
                    self._funcao_atual = nome
                    corpo, _ = self.bloco_funcao(item[7], env, retorno)
                    ancora = _ancora_origem(modulo.caminho, item[1],
                                            item[2], nome)
                    corpos.append(f"{ancora}\n{assinatura} {{\n{corpo}\n}}\n/* fim-mapa-de-origem */")
        # anônimas levantadas durante a geração dos corpos
        anon_protos, anon_corpos = [], []
        indice = 0
        while indice < len(self.anonimas):
            nome_c, params, retorno, bloco, capturas, \
                intervalos_captura, caminho_modulo = \
                self.anonimas[indice]
            indice += 1
            modulo_anon = self.modulos_por_caminho[caminho_modulo]
            with self._contexto(modulo_anon):
                todos = capturas + params
                assinatura = self.assinatura_c(nome_c, todos, retorno)
                anon_protos.append(assinatura + ";")
                env = {n: t for n, t in todos}
                salvo = self.intervalos
                salvo_lacos = self.lacos
                self.intervalos = dict(intervalos_captura)
                self.lacos = []
                self._intervalos_funcao = True
                self._funcao_atual = "<anônima>"
                corpo, _ = self.bloco_funcao(bloco, env, retorno)
                self.intervalos = salvo
                self.lacos = salvo_lacos
                ancora = _ancora_origem(modulo_anon.caminho,
                                        bloco[1], bloco[2],
                                        "<anônima>")
                anon_corpos.append(
                    f"{ancora}\n{assinatura} {{\n{corpo}\n}}\n/* fim-mapa-de-origem */")
        # main
        def arg_main(t):
            if t == ("capacidade", "Argumentos"):
                return "apr_argumentos()"
            if t == ("capacidade", "Aleatório"):
                return "apr_aleatorio_criar()"
            if t in (("capacidade", "LeituraDeArquivos"),
                     ("capacidade", "EscritaDeArquivos")):
                return "apr_arquivos_criar()"
            if t == ("capacidade", "Estrangeiras"):
                return "apr_estrangeiras_criar()"
            return "0"
        args_main = ", ".join(arg_main(t)
                              for _, t in params_principal)
        if retorno_principal == A.T("Unidade"):
            programa = (f"static int apr_programa(void) {{\n"
                        f"    apr_fn_principal({args_main});\n"
                        f"    return 0;\n}}")
        else:
            tipo_erro = retorno_principal[2]
            mostra_erro = self.mostra(tipo_erro)
            programa = (
                f"static int apr_programa(void) {{\n"
                f"    {self.nome_c_tipo(retorno_principal)} _r = "
                f"apr_fn_principal({args_main});\n"
                f"    if (_r.marca == 1) {{\n"
                f"        AprTexto _m = {mostra_erro}(_r.u.Erro);\n"
                f"        AprTexto _mp = apr_texto_plano(_m);\n"
                f"        fprintf(stderr, \"erro: %.*s\\n\", "
                f"(int)_mp.tamanho, _mp.dados);\n"
                + "        " + self.soltar_codigo(A.T("Texto"), "_m")
                + "\n"
                + "        " + self.soltar_codigo(retorno_principal,
                                                  "_r") + "\n"
                f"        return 1;\n    }}\n    "
                + self.soltar_codigo(retorno_principal, "_r")
                + "\n    return 0;\n}")
        # recursão profunda roda em fio com pilha grande; se mesmo
        # assim a pilha acabar (recursão sem fim), o sinal vira
        # APR602 com diagnóstico, nunca morte muda do sistema
        main = programa + """

static void apr_sinal_pilha(int sinal) {
    (void)sinal;
    static const char mensagem[] =
        "erro APR602\\n  pilha esgotada por recursão sem fim\\n";
    ssize_t ignorado = write(2, mensagem, sizeof(mensagem) - 1);
    (void)ignorado;
    _exit(1);
}
#if !APR_PERFIL_RAPIDO
static void *apr_fio_principal(void *argumento) {
    /* pilha alternativa do sinal é por fio: instala aqui dentro */
    static char pilha_sinal_fio[65536];
    stack_t alternativa = {pilha_sinal_fio, 0, sizeof(pilha_sinal_fio)};
    sigaltstack(&alternativa, NULL);
    int *resultado = argumento;
    *resultado = apr_programa();
    return NULL;
}
#endif
int main(int argc, char **argv) {
    apr_argc = argc; apr_argv = argv;
    for (int i = 1; i < argc; i++)
        if (!apr_utf8_valido(argv[i])) {
            fprintf(stderr, "erro APR007\\n  argumento não é UTF-8 "
                    "válido: o hospedeiro recusa antes de entrar "
                    "no programa\\n");
            return 2;
        }
#if APR_PERFIL_RAPIDO
    /* trem-bala: partida preguiçosa — sem fio de pilha grande,
       sem lenhador; a pilha do processo cresce sob demanda até
       o limite levantado aqui, página só quando tocada.
       Recursão sem fim bate no limite e vira APR602. */
    struct rlimit limite_pilha;
    if (getrlimit(RLIMIT_STACK, &limite_pilha) == 0) {
        rlim_t alvo = (rlim_t)512 << 20;
        if (limite_pilha.rlim_max != RLIM_INFINITY &&
            limite_pilha.rlim_max < alvo)
            alvo = limite_pilha.rlim_max;
        if (limite_pilha.rlim_cur < alvo) {
            limite_pilha.rlim_cur = alvo;
            setrlimit(RLIMIT_STACK, &limite_pilha);
        }
    }
#elif defined(__GLIBC__)
    /* fio com pilha grande; alocação na arena da linha (fatia 9),
       contígua na ordem do roteiro */
    mallopt(M_ARENA_MAX, 1);
#endif
    static char pilha_sinal[65536];
    stack_t alternativa = {pilha_sinal, 0, sizeof(pilha_sinal)};
    sigaltstack(&alternativa, NULL);
    struct sigaction acao;
    memset(&acao, 0, sizeof(acao));
    acao.sa_handler = apr_sinal_pilha;
    acao.sa_flags = SA_ONSTACK;
#ifndef _WIN32
    sigaction(SIGSEGV, &acao, NULL);
#endif
#if APR_PERFIL_RAPIDO || defined(_WIN32)
    return apr_programa();
#else
    int resultado = 1;
    pthread_attr_t atributos;
    pthread_t fio;
    size_t tamanhos[] = {(size_t)512 << 20, (size_t)256 << 20,
                         (size_t)64 << 20};
    for (size_t i = 0; i < sizeof(tamanhos) / sizeof(tamanhos[0]); i++) {
        if (pthread_attr_init(&atributos) != 0) break;
        if (pthread_attr_setstacksize(&atributos, tamanhos[i]) == 0 &&
            pthread_create(&fio, &atributos, apr_fio_principal,
                           &resultado) == 0) {
            pthread_attr_destroy(&atributos);
            pthread_join(fio, NULL);
            return resultado;
        }
        pthread_attr_destroy(&atributos);
    }
    return apr_programa();
#endif
}"""
        # definições de tipo em ordem de dependência por valor
        definicoes = self._ordenar_definicoes()
        # igualdades e mostras (protótipos antes dos corpos)
        ig_protos, ig_corpos = [], []
        indice = 0
        while indice < len(self.igualdades):
            tipo = list(self.igualdades)[indice]
            indice += 1
            ig_corpos.append(self.corpo_igualdade(tipo))
        for tipo, nome_ig in self.igualdades.items():
            c = self.nome_c_tipo(tipo)
            ig_protos.append(f"static bool {nome_ig}({c} a, {c} b);")
        mo_protos, mo_corpos = [], []
        indice = 0
        while indice < len(self.mostras):
            tipo = list(self.mostras)[indice]
            indice += 1
            mo_corpos.append(self.corpo_mostra(tipo))
        for tipo, nome_mo in self.mostras.items():
            c = self.nome_c_tipo(tipo)
            mo_protos.append(f"static AprTexto {nome_mo}({c} v);")
        comparadores = list(getattr(self, "_comparadores", {}).values())
        # fatia 8: ajudantes arborizados de cada Lista<T> usada e
        # funções de selo (protótipos antes dos ajudantes, corpos
        # depois; corpo de selo pode registrar selo aninhado)
        tipos_lista = [t for t in list(self.tipos_c)
                       if t[0] == "Lista"]
        ajudantes = [self.corpo_ajudantes_lista(t) for t in tipos_lista]
        ajudantes = [a for a in ajudantes if a]
        selo_corpos = []
        indice = 0
        while indice < len(self.selos):
            tipo_selo = list(self.selos)[indice]
            indice += 1
            selo_corpos.append(self.corpo_selo(tipo_selo))
        selo_protos = [f"static uint64_t {nome}({self.nome_c_tipo(t)} v);"
                       for t, nome in self.selos.items()]
        ret_corpos = []
        indice = 0
        while indice < len(self.retencoes):
            tipo_ret = list(self.retencoes)[indice]
            indice += 1
            ret_corpos.append(self.corpo_retencao(tipo_ret))
        ret_protos = []
        for tipo_ret, (nome_reter, nome_soltar) in \
                self.retencoes.items():
            c = self.nome_c_tipo(tipo_ret)
            ret_protos.append(f"static {c} {nome_reter}({c} v);")
            ret_protos.append(f"static void {nome_soltar}({c} v);")
        caixa_protos, caixa_corpos = [], []
        for tipo_caixa, nome_caixa in self.caixas.items():
            caixa_protos.append(f"static void {nome_caixa}(void *p);")
            caixa_corpos.append(
                f"static void {nome_caixa}(void *p) {{ "
                f"{self.soltar_fn(tipo_caixa)}"
                f"(*({self.nome_c_tipo(tipo_caixa)} *)p); "
                f"apr_libera_versao(p); }}")
        lista_protos = []
        for tipo_lista in tipos_lista:
            prefixo_lista = self.prefixo_arb(tipo_lista)
            c_lista = self.nome_c_tipo(tipo_lista)
            lista_protos.append(
                f"static {c_lista} {prefixo_lista}_reter({c_lista} v);")
            lista_protos.append(
                f"static void {prefixo_lista}_soltar({c_lista} v);")
            lista_protos.append(
                f"static void {prefixo_lista}_galho_soltar(void *p);")
        caches = []
        for nome_cache in self.caches:
            caches.append(f"static AprCacheGalho {nome_cache}[512];")
        partes = ["/* Gerado por aprumo compilar (fatias 4 a 14) a partir de "
                  f"{self.m.nome}.apr — não editar à mão. "
                  f"Perfil: {self.perfil}. */",
                  "#define APR_PERFIL_RAPIDO " +
                  ("1" if self.perfil == "rapido" else "0"),
                  PREAMBULO]
        partes += definicoes
        partes += ret_protos + lista_protos + caixa_protos
        partes += selo_protos + ajudantes + caches
        partes += ig_protos + mo_protos + comparadores
        partes += constantes_c
        partes += prototipos + anon_protos
        partes += ret_corpos + caixa_corpos
        partes += ig_corpos + mo_corpos + selo_corpos
        partes += corpos + anon_corpos
        partes.append(main)
        texto = "\n\n".join(partes) + "\n"
        # fecha cada trecho ancorado: #line volta ao C gerado na
        # linha real seguinte, para aviso do gcc fora de função
        # Aprumo não cair no arquivo errado
        linhas = texto.split("\n")
        for i, linha in enumerate(linhas):
            if linha.strip() == "/* fim-mapa-de-origem */":
                linhas[i] = f'#line {i + 2} "{self.gerado}"'
        return "\n".join(linhas)

    def _ordenar_definicoes(self):
        ordem, visitando, visitados = [], set(), set()

        def visita(nome):
            if nome in visitados or nome not in self.definicoes:
                return
            if nome in visitando:
                self.fora("tipo recursivo por valor no gerador nativo "
                          f"({nome}); recursão só atrás de Lista")
            visitando.add(nome)
            for dep in self.dependencias.get(nome, ()):
                visita(dep)
            visitando.discard(nome)
            visitados.add(nome)
            if self.definicoes[nome]:
                ordem.append(self.definicoes[nome])

        for nome in list(self.definicoes):
            visita(nome)
        forwards = [f"typedef struct {n} {n};"
                    for n, d in self.definicoes.items()
                    if d and d.startswith("typedef struct")]
        return forwards + ordem

    def assinatura_c(self, nome_c, params, retorno):
        ps = ", ".join(f"{self.nome_c_tipo(t)} {_ident(n)}"
                       for n, t in params) or "void"
        return f"static {self.nome_c_tipo(retorno)} {nome_c}({ps})"

    def bloco_funcao(self, bloco, env, retorno):
        env = dict(env)
        salvo = self.intervalos
        self.intervalos = dict(salvo) if getattr(self, "_intervalos_funcao",
                                                 None) else {}
        self._intervalos_funcao = None
        linhas = []
        comandos = bloco[3]
        quadro = dict(env)  # parâmetros chegam com posse
        escopos_salvos = self.escopos
        self.escopos = [quadro]
        for i, cmd in enumerate(comandos):
            ultimo = i == len(comandos) - 1
            linhas.append("    " + _ancora_origem(
                self.m.caminho, cmd[1], cmd[2],
                getattr(self, "_funcao_atual", "")).replace(
                    "\n", "\n    "))
            if ultimo and cmd[0] == "expr_cmd":
                codigo, tipo = self.expr(cmd[3], env, retorno, retorno)
                r = self.temp()
                linhas.append(f"    {self.nome_c_tipo(tipo)} {r} = "
                              f"{codigo};")
                for nome_l, tipo_l in reversed(list(quadro.items())):
                    soltura = self.soltar_codigo(tipo_l, self._nome_c_escopo(nome_l))
                    if soltura:
                        linhas.append(f"    {soltura}")
                if tipo == A.T("Unidade"):
                    linhas.append(f"    (void){r}; return 0;")
                else:
                    linhas.append(f"    return {r};")
                continue
            codigo, _ = self.comando(cmd, env, None, retorno, ultimo)
            linhas.append(f"    {codigo}")
            restantes = set()
            for resto in comandos[i + 1:]:
                self._nomes_usados_em(resto, restantes)
            for nome_l, tipo_l in list(quadro.items()):
                if nome_l not in restantes:
                    soltura = self.soltar_codigo(tipo_l, self._nome_c_escopo(nome_l))
                    if soltura:
                        linhas.append(f"    {soltura}")
                    del quadro[nome_l]
        if retorno == A.T("Unidade"):
            for nome_l, tipo_l in reversed(list(quadro.items())):
                soltura = self.soltar_codigo(tipo_l, self._nome_c_escopo(nome_l))
                if soltura:
                    linhas.append(f"    {soltura}")
            linhas.append("    return 0;")
        self.escopos = escopos_salvos
        self.intervalos = salvo
        return "\n".join(linhas), retorno

    def constante_c(self, no, tipo):
        if no[0] == "registro_literal":
            declarados = dict(self.campos_tipo(tipo))
            campos = ", ".join(
                f".{_ident(campo)} = "
                f"{self.constante_c(expr_no, declarados[campo])}"
                for campo, expr_no in no[4])
            return f"({self.nome_c_tipo(tipo)}){{{campos}}}"
        if no[0] == "metodo" and no[3][0] == "nome":
            # fatia 15C: paleta/ponto de módulo é inicializador
            # constante, não chamada (clamp de canal aqui)
            def numero(arg):
                if arg[0] == "unaria":
                    return -numero(arg[4])
                return arg[4]
            def canal(arg):
                return max(0, min(255, int(numero(arg))))
            def flut(arg):
                v = float(numero(arg))
                if math.isinf(v):
                    return "INFINITY" if v > 0 else "-INFINITY"
                return repr(v)
            base_nome, nome, args = no[3][3], no[4], no[5]
            if (base_nome, nome) == ("Cor", "rgba"):
                return ("(AprCor){" + ", ".join(
                    str(canal(a)) for a in args) + "}")
            if (base_nome, nome) == ("Cor", "rgb"):
                return ("(AprCor){" + ", ".join(
                    str(canal(a)) for a in args) + ", 255}")
            if (base_nome, nome) == ("Ponto", "de"):
                return f"(AprPonto){{{flut(args[0])}, {flut(args[1])}}}"
            if (base_nome, nome) == ("Ponto", "origem"):
                return "(AprPonto){0.0, 0.0}"
            if (base_nome, nome) == ("Vetor", "de"):
                return f"(AprVetor){{{flut(args[0])}, {flut(args[1])}}}"
            if (base_nome, nome) == ("Vetor", "zero"):
                return "(AprVetor){0.0, 0.0}"
            if (base_nome, nome) == ("Parada", "de"):
                return (f"(AprParada){{{flut(args[0])}, "
                        f"{self.constante_c(args[1], A.T('Cor'))}}}")
            if (base_nome, nome) == ("Ruído", "com_semente"):
                return f"(AprRuido){{INT64_C({int(numero(args[0]))})}}"
            if base_nome == "Mistura":
                modos = ["normal", "multiplicar", "tela",
                         "sobrepor", "luz_suave", "adicionar",
                         "escurecer", "clarear", "diferença"]
                if nome in modos:
                    return f"(AprMistura){{{modos.index(nome)}}}"
            if (base_nome, nome) == ("Luz", "direcional"):
                return ("apr_luz_direcional(" +
                        self.constante_c(args[0], A.T("Vetor")) +
                        ", " + self.constante_c(args[1], A.T("Cor")) +
                        f", {flut(args[2])})")
            if (base_nome, nome) == ("Material", "de"):
                return ("apr_material_de(" +
                        self.constante_c(args[0], A.T("Cor")) +
                        ", " + ", ".join(flut(a) for a in args[1:]) +
                        ")")
            if base_nome == "Transformação":
                if nome == "identidade":
                    return "(AprTransformacao){1, 0, 0, 1, 0, 0}"
                if nome == "transladar":
                    return (f"(AprTransformacao){{1, 0, 0, 1, "
                            f"{flut(args[0])}, {flut(args[1])}}}")
                if nome == "escalar":
                    return (f"(AprTransformacao){{{flut(args[0])}, "
                            f"0, 0, {flut(args[1])}, 0, 0}}")
                if nome == "cisalhar":
                    return (f"(AprTransformacao){{1, {flut(args[0])}, "
                            f"{flut(args[1])}, 1, 0, 0}}")
        if no[0] == "mapa":
            nome_c = self.nome_c_tipo(tipo)
            if not no[3]:
                return "{NULL, 0, NULL}"
            pares = ", ".join(
                "{" + self.constante_c(chave, tipo[1]) + ", " +
                self.constante_c(valor, tipo[2]) + "}"
                for chave, valor in no[3])
            return (f"{{(typeof(*((({nome_c}){{0}}).itens))[])"
                    f"{{ {pares} }}, {len(no[3])}, NULL}}")
        if no[0] == "lista":
            elem = tipo[1]
            if not no[3]:
                return f"{self.prefixo_arb(tipo)}_vazia()"
            itens = ", ".join(
                self.reter_codigo(elem, self.constante_c(i, elem))
                if i[0] == "nome" else self.constante_c(i, elem)
                for i in no[3])
            return (f"{self.prefixo_arb(tipo)}_de_array("
                    f"({self.nome_c_tipo(elem)}[]){{{itens}}}, "
                    f"{len(no[3])})")
        codigo, _ = self.expr(no, {}, tipo, None)
        return codigo


def gerar_c(modulo, perfil="arvore", gerado="gerado.c"):
    return Gerador(modulo, perfil, gerado).gerar()
