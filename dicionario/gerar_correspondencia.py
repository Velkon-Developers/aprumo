#!/usr/bin/env python3
"""Gera CORRESPONDENCIA.md a partir de correspondencia.json (fonte única)."""
import collections, json, pathlib

BASE = pathlib.Path(__file__).parent
dados = json.loads((BASE / "correspondencia.json").read_text(encoding="utf-8"))
linhas = ["# Correspondência inglês -> Aprumo", "",
    "Material de treino em inglês, traduzido termo a termo: cada conceito",
    "que a IA conhece em inglês tem exatamente um equivalente em português",
    "na Aprumo. Sinônimos em inglês (`length`/`size`/`count`/`len`) caem",
    "todos no mesmo equivalente (`quantidade`) — é assim que o repertório",
    "em inglês vira repertório em português sem perder conceito e sem",
    "inventar sinônimo novo. Fonte única: `correspondencia.json`, indexada",
    "no `mapa.db`; este arquivo é gerado dela, não editar na mão.", "",
    "Consulta: `python3 consultar.py --ingles match length` ou",
    "`python3 consultar.py --aprumo caso`.", ""]
por = collections.OrderedDict()
for e in dados["entradas"]:
    por.setdefault(e["categoria"], []).append(e)
for cat, entradas in por.items():
    linhas += [f"## {cat}", "", "| Inglês (treino) | Aprumo | Nota |", "|---|---|---|"]
    for e in entradas:
        ctx = f" (contexto: {e['contexto']})" if e.get('contexto') else ''
        linhas.append(f"| {e['ingles']}{ctx} | {e['aprumo']} | {e.get('nota', '')} |")
    linhas.append("")
(BASE / "CORRESPONDENCIA.md").write_text("\n".join(linhas), encoding="utf-8")
print(f"CORRESPONDENCIA.md gerada: {len(dados['entradas'])} entradas")
