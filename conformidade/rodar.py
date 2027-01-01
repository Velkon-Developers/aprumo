#!/usr/bin/env python3
"""Suíte de conformidade da Aprumo (fatias 1 a 5, seção 11).

passa/: verificar + testar devem sair 0.
recusa/: verificar deve sair 2 com o código APR da primeira linha,
em formato humano e JSON. Exceção: APR601/APR602 são erros de
execução — rodam com executar e devem sair 1 nomeando o código.
auxiliar/: módulos importados pelos programas da suíte.
avisos/: APR901/APR902 sem bloquear, humano e JSON.
Fatia 3: formatar cada programa que passa (cópia temporária) e
conferir idempotência + mesmo resultado; contexto conferido contra
a especificação; api humana e JSON.
Ajustes de Caio (30/12/2026): linha é unidade de sentido (quebra
por estrutura, teto de segurança 160); contexto é fluência
embutida (funciona sem as fontes ao lado e falha se divergir
delas); ensaio de erro com Octetos.de e recusa de código em inglês
com diagnóstico em português; nome pelo contexto (SomarTudo
executa com só aviso APR901).
Fatia 4: compila/ compila para nativo (gcc -O2) e a saída precisa
bater com o interpretador; fora do subconjunto é APR603 nomeando o
limite; programa que não verifica não compila (mesmo diagnóstico).
Fatia 6: capacidade Argumentos (falsos em teste, lista real depois
de -- no interpretador e argv no nativo, manifesto mostra) e o
programa real da casa, casa/orcamento.apr, interpretado e compilado
com a mesma saída.
Fatia 9: mapa da linha — arena contígua na ordem do roteiro,
busca antecipada da próxima estação e vetor onde couber no C
gerado, semântica idêntica.
Fatia 11: setores grandes com selo curto e lenhador podando em
paralelo olhando o veio (vivo não corta, morto poda/reaproveita).
Fatia 14: burocracia barata — cache de galhos por hash do selo,
alocador de setor por gaveta de tamanho sem trava no caminho
comum, índice de galhos em blocos (pai+diferença).
Fatia 12: bifurcação de perfis — trem-bala (--perfil rapido) com
arena linear, fileira mutável amortizada, bilhete geração+versão
vencido recusado sem tocar memória, partida preguiçosa sem fio
nem lenhador, recursão profunda e APR602 sob demanda; mesma
semântica nos dois perfis.
Fatia 8: lista e texto arborizados com tronco-DNA — versão velha
intacta e ramo sem sobrescrever (compila/arborizado.apr, nativo ==
interpretador) e harness C sobre o código gerado provando dúvida
selo-contra-selo (galho corrompido não verifica) e reconstrução
pela receita do tronco, galhos sãos compartilhados.
Fatia 7: fluência na raiz — vocabulário embutido gerado do mapa do
dicionário (só seção conjunta, tamanho no C gerado), estreitamento
semântico com sugestão/ambiguidade, hospedeiro recusando argumento
byte inválido nos dois motores (APR007), percentual exato e
Decimal.analisar falando português.
Fatia 5: conta conferida inline com builtin de overflow e prova de
intervalo registrada no C gerado; Decimal 128 bits, Mapa e Conjunto
nativos (programas em compila/); estouro compilado sai APR601;
recursão profunda roda na pilha grande e recursão sem fim sai
APR602 com diagnóstico, nunca morte muda.
Fatia 15C: cor/tela/arquivo — compila/arte.apr pixel a pixel nos
dois motores e perfis; compila/arquivo-aleatorio.apr roda isolado
em pastas temporárias (aleatório com semente do hospedeiro igual
nos motores, arquivo restrito escrevendo e relendo, fora do
alcance recusado sem criar arquivo fora, PNG decodificado no
harness com pixel esperado e CRC de pedaço conferido; byte do
PNG pode diferir entre motores pela zlib, pixel não). Rede,
relógio e ambiente nativos continuam fora (APR603).
Fatia 17: a intérprete — compila/interprete.apr negocia com
libc/libm do sistema nos dois motores e perfis (tradução, nulo
virando Nenhum, mutação em memória, bilhete vencido, restrição,
assinatura/símbolo/argumento recusados nomeando a variante).
Fatia 18: o construtor nosso — compila/construtor.apr monta
cena como dado (sólidos, textura procedural, luz, sombra
projetada, rebote) e renderiza o mesmo pixel nos dois
motores e perfis, sem produto estrangeiro executando.
Fatia 19: dados das imagens de Caio, cobertura das camadas —
compila/malha-objeto.apr prova malha triangular com normal
suave, grupo como objeto reutilizável e instância
transformada; compila/camadas.apr prova material físico
(vidro/pele/cabelo/tecido/metal gasto), luz de área com sombra
suave, câmera fotográfica com foco e composição
(sobrepor/texto), mesmo pixel nos dois motores e perfis.
Fatia 20: vídeo nosso — compila/video.apr prova quadros como
função do tempo com suavizar, Vídeo como valor e GIF89a
próprio com mesmo tamanho/CRC nos dois motores e perfis.
Fatia 21: tipografia e movimento — compila/tipografia.apr
prova texto vetorial com acento, curvas de entrada/saída,
gradiente, cartão com sombra, transição cruzada, montador
equivalente e GIF com paleta adaptativa (corte mediano),
mesmo pixel e mesmo CRC nos dois motores e perfis.
Fatia 22 (seção 7.15): fonte TTF verdadeira —
compila/fonte-ttf.apr roda isolado em pastas temporárias com
os Archivo 400/700/900 reais de conformidade/fontes/ e fonte
sintética composta montada pelo harness; mesmo pixel, largura
e erro nomeado no interpretador e nos dois perfis.
GIF com diferença entre quadros — compila/gif-diferenca.apr
prova paleta de 255 cores + índice 255 transparente, primeiro
quadro inteiro, seguintes recortados na caixa do que mudou
contra o anterior já quantizado (igual transparente, disposal
1), quadro idêntico como 1x1 transparente, quadro único e
vídeo vazio, mesmo tamanho/CRC nos dois motores e perfis.
Capacidade em teste é sempre falsa; disco de verdade só nas
pastas temporárias do harness da 15C.
"""
import json, os, re, shutil, subprocess, sys, tempfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
APRUMO = os.path.join(RAIZ, "..", "aprumo", "aprumo")
EXECUCAO = {"APR601", "APR602"}
puladas = []

# Pacote público: o programa real da casa não viaja; o exemplo
# público equivalente (mesma fatia 6, preços de demonstração)
# entra no lugar, com o total dele. No projeto, casa/ existe e
# nada muda.
ORCAMENTO = os.path.join(RAIZ, "..", "casa", "orcamento.apr")
ORCAMENTO_TOTAL = "*Total: R$ 2.379,91*"
if not os.path.exists(ORCAMENTO):
    ORCAMENTO = os.path.join(RAIZ, "..", "exemplos", "orcamento.apr")
    ORCAMENTO_TOTAL = "*Total: R$ 1.019,91*"

# A recusa de codificação inválida intencional não viaja em
# snapshot UTF-8 (o byte inválido é o objeto da prova). Se o
# arquivo não veio, a suíte o gera byte a byte antes de rodar,
# para a prova executar em vez de ser pulada.
_CODIFICACAO = os.path.join(RAIZ, "recusa", "ingles-codificacao.apr")
if not os.path.exists(_CODIFICACAO):
    with open(_CODIFICACAO, "wb") as _f:
        _f.write(b"// espera: APR001\n"
                 b"// english code saved wrong: fun\xe7ao\n"
                 b"fn main() { return 42 }\n")

def roda(*args):
    return subprocess.run([sys.executable, APRUMO, *args],
                          capture_output=True, text=True)

