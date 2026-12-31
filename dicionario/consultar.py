#!/usr/bin/env python3
"""Consulta o mapa do dicionário pt-BR sem varrer arquivo nenhum.

Uso:
  python3 consultar.py função aprumo caso     # existe? sinônimos?
  python3 consultar.py --prefixo funç         # palavras que começam assim
  python3 consultar.py --ingles match length  # termo do treino -> Aprumo
  python3 consultar.py --aprumo caso          # Aprumo -> termo em inglês
"""
import pathlib, sqlite3, sys

DB = pathlib.Path(__file__).parent / "mapa.db"

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return 2
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    if args[0] == "--prefixo":
        prefixo = args[1].lower()
        linhas = con.execute(
            "SELECT palavra FROM palavras WHERE palavra >= ? AND palavra < ? "
            "ORDER BY palavra LIMIT 30",
            (prefixo, prefixo[:-1] + chr(ord(prefixo[-1]) + 1))).fetchall()
        print(", ".join(p for (p,) in linhas) or "nada com esse prefixo")
        return 0
    if args[0] in ("--ingles", "--aprumo"):
        coluna, outra = ("ingles", "aprumo") if args[0] == "--ingles" else ("aprumo", "ingles")
        for termo in args[1:]:
            linhas = con.execute(
                f"SELECT {outra}, categoria, nota, contexto FROM correspondencias "
                f"WHERE lower({coluna}) = ? ORDER BY {outra}",
                (termo.lower(),)).fetchall()
            if not linhas:
                print(f"{termo}: sem correspondência registrada")
            for equivalente, categoria, nota, contexto in linhas:
                extra = (f" [contexto: {contexto}]" if contexto else "") + (f" — {nota}" if nota else "")
                print(f"{termo} -> {equivalente} ({categoria}){extra}")
        return 0
    for palavra in args:
        alvo = palavra.lower()
        fonte = con.execute("SELECT fonte FROM palavras WHERE palavra = ?",
                            (alvo,)).fetchone()
        print(f"{palavra}: {'existe (' + fonte[0] + ')' if fonte else 'NÃO está no mapa'}")
        for (grupo,) in con.execute(
                "SELECT grupo FROM sinonimos WHERE palavra = ? LIMIT 3", (alvo,)):
            print(f"  sinônimos: {grupo[:160]}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
