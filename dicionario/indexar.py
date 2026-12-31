#!/usr/bin/env python3
"""Indexa o dicionário pt-BR uma vez, para consultar sem varrer.

Gera mapa.db (SQLite): palavras do dicionário ortográfico VERO e
verbetes/grupos de sinônimos do tesauro. Consulta depois é busca
no índice, não abertura de arquivo com 312 mil palavras.
Rodar de novo só quando a fonte for atualizada.
"""
import json, pathlib, sqlite3

BASE = pathlib.Path(__file__).parent
FONTE = BASE / "fonte"

def main():
    db = BASE / "mapa.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE palavras (palavra TEXT PRIMARY KEY, fonte TEXT NOT NULL);
        CREATE TABLE sinonimos (palavra TEXT NOT NULL, grupo TEXT NOT NULL);
        CREATE INDEX idx_sinonimos_palavra ON sinonimos(palavra);
        CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
        CREATE TABLE correspondencias (
            ingles TEXT NOT NULL, aprumo TEXT NOT NULL,
            categoria TEXT NOT NULL, nota TEXT NOT NULL DEFAULT '',
            contexto TEXT NOT NULL DEFAULT '');
        CREATE INDEX idx_corr_ingles ON correspondencias(ingles);
        CREATE INDEX idx_corr_aprumo ON correspondencias(aprumo);
    """)
    linhas = (FONTE / "pt_BR.dic").read_text(encoding="utf-8-sig").splitlines()
    palavras = {(l.split("/")[0].strip().lower(), "vero")
                for l in linhas[1:] if l.strip()}
    con.executemany("INSERT OR IGNORE INTO palavras VALUES (?, ?)", palavras)

    grupos, atual, restantes = [], None, 0
    with open(FONTE / "th_pt_BR.dat", encoding="utf-8") as arq:
        next(arq)
        for linha in arq:
            linha = linha.rstrip("\n")
            if restantes == 0:
                atual, _, n = linha.rpartition("|")
                restantes = int(n) if n.isdigit() else 0
                if atual:
                    con.execute("INSERT OR IGNORE INTO palavras VALUES (?, 'tesauro')",
                                (atual.lower(),))
            else:
                restantes -= 1
                partes = linha.split("|")
                if atual and len(partes) > 2:
                    grupo = ", ".join(dict.fromkeys(p for p in partes[2:] if p))
                    grupos.append((atual.lower(), grupo))
    con.executemany("INSERT INTO sinonimos VALUES (?, ?)", grupos)

    # Correspondência inglês -> Aprumo: cada sinônimo em inglês vira
    # uma linha apontando para o mesmo equivalente em português.
    dados = json.loads((BASE / "correspondencia.json").read_text(encoding="utf-8"))
    linhas_corr = []
    for entrada in dados["entradas"]:
        for termo in entrada["ingles"].split(" / "):
            linhas_corr.append((termo.strip().lower(), entrada["aprumo"],
                                entrada["categoria"], entrada.get("nota", ""), entrada.get("contexto", "")))
    con.executemany("INSERT INTO correspondencias VALUES (?, ?, ?, ?, ?)", linhas_corr)
    total = con.execute("SELECT COUNT(*) FROM palavras").fetchone()[0]
    con.executemany("INSERT INTO meta VALUES (?, ?)", [
        ("fonte", "VERO + tesauro pt-BR (LibreOffice/dictionaries, pt_BR)"),
        ("commit_fonte", "79195b017e6d70151337856c59e7d13d311d6630"),
        ("palavras_indexadas", str(total)),
        ("grupos_sinonimos", str(len(grupos))),
        ("correspondencias_en_pt", str(len(linhas_corr))),
    ])
    con.commit(); con.close()
    print(f"mapa.db pronto: {total} palavras, {len(grupos)} grupos de sinônimos, "
          f"{len(linhas_corr)} correspondências inglês->Aprumo")

if __name__ == "__main__":
    main()