def espera_de(caminho):
    with open(caminho, "rb") as f:
        primeira = f.readline().decode("utf-8", "replace").strip().lstrip("\ufeff")
    return primeira.removeprefix("// espera:").strip()

falhas = total = 0
for nome in sorted(os.listdir(os.path.join(RAIZ, "passa"))):
    if not nome.endswith(".apr"):
        continue
    total += 1
    caminho = os.path.join(RAIZ, "passa", nome)
    v, t = roda("verificar", caminho), roda("testar", caminho)
    ok = v.returncode == 0 and t.returncode == 0
    print(f"{'ok  ' if ok else 'FALHA'} passa/{nome}")
    if not ok:
        falhas += 1
        print(v.stdout, v.stderr, t.stdout, t.stderr)
for nome in sorted(os.listdir(os.path.join(RAIZ, "recusa"))):
    if not nome.endswith(".apr"):
        continue
    total += 1
    caminho = os.path.join(RAIZ, "recusa", nome)
    esperado = espera_de(caminho)
    if esperado in EXECUCAO:
        r = roda("executar", caminho)
        ok = r.returncode == 1 and esperado in r.stderr
        print(f"{'ok  ' if ok else 'FALHA'} recusa/{nome} ({esperado})")
        if not ok:
            falhas += 1
            print(r.stdout, r.stderr)
        continue
    humano = roda("verificar", caminho)
    maquina = roda("verificar", "--json", caminho)
    try:
        codigo = json.loads(maquina.stdout)["diagnósticos"][0]["código"]
    except Exception:
        codigo = None
    ok = humano.returncode == 2 and esperado in humano.stderr and \
         maquina.returncode == 2 and codigo == esperado
    if nome == "ingles.apr":
        ok = ok and "esperado item de módulo" in humano.stderr and \
            "função" in humano.stderr
    print(f"{'ok  ' if ok else 'FALHA'} recusa/{nome} ({esperado})")
    if not ok:
        falhas += 1
        print(humano.stdout, humano.stderr, maquina.stdout, maquina.stderr)

# ---- fatia 3: formatador idempotente, mesmo resultado ----
with tempfile.TemporaryDirectory() as tmp:
    shutil.copytree(RAIZ, os.path.join(tmp, "conformidade"))
    shutil.copytree(os.path.join(RAIZ, "..", "exemplos"),
                    os.path.join(tmp, "exemplos"))
    alvos = [os.path.join(tmp, "conformidade", "passa", n)
             for n in sorted(os.listdir(os.path.join(RAIZ, "passa")))
             if n.endswith(".apr")]
    alvos += [os.path.join(tmp, "exemplos", n)
              for n in sorted(os.listdir(os.path.join(RAIZ, "..",
                                                      "exemplos")))
              if n.endswith(".apr")]
    for caminho in alvos:
        total += 1
        nome = os.path.relpath(caminho, tmp)
        f1 = roda("formatar", caminho)
        with open(caminho, encoding="utf-8") as f: uma = f.read()
        f2 = roda("formatar", caminho)
        with open(caminho, encoding="utf-8") as f: duas = f.read()
        v, tt = roda("verificar", caminho), roda("testar", caminho)
        ok = f1.returncode == 0 and f2.returncode == 0 and uma == duas \
            and v.returncode == 0 and tt.returncode == 0
        print(f"{'ok  ' if ok else 'FALHA'} formatar/{nome}")
        if not ok:
            falhas += 1
            print(f1.stdout, f1.stderr, v.stdout, v.stderr,
                  tt.stdout, tt.stderr)

# ---- ajuste Caio: linha é unidade de sentido, quebra por estrutura ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(tmp, "sentido.apr")
    with open(alvo, "w", encoding="utf-8") as f:
        f.write(
            "função total_com_taxas(preço: Decimal, taxa: Decimal, "
            "desconto: Decimal) -> Decimal {\n"
            "  retorne preço + taxa - desconto\n}\n\n"
            "teste \"sentido inteiro numa linha\" {\n"
            "  seja nomes = [\"Ana\", \"Bia\", \"Caio\"]\n"
            "  verifique nomes.quantidade() == 3 e "
            "total_com_taxas(100_00, 10_00, 5_00) == 105_00\n}\n")
    f1 = roda("formatar", alvo)
    with open(alvo, encoding="utf-8") as f: uma = f.read()
    f2 = roda("formatar", alvo)
    with open(alvo, encoding="utf-8") as f: duas = f.read()
    tt = roda("testar", alvo)
    linhas = uma.split("\n")
    ok = f1.returncode == 0 and f2.returncode == 0 and uma == duas \
        and tt.returncode == 0 \
        and any(l.startswith("    -> Decimal") for l in linhas) \
        and any(l.strip() == '\"Ana\",' for l in linhas) \
        and any("verifique nomes.quantidade() == 3 e "
                "total_com_taxas(100_00, 10_00, 5_00) == 105_00" in l
                and len(l) > 76 for l in linhas) \
        and all(len(l) <= 160 for l in linhas)
    print(f"{'ok  ' if ok else 'FALHA'} formatar/estrutura-sentido.apr")
    if not ok:
        falhas += 1
        print(uma, tt.stdout, tt.stderr)

# ---- fatia 3: avisos APR901/APR902 sem bloquear ----
total += 1
caminho = os.path.join(RAIZ, "avisos", "avisos.apr")
humano = roda("verificar", caminho)
maquina = roda("verificar", "--json", caminho)
execucao = roda("testar", caminho)
try:
    dados = json.loads(maquina.stdout)
    codigos = {d["código"] for d in dados["diagnósticos"]}
    ok = humano.returncode == 0 and maquina.returncode == 0 and \
        execucao.returncode == 0 and \
        "nome maiúsculo pelo contexto" in execucao.stdout and \
        dados["válido"] is True and {"APR901", "APR902"} <= codigos and \
        all(d["gravidade"] == "aviso" for d in dados["diagnósticos"]) and \
        "APR901" in humano.stderr and "APR902" in humano.stderr
except Exception:
    ok = False
print(f"{'ok  ' if ok else 'FALHA'} avisos/avisos.apr (APR901 APR902)")
if not ok:
    falhas += 1
    print(humano.stdout, humano.stderr, maquina.stdout, maquina.stderr)

# ---- fatia 3: contexto conferido contra a especificação ----
total += 1
ctx = roda("contexto")
with open(os.path.join(RAIZ, "..", "ESPECIFICACAO-v0.1.md"),
          encoding="utf-8") as f:
    spec = f.read()
secao7 = spec.split("## 7. Biblioteca")[1].split("## 8.")[0]
assinaturas = [l for l in secao7.split("\n") if l.startswith("função ")
               and "{" not in l]
codigos_spec = set(re.findall(r"`(APR\d{3})`", spec))
ok = ctx.returncode == 0 and \
    all(a in ctx.stdout for a in assinaturas) and \
    all(c in ctx.stdout for c in codigos_spec) and \
    "19_90" in ctx.stdout
# fluência embutida: embutido igual ao gerado das fontes atuais,
# com selo, e ferramenta sozinha (sem fontes ao lado) imprime igual
sys.path.insert(0, os.path.join(RAIZ, "..", "aprumo"))
import aprumo as ferramenta
gerado, selo = ferramenta.gerar_contexto_das_fontes(
    os.path.join(RAIZ, ".."))
ok = ok and ferramenta.CONTEXTO_EMBUTIDO == gerado and \
    ferramenta.CONTEXTO_SELO == selo and \
    f"Selo das fontes: {selo}" in ctx.stdout and \
    ctx.stdout == ferramenta.CONTEXTO_EMBUTIDO
