#!/usr/bin/env python3
"""Prova executável dos três limites residuais do motor Aprumo.

1. Flutuante estrangeiro sem libffi: despacho por protótipos
   tipados gerados (o compilador C monta a ABI), provado com
   libm (sqrt/pow/scalbn), biblioteca própria com 8 flutuantes,
   mistura inteiro/flutuante/texto, 8 inteiros, retorno unidade
   e argumento que não traduz recusado sem chamar.
2. Colisão de nomes entre módulos: mesmo nome público e privado
   em módulos diferentes, construtores homônimos resolvidos pelo
   tipo, diamante sem duplicar, APR201/202/203/204/206 e
   diagnóstico no arquivo/linha originais.
3. testar no motor nativo: bloco teste conferido sempre
   (verificar pega erro dentro dele), cada teste isolado
   (verifique falso, estouro e pilha falham só aquele teste),
   capacidades falsas do subconjunto e resumo/códigos da
   referência.

Uso: python3 motor/provar_limites.py [caminho-do-motor]
Sem argumento, constrói o motor em pasta temporária pela
referência Python; não toca motor/aprumo-motor nem publica nada.
"""
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
falhas = []


def roda(comando, cwd, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(comando, cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=600)


def confere(nome, resultado, codigo, saida=None, contem=None,
            erro_contem=None):
    problemas = []
    if resultado.returncode != codigo:
        problemas.append(f"código {resultado.returncode} != {codigo}")
    if saida is not None and resultado.stdout != saida:
        problemas.append(f"saída {resultado.stdout!r} != {saida!r}")
    if contem is not None and contem not in resultado.stdout:
        problemas.append(f"saída sem {contem!r}: {resultado.stdout!r}")
    if erro_contem is not None and erro_contem not in resultado.stderr:
        problemas.append(f"erro sem {erro_contem!r}: {resultado.stderr!r}")
    if problemas:
        falhas.append(nome)
        print(f"FALHOU {nome}: " + "; ".join(problemas))
    else:
        print(f"passou {nome}")


def escreve(pasta, nome, conteudo):
    caminho = os.path.join(pasta, nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(conteudo[1:] if conteudo.startswith("\n") else conteudo)
    return nome


FFI = r'''
função nome_do_erro(erro: ErroEstrangeiro) -> Texto {
  retorne caso erro {
    BibliotecaNãoEncontrada(_) => "BibliotecaNãoEncontrada"
    SímboloNãoEncontrado(_) => "SímboloNãoEncontrado"
    AssinaturaInválida(_) => "AssinaturaInválida"
    ArgumentoInválido(_) => "ArgumentoInválido"
    BilheteVencido(_) => "BilheteVencido"
    ForaDoAlcance(_) => "ForaDoAlcance"
    FalhaEstrangeira(_) => "FalhaEstrangeira"
  }
}
função mostrar(diário: Diário, valor: Resultado<ValorEstrangeiro, ErroEstrangeiro>) -> Unidade {
  caso valor {
    Certo(v) => caso v.como_flutuante() {
      Algum(n) => diário.registrar(n.para_texto())
      Nenhum => caso v.como_inteiro() {
        Algum(n) => diário.registrar(n.para_texto())
        Nenhum => diário.registrar("sem numero")
      }
    }
    Erro(falha) => diário.registrar(nome_do_erro(falha))
  }
  retorne unidade
}
função principal(diário: Diário, estrangeiras: Estrangeiras) -> Unidade {
  seja porta = estrangeiras.restritas_a(["m", "provaffi"])
  caso porta.abrir("m") {
    Certo(matematica) => {
      caso matematica.declarar("sqrt", "flutuante(flutuante)") {
        Certo(raiz) => mostrar(diário, raiz.chamar([ValorEstrangeiro.de_flutuante(144.0f)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      caso matematica.declarar("pow", "flutuante(flutuante,flutuante)") {
        Certo(potencia) => mostrar(diário, potencia.chamar([ValorEstrangeiro.de_flutuante(2.0f), ValorEstrangeiro.de_flutuante(10.0f)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      caso matematica.declarar("scalbn", "flutuante(flutuante,inteiro32)") {
        Certo(escala) => {
          mostrar(diário, escala.chamar([ValorEstrangeiro.de_flutuante(1.5f), ValorEstrangeiro.de_inteiro(3)]))
          mostrar(diário, escala.chamar([ValorEstrangeiro.de_flutuante(1.5f), ValorEstrangeiro.de_inteiro(3000000000)]))
          mostrar(diário, escala.chamar([ValorEstrangeiro.de_inteiro(3), ValorEstrangeiro.de_inteiro(3)]))
        }
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      matematica.fechar()
    }
    Erro(falha) => diário.registrar(nome_do_erro(falha))
  }
  caso porta.abrir("provaffi") {
    Certo(biblioteca) => {
      caso biblioteca.declarar("soma8", "flutuante(flutuante,flutuante,flutuante,flutuante,flutuante,flutuante,flutuante,flutuante)") {
        Certo(soma) => mostrar(diário, soma.chamar([
          ValorEstrangeiro.de_flutuante(1.0f), ValorEstrangeiro.de_flutuante(2.0f),
          ValorEstrangeiro.de_flutuante(3.0f), ValorEstrangeiro.de_flutuante(4.0f),
          ValorEstrangeiro.de_flutuante(5.0f), ValorEstrangeiro.de_flutuante(6.0f),
          ValorEstrangeiro.de_flutuante(7.0f), ValorEstrangeiro.de_flutuante(8.0f)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      caso biblioteca.declarar("mistura", "flutuante(inteiro,flutuante,inteiro32,flutuante,texto,flutuante,inteiro,flutuante)") {
        Certo(mistura) => mostrar(diário, mistura.chamar([
          ValorEstrangeiro.de_inteiro(10), ValorEstrangeiro.de_flutuante(0.5f),
          ValorEstrangeiro.de_inteiro(20), ValorEstrangeiro.de_flutuante(0.25f),
          ValorEstrangeiro.de_texto("abc"), ValorEstrangeiro.de_flutuante(1.0f),
          ValorEstrangeiro.de_inteiro(3), ValorEstrangeiro.de_flutuante(2.0f)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      caso biblioteca.declarar("inteiros8", "inteiro(inteiro,inteiro,inteiro,inteiro,inteiro,inteiro,inteiro,inteiro)") {
        Certo(soma) => mostrar(diário, soma.chamar([
          ValorEstrangeiro.de_inteiro(1), ValorEstrangeiro.de_inteiro(2),
          ValorEstrangeiro.de_inteiro(3), ValorEstrangeiro.de_inteiro(4),
          ValorEstrangeiro.de_inteiro(5), ValorEstrangeiro.de_inteiro(6),
          ValorEstrangeiro.de_inteiro(7), ValorEstrangeiro.de_inteiro(8)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      caso biblioteca.declarar("sem_retorno", "unidade(flutuante)") {
        Certo(chamada) => mostrar(diário, chamada.chamar([ValorEstrangeiro.de_flutuante(9.0f)]))
        Erro(falha) => diário.registrar(nome_do_erro(falha))
      }
      biblioteca.fechar()
    }
    Erro(falha) => diário.registrar(nome_do_erro(falha))
  }
  retorne unidade
}
'''

LIB_C = r'''
#include <stdint.h>
#include <string.h>
double soma8(double a,double b,double c,double d,double e,double f,double g,double h){return a+b+c+d+e+f+g+h;}
double mistura(int64_t a,double b,int32_t c,double d,const char*t,double e,int64_t f,double g){return a+b+c+d+(double)strlen(t)+e+f+g;}
int64_t inteiros8(int64_t a,int64_t b,int64_t c,int64_t d,int64_t e,int64_t f,int64_t g,int64_t h){return a+b+c+d+e+f+g+h;}
void sem_retorno(double x){(void)x;}
'''

FLUTUANTE = r'''
função perto(a: Flutuante, b: Flutuante) -> Lógico {
  retorne (a - b).absoluto() <= 1e-12 * (1.0f + b.absoluto())
}
teste "flutuante geral" {
  verifique 7.para_flutuante() == 7.0f
  verifique 1.5f + 2.25f == 3.75f
  verifique 7.5f % 2.0f == 1.5f
  verifique (-7.5f).módulo_euclidiano(2.0f) == 0.5f
  verifique perto(Flutuante.pi(), 3.141592653589793f)
  verifique Flutuante.tau() == 2.0f * Flutuante.pi()
  verifique 144.0f.raiz_quadrada() == 12.0f
  verifique 3.0f.hipotenusa(4.0f) == 5.0f
  verifique 2.0f.potência(10.0f) == 1024.0f
  verifique 1.9f.piso() == 1.0f e 1.1f.teto() == 2.0f
  verifique 2.5f.arredondar() == 2.0f e 3.5f.arredondar() == 4.0f
  verifique (-1.9f).truncar() == -1.0f
  verifique 1.25f.fração() == 0.25f
  verifique 1.5f.para_texto() == "1.5"
  verifique (-0.0f).para_texto() == "-0.0"
  verifique Flutuante.infinito().para_texto() == "inf"
  verifique Flutuante.não_número().para_texto() == "nan"
  verifique 10000000000000000.0f.para_texto() == "1e+16"
  verifique caso Flutuante.analisar("1,5") {
    Certo(n) => n == 1.5f
    Erro(_) => falso
  }
  verifique caso Flutuante.analisar("inf") {
    Certo(_) => falso
    Erro(falha) => caso falha {
      FormatoInválido(_) => verdadeiro
      _ => falso
    }
  }
  verifique caso Flutuante.analisar("1e999") {
    Certo(_) => falso
    Erro(falha) => caso falha {
      ForaDoIntervalo(_) => verdadeiro
      _ => falso
    }
  }
  verifique 1.9f.para_inteiro() == Certo(1)
  verifique Flutuante.não_número().para_inteiro() == Erro(ErroDeConta.NãoÉInteiro)
  verifique [-0.0f, 1.0f, -1.0f, 0.0f].ordenar() == [-1.0f, -0.0f, 0.0f, 1.0f]
  verifique Flutuante.interpolar(0.0f, 10.0f, 0.5f) == 5.0f
  verifique Flutuante.passo_suave(0.0f, 1.0f, 0.5f) == 0.5f
  verifique 5.limitar(0, 10) == 5
  verifique resultado(5.limitar(10, 0)) == Erro(ErroDeConta.IntervaloVazio)
  verifique (-5).absoluto() == 5
  verifique 5.sinal() == 1 e (-5).sinal() == -1 e 0.sinal() == 0
  verifique 3.mínimo(7) == 3 e 3.máximo(7) == 7
}
teste "falsas do subconjunto" {
  seja diario = Diário.falso()
  diario.registrar("descartado")
  seja argumentos = Argumentos.falsos(["um", "dois"])
  verifique argumentos.lista() == ["um", "dois"]
  seja escrita = EscritaDeArquivos.falsa()
  verifique caso escrita.escrever_texto("x.txt", "oi") {
    Certo(_) => verdadeiro
    Erro(_) => falso
  }
}
'''

MOD_A = r'''
seja segredo = 10
público função buscar() -> Inteiro { retorne 1 }
público função valor_a() -> Inteiro { retorne buscar() + segredo }
teste "teste de a não roda no main" {
  verifique valor_a() == 999
}
'''
MOD_B = r'''
seja segredo = 20
público função buscar() -> Inteiro { retorne 2 }
público função valor_b() -> Inteiro { retorne buscar() + segredo }
'''
MOD_MAIN = r'''
importe "a" { valor_a }
importe "b" { valor_b }
função principal(diário: Diário) -> Unidade {
  diário.registrar((valor_a() + valor_b()).para_texto())
  retorne unidade
}
teste "teste do main" {
  verifique valor_a() == 11
}
'''
FIG_A = r'''
público tipo Figura = variantes { Circulo(Inteiro), Quadrado }
função area(figura: Figura) -> Inteiro {
  retorne caso figura {
    Circulo(raio) => raio * 100
    Quadrado => 1
  }
}
público função area_a() -> Inteiro {
  seja figura: Figura = Circulo(2)
  retorne area(figura)
}
'''
FIG_B = r'''
público tipo Silhueta = variantes { Circulo(Inteiro), Triangulo }
função area(figura: Silhueta) -> Inteiro {
  retorne caso figura {
    Circulo(raio) => raio + 1000
    Triangulo => 2
  }
}
público função area_b() -> Inteiro {
  seja figura: Silhueta = Circulo(2)
  retorne area(figura)
}
'''
FIG_MAIN = r'''
importe "fig-a" { Figura, area_a }
importe "fig-b" { Silhueta, area_b }
função principal(diário: Diário) -> Unidade {
  seja figura: Figura = Circulo(2)
  seja silhueta: Silhueta = Circulo(2)
  diário.registrar(caso figura {
    Circulo(raio) => (raio + 110).para_texto()
    Quadrado => "quadrado"
  })
  diário.registrar(caso silhueta {
    Circulo(raio) => raio.para_texto()
    Triangulo => "triangulo"
  })
  diário.registrar((area_a() + area_b() - 200).para_texto())
  retorne unidade
}
'''
TESTES = r'''
função dobro(n: Inteiro) -> Inteiro { retorne n * 2 }
teste "dobro de dois" {
  verifique dobro(2) == 4
}
teste "falha de propósito" {
  verifique dobro(2) == 5
}
teste "outro que passa" {
  verifique dobro(3) == 6
}
'''
TESTE_ESTOURO = r'''
teste "estoura" {
  verifique 9223372036854775807 + 1 > 0
}
teste "depois" {
  verifique 1 == 1
}
'''
TESTE_PILHA = r'''
função gira(x: Inteiro) -> Inteiro { retorne gira(x + 1) }
teste "pilha" {
  verifique gira(0) == 0
}
teste "depois" {
  verifique 1 == 1
}
'''
TESTE_ERRO_TIPO = r'''
função dobro(n: Inteiro) -> Inteiro { retorne n * 2 }
teste "erro dentro" {
  verifique dobro("x") == 4
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix="aprumo-limites-") as pasta:
        if len(sys.argv) > 1:
            motor = os.path.abspath(sys.argv[1])
        else:
            motor = os.path.join(pasta, "aprumo-motor")
            construcao = roda(
                [sys.executable, os.path.join(RAIZ, "aprumo", "aprumo"),
                 "compilar", "motor/principal.apr", "-o", motor], RAIZ)
            confere("construir motor pela referência", construcao, 0)
            if falhas:
                return 1

        # 1. Flutuante estrangeiro sem libffi + Flutuante geral
        escreve(pasta, "ffi.apr", FFI)
        escreve(pasta, "provaffi.c", LIB_C)
        biblioteca = roda(
            ["gcc", "-shared", "-fPIC", "-o",
             os.path.join(pasta, "libprovaffi.so"),
             os.path.join(pasta, "provaffi.c")], pasta)
        confere("compilar biblioteca de prova", biblioteca, 0)
        confere(
            "flutuante estrangeiro (libm, 8 parâmetros, mistura)",
            roda([motor, "executar", "ffi.apr"], pasta,
                 {"LD_LIBRARY_PATH": pasta}),
            0,
            saida="12.0\n1024.0\n12.0\nArgumentoInválido\n"
                  "ArgumentoInválido\n36.0\n39.75\n36\nsem numero\n")
        escreve(pasta, "flutuante.apr", FLUTUANTE)
        confere("flutuante geral e falsas do subconjunto",
                roda([motor, "testar", "flutuante.apr"], pasta), 0,
                saida="passou: flutuante geral\n"
                      "passou: falsas do subconjunto\n"
                      "2 passaram, 0 falharam\n")

        # 2. Colisão de nomes entre módulos
        escreve(pasta, "mod/a.apr", MOD_A)
        escreve(pasta, "mod/b.apr", MOD_B)
        escreve(pasta, "mod/main.apr", MOD_MAIN)
        confere("mesmo público e privado em módulos diferentes",
                roda([motor, "executar", "mod/main.apr"], pasta), 0,
                saida="33\n")
        confere("testar roda só teste da raiz",
                roda([motor, "testar", "mod/main.apr"], pasta), 0,
                saida="passou: teste do main\n1 passaram, 0 falharam\n")
        escreve(pasta, "mod/fig-a.apr", FIG_A)
        escreve(pasta, "mod/fig-b.apr", FIG_B)
        escreve(pasta, "mod/fig-main.apr", FIG_MAIN)
        confere("construtores homônimos pelo tipo",
                roda([motor, "executar", "mod/fig-main.apr"], pasta), 0,
                saida="112\n2\n1002\n")
        erros = [
            ("importado x próprio é APR204",
             'importe "a" { buscar }\n'
             'função buscar() -> Inteiro { retorne 3 }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar(buscar().para_texto())\n'
             '  retorne unidade\n}\n', "APR204"),
            ("importado x importado é APR204",
             'importe "a" { buscar }\nimporte "b" { buscar }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar(buscar().para_texto())\n'
             '  retorne unidade\n}\n', "APR204"),
            ("nome inexistente é APR201",
             'importe "a" { fantasma }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar("oi")\n  retorne unidade\n}\n', "APR201"),
            ("nome privado é APR201",
             'importe "a" { segredo }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar(segredo().para_texto())\n'
             '  retorne unidade\n}\n', "APR201"),
            ("importação não usada é APR206",
             'importe "a" { buscar }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar("oi")\n  retorne unidade\n}\n', "APR206"),
            ("módulo inexistente é APR202",
             'importe "nao-existe" { qualquer }\n'
             'função principal(diário: Diário) -> Unidade {\n'
             '  diário.registrar("oi")\n  retorne unidade\n}\n', "APR202"),
        ]
        for indice, (nome, fonte, codigo) in enumerate(erros):
            arquivo = escreve(pasta, f"mod/erro{indice}.apr", fonte)
            confere(nome, roda([motor, "verificar", arquivo], pasta), 2,
                    erro_contem=codigo)
        escreve(pasta, "mod/ciclo-a.apr",
                'importe "ciclo-b" { de_b }\n'
                'público função de_a() -> Inteiro { retorne de_b() }\n')
        escreve(pasta, "mod/ciclo-b.apr",
                'importe "ciclo-a" { de_a }\n'
                'público função de_b() -> Inteiro { retorne de_a() }\n')
        confere("ciclo é APR203 no importe que fecha",
                roda([motor, "verificar", "mod/ciclo-a.apr"], pasta), 2,
                erro_contem="APR203 em mod/ciclo-b.apr, linha 1")
        escreve(pasta, "mod/quebrado.apr",
                'público função valor() -> Inteiro {\n'
                '  retorne "texto"\n}\n')
        escreve(pasta, "mod/usa-quebrado.apr",
                'importe "quebrado" { valor }\n'
                'função principal(diário: Diário) -> Unidade {\n'
                '  diário.registrar(valor().para_texto())\n'
                '  retorne unidade\n}\n')
        confere("erro em dependência aponta arquivo/linha originais",
                roda([motor, "verificar", "mod/usa-quebrado.apr"], pasta), 2,
                erro_contem="APR318 em mod/quebrado.apr, linha 2")
        confere("api lista só públicos da raiz",
                roda([motor, "api", "mod/a.apr"], pasta), 0,
                saida="público função buscar() -> Inteiro\n"
                      "público função valor_a() -> Inteiro\n")
        confere("api da raiz sem público é vazia",
                roda([motor, "api", "mod/main.apr"], pasta), 0, saida="")

        # 3. testar no motor nativo
        escreve(pasta, "testes.apr", TESTES)
        confere("testar com falha no meio",
                roda([motor, "testar", "testes.apr"], pasta), 1,
                saida="passou: dobro de dois\n"
                      "falhou: falha de propósito "
                      "(testes.apr, linha 6: verifique dobro(2) == 5)\n"
                      "passou: outro que passa\n"
                      "2 passaram, 1 falharam\n")
        escreve(pasta, "sem-teste.apr",
                'função principal(diário: Diário) -> Unidade {\n'
                '  diário.registrar("oi")\n  retorne unidade\n}\n')
        confere("testar sem testes",
                roda([motor, "testar", "sem-teste.apr"], pasta), 0,
                saida="0 passaram, 0 falharam\n")
        escreve(pasta, "teste-estouro.apr", TESTE_ESTOURO)
        confere("estouro falha só aquele teste",
                roda([motor, "testar", "teste-estouro.apr"], pasta), 1,
                contem="falhou: estoura (conta fora de resultado(...) "
                       "falhou: conta Inteiro estourou 64 bits (linha 2))")
        escreve(pasta, "teste-pilha.apr", TESTE_PILHA)
        confere("pilha falha só aquele teste",
                roda([motor, "testar", "teste-pilha.apr"], pasta), 1,
                saida="falhou: pilha (pilha esgotada por recursão sem fim)\n"
                      "passou: depois\n1 passaram, 1 falharam\n")
        escreve(pasta, "teste-erro-tipo.apr", TESTE_ERRO_TIPO)
        confere("verificar confere corpo de teste",
                roda([motor, "verificar", "teste-erro-tipo.apr"], pasta), 2,
                erro_contem="APR318")
        confere("testar recusa erro de tipo em teste",
                roda([motor, "testar", "teste-erro-tipo.apr"], pasta), 2,
                erro_contem="APR318")
        confere("arquivos falsos da conformidade no motor",
                roda([motor, "testar",
                      "conformidade/passa/arquivos-falsos.apr"], RAIZ), 0,
                contem="2 passaram, 0 falharam")
        confere("estrangeiras falsas da conformidade no motor",
                roda([motor, "testar",
                      "conformidade/passa/teste-estrangeira-falsa.apr"],
                     RAIZ), 0,
                contem="1 passaram, 0 falharam")

    if falhas:
        print(f"{len(falhas)} prova(s) falharam: {', '.join(falhas)}")
        return 1
    print("todas as provas dos três limites passaram")
    return 0


if __name__ == "__main__":
    sys.exit(main())
