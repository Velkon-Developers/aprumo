#!/usr/bin/env python3
"""Regenera o contexto embutido em aprumo.py (fluência embutida).

Processo obrigatório depois de mudar ESPECIFICACAO-v0.1.md ou
dicionario/correspondencia.json:

    python3 aprumo/gerar_contexto.py

Gera o contexto das fontes, calcula o selo (sha256 das duas fontes)
e reescreve o bloco entre os marcadores em aprumo.py. A suíte de
conformidade falha se o embutido divergir das fontes atuais, então
esquecer este passo aparece na hora. `aprumo contexto` nunca lê as
fontes: imprime o embutido, funcionando com a ferramenta sozinha.
"""
import os, re, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from aprumo import gerar_contexto_das_fontes

def main():
    raiz = os.path.dirname(AQUI)
    texto, selo = gerar_contexto_das_fontes(raiz)
    caminho = os.path.join(AQUI, "aprumo.py")
    with open(caminho, encoding="utf-8") as f:
        fonte = f.read()
    bloco = ("# --- contexto embutido (gerado por "
             "aprumo/gerar_contexto.py; não editar) ---\n"
             f"CONTEXTO_SELO = {selo!r}\n"
             f"CONTEXTO_EMBUTIDO = {texto!r}\n"
             "# --- fim do contexto embutido ---")
    novo, trocas = re.subn(
        r"# --- contexto embutido.*?# --- fim do contexto embutido ---",
        lambda _m: bloco, fonte, count=1, flags=re.S)
    if trocas != 1:
        print("marcadores do contexto embutido não encontrados em "
              "aprumo.py", file=sys.stderr)
        return 2
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(novo)
    print(f"contexto embutido regenerado: selo {selo}, "
          f"{len(texto.splitlines())} linhas, {len(texto)} caracteres")
    return 0

if __name__ == "__main__":
    sys.exit(main())