with tempfile.TemporaryDirectory() as tmp:
    sozinha = os.path.join(tmp, "aprumo.py")
    shutil.copy(os.path.join(RAIZ, "..", "aprumo", "aprumo.py"), sozinha)
    r = subprocess.run([sys.executable, sozinha, "contexto"],
                       capture_output=True, text=True, cwd=tmp)
    ok = ok and r.returncode == 0 and r.stdout == ctx.stdout
print(f"{'ok  ' if ok else 'FALHA'} contexto "
      f"({len(ctx.stdout.splitlines())} linhas, "
      f"{len(ctx.stdout)} caracteres, {len(assinaturas)} assinaturas)")
if not ok:
    falhas += 1
    print([a for a in assinaturas if a not in ctx.stdout][:5],
          [c for c in codigos_spec if c not in ctx.stdout])

# ---- fatia 3: api humana e JSON, ordenada por nome ----
total += 1
alvo = os.path.join(RAIZ, "auxiliar", "clientes.apr")
humano = roda("api", alvo)
maquina = roda("api", "--json", alvo)
try:
    nomes = [i["nome"] for i in json.loads(maquina.stdout)["itens"]]
    ok = humano.returncode == 0 and maquina.returncode == 0 and \
        nomes == ["buscar", "Cliente", "LIMITE"] and \
        "público função buscar(nome: Texto) -> Cliente" in humano.stdout
except Exception:
    ok = False
print(f"{'ok  ' if ok else 'FALHA'} api/auxiliar/clientes.apr")
if not ok:
    falhas += 1
    print(humano.stdout, humano.stderr, maquina.stdout, maquina.stderr)

# ---- fatia 4: compilar nativo, equivalência com o interpretador ----
with tempfile.TemporaryDirectory() as tmp:
    for nome in sorted(os.listdir(os.path.join(RAIZ, "compila"))):
        if not nome.endswith(".apr") or nome in ("arquivo-aleatorio.apr", "fonte-ttf.apr"):
            continue
        total += 1
        caminho = os.path.join(RAIZ, "compila", nome)
        executavel = os.path.join(tmp, nome[:-4])
        compilado = roda("compilar", caminho, "-o", executavel)
        if nome in ("argumentos.apr", "vocabulario.apr"):
            entrada = ["site", "desconto=10"] \
                if nome == "argumentos.apr" else \
                ["site", "manut", "desconto=10%"]
            interpretado = roda("executar", caminho, "--", *entrada)
            comando_nativo = [executavel, *entrada]
        else:
            interpretado = roda("executar", caminho)
            comando_nativo = [executavel]
        nativo = subprocess.run(comando_nativo, capture_output=True,
                                text=True) if compilado.returncode == 0 \
            else None
        ok = compilado.returncode == 0 and nativo is not None and \
            nativo.returncode == interpretado.returncode and \
            nativo.stdout == interpretado.stdout
        print(f"{'ok  ' if ok else 'FALHA'} compila/{nome} "
              f"(nativo == interpretador)")
        if not ok:
            falhas += 1
            print(compilado.stdout, compilado.stderr,
                  interpretado.stdout, interpretado.stderr,
                  nativo.stdout if nativo else "",
                  nativo.stderr if nativo else "")
    # fora do subconjunto: APR603 nomeando o limite
    total += 1
    alvo = os.path.join(tmp, "rede.apr")
    with open(alvo, "w", encoding="utf-8") as f:
        f.write("função principal(rede: Rede, "
                "diário: Diário) -> Unidade {\n"
                "  caso rede.buscar_texto(\"https://exemplo\") {\n"
                "    Certo(texto) => diário.registrar(texto)\n"
                "    Erro(_) => diário.registrar(\"erro\")\n  }\n"
                "  retorne unidade\n}\n")
    r = roda("compilar", alvo, "-o", os.path.join(tmp, "rede"))
    ok = r.returncode == 2 and "APR603" in r.stderr and \
        "Rede" in r.stderr
    print(f"{'ok  ' if ok else 'FALHA'} compila/fora-do-subconjunto "
          f"(APR603)")
    if not ok:
        falhas += 1
        print(r.stdout, r.stderr)
    # programa que não verifica não compila, mesmo diagnóstico
    total += 1
    r = roda("compilar", os.path.join(RAIZ, "recusa",
                                      "sem-capacidade.apr"),
             "-o", os.path.join(tmp, "x"))
    ok = r.returncode == 2 and "APR402" in r.stderr
    print(f"{'ok  ' if ok else 'FALHA'} compila/nao-verifica (APR402)")
    if not ok:
        falhas += 1
        print(r.stdout, r.stderr)

# ---- fatia 5: estouro, pilha e prova no C gerado ----
with tempfile.TemporaryDirectory() as tmp:
    def compila_e_roda(nome, fonte, limite=30):
        caminho = os.path.join(tmp, nome + ".apr")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(fonte)
        executavel = os.path.join(tmp, nome)
        compilado = roda("compilar", caminho, "-o", executavel)
        if compilado.returncode != 0:
            return compilado, None, ""
        nativo = subprocess.run([executavel], capture_output=True,
                                text=True, timeout=limite)
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
        return compilado, nativo, codigo_c

    total += 1
    _, nativo, codigo_c = compila_e_roda(
        "estouro",
        "função principal(diário: Diário) -> Unidade {\n"
        "  seja maior = 9223372036854775807\n"
        "  diário.registrar((maior + 1).para_texto())\n"
        "  retorne unidade\n}\n")
    ok = nativo is not None and nativo.returncode == 1 and \
        "APR601" in nativo.stderr and \
        "__builtin_add_overflow" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} compila/estouro (APR601, builtin)")
    if not ok:
        falhas += 1
        print(nativo.stdout if nativo else "", nativo.stderr if nativo else "")

    total += 1
    _, nativo, codigo_c = compila_e_roda(
        "profunda",
        "função soma_ate(n: Inteiro) -> Inteiro {\n"
        "  retorne se n < 1 {\n    0\n  } senão {\n"
        "    n + soma_ate(n - 1)\n  }\n}\n"
        "função principal(diário: Diário) -> Unidade {\n"
        "  diário.registrar(soma_ate(200000).para_texto())\n"
        "  retorne unidade\n}\n")
    ok = nativo is not None and nativo.returncode == 0 and \
        nativo.stdout.strip() == "20000100000" and \
        "prova de intervalo" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} compila/recursao-profunda "
          f"(200 mil quadros, prova de intervalo)")
    if not ok:
        falhas += 1
        print(nativo.stdout if nativo else "", nativo.stderr if nativo else "")

    total += 1
    _, nativo, _ = compila_e_roda(
        "sem-fim",
        "função gira(n: Inteiro) -> Inteiro {\n"
        "  retorne 1 + gira(n + 1)\n}\n"
        "função principal(diário: Diário) -> Unidade {\n"
        "  diário.registrar(gira(0).para_texto())\n"
        "  retorne unidade\n}\n")
    ok = nativo is not None and nativo.returncode == 1 and \
        "APR602" in nativo.stderr
    print(f"{'ok  ' if ok else 'FALHA'} compila/recursao-sem-fim (APR602)")
    if not ok:
        falhas += 1
        print(nativo.stdout if nativo else "", nativo.stderr if nativo else "")

