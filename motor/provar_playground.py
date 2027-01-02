#!/usr/bin/env python3
"""Prova do interpretador do playground (motor/interpretador.apr).

Cada exemplo de motor/exemplos-playground/ roda de dois jeitos:
  1. referência: ./aprumo/aprumo executar exemplo.apr
  2. playground: ./aprumo/aprumo executar motor/playground.apr
     -- '<fonte do exemplo>' (conferidor + interpretador em Aprumo)
Nos exemplos executáveis a saída precisa ser idêntica. Limite,
capacidade recusada e diagnóstico conferem pelo trecho nomeado.
Uso: python3 motor/provar_playground.py [nome-do-exemplo]
"""
import os
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APRUMO = os.path.join(RAIZ, "aprumo", "aprumo")
EXEMPLOS = os.path.join(RAIZ, "motor", "exemplos-playground")

# exemplo -> como conferir
REFERENCIA = {
    "decimal", "conta-e-texto", "lista-e-intervalo", "caso-e-tente",
    "svg-circulos",
}
TRECHOS = {
    "sem-principal": ["válido"],
    "principal-sem-parametros": ["erro: Quebrou(motivo)"],
    "capacidade-rede": ["válido", "não executado no playground", "Rede"],
    "invalido": ["erro APR402"],
    "limite-recursao": ["APR602", "limite de profundidade"],
    "limite-passos": ["limite de 30000 passos"],
    "erro-de-conta": ["antes", "APR601", "divisão por zero"],
}


def roda(argumentos, timeout=180):
    inicio = time.time()
    processo = subprocess.run(
        [sys.executable, APRUMO, *argumentos],
        capture_output=True, text=True, cwd=RAIZ, timeout=timeout,
    )
    return processo, time.time() - inicio


def main():
    filtro = sys.argv[1] if len(sys.argv) > 1 else ""
    nomes = sorted(
        nome[:-4] for nome in os.listdir(EXEMPLOS) if nome.endswith(".apr")
    )
    falhas = 0
    for nome in nomes:
        if filtro and filtro not in nome:
            continue
        caminho = os.path.join(EXEMPLOS, nome + ".apr")
        with open(caminho, encoding="utf-8") as arquivo:
            fonte = arquivo.read()
        playground, tempo = roda(
            ["executar", "motor/playground.apr", "--", fonte]
        )
        saida = playground.stdout.rstrip("\n")
        if nome in REFERENCIA:
            referencia, _ = roda(["executar", caminho])
            esperado = referencia.stdout.rstrip("\n")
            ok = playground.returncode == 0 and saida == esperado
            detalhe = "" if ok else f"\n  esperado: {esperado!r}\n  obtido:   {saida!r}"
        else:
            trechos = TRECHOS.get(nome, [])
            ok = playground.returncode == 0 and all(
                trecho in saida for trecho in trechos
            )
            if nome == "sem-principal":
                ok = ok and saida == "válido"
            detalhe = "" if ok else f"\n  trechos: {trechos}\n  obtido: {saida!r}"
        print(f"{'ok  ' if ok else 'FALHA'} {nome} ({tempo:.1f}s){detalhe}")
        if not ok:
            falhas += 1
            print(playground.stderr)
    print(f"playground: {len(nomes) - falhas}/{len(nomes)} exemplos")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
