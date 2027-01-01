#!/usr/bin/env python3
"""LSP mínimo da Aprumo sobre os diagnósticos JSON da ferramenta.

stdio, JSON-RPC com Content-Length. initialize, initialized,
textDocument/didOpen e didChange (sincronização completa) publicam
diagnósticos rodando `aprumo verificar --json` num temporário;
shutdown/exit encerram. Sem dependência externa.
Uso: python3 ferramentas/lsp/aprumo_lsp.py
"""
import json, os, subprocess, sys, tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
APRUMO = os.path.join(RAIZ, "aprumo", "aprumo")

def ler_mensagem():
    tamanho = None
    while True:
        linha = sys.stdin.buffer.readline()
        if not linha:
            return None
        linha = linha.strip()
        if not linha:
            break
        if linha.lower().startswith(b"content-length:"):
            tamanho = int(linha.split(b":", 1)[1])
    if tamanho is None:
        return None
    return json.loads(sys.stdin.buffer.read(tamanho).decode("utf-8"))

def enviar(obj):
    dados = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(dados))
    sys.stdout.buffer.write(dados)
    sys.stdout.buffer.flush()

def diagnosticar(uri, texto):
    with tempfile.NamedTemporaryFile("w", suffix=".apr", delete=False,
                                     encoding="utf-8") as f:
        f.write(texto); caminho = f.name
    try:
        r = subprocess.run([sys.executable, APRUMO, "verificar", caminho,
                            "--json"], capture_output=True, text=True)
        try:
            dados = json.loads(r.stdout)
        except ValueError:
            dados = {"diagnósticos": []}
    finally:
        os.unlink(caminho)
    diags = []
    for d in dados.get("diagnósticos", []):
        linha = max(d.get("linha", 1) - 1, 0)
        coluna = max(d.get("coluna", 1) - 1, 0)
        trecho = d.get("trecho") or ""
        diags.append({
            "range": {"start": {"line": linha, "character": coluna},
                      "end": {"line": linha,
                              "character": coluna + max(len(trecho), 1)}},
            "severity": 1 if d.get("gravidade") == "erro" else 2,
            "code": d.get("código", ""),
            "source": "aprumo",
            "message": d.get("mensagem", "")})
    enviar({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri, "diagnostics": diags}})

def main():
    while True:
        msg = ler_mensagem()
        if msg is None:
            return
        metodo, mid = msg.get("method", ""), msg.get("id")
        if metodo == "initialize":
            enviar({"jsonrpc": "2.0", "id": mid, "result": {
                "capabilities": {"textDocumentSync": 1},
                "serverInfo": {"name": "aprumo-lsp", "version": "0.1.0"}}})
        elif metodo in ("textDocument/didOpen", "textDocument/didChange"):
            doc = msg["params"]["textDocument"]
            texto = doc.get("text")
            if texto is None:
                texto = msg["params"]["contentChanges"][-1]["text"]
            diagnosticar(doc["uri"], texto)
        elif metodo == "shutdown":
            enviar({"jsonrpc": "2.0", "id": mid, "result": None})
        elif metodo == "exit":
            return

if __name__ == "__main__":
    main()