# ---- fatia 6: programa real da casa, interpretado == compilado ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    casa = ORCAMENTO
    entrada = ["site", "manut", "cliente=parceiro",
               "desconto=10%", "entrada=30%", "parcelas=3"]
    manifesto = roda("verificar", "--json", casa)
    testes = roda("testar", casa)
    interpretado = roda("executar", casa, "--", *entrada)
    executavel = os.path.join(tmp, "orcamento")
    compilado = roda("compilar", casa, "-o", executavel)
    nativo = subprocess.run([executavel, *entrada],
                            capture_output=True, text=True) \
        if compilado.returncode == 0 else None
    try:
        caps = json.loads(manifesto.stdout)["manifesto"]
    except Exception:
        caps = []
    ok = caps == ["Argumentos", "Diário"] and \
        testes.returncode == 0 and interpretado.returncode == 0 and \
        nativo is not None and nativo.returncode == 0 and \
        nativo.stdout == interpretado.stdout and \
        ORCAMENTO_TOTAL in interpretado.stdout
    print(f"{'ok  ' if ok else 'FALHA'} casa/orcamento.apr "
          f"(manifesto, testes, nativo == interpretador)")
    if not ok:
        falhas += 1
        print(manifesto.stdout, testes.stdout, testes.stderr,
              interpretado.stdout, interpretado.stderr,
              compilado.stdout, compilado.stderr,
              nativo.stdout if nativo else "",
              nativo.stderr if nativo else "")

# ---- fatia 7: byte inválido nos dois motores + seção embutida ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    casa = ORCAMENTO
    executavel = os.path.join(tmp, "orcamento")
    compilado = roda("compilar", casa, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    invalido = b"\xff"
    interpretado = subprocess.run(
        [sys.executable.encode(), APRUMO.encode(), b"executar",
         casa.encode(), b"--", invalido], capture_output=True)
    nativo = subprocess.run([executavel.encode(), invalido],
                            capture_output=True) \
        if compilado.returncode == 0 else None
    secao = re.search(r"vocabulário embutido \(fatia 7\): "
                      r"(\d+) entradas, (\d+) bytes", codigo_c)
    ok = compilado.returncode == 0 and secao is not None and \
        int(secao.group(2)) < 100000 and \
        interpretado.returncode == 2 and \
        b"APR007" in interpretado.stderr and \
        nativo is not None and nativo.returncode == 2 and \
        b"APR007" in nativo.stderr
    print(f"{'ok  ' if ok else 'FALHA'} fatia7/byte-invalido-e-secao "
          f"({secao.group(1) if secao else '?'} entradas, "
          f"{secao.group(2) if secao else '?'} bytes)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr,
              interpretado.stderr,
              nativo.stderr if nativo else "")


# ---- fatia 8: tronco-DNA, dúvida selo-contra-selo, reconstrução ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "arborizado.apr")
    executavel = os.path.join(tmp, "arborizado")
    compilado = roda("compilar", alvo, "-o", executavel)
    harness = os.path.join(tmp, "harness.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    AprT_Lista__Inteiro lista = "
            "apr_arb_Lista_Inteiro_vazia();\n"
            "    for (int64_t i = 0; i < 100; i++)\n"
            "        lista = apr_arb_Lista_Inteiro_acrescentar"
            "(lista, i);\n"
            "    lista = apr_arb_Lista_Inteiro_congelar(lista);\n"
            "    assert(lista.quantidade == 100 && "
            "lista.galhos_qtd == 1);\n"
            "    assert(apr_arb_Lista_Inteiro_verificar_galho"
            "(lista, 0));\n"
            "    AprT_Lista__Inteiro velha = lista;\n"
            "    apr_arb_Lista_Inteiro_galho_em(lista, 0)"
            "->itens[32] = -777;\n"
            "    assert(!apr_arb_Lista_Inteiro_verificar_galho"
            "(lista, 0));\n"
            "    AprT_Lista__Inteiro reconstruida =\n"
            "        apr_arb_Lista_Inteiro_reconstruir_galho"
            "(lista, 0);\n"
            "    assert(apr_arb_Lista_Inteiro_verificar_galho"
            "(reconstruida, 0));\n"
            "    assert(apr_arb_Lista_Inteiro_item_em"
            "(reconstruida, 32) == 32);\n"
            "    assert(apr_arb_Lista_Inteiro_item_em"
            "(reconstruida, 99) == 99);\n"
            "    assert(apr_arb_Lista_Inteiro_galho_em"
            "(reconstruida, 0) != "
            "apr_arb_Lista_Inteiro_galho_em(velha, 0));\n"
            "    AprTexto texto = {\"\", 0, NULL};\n"
            "    for (int i = 0; i < 100; i++)\n"
            "        texto = apr_concatena(texto, "
            "(AprTexto){\"aprumo \", 7, NULL});\n"
            "    assert(texto.tronco && texto.tamanho == 700);\n"
            "    assert(apr_texto_verificar_galho(texto, 0));\n"
            "    apr_tronco_galho(texto.tronco, 0)"
            "->dados[300] = 'X';\n"
            "    assert(!apr_texto_verificar_galho(texto, 0));\n"
            "    AprTexto reconstruido = "
            "apr_texto_reconstruir_galho(texto, 0);\n"
            "    assert(apr_texto_verificar_galho(reconstruido, 0));\n"
            "    assert(apr_texto_quantidade(reconstruido) == 700);\n"
            "    assert(apr_texto_conter(reconstruido, "
            "(AprTexto){\"aprumo aprumo\", 13, NULL}));\n"
            "    printf(\"tronco-dna ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "tronco-dna ok" in prova.stdout
    print(f"{'ok  ' if ok else 'FALHA'} fatia8/tronco-dna "
          f"(selo-contra-selo, reconstrução pela receita)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")

# ---- fatia 9: mapa da linha (arena, busca antecipada, vetor) ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "lista.apr")
    executavel = os.path.join(tmp, "lista9")
    compilado = roda("compilar", alvo, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness9.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    char *a = apr_aloca(32);\n"
            "    char *b = apr_aloca(48);\n"
            "    char *c = apr_aloca(16);\n"
            "    assert(((uintptr_t)a & 15) == 0);\n"
            "    assert(b == a + 32 && c == b + 48);\n"
            "    apr_busca_antecipada(b);\n"
            "    apr_busca_antecipada(NULL);\n"
            "    printf(\"mapa-da-linha ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness9")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "mapa-da-linha ok" in prova.stdout and \
        "apr_busca_antecipada" in codigo_c and \
        "APR_DISTANCIA_LINHA" in codigo_c and \
        "restrict" in codigo_c and "apr_arena_atual" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia9/mapa-da-linha "
          f"(arena contígua, busca antecipada, vetor)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")


# ---- fatia 10: montador que congela (prova de não-publicação) ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "montador.apr")
    executavel = os.path.join(tmp, "montador")
    compilado = roda("compilar", alvo, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness10.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    AprT_Lista__Inteiro parcial = apr_fn_construir"
            "(0, 50, apr_arb_Lista_Inteiro_vazia());\n"
            "    assert(parcial.quantidade == 50 && "
            "parcial.galhos_qtd == 1);\n"
            "    assert(apr_arb_Lista_Inteiro_verificar_galho"
            "(parcial, 0));\n"
            "    AprT_Lista__Inteiro estendida = "
            "apr_arb_Lista_Inteiro_acrescentar(parcial, 999);\n"
            "    assert(parcial.quantidade == 50 && "
            "apr_arb_Lista_Inteiro_item_em(parcial, 49) == 49);\n"
            "    assert(estendida.quantidade == 51 && "
            "apr_arb_Lista_Inteiro_item_em(estendida, 50) == 999);\n"
            "    AprTexto texto = apr_fn_montar"
            "(50, (AprTexto){\"\", 0, NULL});\n"
            "    assert(texto.tronco && texto.tamanho == 350);\n"
            "    assert(apr_texto_verificar_galho(texto, 0));\n"
            "    printf(\"montador ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness10")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "montador ok" in prova.stdout and \
        "montador que congela (fatia 10)" in codigo_c and \
        "apr_montador_fn_construir" in codigo_c and \
        "apr_montador_fn_montar" in codigo_c and \
        "apr_montador_fn_nomes" in codigo_c and \
        "apr_montador_fn_sem_prova" not in codigo_c and \
        "_montador_congelar" in codigo_c and \
        "apr_montador_texto_congelar" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia10/montador-que-congela "
          f"(prova de não-publicação, publicação no meio intacta)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")


