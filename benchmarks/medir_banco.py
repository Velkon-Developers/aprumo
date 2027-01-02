#!/usr/bin/env python3
"""Medição honesta do banco versionado (projeto 2, 7.22).

Sobe casa/banco-versionado.apr em porta local, grava N versões
ramificadas via HTTP (pai = versão anterior na metade dos casos,
raiz nos demais), depois lê versões antigas (viagem no tempo) e
confere os valores. Sem comparação com outra linguagem: número
é desta máquina, deste interpretador, pedido sequencial com
Connection: close. Uso: python3 medicao/medir_banco.py [N]
"""
import json, os, subprocess, sys, time, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
PORTA = 18766

def pede(metodo, caminho, corpo=None):
    dados = corpo.encode() if corpo else None
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORTA}{caminho}", data=dados,
        method=metodo)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, json.loads(r.read().decode())

proc = subprocess.Popen(
    [sys.executable, os.path.join(RAIZ, "aprumo", "aprumo"),
     "executar", os.path.join(RAIZ, "casa", "banco-versionado.apr"),
     "--", str(PORTA)],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            pede("GET", "/"); break
        except Exception:
            time.sleep(0.05)
    inicio = time.perf_counter()
    for i in range(1, N + 1):
        pai = i - 1 if i % 2 == 0 else 0
        estado, criada = pede("POST", "/gravar", json.dumps({
            "pai": pai, "chave": f"chave{i % 500}",
            "valor": f"valor{i}", "mensagem": f"versão {i}"}))
        assert estado == 201 and criada["versao"] == i, criada
    gravacao = time.perf_counter() - inicio
    inicio = time.perf_counter()
    leituras = 0
    for versao in range(2, N + 1, 2):
        estado, par = pede(
            "GET", f"/chave/chave{versao % 500}?versao={versao}")
        assert estado == 200 and par["valor"] == f"valor{versao}", par
        leituras += 1
    leitura = time.perf_counter() - inicio
    estado, raiz = pede("GET", "/estado?versao=0")
    assert estado == 200 and raiz["total"] == 0, raiz
    rss = 0
    with open(f"/proc/{proc.pid}/status") as f:
        for linha in f:
            if linha.startswith("VmRSS:"):
                rss = int(linha.split()[1]) / 1024
    print(json.dumps({
        "versoes_gravadas": N,
        "gravacao_s": round(gravacao, 3),
        "gravacoes_por_s": round(N / gravacao),
        "leituras_viagem_no_tempo": leituras,
        "leitura_s": round(leitura, 3),
        "leituras_por_s": round(leituras / leitura),
        "rss_mib": round(rss, 1),
        "metodo": "HTTP sequencial local, interpretador, "
                  "Connection: close; sem x1 com outra linguagem",
    }, ensure_ascii=False, indent=2))
finally:
    proc.terminate()
