#!/usr/bin/env python3
"""Prova do sandbox MCP (projeto 3, 7.23): cliente MCP real
por stdio contra `aprumo mcp`, sem modelo e sem rede.

Handshake antigo e descoberta nova, cálculo financeiro,
relatório com argumentos, concessão de leitura estreitada e
fugas recusadas nomeando antes de executar. Sai 0 só se tudo
bater; imprime cada caso.
"""
import json, os, subprocess, sys, tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APRUMO = os.path.join(RAIZ, "aprumo", "aprumo")

class Cliente:
    def __init__(self, *args):
        self.p = subprocess.Popen(
            [sys.executable, APRUMO, "mcp", *args],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True)
        self.id = 0
    def enviar(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
    def pedir(self, metodo, params=None):
        self.id += 1
        self.enviar({"jsonrpc": "2.0", "id": self.id,
                     "method": metodo, "params": params or {}})
        linha = self.p.stdout.readline()
        assert linha, "servidor fechou sem responder"
        resp = json.loads(linha)
        assert resp["id"] == self.id, resp
        assert "error" not in resp, resp
        return resp["result"]
    def chamar(self, nome, argumentos):
        r = self.pedir("tools/call",
                       {"name": nome, "arguments": argumentos})
        return r["isError"], r["structuredContent"]
    def fechar(self):
        self.p.stdin.close()
        assert self.p.wait(timeout=5) == 0

FINANCEIRO = """módulo agente
função principal(diário: Diário)
    -> Resultado<Unidade, Texto> {
  seja total = 19_90 + 19_90 + 19_90 - 9_90
  diário.registrar("total: " + total.para_texto())
  retorne Certo(unidade)
}
"""

def codigo_de(dados):
    return dados["diagnósticos"][0]["código"]

def main():
    casos = []
    def caso(nome, condicao, detalhe=""):
        casos.append(condicao)
        print(("passou: " if condicao else "FALHOU: ") +
              nome + (f" ({detalhe})" if detalhe else ""))

    with tempfile.TemporaryDirectory() as pasta:
        with open(os.path.join(pasta, "dados.txt"), "w",
                  encoding="utf-8") as f:
            f.write("segredo da pasta concedida")
        c = Cliente("--permitir",
                    f"LeituraDeArquivos:{pasta}",
                    "--tempo", "3", "--saida", "10000")
        init = c.pedir("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "prova-aprumo",
                           "version": "1"}})
        caso("handshake initialize",
             init["protocolVersion"] == "2025-11-25" and
             "tools" in init["capabilities"])
        c.enviar({"jsonrpc": "2.0",
                  "method": "notifications/initialized"})
        lista = c.pedir("tools/list")
        nomes = {f["name"] for f in lista["tools"]}
        caso("tools/list em português",
             nomes == {"executar_aprumo", "verificar_aprumo",
                       "contexto_aprumo"}, str(sorted(nomes)))

        erro, r = c.chamar("executar_aprumo",
                           {"codigo": FINANCEIRO})
        caso("cálculo financeiro exato",
             not erro and r["saída"].strip() == "total: 49,80"
             and r["manifesto"] == ["Diário"], str(r))

        relatorio = """módulo agente
função principal(diário: Diário, argumentos: Argumentos)
    -> Resultado<Unidade, Texto> {
  diário.registrar("itens: " +
    argumentos.lista().quantidade().para_texto())
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo", {
            "codigo": relatorio,
            "argumentos": ["a", "b", "c"]})
        caso("relatório com argumentos",
             not erro and r["saída"].strip() == "itens: 3")

        leitura = """módulo agente
função principal(arquivos: LeituraDeArquivos,
                 diário: Diário)
    -> Resultado<Unidade, ErroDeArquivo> {
  seja texto = tente arquivos.ler_texto("dados.txt")
  diário.registrar(texto)
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": leitura})
        caso("leitura concedida e estreitada",
             not erro and "pasta concedida" in r["saída"])

        fuga = leitura.replace('"dados.txt"',
                               '"../dados.txt"')
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": fuga})
        caso("fuga de pasta recusada",
             erro and "ForaDoAlcance" in
             r["erro"]["mensagem"], str(r))

        sem_declarar = """módulo agente
função principal(diário: Diário)
    -> Resultado<Unidade, Texto> {
  seja pagina = rede.buscar_texto("https://exemplo.com")
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": sem_declarar})
        caso("usar Rede sem declarar é APR402",
             erro and codigo_de(r) == "APR402", str(r))

        declarar_sem_concessao = """módulo agente
função principal(escrita: EscritaDeArquivos,
                 diário: Diário)
    -> Resultado<Unidade, ErroDeArquivo> {
  tente escrita.escrever_texto("prova.txt", "x")
  diário.registrar("escreveu")
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": declarar_sem_concessao})
        caso("declarar Escrita sem concessão é APR701",
             erro and codigo_de(r) == "APR701" and
             "EscritaDeArquivos" in
             r["diagnósticos"][0]["mensagem"] and
             not os.path.exists(os.path.join(pasta,
                                             "prova.txt")))

        estrangeiras = """módulo agente
função principal(estrangeiras: Estrangeiras,
                 diário: Diário)
    -> Resultado<Unidade, ErroEstrangeiro> {
  seja biblioteca = tente estrangeiras.abrir("c")
  diário.registrar(biblioteca.nome())
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": estrangeiras})
        caso("Estrangeiras nunca entra (APR701)",
             erro and codigo_de(r) == "APR701")

        importe = 'importe "../segredo" { segredo }\n' + \
            FINANCEIRO.split("\n", 1)[1]
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": importe})
        caso("importe na caixa é APR703",
             erro and codigo_de(r) == "APR703")

        laco = """módulo agente
função principal(diário: Diário)
    -> Resultado<Unidade, Texto> {
  variável conta = 0
  para cada _ em Intervalo.de(0, 9223372036854775807) {
    conta = conta + 1
  }
  diário.registrar(conta.para_texto())
  retorne Certo(unidade)
}
"""
        erro, r = c.chamar("executar_aprumo",
                           {"codigo": laco})
        caso("laço sem fim é APR702 sem travar servidor",
             erro and codigo_de(r) == "APR702", str(r))

        erro, r = c.chamar("executar_aprumo",
                           {"codigo": FINANCEIRO})
        caso("servidor vivo depois das fugas",
             not erro and "49,80" in r["saída"])
        c.fechar()

    # revisão nova: sem handshake, server/discover + _meta
    meta = {"io.modelcontextprotocol/protocolVersion":
              "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {}}
    c = Cliente()
    desc = c.pedir("server/discover", {"_meta": meta})
    caso("server/discover revisão nova",
         "2026-07-28" in desc["supportedVersions"])
    r = c.pedir("tools/call", {
        "name": "verificar_aprumo", "_meta": meta,
        "arguments": {"codigo": FINANCEIRO}})
    caso("verificar sem executar",
         not r["isError"] and
         r["structuredContent"]["manifesto"] == ["Diário"] and
         not r["structuredContent"]["executado"])
    c.fechar()

    print(f"{sum(casos)}/{len(casos)} casos certos")
    return 0 if all(casos) else 1

if __name__ == "__main__":
    sys.exit(main())