# ---- fatia 11: setores, selo curto e lenhador (olhar o veio) ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "montador.apr")
    executavel = os.path.join(tmp, "setores")
    compilado = roda("compilar", alvo, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness11.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    /* setor vivo não corta: referência viva segura */\n"
            "    AprSetor *vivo = apr_setor_aloca(4096, \"prova\");\n"
            "    assert(vivo->letra >= 'A' && vivo->letra <= 'Z');\n"
            "    assert(vivo->selo_curto[0] == vivo->letra);\n"
            "    apr_setor_reter(vivo);\n"
            "    apr_setor_soltar(vivo);\n"
            "    for (int i = 0; i < 5; i++) apr_lenhador_ciclo();\n"
            "    assert(atomic_load(&vivo->estado) == APR_SETOR_VIVO);\n"
            "    AprSetor *achado = NULL;\n"
            "    void *dados = apr_setor_busca(vivo->id, vivo->versao,"
            " &achado);\n"
            "    assert(dados == vivo->dados && achado == vivo);\n"
            "    apr_setor_leitor_sai(vivo);\n"
            "    /* leitor ativo: quarentena volta ao mapa, não corta */\n"
            "    assert(apr_setor_leitor_entra(vivo));\n"
            "    apr_setor_soltar(vivo);\n"
            "    for (int i = 0; i < 5; i++) apr_lenhador_ciclo();\n"
            "    assert(atomic_load(&vivo->estado) == APR_SETOR_VIVO);\n"
            "    /* busca em selo riscado desvia sem tocar memória */\n"
            "    apr_setor_leitor_sai(vivo);\n"
            "    assert(apr_setor_esperar_podados(1, 2000));\n"
            "    assert(atomic_load(&vivo->estado) == APR_SETOR_PODADO);\n"
            "    assert(apr_setor_busca(vivo->id, vivo->versao, NULL)"
            " == NULL);\n"
            "    /* morto podado é reaproveitado, versão sobe */\n"
            "    uint64_t versao_velha = vivo->versao;\n"
            "    AprSetor *reuso = apr_setor_aloca(2048, \"prova2\");\n"
            "    assert(reuso == vivo);\n"
            "    assert(reuso->versao == versao_velha + 1);\n"
            "    assert(apr_setores_reaproveitados_qtd() >= 1);\n"
            "    assert(apr_setor_busca(reuso->id, versao_velha, NULL)"
            " == NULL);\n"
            "    /* versão velha intacta com setores grandes */\n"
            "    AprT_Lista__Inteiro parcial = apr_fn_construir"
            "(0, 600, apr_arb_Lista_Inteiro_vazia());\n"
            "    assert(parcial.galhos_qtd == 3);\n"
            "    assert(parcial.galhos[0]->galhos[0]->setor"
            "->selo_curto[0] >= 'A');\n"
            "    AprT_Lista__Inteiro estendida ="
            " apr_arb_Lista_Inteiro_acrescentar(parcial, 999);\n"
            "    assert(parcial.quantidade == 600 &&"
            " apr_arb_Lista_Inteiro_item_em(parcial, 599) == 599);\n"
            "    assert(estendida.quantidade == 601 &&"
            " apr_arb_Lista_Inteiro_item_em(estendida, 600) == 999);\n"
            "    printf(\"setores-lenhador ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness11")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "setores-lenhador ok" in prova.stdout and \
        "apr_lenhador_fio" in codigo_c and \
        "apr_setor_veio_morto" in codigo_c and \
        "APR_SETOR_LISTA 256" in codigo_c and \
        "selo_curto" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia11/setores-lenhador "
          f"(vivo não corta, morto poda e reaproveita)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")


# ---- fatia 12: bifurcação, trem-bala nos dois perfis ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    ok = True
    detalhes = []
    for nome in sorted(os.listdir(os.path.join(RAIZ, "compila"))):
        if not nome.endswith(".apr") or nome in ("arquivo-aleatorio.apr", "fonte-ttf.apr"):
            continue
        caminho = os.path.join(RAIZ, "compila", nome)
        if nome in ("argumentos.apr", "vocabulario.apr"):
            entrada = ["site", "desconto=10"] \
                if nome == "argumentos.apr" else \
                ["site", "manut", "desconto=10%"]
            interpretado = roda("executar", caminho, "--", *entrada)
        else:
            entrada = []
            interpretado = roda("executar", caminho)
        for perfil in ("arvore", "rapido"):
            executavel = os.path.join(
                tmp, nome[:-4] + "-" + perfil)
            compilado = roda("compilar", caminho, "--perfil", perfil,
                             "-o", executavel)
            nativo = subprocess.run([executavel, *entrada],
                                    capture_output=True, text=True) \
                if compilado.returncode == 0 else None
            if not (compilado.returncode == 0 and nativo is not None
                    and nativo.returncode == interpretado.returncode
                    and nativo.stdout == interpretado.stdout):
                ok = False
                detalhes.append((nome, perfil, compilado.stderr,
                                 interpretado.stdout,
                                 nativo.stdout if nativo else "",
                                 nativo.stderr if nativo else ""))
    # perfil desconhecido é erro de uso, sem compilar nada
    ruim = roda("compilar", os.path.join(RAIZ, "compila", "lista.apr"),
                "--perfil", "fogete", "-o", os.path.join(tmp, "x"))
    ok = ok and ruim.returncode == 2
    print(f"{'ok  ' if ok else 'FALHA'} fatia12/dois-perfis "
          f"(compila/ inteiro, arvore e rapido == interpretador)")
    if not ok:
        falhas += 1
        print(detalhes, ruim.stdout, ruim.stderr)

total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "montador.apr")
    executavel = os.path.join(tmp, "trem-bala")
    compilado = roda("compilar", alvo, "--perfil", "rapido",
                     "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness12.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    /* bilhete de texto vence ao crescer: recusado sem\n"
            "       tocar a fileira, bilhete novo passa */\n"
            "    AprMontadorTexto *mt = apr_montador_texto_de("
            "(AprTexto){\"\", 0, NULL});\n"
            "    AprBilhete bilhete_velho = mt->bilhete;\n"
            "    assert(apr_montador_texto_dados(mt, bilhete_velho)"
            " == mt->dados);\n"
            "    for (int i = 0; i < 100; i++)\n"
            "        apr_montador_texto_acrescentar(mt, "
            "(AprTexto){\"aprumo \", 7, NULL});\n"
            "    assert(!apr_bilhete_valido(bilhete_velho,"
            " mt->bilhete));\n"
            "    assert(apr_montador_texto_dados(mt, bilhete_velho)"
            " == NULL);\n"
            "    assert(apr_montador_texto_dados(mt, mt->bilhete)"
            " == mt->dados);\n"
            "    AprTexto texto = apr_montador_texto_congelar(mt);\n"
            "    assert(!texto.tronco && texto.tamanho == 700);\n"
            "    assert(texto.bilhete.geracao != 0);\n"
            "    assert(apr_texto_conter(texto, "
            "(AprTexto){\"aprumo aprumo\", 13, NULL}));\n"
            "    /* bilhete de lista vence ao crescer */\n"
            "    AprT_Lista__Inteiro_Montador *ml =\n"
            "        apr_arb_Lista_Inteiro_montador_de("
            "apr_arb_Lista_Inteiro_vazia());\n"
            "    AprBilhete bilhete_lista = ml->bilhete;\n"
            "    for (int64_t i = 0; i < 600; i++)\n"
            "        apr_arb_Lista_Inteiro_montador_acrescentar(ml, i);\n"
            "    assert(apr_arb_Lista_Inteiro_montador_itens("
            "ml, bilhete_lista) == NULL);\n"
            "    assert(apr_arb_Lista_Inteiro_montador_itens("
            "ml, ml->bilhete) == ml->itens);\n"
            "    AprT_Lista__Inteiro lista =\n"
            "        apr_arb_Lista_Inteiro_montador_congelar(ml);\n"
            "    assert(lista.quantidade == 600 &&"
            " lista.galhos_qtd == 0 && lista.plano);\n"
            "    assert(lista.bilhete.geracao != 0);\n"
            "    /* versão velha intacta além do setor, sem árvore */\n"
            "    AprT_Lista__Inteiro estendida =\n"
            "        apr_arb_Lista_Inteiro_acrescentar(lista, 999);\n"
            "    assert(lista.quantidade == 600 &&\n"
            "        apr_arb_Lista_Inteiro_item_em(lista, 599) == 599);\n"
            "    assert(estendida.quantidade == 601 &&\n"
            "        apr_arb_Lista_Inteiro_item_em(estendida, 600)"
            " == 999);\n"
            "    printf(\"trem-bala ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness12")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "trem-bala ok" in prova.stdout and \
        "#define APR_PERFIL_RAPIDO 1" in codigo_c and \
        "apr_bilhete_valido" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia12/bilhete "
          f"(vencido recusado, plano sem tronco nem galho)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")

total += 1
with tempfile.TemporaryDirectory() as tmp:
    def compila_rapido(nome, fonte):
        caminho = os.path.join(tmp, nome + ".apr")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(fonte)
        executavel = os.path.join(tmp, nome)
        compilado = roda("compilar", caminho, "--perfil", "rapido",
                         "-o", executavel)
        if compilado.returncode != 0:
            return compilado, None
        return compilado, subprocess.run(
            [executavel], capture_output=True, text=True, timeout=30)
    _, profunda = compila_rapido(
        "profunda-rapido",
        "função soma_ate(n: Inteiro) -> Inteiro {\n"
        "  retorne se n < 1 {\n    0\n  } senão {\n"
        "    n + soma_ate(n - 1)\n  }\n}\n"
        "função principal(diário: Diário) -> Unidade {\n"
        "  diário.registrar(soma_ate(200000).para_texto())\n"
        "  retorne unidade\n}\n")
    _, sem_fim = compila_rapido(
        "sem-fim-rapido",
        "função gira(n: Inteiro) -> Inteiro {\n"
        "  retorne 1 + gira(n + 1)\n}\n"
        "função principal(diário: Diário) -> Unidade {\n"
        "  diário.registrar(gira(0).para_texto())\n"
        "  retorne unidade\n}\n")
    ok = profunda is not None and profunda.returncode == 0 and \
        profunda.stdout.strip() == "20000100000" and \
        sem_fim is not None and sem_fim.returncode == 1 and \
        "APR602" in sem_fim.stderr
    print(f"{'ok  ' if ok else 'FALHA'} fatia12/partida-preguicosa "
          f"(200 mil quadros sem fio, sem fim APR602)")
    if not ok:
        falhas += 1
        print(profunda.stdout if profunda else "",
              profunda.stderr if profunda else "",
              sem_fim.stdout if sem_fim else "",
              sem_fim.stderr if sem_fim else "")


# ---- fatia 13: versão soltada avisa o lenhador ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "montador.apr")
    executavel = os.path.join(tmp, "versoes13")
    compilado = roda("compilar", alvo, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness13.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    /* irmãs compartilham setores da base; soltar uma\n"
            "       manda só a ponta exclusiva para a quarentena,\n"
            "       a outra e a base ficam intactas */\n"
            "    AprT_Lista__Inteiro base = apr_fn_construir"
            "(0, 600, apr_arb_Lista_Inteiro_vazia());\n"
            "    AprT_Lista__Inteiro irma_a ="
            " apr_arb_Lista_Inteiro_acrescentar("
            "apr_arb_Lista_Inteiro_reter(base), 1000);\n"
            "    AprT_Lista__Inteiro irma_b ="
            " apr_arb_Lista_Inteiro_acrescentar("
            "apr_arb_Lista_Inteiro_reter(base), 2000);\n"
            "    int64_t podados_antes = apr_setores_podados_qtd();\n"
            "    apr_arb_Lista_Inteiro_soltar(irma_a);\n"
            "    assert(apr_setor_esperar_podados("
            "podados_antes + 1, 2000));\n"
            "    assert(irma_b.quantidade == 601 &&"
            " apr_arb_Lista_Inteiro_item_em(irma_b, 600) == 2000 &&"
            " apr_arb_Lista_Inteiro_item_em(irma_b, 599) == 599);\n"
            "    assert(base.quantidade == 600 &&"
            " apr_arb_Lista_Inteiro_item_em(base, 0) == 0 &&"
            " apr_arb_Lista_Inteiro_item_em(base, 599) == 599);\n"
            "    /* última versão que alcança o setor morre: poda e\n"
            "       o setor volta para o montador reaproveitar */\n"
            "    int64_t reaproveitados_antes ="
            " apr_setores_reaproveitados_qtd();\n"
            "    apr_arb_Lista_Inteiro_soltar(base);\n"
            "    apr_arb_Lista_Inteiro_soltar(irma_b);\n"
            "    assert(apr_setor_esperar_podados("
            "podados_antes + 3, 2000));\n"
            "    AprSetor *reuso = apr_setor_aloca(2048, \"prova13\");\n"
            "    assert(reuso != NULL);\n"
            "    assert(apr_setores_reaproveitados_qtd() >"
            " reaproveitados_antes);\n"
            "    apr_setor_soltar(reuso);\n"
            "    printf(\"versao-soltada ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness13")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "versao-soltada ok" in prova.stdout and \
        "apr_arb_Lista_Inteiro_soltar" in codigo_c and \
        "apr_texto_soltar" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia13/versao-soltada "
          f"(irmã compartilhada sobrevive, setor podado reaproveita)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")


# ---- fatia 14: burocracia barata (hash, gaveta, blocos) ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    alvo = os.path.join(RAIZ, "compila", "versoes.apr")
    executavel = os.path.join(tmp, "versoes14")
    compilado = roda("compilar", alvo, "-o", executavel)
    codigo_c = ""
    if compilado.returncode == 0:
        with open(executavel + ".c", encoding="utf-8") as f:
            codigo_c = f.read()
    harness = os.path.join(tmp, "harness14.c")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#define main apr_main_gerado\n"
            f'#include "{executavel}.c"\n'
            "#undef main\n#include <assert.h>\n"
            "int main(void) {\n"
            "    /* pai+diferença: irmã compartilha blocos do pai,\n"
            "       só o último bloco é cópia */\n"
            "    AprT_Lista__Inteiro base = apr_fn_construir"
            "(0, 5000, apr_arb_Lista_Inteiro_vazia());\n"
            "    assert(base.galhos_qtd == 20);\n"
            "    AprT_Lista__Inteiro irma_a ="
            " apr_arb_Lista_Inteiro_acrescentar"
            "(apr_arb_Lista_Inteiro_reter(base), 10000);\n"
            "    AprT_Lista__Inteiro irma_b ="
            " apr_arb_Lista_Inteiro_acrescentar"
            "(apr_arb_Lista_Inteiro_reter(base), 20000);\n"
            "    assert(irma_a.galhos[0] == base.galhos[0]);\n"
            "    assert(irma_a.galhos[1] != base.galhos[1]);\n"
            "    assert(apr_arb_Lista_Inteiro_item_em(irma_a, 5000)"
            " == 10000);\n"
            "    assert(apr_arb_Lista_Inteiro_item_em(irma_b, 5000)"
            " == 20000);\n"
            "    apr_arb_Lista_Inteiro_soltar(irma_a);\n"
            "    assert(apr_arb_Lista_Inteiro_item_em(base, 4999)"
            " == 4999);\n"
            "    assert(apr_arb_Lista_Inteiro_item_em(irma_b, 4999)"
            " == 4999);\n"
            "    apr_arb_Lista_Inteiro_soltar(irma_b);\n"
            "    apr_arb_Lista_Inteiro_soltar(base);\n"
            "    /* texto tronco+tronco e conter sem plano,\n"
            "       atravessando fronteira de galho */\n"
            "    AprTexto texto = {\"\", 0, NULL};\n"
            "    for (int i = 0; i < 600; i++)\n"
            "        texto = apr_concatena(texto,"
            " (AprTexto){\"aprumo \", 7, NULL});\n"
            "    AprTexto junto = apr_concatena"
            "(apr_texto_reter(texto), apr_texto_reter(texto));\n"
            "    assert(junto.tamanho == 8400);\n"
            "    assert(apr_texto_conter(junto,"
            " (AprTexto){\"aprumo aprumo\", 13, NULL}));\n"
            "    assert(!apr_texto_conter(junto,"
            " (AprTexto){\"zebra\", 5, NULL}));\n"
            "    apr_texto_soltar(junto);\n"
            "    apr_texto_soltar(texto);\n"
            "    /* gaveta por classe: podado volta e reaproveita */\n"
            "    int64_t podados_antes = apr_setores_podados_qtd();\n"
            "    AprSetor *setor = apr_setor_aloca(2048, \"prova14\");\n"
            "    apr_setor_soltar(setor);\n"
            "    assert(apr_setor_esperar_podados"
            "(podados_antes + 1, 2000));\n"
            "    int64_t reuso_antes ="
            " apr_setores_reaproveitados_qtd();\n"
            "    AprSetor *reuso = apr_setor_aloca(2048, \"prova14\");\n"
            "    assert(reuso == setor);\n"
            "    assert(apr_setores_reaproveitados_qtd() >"
            " reuso_antes);\n"
            "    apr_setor_soltar(reuso);\n"
            "    printf(\"burocracia-barata ok\\n\");\n"
            "    return 0;\n}\n")
    binario = os.path.join(tmp, "harness14")
    gcc = subprocess.run(["gcc", "-O2", "-pthread", "-ffp-contract=off",
                          "-o", binario,
                          harness, "-lm"], capture_output=True, text=True)
    prova = subprocess.run([binario], capture_output=True, text=True) \
        if gcc.returncode == 0 else None
    ok = compilado.returncode == 0 and gcc.returncode == 0 and \
        prova is not None and prova.returncode == 0 and \
        "burocracia-barata ok" in prova.stdout and \
        "_chave & 511" in codigo_c and \
        "apr_livres_locais" in codigo_c and \
        "APR_GALHOS_POR_BLOCO 16" in codigo_c and \
        "_bloco_copia" in codigo_c
    print(f"{'ok  ' if ok else 'FALHA'} fatia14/burocracia-barata "
          f"(hash, gaveta, pai+diferença)")
    if not ok:
        falhas += 1
        print(compilado.stdout, compilado.stderr, gcc.stderr,
              prova.stdout if prova else "",
              prova.stderr if prova else "")


# ---- fatia 15C: cor, tela e arquivo isolado ----
total += 1
with tempfile.TemporaryDirectory() as tmp:
    import binascii, struct, zlib as _zlib
    fonte = os.path.join(RAIZ, "compila", "arquivo-aleatorio.apr")
    ambiente = dict(os.environ, APRUMO_SEMENTE_ALEATORIO="7")
    saidas = {}
    pngs = {}
    ok = True
    detalhes = []
    for motor in ("interpretador", "arvore", "rapido"):
        pasta = os.path.join(tmp, motor)
        os.makedirs(pasta)
        shutil.copy(fonte, os.path.join(pasta,
                                       "arquivo-aleatorio.apr"))
        if motor == "interpretador":
            r = subprocess.run(
                [sys.executable, APRUMO, "executar",
                 os.path.join(pasta, "arquivo-aleatorio.apr")],
                capture_output=True, text=True, env=ambiente)
        else:
            executavel = os.path.join(tmp, "prog-" + motor)
            compilado = roda("compilar", fonte, "--perfil", motor,
                             "-o", executavel, "--json")
            if compilado.returncode != 0:
                ok = False
                detalhes.append((motor, compilado.stderr))
                continue
            manifesto = json.loads(compilado.stdout)["manifesto"]
            if manifesto != ["Diário", "Aleatório",
                             "LeituraDeArquivos",
                             "EscritaDeArquivos"]:
                ok = False
                detalhes.append((motor, "manifesto", manifesto))
            r = subprocess.run([executavel], capture_output=True,
                               text=True, cwd=pasta, env=ambiente)
        saidas[motor] = (r.returncode, r.stdout)
        caminho_png = os.path.join(pasta, "arte.png")
        if os.path.exists(caminho_png):
            with open(caminho_png, "rb") as f:
                pngs[motor] = f.read()
        # fora do alcance não criou arquivo fora da pasta
        if os.path.exists(os.path.join(tmp, "fora.txt")) or \
                os.path.exists("/tmp/absoluto-aprumo.txt"):
            ok = False
            detalhes.append((motor, "escapou do alcance"))
    ok = ok and len(saidas) == 3 and \
        len(set(saidas.values())) == 1 and \
        saidas["interpretador"][0] == 0 and \
        "ESCAPOU" not in saidas["interpretador"][1]
    # PNG válido nos três: assinatura, CRC de cada pedaço, IHDR
    # 4x3 RGBA 8 bits, IDAT infla com filtro nenhum e pixel certo
    esperado = {}
    for y in range(3):
        for x in range(4):
            esperado[(x, y)] = (200, 100, 50, 255) \
                if y == 1 and x in (1, 2) else (10, 20, 30, 255)
    for motor, dados in pngs.items():
        try:
            assert dados[:8] == b"\x89PNG\r\n\x1a\n"
            pos, idat, ihdr = 8, b"", None
            while pos < len(dados):
                tamanho = struct.unpack(">I", dados[pos:pos + 4])[0]
                tipo = dados[pos + 4:pos + 8]
                corpo = dados[pos + 8:pos + 8 + tamanho]
                crc = struct.unpack(
                    ">I", dados[pos + 8 + tamanho:
                                pos + 12 + tamanho])[0]
                assert crc == binascii.crc32(tipo + corpo) & 0xffffffff
                if tipo == b"IHDR":
                    ihdr = corpo
                elif tipo == b"IDAT":
                    idat += corpo
                pos += 12 + tamanho
            largura, altura = struct.unpack(">II", ihdr[:8])
            assert (largura, altura, ihdr[8], ihdr[9]) == (4, 3, 8, 6)
            bruto = _zlib.decompress(idat)
            for y in range(altura):
                linha = bruto[y * (1 + largura * 4):
                              (y + 1) * (1 + largura * 4)]
                assert linha[0] == 0  # filtro nenhum
                for x in range(largura):
                    pixel = tuple(linha[1 + x * 4:1 + x * 4 + 4])
                    assert pixel == esperado[(x, y)], (motor, x, y)
        except Exception as e:
            ok = False
            detalhes.append((motor, "png", repr(e)))
    ok = ok and len(pngs) == 3
    print(f"{'ok  ' if ok else 'FALHA'} fatia15C/arquivo-aleatorio-png "
          f"(semente igual, restrito, PNG pixel dourado)")
    if not ok:
        falhas += 1
        print(detalhes, saidas)

# ---- fatia 22 (7.15): fonte TTF verdadeira isolada ----
# As Archivo reais são binárias e não viajam no snapshot UTF-8
# do pacote público; sem elas, a prova é pulada nomeada (não
# contada como certa). No projeto, fontes/ existe e ela roda.
_fontes = [os.path.join(RAIZ, "fontes", f"Archivo-{peso}.ttf")
           for peso in (400, 700, 900)]
if not all(os.path.exists(f) for f in _fontes):
    puladas.append("fatia22/fonte-ttf")
    print("pulada fatia22/fonte-ttf (Archivo 400/700/900 "
          "ausentes no pacote UTF-8; roda no projeto)")
else:
    total += 1
    with tempfile.TemporaryDirectory() as tmp:
        import struct as _struct
        def _u16(v): return _struct.pack(">H", v % 65536)
        def _i16(v): return _struct.pack(">h", v)
        def _u32(v): return _struct.pack(">I", v)
        def _glifo_simples(contornos):
            fins, total_pontos = [], 0
            for contorno in contornos:
                total_pontos += len(contorno)
                fins.append(total_pontos - 1)
            xs = [p[0] for c in contornos for p in c]
            ys = [p[1] for c in contornos for p in c]
            cabeca = (_i16(len(contornos)) + _i16(min(xs)) +
                      _i16(min(ys)) + _i16(max(xs)) + _i16(max(ys)))
            corpo = b"".join(_u16(f) for f in fins) + _u16(0)
            bandeiras = bytes(1 if p[2] else 0
                              for c in contornos for p in c)
            deltas_x, anterior = [], 0
            for x in xs:
                deltas_x.append(_i16(x - anterior)); anterior = x
            deltas_y, anterior = [], 0
            for y in ys:
                deltas_y.append(_i16(y - anterior)); anterior = y
            return (cabeca + corpo + bandeiras + b"".join(deltas_x) +
                    b"".join(deltas_y))
        def _glifo_composto(componentes, caixa):
            cabeca = (_i16(-1) + _i16(caixa[0]) + _i16(caixa[1]) +
                      _i16(caixa[2]) + _i16(caixa[3]))
            corpo = b""
            for bandeiras, glifo, arg1, arg2, escala in componentes:
                corpo += (_u16(bandeiras) + _u16(glifo) + _i16(arg1) +
                          _i16(arg2))
                if escala is not None:
                    corpo += _i16(escala)
            return cabeca + corpo
        # glifos: 0 .notdef caixa, 1 A, 2 Á composto (escala 0,5 no
        # acento e métrica emprestada do A), 3 acento, 4 B composto
        # com encaixe por ponto no ápice do A; loca longo
        _glifos = [
            _glifo_simples([[(0, 0, True), (600, 0, True),
                             (600, 700, True), (0, 700, True)]]),
            _glifo_simples([[(0, 0, True), (250, 700, True),
                             (500, 0, True), (380, 0, True),
                             (250, 300, False), (120, 0, True)]]),
            _glifo_composto([(0x0223, 1, 0, 0, None),
                             (0x000B, 3, 190, 760, 8192)],
                            (0, 0, 500, 850)),
            _glifo_simples([[(0, 0, True), (120, 180, True),
                             (240, 0, True)]]),
            _glifo_composto([(0x0023, 1, 0, 0, None),
                             (0x0001, 3, 1, 0, None)],
                            (0, 0, 500, 880)),
        ]
        _glyf, _loca = b"", []
        for _glifo in _glifos:
            _loca.append(len(_glyf))
            _glyf += _glifo
            while len(_glyf) % 4:
                _glyf += b"\0"
        _loca.append(len(_glyf))
        _head = bytearray(54)
        _head[12:16] = _u32(0x5F0F3CF5)
        _head[18:20] = _u16(1000)
        _head[50:52] = _i16(1)
        _hhea = bytearray(36)
        _hhea[4:6] = _i16(878)
        _hhea[6:8] = _i16(-210)
        _hhea[34:36] = _u16(5)
        _maxp = bytearray(32)
        _maxp[0:4] = _u32(0x00010000)
        _maxp[4:6] = _u16(5)
        _hmtx = b"".join(_u16(a) + _i16(0)
                         for a in (650, 560, 999, 240, 560))
        _seg = 3
        _sub = (_u16(4) + _u16(16 + 8 * _seg + 4) + _u16(0) +
                _u16(2 * _seg) + _u16(4) + _u16(1) + _u16(0) +
                _u16(66) + _u16(193) + _u16(0xFFFF) + _u16(0) +
                _u16(65) + _u16(193) + _u16(0xFFFF) +
                _i16(0) + _i16(2 - 193) + _i16(1) +
                _u16(2 * _seg) + _u16(0) + _u16(0) +
                _u16(1) + _u16(4))
        _cmap = _u16(0) + _u16(1) + _u16(3) + _u16(1) + _u32(12) + _sub
        _tabelas = [("head", bytes(_head)), ("hhea", bytes(_hhea)),
                    ("maxp", bytes(_maxp)), ("hmtx", _hmtx),
                    ("cmap", _cmap), ("glyf", _glyf),
                    ("loca", b"".join(_u32(v) for v in _loca))]
        _deslocamento = 12 + 16 * len(_tabelas)
        _diretorio, _corpo = b"", b""
        for _nome, _dados in _tabelas:
            _diretorio += (_nome.encode() + _u32(0) +
                           _u32(_deslocamento) + _u32(len(_dados)))
            _corpo += _dados
            _deslocamento += len(_dados)
            while _deslocamento % 4:
                _corpo += b"\0"
                _deslocamento += 1
        _sintetica = (_u32(0x00010000) + _u16(len(_tabelas)) +
                      _u16(0) + _u16(0) + _u16(0) + _diretorio + _corpo)
        fonte = os.path.join(RAIZ, "compila", "fonte-ttf.apr")
        saidas = {}
        ok = True
        detalhes = []
        for motor in ("interpretador", "arvore", "rapido"):
            pasta = os.path.join(tmp, motor)
            os.makedirs(os.path.join(pasta, "fontes"))
            shutil.copy(fonte, os.path.join(pasta, "fonte-ttf.apr"))
            for peso in (400, 700, 900):
                shutil.copy(
                    os.path.join(RAIZ, "fontes",
                                 f"Archivo-{peso}.ttf"),
                    os.path.join(pasta, "fontes",
                                 f"Archivo-{peso}.ttf"))
            with open(os.path.join(pasta, "fonte-composta.ttf"),
                      "wb") as f:
                f.write(_sintetica)
            if motor == "interpretador":
                r = subprocess.run(
                    [sys.executable, APRUMO, "executar",
                     os.path.join(pasta, "fonte-ttf.apr")],
                    capture_output=True, text=True)
            else:
                executavel = os.path.join(tmp, "fonte-" + motor)
                compilado = roda("compilar", fonte, "--perfil", motor,
                                 "-o", executavel)
                if compilado.returncode != 0:
                    ok = False
                    detalhes.append((motor, compilado.stderr))
                    continue
                r = subprocess.run([executavel], capture_output=True,
                                   text=True, cwd=pasta)
            saidas[motor] = (r.returncode, r.stdout)
        ok = ok and len(saidas) == 3 and \
            len(set(saidas.values())) == 1 and \
            saidas["interpretador"][0] == 0 and \
            "168.0" in saidas["interpretador"][1] and \
            "dados inválidos: assinatura desconhecida" in \
            saidas["interpretador"][1] and \
            "formato não aceito: contorno CFF (OTTO)" in \
            saidas["interpretador"][1]
        print(f"{'ok  ' if ok else 'FALHA'} fatia22/fonte-ttf "
              f"(Archivo real 400/700/900 + composta sintética, "
              f"mesmo pixel nos motores e perfis)")
        if not ok:
            falhas += 1
            print(detalhes, saidas)

print(f"conformidade: {total - falhas}/{total} certos" +
      ("" if falhas == 0 else f", {falhas} falha(s)") +
      (f", {len(puladas)} pulada(s): {', '.join(puladas)}"
       if puladas else ""))
sys.exit(1 if falhas else 0)
