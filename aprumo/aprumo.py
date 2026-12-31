#!/usr/bin/env python3
"""Aprumo v0.1 — fatias 1 a 4: verificador, interpretador, ferramentas
e gerador nativo.

Implementa o contrato de ESPECIFICACAO-v0.1.md nos cortes de
PLANO-FATIA-1.md a PLANO-FATIA-4.md: léxico,
sintaxe, tipos, capacidades, interpretação, biblioteca padrão núcleo
completa (seção 7), diagnósticos em português e JSON, formatador
canônico com avisos APR901/APR902, pacote de contexto para IA, api
pública de módulo, os comandos da seção 9 e o gerador Aprumo -> C
de gerador_c.py (fatia 4, motor próprio compilado com gcc -O2).
"""
import sys, os, json, math, re, hashlib, unicodedata, sqlite3, zlib
import ctypes, ctypes.util
import urllib.request, urllib.error
from urllib.parse import urlparse
from decimal import Decimal, getcontext, InvalidOperation
from datetime import datetime, timezone, timedelta
from difflib import get_close_matches

getcontext().prec = 38
INT_MIN, INT_MAX = -(2**63), 2**63 - 1

PALAVRAS = {"módulo","importe","tipo","registro","variantes","distinto",
 "função","público","seja","variável","retorne","se","senão","caso","tente",
 "teste","verifique","verdadeiro","falso","e","ou","não","com","resultado",
 # fatia 15B: repetição — para/cada/em formam o comando, pare e
 # continue só valem dentro dele (APR509 fora)
 "para","cada","em","pare","continue"}
ALIASES = {"modulo":"módulo","funcao":"função","publico":"público",
 "variavel":"variável","senao":"senão","nao":"não"}
RESERVADAS_FUTURO = {"escopo","dispare","aguarde"}
TIPOS_NUCLEO = {"Lógico","Inteiro","Decimal","Flutuante","Texto","Octetos",
 "Data","Duração","Unidade","Lista","Mapa","Conjunto","Opcional","Resultado",
 "Intervalo","Grade",
 # fatia 15C: cor, tela e arquivo
 "Cor","Gradiente","Parada","Ponto","Vetor","Transformação","Imagem","Ruído",
 # fatia 16: potência e realismo
 "Mistura","Luz","Material","MontadorDeImagem",
 # fatia 17: a intérprete
 "BibliotecaEstrangeira","FunçãoEstrangeira","ValorEstrangeiro",
 # fatia 18: construtor nosso (cena como dado)
 "Ponto3","Vetor3","Textura","Superfície","Forma","Luz3",
 "Câmera","Cena",
 # fatia 20: vídeo nosso
 "Vídeo"}
# fatia 15C: campos legíveis dos tipos de valor do núcleo (só
# leitura; construir é pelo construtor nomeado do tipo)
CAMPOS_NUCLEO = {
 "Cor": {"vermelho": "Inteiro", "verde": "Inteiro",
         "azul": "Inteiro", "alfa": "Inteiro"},
 "Ponto": {"x": "Flutuante", "y": "Flutuante"},
 "Vetor": {"x": "Flutuante", "y": "Flutuante"},
 "Parada": {"posição": "Flutuante", "cor": "Cor"},
 "Luz": {"direção": "Vetor", "cor": "Cor", "intensidade": "Flutuante"},
 "Material": {"cor_base": "Cor", "rugosidade": "Flutuante",
              "metalicidade": "Flutuante", "relevo": "Flutuante",
              "iridescência": "Flutuante",
              "transmissão": "Flutuante",
              "subsuperfície": "Flutuante",
              "anisotropia": "Flutuante"},
 "Ponto3": {"x": "Flutuante", "y": "Flutuante", "z": "Flutuante"},
 "Vetor3": {"x": "Flutuante", "y": "Flutuante", "z": "Flutuante"},
}
CAPACIDADES = {"LeituraDeArquivos","EscritaDeArquivos","Rede","Relógio",
 "Aleatório","Ambiente","Diário","Argumentos","Estrangeiras"}
ERROS_NUCLEO = {
 "ErroDeTexto": {"NãoÉUtf8": [], "ForaDoIntervalo": ["Inteiro"]},
 "ErroDeConta": {"Estouro": [], "DivisãoPorZero": [], "NãoÉInteiro": [],
                 "IntervaloVazio": [], "NãoÉDecimal": []},
 "ErroDeAnálise": {"FormatoInválido": ["Texto"], "ForaDoIntervalo": ["Texto"]},
 "ErroDeArquivo": {n: ["Texto"] for n in
   ["NãoEncontrado","SemPermissão","ForaDoAlcance","NãoÉTexto","FalhaDoSistema"]},
 "ErroDeRede": {"EndereçoInválido": ["Texto"], "ForaDoAlcance": ["Texto"],
   "SemResposta": ["Texto"], "Resposta": ["Inteiro","Texto"]},
 "ErroDeArgumento": {"ForaDoVocabulário": ["Texto","Texto"],
                     "Ambíguo": ["Texto","Texto"]},
 # fatia 15C: descomprimir dado inválido é erro nomeado, não texto
 "ErroDeCompressão": {"DadosInválidos": []},
 # fatia 17: erro estrangeiro traduzido, nunca exceção atravessando
 "ErroEstrangeiro": {n: ["Texto"] for n in
   ["BibliotecaNãoEncontrada","SímboloNãoEncontrado",
    "AssinaturaInválida","ArgumentoInválido","BilheteVencido",
    "ForaDoAlcance","FalhaEstrangeira"]},
}
# método -> capacidade dona (para o APR402 nomear o que falta)
METODOS_CAPACIDADE = {}
for _cap, _ms in {
 "LeituraDeArquivos": ["ler_texto","ler_octetos","existe","listar"],
 "EscritaDeArquivos": ["escrever_texto","escrever_octetos","apagar",
                       "criar_pasta","mudar_nome"],
 "Rede": ["buscar_texto","enviar_texto"],
 "Relógio": ["agora","hoje"],
 "Aleatório": ["inteiro_entre","escolher","embaralhar","flutuante"],
 "Ambiente": ["obter"],
 "Diário": ["registrar","avisar"],
 "Argumentos": ["lista","restritos_ao_vocabulario"],
 "Estrangeiras": ["abrir","restritas_a"],
}.items():
    for _m in _ms: METODOS_CAPACIDADE[_m] = _cap

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")

class Diagnostico(Exception):
    def __init__(self, codigo, mensagem, linha=1, coluna=1, trecho="",
                 esperado="", encontrado="", correcao=None, arquivo="",
                 gravidade="erro"):
        super().__init__(mensagem)
        self.codigo, self.mensagem = codigo, mensagem
        self.linha, self.coluna, self.trecho = linha, coluna, trecho
        self.esperado, self.encontrado = esperado, encontrado
        self.correcao, self.arquivo = correcao, arquivo
        self.gravidade = gravidade
    def humano(self, fonte=""):
        linhas = [f"{self.gravidade} {self.codigo} em {self.arquivo}, "
                  f"linha {self.linha}, "
                  f"coluna {self.coluna}"]
        if fonte:
            ls = fonte.split("\n")
            if 1 <= self.linha <= len(ls):
                linhas.append("  " + ls[self.linha-1])
                linhas.append("  " + " "*(self.coluna-1) +
                              "^"*max(1, len(self.trecho)))
        linhas.append("  " + self.mensagem)
        if self.esperado: linhas.append("  esperado: " + self.esperado)
        if self.encontrado: linhas.append("  encontrado: " + self.encontrado)
        if self.correcao: linhas.append("  correção: " + self.correcao)
        return "\n".join(linhas)
    def json(self):
        return {"código": self.codigo, "gravidade": self.gravidade,
                "arquivo": self.arquivo, "linha": self.linha,
                "coluna": self.coluna, "trecho": self.trecho,
                "mensagem": self.mensagem, "esperado": self.esperado,
                "encontrado": self.encontrado, "correção": self.correcao}

class ContaErro(Exception):
    def __init__(self, variante, detalhe):
        self.variante, self.detalhe = variante, detalhe
class Retorno(Exception):
    def __init__(self, valor): self.valor = valor
class Propaga(Exception):
    def __init__(self, valor): self.valor = valor  # Erro(..) ou Nenhum
class FalhaTeste(Exception):
    def __init__(self, linha, expressao):
        self.linha, self.expressao = linha, expressao
class Pare(Exception):
    """pare dentro de para cada (fatia 15B): sai do laço mais interno."""
class Continue(Exception):
    """continue dentro de para cada: pula para a próxima volta."""

# ---------------- léxico ----------------
class Tok:
    __slots__ = ("tipo","valor","linha","coluna","trecho","escala","percentual")
    def __init__(self, tipo, valor, linha, coluna, trecho, escala=None,
                 percentual=False):
        self.tipo, self.valor, self.linha = tipo, valor, linha
        self.coluna, self.trecho = coluna, trecho
        # número com escala: (mantissa Decimal, palavra canônica,
        # expoente, valor Decimal exato) ou None
        self.escala = escala
        self.percentual = percentual
    def __repr__(self): return f"Tok({self.tipo},{self.valor!r})"

# número com escala em português (31/12/2026): mantissa + palavra de
# magnitude, sem fileira de zeros nem notação científica
ESCALAS = {
    "mil": (3, "mil", "mil"),
    "milhão": (6, "milhão", "milhões"),
    "milhões": (6, "milhão", "milhões"),
    "bilhão": (9, "bilhão", "bilhões"),
    "bilhões": (9, "bilhão", "bilhões"),
    "trilhão": (12, "trilhão", "trilhões"),
    "trilhões": (12, "trilhão", "trilhões"),
}
# entrada sem acento é aceita e o formatador corrige, como nas
# palavras-chave
ESCALAS_SEM_ACENTO = {"milhao": "milhão", "milhoes": "milhões",
                      "bilhao": "bilhão", "bilhoes": "bilhões",
                      "trilhao": "trilhão", "trilhoes": "trilhões"}

def _erro_numero(texto, linha, coluna, correcao):
    raise Diagnostico("APR005", f"literal numérico mal formado: '{texto}'",
        linha, coluna, texto,
        esperado="Decimal com sublinhado no lugar da vírgula (19_90) e "
                 "ponto só separando milhar em grupos de três (1.000_00)",
        encontrado=texto, correcao=correcao)

def lexar(fonte, arquivo, comentarios=None):
    if fonte.startswith("\ufeff"):
        raise Diagnostico("APR001", "arquivo com marca de ordem de bytes (BOM)",
                          1, 1, "", arquivo=arquivo)
    toks, i, linha, col = [], 0, 1, 1
    n = len(fonte)
    def avanca(k=1):
        nonlocal i, linha, col
        for _ in range(k):
            if i < n and fonte[i] == "\n": linha, col = linha+1, 1
            else: col += 1
            i += 1
    while i < n:
        c = fonte[i]
        if c in " \t\r": avanca(); continue
        if fonte.startswith("//", i):
            ini_c, col_c = i, col
            while i < n and fonte[i] != "\n": avanca()
            if comentarios is not None:
                # (linha, coluna, texto, tem código antes na linha)
                comentarios.append((linha, col_c, fonte[ini_c:i].rstrip(),
                                    any(tk.linha == linha and tk.tipo != "NL"
                                        for tk in toks)))
            continue
        if c == "\n":
            toks.append(Tok("NL", "\n", linha, col, "")); avanca(); continue
        if c == ";":
            raise Diagnostico("APR101", "ponto e vírgula não existe na Aprumo; "
                "quebra de linha separa comandos", linha, col, ";",
                correcao="remover o ';'", arquivo=arquivo)
        if c == '"':
            l0, c0, ini = linha, col, i; avanca(); out = []
            while i < n and fonte[i] != '"':
                ch = fonte[i]
                if ch == "\n" or (ord(ch) < 32 and ch != "\t"):
                    raise Diagnostico("APR002", "caractere de controle cru em "
                        "literal Texto; use escape", linha, col, ch,
                        arquivo=arquivo)
                if ch == "\\":
                    avanca(); e = fonte[i] if i < n else ""
                    mapa = {'"':'"', "\\":"\\", "n":"\n", "t":"\t", "r":"\r"}
                    if e in mapa: out.append(mapa[e]); avanca()
                    elif e == "u":
                        avanca()
                        if i >= n or fonte[i] != "{":
                            raise Diagnostico("APR104", "escape \\u exige {código}",
                                              linha, col, "\\u", arquivo=arquivo)
                        avanca(); ini_u = i
                        while i < n and fonte[i] != "}": avanca()
                        out.append(chr(int(fonte[ini_u:i], 16))); avanca()
                    else:
                        raise Diagnostico("APR104", f"escape desconhecido '\\{e}'",
                                          linha, col, "\\"+e, arquivo=arquivo)
                else:
                    out.append(ch); avanca()
            if i >= n:
                raise Diagnostico("APR104", "texto sem aspas de fechamento",
                                  l0, c0, '"', arquivo=arquivo)
            avanca()
            toks.append(Tok("TEXTO", "".join(out), l0, c0, fonte[ini:i]))
            continue
        if c.isdigit():
            l0, c0, ini = linha, col, i
            while i < n and (fonte[i].isdigit() or fonte[i] in "._"):
                # ponto seguido de letra é acesso a campo, não número
                if fonte[i] == "." and i+1 < n and (fonte[i+1].isalpha() or fonte[i+1] == "_"):
                    break
                avanca()
            texto = fonte[ini:i]
            # expoente / sufixo f (Flutuante): sem escala, é a
            # notação científica que a escala em português substitui
            if i < n and fonte[i] in "eE" and "_" not in texto:
                j = i+1
                if j < n and fonte[j] in "+-": j += 1
                if j < n and fonte[j].isdigit():
                    while i < j: avanca()
                    while i < n and fonte[i].isdigit(): avanca()
                    texto = fonte[ini:i]
                    toks.append(Tok("FLUTUANTE", float(texto), l0, c0, texto))
                    continue
            if i < n and fonte[i] == "f" and "_" not in texto:
                avanca(); texto = fonte[ini:i]
                toks.append(Tok("FLUTUANTE", float(texto[:-1]), l0, c0, texto))
                continue
            # mantissa: Inteiro (milhar com ponto) ou Decimal (_)
            if "_" in texto:
                if texto.count("_") != 1:
                    _erro_numero(texto, l0, c0, None)
                inteiro, fracao = texto.split("_")
                if not fracao.isdigit() or not inteiro:
                    _erro_numero(texto, l0, c0, None)
                grupos = inteiro.split(".")
                if len(grupos) > 1 and (not (1 <= len(grupos[0]) <= 3) or
                        any(len(g) != 3 or not g.isdigit() for g in grupos[1:])):
                    _erro_numero(texto, l0, c0,
                                 inteiro.replace(".", "") + "_" + fracao)
                mantissa = Decimal(inteiro.replace(".", "") + "." + fracao)
            elif "." in texto:
                grupos = texto.split(".")
                if all(g.isdigit() for g in grupos) and len(grupos) > 1 and \
                   1 <= len(grupos[0]) <= 3 and \
                   all(len(g) == 3 for g in grupos[1:]):
                    mantissa = Decimal(texto.replace(".", ""))
                elif len(grupos) == 2 and all(g.isdigit() for g in grupos):
                    _erro_numero(texto, l0, c0, texto.replace(".", "_"))
                else:
                    _erro_numero(texto, l0, c0, None)
            else:
                mantissa = Decimal(texto)
            # escala opcional: espaço + palavra de magnitude na
            # mesma linha (64 milhões, 1_5 bilhões, 213 milhões)
            j = i
            while j < n and fonte[j] in " \t":
                j += 1
            palavra = None
            if j > i and j < n and fonte[j].isalpha():
                k = j
                while k < n and (fonte[k].isalnum() or fonte[k] == "_"):
                    k += 1
                candidata = fonte[j:k]
                canonica = ESCALAS_SEM_ACENTO.get(candidata, candidata)
                if canonica in ESCALAS:
                    palavra = canonica
                    coluna_palavra = col + (j - i)
                    while i < k:
                        avanca()
            # percentual (fatia 7): 10% é Decimal exato 10/100,
            # regra dividido-por-100; % colado e sem dígito depois
            # (10%2 continua resto escrito sem espaço? não: resto
            # canônico tem espaço, percentual é colado)
            percentual = i < n and fonte[i] == "%" and \
                not (i + 1 < n and fonte[i + 1].isdigit())
            if palavra is None:
                if percentual:
                    avanca()
                    valor = mantissa.scaleb(-2)
                    digitos = "".join(str(d) for d in
                                      mantissa.as_tuple().digits)
                    if len(digitos.strip("0")) > 38:
                        raise Diagnostico("APR004", "literal percentual "
                            "além de 38 dígitos significativos",
                            l0, c0, fonte[ini:i], arquivo=arquivo)
                    toks.append(Tok("DECIMAL", valor, l0, c0,
                                    fonte[ini:i], None, True))
                    continue
                if "_" in texto:
                    digitos = texto.replace(".", "").replace("_", "")
                    if len(digitos.lstrip("0")) > 38:
                        raise Diagnostico("APR004", "literal Decimal além "
                            "de 38 dígitos significativos", l0, c0, texto,
                            arquivo=arquivo)
                    toks.append(Tok("DECIMAL", mantissa, l0, c0, texto))
                else:
                    valor = int(mantissa)
                    if valor > INT_MAX:
                        raise Diagnostico("APR003", "literal Inteiro fora "
                            "do intervalo de 64 bits", l0, c0, texto,
                            arquivo=arquivo)
                    toks.append(Tok("INTEIRO", valor, l0, c0, texto))
                continue
            expoente, singular, plural = ESCALAS[palavra]
            # concordância: singular com 1 (e fração abaixo de 1),
            # plural acima de 1 e com zero; mil é invariável
            esperado_palavra = singular if 0 < abs(mantissa) <= 1 else plural
            if palavra != esperado_palavra:
                raise Diagnostico("APR006",
                    f"concordância da escala: {texto} pede "
                    f"'{esperado_palavra}', não '{palavra}'",
                    l0, coluna_palavra, fonte[ini:i],
                    esperado=esperado_palavra, encontrado=palavra,
                    correcao=f"{texto} {esperado_palavra}", arquivo=arquivo)
            digitos = "".join(str(d) for d in mantissa.as_tuple().digits)
            significativos = digitos.strip("0")
            if len(significativos) > 38:
                raise Diagnostico("APR004", "número com escala além de "
                    "38 dígitos significativos", l0, c0, fonte[ini:i],
                    arquivo=arquivo)
            valor_decimal = mantissa.scaleb(expoente)
            escala = (mantissa, palavra, expoente, valor_decimal)
            if i < n and fonte[i] == "%" and \
                    not (i + 1 < n and fonte[i + 1].isdigit()):
                avanca()
                toks.append(Tok("DECIMAL", valor_decimal.scaleb(-2),
                                l0, c0, fonte[ini:i], escala, True))
                continue
            # representação que cabe: Inteiro se o valor é inteiro
            # de 64 bits; senão Decimal (128 bits no nativo)
            if valor_decimal == valor_decimal.to_integral_value() and \
                    INT_MIN <= valor_decimal <= INT_MAX:
                toks.append(Tok("INTEIRO", int(valor_decimal), l0, c0,
                                fonte[ini:i], escala))
            else:
                toks.append(Tok("DECIMAL", valor_decimal, l0, c0,
                                fonte[ini:i], escala))
            continue
        if c.isalpha() or c == "_":
            l0, c0, ini = linha, col, i
            while i < n and (fonte[i].isalnum() or fonte[i] == "_"): avanca()
            palavra = fonte[ini:i]
            canonica = ALIASES.get(palavra, palavra)
            if canonica in PALAVRAS:
                toks.append(Tok("PALAVRA", canonica, l0, c0, palavra))
            else:
                toks.append(Tok("NOME", palavra, l0, c0, palavra))
            continue
        dois = fonte[i:i+2]
        if dois in ("->", "=>", "==", "!=", "<=", ">="):
            toks.append(Tok("SIMB", dois, linha, col, dois)); avanca(2); continue
        if c in "(){}[],:=<>+-*/%.":
            toks.append(Tok("SIMB", c, linha, col, c)); avanca(); continue
        raise Diagnostico("APR101", f"símbolo que a linguagem não tem: '{c}'",
                          linha, col, c, arquivo=arquivo)
    toks.append(Tok("FIM", "", linha, col, ""))
    return toks

# ---------------- sintaxe ----------------
# nó = tupla (tipo, linha, coluna, ...)
def _eh(tok, *valores):
    """Token é símbolo/palavra-chave com esse valor — texto
    literal "não" não é o operador não."""
    return tok.tipo in ("SIMB", "PALAVRA") and tok.valor in valores

class Analisador:
    def __init__(self, toks, arquivo):
        self.toks, self.i, self.arquivo = toks, 0, arquivo
    def atual(self): return self.toks[self.i]
    def espiar(self, k=1):
        j = min(self.i+k, len(self.toks)-1); return self.toks[j]
    def come(self, tipo=None, valor=None):
        t = self.atual()
        if tipo and t.tipo != tipo or valor is not None and t.valor != valor:
            self.erro(t, valor or tipo)
        self.i += 1; return t
    def aceita(self, valor):
        t = self.atual()
        if t.valor == valor and t.tipo in ("SIMB", "PALAVRA"):
            self.i += 1; return t
        return None
    def pula_nl(self):
        while self.atual().tipo == "NL": self.i += 1
    def erro(self, tok, esperado):
        raise Diagnostico("APR104",
            f"construção fora da gramática: esperado {esperado}",
            tok.linha, tok.coluna, tok.trecho or str(tok.valor),
            esperado=str(esperado),
            encontrado=tok.trecho or tok.tipo, arquivo=self.arquivo)

    def arquivo_ast(self):
        self.pula_nl(); modulo = None
        if self.aceita("módulo"):
            modulo = self.nome().valor; self.pula_nl()
        itens = []
        while self.atual().tipo != "FIM":
            itens.append(self.item()); self.pula_nl()
        return ("arquivo", modulo, itens)
    def nome(self):
        t = self.atual()
        if t.tipo == "PALAVRA":
            raise Diagnostico("APR102", f"palavra-chave '{t.valor}' usada como "
                "identificador", t.linha, t.coluna, t.trecho, arquivo=self.arquivo)
        if t.tipo != "NOME": self.erro(t, "nome")
        self.i += 1; return t
    def item(self):
        publico = bool(self.aceita("público"))
        t = self.atual()
        if _eh(t, "importe") and not publico:
            self.come("PALAVRA", "importe")
            caminho = self.come("TEXTO").valor
            self.pula_nl(); self.come("SIMB", "{"); self.pula_nl()
            nomes = [self.nome().valor]
            while self.aceita(","):
                self.pula_nl(); nomes.append(self.nome().valor)
            self.pula_nl(); self.come("SIMB", "}")
            return ("importe", t.linha, t.coluna, caminho, nomes)
        if _eh(t, "tipo"):
            self.come("PALAVRA", "tipo"); nome = self.nome()
            self.pula_nl(); self.come("SIMB", "="); self.pula_nl()
            corpo = self.corpo_tipo()
            return ("tipo", t.linha, t.coluna, publico, nome.valor, corpo)
        if _eh(t, "seja"):
            self.come("PALAVRA", "seja"); nome = self.nome()
            anot = None
            if self.aceita(":"): anot = self.tipo_ref()
            self.pula_nl(); self.come("SIMB", "="); self.pula_nl()
            return ("constante", t.linha, t.coluna, publico, nome.valor,
                    anot, self.expressao())
        if _eh(t, "função"):
            return self.funcao(publico)
        if _eh(t, "teste") and not publico:
            self.come("PALAVRA", "teste")
            titulo = self.come("TEXTO").valor
            return ("teste", t.linha, t.coluna, titulo, self.bloco())
        self.erro(t, "item de módulo (importe, tipo, seja, função ou teste)")
    def corpo_tipo(self):
        t = self.atual()
        if self.aceita("registro"):
            self.pula_nl(); self.come("SIMB", "{"); self.pula_nl()
            campos = []
            while not self.aceita("}"):
                nome = self.nome(); self.come("SIMB", ":")
                campos.append((nome.valor, self.tipo_ref()))
                self.pula_nl()
                if self.aceita(","): self.pula_nl()
            return ("registro", campos)
        if self.aceita("variantes"):
            self.pula_nl(); self.come("SIMB", "{"); self.pula_nl()
            variantes = []
            while not self.aceita("}"):
                nome = self.nome(); conteudo = []
                if self.aceita("("):
                    self.pula_nl(); conteudo.append(self.tipo_ref())
                    while self.aceita(","):
                        self.pula_nl(); conteudo.append(self.tipo_ref())
                    self.pula_nl(); self.come("SIMB", ")")
                variantes.append((nome.valor, conteudo))
                self.pula_nl()
                if self.aceita(","): self.pula_nl()
            return ("variantes", variantes)
        if self.aceita("distinto"):
            return ("distinto", self.tipo_ref())
        raise Diagnostico("APR304", "tipo sem registro, variantes ou distinto",
            t.linha, t.coluna, t.trecho,
            esperado="registro, variantes ou distinto",
            encontrado=t.trecho, arquivo=self.arquivo)
    def parametros(self):
        self.come("SIMB", "("); self.pula_nl(); params = []
        if not self.aceita(")"):
            while True:
                nome = self.nome(); self.come("SIMB", ":")
                params.append((nome.valor, self.tipo_ref(), nome.linha, nome.coluna))
                self.pula_nl()
                if self.aceita(","): self.pula_nl(); continue
                self.pula_nl(); self.come("SIMB", ")"); break
        return params
    def funcao(self, publico):
        t = self.come("PALAVRA", "função"); nome = self.nome()
        params = self.parametros(); self.pula_nl()
        self.come("SIMB", "->"); retorno = self.tipo_ref()
        return ("funcao", t.linha, t.coluna, publico, nome.valor, params,
                retorno, self.bloco())
    def tipo_ref(self):
        self.pula_nl(); t = self.atual()
        if self.aceita("("):
            self.pula_nl(); params = []
            if not self.aceita(")"):
                params.append(self.tipo_ref())
                while self.aceita(","):
                    self.pula_nl(); params.append(self.tipo_ref())
                self.pula_nl(); self.come("SIMB", ")")
            self.pula_nl(); self.come("SIMB", "->")
            return ("funcao_tipo", tuple(params), self.tipo_ref())
        nome = self.nome(); args = []
        if self.aceita("<"):
            self.pula_nl(); args.append(self.tipo_ref())
            while self.aceita(","):
                self.pula_nl(); args.append(self.tipo_ref())
            self.pula_nl(); self.come("SIMB", ">")
        return ("tipo_ref", nome.valor, tuple(args), nome.linha, nome.coluna)
    def bloco(self):
        self.pula_nl(); t = self.come("SIMB", "{")
        comandos = []; self.pula_nl()
        while not _eh(self.atual(), "}"):
            comandos.append(self.comando())
            if self.atual().tipo == "NL": self.pula_nl()
            elif not _eh(self.atual(), "}"):
                self.erro(self.atual(), "quebra de linha ou '}'")
        self.come("SIMB", "}")
        return ("bloco", t.linha, t.coluna, comandos)
    def comando(self):
        t = self.atual()
        if _eh(t, *("seja", "variável")):
            self.come("PALAVRA", t.valor); nome = self.nome()
            anot = None
            if self.aceita(":"): anot = self.tipo_ref()
            self.pula_nl(); self.come("SIMB", "="); self.pula_nl()
            return (t.valor, t.linha, t.coluna, nome.valor, anot,
                    self.expressao())
        if _eh(t, "retorne"):
            self.come("PALAVRA", "retorne"); self.pula_nl()
            return ("retorne", t.linha, t.coluna, self.expressao())
        if _eh(t, "verifique"):
            self.come("PALAVRA", "verifique"); self.pula_nl()
            return ("verifique", t.linha, t.coluna, self.expressao())
        if _eh(t, "para"):
            # fatia 15B, forma canônica única:
            #   para cada nome em expressão bloco
            #   para cada nome, índice em expressão bloco
            self.come("PALAVRA", "para")
            if not self.aceita("cada"):
                self.erro(self.atual(), "'cada' depois de 'para' "
                          "(repetição é 'para cada nome em coleção')")
            nome = self.nome()
            indice = None
            if self.aceita(","):
                indice = self.nome().valor
            if not self.aceita("em"):
                self.erro(self.atual(), "'em' depois do nome do "
                          "'para cada'")
            colecao = self.expressao()
            return ("para_cada", t.linha, t.coluna, nome.valor, indice,
                    colecao, self.bloco())
        if _eh(t, *("pare", "continue")):
            self.come("PALAVRA", t.valor)
            return (t.valor, t.linha, t.coluna)
        if t.tipo == "NOME" and _eh(self.espiar(), "="):
            nome = self.come("NOME"); self.come("SIMB", "="); self.pula_nl()
            return ("atribuicao", nome.linha, nome.coluna, nome.valor,
                    self.expressao())
        expr = self.expressao()
        return ("expr_cmd", expr[1], expr[2], expr)
    def expressao(self): return self.expr_ou()
    def expr_ou(self):
        e = self.expr_e()
        while _eh(self.atual(), "ou"):
            t = self.come("PALAVRA", "ou"); self.pula_nl()
            e = ("ou", t.linha, t.coluna, e, self.expr_e())
        return e
    def expr_e(self):
        e = self.comparacao()
        while _eh(self.atual(), "e"):
            t = self.come("PALAVRA", "e"); self.pula_nl()
            e = ("e", t.linha, t.coluna, e, self.comparacao())
        return e
    def comparacao(self):
        e = self.soma(); t = self.atual()
        if _eh(t, *("==", "!=", "<", "<=", ">", ">=")):
            self.i += 1; self.pula_nl()
            d = self.soma()
            if _eh(self.atual(), *("==", "!=", "<", "<=", ">", ">=")):
                u = self.atual()
                raise Diagnostico("APR103", "comparação encadeada não existe; "
                    "use 'e' entre comparações", u.linha, u.coluna, u.trecho,
                    arquivo=self.arquivo)
            return ("comparacao", t.linha, t.coluna, t.valor, e, d)
        return e
    def soma(self):
        e = self.produto()
        while _eh(self.atual(), *("+", "-")):
            t = self.atual(); self.i += 1; self.pula_nl()
            e = ("binaria", t.linha, t.coluna, t.valor, e, self.produto())
        return e
    def produto(self):
        e = self.unario()
        while _eh(self.atual(), *("*", "/", "%")):
            t = self.atual(); self.i += 1; self.pula_nl()
            e = ("binaria", t.linha, t.coluna, t.valor, e, self.unario())
        return e
    def unario(self):
        t = self.atual()
        if _eh(t, *("não", "-")):
            self.i += 1; self.pula_nl()
            return ("unaria", t.linha, t.coluna, t.valor, self.unario())
        return self.posfixo()
    def argumentos(self):
        self.come("SIMB", "("); self.pula_nl(); args = []
        if not self.aceita(")"):
            while True:
                args.append(self.expressao()); self.pula_nl()
                if self.aceita(","): self.pula_nl(); continue
                self.pula_nl(); self.come("SIMB", ")"); break
        return args
    def posfixo(self):
        e = self.primario()
        while True:
            if _eh(self.atual(), "."):
                t = self.come("SIMB", ".")
                if _eh(self.atual(), "falso", "e"):
                    nome = self.come("PALAVRA", self.atual().valor)
                else:
                    nome = self.nome()
                if _eh(self.atual(), "("):
                    e = ("metodo", nome.linha, nome.coluna, e, nome.valor,
                         self.argumentos())
                else:
                    e = ("campo", nome.linha, nome.coluna, e, nome.valor)
            elif _eh(self.atual(), "com"):
                t = self.come("PALAVRA", "com"); self.pula_nl()
                self.come("SIMB", "{"); self.pula_nl(); trocas = []
                while True:
                    nome = self.nome(); self.come("SIMB", ":")
                    trocas.append((nome.valor, self.expressao()))
                    self.pula_nl()
                    if self.aceita(","): self.pula_nl(); continue
                    break
                self.pula_nl(); self.come("SIMB", "}")
                e = ("com", t.linha, t.coluna, e, trocas)
            else:
                return e
    def primario(self):
        t = self.atual()
        if t.tipo in ("TEXTO", "INTEIRO", "DECIMAL", "FLUTUANTE"):
            self.i += 1
            tipo = {"TEXTO":"Texto","INTEIRO":"Inteiro","DECIMAL":"Decimal",
                    "FLUTUANTE":"Flutuante"}[t.tipo]
            if t.percentual:
                return ("literal", t.linha, t.coluna, tipo, t.valor,
                        "percentual")
            if t.escala is not None:
                return ("literal", t.linha, t.coluna, tipo, t.valor,
                        t.escala)
            return ("literal", t.linha, t.coluna, tipo, t.valor)
        if _eh(t, *("verdadeiro", "falso")):
            self.i += 1
            return ("literal", t.linha, t.coluna, "Lógico", _eh(t, "verdadeiro"))
        if _eh(t, "se"):
            self.come("PALAVRA", "se"); cond = self.expressao()
            entao = self.bloco(); self.pula_nl()
            senao_tok = self.atual()
            if not self.aceita("senão"):
                self.erro(senao_tok, "'senão' (ramo obrigatório do se)")
            return ("se", t.linha, t.coluna, cond, entao, self.bloco())
        if _eh(t, "caso"):
            self.come("PALAVRA", "caso"); valor = self.expressao()
            self.pula_nl(); self.come("SIMB", "{"); self.pula_nl()
            bracos = []
            while not _eh(self.atual(), "}"):
                padrao = self.padrao(); self.pula_nl()
                self.come("SIMB", "=>"); self.pula_nl()
                if _eh(self.atual(), "{"):
                    corpo = self.bloco()
                else:
                    e = self.expressao()
                    corpo = ("bloco", e[1], e[2], [("expr_cmd", e[1], e[2], e)])
                bracos.append((padrao, corpo)); self.pula_nl()
            self.come("SIMB", "}")
            return ("caso", t.linha, t.coluna, valor, bracos)
        if _eh(t, "tente"):
            self.come("PALAVRA", "tente")
            return ("tente", t.linha, t.coluna, self.unario())
        if _eh(t, "resultado"):
            self.come("PALAVRA", "resultado"); self.pula_nl()
            self.come("SIMB", "("); self.pula_nl()
            e = self.expressao(); self.pula_nl(); self.come("SIMB", ")")
            return ("resultado", t.linha, t.coluna, e)
        if _eh(t, "função"):
            self.come("PALAVRA", "função")
            params = self.parametros(); self.pula_nl()
            self.come("SIMB", "->"); retorno = self.tipo_ref()
            return ("anonima", t.linha, t.coluna, params, retorno, self.bloco())
        if _eh(t, "["):
            self.come("SIMB", "["); self.pula_nl()
            if self.aceita("]"):
                return ("lista", t.linha, t.coluna, [])
            primeiro = self.expressao(); self.pula_nl()
            if self.aceita("=>"):
                self.pula_nl(); pares = [(primeiro, self.expressao())]
                self.pula_nl()
                while self.aceita(","):
                    self.pula_nl(); chave = self.expressao(); self.pula_nl()
                    self.come("SIMB", "=>"); self.pula_nl()
                    pares.append((chave, self.expressao())); self.pula_nl()
                self.come("SIMB", "]")
                return ("mapa", t.linha, t.coluna, pares)
            itens = [primeiro]
            while self.aceita(","):
                self.pula_nl(); itens.append(self.expressao()); self.pula_nl()
            self.come("SIMB", "]")
            return ("lista", t.linha, t.coluna, itens)
        if _eh(t, "("):
            self.come("SIMB", "("); self.pula_nl()
            e = self.expressao(); self.pula_nl(); self.come("SIMB", ")")
            return e
        if t.tipo == "NOME":
            nome = self.come("NOME")
            if nome.valor == "unidade":
                return ("literal", nome.linha, nome.coluna, "Unidade", UNIDADE)
            if _eh(self.atual(), "{") and nome.valor[:1].isupper():
                # registro literal: Nome { campo: valor, ... }
                guarda = self.i
                try:
                    self.come("SIMB", "{"); self.pula_nl(); campos = []
                    while True:
                        campo = self.nome(); self.come("SIMB", ":")
                        campos.append((campo.valor, self.expressao()))
                        self.pula_nl()
                        if self.aceita(","): self.pula_nl(); continue
                        break
                    self.pula_nl(); self.come("SIMB", "}")
                    return ("registro_literal", nome.linha, nome.coluna,
                            nome.valor, campos)
                except Diagnostico:
                    self.i = guarda
            if _eh(self.atual(), "("):
                return ("chamada", nome.linha, nome.coluna, nome.valor,
                        self.argumentos())
            return ("nome", nome.linha, nome.coluna, nome.valor)
        if t.tipo == "PALAVRA":
            raise Diagnostico("APR102", f"palavra-chave '{t.valor}' onde se "
                "esperava expressão", t.linha, t.coluna, t.trecho,
                arquivo=self.arquivo)
        self.erro(t, "expressão")
    def padrao(self):
        t = self.atual()
        if t.tipo in ("TEXTO", "INTEIRO", "DECIMAL"):
            self.i += 1
            tipo = {"TEXTO":"Texto","INTEIRO":"Inteiro","DECIMAL":"Decimal"}[t.tipo]
            if t.percentual:
                return ("pad_literal", t.linha, t.coluna, tipo, t.valor,
                        "percentual")
            if t.escala is not None:
                return ("pad_literal", t.linha, t.coluna, tipo, t.valor,
                        t.escala)
            return ("pad_literal", t.linha, t.coluna, tipo, t.valor)
        if _eh(t, *("verdadeiro", "falso")):
            self.i += 1
            return ("pad_literal", t.linha, t.coluna, "Lógico",
                    _eh(t, "verdadeiro"))
        if _eh(t, "-"):
            self.i += 1; p = self.padrao()
            if p[0] == "pad_literal" and p[3] in ("Inteiro", "Decimal"):
                return ("pad_literal", t.linha, t.coluna, p[3], -p[4])
            self.erro(t, "padrão literal numérico")
        if t.tipo == "NOME":
            nome = self.come("NOME")
            if nome.valor == "_":
                return ("pad_curinga", nome.linha, nome.coluna)
            if nome.valor[:1].isupper():
                # qualificado Tipo.Construtor
                if _eh(self.atual(), "."):
                    self.come("SIMB", "."); construtor = self.nome()
                    subs = []
                    if _eh(self.atual(), "("):
                        self.come("SIMB", "("); self.pula_nl()
                        subs.append(self.padrao())
                        while self.aceita(","):
                            self.pula_nl(); subs.append(self.padrao())
                        self.pula_nl(); self.come("SIMB", ")")
                    return ("pad_variante", nome.linha, nome.coluna,
                            nome.valor, construtor.valor, subs)
                subs = []
                if _eh(self.atual(), "("):
                    self.come("SIMB", "("); self.pula_nl()
                    subs.append(self.padrao())
                    while self.aceita(","):
                        self.pula_nl(); subs.append(self.padrao())
                    self.pula_nl(); self.come("SIMB", ")")
                return ("pad_variante", nome.linha, nome.coluna, None,
                        nome.valor, subs)
            return ("pad_nome", nome.linha, nome.coluna, nome.valor)
        self.erro(t, "padrão")

class _Unidade:
    def __repr__(self): return "unidade"
UNIDADE = _Unidade()

# ---------------- tipos ----------------
# tipo = ("Texto",) | ("Lista", T) | ("Mapa", C, V) | ("funcao", (P..), R)
#      | ("usuario", nome) | ("capacidade", nome) | ("var", id)
_contador_var = [0]
def var_tipo():
    _contador_var[0] += 1; return ("var", _contador_var[0])
def T(nome, *args): return (nome,) + args
def nome_tipo(t, subst=None):
    t = resolve(t, subst or {})
    if t[0] == "var": return "?"
    if t[0] == "funcao":
        return "(" + ", ".join(nome_tipo(p, subst) for p in t[1]) + \
               ") -> " + nome_tipo(t[2], subst)
    if t[0] in ("usuario", "capacidade"): return t[1]
    if len(t) == 1: return t[0]
    return t[0] + "<" + ", ".join(nome_tipo(a, subst) for a in t[1:]) + ">"
def resolve(t, subst):
    while t[0] == "var" and t[1] in subst: t = subst[t[1]]
    return t
def unifica(a, b, subst):
    a, b = resolve(a, subst), resolve(b, subst)
    if a == b: return True
    if a[0] == "var": subst[a[1]] = b; return True
    if b[0] == "var": subst[b[1]] = a; return True
    if a[0] != b[0] or len(a) != len(b): return False
    if a[0] == "funcao":
        return len(a[1]) == len(b[1]) and \
            all(unifica(x, y, subst) for x, y in zip(a[1], b[1])) and \
            unifica(a[2], b[2], subst)
    return all(unifica(x, y, subst) for x, y in zip(a[1:], b[1:]))
def contem_capacidade(t, subst):
    t = resolve(t, subst)
    if t[0] == "capacidade": return True
    if t[0] == "funcao":
        return any(contem_capacidade(p, subst) for p in t[1]) or \
               contem_capacidade(t[2], subst)
    return any(contem_capacidade(a, subst) for a in t[1:]
               if isinstance(a, tuple))

class Modulo:
    def __init__(self, caminho):
        self.caminho = caminho
        self.nome = os.path.splitext(os.path.basename(caminho))[0]
        self.fonte = ""; self.ast = None
        self.tipos = {}       # nome -> (corpo, publico)
        self.funcoes = {}     # nome -> nó
        self.constantes = {}  # nome -> nó
        self.testes = []
        self.importados = {}  # nome -> (modulo, publico_ok)
        self.manifesto = []
        self.avisos = []      # APR901/APR902, não bloqueiam
        self.comentarios = []
        self.escala_decimal = set()  # ids de literal com escala que o
        # contexto resolveu como Decimal (valor cabia em Inteiro)

class Conferidor:
    def __init__(self, modulo, carregador):
        self.m = modulo; self.carregador = carregador
        self.subst = {}
        self.codigo_espera = "APR318"
    def com_codigo(self, codigo, funcao):
        anterior, self.codigo_espera = self.codigo_espera, codigo
        try:
            return funcao()
        finally:
            self.codigo_espera = anterior
    def diag(self, codigo, msg, no, trecho="", esperado="", encontrado="",
             correcao=None):
        raise Diagnostico(codigo, msg, no[1], no[2], trecho, esperado,
                          encontrado, correcao, arquivo=self.m.caminho)
    # ---- declarações ----
    def coletar(self):
        _, modulo, itens = self.m.ast
        if modulo: self.m.nome = modulo
        for item in itens:
            if item[0] == "importe":
                _, l, c, caminho, nomes = item
                alvo = os.path.join(os.path.dirname(self.m.caminho),
                                    caminho + ".apr")
                if not os.path.exists(alvo):
                    raise Diagnostico("APR202",
                        f"módulo importado não encontrado: '{caminho}'",
                        l, c, caminho, arquivo=self.m.caminho)
                outro = self.carregador(alvo, self.m.caminho)
                for nome in nomes:
                    if nome in outro.tipos:
                        if not outro.tipos[nome][1]:
                            raise Diagnostico("APR201", f"'{nome}' não é "
                                f"público em '{caminho}'", l, c, nome,
                                arquivo=self.m.caminho)
                        self.m.tipos[nome] = outro.tipos[nome]
                    elif nome in outro.funcoes:
                        if not outro.funcoes[nome][3]:
                            raise Diagnostico("APR201", f"'{nome}' não é "
                                f"público em '{caminho}'", l, c, nome,
                                arquivo=self.m.caminho)
                        self.m.funcoes[nome] = outro.funcoes[nome]
                    elif nome in outro.constantes:
                        if not outro.constantes[nome][3]:
                            raise Diagnostico("APR201", f"'{nome}' não é "
                                f"público em '{caminho}'", l, c, nome,
                                arquivo=self.m.caminho)
                        self.m.constantes[nome] = outro.constantes[nome]
                    else:
                        raise Diagnostico("APR201", f"'{nome}' não existe em "
                            f"'{caminho}'", l, c, nome, arquivo=self.m.caminho)
                    self.m.importados[nome] = outro
            elif item[0] == "tipo":
                _, l, c, publico, nome, corpo = item
                if nome in TIPOS_NUCLEO or nome in CAPACIDADES or \
                   nome in ERROS_NUCLEO or nome in ("Algum","Nenhum","Certo","Erro"):
                    raise Diagnostico("APR205", f"nome reservado do núcleo "
                        f"redeclarado: '{nome}'", l, c, nome,
                        arquivo=self.m.caminho)
                if nome in self.m.tipos:
                    raise Diagnostico("APR204", f"nome repetido: '{nome}'",
                                      l, c, nome, arquivo=self.m.caminho)
                self.m.tipos[nome] = (corpo, publico)
            elif item[0] == "funcao":
                nome = item[4]
                if nome in self.m.funcoes:
                    raise Diagnostico("APR204", f"nome repetido: '{nome}'",
                        item[1], item[2], nome, arquivo=self.m.caminho)
                self.m.funcoes[nome] = item
            elif item[0] == "constante":
                self.m.constantes[item[4]] = item
            elif item[0] == "teste":
                self.m.testes.append(item)
        # tipos de erro do núcleo como variantes conhecidas
        for nome, variantes in ERROS_NUCLEO.items():
            self.m.tipos.setdefault(nome, (("variantes",
                [(v, [("tipo_ref", a, (), 0, 0) for a in args])
                 for v, args in variantes.items()]), True))
    def tipo_de_ref(self, ref):
        if ref[0] == "funcao_tipo":
            return ("funcao", tuple(self.tipo_de_ref(p) for p in ref[1]),
                    self.tipo_de_ref(ref[2]))
        _, nome, args, l, c = ref
        if nome in CAPACIDADES:
            if args: self.diag("APR104", f"capacidade '{nome}' não leva "
                               "argumento de tipo", ref, nome)
            return ("capacidade", nome)
        if nome in TIPOS_NUCLEO:
            esperado = {"Lista":1,"Conjunto":1,"Opcional":1,"Mapa":2,
                        "Resultado":2,"Grade":1}.get(nome, 0)
            if len(args) != esperado:
                raise Diagnostico("APR104", f"tipo '{nome}' espera "
                    f"{esperado} argumento(s) de tipo", l, c, nome,
                    arquivo=self.m.caminho)
            resultado = (nome,) + tuple(self.tipo_de_ref(a) for a in args)
            if nome == "Mapa":
                chave = resolve(resultado[1], self.subst)
                if chave not in (T("Texto"), T("Inteiro")):
                    interno = None
                    if chave[0] == "usuario" and \
                       self.m.tipos[chave[1]][0][0] == "distinto":
                        interno = self.tipo_de_ref(
                            self.m.tipos[chave[1]][0][1])
                    if interno not in (T("Texto"), T("Inteiro")):
                        raise Diagnostico("APR308", "chave de Mapa só pode "
                            "ser Texto, Inteiro ou distinto deles, não " +
                            nome_tipo(chave, self.subst), l, c, nome,
                            arquivo=self.m.caminho)
            if nome in ("Lista", "Mapa", "Conjunto", "Grade"):
                for arg in resultado[1:]:
                    resolvido = resolve(arg, self.subst)
                    if resolvido[0] == "funcao":
                        raise Diagnostico("APR310", "função não se guarda "
                            "em coleção na v0.1", l, c, nome,
                            arquivo=self.m.caminho)
                    if contem_capacidade(arg, self.subst):
                        raise Diagnostico("APR401", "capacidade não se põe "
                            "em coleção", l, c, nome,
                            arquivo=self.m.caminho)
            return resultado
        if nome in self.m.tipos:
            if nome in getattr(self.m, "importados", {}):
                self.usados_importe.add(nome)
            if args:
                raise Diagnostico("APR104", f"tipo '{nome}' não é genérico "
                    "na v0.1", l, c, nome, arquivo=self.m.caminho)
            return ("usuario", nome)
        sugestao = get_close_matches(nome, list(TIPOS_NUCLEO)+
                    list(CAPACIDADES)+list(self.m.tipos), n=1)
        raise Diagnostico("APR207", f"tipo não declarado: '{nome}'" +
            (f"; você quis dizer '{sugestao[0]}'?" if sugestao else ""),
            l, c, nome, correcao=sugestao[0] if sugestao else None,
            arquivo=self.m.caminho)
    def variantes_de(self, tipo):
        tipo = resolve(tipo, self.subst)
        if tipo[0] == "usuario":
            corpo = self.m.tipos[tipo[1]][0]
            if corpo[0] == "variantes":
                return {v: [self.tipo_de_ref(a) for a in args]
                        for v, args in corpo[1]}
        if tipo[0] == "Opcional":
            return {"Algum": [tipo[1]], "Nenhum": []}
        if tipo[0] == "Resultado":
            return {"Certo": [tipo[1]], "Erro": [tipo[2]]}
        if tipo == T("Lógico"):
            return {"verdadeiro": [], "falso": []}
        return None
    def dono_do_construtor(self, construtor):
        donos = []
        for nome, (corpo, _) in self.m.tipos.items():
            if corpo[0] == "variantes" and \
               any(v == construtor for v, _ in corpo[1]):
                donos.append(nome)
        return donos
    # ---- conferência ----
    def conferir(self):
        self.coletar()
        usados_importe = set()
        self.usados_importe = usados_importe
        for nome_do_tipo, (corpo, _) in list(self.m.tipos.items()):
            if corpo[0] == "registro":
                for campo, ref in corpo[1]:
                    tipo_campo = self.tipo_de_ref(ref)
                    if contem_capacidade(tipo_campo, self.subst):
                        raise Diagnostico("APR401", "capacidade não se guarda "
                            f"em registro: campo '{campo}' de {nome_do_tipo}",
                            1, 1, campo, arquivo=self.m.caminho)
                    if resolve(tipo_campo, self.subst)[0] == "funcao":
                        raise Diagnostico("APR310", "função não se guarda em "
                            f"registro: campo '{campo}' de {nome_do_tipo}",
                            1, 1, campo, arquivo=self.m.caminho)
        for nome, item in list(self.m.funcoes.items()):
            if nome in self.m.importados: continue
            if nome in self.m.tipos or self.dono_do_construtor(nome):
                raise Diagnostico("APR204", f"nome repetido: '{nome}' já é "
                    "tipo ou construtor no mesmo módulo; contexto não "
                    "decide nome ambíguo", item[1], item[2], nome,
                    arquivo=self.m.caminho)
        for nome, item in list(self.m.constantes.items()):
            if nome in self.m.importados: continue
            self.constante(item)
        for nome, item in list(self.m.funcoes.items()):
            if nome in self.m.importados: continue
            self.funcao(item)
        for item in self.m.testes:
            ctx = {"retorno": None, "em_teste": True, "funcao": None, "laco": 0}
            self.bloco(item[4], [{}], ctx)
        for nome in self.m.importados:
            if nome not in usados_importe:
                raise Diagnostico("APR206", f"importação não usada: '{nome}'",
                                  1, 1, nome, arquivo=self.m.caminho)
        # principal / manifesto
        if "principal" in self.m.funcoes and \
           "principal" not in self.m.importados:
            item = self.m.funcoes["principal"]
            if item[3]:
                self.diag("APR404", "principal não leva 'público'", item,
                          "principal")
            manifesto = []
            for nome, ref, l, c in item[5]:
                t = self.tipo_de_ref(ref)
                if t[0] != "capacidade":
                    raise Diagnostico("APR404", "parâmetro de principal só "
                        f"pode ser capacidade: '{nome}' é {nome_tipo(t)}",
                        l, c, nome, arquivo=self.m.caminho)
                manifesto.append(t[1])
            retorno = resolve(self.tipo_de_ref(item[6]), self.subst)
            if retorno != T("Unidade") and retorno[0] != "Resultado":
                self.diag("APR404", "principal devolve Unidade ou "
                          "Resultado<Unidade, E>", item, "principal")
            if retorno[0] == "Resultado" and \
               resolve(retorno[1], self.subst) != T("Unidade"):
                self.diag("APR404", "principal devolve Resultado<Unidade, E>",
                          item, "principal")
            self.m.manifesto = manifesto
    def constante(self, item):
        _, l, c, publico, nome, anot, expr = item
        def so_literal(no):
            if no[0] == "literal": return True
            if no[0] == "unaria": return so_literal(no[4])
            if no[0] == "lista": return all(so_literal(i) for i in no[3])
            if no[0] == "mapa":
                return all(so_literal(a) and so_literal(b) for a, b in no[3])
            if no[0] == "chamada" and no[3][:1].isupper():
                return all(so_literal(a) for a in no[4])
            if no[0] == "nome" and no[3][:1].isupper(): return True
            if no[0] == "campo": return True
            if no[0] == "metodo" and no[3][0] == "nome" and \
                    no[3][3] == "Flutuante" and not no[5] and no[4] in \
                    ("pi","tau","e","proporção_áurea","infinito",
                     "não_número"):
                return True
            # fatia 15C: paleta e ponto de módulo são constante
            # literal (Cor.rgb(...), Ponto.de(...), Parada.de(...))
            if no[0] == "metodo" and no[3][0] == "nome" and \
                    (no[3][3], no[4]) in (
                        ("Cor", "rgb"), ("Cor", "rgba"),
                        ("Ponto", "de"), ("Ponto", "origem"),
                        ("Vetor", "de"), ("Vetor", "zero"),
                        ("Parada", "de"),
                        ("Ruído", "com_semente"),
                        ("Transformação", "identidade"),
                        ("Transformação", "transladar"),
                        ("Transformação", "escalar"),
                        ("Transformação", "cisalhar")):
                return all(so_literal(a) for a in no[5])
            if no[0] == "registro_literal":
                return all(so_literal(e) for _, e in no[4])
            return False
        if not so_literal(expr):
            self.diag("APR104", "constante de módulo só aceita literais, "
                      "coleções de literais e construtores sobre literais",
                      item, nome)
        ctx = {"retorno": None, "em_teste": False, "funcao": None,
               "constante": True, "laco": 0}
        esperado = self.tipo_de_ref(anot) if anot else None
        tipo = self.com_codigo("APR305", lambda: self.expressao(
            expr, [{}], ctx, esperado))
        if esperado and not unifica(tipo, esperado, self.subst):
            self.diag("APR305", f"anotação {nome_tipo(esperado)} difere do "
                      f"valor {nome_tipo(tipo, self.subst)}", item, nome)
        item_tipo = resolve(esperado or tipo, self.subst)
        self.m.constantes[nome] = item + (item_tipo,)
    def assinatura(self, item):
        params = [(nome, self.tipo_de_ref(ref)) for nome, ref, _, _ in item[5]]
        return params, self.tipo_de_ref(item[6])
    def funcao(self, item):
        params, retorno = self.assinatura(item)
        escopo = {}
        for (nome, tipo), (_, _, l, c) in zip(params, item[5]):
            self.declara(escopo, [escopo], nome, tipo, item, mutavel=False,
                         parametro=True)
        if contem_capacidade(retorno, self.subst):
            self.diag("APR401", "capacidade não se devolve de função comum",
                      item, item[4])
        ctx = {"retorno": retorno, "em_teste": False, "funcao": item[4],
               "laco": 0}
        self.bloco(item[7], [escopo], ctx)
        if resolve(retorno, self.subst) != T("Unidade") and \
           not self.garante_retorno(item[7]):
            self.diag("APR501", f"caminho da função '{item[4]}' cai fora sem "
                      "retorne", item, item[4])
        self.confere_usados([escopo])
    def garante_retorno(self, bloco):
        comandos = bloco[3]
        if not comandos: return False
        ultimo = comandos[-1]
        if ultimo[0] == "retorne": return True
        if ultimo[0] == "expr_cmd" and ultimo[3][0] == "se":
            return self.garante_retorno(ultimo[3][4]) and \
                   self.garante_retorno(ultimo[3][5])
        return any(c[0] == "retorne" for c in comandos)
    def declara(self, escopo, escopos, nome, tipo, no, mutavel, parametro=False):
        for e in escopos:
            for existente in e:
                if existente == nome or \
                   sem_acento(existente).lower() == sem_acento(nome).lower():
                    self.diag("APR204", f"nome repetido ou sombreamento: "
                              f"'{nome}'", no, nome)
        if nome in RESERVADAS_FUTURO:
            self.diag("APR102", f"'{nome}' é reservada para versão futura",
                      no, nome)
        escopo[nome] = {"tipo": tipo, "mutavel": mutavel, "usado": False,
                        "parametro": parametro, "no": no}
    def confere_usados(self, escopos):
        for e in escopos:
            for nome, info in e.items():
                if not info["usado"] and not nome.startswith("_"):
                    self.diag("APR505", f"nome não usado: '{nome}'",
                              info["no"], nome)
    def busca(self, escopos, nome):
        for e in reversed(escopos):
            if nome in e:
                e[nome]["usado"] = True
                return e[nome]
        return None
    def bloco(self, bloco, escopos, ctx, esperado=None):
        escopo = {}
        escopos = escopos + [escopo]
        tipo_final = T("Unidade")
        comandos = bloco[3]
        for idx, cmd in enumerate(comandos):
            ultimo = idx == len(comandos) - 1
            tipo_final = self.comando(cmd, escopos, ctx,
                                      esperado if ultimo else None, ultimo)
        self.confere_usados([escopo])
        return tipo_final
    def comando(self, cmd, escopos, ctx, esperado, ultimo):
        tipo_cmd = cmd[0]
        if tipo_cmd in ("seja", "variável"):
            _, l, c, nome, anot, expr = cmd
            anot_tipo = self.tipo_de_ref(anot) if anot else None
            tipo = self.com_codigo("APR305", lambda: self.expressao(
                expr, escopos, ctx, anot_tipo))
            if anot_tipo and not unifica(tipo, anot_tipo, self.subst):
                self.diag("APR305", f"anotação {nome_tipo(anot_tipo)} difere "
                          f"do valor {nome_tipo(tipo, self.subst)}", cmd, nome)
            tipo = resolve(anot_tipo or tipo, self.subst)
            if contem_capacidade(tipo, self.subst) and \
               resolve(tipo, self.subst)[0] != "capacidade":
                self.diag("APR401", "capacidade não se guarda em coleção nem "
                          "registro", cmd, nome)
            if tipo[0] == "funcao" and anot_tipo is None:
                pass  # função guardada em seja é permitida
            self.declara(escopos[-1], escopos, nome, tipo, cmd,
                         mutavel=(tipo_cmd == "variável"))
            return T("Unidade")
        if tipo_cmd == "atribuicao":
            _, l, c, nome, expr = cmd
            info = self.busca(escopos, nome)
            if info is None or not info["mutavel"]:
                self.diag("APR504", f"atribuição só sobre variável local: "
                          f"'{nome}' não é", cmd, nome)
            tipo = self.com_codigo("APR305", lambda: self.expressao(
                expr, escopos, ctx, info["tipo"]))
            if not unifica(tipo, info["tipo"], self.subst):
                self.diag("APR305", f"atribuição de {nome_tipo(tipo, self.subst)} "
                          f"em variável {nome_tipo(info['tipo'], self.subst)}",
                          cmd, nome)
            return T("Unidade")
        if tipo_cmd == "retorne":
            if ctx["retorno"] is None:
                self.diag("APR104", "retorne fora de função", cmd, "retorne")
            tipo = self.com_codigo("APR305", lambda: self.expressao(
                cmd[3], escopos, ctx, ctx["retorno"]))
            if not unifica(tipo, ctx["retorno"], self.subst):
                self.diag("APR305", f"retorno {nome_tipo(tipo, self.subst)} "
                          f"difere do declarado "
                          f"{nome_tipo(ctx['retorno'], self.subst)}", cmd,
                          "retorne")
            return T("Unidade")
        if tipo_cmd == "verifique":
            if not ctx["em_teste"]:
                self.diag("APR503", "verifique só dentro de teste", cmd,
                          "verifique")
            tipo = self.com_codigo("APR503", lambda: self.expressao(
                cmd[3], escopos, ctx, T("Lógico")))
            if not unifica(tipo, T("Lógico"), self.subst):
                self.diag("APR503", "verifique exige expressão Lógico", cmd,
                          "verifique")
            return T("Unidade")
        if tipo_cmd == "para_cada":
            # fatia 15B: itera Lista (elemento), Intervalo (Inteiro)
            # e Grade (linha Lista<T>, índice é o y). Nome e índice
            # são seja locais da volta: sem sombreamento (APR204),
            # não usados é APR505, e _ dispensa os dois. Atribuir a
            # variável de fora dentro do bloco é o acúmulo.
            _, l, c, nome, indice, colecao, corpo = cmd
            tipo_colecao = resolve(
                self.expressao(colecao, escopos, ctx), self.subst)
            if tipo_colecao[0] == "Lista":
                tipo_elem = tipo_colecao[1]
            elif tipo_colecao == T("Intervalo"):
                tipo_elem = T("Inteiro")
            elif tipo_colecao[0] == "Grade":
                tipo_elem = T("Lista", tipo_colecao[1])
            else:
                self.diag("APR321", "'para cada' só itera Lista, "
                          "Intervalo ou Grade (linha a linha), não "
                          f"{nome_tipo(tipo_colecao, self.subst)}",
                          cmd, "para cada",
                          esperado="Lista<T>, Intervalo ou Grade<T>",
                          encontrado=nome_tipo(tipo_colecao, self.subst),
                          correcao="para cada item em lista { ... } ou "
                                   "para cada n em Intervalo.de(0, 10) "
                                   "{ ... }")
            escopo = {}
            if nome != "_":
                self.declara(escopo, escopos + [escopo], nome, tipo_elem,
                             cmd, mutavel=False)
            if indice is not None and indice != "_":
                self.declara(escopo, escopos + [escopo], indice,
                             T("Inteiro"), cmd, mutavel=False)
            ctx_laco = dict(ctx, laco=ctx.get("laco", 0) + 1)
            ctx_laco.pop("valor_bloco", None)
            self.bloco(corpo, escopos + [escopo], ctx_laco)
            self.confere_usados([escopo])
            return T("Unidade")
        if tipo_cmd in ("pare", "continue"):
            if not ctx.get("laco"):
                self.diag("APR509", f"'{tipo_cmd}' só dentro de "
                          "'para cada'", cmd, tipo_cmd,
                          esperado="'para cada' em volta",
                          encontrado="fora de repetição")
            return T("Unidade")
        # expressão como comando / valor final do bloco
        expr = cmd[3]
        tipo = self.expressao(expr, escopos, ctx, esperado if ultimo else None)
        if ultimo and esperado is not None:
            return tipo
        if ultimo and ctx.get("valor_bloco"):
            return tipo
        if resolve(tipo, self.subst) != T("Unidade"):
            resolvido = resolve(tipo, self.subst)
            extra = " (Resultado/Opcional ignorado deve ser tratado com " \
                    "caso ou tente)" if resolvido[0] in ("Resultado","Opcional") else ""
            self.diag("APR502", f"valor descartado{extra}: "
                      f"{nome_tipo(tipo, self.subst)}", cmd,
                      expr[3] if expr[0] == "nome" else "")
        return T("Unidade")

    # ---- expressões ----
    def espera(self, tipo, esperado, no, codigo=None):
        codigo = codigo or self.codigo_espera
        if esperado is not None and not unifica(tipo, esperado, self.subst):
            self.diag(codigo, f"esperado {nome_tipo(esperado, self.subst)}, "
                      f"encontrado {nome_tipo(tipo, self.subst)}", no, "",
                      esperado=nome_tipo(esperado, self.subst),
                      encontrado=nome_tipo(tipo, self.subst))
        return resolve(esperado or tipo, self.subst)
    def expressao(self, no, escopos, ctx, esperado=None):
        tipo_no = no[0]
        if tipo_no == "literal":
            if len(no) > 5 and no[3] == "Inteiro" and \
                    esperado is not None and \
                    resolve(esperado, self.subst) == T("Decimal"):
                self.m.escala_decimal.add(id(no))
                return T("Decimal")
            return self.espera(T(no[3]), esperado, no)
        if tipo_no == "nome":
            nome = no[3]
            info = self.busca(escopos, nome)
            if info: return self.espera(info["tipo"], esperado, no)
            if nome in self.m.constantes:
                if nome in self.m.importados: self.usados_importe.add(nome)
                item = self.m.constantes[nome]
                tipo = item[7] if len(item) > 7 else var_tipo()
                return self.espera(tipo, esperado, no)
            if nome in self.m.funcoes:
                if nome in self.m.importados: self.usados_importe.add(nome)
                params, retorno = self.assinatura(self.m.funcoes[nome])
                return self.espera(("funcao", tuple(t for _, t in params),
                                    retorno), esperado, no)
            # construtor de variante sem conteúdo
            return self.construtor(no, None, nome, [], escopos, ctx, esperado)
        if tipo_no == "chamada":
            nome, args = no[3], no[4]
            # nome pelo contexto (regra 14): função declarada no módulo
            # é função, ainda que maiúscula desvie da convenção (só
            # aviso APR901); construtor só quando não há função com
            # esse nome declarada no contexto.
            info = self.busca(escopos, nome)
            if info:
                tipo_fn = resolve(info["tipo"], self.subst)
                if tipo_fn[0] != "funcao":
                    self.diag("APR308", f"'{nome}' não é função", no, nome)
                return self.chama_tipo(no, tipo_fn, args, escopos, ctx, esperado)
            if nome in self.m.funcoes:
                if nome in self.m.importados: self.usados_importe.add(nome)
                params, retorno = self.assinatura(self.m.funcoes[nome])
                return self.chama_tipo(no, ("funcao",
                    tuple(t for _, t in params), retorno), args, escopos,
                    ctx, esperado)
            if nome[:1].isupper():
                return self.construtor(no, None, nome, args, escopos, ctx,
                                       esperado)
            self.nome_nao_declarado(no, nome)
        if tipo_no == "campo":
            base = no[3]
            # Tipo.Construtor ou Tipo.metodo sem chamada / distinto.valor
            if base[0] == "nome" and base[3][:1].isupper() and \
               not self.busca(escopos, base[3]):
                return self.construtor(no, base[3], no[4], [], escopos, ctx,
                                       esperado)
            tipo_base = self.expressao(base, escopos, ctx)
            resolvido = resolve(tipo_base, self.subst)
            if resolvido[0] in CAMPOS_NUCLEO:
                campos = CAMPOS_NUCLEO[resolvido[0]]
                if no[4] in campos:
                    return self.espera(T(campos[no[4]]), esperado, no)
                self.diag("APR316", f"campo inexistente '{no[4]}' em "
                          f"{resolvido[0]}", no, no[4])
            if resolvido[0] == "usuario":
                corpo = self.m.tipos[resolvido[1]][0]
                if corpo[0] == "registro":
                    for campo, ref in corpo[1]:
                        if campo == no[4]:
                            return self.espera(self.tipo_de_ref(ref),
                                               esperado, no)
                    self.diag("APR316", f"campo inexistente '{no[4]}' em "
                              f"{resolvido[1]}", no, no[4])
                if corpo[0] == "distinto" and no[4] == "valor":
                    return self.espera(self.tipo_de_ref(corpo[1]), esperado, no)
            self.diag("APR316", f"campo '{no[4]}' não existe em "
                      f"{nome_tipo(tipo_base, self.subst)}", no, no[4])
        if tipo_no == "metodo":
            return self.metodo(no, escopos, ctx, esperado)
        if tipo_no == "registro_literal":
            nome, campos = no[3], no[4]
            if nome not in self.m.tipos or \
               self.m.tipos[nome][0][0] != "registro":
                self.nome_nao_declarado(no, nome)
            declarados = dict(self.m.tipos[nome][0][1])
            vistos = set()
            for campo, expr in campos:
                if campo not in declarados or campo in vistos:
                    self.diag("APR302", f"campo repetido ou desconhecido: "
                              f"'{campo}'", no, campo)
                vistos.add(campo)
                tipo = self.expressao(expr, escopos, ctx,
                                      self.tipo_de_ref(declarados[campo]))
                self.espera(tipo, self.tipo_de_ref(declarados[campo]), no)
            faltando = [c for c in declarados if c not in vistos]
            if faltando:
                self.diag("APR301", "registro literal sem campo obrigatório: "
                          + ", ".join(faltando), no, nome)
            return self.espera(("usuario", nome), esperado, no)
        if tipo_no == "com":
            tipo_base = resolve(self.expressao(no[3], escopos, ctx), self.subst)
            if tipo_base[0] != "usuario" or \
               self.m.tipos[tipo_base[1]][0][0] != "registro":
                self.diag("APR308", "'com' só copia registro", no, "com")
            declarados = dict(self.m.tipos[tipo_base[1]][0][1])
            for campo, expr in no[4]:
                if campo not in declarados:
                    self.diag("APR302", f"campo desconhecido: '{campo}'",
                              no, campo)
                tipo = self.expressao(expr, escopos, ctx,
                                      self.tipo_de_ref(declarados[campo]))
                self.espera(tipo, self.tipo_de_ref(declarados[campo]), no)
            return self.espera(tipo_base, esperado, no)
        if tipo_no == "lista":
            itens = no[3]
            elem = None
            if esperado is not None:
                esp = resolve(esperado, self.subst)
                if esp[0] == "Lista": elem = esp[1]
            if not itens:
                return self.espera(T("Lista", elem or var_tipo()), esperado, no)
            tipo_elem = elem
            for item in itens:
                t = self.expressao(item, escopos, ctx, tipo_elem)
                if tipo_elem is None: tipo_elem = t
                elif not unifica(t, tipo_elem, self.subst):
                    self.diag("APR318", "itens da lista com tipos diferentes",
                              item, "")
            resolvido = resolve(tipo_elem, self.subst)
            if resolvido[0] == "funcao":
                self.diag("APR310", "função não se guarda em coleção na v0.1",
                          no, "")
            if contem_capacidade(tipo_elem, self.subst):
                self.diag("APR401", "capacidade não se põe em coleção", no, "")
            return self.espera(T("Lista", tipo_elem), esperado, no)
        if tipo_no == "mapa":
            chave_t = valor_t = None
            if esperado is not None:
                esp = resolve(esperado, self.subst)
                if esp[0] == "Mapa": chave_t, valor_t = esp[1], esp[2]
            chaves_literais = set()
            for chave, valor in no[3]:
                tc = self.expressao(chave, escopos, ctx, chave_t)
                tv = self.expressao(valor, escopos, ctx, valor_t)
                chave_t = chave_t or tc; valor_t = valor_t or tv
                if not unifica(tc, chave_t, self.subst) or \
                   not unifica(tv, valor_t, self.subst):
                    self.diag("APR318", "pares do mapa com tipos diferentes",
                              chave, "")
                if chave[0] == "literal":
                    if chave[4] in chaves_literais:
                        self.diag("APR315", "chave repetida em mapa literal",
                                  chave, str(chave[4]))
                    chaves_literais.add(chave[4])
            return self.espera(T("Mapa", chave_t, valor_t), esperado, no)
        if tipo_no == "se":
            cond = self.com_codigo("APR306", lambda: self.expressao(
                no[3], escopos, ctx, T("Lógico")))
            if not unifica(cond, T("Lógico"), self.subst):
                self.diag("APR306", "condição do se não é Lógico", no, "se")
            ctx_valor = dict(ctx, valor_bloco=True)
            t1 = self.com_codigo("APR314", lambda: self.bloco(
                no[4], escopos, ctx_valor, esperado))
            t2 = self.com_codigo("APR314", lambda: self.bloco(
                no[5], escopos, ctx_valor, esperado or t1))
            if not unifica(t1, t2, self.subst):
                self.diag("APR314", f"ramos do se com tipos diferentes: "
                          f"{nome_tipo(t1, self.subst)} e "
                          f"{nome_tipo(t2, self.subst)}", no, "se")
            return self.espera(t1, esperado, no)
        if tipo_no == "caso":
            return self.caso(no, escopos, ctx, esperado)
        if tipo_no == "tente":
            if ctx["retorno"] is None:
                self.diag("APR313", "tente fora de função", no, "tente")
            tipo = resolve(self.expressao(no[3], escopos, ctx), self.subst)
            retorno = resolve(ctx["retorno"], self.subst)
            if tipo[0] == "Resultado":
                if retorno[0] != "Resultado" or \
                   not unifica(tipo[2], retorno[2], self.subst):
                    self.diag("APR311", "tente com tipo de erro diferente do "
                        f"retorno da função ({nome_tipo(tipo[2], self.subst)} "
                        f"≠ {nome_tipo(retorno, self.subst)})", no, "tente")
                return self.espera(tipo[1], esperado, no)
            if tipo[0] == "Opcional":
                if retorno[0] != "Opcional":
                    self.diag("APR311", "tente de Opcional exige função que "
                              "devolve Opcional", no, "tente")
                return self.espera(tipo[1], esperado, no)
            self.diag("APR312", "tente sobre valor que não é Resultado nem "
                      "Opcional", no, "tente")
        if tipo_no == "resultado":
            if no[3][0] == "resultado":
                self.diag("APR320", "resultado(...) não aninha", no, "resultado")
            tipo = resolve(self.expressao(no[3], escopos, ctx), self.subst)
            if tipo not in (T("Inteiro"), T("Decimal")):
                self.diag("APR320", "resultado(...) só aceita expressão "
                    f"numérica Inteiro ou Decimal, não "
                    f"{nome_tipo(tipo, self.subst)}", no, "resultado")
            return self.espera(T("Resultado", tipo, ("usuario", "ErroDeConta")),
                               esperado, no)
        if tipo_no == "anonima":
            params = [(nome, self.tipo_de_ref(ref))
                      for nome, ref, _, _ in no[3]]
            retorno = self.tipo_de_ref(no[4])
            escopo = {}
            for nome, tipo in params:
                self.declara(escopo, escopos + [escopo], nome, tipo, no,
                             mutavel=False, parametro=True)
            # captura de variável é APR507: nomes usados de fora
            for e in escopos:
                for nome, info in e.items():
                    if info["mutavel"] and self.usa_nome(no[5], nome):
                        self.diag("APR507", f"função anônima capturando "
                                  f"variável '{nome}'", no, nome)
            # anônima dentro de laço não herda o laço: pare/continue
            # nela seriam salto para fora da função (APR509)
            ctx_fn = {"retorno": retorno, "em_teste": ctx["em_teste"],
                      "funcao": "<anônima>", "laco": 0}
            self.bloco(no[5], escopos + [escopo], ctx_fn)
            if resolve(retorno, self.subst) != T("Unidade") and \
               not self.garante_retorno(no[5]):
                self.diag("APR501", "caminho da função anônima cai fora sem "
                          "retorne", no, "função")
            self.confere_usados([escopo])
            return self.espera(("funcao", tuple(t for _, t in params),
                                retorno), esperado, no)
        if tipo_no in ("e", "ou"):
            for lado in (no[3], no[4]):
                t = self.expressao(lado, escopos, ctx, T("Lógico"))
                if not unifica(t, T("Lógico"), self.subst):
                    self.diag("APR308", f"operador '{tipo_no}' só aceita "
                              "Lógico", no, tipo_no)
            return self.espera(T("Lógico"), esperado, no)
        if tipo_no == "unaria":
            op = no[3]
            if op == "não":
                t = self.expressao(no[4], escopos, ctx, T("Lógico"))
                if not unifica(t, T("Lógico"), self.subst):
                    self.diag("APR308", "'não' só aceita Lógico", no, "não")
                return self.espera(T("Lógico"), esperado, no)
            t = resolve(self.expressao(no[4], escopos, ctx), self.subst)
            if t not in (T("Inteiro"), T("Decimal"), T("Flutuante")):
                self.diag("APR308", "negação só aceita número", no, "-")
            return self.espera(t, esperado, no)
        if tipo_no == "binaria":
            op = no[3]
            if no[4][0] == "literal" and len(no[4]) > 5:
                td = resolve(self.expressao(no[5], escopos, ctx), self.subst)
                te = resolve(self.expressao(no[4], escopos, ctx, td),
                             self.subst)
            else:
                te = resolve(self.expressao(no[4], escopos, ctx), self.subst)
                td = resolve(self.expressao(no[5], escopos, ctx, te),
                             self.subst)
            if not unifica(te, td, self.subst):
                self.diag("APR308", f"operador '{op}' entre tipos diferentes: "
                          f"{nome_tipo(te, self.subst)} e "
                          f"{nome_tipo(td, self.subst)}", no, op)
            if op == "+" and te == T("Texto"):
                return self.espera(T("Texto"), esperado, no)
            if te in (T("Inteiro"), T("Decimal"), T("Flutuante")):
                return self.espera(te, esperado, no)
            self.diag("APR308", f"operador '{op}' não aceita "
                      f"{nome_tipo(te, self.subst)}", no, op)
        if tipo_no == "comparacao":
            op = no[3]
            if no[4][0] == "literal" and len(no[4]) > 5:
                td = self.expressao(no[5], escopos, ctx)
                te = self.com_codigo("APR307", lambda: self.expressao(
                    no[4], escopos, ctx, td))
            else:
                te = self.expressao(no[4], escopos, ctx)
                td = self.com_codigo("APR307", lambda: self.expressao(
                    no[5], escopos, ctx, te))
            if not unifica(te, td, self.subst):
                self.diag("APR307", f"comparação entre tipos diferentes: "
                          f"{nome_tipo(te, self.subst)} e "
                          f"{nome_tipo(td, self.subst)}", no, op)
            resolvido = resolve(te, self.subst)
            if resolvido[0] in ("funcao", "capacidade"):
                self.diag("APR307", f"{nome_tipo(resolvido)} não tem igualdade",
                          no, op)
            if op not in ("==", "!=") and resolvido not in (
                    T("Inteiro"), T("Decimal"), T("Flutuante"), T("Texto"),
                    T("Data")):
                # distinto de comparável também vale
                ok = False
                if resolvido[0] == "usuario":
                    corpo = self.m.tipos[resolvido[1]][0]
                    if corpo[0] == "distinto":
                        interno = self.tipo_de_ref(corpo[1])
                        ok = interno in (T("Inteiro"), T("Decimal"),
                                         T("Flutuante"), T("Texto"), T("Data"))
                if not ok:
                    self.diag("APR307", f"{nome_tipo(resolvido, self.subst)} "
                              f"não aceita '{op}'", no, op)
            return self.espera(T("Lógico"), esperado, no)
        self.diag("APR104", f"expressão desconhecida: {tipo_no}", no, "")
    def usa_nome(self, no, nome):
        if isinstance(no, tuple):
            if no and no[0] == "nome" and len(no) > 3 and no[3] == nome:
                return True
            return any(self.usa_nome(x, nome) for x in no)
        if isinstance(no, list):
            return any(self.usa_nome(x, nome) for x in no)
        return False
    def nome_nao_declarado(self, no, nome):
        especiais = {"nulo": "Nenhum", "null": "Nenhum", "none": "Nenhum",
                     "undefined": "Nenhum", "true": "verdadeiro",
                     "false": "falso"}
        sugestao = especiais.get(nome)
        if not sugestao:
            candidatos = list(self.m.funcoes) + list(self.m.constantes) + \
                         ["Nenhum", "Algum", "Certo", "Erro", "unidade"]
            achados = get_close_matches(nome, candidatos, n=1)
            sugestao = achados[0] if achados else None
        raise Diagnostico("APR207", f"nome não declarado: '{nome}'" +
            (f"; você quis dizer '{sugestao}'?" if sugestao else
             " (nulo não existe; ausência é Nenhum dentro de Opcional)"
             if nome in especiais else ""),
            no[1], no[2], nome, correcao=sugestao, arquivo=self.m.caminho)
    def chama_tipo(self, no, tipo_fn, args, escopos, ctx, esperado):
        params, retorno = tipo_fn[1], tipo_fn[2]
        if len(args) != len(params):
            self.diag("APR319", f"quantidade de argumentos diferente da "
                      f"assinatura: esperado {len(params)}, encontrado "
                      f"{len(args)}", no, no[3] if len(no) > 3 else "")
        for arg, param in zip(args, params):
            t = self.com_codigo("APR318", lambda arg=arg, param=param:
                                self.expressao(arg, escopos, ctx, param))
            if not unifica(t, param, self.subst):
                self.diag("APR318", f"argumento {nome_tipo(t, self.subst)} "
                          f"diferente do parâmetro "
                          f"{nome_tipo(param, self.subst)}", arg, "")
            if contem_capacidade(param, self.subst) and \
               resolve(param, self.subst)[0] != "capacidade":
                self.diag("APR401", "capacidade não se põe em coleção nem "
                          "registro", arg, "")
        return self.espera(retorno, esperado, no)
    def construtor(self, no, tipo_nome, construtor, args, escopos, ctx,
                   esperado):
        # distinto: ClienteId("cli-1")
        if tipo_nome is None and construtor in self.m.tipos and \
           self.m.tipos[construtor][0][0] == "distinto":
            interno = self.tipo_de_ref(self.m.tipos[construtor][0][1])
            if len(args) != 1:
                self.diag("APR319", f"'{construtor}' espera um argumento",
                          no, construtor)
            t = self.expressao(args[0], escopos, ctx, interno)
            if not unifica(t, interno, self.subst):
                self.diag("APR318", f"argumento {nome_tipo(t, self.subst)} "
                          f"diferente de {nome_tipo(interno, self.subst)}",
                          args[0], "")
            return self.espera(("usuario", construtor), esperado, no)
        # construtores do núcleo
        if construtor in ("Algum", "Nenhum", "Certo", "Erro"):
            esp = resolve(esperado, self.subst) if esperado else None
            if construtor == "Algum":
                elem = esp[1] if esp and esp[0] == "Opcional" else var_tipo()
                if len(args) != 1:
                    self.diag("APR319", "Algum espera um argumento", no, "Algum")
                t = self.expressao(args[0], escopos, ctx, elem)
                unifica(t, elem, self.subst)
                return self.espera(T("Opcional", elem), esperado, no)
            if construtor == "Nenhum":
                elem = esp[1] if esp and esp[0] == "Opcional" else var_tipo()
                return self.espera(T("Opcional", elem), esperado, no)
            if construtor == "Certo":
                elem = esp[1] if esp and esp[0] == "Resultado" else var_tipo()
                erro_t = esp[2] if esp and esp[0] == "Resultado" else var_tipo()
                if len(args) != 1:
                    self.diag("APR319", "Certo espera um argumento", no, "Certo")
                t = self.expressao(args[0], escopos, ctx, elem)
                unifica(t, elem, self.subst)
                return self.espera(T("Resultado", elem, erro_t), esperado, no)
            elem = esp[1] if esp and esp[0] == "Resultado" else var_tipo()
            erro_t = esp[2] if esp and esp[0] == "Resultado" else var_tipo()
            if len(args) != 1:
                self.diag("APR319", "Erro espera um argumento", no, "Erro")
            t = self.expressao(args[0], escopos, ctx, erro_t)
            unifica(t, erro_t, self.subst)
            return self.espera(T("Resultado", elem, erro_t), esperado, no)
        # variante do usuário / erro do núcleo
        if tipo_nome:
            if tipo_nome not in self.m.tipos:
                self.nome_nao_declarado(no, tipo_nome)
            variantes = self.variantes_de(("usuario", tipo_nome)) or {}
            if construtor not in variantes:
                self.diag("APR207", f"construtor '{construtor}' não existe em "
                          f"{tipo_nome}", no, construtor)
            conteudo = variantes[construtor]
            self.confere_args_construtor(no, construtor, args, conteudo,
                                         escopos, ctx)
            return self.espera(("usuario", tipo_nome), esperado, no)
        esp = resolve(esperado, self.subst) if esperado else None
        if esp is not None and esp[0] == "usuario":
            variantes = self.variantes_de(esp) or {}
            if construtor in variantes:
                self.confere_args_construtor(no, construtor, args,
                                             variantes[construtor],
                                             escopos, ctx)
                return self.espera(esp, esperado, no)
        donos = self.dono_do_construtor(construtor)
        if len(donos) == 1:
            variantes = self.variantes_de(("usuario", donos[0]))
            self.confere_args_construtor(no, construtor, args,
                                         variantes[construtor], escopos, ctx)
            return self.espera(("usuario", donos[0]), esperado, no)
        if not donos:
            self.nome_nao_declarado(no, construtor)
        self.diag("APR303", f"construtor '{construtor}' sem tipo conhecido "
                  "nem qualificação; qualifique como Tipo." + construtor,
                  no, construtor)
    def confere_args_construtor(self, no, construtor, args, conteudo,
                                escopos, ctx):
        if len(args) != len(conteudo):
            self.diag("APR319", f"'{construtor}' espera {len(conteudo)} "
                      f"argumento(s), encontrado {len(args)}", no, construtor)
        for arg, tipo in zip(args, conteudo):
            t = self.expressao(arg, escopos, ctx, tipo)
            if not unifica(t, tipo, self.subst):
                self.diag("APR318", f"argumento {nome_tipo(t, self.subst)} "
                          f"diferente de {nome_tipo(tipo, self.subst)}",
                          arg, "")
    def caso(self, no, escopos, ctx, esperado):
        tipo_valor = resolve(self.expressao(no[3], escopos, ctx), self.subst)
        variantes = self.variantes_de(tipo_valor)
        cobertas, curinga = set(), False
        tipo_resultado = esperado
        for padrao, corpo in no[4]:
            if curinga:
                self.diag("APR508", "braço de caso inalcançável", padrao, "")
            escopo = {}
            nome_var = self.padrao(padrao, tipo_valor, escopo, escopos)
            if nome_var == "_": curinga = True
            elif nome_var: cobertas.add(nome_var)
            ctx_valor = dict(ctx, valor_bloco=True)
            t = self.com_codigo("APR314", lambda: self.bloco(
                corpo, escopos + [escopo], ctx_valor, tipo_resultado))
            if tipo_resultado is None: tipo_resultado = t
            elif not unifica(t, tipo_resultado, self.subst):
                self.diag("APR314", "braços do caso com tipos diferentes",
                          padrao, "")
        if variantes is not None and not curinga:
            faltando = [v for v in variantes if v not in cobertas]
            if faltando:
                self.diag("APR506", "caso não exaustivo; falta tratar: " +
                          ", ".join(faltando), no, "caso",
                          esperado="braço para " + ", ".join(faltando),
                          encontrado="braços para " +
                          (", ".join(sorted(cobertas)) or "nenhuma variante"))
        if variantes is None and not curinga:
            self.diag("APR506", "caso sobre tipo sem variantes exige braço "
                      "curinga '_'", no, "caso")
        return self.espera(tipo_resultado or T("Unidade"), esperado, no)
    def padrao(self, padrao, tipo_valor, escopo, escopos):
        tipo_no = padrao[0]
        if tipo_no == "pad_curinga": return "_"
        if tipo_no == "pad_nome":
            self.declara(escopo, escopos + [escopo], padrao[3], tipo_valor,
                         padrao, mutavel=False)
            escopo[padrao[3]]["usado"] = True  # ligar já é uso no braço
            return "_"
        if tipo_no == "pad_literal":
            if not unifica(T(padrao[3]), tipo_valor, self.subst):
                self.diag("APR307", "padrão literal de tipo diferente do "
                          "valor examinado", padrao, "")
            return str(padrao[4])
        if tipo_no == "pad_variante":
            _, l, c, tipo_nome, construtor, subs = padrao
            variantes = self.variantes_de(tipo_valor)
            if variantes is None or construtor not in variantes:
                self.diag("APR207", f"construtor '{construtor}' não pertence a "
                          f"{nome_tipo(tipo_valor, self.subst)}", padrao,
                          construtor)
            conteudo = variantes[construtor]
            if len(subs) != len(conteudo):
                self.diag("APR319", f"padrão '{construtor}' espera "
                          f"{len(conteudo)} parte(s)", padrao, construtor)
            for sub, tipo_sub in zip(subs, conteudo):
                self.padrao(sub, tipo_sub, escopo, escopos)
            return construtor
        self.diag("APR104", "padrão desconhecido", padrao, "")

    def metodo(self, no, escopos, ctx, esperado):
        _, l, c, base, nome, args = no
        # construtor/função de tipo: Tipo.nome(...)
        if base[0] == "nome" and base[3][:1].isupper() and \
           not self.busca(escopos, base[3]) and \
           base[3] not in self.m.constantes:
            # constante MAIUSCULA é valor pelo contexto (regra 14),
            # não tipo: CATALOGO.obter(...) é método do mapa guardado
            return self.metodo_de_tipo(no, base[3], nome, args, escopos, ctx,
                                       esperado)
        # efeito sem capacidade: arquivos.ler_texto sem declarar arquivos
        if base[0] == "nome" and not self.busca(escopos, base[3]) and \
           base[3] not in self.m.constantes and \
           base[3] not in self.m.funcoes:
            if nome in METODOS_CAPACIDADE or nome == "restrita_a":
                cap = METODOS_CAPACIDADE.get(nome, "LeituraDeArquivos")
                funcao = ctx.get("funcao") or "<módulo>"
                raise Diagnostico("APR402",
                    f"efeito não declarado: '{base[3]}.{nome}' exige "
                    f"capacidade como parâmetro", l, c,
                    f"{base[3]}.{nome}",
                    esperado=f"parâmetro '{base[3]}: {cap}' na função "
                             f"'{funcao}'",
                    encontrado="nenhum parâmetro de capacidade",
                    correcao=f"função {funcao}({base[3]}: {cap})",
                    arquivo=self.m.caminho)
            self.nome_nao_declarado(base, base[3])
        tipo_base = resolve(self.expressao(base, escopos, ctx), self.subst)
        assinatura = assinatura_metodo(tipo_base, nome)
        if assinatura is None:
            if tipo_base[0] == "usuario" and \
               self.m.tipos[tipo_base[1]][0][0] == "distinto":
                self.diag("APR309", f"operação do tipo interno sobre "
                    f"distinto: '{nome}' não vaza para {tipo_base[1]}; "
                    f"use .valor.{nome}(...) se for mesmo o caso", no, nome)
            metodos = metodos_de(tipo_base)
            sugestao = get_close_matches(nome, metodos, n=1)
            self.diag("APR316", f"método inexistente '{nome}' em "
                f"{nome_tipo(tipo_base, self.subst)}" +
                (f"; você quis dizer '{sugestao[0]}'?" if sugestao else ""),
                no, nome, correcao=sugestao[0] if sugestao else None)
        params, retorno = assinatura
        if nome == "ordenar" and tipo_base[0] == "Lista":
            elem = resolve(tipo_base[1], self.subst)
            if elem not in (T("Inteiro"), T("Decimal"), T("Flutuante"),
                            T("Texto"), T("Data")):
                ok = elem[0] == "usuario" and \
                     self.m.tipos[elem[1]][0][0] == "distinto"
                if not ok:
                    self.diag("APR317", "ordenar sobre elemento não "
                              f"comparável: {nome_tipo(elem, self.subst)}",
                              no, nome)
        return self.chama_tipo(no, ("funcao", tuple(params), retorno), args,
                               escopos, ctx, esperado)
    def metodo_de_tipo(self, no, tipo_nome, nome, args, escopos, ctx, esperado):
        # capacidade falsa só em teste
        if nome in ("falsa", "falso", "falsos"):
            if tipo_nome in CAPACIDADES:
                if not ctx["em_teste"]:
                    self.diag("APR403", f"capacidade falsa '{tipo_nome}.{nome}' "
                              "fora de bloco teste", no, nome)
                params = {"LeituraDeArquivos": [T("Mapa", T("Texto"), T("Texto"))],
                          "EscritaDeArquivos": [], "Rede": [T("Mapa", T("Texto"), T("Texto"))],
                          "Relógio": [T("Data")], "Aleatório": [T("Inteiro")],
                          "Ambiente": [T("Mapa", T("Texto"), T("Texto"))],
                          "Diário": [],
                          "Argumentos": [T("Lista", T("Texto"))],
                          "Estrangeiras": [T("Lista", T("Texto"))]}[tipo_nome]
                return self.chama_tipo(no, ("funcao", tuple(params),
                    ("capacidade", tipo_nome)), args, escopos, ctx, esperado)
        # Tipo.Construtor(args)
        if tipo_nome in self.m.tipos and \
           self.m.tipos[tipo_nome][0][0] == "variantes":
            return self.construtor(no, tipo_nome, nome, args, escopos, ctx,
                                   esperado)
        assinatura = assinatura_de_tipo(tipo_nome, nome, esperado, self.subst)
        if assinatura is None:
            if tipo_nome not in TIPOS_NUCLEO and tipo_nome not in CAPACIDADES \
               and tipo_nome not in self.m.tipos:
                self.nome_nao_declarado(no, tipo_nome)
            self.diag("APR316", f"'{tipo_nome}.{nome}' não existe na v0.1",
                      no, nome)
        params, retorno = assinatura
        return self.chama_tipo(no, ("funcao", tuple(params), retorno), args,
                               escopos, ctx, esperado)

def metodos_de(tipo):
    base = {
     "Texto": ["quantidade","está_vazio","aparar","separar","conter",
               "para_octetos","selo"],
     "Octetos": ["quantidade","está_vazio","para_texto","obter",
                 "fatiar","concatenar","acrescentar","repetir",
                 "para_lista","para_hexadecimal","para_inteiro16",
                 "para_inteiro32","para_inteiro64","crc32","adler32",
                 "comprimir","descomprimir","selo"],
     # fatia 15C: cor, gradiente, geometria, tela e ruído
     "Cor": ["sobre","com_alfa","interpolar","para_hexadecimal",
             "misturar","luminância","iridescente","sombrear",
             "para_linear","de_linear"],
     "Mistura": ["nome"],
     "Luz": [],
     "Material": [],
     # fatia 18: construtor nosso
     "Ponto3": ["somar","diferença","distância","interpolar"],
     "Vetor3": ["somar","subtrair","escalar","produto_escalar",
                "produto_vetorial","comprimento","normalizar",
                "refletir"],
     "Textura": [], "Superfície": [], "Forma": ["transformada"],
     "Luz3": [],
     "Câmera": [],
     "Cena": ["com_forma","com_luz","quantidade_formas",
              "quantidade_luzes","renderizar"],
     "Vídeo": ["quantidade_quadros","largura","altura","duração",
               "quadro","para_gif"],
     "Gradiente": ["cor_em","é_radial"],
     "Parada": [],
     "Ponto": ["somar","diferença","distância","interpolar"],
     "Vetor": ["somar","subtrair","escalar","produto_escalar",
               "comprimento","normalizar","girar","ângulo",
               "refletir","perpendicular","produto_cruzado"],
     "Transformação": ["compor","aplicar","aplicar_vetor","inverter"],
     "Imagem": ["largura","altura","quantidade","está_vazio","obter",
                "preencher","ponto","linha","retângulo",
                "retângulo_contorno","círculo","círculo_contorno",
                "elipse","triângulo","polígono","para_grade",
                "para_png","montador","misturar","desfocar",
                "brilho","mapear_tom","vinheta","reduzir",
                "textura_ruído","iluminar_relevo","névoa",
                "sobrepor","texto"],
     "MontadorDeImagem": ["largura","altura","preencher","ponto",
                "linha","retângulo","retângulo_contorno","círculo",
                "círculo_contorno","elipse","triângulo","polígono",
                "camada","congelar"],
     "Ruído": ["valor2d","fbm","semente","gradiente","crista",
               "turbulência","fbm_torcido"],
     "Lista": ["quantidade","está_vazio","primeiro","último","obter",
               "conter","acrescentar","remover","transformar","filtrar",
               "buscar","reduzir","ordenar","juntar","fatiar","inverter",
               "concatenar","definir","inserir","remover_em"],
     "Intervalo": ["início","fim","passo","quantidade","está_vazio",
                   "conter","primeiro","último","para_lista",
                   "transformar","filtrar","reduzir"],
     "Grade": ["largura","altura","quantidade","está_vazio","obter",
               "definir","transformar","vizinhos","para_lista"],
     "Mapa": ["quantidade","está_vazio","obter","conter","definir",
              "remover","chaves","valores"],
     "Conjunto": ["quantidade","está_vazio","conter","acrescentar",
                  "remover","para_lista"],
     "Inteiro": ["para_texto","para_decimal","para_flutuante",
                 "absoluto","sinal","mínimo","máximo","limitar",
                 "módulo_euclidiano",
                 # fatia 15C: bits e selo determinístico
                 "e_bits","ou_bits","ou_exclusivo","inverter_bits",
                 "deslocar_esquerda","deslocar_direita","selo"],
     "Decimal": ["para_texto","para_inteiro","para_percentual",
                 "para_flutuante"],
     "Flutuante": ["para_texto","para_inteiro","para_decimal",
                   "seno","cosseno","tangente","arco_seno",
                   "arco_cosseno","arco_tangente","arco_tangente2",
                   "exponencial","logaritmo","logaritmo10",
                   "logaritmo2","potência","raiz_quadrada",
                   "raiz_cúbica","hipotenusa","absoluto","sinal",
                   "mínimo","máximo","limitar","piso","teto",
                   "arredondar","truncar","fração",
                   "módulo_euclidiano","é_finito","é_infinito",
                   "é_não_número","suavizar"],
     "Lógico": ["para_texto"],
     "Data": ["para_texto","somar","diferença"],
     "Duração": ["em_segundos"],
     # fatia 17: a intérprete
     "BibliotecaEstrangeira": ["declarar","fechar","nome","está_aberta"],
     "FunçãoEstrangeira": ["chamar","nome","assinatura"],
     "ValorEstrangeiro": ["como_inteiro","como_flutuante","como_texto",
               "como_octetos","como_ponteiro","é_nulo","é_ponteiro","selo",
               "ler_inteiro","ler_flutuante","ler_texto","ler_octetos",
               "escrever_inteiro","escrever_octetos","avançar","conteúdo"],
    }
    if tipo[0] == "capacidade":
        return [m for m, cap in METODOS_CAPACIDADE.items() if cap == tipo[1]] + \
               (["restrita_a"] if tipo[1] in ("LeituraDeArquivos",
                "EscritaDeArquivos","Rede","Ambiente") else [])
    return base.get(tipo[0], [])

def assinatura_metodo(tipo, nome):
    """(parâmetros, retorno) ou None. Tipos genéricos viram variáveis
    ligadas ao tipo base concreto quando possível."""
    if nome not in metodos_de(tipo):
        if not (tipo[0] == "Lista" and nome == "juntar"):
            return None
    texto, inteiro, logico = T("Texto"), T("Inteiro"), T("Lógico")
    if tipo[0] == "capacidade":
        cap = tipo[1]
        erro_arq = ("usuario", "ErroDeArquivo")
        tabela = {
         "ler_texto": ([texto], T("Resultado", texto, erro_arq)),
         "ler_octetos": ([texto], T("Resultado", T("Octetos"), erro_arq)),
         "existe": ([texto], logico),
         "listar": ([texto], T("Resultado", T("Lista", texto), erro_arq)),
         "escrever_texto": ([texto, texto],
                            T("Resultado", T("Unidade"), erro_arq)),
         "escrever_octetos": ([texto, T("Octetos")],
                              T("Resultado", T("Unidade"), erro_arq)),
         "apagar": ([texto], T("Resultado", T("Unidade"), erro_arq)),
         "criar_pasta": ([texto], T("Resultado", T("Unidade"), erro_arq)),
         "mudar_nome": ([texto, texto],
                        T("Resultado", T("Unidade"), erro_arq)),
         "buscar_texto": ([texto],
                          T("Resultado", texto, ("usuario","ErroDeRede"))),
         "enviar_texto": ([texto, texto],
                          T("Resultado", texto, ("usuario","ErroDeRede"))),
         "agora": ([], T("Data")), "hoje": ([], T("Data")),
         "flutuante": ([], T("Flutuante")),
         "inteiro_entre": ([inteiro, inteiro],
                           T("Resultado", inteiro, ("usuario","ErroDeConta"))),
         "obter": ([texto], T("Opcional", texto)),
         "registrar": ([texto], T("Unidade")),
         "avisar": ([texto], T("Unidade")),
         "lista": ([], T("Lista", texto)),
         "abrir": ([texto], T("Resultado",
                              T("BibliotecaEstrangeira"),
                              ("usuario", "ErroEstrangeiro"))),
         "restritas_a": ([T("Lista", texto)],
                         ("capacidade", "Estrangeiras")),
         "restritos_ao_vocabulario": (
             [T("Mapa", texto, T("Lista", texto))],
             T("Resultado", T("Lista", texto),
               ("usuario", "ErroDeArgumento"))),
        }
        if nome == "restrita_a":
            param = T("Lista", texto) if cap == "Ambiente" else texto
            return ([param], ("capacidade", cap))
        if nome in ("escolher", "embaralhar"):
            # elemento genérico: resolvido pelo argumento na chamada via var
            elem = var_tipo()
            if nome == "escolher":
                return ([T("Lista", elem)], T("Opcional", elem))
            return ([T("Lista", elem)], T("Lista", elem))
        return tabela.get(nome)
    if tipo == texto:
        return {"quantidade": ([], inteiro), "está_vazio": ([], logico),
                "aparar": ([], texto),
                "separar": ([texto], T("Lista", texto)),
                "conter": ([texto], logico),
                "para_octetos": ([], T("Octetos")),
                "selo": ([], inteiro)}.get(nome)
    if tipo == T("Octetos"):
        erro_texto = ("usuario", "ErroDeTexto")
        return {"quantidade": ([], inteiro),
                "está_vazio": ([], logico),
                "para_texto": ([], T("Resultado", texto, erro_texto)),
                "obter": ([inteiro], T("Opcional", inteiro)),
                "fatiar": ([inteiro, inteiro], T("Octetos")),
                "concatenar": ([T("Octetos")], T("Octetos")),
                "acrescentar": ([inteiro],
                                T("Resultado", T("Octetos"), erro_texto)),
                "repetir": ([inteiro], T("Octetos")),
                "para_lista": ([], T("Lista", inteiro)),
                "para_hexadecimal": ([], texto),
                "para_inteiro16": ([logico], T("Opcional", inteiro)),
                "para_inteiro32": ([logico], T("Opcional", inteiro)),
                "para_inteiro64": ([logico], T("Opcional", inteiro)),
                "crc32": ([], inteiro), "adler32": ([], inteiro),
                "comprimir": ([], T("Octetos")),
                "descomprimir": ([], T("Resultado", T("Octetos"),
                                         ("usuario",
                                          "ErroDeCompressão"))),
                "selo": ([], inteiro)}.get(nome)
    # fatia 15C: métodos de valor de cor/geometria/tela/ruído
    if tipo[0] in ("Cor", "Gradiente", "Ponto", "Vetor",
                   "Transformação", "Imagem", "Ruído", "Mistura",
                   "Luz", "Material", "MontadorDeImagem",
                   "Ponto3", "Vetor3", "Textura", "Superfície",
                   "Forma", "Luz3", "Câmera", "Cena", "Vídeo"):
        flut = T("Flutuante")
        cor, ponto, vetor = T("Cor"), T("Ponto"), T("Vetor")
        imagem = T("Imagem")
        mistura, luz = T("Mistura"), T("Luz")
        material, montador = T("Material"), T("MontadorDeImagem")
        ruido = T("Ruído")
        tabelas = {
         "Cor": {"sobre": ([cor], cor),
                 "com_alfa": ([inteiro], cor),
                 "interpolar": ([cor, flut], cor),
                 "para_hexadecimal": ([], texto),
                 "misturar": ([cor, mistura, flut], cor),
                 "luminância": ([], flut),
                 "iridescente": ([flut, flut], cor),
                 "sombrear": ([vetor, vetor, luz, material], cor),
                 "para_linear": ([], cor),
                 "de_linear": ([], cor)},
         "Mistura": {"nome": ([], texto)},
         "Luz": {},
         "Material": {},
         "Ponto3": {"somar": ([T("Vetor3")], T("Ponto3")),
                    "diferença": ([T("Ponto3")], T("Vetor3")),
                    "distância": ([T("Ponto3")], flut),
                    "interpolar": ([T("Ponto3"), flut], T("Ponto3"))},
         "Vetor3": {"somar": ([T("Vetor3")], T("Vetor3")),
                    "subtrair": ([T("Vetor3")], T("Vetor3")),
                    "escalar": ([flut], T("Vetor3")),
                    "produto_escalar": ([T("Vetor3")], flut),
                    "produto_vetorial": ([T("Vetor3")], T("Vetor3")),
                    "comprimento": ([], flut),
                    "normalizar": ([], T("Vetor3")),
                    "refletir": ([T("Vetor3")], T("Vetor3"))},
         "Textura": {}, "Superfície": {},
         "Forma": {"transformada": (
             [T("Ponto3"), T("Vetor3"), T("Vetor3")], T("Forma"))},
         "Luz3": {}, "Câmera": {},
         "Cena": {"com_forma": ([T("Forma")], T("Cena")),
                  "com_luz": ([T("Luz3")], T("Cena")),
                  "quantidade_formas": ([], inteiro),
                  "quantidade_luzes": ([], inteiro),
                  "renderizar": ([T("Câmera"), inteiro, inteiro,
                                  inteiro], imagem)},
         "Vídeo": {"quantidade_quadros": ([], inteiro),
                   "largura": ([], inteiro),
                   "altura": ([], inteiro),
                   "duração": ([], flut),
                   "quadro": ([inteiro],
                              T("Opcional", imagem)),
                   "para_gif": ([], T("Octetos"))},
         "Gradiente": {"cor_em": ([flut], cor),
                       "é_radial": ([], logico)},
         "Ponto": {"somar": ([vetor], ponto),
                   "diferença": ([ponto], vetor),
                   "distância": ([ponto], flut),
                   "interpolar": ([ponto, flut], ponto)},
         "Vetor": {"somar": ([vetor], vetor),
                   "subtrair": ([vetor], vetor),
                   "escalar": ([flut], vetor),
                   "produto_escalar": ([vetor], flut),
                   "comprimento": ([], flut),
                   "normalizar": ([], vetor),
                   "girar": ([flut], vetor),
                   "ângulo": ([], flut),
                   "refletir": ([vetor], vetor),
                   "perpendicular": ([], vetor),
                   "produto_cruzado": ([vetor], flut)},
         "Transformação": {
                   "compor": ([T("Transformação")],
                              T("Transformação")),
                   "aplicar": ([ponto], ponto),
                   "aplicar_vetor": ([vetor], vetor),
                   "inverter": ([], T("Opcional",
                                      T("Transformação")))},
         "Imagem": {"largura": ([], inteiro),
                    "altura": ([], inteiro),
                    "quantidade": ([], inteiro),
                    "está_vazio": ([], logico),
                    "obter": ([inteiro, inteiro],
                              T("Opcional", cor)),
                    "preencher": ([cor], imagem),
                    "ponto": ([inteiro, inteiro, cor], imagem),
                    "linha": ([ponto, ponto, flut, cor], imagem),
                    "retângulo": ([flut, flut, flut, flut, cor],
                                  imagem),
                    "retângulo_contorno": ([flut, flut, flut, flut,
                                            flut, cor], imagem),
                    "círculo": ([ponto, flut, cor], imagem),
                    "círculo_contorno": ([ponto, flut, flut, cor],
                                         imagem),
                    "elipse": ([ponto, flut, flut, flut, cor],
                               imagem),
                    "triângulo": ([ponto, ponto, ponto, cor],
                                  imagem),
                    "polígono": ([T("Lista", ponto), cor], imagem),
                    "para_grade": ([], T("Grade", cor)),
                    "para_png": ([], T("Octetos")),
                    "montador": ([], montador),
                    "misturar": ([imagem, mistura, flut], imagem),
                    "desfocar": ([flut], imagem),
                    "brilho": ([flut, flut], imagem),
                    "mapear_tom": ([flut, flut, flut], imagem),
                    "vinheta": ([flut, flut], imagem),
                    "reduzir": ([inteiro], imagem),
                    "textura_ruído": ([ruido, flut, cor, cor, flut,
                                       mistura], imagem),
                    "iluminar_relevo": ([ruido, flut, flut, luz],
                                        imagem),
                    "névoa": ([cor, flut, flut], imagem),
                    "sobrepor": ([imagem, inteiro, inteiro, flut],
                                 imagem),
                    "texto": ([texto, inteiro, inteiro, inteiro,
                               cor], imagem)},
         "MontadorDeImagem": {
                    "largura": ([], inteiro),
                    "altura": ([], inteiro),
                    "preencher": ([cor], T("Unidade")),
                    "ponto": ([inteiro, inteiro, cor], T("Unidade")),
                    "linha": ([ponto, ponto, flut, cor], T("Unidade")),
                    "retângulo": ([flut, flut, flut, flut, cor],
                                  T("Unidade")),
                    "retângulo_contorno": ([flut, flut, flut, flut,
                                            flut, cor], T("Unidade")),
                    "círculo": ([ponto, flut, cor], T("Unidade")),
                    "círculo_contorno": ([ponto, flut, flut, cor],
                                         T("Unidade")),
                    "elipse": ([ponto, flut, flut, flut, cor],
                               T("Unidade")),
                    "triângulo": ([ponto, ponto, ponto, cor],
                                  T("Unidade")),
                    "polígono": ([T("Lista", ponto), cor], T("Unidade")),
                    "camada": ([imagem, mistura, flut], T("Unidade")),
                    "congelar": ([], imagem)},
         "Ruído": {"valor2d": ([flut, flut], flut),
                   "fbm": ([flut, flut, inteiro], flut),
                   "semente": ([], inteiro),
                   "gradiente": ([flut, flut, flut], vetor),
                   "crista": ([flut, flut, inteiro], flut),
                   "turbulência": ([flut, flut, inteiro], flut),
                   "fbm_torcido": ([flut, flut, inteiro, flut],
                                   flut)},
        }
        return tabelas[tipo[0]].get(nome)
    if tipo[0] in ("BibliotecaEstrangeira", "FunçãoEstrangeira",
                   "ValorEstrangeiro"):
        erro_est = ("usuario", "ErroEstrangeiro")
        valor_est = T("ValorEstrangeiro")
        tabelas_est = {
         "BibliotecaEstrangeira": {
            "declarar": ([texto, texto],
                         T("Resultado", T("FunçãoEstrangeira"), erro_est)),
            "fechar": ([], T("Unidade")), "nome": ([], texto),
            "está_aberta": ([], logico)},
         "FunçãoEstrangeira": {
            "chamar": ([T("Lista", valor_est)],
                       T("Resultado", valor_est, erro_est)),
            "nome": ([], texto), "assinatura": ([], texto)},
         "ValorEstrangeiro": {
            "como_inteiro": ([], T("Opcional", inteiro)),
            "como_flutuante": ([], T("Opcional", T("Flutuante"))),
            "como_texto": ([], T("Opcional", texto)),
            "como_octetos": ([], T("Opcional", T("Octetos"))),
            "como_ponteiro": ([], T("Opcional", valor_est)),
            "é_nulo": ([], logico), "é_ponteiro": ([], logico),
            "selo": ([], inteiro),
            "ler_inteiro": ([inteiro, inteiro],
                            T("Resultado", inteiro, erro_est)),
            "ler_flutuante": ([inteiro],
                              T("Resultado", T("Flutuante"), erro_est)),
            "ler_texto": ([inteiro],
                          T("Resultado", texto, erro_est)),
            "ler_octetos": ([inteiro, inteiro],
                            T("Resultado", T("Octetos"), erro_est)),
            "escrever_inteiro": ([inteiro, inteiro, inteiro],
                                 T("Resultado", T("Unidade"), erro_est)),
            "escrever_octetos": ([inteiro, T("Octetos")],
                                 T("Resultado", T("Unidade"), erro_est)),
            "avançar": ([inteiro],
                        T("Resultado", valor_est, erro_est)),
            "conteúdo": ([], T("Resultado", valor_est, erro_est))},
        }
        return tabelas_est[tipo[0]].get(nome)
    if tipo[0] == "Lista":
        elem = tipo[1]; u = var_tipo()
        tabela = {
         "quantidade": ([], inteiro), "está_vazio": ([], logico),
         "primeiro": ([], T("Opcional", elem)),
         "último": ([], T("Opcional", elem)),
         "obter": ([inteiro], T("Opcional", elem)),
         "conter": ([elem], logico),
         "acrescentar": ([elem], T("Lista", elem)),
         "remover": ([elem], T("Lista", elem)),
         "transformar": ([("funcao", (elem,), u)], T("Lista", u)),
         "filtrar": ([("funcao", (elem,), logico)], T("Lista", elem)),
         "buscar": ([("funcao", (elem,), logico)], T("Opcional", elem)),
         "reduzir": ([u, ("funcao", (u, elem), u)], u),
         "ordenar": ([], T("Lista", elem)),
         # fatia 15B: posição que pode faltar devolve Opcional,
         # como obter; fatiar prende os índices à lista
         "fatiar": ([inteiro, inteiro], T("Lista", elem)),
         "inverter": ([], T("Lista", elem)),
         "concatenar": ([T("Lista", elem)], T("Lista", elem)),
         "definir": ([inteiro, elem],
                     T("Opcional", T("Lista", elem))),
         "inserir": ([inteiro, elem],
                     T("Opcional", T("Lista", elem))),
         "remover_em": ([inteiro], T("Opcional", T("Lista", elem))),
        }
        if nome == "juntar":
            if resolve(elem, {}) != texto: return None
            return ([texto], texto)
        return tabela.get(nome)
    if tipo == T("Intervalo"):
        u = var_tipo()
        return {"início": ([], inteiro), "fim": ([], inteiro),
                "passo": ([], inteiro),
                "quantidade": ([], inteiro),
                "está_vazio": ([], logico),
                "conter": ([inteiro], logico),
                "primeiro": ([], T("Opcional", inteiro)),
                "último": ([], T("Opcional", inteiro)),
                "para_lista": ([], T("Lista", inteiro)),
                "transformar": ([("funcao", (inteiro,), u)],
                                T("Lista", u)),
                "filtrar": ([("funcao", (inteiro,), logico)],
                            T("Lista", inteiro)),
                "reduzir": ([u, ("funcao", (u, inteiro), u)], u),
                }.get(nome)
    if tipo[0] == "Grade":
        elem = tipo[1]; u = var_tipo()
        return {"largura": ([], inteiro), "altura": ([], inteiro),
                "quantidade": ([], inteiro),
                "está_vazio": ([], logico),
                "obter": ([inteiro, inteiro], T("Opcional", elem)),
                "definir": ([inteiro, inteiro, elem],
                            T("Opcional", T("Grade", elem))),
                "transformar": ([("funcao", (elem,), u)],
                                T("Grade", u)),
                "vizinhos": ([inteiro, inteiro], T("Lista", elem)),
                "para_lista": ([], T("Lista", elem)),
                }.get(nome)
    if tipo[0] == "Mapa":
        chave, valor = tipo[1], tipo[2]
        return {"quantidade": ([], inteiro), "está_vazio": ([], logico),
                "obter": ([chave], T("Opcional", valor)),
                "conter": ([chave], logico),
                "definir": ([chave, valor], T("Mapa", chave, valor)),
                "remover": ([chave], T("Mapa", chave, valor)),
                "chaves": ([], T("Lista", chave)),
                "valores": ([], T("Lista", valor))}.get(nome)
    if tipo[0] == "Conjunto":
        elem = tipo[1]
        return {"quantidade": ([], inteiro), "está_vazio": ([], logico),
                "conter": ([elem], logico),
                "acrescentar": ([elem], T("Conjunto", elem)),
                "remover": ([elem], T("Conjunto", elem)),
                "para_lista": ([], T("Lista", elem))}.get(nome)
    if tipo == inteiro:
        return {"para_texto": ([], texto),
                "para_decimal": ([], T("Decimal")),
                "para_flutuante": ([], T("Flutuante")),
                "absoluto": ([], inteiro), "sinal": ([], inteiro),
                "mínimo": ([inteiro], inteiro),
                "máximo": ([inteiro], inteiro),
                "limitar": ([inteiro, inteiro], inteiro),
                "módulo_euclidiano": ([inteiro], inteiro),
                "e_bits": ([inteiro], inteiro),
                "ou_bits": ([inteiro], inteiro),
                "ou_exclusivo": ([inteiro], inteiro),
                "inverter_bits": ([], inteiro),
                "deslocar_esquerda": ([inteiro], inteiro),
                "deslocar_direita": ([inteiro], inteiro),
                "selo": ([], inteiro)}.get(nome)
    if tipo == T("Decimal"):
        return {"para_texto": ([], texto),
                "para_percentual": ([], texto),
                "para_flutuante": ([], T("Flutuante")),
                "para_inteiro": ([], T("Resultado", inteiro,
                                       ("usuario","ErroDeConta")))}.get(nome)
    if tipo == T("Flutuante"):
        flut = T("Flutuante")
        erro_conta = ("usuario", "ErroDeConta")
        tabela = {"para_texto": ([], texto),
                  "para_inteiro": ([], T("Resultado", inteiro,
                                         erro_conta)),
                  "para_decimal": ([], T("Resultado", T("Decimal"),
                                         erro_conta)),
                  "absoluto": ([], flut), "sinal": ([], flut),
                  "mínimo": ([flut], flut), "máximo": ([flut], flut),
                  "limitar": ([flut, flut], flut),
                  "módulo_euclidiano": ([flut], flut),
                  "arco_tangente2": ([flut], flut),
                  "potência": ([flut], flut),
                  "hipotenusa": ([flut], flut),
                  "é_finito": ([], logico),
                  "é_infinito": ([], logico),
                  "é_não_número": ([], logico),
                  "suavizar": ([], flut)}
        for simples in ("seno","cosseno","tangente","arco_seno",
                        "arco_cosseno","arco_tangente","exponencial",
                        "logaritmo","logaritmo10","logaritmo2",
                        "raiz_quadrada","raiz_cúbica","piso","teto",
                        "arredondar","truncar","fração"):
            tabela[simples] = ([], flut)
        return tabela.get(nome)
    if tipo == logico:
        return {"para_texto": ([], texto)}.get(nome)
    if tipo == T("Data"):
        return {"para_texto": ([], texto),
                "somar": ([T("Duração")], T("Data")),
                "diferença": ([T("Data")], T("Duração"))}.get(nome)
    if tipo == T("Duração"):
        return {"em_segundos": ([], inteiro)}.get(nome)
    return None

def assinatura_de_tipo(tipo_nome, nome, esperado, subst):
    texto, inteiro = T("Texto"), T("Inteiro")
    erro_analise = ("usuario", "ErroDeAnálise")
    tabela = {
     ("Inteiro","analisar"): ([texto], T("Resultado", inteiro, erro_analise)),
     ("Decimal","analisar"): ([texto], T("Resultado", T("Decimal"), erro_analise)),
     ("Flutuante","analisar"): ([texto], T("Resultado", T("Flutuante"), erro_analise)),
     ("Flutuante","pi"): ([], T("Flutuante")),
     ("Flutuante","tau"): ([], T("Flutuante")),
     ("Flutuante","e"): ([], T("Flutuante")),
     ("Flutuante","proporção_áurea"): ([], T("Flutuante")),
     ("Flutuante","infinito"): ([], T("Flutuante")),
     ("Flutuante","não_número"): ([], T("Flutuante")),
     ("Flutuante","interpolar"): ([T("Flutuante")] * 3, T("Flutuante")),
     ("Flutuante","passo_suave"): ([T("Flutuante")] * 3, T("Flutuante")),
     ("Data","analisar"): ([texto], T("Resultado", T("Data"), erro_analise)),
     ("Duração","de_segundos"): ([inteiro], T("Duração")),
     ("Duração","de_minutos"): ([inteiro], T("Duração")),
     ("Duração","de_horas"): ([inteiro], T("Duração")),
    }
    if (tipo_nome, nome) in tabela: return tabela[(tipo_nome, nome)]
    esp = resolve(esperado, subst) if esperado else None
    if tipo_nome == "Lista" and nome == "vazia":
        elem = esp[1] if esp and esp[0] == "Lista" else var_tipo()
        return ([], T("Lista", elem))
    if tipo_nome == "Mapa" and nome == "vazio":
        chave = esp[1] if esp and esp[0] == "Mapa" else var_tipo()
        valor = esp[2] if esp and esp[0] == "Mapa" else var_tipo()
        return ([], T("Mapa", chave, valor))
    if tipo_nome == "Conjunto" and nome == "vazio":
        elem = esp[1] if esp and esp[0] == "Conjunto" else var_tipo()
        return ([], T("Conjunto", elem))
    if tipo_nome == "Conjunto" and nome == "de":
        elem = var_tipo()
        return ([T("Lista", elem)], T("Conjunto", elem))
    # fatia 15B: construtores de Intervalo, Lista e Grade
    if tipo_nome == "Intervalo" and nome == "de":
        return ([inteiro, inteiro], T("Intervalo"))
    if tipo_nome == "Intervalo" and nome == "com_passo":
        return ([inteiro, inteiro, inteiro], T("Intervalo"))
    if tipo_nome == "Lista" and nome == "gerar":
        elem = esp[1] if esp and esp[0] == "Lista" else var_tipo()
        return ([inteiro, ("funcao", (inteiro,), elem)],
                T("Lista", elem))
    if tipo_nome == "Lista" and nome == "repetir":
        elem = esp[1] if esp and esp[0] == "Lista" else var_tipo()
        return ([elem, inteiro], T("Lista", elem))
    if tipo_nome == "Grade" and nome == "criar":
        elem = esp[1] if esp and esp[0] == "Grade" else var_tipo()
        return ([inteiro, inteiro, elem], T("Grade", elem))
    if tipo_nome == "Grade" and nome == "gerar":
        elem = esp[1] if esp and esp[0] == "Grade" else var_tipo()
        return ([inteiro, inteiro,
                 ("funcao", (inteiro, inteiro), elem)],
                T("Grade", elem))
    if tipo_nome == "Octetos" and nome == "de":
        return ([T("Lista", inteiro)],
                T("Resultado", T("Octetos"), ("usuario", "ErroDeTexto")))
    # fatia 15C: construtores do núcleo de arte
    flut, cor, ponto = T("Flutuante"), T("Cor"), T("Ponto")
    vetor, logico = T("Vetor"), T("Lógico")
    construtores = {
     ("Cor", "rgba"): ([inteiro] * 4, cor),
     ("Cor", "rgb"): ([inteiro] * 3, cor),
     ("Cor", "de_hexadecimal"): (
         [texto], T("Resultado", cor, erro_analise)),
     ("Gradiente", "linear"): ([cor, cor], T("Gradiente")),
     ("Gradiente", "radial"): ([cor, cor], T("Gradiente")),
     ("Gradiente", "de_paradas"): (
         [T("Lista", T("Parada"))], T("Gradiente")),
     ("Parada", "de"): ([flut, cor], T("Parada")),
     ("Ponto", "de"): ([flut, flut], ponto),
     ("Ponto", "origem"): ([], ponto),
     ("Vetor", "de"): ([flut, flut], vetor),
     ("Vetor", "zero"): ([], vetor),
     ("Transformação", "identidade"): ([], T("Transformação")),
     ("Transformação", "transladar"): ([flut, flut],
                                       T("Transformação")),
     ("Transformação", "girar"): ([flut], T("Transformação")),
     ("Transformação", "escalar"): ([flut, flut],
                                    T("Transformação")),
     ("Transformação", "cisalhar"): ([flut, flut],
                                     T("Transformação")),
     ("Imagem", "criar"): ([inteiro, inteiro, cor], T("Imagem")),
     ("Imagem", "de_grade"): ([T("Grade", cor)], T("Imagem")),
     ("Ruído", "com_semente"): ([inteiro], T("Ruído")),
     ("Mistura", "normal"): ([], T("Mistura")),
     ("Mistura", "multiplicar"): ([], T("Mistura")),
     ("Mistura", "tela"): ([], T("Mistura")),
     ("Mistura", "sobrepor"): ([], T("Mistura")),
     ("Mistura", "luz_suave"): ([], T("Mistura")),
     ("Mistura", "adicionar"): ([], T("Mistura")),
     ("Mistura", "escurecer"): ([], T("Mistura")),
     ("Mistura", "clarear"): ([], T("Mistura")),
     ("Mistura", "diferença"): ([], T("Mistura")),
     ("Luz", "direcional"): ([vetor, cor, flut], T("Luz")),
     ("Material", "de"): ([cor, flut, flut, flut, flut],
                          T("Material")),
     # fatia 19: material físico das imagens de referência
     ("Material", "físico"): ([cor, flut, flut, flut, flut, flut,
                               flut, flut], T("Material")),
     ("Material", "vidro"): ([cor], T("Material")),
     ("Material", "pele"): ([cor], T("Material")),
     ("Material", "cabelo"): ([cor], T("Material")),
     ("Material", "tecido"): ([cor], T("Material")),
     ("Material", "metal_gasto"): ([cor], T("Material")),
     # fatia 18: construtor nosso
     ("Ponto3", "de"): ([flut, flut, flut], T("Ponto3")),
     ("Ponto3", "origem"): ([], T("Ponto3")),
     ("Vetor3", "de"): ([flut, flut, flut], T("Vetor3")),
     ("Vetor3", "zero"): ([], T("Vetor3")),
     ("Textura", "lisa"): ([cor], T("Textura")),
     ("Textura", "xadrez"): ([cor, cor, flut], T("Textura")),
     ("Textura", "listras"): ([cor, cor, flut], T("Textura")),
     ("Textura", "ruído"): ([T("Ruído"), cor, cor, flut],
                            T("Textura")),
     ("Textura", "pontos"): ([cor, cor, flut], T("Textura")),
     ("Superfície", "de"): ([T("Material"), T("Textura")],
                            T("Superfície")),
     ("Forma", "esfera"): ([T("Ponto3"), flut, T("Superfície")],
                           T("Forma")),
     ("Forma", "elipsoide"): ([T("Ponto3"), T("Vetor3"),
                               T("Superfície")], T("Forma")),
     ("Forma", "caixa"): ([T("Ponto3"), T("Vetor3"),
                           T("Superfície")], T("Forma")),
     ("Forma", "plano"): ([T("Ponto3"), T("Vetor3"),
                           T("Superfície")], T("Forma")),
     ("Forma", "cilindro"): ([T("Ponto3"), T("Vetor3"), flut,
                              flut, T("Superfície")], T("Forma")),
     ("Forma", "triângulo"): ([T("Ponto3"), T("Ponto3"),
                               T("Ponto3"), T("Superfície")],
                              T("Forma")),
     # fatia 19: malha e objeto reutilizável das imagens de referência
     ("Forma", "malha"): ([T("Lista", T("Ponto3")),
                            T("Lista", inteiro),
                            T("Superfície")], T("Forma")),
     ("Forma", "grupo"): ([T("Lista", T("Forma"))], T("Forma")),
     ("Luz3", "pontual"): ([T("Ponto3"), cor, flut], T("Luz3")),
     ("Luz3", "direcional"): ([T("Vetor3"), cor, flut], T("Luz3")),
     ("Luz3", "ambiente"): ([cor, flut], T("Luz3")),
     ("Luz3", "área"): ([T("Ponto3"), cor, flut, flut],
                         T("Luz3")),
     ("Câmera", "de"): ([T("Ponto3"), T("Ponto3"), T("Vetor3"),
                         flut], T("Câmera")),
     ("Câmera", "fotográfica"): ([T("Ponto3"), T("Ponto3"),
                                   T("Vetor3"), flut, flut, flut],
                                  T("Câmera")),
     ("Cena", "de"): ([cor], T("Cena")),
     ("Vídeo", "de"): ([T("Lista", T("Imagem")), inteiro],
                       T("Vídeo")),
     ("Octetos", "de_inteiro16"): ([inteiro, logico], T("Octetos")),
     ("Octetos", "de_inteiro32"): ([inteiro, logico], T("Octetos")),
     ("Octetos", "de_inteiro64"): ([inteiro, logico], T("Octetos")),
     ("Octetos", "de_hexadecimal"): (
         [texto], T("Resultado", T("Octetos"), erro_analise)),
    }
    if (tipo_nome, nome) in construtores:
        return construtores[(tipo_nome, nome)]
    if tipo_nome == "ValorEstrangeiro":
        valor_est = T("ValorEstrangeiro")
        return {"de_inteiro": ([inteiro], valor_est),
                "de_flutuante": ([T("Flutuante")], valor_est),
                "de_texto": ([texto], valor_est),
                "de_octetos": ([T("Octetos")], valor_est),
                "nulo": ([], valor_est), "unidade": ([], valor_est),
                "célula": ([], valor_est),
                "memória": ([inteiro], valor_est)}.get(nome)
    return None


# ---------------- fluência na raiz: vocabulário embutido (fatia 7) ----
# O compilador consulta o mapa do dicionário (dicionario/mapa.db) e
# embute só a seção conjunta dos termos declarados pelo programa:
# termo canônico, abreviações/acrônimos declarados e sinônimos do
# tesauro do sentido ancorado. Sentido ancorado: grupo de sinônimos
# só entra se contém uma forma declarada além do termo — tesauro é
# polissêmico (entrada também é porta) e fluência sem contexto
# canonicalizaria errado; a declaração do programa é o contexto.
# Dicionário inteiro nunca entra no executável.
def _normaliza_termo(texto):
    return sem_acento(texto.strip().lower())

def _caminho_mapa():
    candidatos = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "dicionario", "mapa.db"),
        os.path.join(os.getcwd(), "dicionario", "mapa.db"),
    ]
    for caminho in candidatos:
        if os.path.exists(caminho):
            return caminho
    return None

def secao_vocabulario(vocabulario):
    """Seção conjunta embutível: lista de (forma_normalizada,
    canônico, origem) ordenada, mais tamanho medido em bytes do
    JSON compacto da seção. vocabulario: {canônico: [formas]}."""
    sinonimos = {termo: set() for termo in vocabulario}
    mapa = _caminho_mapa()
    if mapa is None:
        # sem o mapa completo, a seção de exemplos do pacote
        # aberto sustenta os termos declarados nos exemplos
        for base in (os.path.dirname(os.path.abspath(__file__)),
                     os.getcwd()):
            candidato = os.path.join(
                base, "..", "dicionario",
                "sinonimos-exemplos.json") if base.endswith(
                    "aprumo") else os.path.join(
                        base, "dicionario",
                        "sinonimos-exemplos.json")
            if os.path.exists(candidato):
                try:
                    with open(candidato, encoding="utf-8") as f:
                        grupos = json.load(f).get("grupos", {})
                    for termo, formas in vocabulario.items():
                        ancoras = {_normaliza_termo(f)
                                   for f in formas}
                        for grupo in grupos.get(termo, []):
                            palavras = [p.strip() for p in
                                        grupo.split(",")
                                        if p.strip() and
                                        " " not in p.strip()]
                            if ancoras & {_normaliza_termo(p)
                                          for p in palavras}:
                                sinonimos[termo].update(palavras)
                except (OSError, ValueError):
                    pass
                break
    if mapa is not None:
        try:
            conexao = sqlite3.connect(f"file:{mapa}?mode=ro", uri=True)
            try:
                for termo, formas in vocabulario.items():
                    ancoras = {_normaliza_termo(f) for f in formas}
                    if not ancoras:
                        continue
                    for (grupo,) in conexao.execute(
                            "select grupo from sinonimos where palavra = ?",
                            (termo,)):
                        palavras = [p.strip() for p in grupo.split(",")
                                    if p.strip() and " " not in p.strip()]
                        if ancoras & {_normaliza_termo(p) for p in palavras}:
                            sinonimos[termo].update(palavras)
            finally:
                conexao.close()
        except sqlite3.Error:
            pass
    entradas = []
    for termo, formas in vocabulario.items():
        entradas.append((_normaliza_termo(termo), termo, "termo"))
        for forma in formas:
            entradas.append((_normaliza_termo(forma), termo, "declarada"))
        for sinonimo in sorted(sinonimos[termo]):
            if _normaliza_termo(sinonimo) != _normaliza_termo(termo):
                entradas.append((_normaliza_termo(sinonimo), termo,
                                 "sinônimo"))
    # dedup mantendo a origem mais forte (termo > declarada > sinônimo)
    forca = {"termo": 0, "declarada": 1, "sinônimo": 2}
    melhores = {}
    for forma, termo, origem in entradas:
        chave = (forma, termo)
        if chave not in melhores or forca[origem] < forca[melhores[chave][2]]:
            melhores[chave] = (forma, termo, origem)
    secao = sorted(melhores.values())
    tamanho = len(json.dumps(secao, ensure_ascii=False,
                             separators=(",", ":")).encode("utf-8"))
    return secao, tamanho

def _distancia(a, b):
    if a == b:
        return 0
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1,
                             anterior[j - 1] + (ca != cb)))
        anterior = atual
    return anterior[-1]

def _canonicaliza_termo(digitado, secao):
    """(canônico, None) ou (None, (tipo_erro, detalhe)).
    Exato sem acento/caixa vence; abreviação é prefixo único de
    forma declarada/termo com pelo menos 3 letras; ambiguidade é
    erro nomeado, nunca chute; fora é recusa com sugestão."""
    alvo = _normaliza_termo(digitado)
    exatos = sorted({termo for forma, termo, _ in secao if forma == alvo})
    if len(exatos) == 1:
        return exatos[0], None
    if len(exatos) > 1:
        return None, ("Ambíguo", " ou ".join(exatos))
    if len(alvo) >= 3:
        prefixos = sorted({termo for forma, termo, origem in secao
                           if origem != "sinônimo"
                           and forma.startswith(alvo)
                           and forma != alvo})
        if len(prefixos) == 1:
            return prefixos[0], None
        if len(prefixos) > 1:
            return None, ("Ambíguo", " ou ".join(prefixos))
    # sugestão: menor distância entre termos canônicos, desempate
    # alfabético; só sugere se perto o bastante para ser a intenção
    canonicos = sorted({termo for _, termo, _ in secao})
    melhor, melhor_distancia = "", None
    for termo in canonicos:
        distancia = _distancia(alvo, _normaliza_termo(termo))
        if melhor_distancia is None or distancia < melhor_distancia:
            melhor, melhor_distancia = termo, distancia
    if melhor_distancia is not None and \
            melhor_distancia <= max(2, len(alvo) // 3):
        return None, ("ForaDoVocabulário", melhor)
    return None, ("ForaDoVocabulário", "")

def restringir_argumentos(argumentos, vocabulario):
    """Canonicaliza a lista digitada contra o vocabulário declarado.
    Argumento chave=valor canonicaliza a chave; o valor só
    canonicaliza se ele mesmo é termo do vocabulário (cliente=
    parceiro), número e texto livre passam intactos
    (desconto=10%). Devolve Resultado<Lista<Texto>,
    ErroDeArgumento> como variante."""
    secao, _tamanho = secao_vocabulario(vocabulario)
    saida = []
    for argumento in argumentos:
        if "=" in argumento:
            chave, valor = argumento.split("=", 1)
            canonica, falha = _canonicaliza_termo(chave, secao)
            if falha is not None:
                return erro_v(variante("ErroDeArgumento", falha[0],
                                       chave, falha[1]))
            valor_canonico, falha_valor = _canonicaliza_termo(valor, secao)
            if falha_valor is not None and falha_valor[0] == "Ambíguo":
                return erro_v(variante("ErroDeArgumento", "Ambíguo",
                                       valor, falha_valor[1]))
            saida.append(canonica + "=" +
                         (valor_canonico if valor_canonico else valor))
        else:
            canonico, falha = _canonicaliza_termo(argumento, secao)
            if falha is not None:
                return erro_v(variante("ErroDeArgumento", falha[0],
                                       argumento, falha[1]))
            saida.append(canonico)
    return certo(tuple(saida))

# ---------------- Decimal: analisar como a pessoa fala (fatia 7) ----
class _AnaliseFalha(Exception):
    def __init__(self, variante_nome):
        self.variante_nome = variante_nome

def _decimal_nucleo(texto, moeda=False):
    """Núcleo numérico digitado: vírgula brasileira com milhar de
    ponto, ponto decimal, ou sublinhado do literal (19_90)."""
    if "_" in texto:
        if texto.count("_") != 1:
            raise _AnaliseFalha("FormatoInválido")
        inteiro, fracao = texto.split("_")
        sinal = ""
        if inteiro[:1] in ("+", "-"):
            sinal, inteiro = inteiro[0], inteiro[1:]
        grupos = inteiro.split(".")
        if not fracao.isdigit() or not inteiro or \
                not all(g.isdigit() for g in grupos) or \
                (len(grupos) > 1 and (not 1 <= len(grupos[0]) <= 3 or
                 any(len(g) != 3 for g in grupos[1:]))):
            raise _AnaliseFalha("FormatoInválido")
        return Decimal(sinal + inteiro.replace(".", "") + "." + fracao)
    if moeda and re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+(,\d*)?", texto):
        return Decimal(texto.replace(".", "").replace(",", "."))
    if "," in texto:
        if not re.fullmatch(r"[+-]?(\d{1,3}(\.\d{3})+|\d+)(,\d*)?",
                            texto):
            raise _AnaliseFalha("FormatoInválido")
        return Decimal(texto.replace(".", "").replace(",", "."))
    if not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)", texto):
        raise _AnaliseFalha("FormatoInválido")
    return Decimal(texto)

def analisar_decimal(texto):
    """Decimal.analisar falando português: 10% (dividido por 100),
    R$ 1.500, 64 milhões, 1,5 bilhões, 10 por cento — além das
    formas que já aceitava. Espaço nas pontas continua erro."""
    if texto != texto.strip() or texto == "":
        raise _AnaliseFalha("FormatoInválido")
    trabalho = texto
    percentual = False
    if trabalho.endswith("%"):
        percentual = True
        trabalho = trabalho[:-1].rstrip()
    elif trabalho.lower().endswith(" por cento"):
        percentual = True
        trabalho = trabalho[:-len(" por cento")].rstrip()
    moeda = trabalho.startswith("R$")
    if moeda:
        trabalho = trabalho[2:].lstrip()
        if not trabalho:
            raise _AnaliseFalha("FormatoInválido")
    expoente = 0
    partes = trabalho.rsplit(" ", 1)
    if len(partes) == 2:
        palavra = ESCALAS_SEM_ACENTO.get(partes[1].lower(),
                                         partes[1].lower())
        if palavra in ESCALAS:
            expoente, singular, plural = ESCALAS[palavra]
            mantissa = _decimal_nucleo(partes[0], moeda)
            esperado = singular if 0 < abs(mantissa) <= 1 else plural
            if palavra != esperado:
                raise _AnaliseFalha("FormatoInválido")
            valor = mantissa.scaleb(expoente)
            if percentual:
                valor = valor.scaleb(-2)
            if len(valor.as_tuple().digits) > 38 and \
                    len("".join(str(d) for d in
                                valor.as_tuple().digits).strip("0")) > 38:
                raise _AnaliseFalha("ForaDoIntervalo")
            return valor
    valor = _decimal_nucleo(trabalho, moeda)
    if percentual:
        valor = valor.scaleb(-2)
    significativos = "".join(str(d) for d in
                             valor.as_tuple().digits).strip("0")
    if len(significativos) > 38:
        raise _AnaliseFalha("ForaDoIntervalo")
    return valor

def decimal_para_percentual(valor):
    """Razão Decimal como percentual falado: 0_10 -> "10%",
    640000 -> "64 milhões por cento" (escala em vez de fileira
    de zeros quando a escrita estoura)."""
    pontos = (valor * 100).normalize()
    texto = format(pontos, "f")
    if abs(pontos) >= 10000:
        escala = _literal_escala(pontos)
        if escala is not None:
            return escala + " por cento"
    inteiro, _, fracao = texto.partition(".")
    sinal = "-" if inteiro.startswith("-") else ""
    inteiro = inteiro.lstrip("-")
    saida = sinal + _milhar(inteiro)
    if fracao:
        saida += "," + fracao
    return saida + "%"

# ---------------- valores e interpretador ----------------
# variante: ("variante", tipo, construtor, args)  registro: ("registro", tipo, dict)
# distinto: ("distinto", tipo, valor)  lista: tuple  mapa: dict  conjunto: frozenset
# fatia 15B: Intervalo e Grade são valores próprios (não tupla, para
# não se confundirem com Lista na leitura do interpretador)
class IntervaloValor:
    """Intervalo de Inteiro: de início até fim exclusivo, de passo
    em passo. Passo zero ou sentido contrário é intervalo vazio,
    sem erro — faixa vazia é valor, não falha."""
    __slots__ = ("inicio", "fim", "passo")
    def __init__(self, inicio, fim, passo=1):
        self.inicio, self.fim, self.passo = inicio, fim, passo
    def quantidade(self):
        if self.passo > 0 and self.inicio < self.fim:
            return (self.fim - self.inicio + self.passo - 1) // self.passo
        if self.passo < 0 and self.inicio > self.fim:
            return (self.inicio - self.fim - self.passo - 1) // (-self.passo)
        return 0
    def valores(self):
        atual = self.inicio
        while (self.passo > 0 and atual < self.fim) or \
                (self.passo < 0 and atual > self.fim):
            yield atual
            atual += self.passo
    def contem(self, valor):
        if self.passo == 0:
            return False
        if self.passo > 0:
            return self.inicio <= valor < self.fim and \
                (valor - self.inicio) % self.passo == 0
        return self.fim < valor <= self.inicio and \
            (self.inicio - valor) % (-self.passo) == 0
    def ultimo(self):
        qtd = self.quantidade()
        if qtd == 0:
            return None
        return self.inicio + (qtd - 1) * self.passo
    def __eq__(self, outro):
        return isinstance(outro, IntervaloValor) and \
            (self.inicio, self.fim, self.passo) == \
            (outro.inicio, outro.fim, outro.passo)
    def __hash__(self):
        return hash(("Intervalo", self.inicio, self.fim, self.passo))

class GradeValor:
    """Grade<T> imutável: largura × altura, dados em ordem de
    leitura (y maior por fora, x por dentro). Dimensão menor ou
    igual a zero normaliza para grade vazia 0×0 na construção."""
    __slots__ = ("largura", "altura", "dados")
    def __init__(self, largura, altura, dados):
        self.largura, self.altura, self.dados = largura, altura, dados
    def dentro(self, x, y):
        return 0 <= x < self.largura and 0 <= y < self.altura
    def em(self, x, y):
        return self.dados[y * self.largura + x]
    def linha(self, y):
        return self.dados[y * self.largura:(y + 1) * self.largura]
    def __eq__(self, outro):
        return isinstance(outro, GradeValor) and \
            self.largura == outro.largura and \
            self.altura == outro.altura and \
            iguais(self.dados, outro.dados)
    def __hash__(self):
        return hash(("Grade", self.largura, self.altura, self.dados))

def _grade_dimensoes(largura, altura):
    """(largura, altura) normalizadas, ou ContaErro se o produto
    estoura Inteiro — contagem nunca volta silenciosa."""
    if largura <= 0 or altura <= 0:
        return 0, 0
    if largura * altura > INT_MAX:
        raise ContaErro("Estouro",
                        "grade com largura × altura além de 64 bits")
    return largura, altura

# ---------------- cor, tela e arquivo (fatia 15C) ----------------
# Canal canônico é Inteiro 0-255 (casa com PNG 8 bits); mistura
# interna em Flutuante, arredondamento meio-para-cima sobre valor
# não-negativo, idêntico nos dois motores. Ângulo é radiano.
# Coordenada de imagem: x para a direita, y para baixo, ponto
# (x, y) cobre [x, x+1) × [y, y+1); forma usa Flutuante e
# antisserrilhamento por cobertura em superamostragem fixa 4×4
# (centros das subamostras), composição alfa sobre o que já está,
# recorte silencioso fora da tela.

def _limita_canal(n):
    return 0 if n < 0 else 255 if n > 255 else n

def _canal_de_flutuante(v):
    # v em [0, 1]; meio-para-cima, determinístico
    return _limita_canal(int(math.floor(v * 255.0 + 0.5)))

def _parte_presas(parte):
    if math.isnan(parte):
        return 0.0
    return 0.0 if parte < 0.0 else 1.0 if parte > 1.0 else parte

class CorValor:
    """Cor RGBA, canais Inteiro 0-255, alfa reto (não
    pré-multiplicado): 255 cheio, 0 transparente."""
    __slots__ = ("vermelho", "verde", "azul", "alfa")
    def __init__(self, vermelho, verde, azul, alfa=255):
        self.vermelho = _limita_canal(vermelho)
        self.verde = _limita_canal(verde)
        self.azul = _limita_canal(azul)
        self.alfa = _limita_canal(alfa)
    def canais(self):
        return (self.vermelho, self.verde, self.azul, self.alfa)
    def sobre(self, fundo):
        af = self.alfa / 255.0
        ab = fundo.alfa / 255.0
        ao = af + ab * (1.0 - af)
        if ao == 0.0:
            return CorValor(0, 0, 0, 0)
        def canal(cf, cb):
            return _canal_de_flutuante(
                (cf / 255.0 * af + cb / 255.0 * ab * (1.0 - af)) / ao)
        return CorValor(canal(self.vermelho, fundo.vermelho),
                        canal(self.verde, fundo.verde),
                        canal(self.azul, fundo.azul),
                        _canal_de_flutuante(ao))
    def interpolar(self, outra, parte):
        parte = _parte_presas(parte)
        def canal(a, b):
            return _limita_canal(int(math.floor(
                a + (b - a) * parte + 0.5)))
        return CorValor(canal(self.vermelho, outra.vermelho),
                        canal(self.verde, outra.verde),
                        canal(self.azul, outra.azul),
                        canal(self.alfa, outra.alfa))
    def __eq__(self, outro):
        return isinstance(outro, CorValor) and \
            self.canais() == outro.canais()
    def __hash__(self):
        return hash(("Cor",) + self.canais())

class ParadaValor:
    __slots__ = ("posição", "cor")
    def __init__(self, posição, cor):
        self.posição, self.cor = posição, cor
    def __eq__(self, outro):
        return isinstance(outro, ParadaValor) and \
            self.posição == outro.posição and self.cor == outro.cor
    def __hash__(self):
        return hash(("Parada", self.posição, self.cor))

class GradienteValor:
    """Gradiente linear ou radial de paradas ordenadas por
    posição presa a [0, 1]; cor_em(parte) interpola entre as
    paradas vizinhas. Radial usa parte = distância ÷ raio,
    calculada por quem desenha."""
    __slots__ = ("radial", "paradas")
    def __init__(self, radial, paradas):
        self.radial = radial
        presas = [ParadaValor(_parte_presas(p.posição), p.cor)
                  for p in paradas]
        # ordenação estável: parada repetida na mesma posição,
        # a última declarada vence no ponto exato
        self.paradas = tuple(sorted(presas, key=lambda p: p.posição))
    def cor_em(self, parte):
        if not self.paradas:
            return CorValor(0, 0, 0, 0)
        parte = _parte_presas(parte)
        if parte < self.paradas[0].posição:
            return self.paradas[0].cor
        if parte >= self.paradas[-1].posição:
            return self.paradas[-1].cor
        for i in range(len(self.paradas) - 1):
            a, b = self.paradas[i], self.paradas[i + 1]
            if a.posição <= parte < b.posição:
                local = (parte - a.posição) / (b.posição - a.posição)
                return a.cor.interpolar(b.cor, local)
        return self.paradas[-1].cor
    def __eq__(self, outro):
        return isinstance(outro, GradienteValor) and \
            self.radial == outro.radial and \
            self.paradas == outro.paradas
    def __hash__(self):
        return hash(("Gradiente", self.radial, self.paradas))

class PontoValor:
    __slots__ = ("x", "y")
    def __init__(self, x, y):
        self.x, self.y = x, y
    def __eq__(self, outro):
        return isinstance(outro, PontoValor) and \
            self.x == outro.x and self.y == outro.y
    def __hash__(self):
        return hash(("Ponto", self.x, self.y))

class VetorValor:
    __slots__ = ("x", "y")
    def __init__(self, x, y):
        self.x, self.y = x, y
    def __eq__(self, outro):
        return isinstance(outro, VetorValor) and \
            self.x == outro.x and self.y == outro.y
    def __hash__(self):
        return hash(("Vetor", self.x, self.y))

class TransformacaoValor:
    """Afim 2D: x' = a·x + b·y + e, y' = c·x + d·y + f.
    compor: a.compor(b) aplica b primeiro, depois a."""
    __slots__ = ("a", "b", "c", "d", "e", "f")
    def __init__(self, a, b, c, d, e, f):
        self.a, self.b, self.c = a, b, c
        self.d, self.e, self.f = d, e, f
    def aplicar(self, ponto):
        return PontoValor(self.a * ponto.x + self.b * ponto.y + self.e,
                          self.c * ponto.x + self.d * ponto.y + self.f)
    def aplicar_vetor(self, vetor):
        return VetorValor(self.a * vetor.x + self.b * vetor.y,
                          self.c * vetor.x + self.d * vetor.y)
    def compor(self, outra):
        return TransformacaoValor(
            self.a * outra.a + self.b * outra.c,
            self.a * outra.b + self.b * outra.d,
            self.c * outra.a + self.d * outra.c,
            self.c * outra.b + self.d * outra.d,
            self.a * outra.e + self.b * outra.f + self.e,
            self.c * outra.e + self.d * outra.f + self.f)
    def __eq__(self, outro):
        return isinstance(outro, TransformacaoValor) and \
            (self.a, self.b, self.c, self.d, self.e, self.f) == \
            (outro.a, outro.b, outro.c, outro.d, outro.e, outro.f)
    def __hash__(self):
        return hash(("Transformação", self.a, self.b, self.c,
                     self.d, self.e, self.f))

class ImagemValor:
    """Grade de Cor RGBA em octetos, ordem de leitura. Desenhar
    devolve imagem nova: copia os octetos uma vez (montador em
    lote) e pinta só a caixa da forma — nunca ponto a ponto com
    cópia por ponto."""
    __slots__ = ("largura", "altura", "dados")
    def __init__(self, largura, altura, dados):
        self.largura, self.altura, self.dados = largura, altura, dados
    def dentro(self, x, y):
        return 0 <= x < self.largura and 0 <= y < self.altura
    def em(self, x, y):
        i = (y * self.largura + x) * 4
        return CorValor(self.dados[i], self.dados[i + 1],
                        self.dados[i + 2], self.dados[i + 3])
    def __eq__(self, outro):
        return isinstance(outro, ImagemValor) and \
            self.largura == outro.largura and \
            self.altura == outro.altura and self.dados == outro.dados
    def __hash__(self):
        return hash(("Imagem", self.largura, self.altura, self.dados))

def _imagem_criar(largura, altura, fundo):
    largura, altura = _grade_dimensoes(largura, altura)
    return ImagemValor(largura, altura,
                       bytes(fundo.canais()) * (largura * altura))

def _pinta_pixel(dados, largura, x, y, cor, cobertura):
    """Composição alfa da cor com cobertura de antisserrilhamento
    (0-1) sobre o pixel já pintado, em flutuante direto."""
    if cobertura <= 0.0 or cor.alfa == 0:
        return
    i = (y * largura + x) * 4
    if cobertura >= 1.0 and cor.alfa == 255:
        dados[i:i + 4] = bytes(cor.canais())
        return
    af = cor.alfa / 255.0 * cobertura
    ab = dados[i + 3] / 255.0
    ao = af + ab * (1.0 - af)
    if ao == 0.0:
        dados[i:i + 4] = b"\x00\x00\x00\x00"
        return
    for canal in range(3):
        cf = cor.canais()[canal] / 255.0
        cb = dados[i + canal] / 255.0
        dados[i + canal] = _canal_de_flutuante(
            (cf * af + cb * ab * (1.0 - af)) / ao)
    dados[i + 3] = _canal_de_flutuante(ao)

def _desenha_forma(imagem, caixa, dentro, cor):
    """caixa = (x0, y0, x1, y1) Flutuante envolvente; dentro(x, y)
    diz se a subamostra está na forma. Cobertura 4×4 fixa."""
    if imagem.largura == 0 or cor.alfa == 0:
        return imagem
    x0, y0, x1, y1 = caixa
    if not all(math.isfinite(v) for v in caixa):
        return imagem
    px0 = max(0, int(math.floor(x0)))
    py0 = max(0, int(math.floor(y0)))
    px1 = min(imagem.largura, int(math.ceil(x1)))
    py1 = min(imagem.altura, int(math.ceil(y1)))
    if px0 >= px1 or py0 >= py1:
        return imagem
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    for py in range(py0, py1):
        for px in range(px0, px1):
            conta = 0
            for sy in range(4):
                y = py + (sy + 0.5) / 4.0
                for sx in range(4):
                    if dentro(px + (sx + 0.5) / 4.0, y):
                        conta += 1
            if conta:
                _pinta_pixel(dados, imagem.largura, px, py, cor,
                             conta / 16.0)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _finito(*valores):
    return all(math.isfinite(v) for v in valores)

# selo determinístico (fatia 15C): finalizador SplitMix64 fixo,
# estável entre motores e versões — mudar é quebrar conformidade
_MASCARA64 = (1 << 64) - 1
def _mistura64(z):
    z &= _MASCARA64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASCARA64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASCARA64
    return z ^ (z >> 31)
def _de64(z):
    z &= _MASCARA64
    return z - (1 << 64) if z >= (1 << 63) else z
def _selo_inteiro(n):
    z = _mistura64((n & _MASCARA64) + 0x9E3779B97F4A7C15)
    return z - (1 << 64) if z >= (1 << 63) else z
def _selo_octetos(dados):
    h = 1469598103934665603
    for b in dados:
        h = ((h ^ b) * 1099511628211) & _MASCARA64
    z = _mistura64(h)
    return z - (1 << 64) if z >= (1 << 63) else z

class RuidoValor:
    """Ruído de valor 2D com semente: grade inteira com hash
    determinístico e interpolação por passo suave; valor2d em
    [-1, 1], fbm soma oitavas normalizada no mesmo intervalo.
    Só conta inteira e flutuante direta, sem transcendente:
    mesmo valor nos dois motores."""
    __slots__ = ("semente",)
    def __init__(self, semente):
        self.semente = semente
    def _celula(self, ix, iy):
        h = (self.semente & _MASCARA64) ^ \
            ((ix & _MASCARA64) * 0x9E3779B97F4A7C15 & _MASCARA64) ^ \
            ((iy & _MASCARA64) * 0xC2B2AE3D27D4EB4F & _MASCARA64)
        return (_mistura64(h) >> 11) * (1.0 / 9007199254740992.0)
    def valor2d(self, x, y):
        if not _finito(x, y) or abs(x) >= 2.0 ** 62 or \
                abs(y) >= 2.0 ** 62:
            return 0.0
        ix, iy = math.floor(x), math.floor(y)
        fx, fy = x - ix, y - iy
        tx = fx * fx * (3.0 - 2.0 * fx)
        ty = fy * fy * (3.0 - 2.0 * fy)
        a = self._celula(ix, iy)
        b = self._celula(ix + 1, iy)
        c = self._celula(ix, iy + 1)
        d = self._celula(ix + 1, iy + 1)
        cima = a + (b - a) * tx
        baixo = c + (d - c) * tx
        return (cima + (baixo - cima) * ty) * 2.0 - 1.0
    def fbm(self, x, y, oitavas):
        if oitavas <= 0:
            return 0.0
        oitavas = min(oitavas, 16)
        soma = 0.0
        amplitude = 1.0
        total = 0.0
        frequencia = 1.0
        for _ in range(oitavas):
            soma += amplitude * self.valor2d(x * frequencia,
                                             y * frequencia)
            total += amplitude
            amplitude *= 0.5
            frequencia *= 2.0
        return soma / total
    def gradiente(self, x, y, escala):
        e = 0.01
        escala = _flut_seguro(escala, 1.0)
        gx = (self.valor2d(x + e, y) - self.valor2d(x - e, y)) / (2.0 * e)
        gy = (self.valor2d(x, y + e) - self.valor2d(x, y - e)) / (2.0 * e)
        return VetorValor(gx * escala, gy * escala)
    def crista(self, x, y, oitavas):
        return (1.0 - abs(self.fbm(x, y, oitavas))) * 2.0 - 1.0
    def turbulencia(self, x, y, oitavas):
        return abs(self.fbm(x, y, oitavas)) * 2.0 - 1.0
    def fbm_torcido(self, x, y, oitavas, torcao):
        torcao = _flut_seguro(torcao)
        qx = self.fbm(x + 5.2, y + 1.3, oitavas)
        qy = self.fbm(x + 8.3, y + 2.8, oitavas)
        return self.fbm(x + torcao * qx, y + torcao * qy, oitavas)
    def __eq__(self, outro):
        return isinstance(outro, RuidoValor) and \
            self.semente == outro.semente
    def __hash__(self):
        return hash(("Ruído", self.semente))

# ---------------- potência e realismo (fatia 16) ----------------
# Mistura é modo fechado por construtor (nunca texto solto);
# Luz.direcional: direção aponta da superfície para a luz.
# Material: rugosidade/metalicidade/relevo/iridescência em
# [0,1] presos na construção. MontadorDeImagem é a exceção
# mutável local declarada: referência copiada compartilha o
# mesmo monte, desenhar pinta no lugar, congelar copia uma vez
# e entrega Imagem imutável (montador segue utilizável).
_MISTURAS = ["normal", "multiplicar", "tela", "sobrepor",
             "luz_suave", "adicionar", "escurecer", "clarear",
             "diferença"]

def _flut_seguro(v, padrao=0.0):
    return v if isinstance(v, float) and math.isfinite(v) else padrao

def _mistura_canal(frente, fundo, modo):
    if modo == 1: return frente * fundo
    if modo == 2: return 1.0 - (1.0 - frente) * (1.0 - fundo)
    if modo == 3:
        return (2.0 * frente * fundo if fundo < 0.5 else
                1.0 - 2.0 * (1.0 - frente) * (1.0 - fundo))
    if modo == 4:
        if frente < 0.5:
            return fundo - (1.0 - 2.0 * frente) * fundo * (1.0 - fundo)
        return fundo + (2.0 * frente - 1.0) * \
            (math.sqrt(fundo) - fundo)
    if modo == 5: return min(1.0, frente + fundo)
    if modo == 6: return min(frente, fundo)
    if modo == 7: return max(frente, fundo)
    if modo == 8: return abs(frente - fundo)
    return frente

class MisturaValor:
    __slots__ = ("modo",)
    def __init__(self, modo): self.modo = modo
    def __eq__(self, outro):
        return isinstance(outro, MisturaValor) and self.modo == outro.modo
    def __hash__(self): return hash(("Mistura", self.modo))

class LuzValor:
    __slots__ = ("direção", "cor", "intensidade")
    def __init__(self, direção, cor, intensidade):
        self.direção, self.cor = direção, cor
        self.intensidade = max(0.0, _flut_seguro(intensidade))
    def __eq__(self, outro):
        return isinstance(outro, LuzValor) and \
            self.direção == outro.direção and self.cor == outro.cor and \
            self.intensidade == outro.intensidade
    def __hash__(self):
        return hash(("Luz", self.direção, self.cor, self.intensidade))

class MaterialValor:
    # fatia 19: transmissão (vidro), subsuperfície (pele) e
    # anisotropia (cabelo, metal escovado) como dado do material
    __slots__ = ("cor_base", "rugosidade", "metalicidade",
                 "relevo", "iridescência", "transmissão",
                 "subsuperfície", "anisotropia")
    def __init__(self, cor_base, rugosidade, metalicidade,
                 relevo, iridescência, transmissão=0.0,
                 subsuperfície=0.0, anisotropia=0.0):
        self.cor_base = cor_base
        self.rugosidade = _parte_presas(rugosidade)
        self.metalicidade = _parte_presas(metalicidade)
        self.relevo = _parte_presas(relevo)
        self.iridescência = _parte_presas(iridescência)
        self.transmissão = _parte_presas(transmissão)
        self.subsuperfície = _parte_presas(subsuperfície)
        self.anisotropia = _parte_presas(anisotropia)
    def __eq__(self, outro):
        return isinstance(outro, MaterialValor) and \
            self.cor_base == outro.cor_base and \
            self.rugosidade == outro.rugosidade and \
            self.metalicidade == outro.metalicidade and \
            self.relevo == outro.relevo and \
            self.iridescência == outro.iridescência and \
            self.transmissão == outro.transmissão and \
            self.subsuperfície == outro.subsuperfície and \
            self.anisotropia == outro.anisotropia
    def __hash__(self):
        return hash(("Material", self.cor_base, self.rugosidade,
                     self.metalicidade, self.relevo,
                     self.iridescência, self.transmissão,
                     self.subsuperfície, self.anisotropia))

class MontadorValor:
    __slots__ = ("largura", "altura", "dados")
    def __init__(self, largura, altura, dados):
        self.largura, self.altura, self.dados = largura, altura, dados
    def __eq__(self, outro):
        return self is outro
    def __hash__(self): return id(self)


# ---------------- construtor nosso (fatia 18) ----------------
# Cena como dado: geometria, superfície (material + textura
# procedural), luz e câmera são valores; renderizar traça raio
# primário, sombra projetada e rebote de reflexo. Mecanismo
# traduzido do código de baixo da imagem realista para a nossa
# língua — independência, não aluguel de produto estrangeiro.
class Ponto3Valor:
    __slots__ = ("x", "y", "z")
    def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z
    def __eq__(self, outro):
        return isinstance(outro, Ponto3Valor) and \
            (self.x, self.y, self.z) == (outro.x, outro.y, outro.z)
    def __hash__(self): return hash(("Ponto3", self.x, self.y, self.z))

class Vetor3Valor:
    __slots__ = ("x", "y", "z")
    def __init__(self, x, y, z): self.x, self.y, self.z = x, y, z
    def __eq__(self, outro):
        return isinstance(outro, Vetor3Valor) and \
            (self.x, self.y, self.z) == (outro.x, outro.y, outro.z)
    def __hash__(self): return hash(("Vetor3", self.x, self.y, self.z))

_TEXTURAS = ["lisa", "xadrez", "listras", "ruído", "pontos"]
class TexturaValor:
    __slots__ = ("modo", "cor1", "cor2", "escala", "semente")
    def __init__(self, modo, cor1, cor2, escala, semente=-1):
        self.modo, self.cor1, self.cor2 = modo, cor1, cor2
        escala = _flut_seguro(escala, 1.0)
        self.escala = escala if escala > 0.0 else 1.0
        self.semente = semente
    def __eq__(self, outro):
        return isinstance(outro, TexturaValor) and \
            (self.modo, self.cor1, self.cor2, self.escala,
             self.semente) == (outro.modo, outro.cor1, outro.cor2,
                               outro.escala, outro.semente)
    def __hash__(self):
        return hash(("Textura", self.modo, self.cor1, self.cor2,
                     self.escala, self.semente))

class SuperficieValor:
    __slots__ = ("material", "textura")
    def __init__(self, material, textura):
        self.material, self.textura = material, textura
    def __eq__(self, outro):
        return isinstance(outro, SuperficieValor) and \
            self.material == outro.material and \
            self.textura == outro.textura
    def __hash__(self):
        return hash(("Superfície", self.material, self.textura))

_FORMAS = ["esfera", "elipsoide", "caixa", "plano", "cilindro",
           "triângulo", "malha", "grupo", "transformada"]
class FormaValor:
    __slots__ = ("tipo", "a", "b", "c", "v", "raio", "altura",
                 "superficie", "filhos", "vertices", "indices",
                 "normais", "rotacao", "escala")
    def __init__(self, tipo, a, b, c, v, raio, altura, superficie,
                 filhos=(), vertices=(), indices=(), normais=(),
                 rotacao=None, escala=None):
        self.tipo, self.a, self.b, self.c, self.v = tipo, a, b, c, v
        self.raio, self.altura = raio, altura
        self.superficie = superficie
        self.filhos, self.vertices = filhos, vertices
        self.indices, self.normais = indices, normais
        self.rotacao, self.escala = rotacao, escala
    def __eq__(self, outro):
        return isinstance(outro, FormaValor) and \
            (self.tipo, self.a, self.b, self.c, self.v, self.raio,
             self.altura, self.superficie, self.filhos,
             self.vertices, self.indices, self.rotacao,
             self.escala) == \
            (outro.tipo, outro.a, outro.b, outro.c, outro.v,
             outro.raio, outro.altura, outro.superficie,
             outro.filhos, outro.vertices, outro.indices,
             outro.rotacao, outro.escala)
    def __hash__(self):
        return hash(("Forma", self.tipo, self.a, self.b, self.c,
                     self.v, self.raio, self.altura, self.superficie,
                     self.filhos, self.vertices, self.indices,
                     self.rotacao, self.escala))

_LUZES3 = ["pontual", "direcional", "ambiente", "área"]
class Luz3Valor:
    __slots__ = ("tipo", "posicao", "direcao", "cor",
                 "intensidade", "raio")
    def __init__(self, tipo, posicao, direcao, cor, intensidade,
                 raio=0.0):
        self.tipo, self.posicao, self.direcao, self.cor = \
            tipo, posicao, direcao, cor
        self.intensidade = max(0.0, _flut_seguro(intensidade))
        raio = _flut_seguro(raio)
        self.raio = raio if raio > 0.0 else 0.0
    def __eq__(self, outro):
        return isinstance(outro, Luz3Valor) and \
            (self.tipo, self.posicao, self.direcao, self.cor,
             self.intensidade, self.raio) == \
            (outro.tipo, outro.posicao, outro.direcao, outro.cor,
             outro.intensidade, outro.raio)
    def __hash__(self):
        return hash(("Luz3", self.tipo, self.posicao, self.direcao,
                     self.cor, self.intensidade, self.raio))

class CameraValor:
    # fatia 19: abertura e foco da câmera fotográfica; zero é
    # câmera de furo, tudo em foco como na fatia 18
    __slots__ = ("posicao", "olhar", "cima", "campo",
                 "abertura", "foco")
    def __init__(self, posicao, olhar, cima, campo,
                 abertura=0.0, foco=0.0):
        self.posicao, self.olhar, self.cima = posicao, olhar, cima
        self.campo = campo
        abertura = _flut_seguro(abertura)
        self.abertura = abertura if abertura > 0.0 else 0.0
        foco = _flut_seguro(foco)
        self.foco = foco if foco > 0.0 else 0.0
    def __eq__(self, outro):
        return isinstance(outro, CameraValor) and \
            (self.posicao, self.olhar, self.cima, self.campo,
             self.abertura, self.foco) == \
            (outro.posicao, outro.olhar, outro.cima, outro.campo,
             outro.abertura, outro.foco)
    def __hash__(self):
        return hash(("Câmera", self.posicao, self.olhar, self.cima,
                     self.campo, self.abertura, self.foco))

class CenaValor:
    __slots__ = ("fundo", "formas", "luzes")
    def __init__(self, fundo, formas=(), luzes=()):
        self.fundo, self.formas, self.luzes = fundo, formas, luzes
    def __eq__(self, outro):
        return isinstance(outro, CenaValor) and \
            self.fundo == outro.fundo and \
            self.formas == outro.formas and self.luzes == outro.luzes
    def __hash__(self):
        return hash(("Cena", self.fundo, self.formas, self.luzes))

class VideoValor:
    # fatia 20: quadros + ritmo como dado; ritmo preso 1-60
    __slots__ = ("quadros", "quadros_por_segundo")
    def __init__(self, quadros, quadros_por_segundo):
        self.quadros = tuple(quadros)
        self.quadros_por_segundo = max(
            1, min(60, quadros_por_segundo))
    @property
    def largura(self):
        return self.quadros[0].largura if self.quadros else 0
    @property
    def altura(self):
        return self.quadros[0].altura if self.quadros else 0
    def __eq__(self, outro):
        return isinstance(outro, VideoValor) and \
            self.quadros == outro.quadros and \
            self.quadros_por_segundo == outro.quadros_por_segundo
    def __hash__(self):
        return hash(("Vídeo", self.quadros,
                     self.quadros_por_segundo))

def _gif_indices(quadro, largura, altura):
    # paleta fixa cubo 3-3-2 + pontilhamento Floyd-Steinberg
    # determinístico, idêntico nos dois motores
    erros = [[0.0, 0.0, 0.0] for _ in range(largura * altura)]
    indices = []
    niveis_rg = [i * 255 // 7 for i in range(8)]
    niveis_b = [i * 255 // 3 for i in range(4)]
    for y in range(altura):
        for x in range(largura):
            cor = quadro.em(x, y) if quadro.dentro(x, y) \
                else CorValor(0, 0, 0)
            erro = erros[y * largura + x]
            valores = [cor.vermelho + erro[0],
                       cor.verde + erro[1],
                       cor.azul + erro[2]]
            ir = min(7, max(0, int(valores[0] / 255.0 * 7.0 + 0.5)))
            ig = min(7, max(0, int(valores[1] / 255.0 * 7.0 + 0.5)))
            ib = min(3, max(0, int(valores[2] / 255.0 * 3.0 + 0.5)))
            indices.append((ir << 5) | (ig << 2) | ib)
            resto = [valores[0] - niveis_rg[ir],
                     valores[1] - niveis_rg[ig],
                     valores[2] - niveis_b[ib]]
            for dx, dy, peso in ((1, 0, 7/16), (-1, 1, 3/16),
                                 (0, 1, 5/16), (1, 1, 1/16)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < largura and ny < altura:
                    alvo = erros[ny * largura + nx]
                    for c in range(3):
                        alvo[c] += resto[c] * peso
    return indices

def _gif_lzw(pixels):
    saida = bytearray()
    acumulador = 0
    bits = 0
    def emite(codigo, tamanho):
        nonlocal acumulador, bits
        acumulador |= codigo << bits
        bits += tamanho
        while bits >= 8:
            saida.append(acumulador & 0xff)
            acumulador >>= 8
            bits -= 8
    tabela = {}
    proximo = 258
    tamanho = 9
    emite(256, tamanho)
    prefixo = pixels[0]
    for pixel in pixels[1:]:
        chave = (prefixo, pixel)
        if chave in tabela:
            prefixo = tabela[chave]
        else:
            emite(prefixo, tamanho)
            if proximo < 4096:
                tabela[chave] = proximo
                proximo += 1
                if proximo - 1 == (1 << tamanho) and tamanho < 12:
                    tamanho += 1
            else:
                emite(256, tamanho)
                tabela = {}
                proximo = 258
                tamanho = 9
            prefixo = pixel
    emite(prefixo, tamanho)
    emite(257, tamanho)
    if bits > 0:
        saida.append(acumulador & 0xff)
    return bytes(saida)

def _video_para_gif(video):
    largura, altura = video.largura, video.altura
    if largura <= 0 or altura <= 0 or not video.quadros:
        largura, altura = 1, 1
    dados = bytearray(b"GIF89a")
    dados += largura.to_bytes(2, "little")
    dados += altura.to_bytes(2, "little")
    dados += bytes([0xf7, 0, 0])
    for i in range(256):
        dados += bytes([((i >> 5) & 7) * 255 // 7,
                        ((i >> 2) & 7) * 255 // 7,
                        (i & 3) * 255 // 3])
    dados += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    atraso = max(2, int(100.0 / video.quadros_por_segundo + 0.5))
    quadros = video.quadros or (ImagemValor(1, 1, bytes(4)),)
    for quadro in quadros:
        dados += b"\x21\xf9\x04\x00"
        dados += atraso.to_bytes(2, "little") + b"\x00\x00"
        dados += b"\x2c" + (0).to_bytes(2, "little") * 2
        dados += largura.to_bytes(2, "little")
        dados += altura.to_bytes(2, "little") + b"\x00"
        dados.append(8)
        comprimido = _gif_lzw(
            _gif_indices(quadro, largura, altura))
        for i in range(0, len(comprimido), 255):
            bloco = comprimido[i:i + 255]
            dados.append(len(bloco))
            dados += bloco
        dados.append(0)
    dados.append(0x3b)
    return bytes(dados)

def _t3(v): return (v.x, v.y, v.z)
def _soma3(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def _sub3(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def _esc3(a, f): return (a[0]*f, a[1]*f, a[2]*f)
def _dot3(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def _cruz3(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])
def _norma3(a): return math.sqrt(_dot3(a, a))
def _normaliza3(a):
    n = _norma3(a)
    if n == 0.0 or not math.isfinite(n):
        return (0.0, 0.0, 0.0)
    return (a[0]/n, a[1]/n, a[2]/n)

def _textura_cor(textura, local):
    lx, ly, lz = local
    e = textura.escala
    if textura.modo == 0:
        return textura.cor1
    if textura.modo == 1:
        soma = math.floor(lx*e) + math.floor(ly*e) + math.floor(lz*e)
        return textura.cor1 if soma % 2 == 0 else textura.cor2
    if textura.modo == 2:
        return textura.cor1 if math.floor(lx*e) % 2 == 0 \
            else textura.cor2
    ruido = RuidoValor(textura.semente)
    if textura.modo == 3:
        n = ruido.fbm(lx*e, (ly+lz)*e, 4)
        return textura.cor1.interpolar(textura.cor2, (n+1.0)*0.5)
    n = ruido.valor2d((lx+lz)*e, ly*e)
    parte = (n - 0.2) / 0.5
    return textura.cor1.interpolar(textura.cor2, parte)

def _forma_intersecao_primitiva(forma, origem, direcao):
    """(t, normal, local) ou None. t é distância ao longo do
    raio unitário; forma inválida não acerta nunca."""
    tipo = forma.tipo
    if tipo == 0:  # esfera
        if not _finito(forma.raio) or forma.raio <= 0.0:
            return None
        centro = _t3(forma.a)
        oc = _sub3(origem, centro)
        b = _dot3(oc, direcao)
        c = _dot3(oc, oc) - forma.raio * forma.raio
        disc = b*b - c
        if disc < 0.0:
            return None
        raiz = math.sqrt(disc)
        t = -b - raiz
        if t <= 1e-4:
            t = -b + raiz
        if t <= 1e-4:
            return None
        p = _soma3(origem, _esc3(direcao, t))
        normal = _esc3(_sub3(p, centro), 1.0/forma.raio)
        return (t, normal, normal)
    if tipo == 1:  # elipsoide
        raios = _t3(forma.v)
        if not _finito(*raios) or min(raios) <= 0.0:
            return None
        centro = _t3(forma.a)
        oc = tuple((origem[i]-centro[i])/raios[i] for i in range(3))
        d = tuple(direcao[i]/raios[i] for i in range(3))
        a = _dot3(d, d); b = _dot3(oc, d); c = _dot3(oc, oc) - 1.0
        disc = b*b - a*c
        if disc < 0.0 or a == 0.0:
            return None
        raiz = math.sqrt(disc)
        t = (-b - raiz)/a
        if t <= 1e-4:
            t = (-b + raiz)/a
        if t <= 1e-4:
            return None
        p = _soma3(origem, _esc3(direcao, t))
        local = tuple((p[i]-centro[i])/raios[i] for i in range(3))
        normal = _normaliza3(tuple(
            (p[i]-centro[i])/(raios[i]*raios[i]) for i in range(3)))
        return (t, normal, local)
    if tipo == 2:  # caixa
        centro = _t3(forma.a); meias = _t3(forma.v)
        if not _finito(*meias) or min(meias) <= 0.0:
            return None
        t_perto, t_longe = -math.inf, math.inf
        eixo_perto, sinal_perto = -1, 0.0
        for i in range(3):
            lo, hi = centro[i]-meias[i], centro[i]+meias[i]
            if abs(direcao[i]) < 1e-12:
                if origem[i] < lo or origem[i] > hi:
                    return None
                continue
            t1 = (lo-origem[i])/direcao[i]
            t2 = (hi-origem[i])/direcao[i]
            sinal = -1.0
            if t1 > t2:
                t1, t2, sinal = t2, t1, 1.0
            if t1 > t_perto:
                t_perto, eixo_perto, sinal_perto = t1, i, sinal
            t_longe = min(t_longe, t2)
            if t_perto > t_longe:
                return None
        t = t_perto if t_perto > 1e-4 else t_longe
        if t <= 1e-4 or eixo_perto < 0:
            return None
        p = _soma3(origem, _esc3(direcao, t))
        normal = [0.0, 0.0, 0.0]
        normal[eixo_perto] = sinal_perto if t == t_perto \
            else -sinal_perto
        return (t, tuple(normal), _sub3(p, centro))
    if tipo == 3:  # plano
        normal = _normaliza3(_t3(forma.v))
        if normal == (0.0, 0.0, 0.0):
            return None
        denom = _dot3(direcao, normal)
        if abs(denom) < 1e-12:
            return None
        t = _dot3(_sub3(_t3(forma.a), origem), normal) / denom
        if t <= 1e-4:
            return None
        p = _soma3(origem, _esc3(direcao, t))
        return (t, normal, _sub3(p, _t3(forma.a)))
    if tipo == 4:  # cilindro finito com tampas
        if not _finito(forma.raio, forma.altura) or \
                forma.raio <= 0.0 or forma.altura <= 0.0:
            return None
        base = _t3(forma.a)
        eixo = _normaliza3(_t3(forma.v))
        if eixo == (0.0, 0.0, 0.0):
            return None
        oc = _sub3(origem, base)
        d_perp = _sub3(direcao, _esc3(eixo, _dot3(direcao, eixo)))
        oc_perp = _sub3(oc, _esc3(eixo, _dot3(oc, eixo)))
        a = _dot3(d_perp, d_perp); b = _dot3(oc_perp, d_perp)
        c = _dot3(oc_perp, oc_perp) - forma.raio*forma.raio
        melhor = None
        disc = b*b - a*c
        if disc >= 0.0 and a > 1e-12:
            raiz = math.sqrt(disc)
            for t in ((-b-raiz)/a, (-b+raiz)/a):
                if t <= 1e-4:
                    continue
                p = _soma3(origem, _esc3(direcao, t))
                h = _dot3(_sub3(p, base), eixo)
                if 0.0 <= h <= forma.altura:
                    radial = _sub3(_sub3(p, base), _esc3(eixo, h))
                    melhor = (t, _normaliza3(radial),
                              (radial[0], h, radial[2]))
                    break
        denom = _dot3(direcao, eixo)
        if abs(denom) > 1e-12:
            for h_tampa, sinal in ((0.0, -1.0),
                                   (forma.altura, 1.0)):
                centro_tampa = _soma3(base, _esc3(eixo, h_tampa))
                t = _dot3(_sub3(centro_tampa, origem), eixo)/denom
                if t <= 1e-4:
                    continue
                p = _soma3(origem, _esc3(direcao, t))
                if _norma3(_sub3(p, centro_tampa)) <= forma.raio:
                    if melhor is None or t < melhor[0]:
                        local = _sub3(p, base)
                        melhor = (t, _esc3(eixo, sinal),
                                  (local[0], h_tampa, local[2]))
        return melhor
    # triângulo (Möller–Trumbore)
    a_p, b_p, c_p = _t3(forma.a), _t3(forma.b), _t3(forma.c)
    e1, e2 = _sub3(b_p, a_p), _sub3(c_p, a_p)
    normal_bruta = _cruz3(e1, e2)
    if _norma3(normal_bruta) == 0.0:
        return None
    pvec = _cruz3(direcao, e2)
    det = _dot3(e1, pvec)
    if abs(det) < 1e-12:
        return None
    inv = 1.0/det
    tvec = _sub3(origem, a_p)
    u = _dot3(tvec, pvec) * inv
    if u < 0.0 or u > 1.0:
        return None
    qvec = _cruz3(tvec, e1)
    v = _dot3(direcao, qvec) * inv
    if v < 0.0 or u + v > 1.0:
        return None
    t = _dot3(e2, qvec) * inv
    if t <= 1e-4:
        return None
    return (t, _normaliza3(normal_bruta), (u, v, 0.0))

# fatia 19: malha, grupo e objeto transformável — o dado que
# sustenta celular, personagem e cena nas imagens de referência,
# explícito na nossa língua em vez de latente nos pesos.
def _malha_normais(vertices, indices):
    """Normal suave por vértice: média das normais de face
    ponderada pela área (o produto vetorial já carrega 2·área).
    Triângulo com índice fora da lista ou degenerado não soma."""
    somas = [[0.0, 0.0, 0.0] for _ in vertices]
    for i in range(0, len(indices) - 2, 3):
        ia, ib, ic = indices[i], indices[i+1], indices[i+2]
        if not (0 <= ia < len(vertices) and
                0 <= ib < len(vertices) and
                0 <= ic < len(vertices)):
            continue
        a = _t3(vertices[ia]); b = _t3(vertices[ib])
        c = _t3(vertices[ic])
        normal = _cruz3(_sub3(b, a), _sub3(c, a))
        for indice in (ia, ib, ic):
            for eixo in range(3):
                somas[indice][eixo] += normal[eixo]
    return tuple(Vetor3Valor(*_normaliza3(tuple(soma)))
                 for soma in somas)

def _gira3(vetor, rotacao):
    """Gira em torno de x, depois y, depois z (radianos)."""
    x, y, z = vetor
    cx, sx = math.cos(rotacao[0]), math.sin(rotacao[0])
    y, z = y*cx - z*sx, y*sx + z*cx
    cy, sy = math.cos(rotacao[1]), math.sin(rotacao[1])
    x, z = x*cy + z*sy, -x*sy + z*cy
    cz, sz = math.cos(rotacao[2]), math.sin(rotacao[2])
    x, y = x*cz - y*sz, x*sz + y*cz
    return (x, y, z)

def _gira3_inverso(vetor, rotacao):
    x, y, z = vetor
    cz, sz = math.cos(rotacao[2]), math.sin(rotacao[2])
    x, y = x*cz + y*sz, -x*sz + y*cz
    cy, sy = math.cos(rotacao[1]), math.sin(rotacao[1])
    x, z = x*cy - z*sy, x*sy + z*cy
    cx, sx = math.cos(rotacao[0]), math.sin(rotacao[0])
    y, z = y*cx + z*sx, -y*sx + z*cx
    return (x, y, z)

def _envolvente(forma):
    """Esfera envolvente (centro, raio) da forma; raio infinito
    é forma sem fronteira (plano). É o atalho que evita testar
    cada triângulo da malha em cada raio."""
    if forma.tipo == 0:
        return (_t3(forma.a), max(0.0, forma.raio))
    if forma.tipo == 1:
        return (_t3(forma.a), max(_t3(forma.v)))
    if forma.tipo == 2:
        return (_t3(forma.a), _norma3(_t3(forma.v)))
    if forma.tipo == 3:
        return ((0.0, 0.0, 0.0), math.inf)
    if forma.tipo == 4:
        eixo = _normaliza3(_t3(forma.v))
        centro = _soma3(_t3(forma.a),
                        _esc3(eixo, forma.altura / 2.0))
        return (centro, math.sqrt(forma.raio ** 2 +
                                  (forma.altura / 2.0) ** 2))
    if forma.tipo == 5:
        pontos = [_t3(forma.a), _t3(forma.b), _t3(forma.c)]
        centro = tuple(sum(p[e] for p in pontos) / 3.0
                       for e in range(3))
        return (centro, max(_norma3(_sub3(p, centro))
                            for p in pontos))
    if forma.tipo in (6, 7):
        return (_t3(forma.a), forma.raio)
    centro_filho, raio_filho = _envolvente(forma.filhos[0]) \
        if forma.filhos else ((0.0, 0.0, 0.0), 0.0)
    if math.isinf(raio_filho):
        return ((0.0, 0.0, 0.0), math.inf)
    escala = _t3(forma.escala)
    centro = _soma3(_t3(forma.a), _gira3(tuple(
        centro_filho[e] * escala[e] for e in range(3)),
        _t3(forma.rotacao)))
    return (centro, raio_filho * max(abs(e) for e in escala))

def _envolvente_malha(vertices):
    if not vertices:
        return (Ponto3Valor(0.0, 0.0, 0.0), 0.0)
    centro = tuple(
        (min(_t3(v)[e] for v in vertices) +
         max(_t3(v)[e] for v in vertices)) / 2.0
        for e in range(3))
    raio = max(_norma3(_sub3(_t3(v), centro)) for v in vertices)
    return (Ponto3Valor(*centro), raio)

def _envolvente_grupo(filhos):
    centro, raio = (0.0, 0.0, 0.0), 0.0
    for filho in filhos:
        centro_filho, raio_filho = _envolvente(filho)
        if math.isinf(raio_filho):
            return (Ponto3Valor(0.0, 0.0, 0.0), math.inf)
        distancia = _norma3(_sub3(centro_filho, centro))
        if distancia + raio_filho <= raio:
            continue
        if raio == 0.0:
            centro, raio = centro_filho, raio_filho
            continue
        novo_raio = (distancia + raio + raio_filho) / 2.0
        parte = (novo_raio - raio) / distancia \
            if distancia > 0.0 else 0.0
        centro = _soma3(centro, _esc3(
            _sub3(centro_filho, centro), parte))
        raio = novo_raio
    return (Ponto3Valor(*centro), raio)

def _forma_intersecao(forma, origem, direcao):
    """(t, normal, local, forma_folha) ou None. A folha é a
    forma que guarda a superfície acertada — grupo e
    transformada devolvem a folha de dentro."""
    if forma.tipo >= 6:
        centro, raio = _envolvente(forma)
        if math.isfinite(raio):
            oc = _sub3(origem, centro)
            b = _dot3(oc, direcao)
            c = _dot3(oc, oc) - raio * raio
            if c > 0.0 and (b > 0.0 or b * b < c):
                return None
    if forma.tipo == 6:  # malha triangular, normal suave
        vertices, indices = forma.vertices, forma.indices
        melhor = None
        for i in range(0, len(indices) - 2, 3):
            ia, ib, ic = indices[i], indices[i+1], indices[i+2]
            if not (0 <= ia < len(vertices) and
                    0 <= ib < len(vertices) and
                    0 <= ic < len(vertices)):
                continue
            a = _t3(vertices[ia]); b = _t3(vertices[ib])
            c = _t3(vertices[ic])
            e1, e2 = _sub3(b, a), _sub3(c, a)
            normal_bruta = _cruz3(e1, e2)
            if _norma3(normal_bruta) == 0.0:
                continue
            pvec = _cruz3(direcao, e2)
            det = _dot3(e1, pvec)
            if abs(det) < 1e-12:
                continue
            inv = 1.0/det
            tvec = _sub3(origem, a)
            u = _dot3(tvec, pvec) * inv
            if u < 0.0 or u > 1.0:
                continue
            qvec = _cruz3(tvec, e1)
            v = _dot3(direcao, qvec) * inv
            if v < 0.0 or u + v > 1.0:
                continue
            t = _dot3(e2, qvec) * inv
            if t <= 1e-4:
                continue
            if melhor is not None and t >= melhor[0]:
                continue
            w = 1.0 - u - v
            normal = _normaliza3(_soma3(
                _esc3(_t3(forma.normais[ia]), w),
                _soma3(_esc3(_t3(forma.normais[ib]), u),
                       _esc3(_t3(forma.normais[ic]), v))))
            if normal == (0.0, 0.0, 0.0):
                normal = _normaliza3(normal_bruta)
            local = _soma3(_esc3(a, w),
                           _soma3(_esc3(b, u), _esc3(c, v)))
            melhor = (t, normal, local, forma)
        return melhor
    if forma.tipo == 7:  # grupo: objeto reutilizável
        melhor = None
        for filho in forma.filhos:
            acerto = _forma_intersecao(filho, origem, direcao)
            if acerto is not None and \
                    (melhor is None or acerto[0] < melhor[0]):
                melhor = acerto
        return melhor
    if forma.tipo == 8:  # transformada: instância do objeto
        if not forma.filhos:
            return None
        posicao = _t3(forma.a)
        rotacao = _t3(forma.rotacao)
        escala = _t3(forma.escala)
        if not _finito(*posicao, *rotacao, *escala) or \
                0.0 in escala:
            return None
        origem_local = tuple(
            componente / escala[eixo] for eixo, componente in
            enumerate(_gira3_inverso(_sub3(origem, posicao),
                                     rotacao)))
        direcao_local = _normaliza3(tuple(
            componente / escala[eixo] for eixo, componente in
            enumerate(_gira3_inverso(direcao, rotacao))))
        if direcao_local == (0.0, 0.0, 0.0):
            return None
        acerto = _forma_intersecao(forma.filhos[0], origem_local,
                                   direcao_local)
        if acerto is None:
            return None
        t_local, normal_local, local, folha = acerto
        ponto_local = _soma3(origem_local,
                             _esc3(direcao_local, t_local))
        ponto = _soma3(posicao, _gira3(tuple(
            ponto_local[eixo] * escala[eixo] for eixo in range(3)),
            rotacao))
        t = _dot3(_sub3(ponto, origem), direcao)
        if t <= 1e-4:
            return None
        normal = _normaliza3(_gira3(tuple(
            normal_local[eixo] / escala[eixo]
            for eixo in range(3)), rotacao))
        if normal == (0.0, 0.0, 0.0):
            return None
        return (t, normal, local, folha)
    acerto = _forma_intersecao_primitiva(forma, origem, direcao)
    if acerto is None:
        return None
    return (acerto[0], acerto[1], acerto[2], forma)

def _cena_acerta(cena, origem, direcao, t_maximo):
    melhor = None
    for forma in cena.formas:
        acerto = _forma_intersecao(forma, origem, direcao)
        if acerto is not None and acerto[0] < t_maximo and \
                (melhor is None or acerto[0] < melhor[0][0]):
            melhor = (acerto, acerto[3])
    return melhor

def _cena_cor(cena, origem, direcao, profundidade):
    """Cor linear aproximada (canais 0..1+) do raio: fundo onde
    não acerta; superfície sombreada com sombra e rebote."""
    acerto = _cena_acerta(cena, origem, direcao, math.inf)
    if acerto is None:
        return tuple(c/255.0 for c in cena.fundo.canais()[:3])
    (t, normal, local, _folha), forma = acerto
    ponto = _soma3(origem, _esc3(direcao, t))
    material = forma.superficie.material
    textura = forma.superficie.textura
    cor_textura = _textura_cor(textura, local)
    albedo = tuple(cor_textura.canais()[i]/255.0 *
                   material.cor_base.canais()[i]/255.0
                   for i in range(3))
    # relevo: gradiente de ruído perturba a normal no plano
    # tangente — casca e pele pegam luz de lado
    if material.relevo > 0.0:
        semente = textura.semente if textura.semente >= 0 else 7
        ruido = RuidoValor(semente)
        grad = ruido.gradiente(ponto[0]*textura.escala,
                               ponto[2]*textura.escala, 1.0)
        ajuda = (0.0, 1.0, 0.0) if abs(normal[1]) < 0.9 \
            else (1.0, 0.0, 0.0)
        tangente = _normaliza3(_cruz3(ajuda, normal))
        bitangente = _cruz3(normal, tangente)
        perturbada = _soma3(normal, _soma3(
            _esc3(tangente, grad.x*material.relevo*0.35),
            _esc3(bitangente, grad.y*material.relevo*0.35)))
        normal = _normaliza3(perturbada)
        if normal == (0.0, 0.0, 0.0):
            normal = (0.0, 1.0, 0.0)
    vista = _esc3(direcao, -1.0)
    ndv = max(0.0, _dot3(normal, vista))
    fresnel = (1.0-ndv) ** 5
    valor = [albedo[i]*0.05 for i in range(3)]
    for luz in cena.luzes:
        cor_luz = tuple(c/255.0 for c in luz.cor.canais()[:3])
        if luz.tipo == 2:  # ambiente
            for i in range(3):
                valor[i] += albedo[i]*cor_luz[i]*luz.intensidade
            continue
        if luz.tipo in (0, 3):  # pontual ou área (janela)
            para_luz = _sub3(_t3(luz.posicao), ponto)
            distancia = _norma3(para_luz)
            if distancia == 0.0:
                continue
            direcao_luz = _esc3(para_luz, 1.0/distancia)
            atenuacao = luz.intensidade / \
                (1.0 + 0.05*distancia*distancia)
            t_sombra = distancia
        else:  # direcional: direção aponta para a luz
            direcao_luz = _normaliza3(_t3(luz.direcao))
            if direcao_luz == (0.0, 0.0, 0.0):
                continue
            atenuacao = luz.intensidade
            t_sombra = math.inf
        ndl = _dot3(normal, direcao_luz)
        difusa = max(0.0, ndl)
        if material.subsuperfície > 0.0:
            # pele e laranja: luz espalha por dentro e vaza
            # pela borda — difusa abraça além do terminador
            abraço = 0.6 * material.subsuperfície
            difusa = max(0.0, (ndl + abraço) / (1.0 + abraço))
        if difusa == 0.0 and material.metalicidade == 0.0 and \
                material.subsuperfície == 0.0:
            continue
        origem_sombra = _soma3(ponto, _esc3(normal, 1e-4))
        if luz.tipo == 3 and luz.raio > 0.0:
            # sombra suave: fração visível da janela amostrada
            # em seis pontos determinísticos da esfera da luz
            visíveis = 0
            for deslocamento in ((1,0,0), (-1,0,0), (0,1,0),
                                 (0,-1,0), (0,0,1), (0,0,-1)):
                alvo = _soma3(_t3(luz.posicao), _esc3(
                    tuple(float(e) for e in deslocamento),
                    luz.raio))
                para_alvo = _sub3(alvo, ponto)
                distância_alvo = _norma3(para_alvo)
                if distância_alvo == 0.0:
                    visíveis += 1
                    continue
                if _cena_acerta(
                        cena, origem_sombra,
                        _esc3(para_alvo, 1.0/distância_alvo),
                        distância_alvo - 1e-4) is None:
                    visíveis += 1
            fração = visíveis / 6.0
            if fração == 0.0:
                continue
            atenuacao *= fração
        elif _cena_acerta(cena, origem_sombra, direcao_luz,
                          t_sombra - 1e-4) is not None:
            continue  # sombra projetada: corpo no caminho da luz
        meio = _normaliza3(_soma3(direcao_luz, vista))
        ndh = max(0.0, _dot3(normal, meio))
        expoente = 8.0 + (1.0-material.rugosidade)**2 * 248.0
        especular = ndh ** expoente * \
            (1.0 - material.rugosidade*0.75)
        if material.anisotropia > 0.0:
            # cabelo e metal escovado: brilho estica ao longo
            # da tangente em vez de ponto redondo
            ajuda = (0.0, 1.0, 0.0) if abs(normal[1]) < 0.9 \
                else (1.0, 0.0, 0.0)
            tangente = _normaliza3(_cruz3(ajuda, normal))
            ao_longo = abs(_dot3(meio, tangente))
            especular *= (1.0 - material.anisotropia * 0.45 +
                          material.anisotropia * ao_longo)
        contra = max(0.0, _dot3(_esc3(direcao_luz, -1.0), vista))
        vazamento = contra ** 3 * material.subsuperfície
        irid = _paleta_iridescente(fresnel*0.7 + difusa*0.3)
        for i in range(3):
            tinta = material.cor_base.canais()[i]/255.0
            espec_tinta = 0.04*(1.0-material.metalicidade) + \
                material.metalicidade*tinta
            valor[i] += albedo[i]*difusa*atenuacao*cor_luz[i]
            valor[i] += especular*atenuacao*cor_luz[i]*espec_tinta
            valor[i] += (irid.canais()[i]/255.0)*fresnel* \
                material.iridescência*0.85*atenuacao
            valor[i] += albedo[i]*vazamento*atenuacao*cor_luz[i]
    # rebote: reflexo encontra o mundo de verdade, até dois saltos
    peso = fresnel*(0.04+material.metalicidade) + \
        (1.0-material.rugosidade)**2 * \
        (0.25 + 0.75*material.metalicidade)
    peso = min(0.9, max(0.0, peso))
    if profundidade < 2 and peso > 0.01:
        refletida = _sub3(direcao,
                          _esc3(normal, 2.0*_dot3(direcao, normal)))
        origem_rebote = _soma3(ponto, _esc3(normal, 1e-4))
        cor_rebote = _cena_cor(cena, origem_rebote,
                               _normaliza3(refletida),
                               profundidade+1)
        for i in range(3):
            tinta = material.cor_base.canais()[i]/255.0
            fator = (1.0-material.metalicidade)*0.25 + \
                material.metalicidade*tinta
            valor[i] += cor_rebote[i]*peso*fator*2.0
    if material.transmissão > 0.0 and profundidade < 2:
        # vidro: raio atravessa dobrando pela lei de Snell,
        # índice 1,5; reflexão total interna vira espelho
        entrando = _dot3(direcao, normal) < 0.0
        normal_vidro = normal if entrando else _esc3(normal, -1.0)
        razão = (1.0/1.5) if entrando else 1.5
        cosseno = -_dot3(direcao, normal_vidro)
        k = 1.0 - razão*razão*(1.0 - cosseno*cosseno)
        if k >= 0.0:
            refratada = _normaliza3(_soma3(
                _esc3(direcao, razão),
                _esc3(normal_vidro,
                      razão*cosseno - math.sqrt(k))))
            origem_vidro = _soma3(ponto,
                                  _esc3(refratada, 1e-4))
            cor_através = _cena_cor(cena, origem_vidro,
                                    refratada, profundidade+1)
            peso_vidro = material.transmissão * (1.0 - fresnel)
            for i in range(3):
                tinta = material.cor_base.canais()[i]/255.0
                valor[i] = valor[i]*(1.0 - peso_vidro) + \
                    cor_através[i]*peso_vidro*(0.25 + 0.75*tinta)
    return tuple(valor)

def _cena_renderizar(cena, camera, largura, altura, amostras):
    largura, altura = _grade_dimensoes(largura, altura)
    if largura == 0:
        return ImagemValor(0, 0, b"")
    amostras = max(1, min(4, amostras))
    campo = _flut_seguro(camera.campo, 0.9)
    campo = min(2.8, max(0.05, campo))
    posicao = _t3(camera.posicao)
    frente = _normaliza3(_sub3(_t3(camera.olhar), posicao))
    if frente == (0.0, 0.0, 0.0):
        frente = (0.0, 0.0, -1.0)
    direita = _normaliza3(_cruz3(frente, _t3(camera.cima)))
    if direita == (0.0, 0.0, 0.0):
        direita = (1.0, 0.0, 0.0)
    cima = _cruz3(direita, frente)
    tangente = math.tan(campo/2.0)
    aspecto = largura/altura
    dados = bytearray(largura*altura*4)
    for py in range(altura):
        for px in range(largura):
            soma = [0.0, 0.0, 0.0]
            for sy in range(amostras):
                for sx in range(amostras):
                    u = (px + (sx+0.5)/amostras)/largura
                    v = (py + (sy+0.5)/amostras)/altura
                    x = (2.0*u-1.0)*aspecto*tangente
                    y = (1.0-2.0*v)*tangente
                    direcao = _normaliza3(_soma3(frente, _soma3(
                        _esc3(direita, x), _esc3(cima, y))))
                    origem_raio = posicao
                    if camera.abertura > 0.0 and \
                            camera.foco > 0.0 and amostras > 1:
                        # lente: amostras espalham na abertura
                        # e convergem no plano de foco — fora
                        # dele, o ponto borra como foto
                        indice = sy*amostras + sx
                        total_amostras = amostras*amostras
                        ângulo = indice * 2.399963
                        raio_lente = camera.abertura * math.sqrt(
                            (indice + 0.5) / total_amostras)
                        origem_raio = _soma3(posicao, _soma3(
                            _esc3(direita,
                                  math.cos(ângulo)*raio_lente),
                            _esc3(cima,
                                  math.sin(ângulo)*raio_lente)))
                        ponto_foco = _soma3(
                            posicao,
                            _esc3(direcao, camera.foco))
                        direcao = _normaliza3(
                            _sub3(ponto_foco, origem_raio))
                    cor = _cena_cor(cena, origem_raio, direcao, 0)
                    for i in range(3):
                        soma[i] += cor[i]
            total = amostras*amostras
            j = (py*largura+px)*4
            for i in range(3):
                dados[j+i] = _canal_de_flutuante(
                    min(1.0, max(0.0, soma[i]/total)))
            dados[j+3] = 255
    return ImagemValor(largura, altura, bytes(dados))

def _cor_misturar(frente, fundo, modo, força):
    força = _parte_presas(força)
    af = frente.alfa / 255.0 * força
    ab = fundo.alfa / 255.0
    ao = af + ab * (1.0 - af)
    if ao == 0.0: return CorValor(0, 0, 0, 0)
    saida = []
    for i in range(3):
        f = frente.canais()[i] / 255.0
        b = fundo.canais()[i] / 255.0
        m = _mistura_canal(f, b, modo.modo)
        saida.append(_canal_de_flutuante(
            (m * af + b * ab * (1.0 - af)) / ao))
    return CorValor(saida[0], saida[1], saida[2],
                    _canal_de_flutuante(ao))

def _cor_luminancia(cor):
    return (0.2126 * cor.vermelho + 0.7152 * cor.verde +
            0.0722 * cor.azul) / 255.0

def _paleta_iridescente(parte):
    parte = _flut_seguro(parte)
    canais = []
    for fase in (0.0, 0.33, 0.67):
        v = 0.5 + 0.5 * math.cos(
            2.0 * math.pi * (parte + fase))
        canais.append(_canal_de_flutuante(v))
    return CorValor(canais[0], canais[1], canais[2], 255)

def _normal3(vetor):
    x, y = _flut_seguro(vetor.x), _flut_seguro(vetor.y)
    norma2 = x * x + y * y
    if norma2 >= 1.0:
        norma = math.sqrt(norma2)
        return (x / norma, y / norma, 0.0)
    return (x, y, math.sqrt(1.0 - norma2))

def _cor_sombrear(cor, normal, vista, luz, material):
    n = _normal3(normal); v = _normal3(vista); l = _normal3(luz.direção)
    difusa = max(0.0, n[0]*l[0] + n[1]*l[1] + n[2]*l[2])
    hx, hy, hz = l[0]+v[0], l[1]+v[1], l[2]+v[2]
    hn = math.sqrt(hx*hx + hy*hy + hz*hz) or 1.0
    ndh = max(0.0, (n[0]*hx + n[1]*hy + n[2]*hz) / hn)
    ndv = max(0.0, n[0]*v[0] + n[1]*v[1] + n[2]*v[2])
    expoente = 8.0 + (1.0 - material.rugosidade) ** 2 * 248.0
    especular = ndh ** expoente * (1.0 - material.rugosidade * 0.75)
    fresnel = (1.0 - ndv) ** 5
    ambiente = 0.08
    irid = _paleta_iridescente(fresnel * 0.7 + difusa * 0.3)
    saida = []
    for i in range(3):
        albedo = cor.canais()[i] / 255.0
        cor_luz = luz.cor.canais()[i] / 255.0
        tinta = material.cor_base.canais()[i] / 255.0
        espec_tinta = 0.04 * (1.0 - material.metalicidade) + \
            material.metalicidade * tinta
        valor = albedo * (ambiente + difusa * luz.intensidade * cor_luz)
        valor += especular * luz.intensidade * cor_luz * espec_tinta
        valor += fresnel * material.metalicidade * albedo * 0.6
        valor += (irid.canais()[i] / 255.0) * fresnel * \
            material.iridescência * 0.85
        saida.append(_canal_de_flutuante(min(1.0, max(0.0, valor))))
    return CorValor(saida[0], saida[1], saida[2], cor.alfa)

def _imagem_de_dados(imagem, dados):
    return ImagemValor(imagem.largura, imagem.altura, bytes(dados))

def _imagem_misturar(base, camada, modo, opacidade):
    dados = bytearray(base.dados)
    largura = min(base.largura, camada.largura)
    altura = min(base.altura, camada.altura)
    for y in range(altura):
        for x in range(largura):
            i = (y * base.largura + x) * 4
            fundo = CorValor(dados[i], dados[i+1], dados[i+2], dados[i+3])
            frente = camada.em(x, y)
            dados[i:i+4] = bytes(_cor_misturar(
                frente, fundo, modo, opacidade).canais())
    return _imagem_de_dados(base, dados)

def _imagem_desfocar(imagem, raio):
    raio = int(math.floor(_flut_seguro(raio) + 0.5))
    raio = max(0, min(64, raio))
    if raio == 0 or imagem.largura == 0:
        return imagem
    largura, altura = imagem.largura, imagem.altura
    def passagem(origem, horizontal):
        saida = bytearray(len(origem))
        externo = altura if horizontal else largura
        interno = largura if horizontal else altura
        for o in range(externo):
            # somas prefixadas pré-multiplicadas, borda presa
            prefixo = [[0.0] * (interno + 1) for _ in range(4)]
            for i in range(interno):
                x, y = (i, o) if horizontal else (o, i)
                j = (y * largura + x) * 4
                alfa = origem[j+3] / 255.0
                for c in range(3):
                    prefixo[c][i+1] = prefixo[c][i] + \
                        origem[j+c] / 255.0 * alfa
                prefixo[3][i+1] = prefixo[3][i] + alfa
            for i in range(interno):
                a = max(0, i - raio); b = min(interno, i + raio + 1)
                # amostras presas fora da borda contam repetidas
                antes = max(0, raio - i)
                depois = max(0, i + raio + 1 - interno)
                total = (b - a) + antes + depois
                x, y = (i, o) if horizontal else (o, i)
                j = (y * largura + x) * 4
                alfa_soma = prefixo[3][b] - prefixo[3][a]
                for c in range(3):
                    soma = prefixo[c][b] - prefixo[c][a]
                    # borda: repete o pixel da extremidade
                    xa, ya = (0, o) if horizontal else (o, 0)
                    xb, yb = ((interno-1, o) if horizontal
                              else (o, interno-1))
                    ja = (ya * largura + xa) * 4
                    jb = (yb * largura + xb) * 4
                    soma += antes * origem[ja+c] / 255.0 * \
                        (origem[ja+3] / 255.0)
                    soma += depois * origem[jb+c] / 255.0 * \
                        (origem[jb+3] / 255.0)
                    alfa_total = alfa_soma + \
                        antes * origem[ja+3] / 255.0 + \
                        depois * origem[jb+3] / 255.0
                    media = soma / total
                    alfa_media = alfa_total / total
                    saida[j+c] = _canal_de_flutuante(
                        media / alfa_media if alfa_media > 0 else 0.0)
                saida[j+3] = _canal_de_flutuante(
                    (alfa_soma + antes * origem[((o if horizontal else 0) * largura + (0 if horizontal else o)) * 4 + 3] / 255.0 + depois * origem[(((interno-1) if horizontal else o) * largura + (o if horizontal else interno-1)) * 4 + 3] / 255.0) / total)
        return saida
    return _imagem_de_dados(
        imagem, passagem(passagem(bytearray(imagem.dados), True), False))

def _imagem_transformar(imagem, funcao):
    dados = bytearray(imagem.dados)
    for y in range(imagem.altura):
        for x in range(imagem.largura):
            i = (y * imagem.largura + x) * 4
            cor = CorValor(dados[i], dados[i+1], dados[i+2], dados[i+3])
            dados[i:i+4] = bytes(funcao(x, y, cor).canais())
    return _imagem_de_dados(imagem, dados)


# octetos operável, CRC32/Adler32 e DEFLATE (fatia 15C)
_TABELA_CRC32 = []
for _n in range(256):
    _c = _n
    for _ in range(8):
        _c = (_c >> 1) ^ (0xEDB88320 if _c & 1 else 0)
    _TABELA_CRC32.append(_c)
def _crc32(dados):
    crc = 0xFFFFFFFF
    for b in dados:
        crc = _TABELA_CRC32[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF
def _adler32(dados):
    a, b = 1, 0
    for byte in dados:
        a = (a + byte) % 65521
        b = (b + a) % 65521
    return (b << 16) | a

# fatia 19: composição — fonte 5x7 embutida como dado da
# linguagem (tipografia editorial simples das fichas) e camada
# sobreposta com deslocamento (quadro de detalhe sobre o render)
_FONTE_5X7 = {
 "A": ("01110","10001","10001","11111","10001","10001","10001"),
 "B": ("11110","10001","10001","11110","10001","10001","11110"),
 "C": ("01110","10001","10000","10000","10000","10001","01110"),
 "D": ("11100","10010","10001","10001","10001","10010","11100"),
 "E": ("11111","10000","10000","11110","10000","10000","11111"),
 "F": ("11111","10000","10000","11110","10000","10000","10000"),
 "G": ("01110","10001","10000","10111","10001","10001","01111"),
 "H": ("10001","10001","10001","11111","10001","10001","10001"),
 "I": ("01110","00100","00100","00100","00100","00100","01110"),
 "J": ("00111","00010","00010","00010","00010","10010","01100"),
 "K": ("10001","10010","10100","11000","10100","10010","10001"),
 "L": ("10000","10000","10000","10000","10000","10000","11111"),
 "M": ("10001","11011","10101","10101","10001","10001","10001"),
 "N": ("10001","11001","10101","10011","10001","10001","10001"),
 "O": ("01110","10001","10001","10001","10001","10001","01110"),
 "P": ("11110","10001","10001","11110","10000","10000","10000"),
 "Q": ("01110","10001","10001","10001","10101","10010","01101"),
 "R": ("11110","10001","10001","11110","10100","10010","10001"),
 "S": ("01111","10000","10000","01110","00001","00001","11110"),
 "T": ("11111","00100","00100","00100","00100","00100","00100"),
 "U": ("10001","10001","10001","10001","10001","10001","01110"),
 "V": ("10001","10001","10001","10001","10001","01010","00100"),
 "W": ("10001","10001","10001","10101","10101","11011","10001"),
 "X": ("10001","01010","00100","00100","00100","01010","10001"),
 "Y": ("10001","01010","00100","00100","00100","00100","00100"),
 "Z": ("11111","00001","00010","00100","01000","10000","11111"),
 "a": ("00000","00000","01110","00001","01111","10001","01111"),
 "b": ("10000","10000","10110","11001","10001","10001","11110"),
 "c": ("00000","00000","01110","10000","10000","10001","01110"),
 "d": ("00001","00001","01101","10011","10001","10001","01111"),
 "e": ("00000","00000","01110","10001","11111","10000","01110"),
 "f": ("00110","01001","01000","11110","01000","01000","01000"),
 "g": ("00000","01111","10001","10001","01111","00001","01110"),
 "h": ("10000","10000","10110","11001","10001","10001","10001"),
 "i": ("00100","00000","01100","00100","00100","00100","01110"),
 "j": ("00010","00000","00110","00010","00010","10010","01100"),
 "k": ("10000","10000","10010","10100","11000","10100","10010"),
 "l": ("01100","00100","00100","00100","00100","00100","01110"),
 "m": ("00000","00000","11010","10101","10101","10101","10101"),
 "n": ("00000","00000","10110","11001","10001","10001","10001"),
 "o": ("00000","00000","01110","10001","10001","10001","01110"),
 "p": ("00000","00000","11110","10001","11110","10000","10000"),
 "q": ("00000","00000","01101","10011","01111","00001","00001"),
 "r": ("00000","00000","10110","11001","10000","10000","10000"),
 "s": ("00000","00000","01111","10000","01110","00001","11110"),
 "t": ("01000","01000","11100","01000","01000","01001","00110"),
 "u": ("00000","00000","10001","10001","10001","10011","01101"),
 "v": ("00000","00000","10001","10001","10001","01010","00100"),
 "w": ("00000","00000","10001","10101","10101","10101","01010"),
 "x": ("00000","00000","10001","01010","00100","01010","10001"),
 "y": ("00000","00000","10001","10001","01111","00001","01110"),
 "z": ("00000","00000","11111","00010","00100","01000","11111"),
 "0": ("01110","10001","10011","10101","11001","10001","01110"),
 "1": ("00100","01100","00100","00100","00100","00100","01110"),
 "2": ("01110","10001","00001","00110","01000","10000","11111"),
 "3": ("11111","00010","00100","00010","00001","10001","01110"),
 "4": ("00010","00110","01010","10010","11111","00010","00010"),
 "5": ("11111","10000","11110","00001","00001","10001","01110"),
 "6": ("00110","01000","10000","11110","10001","10001","01110"),
 "7": ("11111","00001","00010","00100","01000","01000","01000"),
 "8": ("01110","10001","10001","01110","10001","10001","01110"),
 "9": ("01110","10001","10001","01111","00001","00010","01100"),
 " ": ("00000",)*7,
 ".": ("00000","00000","00000","00000","00000","01100","01100"),
 ",": ("00000","00000","00000","00000","01100","00100","01000"),
 ":": ("00000","01100","01100","00000","01100","01100","00000"),
 ";": ("00000","01100","01100","00000","01100","00100","01000"),
 "!": ("00100","00100","00100","00100","00100","00000","00100"),
 "?": ("01110","10001","00001","00110","00100","00000","00100"),
 "-": ("00000","00000","00000","01110","00000","00000","00000"),
 "_": ("00000","00000","00000","00000","00000","00000","11111"),
 "/": ("00001","00010","00010","00100","01000","01000","10000"),
 "(": ("00010","00100","01000","01000","01000","00100","00010"),
 ")": ("01000","00100","00010","00010","00010","00100","01000"),
 "'": ("00100","00100","01000","00000","00000","00000","00000"),
 "—": ("00000","00000","00000","11111","00000","00000","00000"),
 "·": ("00000","00000","00000","00100","00000","00000","00000"),
 "=": ("00000","00000","11111","00000","11111","00000","00000"),
 "%": ("11001","11010","00010","00100","01000","01011","10011"),
 "+": ("00000","00100","00100","01110","00100","00100","00000"),
 "*": ("00000","10101","01110","11111","01110","10101","00000"),
 "<": ("00010","00100","01000","10000","01000","00100","00010"),
 ">": ("01000","00100","00010","00001","00010","00100","01000"),
}
_ACENTOS_FONTE = str.maketrans(
    "áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ",
    "aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN")

def _imagem_sobrepor(base, camada, x, y, opacidade):
    dados = bytearray(base.dados)
    opacidade = _parte_presas(opacidade)
    for cy in range(camada.altura):
        for cx in range(camada.largura):
            bx, by = x + cx, y + cy
            if not (0 <= bx < base.largura and
                    0 <= by < base.altura):
                continue
            frente = camada.em(cx, cy)
            alfa = int(math.floor(
                frente.alfa * opacidade + 0.5))
            composta = CorValor(frente.vermelho, frente.verde,
                                frente.azul, alfa).sobre(
                                    base.em(bx, by))
            i = (by * base.largura + bx) * 4
            dados[i:i+4] = bytes(composta.canais())
    return _imagem_de_dados(base, dados)

def _imagem_texto(imagem, texto, x, y, tamanho, cor):
    tamanho = max(1, min(16, tamanho))
    dados = bytearray(imagem.dados)
    cursor = x
    for caractere in texto.translate(_ACENTOS_FONTE):
        glifo = _FONTE_5X7.get(caractere)
        if glifo is not None:
            for linha in range(7):
                for coluna in range(5):
                    if glifo[linha][coluna] != "1":
                        continue
                    for dy in range(tamanho):
                        for dx in range(tamanho):
                            px = cursor + coluna * tamanho + dx
                            py = y + linha * tamanho + dy
                            if 0 <= px < imagem.largura and \
                                    0 <= py < imagem.altura:
                                _pinta_pixel(dados, imagem.largura,
                                             px, py, cor, 1.0)
        cursor += 6 * tamanho
    return _imagem_de_dados(imagem, dados)

def _imagem_para_png(imagem):
    """PNG 8 bits RGBA (tipo de cor 6), filtro nenhum por linha,
    DEFLATE em formato zlib (RFC 1950) nível 6. Imagem vazia
    devolve Octetos vazio (não é PNG). Os octetos podem diferir
    entre motores pela implementação zlib; o pixel decodificado
    é o mesmo — conformidade compara pixel, não byte."""
    if imagem.largura == 0 or imagem.altura == 0:
        return b""
    bruto = bytearray()
    passo = imagem.largura * 4
    for y in range(imagem.altura):
        bruto.append(0)
        bruto += imagem.dados[y * passo:(y + 1) * passo]
    def pedaco(tipo, dados):
        return (len(dados).to_bytes(4, "big") + tipo + dados +
                _crc32(tipo + dados).to_bytes(4, "big"))
    ihdr = (imagem.largura.to_bytes(4, "big") +
            imagem.altura.to_bytes(4, "big") +
            bytes([8, 6, 0, 0, 0]))
    return (b"\x89PNG\r\n\x1a\n" + pedaco(b"IHDR", ihdr) +
            pedaco(b"IDAT", zlib.compress(bytes(bruto), 6)) +
            pedaco(b"IEND", b""))


def _intervalo_quantidade(intervalo):
    qtd = intervalo.quantidade()
    if qtd > INT_MAX:
        raise ContaErro("Estouro",
                        "quantidade do intervalo além de 64 bits")
    return qtd
def variante(tipo, construtor, *args): return ("variante", tipo, construtor, args)
def certo(v): return variante("Resultado", "Certo", v)
def erro_v(v): return variante("Resultado", "Erro", v)
def algum(v): return variante("Opcional", "Algum", v)
NENHUM = variante("Opcional", "Nenhum")

def mostra(v):
    if v is UNIDADE: return "unidade"
    if isinstance(v, bool): return "verdadeiro" if v else "falso"
    if isinstance(v, Decimal):
        return format(v, "f").replace(".", ",")
    if isinstance(v, str): return v
    if isinstance(v, tuple) and v and v[0] == "variante":
        if v[3]: return f"{v[2]}({', '.join(mostra(x) for x in v[3])})"
        return v[2]
    if isinstance(v, tuple) and v and v[0] == "registro":
        campos = ", ".join(f"{k}: {mostra(x)}" for k, x in v[2].items())
        return f"{v[1]} {{ {campos} }}"
    if isinstance(v, tuple) and v and v[0] == "distinto":
        return f"{v[1]}({mostra(v[2])})"
    if isinstance(v, IntervaloValor):
        if v.passo == 1:
            return f"Intervalo.de({v.inicio}, {v.fim})"
        return f"Intervalo.com_passo({v.inicio}, {v.fim}, {v.passo})"
    if isinstance(v, GradeValor):
        return (f"Grade {{ largura: {v.largura}, altura: {v.altura}, "
                f"dados: {mostra(v.dados)} }}")
    if isinstance(v, CorValor):
        return (f"Cor.rgba({v.vermelho}, {v.verde}, {v.azul}, "
                f"{v.alfa})")
    if isinstance(v, ParadaValor):
        return f"Parada.de({mostra(v.posição)}, {mostra(v.cor)})"
    if isinstance(v, GradienteValor):
        nome = "radial" if v.radial else "linear"
        paradas = ", ".join(mostra(x) for x in v.paradas)
        return f"Gradiente.{nome}([{paradas}])"
    if isinstance(v, PontoValor):
        return f"Ponto.de({mostra(v.x)}, {mostra(v.y)})"
    if isinstance(v, VetorValor):
        return f"Vetor.de({mostra(v.x)}, {mostra(v.y)})"
    if isinstance(v, TransformacaoValor):
        return (f"Transformação {{ a: {mostra(v.a)}, b: {mostra(v.b)}, "
                f"c: {mostra(v.c)}, d: {mostra(v.d)}, "
                f"e: {mostra(v.e)}, f: {mostra(v.f)} }}")
    if isinstance(v, ImagemValor):
        return f"Imagem {{ largura: {v.largura}, altura: {v.altura} }}"
    if isinstance(v, RuidoValor):
        return f"Ruído.com_semente({v.semente})"
    if isinstance(v, MisturaValor):
        return f"Mistura.{_MISTURAS[v.modo]}()"
    if isinstance(v, LuzValor):
        return (f"Luz.direcional({mostra(v.direção)}, "
                f"{mostra(v.cor)}, {mostra(v.intensidade)})")
    if isinstance(v, MaterialValor):
        return (f"Material.de({mostra(v.cor_base)}, "
                f"{mostra(v.rugosidade)}, {mostra(v.metalicidade)}, "
                f"{mostra(v.relevo)}, {mostra(v.iridescência)})")
    if isinstance(v, MontadorValor):
        return (f"MontadorDeImagem {{ largura: {v.largura}, "
                f"altura: {v.altura} }}")
    if isinstance(v, Ponto3Valor):
        return f"Ponto3.de({mostra(v.x)}, {mostra(v.y)}, {mostra(v.z)})"
    if isinstance(v, Vetor3Valor):
        return f"Vetor3.de({mostra(v.x)}, {mostra(v.y)}, {mostra(v.z)})"
    if isinstance(v, TexturaValor):
        return f"Textura.{_TEXTURAS[v.modo]}"
    if isinstance(v, SuperficieValor):
        return (f"Superfície.de({mostra(v.material)}, "
                f"{mostra(v.textura)})")
    if isinstance(v, FormaValor):
        return f"Forma.{_FORMAS[v.tipo]}"
    if isinstance(v, Luz3Valor):
        return f"Luz3.{_LUZES3[v.tipo]}"
    if isinstance(v, CameraValor):
        return (f"Câmera.de({mostra(v.posicao)}, {mostra(v.olhar)}, "
                f"{mostra(v.cima)}, {mostra(v.campo)})")
    if isinstance(v, CenaValor):
        return (f"Cena {{ formas: {len(v.formas)}, "
                f"luzes: {len(v.luzes)} }}")
    if isinstance(v, VideoValor):
        return (f"Vídeo {{ quadros: {len(v.quadros)}, "
                f"quadros_por_segundo: {v.quadros_por_segundo} }}")
    if isinstance(v, BibliotecaEstrangeiraValor):
        return f"BibliotecaEstrangeira {{ nome: {v.nome} }}"
    if isinstance(v, FuncaoEstrangeiraValor):
        return (f"FunçãoEstrangeira {{ nome: {v.nome}, "
                f"assinatura: {v.assinatura} }}")
    if isinstance(v, ValorEstrangeiroValor):
        if v.tipo == "nulo": return "ValorEstrangeiro.nulo()"
        if v.tipo in ("inteiro", "flutuante", "texto"):
            return f"ValorEstrangeiro.de_{v.tipo}({mostra(v.valor)})"
        return f"ValorEstrangeiro {{ tipo: {v.tipo} }}"
    if isinstance(v, bytes):
        return f"Octetos {{ quantidade: {len(v)} }}"
    if isinstance(v, tuple):
        return "[" + ", ".join(mostra(x) for x in v) + "]"
    if isinstance(v, dict):
        return "[" + ", ".join(f"{mostra(k)} => {mostra(x)}"
                               for k, x in v.items()) + "]"
    if isinstance(v, (frozenset, set)):
        return "{" + ", ".join(mostra(x) for x in sorted(v, key=chave_ordenacao)) + "}"
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(v)

def chave_ordenacao(v):
    if isinstance(v, tuple) and v and v[0] == "distinto":
        return chave_ordenacao(v[2])
    if isinstance(v, bool): return (0, int(v), "")
    if isinstance(v, (int, Decimal)) and not isinstance(v, bool):
        return (1, Decimal(v), "")
    if isinstance(v, float):
        if math.isnan(v): return (1, Decimal("Infinity"), "não-número")
        return (1, Decimal(v) if math.isfinite(v) else
                Decimal("Infinity") if v > 0 else Decimal("-Infinity"),
                "")
    if isinstance(v, str): return (2, Decimal(0), v)
    if isinstance(v, datetime): return (3, Decimal(0), v.isoformat())
    if isinstance(v, bytes): return (4, Decimal(0), v.hex())
    return (5, Decimal(0), mostra(v))

def iguais(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (IntervaloValor, GradeValor, CorValor,
                      ParadaValor, GradienteValor, PontoValor,
                      VetorValor, TransformacaoValor, ImagemValor,
                      RuidoValor, MisturaValor, LuzValor,
                      MaterialValor, MontadorValor, Ponto3Valor, Vetor3Valor,
                      TexturaValor, SuperficieValor, FormaValor,
                      Luz3Valor, CameraValor, CenaValor, VideoValor,
                      BibliotecaEstrangeiraValor,
                      FuncaoEstrangeiraValor,
                      ValorEstrangeiroValor)) or \
            isinstance(b, (IntervaloValor, GradeValor, CorValor,
                           ParadaValor, GradienteValor, PontoValor,
                           VetorValor, TransformacaoValor, ImagemValor,
                           RuidoValor, MisturaValor, LuzValor,
                           MaterialValor, MontadorValor, Ponto3Valor, Vetor3Valor,
                           TexturaValor, SuperficieValor, FormaValor,
                           Luz3Valor, CameraValor, CenaValor, VideoValor,
                           BibliotecaEstrangeiraValor,
                           FuncaoEstrangeiraValor,
                           ValorEstrangeiroValor)):
        return type(a) is type(b) and a == b
    if isinstance(a, float) and isinstance(b, float):
        return a == b  # não-número != si mesmo
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(iguais(a[k], b[k]) for k in a)
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(iguais(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b or \
           (isinstance(a, (int, Decimal)) and isinstance(b, (int, Decimal))
            and not isinstance(a, bool) and not isinstance(b, bool) and a == b)

class GeradorAleatorio:
    """SplitMix64, algoritmo fixado na especificação (seção 7.5):
    a sequência de Aleatório.falso é conformidade, não detalhe."""
    MASCARA = (1 << 64) - 1
    def __init__(self, semente):
        self.estado = semente & self.MASCARA
    def proximo(self):
        self.estado = (self.estado + 0x9E3779B97F4A7C15) & self.MASCARA
        z = self.estado
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self.MASCARA
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self.MASCARA
        return z ^ (z >> 31)
    def inteiro_entre(self, minimo, maximo):
        faixa = maximo - minimo + 1
        limite = (1 << 64) - ((1 << 64) % faixa)
        while True:
            sorteio = self.proximo()
            if sorteio < limite:
                return minimo + sorteio % faixa
    def flutuante(self):
        # [0, 1) com 53 bits do sorteio, exato em double
        return (self.proximo() >> 11) * (1.0 / 9007199254740992.0)
    def escolher(self, valores):
        return valores[self.inteiro_entre(0, len(valores) - 1)]
    def embaralhar(self, valores):
        lista = list(valores)
        for i in range(len(lista) - 1, 0, -1):
            j = self.inteiro_entre(0, i)
            lista[i], lista[j] = lista[j], lista[i]
        return tuple(lista)


# ---------------- a intérprete (fatia 17) ----------------
# Intérprete não traduz palavra, traz sentido: exceção/código de
# erro estrangeiro vira Resultado na mão de quem declara, nulo
# estrangeiro é ValorEstrangeiro.nulo() conferido com é_nulo (a
# intérprete em Aprumo o transforma em Nenhum), mutação estrangeira
# mora em célula/memória e a leitura devolve versão nova, recurso
# estrangeiro só entra pela capacidade Estrangeiras declarada.
# Bilhete: cada biblioteca aberta tem geração; fechar sobe a
# geração e função/ponteiro velhos são recusados (BilheteVencido)
# sem tocar a biblioteca fechada.
_TIPOS_ESTRANGEIROS = {"unidade", "inteiro", "inteiro32",
                       "flutuante", "texto", "octetos", "ponteiro"}

def _erro_estrangeiro(variante_nome, detalhe):
    return erro_v(variante("ErroEstrangeiro", variante_nome,
                           str(detalhe)))

def _analisar_assinatura_estrangeira(assinatura):
    """'inteiro32(ponteiro,texto)' -> (retorno, [parâmetros]) ou
    None. Assinatura se escreve em português, na declaração da
    intérprete; tipo estrangeiro sem tradução nomeada não entra."""
    texto = assinatura.strip()
    m = re.fullmatch(r"([a-z0-9_]+)\(([^)]*)\)", texto)
    if not m:
        return None
    retorno = m.group(1)
    params = [t.strip() for t in m.group(2).split(",") if t.strip()]
    if retorno not in _TIPOS_ESTRANGEIROS or \
            any(t not in _TIPOS_ESTRANGEIROS for t in params):
        return None
    if retorno == "octetos" or "unidade" in params or len(params) > 8:
        return None
    return retorno, params

class BibliotecaEstrangeiraValor:
    def __init__(self, nome, biblioteca, falsa=False):
        self.nome, self.biblioteca = nome, biblioteca
        self.falsa, self.aberta, self.geracao = falsa, True, 1
    def __eq__(self, outro):
        return type(outro) is BibliotecaEstrangeiraValor and \
            self.nome == outro.nome and \
            self.geracao == outro.geracao and \
            self.aberta == outro.aberta
    def __hash__(self):
        return hash(("BibliotecaEstrangeira", self.nome, self.geracao))

class FuncaoEstrangeiraValor:
    def __init__(self, biblioteca, nome, assinatura, retorno, params,
                 endereco):
        self.biblioteca, self.nome = biblioteca, nome
        self.assinatura, self.retorno, self.params = \
            assinatura, retorno, params
        self.endereco = endereco
        self.geracao = biblioteca.geracao
    def __eq__(self, outro):
        return type(outro) is FuncaoEstrangeiraValor and \
            self.biblioteca.nome == outro.biblioteca.nome and \
            self.nome == outro.nome and \
            self.assinatura == outro.assinatura and \
            self.geracao == outro.geracao
    def __hash__(self):
        return hash(("FunçãoEstrangeira", self.biblioteca.nome,
                     self.nome, self.assinatura, self.geracao))

class ValorEstrangeiroValor:
    # tipo: unidade/inteiro/flutuante/texto/octetos/ponteiro/
    # nulo/célula/memória. Ponteiro carrega biblioteca+geração
    # (bilhete); célula/memória são memória estrangeira explícita
    # cuja leitura devolve versão nova em Aprumo.
    def __init__(self, tipo, valor=None, biblioteca=None, geracao=0,
                 buffer=None):
        self.tipo, self.valor = tipo, valor
        self.biblioteca, self.geracao = biblioteca, geracao
        self.buffer = buffer
    def bilhete_vencido(self):
        return self.biblioteca is not None and \
            (not self.biblioteca.aberta or
             self.geracao != self.biblioteca.geracao)
    def endereco(self):
        if self.tipo == "nulo":
            return 0
        if self.tipo == "ponteiro":
            return self.valor or 0
        if self.tipo in ("célula", "memória"):
            return ctypes.addressof(self.buffer)
        return None
    def __eq__(self, outro):
        return type(outro) is ValorEstrangeiroValor and \
            self.tipo == outro.tipo and self.valor == outro.valor and \
            self.geracao == outro.geracao
    def __hash__(self):
        valor = self.valor if isinstance(
            self.valor, (int, float, str, bytes, type(None))) else None
        return hash(("ValorEstrangeiro", self.tipo, valor,
                     self.geracao))

def _abrir_biblioteca_estrangeira(nome):
    """(CDLL, None) ou (None, detalhe). Nome simples de biblioteca
    do sistema; caminho com barra não é nome, é alcance — e
    alcance se declara em restritas_a com o nome simples."""
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", nome) or ".." in nome:
        return None, nome
    candidatos = []
    achada = ctypes.util.find_library(nome)
    if achada:
        candidatos.append(achada)
    candidatos += [nome, f"lib{nome}", f"lib{nome}.so",
                   f"lib{nome}.so.6"]
    ultimo = ""
    for candidato in dict.fromkeys(candidatos):
        try:
            return ctypes.CDLL(candidato), None
        except OSError as e:
            ultimo = str(e)
    return None, ultimo or nome

def _chamar_estrangeira(funcao, argumentos):
    """Traduz Aprumo -> estrangeiro, chama, traduz de volta.
    Argumento que não traduz não chama: erro nomeado, estrangeiro
    intocado. Retorno nulo em texto é falha nomeada; ponteiro
    nulo volta como nulo para a intérprete virar Nenhum."""
    biblioteca = funcao.biblioteca
    if not biblioteca.aberta or funcao.geracao != biblioteca.geracao:
        return _erro_estrangeiro(
            "BilheteVencido",
            f"{biblioteca.nome}.{funcao.nome}: biblioteca fechada")
    if biblioteca.falsa:
        return _erro_estrangeiro(
            "SímboloNãoEncontrado",
            f"{biblioteca.nome}.{funcao.nome} (biblioteca falsa)")
    if len(argumentos) != len(funcao.params):
        return _erro_estrangeiro(
            "ArgumentoInválido",
            f"{funcao.nome} espera {len(funcao.params)} argumento(s) "
            f"na assinatura {funcao.assinatura}, "
            f"recebeu {len(argumentos)}")
    tipos_c = {"inteiro": ctypes.c_int64, "inteiro32": ctypes.c_int32,
               "flutuante": ctypes.c_double, "texto": ctypes.c_char_p,
               "octetos": ctypes.c_void_p, "ponteiro": ctypes.c_void_p,
               "unidade": None}
    valores_c, referencias = [], []
    for tipo_param, valor in zip(funcao.params, argumentos):
        if valor.bilhete_vencido():
            return _erro_estrangeiro(
                "BilheteVencido",
                f"argumento de {funcao.nome} com bilhete vencido")
        if tipo_param == "inteiro":
            if valor.tipo != "inteiro":
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado inteiro, "
                    f"recebeu {valor.tipo}")
            valores_c.append(ctypes.c_int64(valor.valor))
        elif tipo_param == "inteiro32":
            if valor.tipo != "inteiro" or \
                    not -(2**31) <= valor.valor < 2**31:
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado inteiro32 no intervalo, "
                    f"recebeu {valor.tipo} {valor.valor}")
            valores_c.append(ctypes.c_int32(valor.valor))
        elif tipo_param == "flutuante":
            if valor.tipo != "flutuante":
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado flutuante, "
                    f"recebeu {valor.tipo}")
            valores_c.append(ctypes.c_double(valor.valor))
        elif tipo_param == "texto":
            if valor.tipo == "nulo":
                valores_c.append(None)
            elif valor.tipo != "texto" or "\x00" in valor.valor:
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado texto sem nulo interno, "
                    f"recebeu {valor.tipo}")
            else:
                valores_c.append(valor.valor.encode("utf-8"))
        elif tipo_param == "octetos":
            if valor.tipo == "nulo":
                valores_c.append(None)
            elif valor.tipo == "octetos":
                buffer = ctypes.create_string_buffer(
                    valor.valor, max(len(valor.valor), 1))
                referencias.append(buffer)
                valores_c.append(ctypes.c_void_p(
                    ctypes.addressof(buffer)))
            elif valor.tipo in ("célula", "memória"):
                referencias.append(valor.buffer)
                valores_c.append(ctypes.c_void_p(valor.endereco()))
            else:
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado octetos, "
                    f"recebeu {valor.tipo}")
        elif tipo_param == "ponteiro":
            endereco = valor.endereco()
            if endereco is None:
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"{funcao.nome}: esperado ponteiro/célula/"
                    f"memória/nulo, recebeu {valor.tipo}; mutação "
                    "estrangeira mora em célula/memória")
            if valor.buffer is not None:
                referencias.append(valor.buffer)
            valores_c.append(ctypes.c_void_p(endereco) if endereco
                             else None)
    prototipo = ctypes.CFUNCTYPE(
        tipos_c[funcao.retorno],
        *[tipos_c[t] for t in funcao.params])
    chamada = prototipo(funcao.endereco)
    try:
        retorno = chamada(*valores_c)
    except Exception as e:  # estrangeiro quebrou: vira valor
        return _erro_estrangeiro(
            "FalhaEstrangeira", f"{biblioteca.nome}.{funcao.nome}: {e}")
    # célula/memória que participaram da negociação passam a
    # carregar o bilhete desta biblioteca: conteúdo lido depois
    # do fechar é recusado, não lido de memória órfã
    for valor in argumentos:
        if valor.tipo in ("célula", "memória"):
            valor.biblioteca, valor.geracao = biblioteca, funcao.geracao
    if funcao.retorno == "unidade":
        return certo(ValorEstrangeiroValor("unidade"))
    if funcao.retorno in ("inteiro", "inteiro32"):
        return certo(ValorEstrangeiroValor("inteiro", int(retorno)))
    if funcao.retorno == "flutuante":
        return certo(ValorEstrangeiroValor("flutuante", float(retorno)))
    if funcao.retorno == "texto":
        if retorno is None:
            return _erro_estrangeiro(
                "FalhaEstrangeira",
                f"{biblioteca.nome}.{funcao.nome} devolveu nulo "
                "onde a assinatura promete texto; declare ponteiro "
                "e trate o nulo como Nenhum na intérprete")
        try:
            return certo(ValorEstrangeiroValor(
                "texto", retorno.decode("utf-8")))
        except UnicodeDecodeError:
            return _erro_estrangeiro(
                "FalhaEstrangeira",
                f"{biblioteca.nome}.{funcao.nome} devolveu texto "
                "que não é UTF-8")
    # ponteiro: nulo volta nulo, com bilhete
    if not retorno:
        return certo(ValorEstrangeiroValor(
            "nulo", None, biblioteca, funcao.geracao))
    return certo(ValorEstrangeiroValor(
        "ponteiro", int(retorno), biblioteca, funcao.geracao))

class Capacidade:
    def __init__(self, tipo, dados=None, restricao=None):
        self.tipo, self.dados, self.restricao = tipo, dados, restricao
    def restringe(self, valor):
        nova = Capacidade(self.tipo, self.dados, valor)
        if self.tipo in ("LeituraDeArquivos", "EscritaDeArquivos"):
            # estreitar compõe interseção: valor que escapa da
            # restrição atual (absoluto ou ..) vira fora do
            # alcance, nunca alarga para a pasta irmã (seção 5.3)
            base = self.restricao or ""
            limpo = os.path.normpath(valor)
            if base == "\x00fora" or os.path.isabs(valor) or \
               limpo == ".." or limpo.startswith("../"):
                nova.restricao = "\x00fora"
            else:
                junto = os.path.normpath(os.path.join(base, valor))
                nova.restricao = "" if junto == "." else junto
        if self.tipo == "Estrangeiras":
            # estreitar compõe interseção de nomes permitidos
            nova.restricao = [n for n in valor
                              if self.restricao is None
                              or n in self.restricao]
        if self.restricao is not None and self.tipo == "Ambiente":
            nova.restricao = [n for n in valor if n in self.restricao]
        if self.restricao is not None and self.tipo == "Rede":
            atual, novo = self.restricao.lower(), valor.lower()
            if novo == atual or novo.endswith("." + atual):
                nova.restricao = novo
            elif atual.endswith("." + novo):
                nova.restricao = atual  # estreitar não alarga
            else:
                nova.restricao = "\x00fora"
        return nova

class Fechamento:
    def __init__(self, params, corpo, ambiente, modulo, interpretador):
        self.params, self.corpo = params, corpo
        self.ambiente, self.modulo = ambiente, modulo
        self.interpretador = interpretador

# ---------------- conta de verdade (fatia 15A) ----------------
# Constantes do núcleo como funções do tipo Flutuante, sem
# capacidade: aproximação digitada à mão desalinharia ângulo e
# anel entre dois lugares do mesmo desenho. Valores são os
# doubles mais próximos; tau é exatamente 2*pi e a proporção
# áurea é (1+raiz(5))/2 calculada em double.
CONSTANTES_FLUTUANTE = {
    "pi": math.pi,
    "tau": 2.0 * math.pi,
    "e": math.e,
    "proporção_áurea": (1.0 + math.sqrt(5.0)) / 2.0,
    "infinito": math.inf,
    "não_número": math.nan,
}

def _flut_dominio(funcao, x):
    """Domínio inválido de Flutuante devolve não-número (seção
    6.3/7.3): sem exceção, sem Resultado, como a conta direta.
    log(0) é -infinito, não erro; quem converte para Inteiro ou
    Decimal é que recebe Resultado."""
    try:
        return funcao(x)
    except (ValueError, OverflowError):
        if funcao in (math.log, math.log10, math.log2) and x == 0:
            return -math.inf
        if funcao is math.exp and x > 0:
            return math.inf
        return math.nan

def _flut_sinal(x):
    if math.isnan(x): return math.nan
    if x == 0: return x  # sinal de -0 é -0; de 0 é 0
    return math.copysign(1.0, x)

def _flut_minimo(a, b):
    if math.isnan(a) or math.isnan(b): return math.nan
    if a == b: return math.copysign(0.0, -1.0) if a == 0 and \
        (math.copysign(1.0, a) < 0 or math.copysign(1.0, b) < 0) else a
    return a if a < b else b

def _flut_maximo(a, b):
    if math.isnan(a) or math.isnan(b): return math.nan
    if a == b: return 0.0 if a == 0 and \
        (math.copysign(1.0, a) > 0 or math.copysign(1.0, b) > 0) else a
    return a if a > b else b

def _flut_limitar(x, minimo, maximo):
    if math.isnan(x) or math.isnan(minimo) or math.isnan(maximo) \
            or minimo > maximo:
        return math.nan
    return _flut_minimo(_flut_maximo(x, minimo), maximo)

def _flut_modulo_euclidiano(x, y):
    if y == 0 or math.isnan(x) or math.isnan(y) or math.isinf(x):
        return math.nan
    resto = math.fmod(x, y)
    if resto < 0:
        resto += abs(y)
        if resto >= abs(y):
            resto = math.nextafter(abs(y), 0.0)
    return 0.0 if resto == 0 else resto

def _flut_interpolar(a, b, parte):
    return a + (b - a) * parte

def _flut_passo_suave(borda0, borda1, x):
    if math.isnan(borda0) or math.isnan(borda1) or math.isnan(x):
        return math.nan
    if borda0 == borda1:
        if x < borda0: return 0.0
        if x > borda1: return 1.0
        return 0.5
    parte = _flut_limitar((x - borda0) / (borda1 - borda0), 0.0, 1.0)
    return parte * parte * (3.0 - 2.0 * parte)

class Interpretador:
    def __init__(self, modulos, raiz):
        self.modulos, self.raiz = modulos, raiz  # caminho -> Modulo
        self.constantes = {}
    def modulo_de(self, caminho): return self.modulos[caminho]
    def constante(self, modulo, nome):
        chave = (modulo.caminho, nome)
        if chave not in self.constantes:
            item = modulo.constantes[nome]
            dono = modulo.importados.get(nome, modulo)
            if dono is not modulo:
                return self.constante(dono, nome)
            self.constantes[chave] = self.expressao(item[6], {}, modulo)
        return self.constantes[chave]
    def chama(self, funcao, args, modulo):
        if isinstance(funcao, Fechamento):
            ambiente = dict(funcao.ambiente)
            for (nome, *_), valor in zip(funcao.params, args):
                ambiente[nome] = valor
            try:
                self.bloco(funcao.corpo, ambiente, funcao.modulo)
            except Retorno as r:
                return r.valor
            except Propaga as p:
                return p.valor
            return UNIDADE
        raise AssertionError("chamada de não-função")
    def funcao_do_modulo(self, modulo, nome):
        dono = modulo.importados.get(nome, modulo)
        item = dono.funcoes[nome]
        return Fechamento(item[5], item[7], {}, dono, self)
    def bloco(self, bloco, ambiente, modulo):
        valor = UNIDADE
        for cmd in bloco[3]:
            valor = self.comando(cmd, ambiente, modulo)
        return valor
    def bloco_escopo(self, bloco, ambiente, modulo, ligacoes=None):
        """Bloco filho (se, caso, volta do para cada): seja novo não
        vaza, mas atribuição a variável de fora volta para o
        ambiente pai — é assim que se acumula (fatia 15B; antes a
        atribuição dentro de se se perdia na cópia)."""
        filho = dict(ambiente)
        if ligacoes:
            filho.update(ligacoes)
        try:
            return self.bloco(bloco, filho, modulo)
        finally:
            for nome in ambiente:
                if nome in filho:
                    ambiente[nome] = filho[nome]
    def comando(self, cmd, ambiente, modulo):
        if cmd[0] in ("seja", "variável"):
            ambiente[cmd[3]] = self.expressao(cmd[5], ambiente, modulo)
            return UNIDADE
        if cmd[0] == "atribuicao":
            ambiente[cmd[3]] = self.expressao(cmd[4], ambiente, modulo)
            return UNIDADE
        if cmd[0] == "retorne":
            raise Retorno(self.expressao(cmd[3], ambiente, modulo))
        if cmd[0] == "verifique":
            if not self.expressao(cmd[3], ambiente, modulo):
                raise FalhaTeste(cmd[1], cmd[3])
            return UNIDADE
        if cmd[0] == "para_cada":
            _, _, _, nome, indice, colecao_no, corpo = cmd
            colecao = self.expressao(colecao_no, ambiente, modulo)
            if isinstance(colecao, IntervaloValor):
                itens = colecao.valores()
            elif isinstance(colecao, GradeValor):
                itens = (colecao.linha(y)
                         for y in range(colecao.altura))
            else:
                itens = iter(colecao)
            posicao = 0
            for item in itens:
                if posicao > INT_MAX:
                    raise ContaErro("Estouro",
                                    "índice do para cada além de "
                                    "64 bits")
                ligacoes = {}
                if nome != "_":
                    ligacoes[nome] = item
                if indice is not None and indice != "_":
                    ligacoes[indice] = posicao
                try:
                    self.bloco_escopo(corpo, ambiente, modulo, ligacoes)
                except Continue:
                    pass
                except Pare:
                    break
                posicao += 1
            return UNIDADE
        if cmd[0] == "pare":
            raise Pare()
        if cmd[0] == "continue":
            raise Continue()
        return self.expressao(cmd[3], ambiente, modulo)
    def expressao(self, no, ambiente, modulo):
        tipo_no = no[0]
        if tipo_no == "literal":
            if len(no) > 5 and id(no) in modulo.escala_decimal:
                return no[5][3]
            return no[4]
        if tipo_no == "nome":
            nome = no[3]
            if nome in ambiente: return ambiente[nome]
            if nome in modulo.constantes:
                return self.constante(modulo, nome)
            if nome in modulo.funcoes:
                return self.funcao_do_modulo(modulo, nome)
            return self.construtor_valor(modulo, None, nome, [])
        if tipo_no == "chamada":
            nome = no[3]
            args = [self.expressao(a, ambiente, modulo) for a in no[4]]
            if nome in ambiente:
                return self.chama(ambiente[nome], args, modulo)
            if nome in modulo.funcoes:
                return self.chama(self.funcao_do_modulo(modulo, nome),
                                  args, modulo)
            return self.construtor_valor(modulo, None, nome, args)
        if tipo_no == "campo":
            base = no[3]
            if base[0] == "nome" and base[3][:1].isupper() and \
               base[3] not in ambiente:
                return self.construtor_valor(modulo, base[3], no[4], [])
            valor = self.expressao(base, ambiente, modulo)
            if isinstance(valor, (CorValor, PontoValor, VetorValor,
                                  ParadaValor, LuzValor,
                                  MaterialValor, Ponto3Valor,
                                  Vetor3Valor)):
                return getattr(valor, no[4])
            if isinstance(valor, tuple) and valor[0] == "registro":
                return valor[2][no[4]]
            if isinstance(valor, tuple) and valor[0] == "distinto":
                return valor[2]
            raise AssertionError("campo de não-registro")
        if tipo_no == "metodo":
            return self.metodo(no, ambiente, modulo)
        if tipo_no == "registro_literal":
            campos = {campo: self.expressao(expr, ambiente, modulo)
                      for campo, expr in no[4]}
            return ("registro", no[3], campos)
        if tipo_no == "com":
            valor = self.expressao(no[3], ambiente, modulo)
            campos = dict(valor[2])
            for campo, expr in no[4]:
                campos[campo] = self.expressao(expr, ambiente, modulo)
            return ("registro", valor[1], campos)
        if tipo_no == "lista":
            return tuple(self.expressao(i, ambiente, modulo) for i in no[3])
        if tipo_no == "mapa":
            return {self.expressao(c, ambiente, modulo):
                    self.expressao(v, ambiente, modulo) for c, v in no[3]}
        if tipo_no == "se":
            ramo = no[4] if self.expressao(no[3], ambiente, modulo) else no[5]
            return self.bloco_escopo(ramo, ambiente, modulo)
        if tipo_no == "caso":
            valor = self.expressao(no[3], ambiente, modulo)
            for padrao, corpo in no[4]:
                ligacoes = {}
                if self.casa(padrao, valor, ligacoes):
                    return self.bloco_escopo(corpo, ambiente, modulo, ligacoes)
            raise AssertionError("caso sem braço (conferidor devia barrar)")
        if tipo_no == "tente":
            valor = self.expressao(no[3], ambiente, modulo)
            if valor[2] in ("Certo", "Algum"): return valor[3][0]
            raise Propaga(valor)
        if tipo_no == "resultado":
            try:
                return certo(self.expressao(no[3], ambiente, modulo))
            except ContaErro as e:
                return erro_v(variante("ErroDeConta", e.variante))
        if tipo_no == "anonima":
            return Fechamento(no[3], no[5], dict(ambiente), modulo, self)
        if tipo_no == "e":
            return bool(self.expressao(no[3], ambiente, modulo)) and \
                   bool(self.expressao(no[4], ambiente, modulo))
        if tipo_no == "ou":
            return bool(self.expressao(no[3], ambiente, modulo)) or \
                   bool(self.expressao(no[4], ambiente, modulo))
        if tipo_no == "unaria":
            valor = self.expressao(no[4], ambiente, modulo)
            if no[3] == "não": return not valor
            return self.conta("-", 0, valor, no) if not isinstance(valor, float) \
                   else -valor
        if tipo_no == "binaria":
            e = self.expressao(no[4], ambiente, modulo)
            d = self.expressao(no[5], ambiente, modulo)
            if no[3] == "+" and isinstance(e, str): return e + d
            return self.conta(no[3], e, d, no)
        if tipo_no == "comparacao":
            e = self.expressao(no[4], ambiente, modulo)
            d = self.expressao(no[5], ambiente, modulo)
            op = no[3]
            if op == "==": return iguais(e, d)
            if op == "!=": return not iguais(e, d)
            ee = e[2] if isinstance(e, tuple) and e[0] == "distinto" else e
            dd = d[2] if isinstance(d, tuple) and d[0] == "distinto" else d
            return {"<": ee < dd, "<=": ee <= dd, ">": ee > dd,
                    ">=": ee >= dd}[op]
        raise AssertionError(f"expressão desconhecida {tipo_no}")
    def conta(self, op, e, d, no):
        if isinstance(e, float) or isinstance(d, float):
            if op == "+": return e + d
            if op == "-": return e - d
            if op == "*": return e * d
            if op == "/":
                if d != 0: return e / d
                if e == 0 or math.isnan(e): return math.nan
                return math.copysign(math.inf, e) * \
                    math.copysign(1.0, d)
            if op == "%":
                if d == 0 or math.isinf(e) or math.isnan(e) or \
                        math.isnan(d):
                    return math.nan
                return math.fmod(e, d)
        if op in ("/", "%") and d == 0:
            raise ContaErro("DivisãoPorZero",
                            f"divisão por zero em '{op}' (linha {no[1]})")
        if isinstance(e, Decimal) or isinstance(d, Decimal):
            e, d = Decimal(e), Decimal(d)
            try:
                # sem dicionário de operações: ele avaliaria todas,
                # e uma divisão escondida explodiria numa subtração
                if op == "+": r = e + d
                elif op == "-": r = e - d
                elif op == "*": r = e * d
                elif op == "/": r = e / d
                else: r = e % d
            except InvalidOperation:
                raise ContaErro("Estouro", f"conta Decimal estourou (linha {no[1]})")
            if len(r.as_tuple().digits) > 38:
                raise ContaErro("Estouro",
                                f"Decimal além de 38 dígitos (linha {no[1]})")
            return r
        if op == "+": r = e + d
        elif op == "-": r = e - d
        elif op == "*": r = e * d
        elif op == "/": r = abs(e) // abs(d) * (1 if (e < 0) == (d < 0) else -1)
        elif op == "%":
            r = abs(e) % abs(d) * (1 if e >= 0 else -1)
        if not (INT_MIN <= r <= INT_MAX):
            raise ContaErro("Estouro",
                            f"conta Inteiro estourou 64 bits (linha {no[1]})")
        return r
    def casa(self, padrao, valor, ligacoes):
        if padrao[0] == "pad_curinga": return True
        if padrao[0] == "pad_nome":
            ligacoes[padrao[3]] = valor; return True
        if padrao[0] == "pad_literal":
            return iguais(valor, padrao[4])
        if padrao[0] == "pad_variante":
            construtor, subs = padrao[4], padrao[5]
            if isinstance(valor, bool):
                return construtor == ("verdadeiro" if valor else "falso")
            if not (isinstance(valor, tuple) and valor[0] == "variante" and
                    valor[2] == construtor):
                return False
            return all(self.casa(s, v, ligacoes)
                       for s, v in zip(subs, valor[3]))
        return False
    def construtor_valor(self, modulo, tipo_nome, construtor, args):
        if construtor == "Algum": return algum(args[0])
        if construtor == "Nenhum": return NENHUM
        if construtor == "Certo": return certo(args[0])
        if construtor == "Erro": return erro_v(args[0])
        if tipo_nome is None and construtor in modulo.tipos and \
           modulo.tipos[construtor][0][0] == "distinto":
            return ("distinto", construtor, args[0])
        if tipo_nome is None:
            for nome, (corpo, _) in modulo.tipos.items():
                if corpo[0] == "variantes" and \
                   any(v == construtor for v, _ in corpo[1]):
                    tipo_nome = nome; break
        return variante(tipo_nome, construtor, *args)

    def _metodo_imagem(self, valor, nome, a):
        if nome == "largura": return valor.largura
        if nome == "altura": return valor.altura
        if nome == "quantidade":
            return valor.largura * valor.altura
        if nome == "está_vazio": return valor.largura == 0
        if nome == "obter":
            return algum(valor.em(a[0], a[1])) \
                if valor.dentro(a[0], a[1]) else NENHUM
        if nome == "preencher":
            em_lote = isinstance(valor.dados, bytearray)
            dados = valor.dados if em_lote else bytearray(valor.dados)
            for y in range(valor.altura):
                for x in range(valor.largura):
                    _pinta_pixel(dados, valor.largura, x, y,
                                 a[0], 1.0)
            return ImagemValor(valor.largura, valor.altura,
                               dados if em_lote else bytes(dados))
        if nome == "ponto":
            if not valor.dentro(a[0], a[1]):
                return valor
            em_lote = isinstance(valor.dados, bytearray)
            dados = valor.dados if em_lote else bytearray(valor.dados)
            _pinta_pixel(dados, valor.largura, a[0], a[1],
                         a[2], 1.0)
            return ImagemValor(valor.largura, valor.altura,
                               dados if em_lote else bytes(dados))
        if nome == "linha":
            de, para, espessura, cor = a
            if not _finito(de.x, de.y, para.x, para.y,
                           espessura) or espessura <= 0:
                return valor
            raio = espessura / 2.0
            dx, dy = para.x - de.x, para.y - de.y
            comprimento2 = dx * dx + dy * dy
            def dentro_linha(x, y):
                if comprimento2 == 0.0:
                    px, py = x - de.x, y - de.y
                    return px * px + py * py <= raio * raio
                parte = ((x - de.x) * dx + (y - de.y) * dy) / \
                    comprimento2
                parte = 0.0 if parte < 0.0 else \
                    1.0 if parte > 1.0 else parte
                px = x - (de.x + parte * dx)
                py = y - (de.y + parte * dy)
                return px * px + py * py <= raio * raio
            caixa = (min(de.x, para.x) - raio,
                     min(de.y, para.y) - raio,
                     max(de.x, para.x) + raio,
                     max(de.y, para.y) + raio)
            return _desenha_forma(valor, caixa, dentro_linha, cor)
        if nome in ("retângulo", "retângulo_contorno"):
            x, y, largura, altura = a[0], a[1], a[2], a[3]
            if nome == "retângulo":
                cor = a[4]
                if not _finito(x, y, largura, altura) or \
                        largura <= 0 or altura <= 0:
                    return valor
                return _desenha_forma(
                    valor, (x, y, x + largura, y + altura),
                    lambda px, py: x <= px < x + largura and
                    y <= py < y + altura, cor)
            espessura, cor = a[4], a[5]
            if not _finito(x, y, largura, altura, espessura) or \
                    largura <= 0 or altura <= 0 or espessura <= 0:
                return valor
            def dentro_contorno(px, py):
                fora = x <= px < x + largura and \
                    y <= py < y + altura
                dentro = x + espessura <= px < \
                    x + largura - espessura and \
                    y + espessura <= py < y + altura - espessura
                return fora and not dentro
            return _desenha_forma(
                valor, (x, y, x + largura, y + altura),
                dentro_contorno, cor)
        if nome in ("círculo", "círculo_contorno"):
            centro, raio = a[0], a[1]
            if nome == "círculo":
                cor = a[2]
                if not _finito(centro.x, centro.y, raio) or \
                        raio <= 0:
                    return valor
                return _desenha_forma(
                    valor,
                    (centro.x - raio, centro.y - raio,
                     centro.x + raio, centro.y + raio),
                    lambda px, py: (px - centro.x) * (px - centro.x) +
                    (py - centro.y) * (py - centro.y) <=
                    raio * raio, cor)
            espessura, cor = a[2], a[3]
            if not _finito(centro.x, centro.y, raio,
                           espessura) or raio <= 0 or \
                    espessura <= 0:
                return valor
            interno = raio - espessura
            def dentro_anel(px, py):
                d2 = (px - centro.x) * (px - centro.x) + \
                    (py - centro.y) * (py - centro.y)
                return d2 <= raio * raio and \
                    (interno <= 0 or d2 > interno * interno)
            return _desenha_forma(
                valor,
                (centro.x - raio, centro.y - raio,
                 centro.x + raio, centro.y + raio),
                dentro_anel, cor)
        if nome == "elipse":
            centro, raio_x, raio_y, rotação, cor = a
            if not _finito(centro.x, centro.y, raio_x, raio_y,
                           rotação) or raio_x <= 0 or raio_y <= 0:
                return valor
            cosseno, seno = math.cos(rotação), math.sin(rotação)
            alcance = math.hypot(raio_x, raio_y)
            def dentro_elipse(px, py):
                dx, dy = px - centro.x, py - centro.y
                u = dx * cosseno + dy * seno
                v = -dx * seno + dy * cosseno
                return (u / raio_x) * (u / raio_x) + \
                    (v / raio_y) * (v / raio_y) <= 1.0
            return _desenha_forma(
                valor,
                (centro.x - alcance, centro.y - alcance,
                 centro.x + alcance, centro.y + alcance),
                dentro_elipse, cor)
        if nome in ("triângulo", "polígono"):
            if nome == "triângulo":
                pontos, cor = a[:3], a[3]
            else:
                pontos, cor = a[0], a[1]
            if len(pontos) < 3 or not all(
                    _finito(p.x, p.y) for p in pontos):
                return valor
            def dentro_poligono(px, py):
                # regra par-ímpar: cruzar a borda um número
                # ímpar de vezes é estar dentro
                dentro = False
                j = len(pontos) - 1
                for i in range(len(pontos)):
                    xi, yi = pontos[i].x, pontos[i].y
                    xj, yj = pontos[j].x, pontos[j].y
                    if (yi > py) != (yj > py):
                        cruzamento = xi + (py - yi) * \
                            (xj - xi) / (yj - yi)
                        if px < cruzamento:
                            dentro = not dentro
                    j = i
                return dentro
            caixa = (min(p.x for p in pontos),
                     min(p.y for p in pontos),
                     max(p.x for p in pontos),
                     max(p.y for p in pontos))
            return _desenha_forma(valor, caixa, dentro_poligono,
                                  cor)
        if nome == "montador":
            return MontadorValor(valor.largura, valor.altura,
                                 bytearray(valor.dados))
        if nome == "misturar":
            return _imagem_misturar(valor, a[0], a[1], a[2])
        if nome == "desfocar":
            return _imagem_desfocar(valor, a[0])
        if nome == "brilho":
            borrada = _imagem_desfocar(valor, a[0])
            forca = max(0.0, _flut_seguro(a[1]))
            def somar_brilho(x, y, cor, borrada=borrada):
                g = borrada.em(x, y)
                lum = _cor_luminancia(g)
                canais = []
                for i in range(3):
                    v = cor.canais()[i] / 255.0 + \
                        g.canais()[i] / 255.0 * forca * lum
                    canais.append(_canal_de_flutuante(
                        min(1.0, max(0.0, v))))
                return CorValor(canais[0], canais[1], canais[2],
                                cor.alfa)
            return _imagem_transformar(valor, somar_brilho)
        if nome == "mapear_tom":
            exposicao = max(0.0, _flut_seguro(a[0], 1.0))
            contraste = _flut_seguro(a[1], 1.0)
            saturacao = max(0.0, _flut_seguro(a[2], 1.0))
            def tom(x, y, cor):
                lum = _cor_luminancia(cor)
                canais = []
                for i in range(3):
                    v = cor.canais()[i] / 255.0
                    v = lum + (v - lum) * saturacao
                    v = 1.0 - math.exp(-max(0.0, v) * exposicao)
                    v = (v - 0.5) * contraste + 0.5
                    canais.append(_canal_de_flutuante(
                        min(1.0, max(0.0, v))))
                return CorValor(canais[0], canais[1], canais[2],
                                cor.alfa)
            return _imagem_transformar(valor, tom)
        if nome == "vinheta":
            forca = _parte_presas(a[0])
            suavidade = min(0.99, max(0.01, _flut_seguro(a[1], 0.5)))
            cx = (valor.largura - 1) / 2.0
            cy = (valor.altura - 1) / 2.0
            maximo = math.hypot(cx, cy) or 1.0
            def escurecer(x, y, cor):
                d = math.hypot(x - cx, y - cy) / maximo
                t = min(1.0, max(0.0, (d - (1.0 - suavidade)) /
                                 suavidade))
                suave = t * t * (3.0 - 2.0 * t)
                fator = 1.0 - forca * suave
                return CorValor(
                    _canal_de_flutuante(cor.vermelho / 255.0 * fator),
                    _canal_de_flutuante(cor.verde / 255.0 * fator),
                    _canal_de_flutuante(cor.azul / 255.0 * fator),
                    cor.alfa)
            return _imagem_transformar(valor, escurecer)
        if nome == "reduzir":
            fator = max(1, min(16, a[0]))
            if fator == 1 or valor.largura == 0:
                return valor
            nova_l = (valor.largura + fator - 1) // fator
            nova_a = (valor.altura + fator - 1) // fator
            dados = bytearray(nova_l * nova_a * 4)
            for y in range(nova_a):
                for x in range(nova_l):
                    somas = [0.0, 0.0, 0.0, 0.0]
                    conta = 0
                    for dy in range(fator):
                        for dx in range(fator):
                            px, py = x * fator + dx, y * fator + dy
                            if px < valor.largura and py < valor.altura:
                                cor = valor.em(px, py)
                                alfa = cor.alfa / 255.0
                                for c in range(3):
                                    somas[c] += cor.canais()[c] / 255.0 * alfa
                                somas[3] += alfa
                                conta += 1
                    i = (y * nova_l + x) * 4
                    alfa_media = somas[3] / conta if conta else 0.0
                    for c in range(3):
                        media = somas[c] / conta if conta else 0.0
                        dados[i+c] = _canal_de_flutuante(
                            media / alfa_media if alfa_media > 0 else 0.0)
                    dados[i+3] = _canal_de_flutuante(alfa_media)
            return ImagemValor(nova_l, nova_a, bytes(dados))
        if nome == "textura_ruído":
            ruido, escala, cor1, cor2, forca, modo = a
            escala = escala if _finito(escala) and escala != 0 else 1.0
            def textura(x, y, cor):
                t = (ruido.fbm_torcido(x / escala, y / escala, 4,
                                       1.6) + 1.0) / 2.0
                tex = cor1.interpolar(cor2, t)
                return _cor_misturar(tex, cor, modo, forca)
            return _imagem_transformar(valor, textura)
        if nome == "iluminar_relevo":
            ruido, escala, forca, luz = a
            escala = escala if _finito(escala) and escala != 0 else 1.0
            material = MaterialValor(CorValor(255, 255, 255),
                                     0.55, 0.0, 1.0, 0.0)
            def relevo(x, y, cor):
                g = ruido.gradiente(x / escala, y / escala, 1.0)
                normal = VetorValor(-g.x * forca, -g.y * forca)
                sombreada = _cor_sombrear(
                    cor, normal, VetorValor(0.0, 0.0), luz, material)
                return sombreada.interpolar(cor, 0.15)
            return _imagem_transformar(valor, relevo)
        if nome == "névoa":
            cor_nevoa, forca, base = a
            forca = _parte_presas(forca)
            base = _parte_presas(base)
            def nevoa(x, y, cor):
                parte = y / max(1, valor.altura - 1)
                t = min(1.0, max(0.0, (parte - base) /
                                 max(0.01, 1.0 - base)))
                suave = t * t * (3.0 - 2.0 * t)
                alfa = int(math.floor(
                    cor_nevoa.alfa * forca * suave + 0.5))
                return CorValor(cor_nevoa.vermelho, cor_nevoa.verde,
                                cor_nevoa.azul, alfa).sobre(cor)
            return _imagem_transformar(valor, nevoa)
        if nome == "sobrepor":
            return _imagem_sobrepor(valor, a[0], a[1], a[2], a[3])
        if nome == "texto":
            return _imagem_texto(valor, a[0], a[1], a[2], a[3],
                                 a[4])
        if nome == "para_grade":
            return GradeValor(
                valor.largura, valor.altura,
                tuple(valor.em(x, y)
                      for y in range(valor.altura)
                      for x in range(valor.largura)))
        if nome == "para_png":
            return _imagem_para_png(valor)

    def _metodo_montador(self, valor, nome, a):
        if nome == "largura": return valor.largura
        if nome == "altura": return valor.altura
        if nome == "congelar":
            return ImagemValor(valor.largura, valor.altura,
                               bytes(valor.dados))
        if nome == "camada":
            base = ImagemValor(valor.largura, valor.altura,
                               bytes(valor.dados))
            valor.dados = bytearray(
                _imagem_misturar(base, a[0], a[1], a[2]).dados)
            return UNIDADE
        falsa = ImagemValor(valor.largura, valor.altura, valor.dados)
        resultado = self._metodo_imagem(falsa, nome, a)
        if isinstance(resultado, ImagemValor) and \
                not isinstance(resultado.dados, bytearray):
            valor.dados = bytearray(resultado.dados)
        return UNIDADE

    def metodo(self, no, ambiente, modulo):
        _, l, c, base, nome, args_no = no
        args = lambda: [self.expressao(a, ambiente, modulo) for a in args_no]
        if base[0] == "nome" and base[3][:1].isupper() and \
           base[3] not in ambiente and base[3] not in modulo.constantes:
            return self.metodo_de_tipo(base[3], nome, args())
        valor = self.expressao(base, ambiente, modulo)
        a = args()
        if isinstance(valor, Capacidade):
            return self.metodo_capacidade(valor, nome, a)
        if isinstance(valor, str):
            if nome == "quantidade": return len(valor)
            if nome == "está_vazio": return valor == ""
            if nome == "aparar": return valor.strip()
            if nome == "separar":
                return (valor,) if a[0] == "" else tuple(valor.split(a[0]))
            if nome == "conter": return a[0] in valor
            if nome == "para_octetos": return valor.encode("utf-8")
            if nome == "selo":
                return _selo_octetos(valor.encode("utf-8"))
        if isinstance(valor, bytes):
            if nome == "quantidade": return len(valor)
            if nome == "está_vazio": return len(valor) == 0
            if nome == "obter":
                return algum(valor[a[0]]) \
                    if 0 <= a[0] < len(valor) else NENHUM
            if nome == "fatiar":
                ini = min(max(a[0], 0), len(valor))
                fim = min(max(a[1], 0), len(valor))
                return valor[ini:fim] if fim > ini else b""
            if nome == "concatenar": return valor + a[0]
            if nome == "acrescentar":
                if not 0 <= a[0] <= 255:
                    return erro_v(variante("ErroDeTexto",
                                           "ForaDoIntervalo", a[0]))
                return certo(valor + bytes([a[0]]))
            if nome == "repetir":
                if a[0] <= 0 or not valor:
                    return b""
                if len(valor) * a[0] > INT_MAX:
                    raise ContaErro("Estouro",
                                    "octetos repetidos além de "
                                    "64 bits")
                return valor * a[0]
            if nome == "para_lista": return tuple(valor)
            if nome == "para_hexadecimal": return valor.hex()
            if nome in ("para_inteiro16", "para_inteiro32",
                        "para_inteiro64"):
                tamanho = int(nome[-2:]) // 8
                if len(valor) != tamanho:
                    return NENHUM
                ordem = "big" if a[0] else "little"
                return algum(int.from_bytes(
                    valor, ordem, signed=(tamanho == 8)))
            if nome == "crc32": return _crc32(valor)
            if nome == "adler32": return _adler32(valor)
            if nome == "comprimir":
                return zlib.compress(valor, 6)
            if nome == "descomprimir":
                # formato zlib (RFC 1950); teto de 256 MiB contra
                # bomba de descompressão, igual nos dois motores
                try:
                    objeto = zlib.decompressobj()
                    saida = objeto.decompress(valor, 256 * 1024 * 1024 + 1)
                    if len(saida) > 256 * 1024 * 1024 or \
                            objeto.unconsumed_tail or \
                            not objeto.eof or objeto.unused_data:
                        raise zlib.error("dados inválidos")
                    return certo(saida)
                except zlib.error:
                    return erro_v(variante("ErroDeCompressão",
                                           "DadosInválidos"))
            if nome == "selo": return _selo_octetos(valor)
            if nome == "para_texto":
                try: return certo(valor.decode("utf-8"))
                except UnicodeDecodeError:
                    return erro_v(variante("ErroDeTexto", "NãoÉUtf8"))
        # fatia 15C: cor, gradiente, geometria, tela e ruído
        if isinstance(valor, CorValor):
            if nome == "sobre": return valor.sobre(a[0])
            if nome == "com_alfa":
                return CorValor(valor.vermelho, valor.verde,
                                valor.azul, a[0])
            if nome == "interpolar":
                return valor.interpolar(a[0], a[1])
            if nome == "para_hexadecimal":
                return "#%02X%02X%02X%02X" % valor.canais()
            if nome == "misturar":
                return _cor_misturar(valor, a[0], a[1], a[2])
            if nome == "luminância":
                return _cor_luminancia(valor)
            if nome == "iridescente":
                paleta = _paleta_iridescente(a[0])
                return valor.interpolar(
                    CorValor(paleta.vermelho, paleta.verde,
                             paleta.azul, valor.alfa),
                    _parte_presas(a[1]))
            if nome == "sombrear":
                return _cor_sombrear(valor, a[0], a[1], a[2], a[3])
            if nome in ("para_linear", "de_linear"):
                expoente = 2.2 if nome == "para_linear" else 1.0 / 2.2
                canais = [_canal_de_flutuante(
                    (valor.canais()[i] / 255.0) ** expoente)
                    for i in range(3)]
                return CorValor(canais[0], canais[1], canais[2],
                                valor.alfa)
        if isinstance(valor, GradienteValor):
            if nome == "cor_em": return valor.cor_em(a[0])
            if nome == "é_radial": return valor.radial
        if isinstance(valor, PontoValor):
            if nome == "somar":
                return PontoValor(valor.x + a[0].x, valor.y + a[0].y)
            if nome == "diferença":
                return VetorValor(valor.x - a[0].x, valor.y - a[0].y)
            if nome == "distância":
                return math.hypot(valor.x - a[0].x, valor.y - a[0].y)
            if nome == "interpolar":
                return PontoValor(
                    _flut_interpolar(valor.x, a[0].x, a[1]),
                    _flut_interpolar(valor.y, a[0].y, a[1]))
        if isinstance(valor, VetorValor):
            if nome == "somar":
                return VetorValor(valor.x + a[0].x, valor.y + a[0].y)
            if nome == "subtrair":
                return VetorValor(valor.x - a[0].x, valor.y - a[0].y)
            if nome == "escalar":
                return VetorValor(valor.x * a[0], valor.y * a[0])
            if nome == "produto_escalar":
                return valor.x * a[0].x + valor.y * a[0].y
            if nome == "comprimento":
                return math.hypot(valor.x, valor.y)
            if nome == "normalizar":
                norma = math.hypot(valor.x, valor.y)
                if norma == 0.0 or not math.isfinite(norma):
                    return VetorValor(0.0, 0.0) \
                        if norma == 0.0 else VetorValor(
                            math.nan, math.nan)
                return VetorValor(valor.x / norma, valor.y / norma)
            if nome == "girar":
                cosseno, seno = math.cos(a[0]), math.sin(a[0])
                return VetorValor(valor.x * cosseno - valor.y * seno,
                                  valor.x * seno + valor.y * cosseno)
            if nome == "ângulo":
                return math.atan2(valor.y, valor.x)
            if nome == "refletir":
                norma = math.hypot(a[0].x, a[0].y)
                if norma == 0.0 or not math.isfinite(norma):
                    return valor
                nx, ny = a[0].x / norma, a[0].y / norma
                produto = valor.x * nx + valor.y * ny
                return VetorValor(valor.x - 2.0 * produto * nx,
                                  valor.y - 2.0 * produto * ny)
            if nome == "perpendicular":
                return VetorValor(-valor.y, valor.x)
            if nome == "produto_cruzado":
                return valor.x * a[0].y - valor.y * a[0].x
        if isinstance(valor, TransformacaoValor):
            if nome == "compor": return valor.compor(a[0])
            if nome == "aplicar": return valor.aplicar(a[0])
            if nome == "aplicar_vetor":
                return valor.aplicar_vetor(a[0])
            if nome == "inverter":
                determinante = valor.a * valor.d - valor.b * valor.c
                if determinante == 0.0 or \
                        not math.isfinite(determinante):
                    return NENHUM
                inversa = TransformacaoValor(
                    valor.d / determinante, -valor.b / determinante,
                    -valor.c / determinante, valor.a / determinante,
                    0.0, 0.0)
                deslocado = inversa.aplicar(
                    PontoValor(valor.e, valor.f))
                inversa.e, inversa.f = -deslocado.x, -deslocado.y
                return algum(inversa)
        if isinstance(valor, RuidoValor):
            if nome == "valor2d": return valor.valor2d(a[0], a[1])
            if nome == "fbm": return valor.fbm(a[0], a[1], a[2])
            if nome == "semente": return valor.semente
            if nome == "gradiente":
                return valor.gradiente(a[0], a[1], a[2])
            if nome == "crista":
                return valor.crista(a[0], a[1], a[2])
            if nome == "turbulência":
                return valor.turbulencia(a[0], a[1], a[2])
            if nome == "fbm_torcido":
                return valor.fbm_torcido(a[0], a[1], a[2], a[3])
        if isinstance(valor, BibliotecaEstrangeiraValor):
            if nome == "nome": return valor.nome
            if nome == "está_aberta": return valor.aberta
            if nome == "fechar":
                if valor.aberta:
                    valor.aberta = False
                    valor.geracao += 1
                    # dlclose de verdade fica com o sistema: fechar
                    # é invalidar o bilhete, não arrancar código que
                    # outra referência ainda possa estar executando
                return UNIDADE
            if nome == "declarar":
                if not valor.aberta:
                    return _erro_estrangeiro(
                        "BilheteVencido",
                        f"{valor.nome}: biblioteca fechada")
                analisada = _analisar_assinatura_estrangeira(a[1])
                if analisada is None:
                    return _erro_estrangeiro(
                        "AssinaturaInválida",
                        f"{a[1]}: esperado retorno(parâmetros) com "
                        "unidade/inteiro/inteiro32/flutuante/texto/"
                        "octetos/ponteiro, até 8 parâmetros, sem "
                        "retorno octetos")
                retorno, params = analisada
                if valor.falsa:
                    return _erro_estrangeiro(
                        "SímboloNãoEncontrado",
                        f"{valor.nome}.{a[0]} (biblioteca falsa)")
                try:
                    simbolo = getattr(valor.biblioteca, a[0])
                except AttributeError:
                    return _erro_estrangeiro(
                        "SímboloNãoEncontrado", f"{valor.nome}.{a[0]}")
                endereco = ctypes.cast(
                    simbolo, ctypes.c_void_p).value
                return certo(FuncaoEstrangeiraValor(
                    valor, a[0], a[1], retorno, params, endereco))
        if isinstance(valor, FuncaoEstrangeiraValor):
            if nome == "nome": return valor.nome
            if nome == "assinatura": return valor.assinatura
            if nome == "chamar":
                return _chamar_estrangeira(valor, list(a[0]))
        if isinstance(valor, ValorEstrangeiroValor):
            return self._metodo_valor_estrangeiro(valor, nome, a)
        if isinstance(valor, ImagemValor):
            return self._metodo_imagem(valor, nome, a)
        if isinstance(valor, MontadorValor):
            return self._metodo_montador(valor, nome, a)
        if isinstance(valor, MisturaValor):
            if nome == "nome": return _MISTURAS[valor.modo]
        # fatia 18: construtor nosso
        if isinstance(valor, Ponto3Valor):
            if nome == "somar":
                return Ponto3Valor(valor.x+a[0].x, valor.y+a[0].y,
                                   valor.z+a[0].z)
            if nome == "diferença":
                return Vetor3Valor(valor.x-a[0].x, valor.y-a[0].y,
                                   valor.z-a[0].z)
            if nome == "distância":
                return _norma3(_sub3(_t3(valor), _t3(a[0])))
            if nome == "interpolar":
                return Ponto3Valor(
                    _flut_interpolar(valor.x, a[0].x, a[1]),
                    _flut_interpolar(valor.y, a[0].y, a[1]),
                    _flut_interpolar(valor.z, a[0].z, a[1]))
        if isinstance(valor, Vetor3Valor):
            if nome == "somar":
                return Vetor3Valor(valor.x+a[0].x, valor.y+a[0].y,
                                   valor.z+a[0].z)
            if nome == "subtrair":
                return Vetor3Valor(valor.x-a[0].x, valor.y-a[0].y,
                                   valor.z-a[0].z)
            if nome == "escalar":
                return Vetor3Valor(valor.x*a[0], valor.y*a[0],
                                   valor.z*a[0])
            if nome == "produto_escalar":
                return _dot3(_t3(valor), _t3(a[0]))
            if nome == "produto_vetorial":
                return Vetor3Valor(*_cruz3(_t3(valor), _t3(a[0])))
            if nome == "comprimento":
                return _norma3(_t3(valor))
            if nome == "normalizar":
                norma = _norma3(_t3(valor))
                if norma == 0.0:
                    return Vetor3Valor(0.0, 0.0, 0.0)
                if not math.isfinite(norma):
                    return Vetor3Valor(math.nan, math.nan, math.nan)
                return Vetor3Valor(valor.x/norma, valor.y/norma,
                                   valor.z/norma)
            if nome == "refletir":
                normal = _normaliza3(_t3(a[0]))
                if normal == (0.0, 0.0, 0.0):
                    return valor
                produto = _dot3(_t3(valor), normal)
                return Vetor3Valor(*_sub3(
                    _t3(valor), _esc3(normal, 2.0*produto)))
        if isinstance(valor, FormaValor):
            if nome == "transformada":
                vazio_p = Ponto3Valor(0.0, 0.0, 0.0)
                vazio_v = Vetor3Valor(0.0, 0.0, 0.0)
                return FormaValor(8, a[0], vazio_p, vazio_p, vazio_v,
                                  0.0, 0.0, None, filhos=(valor,),
                                  rotacao=a[1], escala=a[2])
        if isinstance(valor, CenaValor):
            if nome == "com_forma":
                return CenaValor(valor.fundo,
                                 valor.formas + (a[0],), valor.luzes)
            if nome == "com_luz":
                return CenaValor(valor.fundo, valor.formas,
                                 valor.luzes + (a[0],))
            if nome == "quantidade_formas": return len(valor.formas)
            if nome == "quantidade_luzes": return len(valor.luzes)
            if nome == "renderizar":
                return _cena_renderizar(valor, a[0], a[1], a[2], a[3])
        if isinstance(valor, VideoValor):
            if nome == "quantidade_quadros":
                return len(valor.quadros)
            if nome == "largura": return valor.largura
            if nome == "altura": return valor.altura
            if nome == "duração":
                return len(valor.quadros) / \
                    valor.quadros_por_segundo
            if nome == "quadro":
                return algum(valor.quadros[a[0]]) \
                    if 0 <= a[0] < len(valor.quadros) else NENHUM
            if nome == "para_gif":
                return _video_para_gif(valor)
        if isinstance(valor, tuple) and not (valor and valor[0] in
                ("variante", "registro", "distinto")):
            if nome == "quantidade": return len(valor)
            if nome == "está_vazio": return len(valor) == 0
            if nome == "primeiro": return algum(valor[0]) if valor else NENHUM
            if nome == "último": return algum(valor[-1]) if valor else NENHUM
            if nome == "obter":
                return algum(valor[a[0]]) if 0 <= a[0] < len(valor) else NENHUM
            if nome == "conter": return any(iguais(x, a[0]) for x in valor)
            if nome == "acrescentar": return valor + (a[0],)
            if nome == "remover":
                lista = list(valor)
                for i, x in enumerate(lista):
                    if iguais(x, a[0]): del lista[i]; break
                return tuple(lista)
            if nome == "transformar":
                return tuple(self.chama(a[0], [x], modulo) for x in valor)
            if nome == "filtrar":
                return tuple(x for x in valor if self.chama(a[0], [x], modulo))
            if nome == "buscar":
                for x in valor:
                    if self.chama(a[0], [x], modulo): return algum(x)
                return NENHUM
            if nome == "reduzir":
                acc = a[0]
                for x in valor: acc = self.chama(a[1], [acc, x], modulo)
                return acc
            if nome == "ordenar":
                def chave(x):
                    interno = x[2] if isinstance(x, tuple) and \
                        x and x[0] == "distinto" else x
                    if isinstance(interno, float):
                        # ordem total de ordenar (seção 7.2):
                        # -infinito < finito < infinito < não-número;
                        # -0 e 0 empatam e a ordenação estável
                        # mantém a ordem de entrada
                        if math.isnan(interno): return (2, 0.0)
                        return (1, interno)
                    return (0, interno)
                return tuple(sorted(valor, key=chave))
            if nome == "juntar": return a[0].join(valor)
            if nome == "fatiar":
                ini = min(max(a[0], 0), len(valor))
                fim = min(max(a[1], 0), len(valor))
                return valor[ini:fim] if fim > ini else ()
            if nome == "inverter": return valor[::-1]
            if nome == "concatenar": return valor + a[0]
            if nome == "definir":
                if not 0 <= a[0] < len(valor): return NENHUM
                lista = list(valor); lista[a[0]] = a[1]
                return algum(tuple(lista))
            if nome == "inserir":
                if not 0 <= a[0] <= len(valor): return NENHUM
                lista = list(valor); lista.insert(a[0], a[1])
                return algum(tuple(lista))
            if nome == "remover_em":
                if not 0 <= a[0] < len(valor): return NENHUM
                lista = list(valor); del lista[a[0]]
                return algum(tuple(lista))
        if isinstance(valor, IntervaloValor):
            if nome == "início": return valor.inicio
            if nome == "fim": return valor.fim
            if nome == "passo": return valor.passo
            if nome == "quantidade":
                return _intervalo_quantidade(valor)
            if nome == "está_vazio": return valor.quantidade() == 0
            if nome == "conter": return valor.contem(a[0])
            if nome == "primeiro":
                return algum(valor.inicio) \
                    if valor.quantidade() else NENHUM
            if nome == "último":
                ultimo = valor.ultimo()
                return algum(ultimo) if ultimo is not None else NENHUM
            if nome == "para_lista":
                _intervalo_quantidade(valor)
                return tuple(valor.valores())
            if nome == "transformar":
                return tuple(self.chama(a[0], [x], modulo)
                             for x in valor.valores())
            if nome == "filtrar":
                return tuple(x for x in valor.valores()
                             if self.chama(a[0], [x], modulo))
            if nome == "reduzir":
                acc = a[0]
                for x in valor.valores():
                    acc = self.chama(a[1], [acc, x], modulo)
                return acc
        if isinstance(valor, GradeValor):
            if nome == "largura": return valor.largura
            if nome == "altura": return valor.altura
            if nome == "quantidade":
                return valor.largura * valor.altura
            if nome == "está_vazio": return not valor.dados
            if nome == "obter":
                return algum(valor.em(a[0], a[1])) \
                    if valor.dentro(a[0], a[1]) else NENHUM
            if nome == "definir":
                if not valor.dentro(a[0], a[1]): return NENHUM
                dados = list(valor.dados)
                dados[a[1] * valor.largura + a[0]] = a[2]
                return algum(GradeValor(valor.largura, valor.altura,
                                        tuple(dados)))
            if nome == "transformar":
                return GradeValor(
                    valor.largura, valor.altura,
                    tuple(self.chama(a[0], [x], modulo)
                          for x in valor.dados))
            if nome == "vizinhos":
                # 4 vizinhos ortogonais em ordem de leitura:
                # cima, esquerda, direita, baixo; ponto fora da
                # grade não tem vizinho
                if not valor.dentro(a[0], a[1]): return ()
                return tuple(valor.em(x, y) for x, y in
                             ((a[0], a[1] - 1), (a[0] - 1, a[1]),
                              (a[0] + 1, a[1]), (a[0], a[1] + 1))
                             if valor.dentro(x, y))
            if nome == "para_lista": return valor.dados
        if isinstance(valor, dict):
            if nome == "quantidade": return len(valor)
            if nome == "está_vazio": return len(valor) == 0
            if nome == "obter":
                return algum(valor[a[0]]) if a[0] in valor else NENHUM
            if nome == "conter": return a[0] in valor
            if nome == "definir": return {**valor, a[0]: a[1]}
            if nome == "remover":
                return {k: v for k, v in valor.items() if k != a[0]}
            if nome == "chaves": return tuple(sorted(valor.keys(), key=chave_ordenacao))
            if nome == "valores":
                return tuple(valor[k] for k in sorted(valor.keys(), key=chave_ordenacao))
        if isinstance(valor, (frozenset, set)):
            if nome == "quantidade": return len(valor)
            if nome == "está_vazio": return len(valor) == 0
            if nome == "conter": return a[0] in valor
            if nome == "acrescentar": return frozenset(set(valor) | {a[0]})
            if nome == "remover": return frozenset(set(valor) - {a[0]})
            if nome == "para_lista":
                return tuple(sorted(valor, key=chave_ordenacao))
        # conta de verdade (fatia 15A): método do valor; operação
        # sem dono (constante, interpolar, passo_suave) é função
        # do tipo Flutuante, em metodo_de_tipo
        if isinstance(valor, float):
            simples = {"seno": math.sin, "cosseno": math.cos,
                       "tangente": math.tan, "arco_seno": math.asin,
                       "arco_cosseno": math.acos,
                       "arco_tangente": math.atan,
                       "exponencial": math.exp,
                       "logaritmo": math.log,
                       "logaritmo10": math.log10,
                       "logaritmo2": math.log2,
                       "raiz_quadrada": math.sqrt,
                       "raiz_cúbica": math.cbrt}
            if nome in simples:
                return _flut_dominio(simples[nome], valor)
            if nome == "arco_tangente2":
                return math.atan2(valor, a[0])
            if nome == "potência":
                try:
                    return math.pow(valor, a[0])
                except ValueError:
                    if valor == 0 and a[0] < 0:
                        # polo: 0 elevado a negativo é infinito,
                        # com sinal se a base é -0 e o expoente
                        # é inteiro ímpar (IEEE/libm)
                        impar = math.isfinite(a[0]) and \
                            a[0] == math.floor(a[0]) and \
                            int(a[0]) % 2 == 1
                        return -math.inf if impar and \
                            math.copysign(1.0, valor) < 0 else math.inf
                    return math.nan
                except OverflowError:
                    negativo = valor < 0 and \
                        a[0] == math.floor(a[0]) and int(a[0]) % 2 == 1 \
                        if math.isfinite(a[0]) else False
                    return -math.inf if negativo else math.inf
            if nome == "hipotenusa":
                return math.hypot(valor, a[0])
            if nome == "absoluto": return abs(valor)
            if nome == "sinal": return _flut_sinal(valor)
            if nome == "mínimo": return _flut_minimo(valor, a[0])
            if nome == "máximo": return _flut_maximo(valor, a[0])
            if nome == "limitar":
                return _flut_limitar(valor, a[0], a[1])
            if nome == "piso":
                return math.copysign(float(math.floor(valor)), valor) \
                    if math.isfinite(valor) else valor
            if nome == "teto":
                return math.copysign(float(math.ceil(valor)), valor) \
                    if math.isfinite(valor) else valor
            if nome == "arredondar":
                # meio-para-par, como o Decimal de 38 dígitos
                return math.copysign(float(round(valor)), valor) \
                    if math.isfinite(valor) else valor
            if nome == "truncar":
                return math.copysign(float(math.trunc(valor)), valor) \
                    if math.isfinite(valor) else valor
            if nome == "fração":
                if not math.isfinite(valor): return math.nan
                return math.modf(valor)[0]
            if nome == "módulo_euclidiano":
                return _flut_modulo_euclidiano(valor, a[0])
            if nome == "é_finito": return math.isfinite(valor)
            if nome == "é_infinito": return math.isinf(valor)
            if nome == "é_não_número": return math.isnan(valor)
            if nome == "suavizar":
                if math.isnan(valor): return math.nan
                parte = min(1.0, max(0.0, valor))
                return parte * parte * (3.0 - 2.0 * parte)
            if nome == "para_inteiro":
                if math.isnan(valor):
                    return erro_v(variante("ErroDeConta",
                                           "NãoÉInteiro"))
                truncado = math.trunc(valor) if \
                    math.isfinite(valor) else None
                if truncado is None or \
                        not (INT_MIN <= truncado <= INT_MAX):
                    return erro_v(variante("ErroDeConta", "Estouro"))
                return certo(truncado)
            if nome == "para_decimal":
                if not math.isfinite(valor):
                    return erro_v(variante("ErroDeConta",
                                           "NãoÉDecimal"))
                # representação decimal mais curta que volta ao
                # mesmo flutuante (a de para_texto)
                return certo(Decimal(repr(valor)))
        if type(valor) is int:
            if nome == "para_flutuante": return float(valor)
            if nome == "absoluto":
                if valor == INT_MIN:
                    raise ContaErro("Estouro",
                        "absoluto de -9223372036854775808 estoura "
                        "64 bits")
                return abs(valor)
            if nome == "sinal":
                return (valor > 0) - (valor < 0)
            if nome == "mínimo": return min(valor, a[0])
            if nome == "máximo": return max(valor, a[0])
            if nome == "limitar":
                if a[0] > a[1]:
                    raise ContaErro("IntervaloVazio",
                        "limitar com mínimo maior que o máximo")
                return min(max(valor, a[0]), a[1])
            if nome == "módulo_euclidiano":
                if a[0] == 0:
                    raise ContaErro("DivisãoPorZero",
                        "módulo euclidiano por zero")
                return valor % abs(a[0])
            # fatia 15C: bits em 64 com sinal; deslocamento fora
            # de 0-63 é definido (≥64 esvazia/satura o sinal,
            # negativo desloca para o outro lado)
            if nome == "e_bits":
                return _de64((valor & _MASCARA64) &
                             (a[0] & _MASCARA64))
            if nome == "ou_bits":
                return _de64((valor & _MASCARA64) |
                             (a[0] & _MASCARA64))
            if nome == "ou_exclusivo":
                return _de64((valor & _MASCARA64) ^
                             (a[0] & _MASCARA64))
            if nome == "inverter_bits":
                return _de64(~valor & _MASCARA64)
            if nome in ("deslocar_esquerda", "deslocar_direita"):
                quantidade = a[0] if nome == "deslocar_esquerda" \
                    else -a[0]
                if quantidade >= 64:
                    return 0
                if quantidade <= -64:
                    return -1 if valor < 0 else 0
                if quantidade >= 0:
                    return _de64((valor & _MASCARA64) <<
                                 quantidade & _MASCARA64)
                return valor >> (-quantidade)
            if nome == "selo": return _selo_inteiro(valor)
        if isinstance(valor, Decimal) and nome == "para_flutuante":
            return float(valor)
        if nome == "para_percentual":
            return decimal_para_percentual(valor)
        if nome == "para_texto":
            if isinstance(valor, bool):
                return "verdadeiro" if valor else "falso"
            if isinstance(valor, Decimal):
                return format(valor, "f").replace(".", ",")
            if isinstance(valor, datetime):
                return valor.strftime("%Y-%m-%dT%H:%M:%SZ")
            return str(valor)
        if nome == "para_decimal": return Decimal(valor)
        if nome == "para_inteiro":
            if valor != valor.to_integral_value():
                return erro_v(variante("ErroDeConta", "NãoÉInteiro"))
            if not (INT_MIN <= int(valor) <= INT_MAX):
                return erro_v(variante("ErroDeConta", "Estouro"))
            return certo(int(valor))
        if isinstance(valor, datetime):
            if nome == "somar": return valor + timedelta(seconds=a[0])
            if nome == "diferença":
                return int((valor - a[0]).total_seconds())
        if nome == "em_segundos": return valor
        raise AssertionError(f"método não implementado {nome}")
    def metodo_de_tipo(self, tipo_nome, nome, a):
        if nome in ("falsa", "falso", "falsos") and tipo_nome in CAPACIDADES:
            dados = a[0] if a else None
            if tipo_nome == "EscritaDeArquivos": dados = {}
            if tipo_nome == "Diário": dados = "falso"
            if tipo_nome == "Aleatório": dados = GeradorAleatorio(a[0])
            if tipo_nome == "Estrangeiras": dados = tuple(a[0])
            return Capacidade(tipo_nome, dados)
        if tipo_nome == "ValorEstrangeiro":
            if nome == "de_inteiro":
                return ValorEstrangeiroValor("inteiro", a[0])
            if nome == "de_flutuante":
                return ValorEstrangeiroValor("flutuante", a[0])
            if nome == "de_texto":
                return ValorEstrangeiroValor("texto", a[0])
            if nome == "de_octetos":
                return ValorEstrangeiroValor("octetos", bytes(a[0]))
            if nome == "nulo":
                return ValorEstrangeiroValor("nulo")
            if nome == "unidade":
                return ValorEstrangeiroValor("unidade")
            if nome == "célula":
                return ValorEstrangeiroValor(
                    "célula", buffer=ctypes.create_string_buffer(8))
            if nome == "memória":
                if a[0] < 0:
                    raise ContaErro("Estouro",
                                    "memória estrangeira negativa")
                return ValorEstrangeiroValor(
                    "memória",
                    buffer=ctypes.create_string_buffer(max(a[0], 1)))
        if tipo_nome == "Flutuante" and nome in CONSTANTES_FLUTUANTE:
            return CONSTANTES_FLUTUANTE[nome]
        if tipo_nome == "Flutuante" and nome == "interpolar":
            return _flut_interpolar(a[0], a[1], a[2])
        if tipo_nome == "Flutuante" and nome == "passo_suave":
            return _flut_passo_suave(a[0], a[1], a[2])
        if tipo_nome == "Intervalo" and nome == "de":
            return IntervaloValor(a[0], a[1], 1)
        if tipo_nome == "Intervalo" and nome == "com_passo":
            return IntervaloValor(a[0], a[1], a[2])
        if tipo_nome == "Lista" and nome == "gerar":
            return tuple(self.chama(a[1], [i], None)
                         for i in range(max(a[0], 0)))
        if tipo_nome == "Lista" and nome == "repetir":
            return tuple(a[0] for _ in range(max(a[1], 0)))
        if tipo_nome == "Grade" and nome == "criar":
            largura, altura = _grade_dimensoes(a[0], a[1])
            return GradeValor(largura, altura,
                              tuple(a[2] for _ in
                                    range(largura * altura)))
        if tipo_nome == "Grade" and nome == "gerar":
            largura, altura = _grade_dimensoes(a[0], a[1])
            return GradeValor(
                largura, altura,
                tuple(self.chama(a[2], [x, y], None)
                      for y in range(altura) for x in range(largura)))
        if tipo_nome == "Lista" and nome == "vazia": return ()
        if tipo_nome == "Mapa" and nome == "vazio": return {}
        if tipo_nome == "Conjunto" and nome == "vazio": return frozenset()
        if tipo_nome == "Conjunto" and nome == "de": return frozenset(a[0])
        if tipo_nome == "Octetos" and nome == "de":
            for numero in a[0]:
                if not 0 <= numero <= 255:
                    return erro_v(variante("ErroDeTexto",
                                           "ForaDoIntervalo", numero))
            return certo(bytes(a[0]))
        # fatia 15C: construtores de cor/geometria/tela/ruído
        if tipo_nome == "Cor" and nome == "rgba":
            return CorValor(a[0], a[1], a[2], a[3])
        if tipo_nome == "Cor" and nome == "rgb":
            return CorValor(a[0], a[1], a[2], 255)
        if tipo_nome == "Cor" and nome == "de_hexadecimal":
            texto = a[0]
            if re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?",
                            texto):
                canais = [int(texto[i:i + 2], 16)
                          for i in range(1, len(texto), 2)]
                if len(canais) == 3:
                    canais.append(255)
                return certo(CorValor(*canais))
            return erro_v(variante("ErroDeAnálise",
                                   "FormatoInválido", texto))
        if tipo_nome == "Gradiente" and nome in ("linear", "radial"):
            return GradienteValor(nome == "radial",
                                  [ParadaValor(0.0, a[0]),
                                   ParadaValor(1.0, a[1])])
        if tipo_nome == "Gradiente" and nome == "de_paradas":
            return GradienteValor(False, list(a[0]))
        if tipo_nome == "Parada" and nome == "de":
            return ParadaValor(a[0], a[1])
        if tipo_nome == "Ponto" and nome == "de":
            return PontoValor(a[0], a[1])
        if tipo_nome == "Ponto" and nome == "origem":
            return PontoValor(0.0, 0.0)
        if tipo_nome == "Vetor" and nome == "de":
            return VetorValor(a[0], a[1])
        if tipo_nome == "Vetor" and nome == "zero":
            return VetorValor(0.0, 0.0)
        if tipo_nome == "Transformação":
            if nome == "identidade":
                return TransformacaoValor(1.0, 0.0, 0.0, 1.0,
                                          0.0, 0.0)
            if nome == "transladar":
                return TransformacaoValor(1.0, 0.0, 0.0, 1.0,
                                          a[0], a[1])
            if nome == "girar":
                cosseno, seno = math.cos(a[0]), math.sin(a[0])
                return TransformacaoValor(cosseno, -seno, seno,
                                          cosseno, 0.0, 0.0)
            if nome == "escalar":
                return TransformacaoValor(a[0], 0.0, 0.0, a[1],
                                          0.0, 0.0)
            if nome == "cisalhar":
                return TransformacaoValor(1.0, a[0], a[1], 1.0,
                                          0.0, 0.0)
        if tipo_nome == "Imagem" and nome == "criar":
            return _imagem_criar(a[0], a[1], a[2])
        if tipo_nome == "Imagem" and nome == "de_grade":
            grade = a[0]
            dados = bytearray()
            for cor in grade.dados:
                dados += bytes(cor.canais())
            return ImagemValor(grade.largura, grade.altura,
                               bytes(dados))
        if tipo_nome == "Ruído" and nome == "com_semente":
            return RuidoValor(a[0])
        if tipo_nome == "Mistura" and nome in _MISTURAS:
            return MisturaValor(_MISTURAS.index(nome))
        if tipo_nome == "Luz" and nome == "direcional":
            return LuzValor(a[0], a[1], a[2])
        if tipo_nome == "Material" and nome == "de":
            return MaterialValor(a[0], a[1], a[2], a[3], a[4])
        if tipo_nome == "Material" and nome == "físico":
            return MaterialValor(a[0], a[1], a[2], a[3], a[4],
                                 a[5], a[6], a[7])
        if tipo_nome == "Material" and nome in (
                "vidro", "pele", "cabelo", "tecido",
                "metal_gasto"):
            # receitas nomeadas das superfícies das imagens:
            # vidro transmite, pele espalha por dentro, cabelo
            # brilha ao longo da mecha, tecido é fosco com
            # trama, metal gasto reflete tingido e áspero
            receitas = {
                "vidro": (0.06, 0.0, 0.0, 0.1, 0.92, 0.0, 0.0),
                "pele": (0.55, 0.0, 0.35, 0.0, 0.0, 0.65, 0.0),
                "cabelo": (0.42, 0.1, 0.5, 0.25, 0.0, 0.1, 0.85),
                "tecido": (0.92, 0.0, 0.7, 0.0, 0.0, 0.15, 0.2),
                "metal_gasto": (0.48, 0.9, 0.65, 0.05, 0.0, 0.0,
                                0.45),
            }
            return MaterialValor(a[0], *receitas[nome])
        # fatia 18: construtor nosso
        if tipo_nome == "Ponto3" and nome == "de":
            return Ponto3Valor(a[0], a[1], a[2])
        if tipo_nome == "Ponto3" and nome == "origem":
            return Ponto3Valor(0.0, 0.0, 0.0)
        if tipo_nome == "Vetor3" and nome == "de":
            return Vetor3Valor(a[0], a[1], a[2])
        if tipo_nome == "Vetor3" and nome == "zero":
            return Vetor3Valor(0.0, 0.0, 0.0)
        if tipo_nome == "Textura":
            if nome == "lisa":
                return TexturaValor(0, a[0], a[0], 1.0)
            if nome in ("xadrez", "listras", "pontos"):
                modo = {"xadrez": 1, "listras": 2, "pontos": 4}[nome]
                semente = 7 if nome == "pontos" else -1
                return TexturaValor(modo, a[0], a[1], a[2], semente)
            if nome == "ruído":
                return TexturaValor(3, a[1], a[2], a[3], a[0].semente)
        if tipo_nome == "Superfície" and nome == "de":
            return SuperficieValor(a[0], a[1])
        if tipo_nome == "Forma":
            vazio_p = Ponto3Valor(0.0, 0.0, 0.0)
            vazio_v = Vetor3Valor(0.0, 0.0, 0.0)
            if nome == "esfera":
                return FormaValor(0, a[0], vazio_p, vazio_p, vazio_v,
                                  a[1], 0.0, a[2])
            if nome == "elipsoide":
                return FormaValor(1, a[0], vazio_p, vazio_p, a[1],
                                  0.0, 0.0, a[2])
            if nome == "caixa":
                return FormaValor(2, a[0], vazio_p, vazio_p, a[1],
                                  0.0, 0.0, a[2])
            if nome == "plano":
                return FormaValor(3, a[0], vazio_p, vazio_p, a[1],
                                  0.0, 0.0, a[2])
            if nome == "cilindro":
                return FormaValor(4, a[0], vazio_p, vazio_p, a[1],
                                  a[2], a[3], a[4])
            if nome == "triângulo":
                return FormaValor(5, a[0], a[1], a[2], vazio_v,
                                  0.0, 0.0, a[3])
            if nome == "malha":
                vertices, indices = tuple(a[0]), tuple(a[1])
                centro, raio = _envolvente_malha(vertices)
                return FormaValor(
                    6, centro, vazio_p, vazio_p, vazio_v, raio, 0.0,
                    a[2], vertices=vertices, indices=indices,
                    normais=_malha_normais(vertices, indices))
            if nome == "grupo":
                filhos = tuple(a[0])
                centro, raio = _envolvente_grupo(filhos)
                return FormaValor(7, centro, vazio_p, vazio_p,
                                  vazio_v, raio, 0.0, None,
                                  filhos=filhos)
        if tipo_nome == "Luz3":
            vazio_p = Ponto3Valor(0.0, 0.0, 0.0)
            vazio_v = Vetor3Valor(0.0, 0.0, 0.0)
            if nome == "pontual":
                return Luz3Valor(0, a[0], vazio_v, a[1], a[2])
            if nome == "direcional":
                return Luz3Valor(1, vazio_p, a[0], a[1], a[2])
            if nome == "ambiente":
                return Luz3Valor(2, vazio_p, vazio_v, a[0], a[1])
            if nome == "área":
                return Luz3Valor(3, a[0], vazio_v, a[1], a[2],
                                 a[3])
        if tipo_nome == "Câmera" and nome == "de":
            return CameraValor(a[0], a[1], a[2], a[3])
        if tipo_nome == "Câmera" and nome == "fotográfica":
            return CameraValor(a[0], a[1], a[2], a[3], a[4],
                               a[5])
        if tipo_nome == "Cena" and nome == "de":
            return CenaValor(a[0])
        if tipo_nome == "Vídeo" and nome == "de":
            return VideoValor(a[0], a[1])
        if tipo_nome == "Octetos" and nome in (
                "de_inteiro16", "de_inteiro32", "de_inteiro64"):
            tamanho = int(nome[-2:]) // 8
            ordem = "big" if a[1] else "little"
            return (a[0] & ((1 << (tamanho * 8)) - 1)).to_bytes(
                tamanho, ordem)
        if tipo_nome == "Octetos" and nome == "de_hexadecimal":
            texto = a[0]
            if len(texto) % 2 == 0 and \
                    re.fullmatch(r"[0-9a-fA-F]*", texto):
                return certo(bytes.fromhex(texto))
            return erro_v(variante("ErroDeAnálise",
                                   "FormatoInválido", texto))
        if nome == "analisar":
            texto = a[0]
            def falha(variante_nome):
                return erro_v(variante("ErroDeAnálise", variante_nome, texto))
            if texto != texto.strip() or texto == "":
                return falha("FormatoInválido")
            try:
                if tipo_nome == "Inteiro":
                    if not re.fullmatch(r"[+-]?\d+", texto):
                        return falha("FormatoInválido")
                    v = int(texto)
                    if not (INT_MIN <= v <= INT_MAX):
                        return falha("ForaDoIntervalo")
                    return certo(v)
                if tipo_nome == "Decimal":
                    try:
                        return certo(analisar_decimal(texto))
                    except _AnaliseFalha as f:
                        return falha(f.variante_nome)
                if tipo_nome == "Flutuante":
                    if not re.fullmatch(
                            r"[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?",
                            texto):
                        return falha("FormatoInválido")
                    v = float(texto.replace(",", "."))
                    if math.isinf(v):
                        return falha("ForaDoIntervalo")
                    return certo(v)
                if tipo_nome == "Data":
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto):
                        return certo(datetime.strptime(texto, "%Y-%m-%d")
                                     .replace(tzinfo=timezone.utc))
                    if re.fullmatch(
                            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", texto):
                        return certo(datetime.strptime(
                            texto, "%Y-%m-%dT%H:%M:%SZ")
                            .replace(tzinfo=timezone.utc))
                    return falha("FormatoInválido")
            except (ValueError, InvalidOperation):
                return falha("FormatoInválido")
        if tipo_nome == "Duração":
            fator = {"de_segundos": 1, "de_minutos": 60, "de_horas": 3600}[nome]
            return a[0] * fator
        # Tipo.Construtor
        return variante(tipo_nome, nome, *a)
    def caminho_seguro(self, cap, caminho):
        """None se fora do alcance; senão caminho absoluto sob a
        raiz. Conferência real (fatia 15C): .., caminho absoluto
        e elo simbólico que aponta para fora são ForaDoAlcance —
        resolve o ancestral existente e confere dentro da raiz
        resolvida, igual no nativo."""
        if os.path.isabs(caminho) or cap.restricao == "\x00fora":
            return None
        raiz = self.raiz
        if cap.restricao:
            raiz = os.path.join(raiz, cap.restricao)
        raiz = os.path.normpath(raiz)
        alvo = os.path.normpath(os.path.join(raiz, caminho))
        if os.path.commonpath([alvo, raiz]) != raiz:
            return None
        raiz_real = os.path.realpath(raiz)
        ancestral = alvo
        resto = []
        while not os.path.lexists(ancestral):
            pai = os.path.dirname(ancestral)
            if pai == ancestral:
                break
            resto.append(os.path.basename(ancestral))
            ancestral = pai
        resolvido = os.path.join(os.path.realpath(ancestral),
                                 *reversed(resto))
        if os.path.commonpath([resolvido, raiz_real]) != raiz_real:
            return None
        return alvo
    def _metodo_valor_estrangeiro(self, valor, nome, a):
        if nome == "é_nulo": return valor.tipo == "nulo"
        if nome == "é_ponteiro":
            return valor.tipo in ("ponteiro", "célula", "memória")
        if nome == "selo":
            base = {"unidade": 0, "inteiro": valor.valor or 0,
                    "flutuante": int.from_bytes(
                        __import__("struct").pack("<d", valor.valor or 0.0),
                        "little", signed=True),
                    "texto": _selo_octetos(
                        (valor.valor or "").encode("utf-8")),
                    "octetos": _selo_octetos(valor.valor or b""),
                    "ponteiro": valor.valor or 0, "nulo": 0,
                    "célula": valor.endereco() or 0,
                    "memória": valor.endereco() or 0}[valor.tipo]
            return _selo_inteiro(base + valor.geracao)
        if nome == "como_inteiro":
            return algum(valor.valor) if valor.tipo == "inteiro" \
                else NENHUM
        if nome == "como_flutuante":
            return algum(valor.valor) if valor.tipo == "flutuante" \
                else NENHUM
        if nome == "como_texto":
            if valor.tipo == "texto": return algum(valor.valor)
            if valor.tipo == "ponteiro" and valor.valor and \
                    not valor.bilhete_vencido():
                try:
                    return algum(ctypes.cast(
                        valor.valor, ctypes.c_char_p).value
                        .decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    return NENHUM
            return NENHUM
        if nome == "como_ponteiro":
            # nulo estrangeiro vira Nenhum de verdade: caso cobrado
            if valor.tipo == "nulo" or valor.bilhete_vencido():
                return NENHUM
            if valor.tipo in ("ponteiro", "célula", "memória"):
                return algum(valor)
            return NENHUM
        if nome == "como_octetos":
            if valor.tipo == "octetos": return algum(bytes(valor.valor))
            if valor.tipo in ("célula", "memória"):
                return algum(bytes(valor.buffer.raw))
            return NENHUM
        # leitura/escrita em ponteiro: bilhete conferido antes de
        # tocar memória; deslocamento é a planta estrangeira que a
        # intérprete declarou conhecer
        if valor.bilhete_vencido():
            return _erro_estrangeiro(
                "BilheteVencido", "valor estrangeiro de biblioteca "
                "fechada")
        endereco = valor.endereco()
        if nome == "conteúdo":
            if valor.tipo != "célula":
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"conteúdo é de célula, não de {valor.tipo}")
            guardado = int.from_bytes(valor.buffer.raw, "little")
            if not guardado:
                return certo(ValorEstrangeiroValor(
                    "nulo", None, valor.biblioteca, valor.geracao))
            return certo(ValorEstrangeiroValor(
                "ponteiro", guardado, valor.biblioteca, valor.geracao))
        if endereco is None or endereco == 0:
            return _erro_estrangeiro(
                "ArgumentoInválido",
                f"{nome} sobre {valor.tipo}: esperado ponteiro vivo")
        if nome == "avançar":
            return certo(ValorEstrangeiroValor(
                "ponteiro", endereco + a[0], valor.biblioteca,
                valor.geracao))
        if nome == "ler_inteiro":
            if a[1] not in (1, 2, 4, 8):
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"tamanho {a[1]}: esperado 1, 2, 4 ou 8 octetos")
            dados = ctypes.string_at(endereco + a[0], a[1])
            return certo(int.from_bytes(dados, "little", signed=True))
        if nome == "ler_flutuante":
            dados = ctypes.string_at(endereco + a[0], 8)
            return certo(__import__("struct").unpack("<d", dados)[0])
        if nome == "ler_texto":
            bruto = ctypes.cast(endereco + a[0],
                                ctypes.c_char_p).value
            if bruto is None:
                return _erro_estrangeiro(
                    "FalhaEstrangeira", "texto estrangeiro nulo")
            try:
                return certo(bruto.decode("utf-8"))
            except UnicodeDecodeError:
                return _erro_estrangeiro(
                    "FalhaEstrangeira", "texto estrangeiro não é UTF-8")
        if nome == "ler_octetos":
            if a[1] < 0:
                return _erro_estrangeiro(
                    "ArgumentoInválido", "quantidade negativa")
            return certo(ctypes.string_at(endereco + a[0], a[1]))
        if nome == "escrever_inteiro":
            if a[1] not in (1, 2, 4, 8):
                return _erro_estrangeiro(
                    "ArgumentoInválido",
                    f"tamanho {a[1]}: esperado 1, 2, 4 ou 8 octetos")
            dados = (a[2] & ((1 << (a[1] * 8)) - 1)).to_bytes(
                a[1], "little")
            ctypes.memmove(endereco + a[0], dados, a[1])
            return certo(UNIDADE)
        if nome == "escrever_octetos":
            ctypes.memmove(endereco + a[0], bytes(a[1]), len(a[1]))
            return certo(UNIDADE)
        raise AssertionError(f"ValorEstrangeiro.{nome}")

    def metodo_capacidade(self, cap, nome, a):
        if nome == "restrita_a":
            return cap.restringe(a[0])
        erro = lambda v, caminho: erro_v(variante("ErroDeArquivo", v, caminho))
        if cap.tipo == "Argumentos":
            if nome == "restritos_ao_vocabulario":
                return restringir_argumentos(tuple(cap.dados or ()),
                                             a[0])
            return tuple(cap.dados or ())
        if cap.tipo == "Diário":
            if cap.dados is not None:  # falso descarta
                return UNIDADE
            print(("aviso: " if nome == "avisar" else "") + mostra(a[0]))
            return UNIDADE
        if cap.tipo == "Relógio":
            agora = cap.dados if isinstance(cap.dados, datetime) else \
                datetime.now(timezone.utc).replace(microsecond=0)
            if nome == "agora": return agora
            return agora.replace(hour=0, minute=0, second=0)
        if cap.tipo == "Aleatório":
            if not isinstance(cap.dados, GeradorAleatorio):
                # hospedeiro pode fixar a semente para reproduzir
                # a sequência (APRUMO_SEMENTE_ALEATORIO); programa
                # não lê a variável sem capacidade Ambiente
                semente = os.environ.get("APRUMO_SEMENTE_ALEATORIO")
                cap.dados = GeradorAleatorio(
                    int(semente) if semente is not None and
                    re.fullmatch(r"[+-]?\d+", semente) else
                    int.from_bytes(os.urandom(8), "little"))
            rng = cap.dados
            if nome == "inteiro_entre":
                if a[0] > a[1]:
                    return erro_v(variante("ErroDeConta", "IntervaloVazio"))
                return certo(rng.inteiro_entre(a[0], a[1]))
            if nome == "escolher":
                return algum(rng.escolher(a[0])) if a[0] else NENHUM
            if nome == "embaralhar":
                return rng.embaralhar(a[0])
            if nome == "flutuante":
                return rng.flutuante()
        if cap.tipo == "Ambiente":
            valores = cap.dados if isinstance(cap.dados, dict) else os.environ
            if cap.restricao is not None and a[0] not in cap.restricao:
                return NENHUM
            return algum(valores[a[0]]) if a[0] in valores else NENHUM
        if cap.tipo == "Rede":
            endereco = a[0]
            erro_rede = lambda v, detalhe: erro_v(
                variante("ErroDeRede", v, detalhe))
            def dominio_ok():
                if not cap.restricao:
                    return True
                host = (urlparse(endereco).hostname or "").lower()
                dominio = cap.restricao.lower()
                return host == dominio or host.endswith("." + dominio)
            if isinstance(cap.dados, dict):
                if not dominio_ok():
                    return erro_rede("ForaDoAlcance", endereco)
                if endereco in cap.dados:
                    return certo(cap.dados[endereco])
                return erro_rede("SemResposta", endereco)
            partes = urlparse(endereco)
            if partes.scheme != "https" or not partes.hostname:
                return erro_rede("EndereçoInválido", endereco)
            if not dominio_ok():
                return erro_rede("ForaDoAlcance", endereco)
            corpo = a[1].encode("utf-8") if nome == "enviar_texto" else None
            pedido = urllib.request.Request(
                endereco, data=corpo,
                method="POST" if nome == "enviar_texto" else "GET",
                headers={"Content-Type": "text/plain; charset=utf-8"})
            try:
                with urllib.request.urlopen(pedido, timeout=30) as resposta:
                    dados = resposta.read().decode("utf-8", "replace")
                    if not 200 <= resposta.status < 300:
                        return erro_v(variante("ErroDeRede", "Resposta",
                                               resposta.status, dados))
                    return certo(dados)
            except urllib.error.HTTPError as e:
                return erro_v(variante("ErroDeRede", "Resposta", e.code,
                                       e.read().decode("utf-8", "replace")))
            except (urllib.error.URLError, OSError, ValueError) as e:
                return erro_rede("SemResposta", f"{endereco}: {e}")
        if cap.tipo == "Estrangeiras":
            if nome == "restritas_a":
                return cap.restringe(list(a[0]))
            # abrir: capacidade é a porta; restrição é a lista de
            # nomes que a negociação pode alcançar
            nome_bib = a[0]
            if cap.restricao is not None and \
                    nome_bib not in cap.restricao:
                return _erro_estrangeiro("ForaDoAlcance", nome_bib)
            if isinstance(cap.dados, tuple):  # falsa de teste
                if nome_bib in cap.dados:
                    return certo(BibliotecaEstrangeiraValor(
                        nome_bib, None, falsa=True))
                return _erro_estrangeiro(
                    "BibliotecaNãoEncontrada", nome_bib)
            biblioteca, detalhe = _abrir_biblioteca_estrangeira(nome_bib)
            if biblioteca is None:
                # detalhe é o nome que o programa escreveu, sem
                # texto do sistema: igual nos motores/máquinas
                return _erro_estrangeiro(
                    "BibliotecaNãoEncontrada", nome_bib)
            return certo(BibliotecaEstrangeiraValor(nome_bib, biblioteca))
        # arquivos
        caminho = a[0]
        falso = isinstance(cap.dados, dict)
        if falso:
            chave = caminho
            if cap.restricao:
                chave = os.path.join(cap.restricao, caminho)
            if cap.restricao == "\x00fora" or \
                    os.path.isabs(caminho) or \
                    ".." in caminho.split("/"):
                if nome == "existe":
                    return False
                return erro("ForaDoAlcance", caminho)
            if cap.tipo == "LeituraDeArquivos":
                if nome == "existe": return chave in cap.dados
                if nome == "listar":
                    prefixo = (chave.rstrip("/") + "/") if chave not in ("", ".") else ""
                    nomes = sorted({k[len(prefixo):].split("/")[0]
                                    for k in cap.dados
                                    if k.startswith(prefixo) and k != chave})
                    return certo(tuple(nomes))
                if chave not in cap.dados:
                    return erro("NãoEncontrado", caminho)
                conteudo = cap.dados[chave]
                if nome == "ler_texto":
                    return certo(conteudo if isinstance(conteudo, str)
                                 else conteudo.decode("utf-8"))
                return certo(conteudo.encode("utf-8")
                             if isinstance(conteudo, str) else conteudo)
            # escrita falsa em memória
            if nome in ("escrever_texto", "escrever_octetos"):
                cap.dados[chave] = a[1]; return certo(UNIDADE)
            if nome == "apagar":
                if chave not in cap.dados:
                    return erro("NãoEncontrado", caminho)
                del cap.dados[chave]; return certo(UNIDADE)
            if nome == "criar_pasta": return certo(UNIDADE)
            if nome == "mudar_nome":
                if os.path.isabs(a[1]) or ".." in a[1].split("/"):
                    return erro("ForaDoAlcance", a[1])
                destino = os.path.join(cap.restricao, a[1]) \
                    if cap.restricao else a[1]
                if chave not in cap.dados:
                    return erro("NãoEncontrado", caminho)
                cap.dados[destino] = cap.dados.pop(chave)
                return certo(UNIDADE)
        alvo = self.caminho_seguro(cap, caminho)
        if alvo is None:
            if nome == "existe": return False
            return erro("ForaDoAlcance", caminho)
        try:
            if nome == "existe": return os.path.exists(alvo)
            if nome == "ler_texto":
                with open(alvo, "rb") as f: dados = f.read()
                try: return certo(dados.decode("utf-8"))
                except UnicodeDecodeError: return erro("NãoÉTexto", caminho)
            if nome == "ler_octetos":
                with open(alvo, "rb") as f: return certo(f.read())
            if nome == "listar":
                nomes = []
                for nome_arquivo in os.listdir(alvo):
                    try:
                        nome_arquivo.encode("utf-8")
                    except UnicodeEncodeError:
                        continue  # nome que não é Texto não entra
                    nomes.append(nome_arquivo)
                return certo(tuple(sorted(nomes)))
            if nome == "escrever_texto":
                if not os.path.isdir(os.path.dirname(alvo) or "."):
                    return erro("NãoEncontrado", caminho)
                with open(alvo, "w", encoding="utf-8") as f: f.write(a[1])
                return certo(UNIDADE)
            if nome == "escrever_octetos":
                if not os.path.isdir(os.path.dirname(alvo) or "."):
                    return erro("NãoEncontrado", caminho)
                with open(alvo, "wb") as f: f.write(a[1])
                return certo(UNIDADE)
            if nome == "apagar":
                os.remove(alvo); return certo(UNIDADE)
            if nome == "criar_pasta":
                os.makedirs(alvo, exist_ok=True); return certo(UNIDADE)
            if nome == "mudar_nome":
                destino = self.caminho_seguro(cap, a[1])
                if destino is None: return erro("ForaDoAlcance", a[1])
                os.rename(alvo, destino); return certo(UNIDADE)
        except FileNotFoundError:
            return erro("NãoEncontrado", caminho)
        except PermissionError:
            return erro("SemPermissão", caminho)
        except OSError:
            # erro carrega o caminho, igual nos dois motores
            return erro("FalhaDoSistema", caminho)
        raise AssertionError(f"capacidade {cap.tipo}.{nome}")

# ---------------- formatador canônico e avisos (seção 9.3) ----------------
# O formatador imprime a AST na forma única: palavra-chave acentuada,
# dois espaços por nível, um comando por linha. Linha é unidade de
# sentido completa (regra 14, caminho inverso): quebra por estrutura
# — coleção com vários itens, assinatura com vários papéis, registro
# com vários campos, chamada com vários argumentos — e não por
# largura de tela humana. Teto largo de segurança só existe para
# diff e localização de erro continuarem legíveis. Não renomeia, não
# reordena, não apaga comentário. Idempotente por construção: a
# saída é função só da AST e dos comentários.
TETO = 160  # segurança para diff/erro, não critério de leitura
VARIOS = 3  # a partir de três itens/papéis/campos, quebra por estrutura
_PREC = {"ou": 1, "e": 2, "comparacao": 3, "+": 4, "-": 4,
         "*": 5, "/": 5, "%": 5}

def _milhar(digitos):
    partes = []
    while len(digitos) > 3:
        partes.append(digitos[-3:]); digitos = digitos[:-3]
    partes.append(digitos)
    return ".".join(reversed(partes))

def _literal_escala(valor):
    """Forma canônica com escala quando ela é exata e enxuta:
    maior escala com mantissa abaixo de mil (trilhão é o teto) e
    no máximo três casas na mantissa. 64000000 -> 64 milhões;
    1500000000 -> 1_5 bilhões; 1234567 fica 1.234.567."""
    if valor == 0 or abs(valor) < 1000:
        return None
    for expoente, singular, plural in ((12, "trilhão", "trilhões"),
                                       (9, "bilhão", "bilhões"),
                                       (6, "milhão", "milhões"),
                                       (3, "mil", "mil")):
        mantissa = Decimal(valor).scaleb(-expoente)
        if abs(mantissa) < 1:
            continue
        if abs(mantissa) >= 1000 and expoente != 12:
            continue
        casas = max(0, -mantissa.as_tuple().exponent)
        # casas além das necessárias: 1_500 milhões é 1_5 bilhões
        texto = format(mantissa.normalize(), "f")
        casas = len(texto.partition(".")[2])
        if casas > 3:
            continue
        palavra = singular if 0 < abs(mantissa) <= 1 else plural
        sinal = "-" if texto.startswith("-") else ""
        texto = texto.lstrip("-")
        inteiro, _, fracao = texto.partition(".")
        mantissa_texto = inteiro + ("_" + fracao if fracao else "")
        return f"{sinal}{mantissa_texto} {palavra}"
    return None

def _literal(tipo, valor):
    if tipo == "Texto":
        out = []
        for ch in valor:
            out.append({'"': '\\"', "\\": "\\\\", "\n": "\\n",
                        "\t": "\\t", "\r": "\\r"}.get(ch) or
                       (ch if ord(ch) >= 32 else "\\u{%x}" % ord(ch)))
        return '"' + "".join(out) + '"'
    if tipo == "Inteiro":
        if abs(valor) < 1000:
            return str(valor)
        return _literal_escala(valor) or \
            ("-" if valor < 0 else "") + _milhar(str(abs(valor)))
    if tipo == "Decimal":
        # escala só se a forma com escala continua Decimal ao reler:
        # valor inteiro que cabe em 64 bits releria como Inteiro
        if valor != valor.to_integral_value() or \
                not (INT_MIN <= valor <= INT_MAX):
            escala = _literal_escala(valor)
            if escala is not None:
                return escala
        texto = format(valor, "f")
        sinal = "-" if texto.startswith("-") else ""
        texto = texto.lstrip("-")
        inteiro, _, fracao = texto.partition(".")
        return sinal + _milhar(inteiro) + "_" + (fracao or "0")
    if tipo == "Flutuante":
        if math.isinf(valor):
            return "1e999" if valor > 0 else "-1e999"
        texto = repr(valor)
        return texto if ("e" in texto or "E" in texto) else texto + "f"
    if tipo == "Lógico":
        return "verdadeiro" if valor else "falso"
    return "unidade"

def _tipo_ref(ref):
    if ref[0] == "funcao_tipo":
        return "(" + ", ".join(_tipo_ref(p) for p in ref[1]) + \
               ") -> " + _tipo_ref(ref[2])
    _, nome, args, _, _ = ref
    if args:
        return nome + "<" + ", ".join(_tipo_ref(a) for a in args) + ">"
    return nome

class Formatador:
    def __init__(self, comentarios):
        self.comentarios = sorted(comentarios)
        self.i = 0
        self.linhas = []

    def emite(self, texto=""):
        self.linhas.append(texto)

    def comentarios_antes(self, linha, indent):
        """Comentários com linha menor que a do próximo nó: avulso
        vira linha própria no nível atual; de fim de linha cola na
        última linha emitida."""
        while self.i < len(self.comentarios) and \
                self.comentarios[self.i][0] < linha:
            _, _, texto, fim_de_linha = self.comentarios[self.i]
            self.i += 1
            if fim_de_linha and self.linhas and self.linhas[-1].strip():
                self.linhas[-1] += "  " + texto
            else:
                self.emite("  " * indent + texto)

    def comentarios_restantes(self, indent=0):
        self.comentarios_antes(10 ** 9, indent)

    # ---- expressões: devolve texto, com quebras internas já
    # indentadas a partir de `indent` (nível do comando dono) ----
    def expr(self, no, indent, prec_min=0):
        tipo = no[0]
        if tipo == "literal":
            if len(no) > 5 and no[5] == "percentual":
                pontos = (no[4] * 100).normalize()
                if pontos == pontos.to_integral_value():
                    return _literal("Inteiro", int(pontos)) + "%"
                return _literal("Decimal", pontos) + "%"
            return _literal(no[3], no[4])
        if tipo == "nome":
            return no[3]
        if tipo in ("ou", "e"):
            prec = _PREC[tipo]
            texto = self.expr(no[3], indent, prec) + f" {tipo} " + \
                    self.expr(no[4], indent, prec + 1)
            return f"({texto})" if prec < prec_min else texto
        if tipo == "comparacao":
            texto = self.expr(no[4], indent, 4) + f" {no[3]} " + \
                    self.expr(no[5], indent, 4)
            return f"({texto})" if 3 < prec_min else texto
        if tipo == "binaria":
            prec = _PREC[no[3]]
            texto = self.expr(no[4], indent, prec) + f" {no[3]} " + \
                    self.expr(no[5], indent, prec + 1)
            return f"({texto})" if prec < prec_min else texto
        if tipo == "unaria":
            operando = no[4]
            if no[3] == "-" and operando[0] == "literal" and \
                    operando[3] in ("Inteiro", "Decimal", "Flutuante"):
                texto = "-" + self.expr(operando, indent, 7)
            else:
                dentro = self.expr(operando, indent, 7)
                texto = ("não " if no[3] == "não" else "-") + dentro
            # base de método/campo (prec 7): sem parênteses,
            # -8.0f.raiz_cúbica() releria como -(8.0f.raiz_cúbica())
            return f"({texto})" if prec_min > 6 else texto
        if tipo == "tente":
            return "tente " + self.expr(no[3], indent, 7)
        if tipo == "resultado":
            return "resultado(" + self.expr(no[3], indent) + ")"
        if tipo == "chamada":
            return no[3] + "(" + self.argumentos(no[4], indent) + ")"
        if tipo == "metodo":
            base = self.expr(no[3], indent, 7)
            return base + "." + no[4] + "(" + \
                   self.argumentos(no[5], indent) + ")"
        if tipo == "campo":
            return self.expr(no[3], indent, 7) + "." + no[4]
        if tipo == "com":
            base = self.expr(no[3], indent, 7)
            partes = [f"{nome}: {self.expr(e, indent + 1)}"
                      for nome, e in no[4]]
            uma = base + " com { " + ", ".join(partes) + " }"
            if len(partes) < VARIOS and len(uma) + indent * 2 <= TETO \
                    and "\n" not in uma:
                return uma
            linhas = [base + " com {"]
            linhas += ["  " * (indent + 1) + parte + ","
                       for parte in partes]
            linhas[-1] = linhas[-1].rstrip(",")
            linhas.append("  " * indent + "}")
            return "\n".join(linhas)
        if tipo == "registro_literal":
            partes = [f"{nome}: {self.expr(e, indent + 1)}"
                      for nome, e in no[4]]
            uma = no[3] + " { " + ", ".join(partes) + " }"
            if len(partes) < VARIOS and len(uma) + indent * 2 <= TETO \
                    and "\n" not in uma:
                return uma
            linhas = [no[3] + " {"]
            linhas += ["  " * (indent + 1) + parte + ","
                       for parte in partes]
            linhas[-1] = linhas[-1].rstrip(",")
            linhas.append("  " * indent + "}")
            return "\n".join(linhas)
        if tipo == "lista":
            if not no[3]:
                return "[]"
            itens = [self.expr(e, indent + 1) for e in no[3]]
            uma = "[" + ", ".join(itens) + "]"
            if len(itens) < VARIOS and len(uma) + indent * 2 <= TETO \
                    and "\n" not in uma:
                return uma
            linhas = ["["] + ["  " * (indent + 1) + i + ","
                              for i in itens]
            linhas[-1] = linhas[-1].rstrip(",")
            linhas.append("  " * indent + "]")
            return "\n".join(linhas)
        if tipo == "mapa":
            pares = [self.expr(c, indent + 1) + " => " +
                     self.expr(v, indent + 1) for c, v in no[3]]
            uma = "[" + ", ".join(pares) + "]"
            if len(pares) < VARIOS and len(uma) + indent * 2 <= TETO \
                    and "\n" not in uma:
                return uma
            linhas = ["["] + ["  " * (indent + 1) + par + ","
                              for par in pares]
            linhas[-1] = linhas[-1].rstrip(",")
            linhas.append("  " * indent + "]")
            return "\n".join(linhas)
        if tipo == "se":
            linhas = ["se " + self.expr(no[3], indent) + " {"]
            linhas += self.bloco_linhas(no[4], indent + 1)
            linhas.append("  " * indent + "} senão {")
            linhas += self.bloco_linhas(no[5], indent + 1)
            linhas.append("  " * indent + "}")
            return "\n".join(linhas)
        if tipo == "caso":
            linhas = ["caso " + self.expr(no[3], indent) + " {"]
            for padrao, corpo in no[4]:
                self.comentarios_antes(padrao[1], indent + 1)
                cabeca = "  " * (indent + 1) + self.padrao(padrao) + " => "
                linhas += self.corpo_braco(cabeca, corpo, indent + 1)
            linhas.append("  " * indent + "}")
            return "\n".join(linhas)
        if tipo == "anonima":
            params = ", ".join(f"{nome}: {_tipo_ref(ref)}"
                               for nome, ref, _, _ in no[3])
            cabeca = f"função({params})"
            if len(no[3]) >= VARIOS:
                linhas = [cabeca, "  " * (indent + 1) + "-> " +
                          _tipo_ref(no[4]) + " {"]
            else:
                linhas = [cabeca + f" -> {_tipo_ref(no[4])} {{"]
            linhas += self.bloco_linhas(no[5], indent + 1)
            linhas.append("  " * indent + "}")
            return "\n".join(linhas)
        raise AssertionError(f"formatador: nó {tipo}")

    def argumentos(self, args, indent):
        partes = [self.expr(a, indent + 1) for a in args]
        uma = ", ".join(partes)
        if len(partes) <= VARIOS and len(uma) + indent * 2 <= TETO \
                and "\n" not in uma:
            return uma
        linhas = [""]
        linhas += ["  " * (indent + 1) + parte + "," for parte in partes]
        linhas[-1] = linhas[-1].rstrip(",")
        linhas.append("  " * indent)
        return "\n".join(linhas)

    def padrao(self, no):
        if no[0] == "pad_literal":
            return _literal(no[3], no[4])
        if no[0] == "pad_curinga":
            return "_"
        if no[0] == "pad_nome":
            return no[3]
        nome = (no[3] + "." if no[3] else "") + no[4]
        if no[5]:
            nome += "(" + ", ".join(self.padrao(s) for s in no[5]) + ")"
        return nome

    def corpo_braco(self, cabeca, corpo, indent):
        comandos = corpo[3]
        if len(comandos) == 1 and comandos[0][0] == "expr_cmd":
            texto = self.expr(comandos[0][3], indent)
            linhas = (cabeca + texto).split("\n")
            return linhas
        linhas = [cabeca + "{"]
        linhas += self.bloco_linhas(corpo, indent + 1)
        linhas.append("  " * indent + "}")
        return linhas

    def bloco_linhas(self, bloco, indent):
        antes = len(self.linhas)
        for comando in bloco[3]:
            self.comentarios_antes(comando[1], indent)
            self.comando(comando, indent)
        linhas = self.linhas[antes:]
        del self.linhas[antes:]
        return linhas

    def quebra_longa(self, linha, indent):
        """Sentido completo fica numa linha; só acima do teto de
        segurança a linha quebra depois da comparação de nível zero,
        com continuação indentada, para diff e erro localizarem."""
        if len(linha) <= TETO or "\n" in linha:
            return [linha]
        profundidade, aspas, i = 0, False, 0
        while i < len(linha):
            ch = linha[i]
            if aspas:
                if ch == "\\": i += 1
                elif ch == '"': aspas = False
            elif ch == '"': aspas = True
            elif ch in "([{<": profundidade += 1
            elif ch in ")]}>": profundidade -= 1
            elif profundidade == 0:
                for op in (" == ", " != ", " <= ", " >= ", " < ", " > "):
                    if linha.startswith(op, i):
                        corte = i + len(op) - 1
                        return [linha[:corte],
                                "  " * (indent + 1) + linha[corte + 1:]]
            i += 1
        return [linha]

    def comando(self, no, indent):
        prefixo = "  " * indent
        tipo = no[0]
        if tipo in ("seja", "variável"):
            anot = f": {_tipo_ref(no[4])}" if no[4] else ""
            texto = f"{tipo} {no[3]}{anot} = " + self.expr(no[5], indent)
        elif tipo == "atribuicao":
            texto = f"{no[3]} = " + self.expr(no[4], indent)
        elif tipo in ("retorne", "verifique"):
            texto = f"{tipo} " + self.expr(no[3], indent)
        elif tipo in ("pare", "continue"):
            texto = tipo
        elif tipo == "para_cada":
            nomes = no[3] + (f", {no[4]}" if no[4] is not None else "")
            cabeca = (f"para cada {nomes} em " +
                      self.expr(no[5], indent) + " {")
            for linha in self.quebra_longa(prefixo + cabeca, indent):
                self.emite(linha)
            for comando in no[6][3]:
                self.comentarios_antes(comando[1], indent + 1)
                self.comando(comando, indent + 1)
            self.emite(prefixo + "}")
            return
        else:  # expr_cmd
            texto = self.expr(no[3], indent)
        for linha in self.quebra_longa(prefixo + texto, indent):
            self.emite(linha)

    def assinatura(self, publico, nome, params, retorno):
        ps = ", ".join(f"{n}: {_tipo_ref(ref)}" for n, ref, _, _ in params)
        cabeca = ("público " if publico else "") + \
                 f"função {nome}({ps})"
        completa = cabeca + " -> " + _tipo_ref(retorno) + " {"
        # vários papéis: retorno ganha linha própria, como papel
        # separado da assinatura; poucos papéis, sentido numa linha.
        if len(params) >= VARIOS or len(completa) > TETO:
            return cabeca + "\n    -> " + _tipo_ref(retorno) + " {"
        return completa

    def item(self, no):
        tipo = no[0]
        if tipo == "importe":
            nomes = ", ".join(no[4])
            self.emite(f'importe "{no[3]}" {{ {nomes} }}')
            return
        if tipo == "tipo":
            _, _, _, publico, nome, corpo = no
            cabeca = ("público " if publico else "") + f"tipo {nome} = "
            if corpo[0] == "distinto":
                self.emite(cabeca + "distinto " + _tipo_ref(corpo[1]))
                return
            if corpo[0] == "registro":
                partes = [f"{n}: {_tipo_ref(ref)}" for n, ref in corpo[1]]
            else:
                partes = []
                for nome_v, conteudo in corpo[1]:
                    if conteudo:
                        partes.append(nome_v + "(" + ", ".join(
                            _tipo_ref(c) for c in conteudo) + ")")
                    else:
                        partes.append(nome_v)
            uma = cabeca + corpo[0] + " { " + ", ".join(partes) + " }"
            if len(partes) < VARIOS and len(uma) <= TETO:
                self.emite(uma)
                return
            self.emite(cabeca + corpo[0] + " {")
            for parte in partes:
                self.emite("  " + parte + ",")
            self.emite("}")
            return
        if tipo == "constante":
            _, _, _, publico, nome, anot, valor = no
            texto = ("público " if publico else "") + f"seja {nome}"
            if anot:
                texto += f": {_tipo_ref(anot)}"
            texto += " = " + self.expr(valor, 0)
            for linha in self.quebra_longa(texto, 0):
                self.emite(linha)
            return
        if tipo == "funcao":
            _, _, _, publico, nome, params, retorno, bloco = no
            self.emite(self.assinatura(publico, nome, params, retorno))
            for comando in bloco[3]:
                self.comentarios_antes(comando[1], 1)
                self.comando(comando, 1)
            self.emite("}")
            return
        if tipo == "teste":
            self.emite("teste " + _literal("Texto", no[3]) + " {")
            for comando in no[4][3]:
                self.comentarios_antes(comando[1], 1)
                self.comando(comando, 1)
            self.emite("}")
            return
        raise AssertionError(f"formatador: item {tipo}")

    def arquivo(self, ast, modulo_linha=1):
        _, modulo, itens = ast
        if modulo:
            self.comentarios_antes(modulo_linha, 0)
            self.emite(f"módulo {modulo}")
        anterior = None
        for item in itens:
            antes = len(self.linhas)
            self.comentarios_antes(item[1], 0)
            if antes and self.linhas and self.linhas[-1].strip() and \
                    not (anterior == "tipo" and item[0] == "tipo"):
                self.linhas.insert(antes, "")
            self.item(item)
            anterior = item[0]
        self.comentarios_restantes(0)
        while self.linhas and not self.linhas[-1].strip():
            self.linhas.pop()
        return "\n".join(self.linhas) + "\n"

def formatar_fonte(fonte, caminho):
    comentarios = []
    toks = lexar(fonte, caminho, comentarios)
    ast = Analisador(toks, caminho).arquivo_ast()
    modulo_linha = next((tk.linha for tk in toks
                         if tk.tipo == "PALAVRA" and tk.valor == "módulo"), 1)
    return Formatador(comentarios).arquivo(ast, modulo_linha), ast

# ---- avisos APR901/APR902: convenção de nome e plural (seção 2.3) ----
_MINUSCULA = re.compile(r"^_?[a-zà-öø-ÿ][a-zà-öø-ÿ0-9_]*$")
_MAIUSCULA_COLADA = re.compile(
    r"^[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ0-9]*([A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ0-9]*)*$")
_CONSTANTE = re.compile(r"^[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ0-9_]*$")
_SEM_PLURAL_S = {"país", "mês", "ônibus", "lápis", "mais", "pois",
                 "atrás", "através", "status", "análise"}

def _parece_plural(nome):
    base = nome.lstrip("_")
    return base.endswith("s") and not base.endswith("ss") and \
        base not in _SEM_PLURAL_S and len(base) > 2

def _eh_colecao_ref(ref):
    # capacidade não é item nem coleção: Argumentos é plural por
    # natureza e não gera APR902 (fatia 6)
    if ref is not None and ref[0] == "tipo_ref" and \
            ref[1] in CAPACIDADES:
        return None
    if ref is not None and ref[0] == "tipo_ref" and ref[1] == "Inteiro":
        return None  # contagem é plural natural: parcelas, dias
    return ref is not None and ref[0] == "tipo_ref" and \
        ref[1] in ("Lista", "Mapa", "Conjunto")

def _eh_colecao_valor(no):
    if no is None:
        return False
    if no[0] in ("lista", "mapa"):
        return True
    if no[0] != "metodo":
        return False
    # fatia 15B: gerar/repetir de Lista, para_lista e vizinhos
    # devolvem lista; Grade.criar/gerar devolvem grade (item)
    if no[3][0] == "nome" and no[3][3] in ("Lista", "Mapa", "Conjunto"):
        return no[4] in ("vazia", "vazio", "de", "gerar", "repetir")
    if no[3][0] == "nome" and no[3][3] in ("Intervalo", "Grade"):
        return no[4] in ("para_lista", "vizinhos")
    return no[4] in ("fatiar", "inverter", "concatenar", "para_lista",
                      "vizinhos")

def avisos_de(ast, caminho, fonte=""):
    avisos = []
    def aviso(codigo, mensagem, linha, coluna, nome, esperado):
        if fonte:
            linhas_fonte = fonte.split("\n")
            if 1 <= linha <= len(linhas_fonte):
                achado = linhas_fonte[linha - 1].find(nome, coluna - 1)
                if achado >= 0:
                    coluna = achado + 1
        avisos.append(Diagnostico(
            codigo, mensagem, linha, coluna, nome, esperado=esperado,
            encontrado=nome, arquivo=caminho, gravidade="aviso"))
    def nome_minusculo(nome, linha, coluna, papel):
        if not _MINUSCULA.match(nome):
            aviso("APR901", f"{papel} '{nome}' fora da convenção "
                  "minusculas_com_sublinhado", linha, coluna, nome,
                  "minusculas_com_sublinhado, com acento quando a "
                  "palavra pede")
    def plural(nome, linha, coluna, colecao):
        if colecao is None:
            return
        if colecao and not _parece_plural(nome):
            aviso("APR902", f"coleção '{nome}' com nome no singular; "
                  "variável de coleção é o plural regular", linha,
                  coluna, nome, "nome no plural (clientes: Lista<Cliente>)")
        if not colecao and _parece_plural(nome):
            aviso("APR902", f"'{nome}' parece plural mas guarda um item "
                  "só; item é singular, coleção é plural", linha,
                  coluna, nome, "nome no singular para item único")
    def ligacao(nome, anot, valor, linha, coluna, papel):
        nome_minusculo(nome, linha, coluna, papel)
        if anot is not None:
            plural(nome, linha, coluna, _eh_colecao_ref(anot))
        elif valor is not None and _eh_colecao_valor(valor):
            plural(nome, linha, coluna, True)
    def padrao(no):
        if no[0] == "pad_nome":
            nome_minusculo(no[3], no[1], no[2], "nome ligado no caso")
        elif no[0] == "pad_variante":
            for sub in no[5]:
                padrao(sub)
    def expr(no):
        if not isinstance(no, tuple) or not no:
            return
        if no[0] == "caso":
            expr(no[3])
            for p, corpo in no[4]:
                padrao(p)
                bloco(corpo)
            return
        if no[0] == "anonima":
            for nome, ref, l, c in no[3]:
                ligacao(nome, ref, None, l, c, "parâmetro")
            bloco(no[5])
            return
        for filho in no[1:]:
            if isinstance(filho, tuple):
                expr(filho)
            elif isinstance(filho, list):
                for item in filho:
                    if isinstance(item, tuple):
                        for parte in item:
                            if isinstance(parte, tuple):
                                expr(parte)
    def bloco(no):
        for comando in no[3]:
            if comando[0] in ("seja", "variável"):
                ligacao(comando[3], comando[4], comando[5],
                        comando[1], comando[2], comando[0])
                expr(comando[5])
            elif comando[0] == "atribuicao":
                expr(comando[4])
            elif comando[0] in ("retorne", "verifique"):
                expr(comando[3])
            elif comando[0] == "para_cada":
                # item é singular, índice também (APR901/APR902)
                if comando[3] != "_":
                    nome_minusculo(comando[3], comando[1], comando[2],
                                   "item do para cada")
                    plural(comando[3], comando[1], comando[2], False)
                if comando[4] is not None and comando[4] != "_":
                    nome_minusculo(comando[4], comando[1], comando[2],
                                   "índice do para cada")
                    plural(comando[4], comando[1], comando[2], False)
                expr(comando[5])
                bloco(comando[6])
            elif comando[0] in ("pare", "continue"):
                pass
            else:
                expr(comando[3])
    for item in ast[2]:
        if item[0] == "tipo":
            nome, corpo = item[4], item[5]
            if not _MAIUSCULA_COLADA.match(nome):
                aviso("APR901", f"tipo '{nome}' fora da convenção "
                      "MaiusculaColada", item[1], item[2], nome,
                      "MaiusculaColada no singular (Cliente, Família)")
            if corpo[0] == "registro":
                for campo, ref in corpo[1]:
                    ligacao(campo, ref, None, item[1], item[2], "campo")
            elif corpo[0] == "variantes":
                for variante_nome, _ in corpo[1]:
                    if not _MAIUSCULA_COLADA.match(variante_nome):
                        aviso("APR901", f"variante '{variante_nome}' fora "
                              "da convenção MaiusculaColada", item[1],
                              item[2], variante_nome, "MaiusculaColada")
        elif item[0] == "constante":
            if not _CONSTANTE.match(item[4]):
                aviso("APR901", f"constante de módulo '{item[4]}' fora "
                      "da convenção MAIUSCULA_COM_SUBLINHADO", item[1],
                      item[2], item[4], "MAIUSCULA_COM_SUBLINHADO")
            expr(item[6])
        elif item[0] == "funcao":
            nome_minusculo(item[4], item[1], item[2], "função")
            for nome, ref, l, c in item[5]:
                ligacao(nome, ref, None, l, c, "parâmetro")
            bloco(item[7])
        elif item[0] == "teste":
            bloco(item[4])
    return avisos


# ---------------- contexto para IA e api pública (seções 9.4 e 9.5) ----------------
def _raiz_projeto():
    aqui = os.path.dirname(os.path.abspath(__file__))
    for candidata in (os.path.dirname(aqui), aqui, os.getcwd()):
        if os.path.exists(os.path.join(candidata, "ESPECIFICACAO-v0.1.md")):
            return candidata
    return None

def _secao(spec, titulo):
    """Texto da seção ## titulo até a próxima ## (sem o título)."""
    linhas = spec.split("\n")
    inicio = next(i for i, l in enumerate(linhas)
                  if l.startswith("## ") and titulo in l)
    fim = next((i for i in range(inicio + 1, len(linhas))
                if linhas[i].startswith("## ")), len(linhas))
    return "\n".join(linhas[inicio + 1:fim])

def _blocos_codigo(texto, linguagem=None):
    blocos, atual = [], None
    for linha in texto.split("\n"):
        if linha.startswith("```"):
            if atual is None:
                atual = [] if linguagem in (None, linha[3:].strip()) \
                    else False
            else:
                if atual is not False:
                    blocos.append("\n".join(atual))
                atual = None
        elif atual is not None and atual is not False:
            atual.append(linha)
    return blocos

def _linhas_tabela(texto):
    linhas = []
    for linha in texto.split("\n"):
        linha = linha.strip()
        if linha.startswith("|") and "---" not in linha:
            celulas = [c.strip().strip("`") for c in
                       linha.strip("|").split("|")]
            linhas.append(celulas)
    return linhas

def gerar_contexto_das_fontes(raiz=None):
    """(texto, selo) gerados da especificação e da correspondência.

    Só quem regenera o embutido (aprumo/gerar_contexto.py) e a suíte
    chamam isto; `aprumo contexto` imprime o embutido, sem fonte ao
    lado (fluência embutida, seção 9.4)."""
    raiz = raiz or _raiz_projeto()
    if raiz is None:
        raise Diagnostico("APR202", "ESPECIFICACAO-v0.1.md não encontrada "
                          "para regenerar o contexto embutido",
                          1, 1, "", arquivo="aprumo contexto")
    with open(os.path.join(raiz, "ESPECIFICACAO-v0.1.md"), "rb") as f:
        spec_bytes = f.read()
    with open(os.path.join(raiz, "dicionario", "correspondencia.json"),
              "rb") as f:
        corr_bytes = f.read()
    selo = hashlib.sha256(spec_bytes + b"\0" + corr_bytes).hexdigest()[:16]
    spec = spec_bytes.decode("utf-8")
    correspondencia = json.loads(corr_bytes.decode("utf-8"))["entradas"]
    out = ["# Aprumo v0.1 — contexto para IA",
           "Linguagem em português inteiro, feita para IA escrever sem",
           "adivinhar. Fluência embutida na ferramenta, gerada de",
           "ESPECIFICACAO-v0.1.md e da correspondência; divergência com",
           "a especificação é bug da ferramenta.",
           f"Selo das fontes: {selo}",
           "",
           "## Regras que não se adivinha",
           "- Capacidade é parâmetro: disco, rede, relógio, aleatório,",
           "  ambiente, diário e argumentos só existem se entrarem na",
           "  assinatura. Argumentos.lista() devolve Lista<Texto>;",
           "  restritos_ao_vocabulario(mapa) canonicaliza o digitado",
           "  (sem acento, abreviação, sinônimo do sentido ancorado)",
           "  ou recusa nomeando sugestão/ambiguidade.",
           "  Função sem capacidade é pura. Só o hospedeiro cria capacidade",
           "  real para principal; teste cria falsa (LeituraDeArquivos.falsa).",
           "- Erro esperado é valor: Resultado<T, E> (Certo/Erro) e",
           "  Opcional<T> (Algum/Nenhum), caso exaustivo, tente propaga.",
           "  Sem nulo, sem tipo qualquer, sem exceção de fluxo, sem",
           "  conversão implícita, sem sombreamento, nome não usado é erro.",
           "- Conta devolve número direto; resultado(conta) confere e",
           "  devolve Resultado. Decimal é 19_90 (sublinhado = vírgula),",
           "  milhar com ponto: 1.000_00. Magnitude é número com escala",
           "  em português: 64 milhões, 1_5 bilhões (concordância",
           "  conferida, APR006). Percentual é razão exata: 10% é",
           "  10/100; Decimal.analisar aceita 10%, R$ 1.500 e",
           "  64 milhões; para_percentual escreve escala quando",
           "  grande (64 milhões por cento). Dinheiro é Decimal.",
           "- Conta de verdade (fatia 15A): constante é função do tipo",
           "  Flutuante.pi()/tau()/e()/proporção_áurea()/infinito()/",
           "  não_número(), sem capacidade e sem aproximação digitada.",
           "  Método do valor: x.seno(), x.raiz_quadrada(), x.piso(),",
           "  x.limitar(mínimo, máximo); sem dono: Flutuante.interpolar",
           "  (a, b, parte) e Flutuante.passo_suave(borda0, borda1, x).",
           "  Domínio inválido de Flutuante devolve não-número direto",
           "  (raiz de negativo, log de negativo; log(0) é -infinito);",
           "  conversão para Inteiro/Decimal devolve Resultado.",
           "  Ângulo é radiano. Último bit pode mudar entre motores:",
           "  conformidade compara com tolerância.",
           "- Potência e realismo (fatia 16): Mistura é modo fechado",
           "  por construtor (Mistura.tela()), nunca texto; Luz.",
           "  direcional(direção p/ a luz, cor, intensidade) e",
           "  Material.de(base, rugosidade, metalicidade, relevo,",
           "  iridescência); Cor.sombrear(normal, vista, luz,",
           "  material) tem difusa/especular/Fresnel/iridescência.",
           "  Desenho em lote é MontadorDeImagem: img.montador(),",
           "  desenhar pinta no lugar e devolve Unidade (comando,",
           "  sem atribuição), congelar() entrega Imagem. Camada:",
           "  Imagem.misturar(camada, modo, opacidade), desfocar,",
           "  brilho, mapear_tom, vinheta, reduzir (supersampling),",
           "  textura_ruído, iluminar_relevo, névoa.",
           "- A intérprete (fatia 17): negociar produto pronto",
           "  estrangeiro e trazer o sentido — exceção/estado vira",
           "  Resultado, nulo vira Nenhum (como_ponteiro), mutação",
           "  mora em célula/memória e a leitura devolve versão",
           "  nova, recurso só pela capacidade Estrangeiras",
           "  (restritas_a nomes exatos, compõe interseção).",
           "  Assinatura declarada em português como texto:",
           "  \"inteiro32(ponteiro,texto)\"; argumento que não",
           "  traduz não chama. fechar() vence o bilhete de função/",
           "  ponteiro/célula. chamar mora na intérprete legível em",
           "  Aprumo por cliente; assinatura/planta mentida pode",
           "  quebrar o processo e não vira Resultado — fronteira",
           "  insegura nomeada. Callback/variádica/struct por valor/",
           "  C++ mangled/Python embutido fora nomeados.",
           "- O construtor nosso (fatia 18): cena é dado —",
           "  Forma.esfera/elipsoide/caixa/plano/cilindro/",
           "  triângulo com Superfície.de(material, textura);",
           "  Textura é procedural (lisa/xadrez/listras/ruído/",
           "  pontos) e albedo é textura × cor_base (textura",
           "  como declarada pede cor_base branca). Luz3.",
           "  pontual/direcional/ambiente, Câmera.de(posição,",
           "  olhar_para, cima, campo_visão) e Cena.de(fundo)",
           "  .com_forma/.com_luz (cena nova, antiga válida).",
           "  renderizar(câmera, largura, altura, amostras)",
           "  traça raio primário, sombra projetada por raio e",
           "  rebote de reflexo até dois saltos; amostras é",
           "  grade determinística 1–4, mesmo pixel nos dois",
           "  motores/perfis. Forma inválida nunca é acertada.",
           "  CSG/textura externa/path tracing completo/",
           "  cáustica/volume/animação/BVH fora nomeados.",
           "- Camadas das imagens (fatia 19, dados das",
           "  imagens de referência, cobertura simples de todas):",
           "  Forma.malha(vértices, triângulos por índice de",
           "  três em três anti-horário de fora, superfície)",
           "  com normal suave por vértice calculada da",
           "  malha; índice inválido/degenerado é ignorado.",
           "  Forma.grupo([formas]) é objeto reutilizável",
           "  definido uma vez; forma.transformada(posição,",
           "  rotação radianos x→y→z, escala por eixo) é",
           "  instância consistente dele; escala zero ou",
           "  não-finita nunca acerta. Material.físico(cor,",
           "  rugosidade, metalicidade, relevo, iridescência,",
           "  transmissão, subsuperfície, anisotropia) e",
           "  receitas Material.vidro/pele/cabelo/tecido/",
           "  metal_gasto(cor): vidro atravessa por Snell,",
           "  pele espalha e vaza, cabelo estica o brilho.",
           "  Luz3.área(posição, cor, intensidade, raio) é",
           "  janela com sombra suave por fração visível.",
           "  Câmera.fotográfica(posição, olhar, cima, campo,",
           "  abertura, foco) borra fora do plano de foco",
           "  (amostras > 1). Imagem.sobrepor(camada, x, y,",
           "  opacidade) e Imagem.texto(texto, x, y, tamanho,",
           "  cor) com fonte 5x7 embutida compõem o quadro.",
           "  Subdivisão/UV/luz global completa/interface em",
           "  perspectiva fora nomeados.",
           "- Vídeo nosso (fatia 20): quadro é função do tempo",
           "  escrita pelo programa, parte.suavizar() suaviza",
           "  entrada/saída; Vídeo.de(quadros, quadros_por_",
           "  segundo 1-60) guarda quadros+ritmo como valor,",
           "  quantidade_quadros/largura/altura/duração/",
           "  quadro(i); video.para_gif() codifica GIF89a na",
           "  casa (paleta 3-3-2, pontilhamento, LZW próprio,",
           "  mesmo byte nos motores). MP4/som/borrão de",
           "  movimento fora nomeados.",
           "- se é expressão e senão é obrigatório. Repetição é para",
           "  cada nome[, índice] em Lista/Intervalo/Grade (linha a",
           "  linha), com pare/continue só dentro do laço; Intervalo.de/",
           "  com_passo tem fim exclusivo e vazio sem erro; Grade<T> é",
           "  largura × altura em ordem de leitura. seja é constante,",
           "  variável só",
           "  local, coleção alterada devolve coleção nova.",
           "- distinto separa identidade de texto. Tipo no singular,",
           "  coleção no plural regular. Um nome por operação.",
           "- Linha é unidade de sentido: quebra por estrutura, não por",
           "  largura de tela. Nome pelo contexto: função declarada com",
           "  nome maiúsculo é função e só gera aviso APR901; convenção",
           "  avisa, contexto decide.",
           "- Comandos: aprumo verificar|formatar|testar|executar|contexto|api",
           "  [--json]. Diagnóstico tem código APR estável e correção.",
           ""]
    out.append("## Gramática (EBNF)")
    out += _blocos_codigo(_secao(spec, "3. Gramática"), "ebnf")
    out += ["", "## Palavras-chave (forma canônica; entrada sem acento é",
            "aceita e o formatador corrige)"]
    for celulas in _linhas_tabela(_secao(spec, "2. Léxico")):
        if celulas[0] in PALAVRAS:
            entrada = f" (entrada: {celulas[1]})" \
                if celulas[1] not in ("—", celulas[0]) else ""
            out.append(f"- {celulas[0]}{entrada} — {celulas[2]}")
    out.append("- reservadas para o futuro, proibidas como nome: "
               "escopo, dispare, aguarde")
    out += ["", "## Literais"]
    for celulas in _linhas_tabela(_secao(spec, "2. Léxico")):
        if celulas[1] in TIPOS_NUCLEO or celulas[1].startswith("Lista<") \
                or celulas[1].startswith("Mapa<"):
            out.append(f"- {celulas[0]} : {celulas[1]} — {celulas[2]}")
    out += ["", "## Tipos do núcleo"]
    for celulas in _linhas_tabela(_secao(spec, "4. Sistema de tipos")):
        if celulas[0].split("<")[0] in TIPOS_NUCLEO:
            out.append(f"- {celulas[0]} — {celulas[1]}; {celulas[2]}")
    out += ["- Capacidades: " + ", ".join(sorted(CAPACIDADES))]
    out += ["", "## Assinaturas da biblioteca núcleo"]
    for bloco in _blocos_codigo(_secao(spec, "7. Biblioteca"), "apr"):
        out.append(bloco)
    out += ["", "## Catálogo de erros e avisos"]
    for celulas in _linhas_tabela(_secao(spec, "10. Erros")):
        if celulas[0].startswith("APR"):
            out.append(f"- {celulas[0]} {celulas[1]}")
    out += ["", "## Correspondência inglês -> Aprumo por contexto",
            "Sinônimo em inglês cai no mesmo equivalente; mesma palavra",
            "em outro contexto pode ter outro equivalente."]
    for entrada in correspondencia:
        linha = f"- {entrada['ingles']} -> {entrada['aprumo']}"
        if entrada.get("contexto"):
            linha += f" [{entrada['contexto']}]"
        if entrada.get("nota"):
            linha += f" — {entrada['nota']}"
        out.append(linha)
    return "\n".join(out) + "\n", selo

# --- contexto embutido (gerado por aprumo/gerar_contexto.py; não editar) ---
CONTEXTO_SELO = '9d68caccb84f1e60'
CONTEXTO_EMBUTIDO = '# Aprumo v0.1 — contexto para IA\nLinguagem em português inteiro, feita para IA escrever sem\nadivinhar. Fluência embutida na ferramenta, gerada de\nESPECIFICACAO-v0.1.md e da correspondência; divergência com\na especificação é bug da ferramenta.\nSelo das fontes: 9d68caccb84f1e60\n\n## Regras que não se adivinha\n- Capacidade é parâmetro: disco, rede, relógio, aleatório,\n  ambiente, diário e argumentos só existem se entrarem na\n  assinatura. Argumentos.lista() devolve Lista<Texto>;\n  restritos_ao_vocabulario(mapa) canonicaliza o digitado\n  (sem acento, abreviação, sinônimo do sentido ancorado)\n  ou recusa nomeando sugestão/ambiguidade.\n  Função sem capacidade é pura. Só o hospedeiro cria capacidade\n  real para principal; teste cria falsa (LeituraDeArquivos.falsa).\n- Erro esperado é valor: Resultado<T, E> (Certo/Erro) e\n  Opcional<T> (Algum/Nenhum), caso exaustivo, tente propaga.\n  Sem nulo, sem tipo qualquer, sem exceção de fluxo, sem\n  conversão implícita, sem sombreamento, nome não usado é erro.\n- Conta devolve número direto; resultado(conta) confere e\n  devolve Resultado. Decimal é 19_90 (sublinhado = vírgula),\n  milhar com ponto: 1.000_00. Magnitude é número com escala\n  em português: 64 milhões, 1_5 bilhões (concordância\n  conferida, APR006). Percentual é razão exata: 10% é\n  10/100; Decimal.analisar aceita 10%, R$ 1.500 e\n  64 milhões; para_percentual escreve escala quando\n  grande (64 milhões por cento). Dinheiro é Decimal.\n- Conta de verdade (fatia 15A): constante é função do tipo\n  Flutuante.pi()/tau()/e()/proporção_áurea()/infinito()/\n  não_número(), sem capacidade e sem aproximação digitada.\n  Método do valor: x.seno(), x.raiz_quadrada(), x.piso(),\n  x.limitar(mínimo, máximo); sem dono: Flutuante.interpolar\n  (a, b, parte) e Flutuante.passo_suave(borda0, borda1, x).\n  Domínio inválido de Flutuante devolve não-número direto\n  (raiz de negativo, log de negativo; log(0) é -infinito);\n  conversão para Inteiro/Decimal devolve Resultado.\n  Ângulo é radiano. Último bit pode mudar entre motores:\n  conformidade compara com tolerância.\n- Potência e realismo (fatia 16): Mistura é modo fechado\n  por construtor (Mistura.tela()), nunca texto; Luz.\n  direcional(direção p/ a luz, cor, intensidade) e\n  Material.de(base, rugosidade, metalicidade, relevo,\n  iridescência); Cor.sombrear(normal, vista, luz,\n  material) tem difusa/especular/Fresnel/iridescência.\n  Desenho em lote é MontadorDeImagem: img.montador(),\n  desenhar pinta no lugar e devolve Unidade (comando,\n  sem atribuição), congelar() entrega Imagem. Camada:\n  Imagem.misturar(camada, modo, opacidade), desfocar,\n  brilho, mapear_tom, vinheta, reduzir (supersampling),\n  textura_ruído, iluminar_relevo, névoa.\n- A intérprete (fatia 17): negociar produto pronto\n  estrangeiro e trazer o sentido — exceção/estado vira\n  Resultado, nulo vira Nenhum (como_ponteiro), mutação\n  mora em célula/memória e a leitura devolve versão\n  nova, recurso só pela capacidade Estrangeiras\n  (restritas_a nomes exatos, compõe interseção).\n  Assinatura declarada em português como texto:\n  "inteiro32(ponteiro,texto)"; argumento que não\n  traduz não chama. fechar() vence o bilhete de função/\n  ponteiro/célula. chamar mora na intérprete legível em\n  Aprumo por cliente; assinatura/planta mentida pode\n  quebrar o processo e não vira Resultado — fronteira\n  insegura nomeada. Callback/variádica/struct por valor/\n  C++ mangled/Python embutido fora nomeados.\n- O construtor nosso (fatia 18): cena é dado —\n  Forma.esfera/elipsoide/caixa/plano/cilindro/\n  triângulo com Superfície.de(material, textura);\n  Textura é procedural (lisa/xadrez/listras/ruído/\n  pontos) e albedo é textura × cor_base (textura\n  como declarada pede cor_base branca). Luz3.\n  pontual/direcional/ambiente, Câmera.de(posição,\n  olhar_para, cima, campo_visão) e Cena.de(fundo)\n  .com_forma/.com_luz (cena nova, antiga válida).\n  renderizar(câmera, largura, altura, amostras)\n  traça raio primário, sombra projetada por raio e\n  rebote de reflexo até dois saltos; amostras é\n  grade determinística 1–4, mesmo pixel nos dois\n  motores/perfis. Forma inválida nunca é acertada.\n  CSG/textura externa/path tracing completo/\n  cáustica/volume/animação/BVH fora nomeados.\n- Camadas das imagens (fatia 19, dados das\n  imagens de referência, cobertura simples de todas):\n  Forma.malha(vértices, triângulos por índice de\n  três em três anti-horário de fora, superfície)\n  com normal suave por vértice calculada da\n  malha; índice inválido/degenerado é ignorado.\n  Forma.grupo([formas]) é objeto reutilizável\n  definido uma vez; forma.transformada(posição,\n  rotação radianos x→y→z, escala por eixo) é\n  instância consistente dele; escala zero ou\n  não-finita nunca acerta. Material.físico(cor,\n  rugosidade, metalicidade, relevo, iridescência,\n  transmissão, subsuperfície, anisotropia) e\n  receitas Material.vidro/pele/cabelo/tecido/\n  metal_gasto(cor): vidro atravessa por Snell,\n  pele espalha e vaza, cabelo estica o brilho.\n  Luz3.área(posição, cor, intensidade, raio) é\n  janela com sombra suave por fração visível.\n  Câmera.fotográfica(posição, olhar, cima, campo,\n  abertura, foco) borra fora do plano de foco\n  (amostras > 1). Imagem.sobrepor(camada, x, y,\n  opacidade) e Imagem.texto(texto, x, y, tamanho,\n  cor) com fonte 5x7 embutida compõem o quadro.\n  Subdivisão/UV/luz global completa/interface em\n  perspectiva fora nomeados.\n- Vídeo nosso (fatia 20): quadro é função do tempo\n  escrita pelo programa, parte.suavizar() suaviza\n  entrada/saída; Vídeo.de(quadros, quadros_por_\n  segundo 1-60) guarda quadros+ritmo como valor,\n  quantidade_quadros/largura/altura/duração/\n  quadro(i); video.para_gif() codifica GIF89a na\n  casa (paleta 3-3-2, pontilhamento, LZW próprio,\n  mesmo byte nos motores). MP4/som/borrão de\n  movimento fora nomeados.\n- se é expressão e senão é obrigatório. Repetição é para\n  cada nome[, índice] em Lista/Intervalo/Grade (linha a\n  linha), com pare/continue só dentro do laço; Intervalo.de/\n  com_passo tem fim exclusivo e vazio sem erro; Grade<T> é\n  largura × altura em ordem de leitura. seja é constante,\n  variável só\n  local, coleção alterada devolve coleção nova.\n- distinto separa identidade de texto. Tipo no singular,\n  coleção no plural regular. Um nome por operação.\n- Linha é unidade de sentido: quebra por estrutura, não por\n  largura de tela. Nome pelo contexto: função declarada com\n  nome maiúsculo é função e só gera aviso APR901; convenção\n  avisa, contexto decide.\n- Comandos: aprumo verificar|formatar|testar|executar|contexto|api\n  [--json]. Diagnóstico tem código APR estável e correção.\n\n## Gramática (EBNF)\narquivo        = [ modulo ] { item } ;\nmodulo         = "módulo" nome ;\nitem           = importe | declaracao_tipo | constante | funcao | teste ;\nconstante      = [ "público" ] "seja" NOME [ ":" tipo_ref ] "=" expressao ;\nimporte        = "importe" texto_literal "{" nome_importado\n                 { "," nome_importado } "}" ;\nnome_importado = nome | Nome ;\n\ndeclaracao_tipo = [ "público" ] "tipo" Nome "=" corpo_tipo ;\ncorpo_tipo     = "registro" "{" campo { "," campo } [ "," ] "}"\n               | "variantes" "{" variante { "," variante } [ "," ] "}"\n               | "distinto" tipo_ref ;\ncampo          = nome ":" tipo_ref ;\nvariante       = Nome [ "(" tipo_ref { "," tipo_ref } ")" ] ;\n\nfuncao         = [ "público" ] "função" nome_funcao "(" [ parametros ] ")"\n                 "->" tipo_ref bloco ;\nparametros     = parametro { "," parametro } ;\nparametro      = nome ":" tipo_ref ;\n\nteste          = "teste" texto_literal bloco ;\n\nbloco          = "{" { comando } [ expressao ] "}" ;\ncomando        = "seja" nome [ ":" tipo_ref ] "=" expressao\n               | "variável" nome [ ":" tipo_ref ] "=" expressao\n               | nome "=" expressao\n               | "retorne" expressao\n               | "verifique" expressao\n               | "para" "cada" nome [ "," nome ] "em" expressao bloco\n               | "pare"\n               | "continue"\n               | expressao ;\n\nexpressao      = expressao_ou ;\nexpressao_ou   = expressao_e { "ou" expressao_e } ;\nexpressao_e    = comparacao { "e" comparacao } ;\ncomparacao     = soma [ op_comparacao soma ] ;\nsoma           = produto { ( "+" | "-" ) produto } ;\nproduto        = unario { ( "*" | "/" | "%" ) unario } ;\nunario         = [ "não" | "-" ] posfixo ;\nposfixo        = primario { "." nome [ "(" [ argumentos ] ")" ]\n                          | "com" "{" nome ":" expressao\n                              { "," nome ":" expressao } "}" } ;\nprimario       = literal\n               | nome_funcao [ "(" [ argumentos ] ")" ]\n               | Nome "{" nome ":" expressao { "," nome ":" expressao } "}"\n               | "se" expressao bloco "senão" bloco\n               | "caso" expressao "{" braco { braco } "}"\n               | "tente" expressao\n               | "resultado" "(" expressao ")"\n               | "função" "(" [ parametros ] ")" "->" tipo_ref bloco\n               | "[" [ expressao { "," expressao } ] "]"\n               | "[" expressao "=>" expressao\n                     { "," expressao "=>" expressao } "]"\n               | "(" expressao ")" ;\nbraco          = padrao "=>" ( expressao | bloco ) ;\npadrao         = literal\n               | Nome [ "(" [ padrao { "," padrao } ] ")" ]\n               | nome\n               | "_" ;\nargumentos     = expressao { "," expressao } ;\n\ntipo_ref       = Nome [ "<" tipo_ref { "," tipo_ref } ">" ]\n               | "(" [ tipo_ref { "," tipo_ref } ] ")" "->" tipo_ref ;\nnome           = identificador minusculo ;\nNome           = identificador Maiusculo ;\nnome_funcao    = nome | Nome ;\nliteral        = texto_literal | numero [ escala ] [ "%" ]\n               | "verdadeiro"\n               | "falso" | "unidade" ;\nnumero         = inteiro_literal | decimal_literal\n               | flutuante_literal ;\nescala         = "mil" | "milhão" | "milhões" | "bilhão"\n               | "bilhões" | "trilhão" | "trilhões" ;\n\n## Palavras-chave (forma canônica; entrada sem acento é\naceita e o formatador corrige)\n- módulo (entrada: modulo) — declara o módulo do arquivo\n- importe — importa nomes de outro módulo\n- tipo — declara registro, variantes ou distinto\n- registro — tipo com campos nomeados\n- variantes — tipo com alternativas fechadas\n- distinto — tipo novo sobre um tipo existente\n- função (entrada: funcao) — declara função ou função anônima\n- público (entrada: publico) — torna item visível fora do módulo\n- seja — constante local\n- variável (entrada: variavel) — variável local mutável\n- retorne — devolve valor da função\n- se — expressão condicional\n- senão (entrada: senao) — ramo obrigatório do `se\n- caso — escolha exaustiva por padrão\n- tente — propaga `Erro`/`Nenhum` para quem chamou\n- teste — bloco de teste\n- verifique — afirmação, só dentro de `teste\n- verdadeiro — literal `Lógico\n- falso — literal `Lógico\n- e — conjunção lógica, com curto-circuito\n- ou — disjunção lógica, com curto-circuito\n- não (entrada: nao) — negação lógica\n- com — cópia de registro com campo trocado\n- resultado — conta conferida: devolve `Resultado` (seção 6.3)\n- para — repetição `para cada` (fatia 15B)\n- cada — repetição `para cada` (fatia 15B)\n- em — coleção do `para cada` (fatia 15B)\n- pare — sai do `para cada` mais interno (fatia 15B)\n- continue — pula para a próxima volta do `para cada` (fatia 15B)\n- reservadas para o futuro, proibidas como nome: escopo, dispare, aguarde\n\n## Literais\n- "Olá, Bruno" : Texto — aspas duplas; escapes `\\"`, `\\\\`, `\\n`, `\\t`, `\\r`, `\\u{...}\n- 42`, `-7`, `1.000.000 : Inteiro — decimal; ponto separa milhar em grupos de três, como em português; sinal faz parte do literal\n- 19_90`, `1.000_00`, `-0_5 : Decimal — _` ocupa o lugar da vírgula decimal; ponto separa milhar (ver abaixo)\n- 10%`, `19_90%`, `64 milhões% : Decimal — percentual exato: dividido por 100 (ver abaixo)\n- 1.5e3`, `2.0` com sufixo : Flutuante — exige expoente ou sufixo `f`: `2.0f\n- verdadeiro`, `falso : Lógico — palavras-chave\n- unidade : Unidade — constante do núcleo, único valor do tipo\n- [1, 2, 3] : Lista<Inteiro> — lista literal; `[]` exige tipo pelo contexto\n- ["nome" => "Bruno"] : Mapa<Texto, Texto> — mapa literal, ao menos um par\n\n## Tipos do núcleo\n- Lógico — verdadeiro`, `falso; sem verdade implícita de outro tipo\n- Inteiro — inteiro de 64 bits com sinal; estouro nunca volta silencioso (seção 6.3)\n- Decimal — decimal exato, até 38 dígitos; dinheiro é `Decimal`, nunca `Flutuante\n- Flutuante — ponto flutuante binário de 64 bits; medida aproximada; não usar para dinheiro\n- Texto — sequência imutável de pontos de código Unicode; sempre UTF-8 válido por construção\n- Octetos — sequência imutável de octetos; dado binário sem interpretação\n- Data — instante em UTC, precisão de segundo; texto é ISO 8601 com `Z\n- Duração — intervalo de tempo em segundos inteiros; pode ser negativa\n- Unidade — só `unidade; ausência de valor útil, explícita\n- Lista<T> — sequência imutável ordenada; alterar devolve lista nova\n- Mapa<C, V> — associação imutável chave → valor; chave: `Texto`, `Inteiro` ou distinto deles\n- Conjunto<T> — coleção imutável sem repetição; elemento com igualdade definida\n- Opcional<T> — Algum(valor)` ou `Nenhum; ausência explícita; não há nulo\n- Resultado<T, E> — Certo(valor)` ou `Erro(erro); falha esperada como valor\n- Intervalo — faixa de `Inteiro` com início, fim exclusivo e passo; vazio sem erro quando o passo não anda para o fim (fatia 15B)\n- Grade<T> — grade imutável largura × altura, ordem de leitura; alterar devolve grade nova (fatia 15B)\n- Cor — cor RGBA, canal `Inteiro` 0–255; alfa reto, não pré-multiplicado (fatia 15C)\n- Parada — posição `Flutuante` + `Cor; parada de gradiente (fatia 15C)\n- Gradiente — paradas ordenadas, linear ou radial; cor_em(parte)` (fatia 15C)\n- Ponto — x`, `y` em `Flutuante; posição; `y` cresce para baixo na tela (fatia 15C)\n- Vetor — x`, `y` em `Flutuante; deslocamento, distinto de `Ponto` (fatia 15C)\n- Transformação — transformação afim 2D; compor, aplicar, inverter (fatia 15C)\n- Imagem — grade de `Cor` desenhável; desenho devolve imagem nova; `para_png()` (fatia 15C)\n- Ruído — ruído de valor 2D com semente; determinístico entre motores (fatia 15C)\n- Mistura — modo de mistura fechado por construtor; normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença (fatia 16)\n- Luz — luz direcional: direção, cor, intensidade; direção aponta da superfície para a luz (fatia 16)\n- Material — cor base, rugosidade, metalicidade, relevo, iridescência; parâmetros em [0,1] presos (fatia 16)\n- MontadorDeImagem — montador mutável local de desenho em lote; pinta no lugar; `congelar()` entrega `Imagem` (fatia 16)\n- Ponto3 — x`, `y`, `z` em `Flutuante; posição no espaço, mão direita, `y` para cima (fatia 18)\n- Vetor3 — x`, `y`, `z` em `Flutuante; deslocamento no espaço, distinto de `Ponto3` (fatia 18)\n- Textura — textura procedural fechada por construtor; lisa/xadrez/listras/ruído/pontos (fatia 18)\n- Superfície — material + textura; albedo é textura × `cor_base` (fatia 18)\n- Forma — sólido fechado por construtor; esfera/elipsoide/caixa/plano/cilindro/triângulo (fatia 18)\n- Luz3 — luz no espaço; pontual/direcional/ambiente (fatia 18)\n- Câmera — posição, olhar, cima, campo de visão; campo vertical em radianos (fatia 18)\n- Cena — cena imutável: fundo, formas, luzes; renderizar` traça raios e devolve `Imagem` (fatia 18)\n- Capacidades: Aleatório, Ambiente, Argumentos, Diário, EscritaDeArquivos, Estrangeiras, LeituraDeArquivos, Rede, Relógio\n\n## Assinaturas da biblioteca núcleo\nfunção Texto.quantidade() -> Inteiro\nfunção Texto.está_vazio() -> Lógico\nfunção Texto.aparar() -> Texto\nfunção Texto.separar(separador: Texto) -> Lista<Texto>\nfunção Texto.conter(trecho: Texto) -> Lógico\nfunção Texto.para_octetos() -> Octetos\nfunção Octetos.quantidade() -> Inteiro\nfunção Octetos.para_texto() -> Resultado<Texto, ErroDeTexto>\nfunção Octetos.de(números: Lista<Inteiro>) -> Resultado<Octetos, ErroDeTexto>\nfunção Texto.selo() -> Inteiro\nfunção Octetos.está_vazio() -> Lógico\nfunção Octetos.obter(índice: Inteiro) -> Opcional<Inteiro>\nfunção Octetos.fatiar(início: Inteiro, fim: Inteiro) -> Octetos\nfunção Octetos.concatenar(outro: Octetos) -> Octetos\nfunção Octetos.acrescentar(octeto: Inteiro) -> Resultado<Octetos, ErroDeTexto>\nfunção Octetos.repetir(quantidade: Inteiro) -> Octetos\nfunção Octetos.para_lista() -> Lista<Inteiro>\nfunção Octetos.para_hexadecimal() -> Texto\nfunção Octetos.de_hexadecimal(texto: Texto) -> Resultado<Octetos, ErroDeAnálise>\nfunção Octetos.de_inteiro16(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.de_inteiro32(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.de_inteiro64(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.para_inteiro16(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.para_inteiro32(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.para_inteiro64(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.crc32() -> Inteiro\nfunção Octetos.adler32() -> Inteiro\nfunção Octetos.comprimir() -> Octetos\nfunção Octetos.descomprimir() -> Resultado<Octetos, ErroDeCompressão>\nfunção Octetos.selo() -> Inteiro\ntipo ErroDeTexto = variantes { NãoÉUtf8, ForaDoIntervalo(Inteiro) }\ntipo ErroDeCompressão = variantes { DadosInválidos }\nfunção Lista<T>.quantidade() -> Inteiro\nfunção Lista<T>.está_vazio() -> Lógico\nfunção Lista<T>.primeiro() -> Opcional<T>\nfunção Lista<T>.último() -> Opcional<T>\nfunção Lista<T>.obter(índice: Inteiro) -> Opcional<T>\nfunção Lista<T>.conter(valor: T) -> Lógico\nfunção Lista<T>.acrescentar(valor: T) -> Lista<T>\nfunção Lista<T>.remover(valor: T) -> Lista<T>\nfunção Lista<T>.transformar<U>(f: (T) -> U) -> Lista<U>\nfunção Lista<T>.filtrar(f: (T) -> Lógico) -> Lista<T>\nfunção Lista<T>.buscar(f: (T) -> Lógico) -> Opcional<T>\nfunção Lista<T>.reduzir<U>(inicial: U, f: (U, T) -> U) -> U\nfunção Lista<T>.ordenar() -> Lista<T>\nfunção Lista<Texto>.juntar(separador: Texto) -> Texto\nfunção Lista<T>.vazia() -> Lista<T>\nfunção Lista.gerar<T>(quantidade: Inteiro, f: (Inteiro) -> T) -> Lista<T>\nfunção Lista.repetir<T>(valor: T, quantidade: Inteiro) -> Lista<T>\nfunção Lista<T>.fatiar(início: Inteiro, fim: Inteiro) -> Lista<T>\nfunção Lista<T>.inverter() -> Lista<T>\nfunção Lista<T>.concatenar(outra: Lista<T>) -> Lista<T>\nfunção Lista<T>.definir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>\nfunção Lista<T>.inserir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>\nfunção Lista<T>.remover_em(índice: Inteiro) -> Opcional<Lista<T>>\n\nfunção Intervalo.de(início: Inteiro, fim: Inteiro) -> Intervalo\nfunção Intervalo.com_passo(início: Inteiro, fim: Inteiro, passo: Inteiro) -> Intervalo\nfunção Intervalo.início() -> Inteiro\nfunção Intervalo.fim() -> Inteiro\nfunção Intervalo.passo() -> Inteiro\nfunção Intervalo.quantidade() -> Inteiro\nfunção Intervalo.está_vazio() -> Lógico\nfunção Intervalo.conter(valor: Inteiro) -> Lógico\nfunção Intervalo.primeiro() -> Opcional<Inteiro>\nfunção Intervalo.último() -> Opcional<Inteiro>\nfunção Intervalo.para_lista() -> Lista<Inteiro>\nfunção Intervalo.transformar<U>(f: (Inteiro) -> U) -> Lista<U>\nfunção Intervalo.filtrar(f: (Inteiro) -> Lógico) -> Lista<Inteiro>\nfunção Intervalo.reduzir<U>(inicial: U, f: (U, Inteiro) -> U) -> U\n\nfunção Grade.criar<T>(largura: Inteiro, altura: Inteiro, valor: T) -> Grade<T>\nfunção Grade.gerar<T>(largura: Inteiro, altura: Inteiro, f: (Inteiro, Inteiro) -> T) -> Grade<T>\nfunção Grade<T>.largura() -> Inteiro\nfunção Grade<T>.altura() -> Inteiro\nfunção Grade<T>.quantidade() -> Inteiro\nfunção Grade<T>.está_vazio() -> Lógico\nfunção Grade<T>.obter(x: Inteiro, y: Inteiro) -> Opcional<T>\nfunção Grade<T>.definir(x: Inteiro, y: Inteiro, valor: T) -> Opcional<Grade<T>>\nfunção Grade<T>.transformar<U>(f: (T) -> U) -> Grade<U>\nfunção Grade<T>.vizinhos(x: Inteiro, y: Inteiro) -> Lista<T>\nfunção Grade<T>.para_lista() -> Lista<T>\n\nfunção Mapa<C, V>.quantidade() -> Inteiro\nfunção Mapa<C, V>.está_vazio() -> Lógico\nfunção Mapa<C, V>.obter(chave: C) -> Opcional<V>\nfunção Mapa<C, V>.conter(chave: C) -> Lógico\nfunção Mapa<C, V>.definir(chave: C, valor: V) -> Mapa<C, V>\nfunção Mapa<C, V>.remover(chave: C) -> Mapa<C, V>\nfunção Mapa<C, V>.chaves() -> Lista<C>\nfunção Mapa<C, V>.valores() -> Lista<V>\nfunção Mapa<C, V>.vazio() -> Mapa<C, V>\n\nfunção Conjunto<T>.quantidade() -> Inteiro\nfunção Conjunto<T>.está_vazio() -> Lógico\nfunção Conjunto<T>.conter(valor: T) -> Lógico\nfunção Conjunto<T>.acrescentar(valor: T) -> Conjunto<T>\nfunção Conjunto<T>.remover(valor: T) -> Conjunto<T>\nfunção Conjunto<T>.para_lista() -> Lista<T>\nfunção Conjunto.de<T>(valores: Lista<T>) -> Conjunto<T>\nfunção Conjunto<T>.vazio() -> Conjunto<T>\nfunção Inteiro.para_texto() -> Texto\nfunção Decimal.para_texto() -> Texto\nfunção Decimal.para_percentual() -> Texto\nfunção Flutuante.para_texto() -> Texto\nfunção Lógico.para_texto() -> Texto\nfunção Data.para_texto() -> Texto\nfunção Inteiro.para_decimal() -> Decimal\nfunção Inteiro.para_flutuante() -> Flutuante\nfunção Decimal.para_flutuante() -> Flutuante\nfunção Decimal.para_inteiro() -> Resultado<Inteiro, ErroDeConta>\nfunção Flutuante.para_inteiro() -> Resultado<Inteiro, ErroDeConta>\nfunção Flutuante.para_decimal() -> Resultado<Decimal, ErroDeConta>\nfunção Inteiro.analisar(texto: Texto) -> Resultado<Inteiro, ErroDeAnálise>\nfunção Decimal.analisar(texto: Texto) -> Resultado<Decimal, ErroDeAnálise>\nfunção Flutuante.analisar(texto: Texto) -> Resultado<Flutuante, ErroDeAnálise>\nfunção Flutuante.pi() -> Flutuante\nfunção Flutuante.tau() -> Flutuante\nfunção Flutuante.e() -> Flutuante\nfunção Flutuante.proporção_áurea() -> Flutuante\nfunção Flutuante.infinito() -> Flutuante\nfunção Flutuante.não_número() -> Flutuante\nfunção Flutuante.interpolar(a: Flutuante, b: Flutuante, parte: Flutuante) -> Flutuante\nfunção Flutuante.passo_suave(borda0: Flutuante, borda1: Flutuante, x: Flutuante) -> Flutuante\nfunção Flutuante.seno() -> Flutuante\nfunção Flutuante.cosseno() -> Flutuante\nfunção Flutuante.tangente() -> Flutuante\nfunção Flutuante.arco_seno() -> Flutuante\nfunção Flutuante.arco_cosseno() -> Flutuante\nfunção Flutuante.arco_tangente() -> Flutuante\nfunção Flutuante.arco_tangente2(x: Flutuante) -> Flutuante\nfunção Flutuante.exponencial() -> Flutuante\nfunção Flutuante.logaritmo() -> Flutuante\nfunção Flutuante.logaritmo10() -> Flutuante\nfunção Flutuante.logaritmo2() -> Flutuante\nfunção Flutuante.potência(expoente: Flutuante) -> Flutuante\nfunção Flutuante.raiz_quadrada() -> Flutuante\nfunção Flutuante.raiz_cúbica() -> Flutuante\nfunção Flutuante.hipotenusa(outro: Flutuante) -> Flutuante\nfunção Flutuante.absoluto() -> Flutuante\nfunção Flutuante.sinal() -> Flutuante\nfunção Flutuante.mínimo(outro: Flutuante) -> Flutuante\nfunção Flutuante.máximo(outro: Flutuante) -> Flutuante\nfunção Flutuante.limitar(mínimo: Flutuante, máximo: Flutuante) -> Flutuante\nfunção Flutuante.piso() -> Flutuante\nfunção Flutuante.teto() -> Flutuante\nfunção Flutuante.arredondar() -> Flutuante\nfunção Flutuante.truncar() -> Flutuante\nfunção Flutuante.fração() -> Flutuante\nfunção Flutuante.módulo_euclidiano(divisor: Flutuante) -> Flutuante\nfunção Flutuante.é_finito() -> Lógico\nfunção Flutuante.é_infinito() -> Lógico\nfunção Flutuante.é_não_número() -> Lógico\nfunção Inteiro.absoluto() -> Inteiro\nfunção Inteiro.sinal() -> Inteiro\nfunção Inteiro.mínimo(outro: Inteiro) -> Inteiro\nfunção Inteiro.máximo(outro: Inteiro) -> Inteiro\nfunção Inteiro.limitar(mínimo: Inteiro, máximo: Inteiro) -> Inteiro\nfunção Inteiro.módulo_euclidiano(divisor: Inteiro) -> Inteiro\nfunção Inteiro.e_bits(outro: Inteiro) -> Inteiro\nfunção Inteiro.ou_bits(outro: Inteiro) -> Inteiro\nfunção Inteiro.ou_exclusivo(outro: Inteiro) -> Inteiro\nfunção Inteiro.inverter_bits() -> Inteiro\nfunção Inteiro.deslocar_esquerda(quantidade: Inteiro) -> Inteiro\nfunção Inteiro.deslocar_direita(quantidade: Inteiro) -> Inteiro\nfunção Inteiro.selo() -> Inteiro\ntipo ErroDeConta = variantes { Estouro, DivisãoPorZero, NãoÉInteiro, IntervaloVazio, NãoÉDecimal }\ntipo ErroDeAnálise = variantes { FormatoInválido(Texto), ForaDoIntervalo(Texto) }\nfunção Data.analisar(texto: Texto) -> Resultado<Data, ErroDeAnálise>\nfunção Data.somar(duração: Duração) -> Data\nfunção Data.diferença(outra: Data) -> Duração\nfunção Duração.de_segundos(segundos: Inteiro) -> Duração\nfunção Duração.de_minutos(minutos: Inteiro) -> Duração\nfunção Duração.de_horas(horas: Inteiro) -> Duração\nfunção Duração.em_segundos() -> Inteiro\nfunção Relógio.agora() -> Data\nfunção Relógio.hoje() -> Data\nfunção Relógio.falso(instante: Data) -> Relógio\n\nfunção Aleatório.flutuante() -> Flutuante\nfunção Aleatório.inteiro_entre(mínimo: Inteiro, máximo: Inteiro)\n    -> Resultado<Inteiro, ErroDeConta>\nfunção Aleatório.escolher<T>(valores: Lista<T>) -> Opcional<T>\nfunção Aleatório.embaralhar<T>(valores: Lista<T>) -> Lista<T>\nfunção Aleatório.falso(semente: Inteiro) -> Aleatório\nfunção LeituraDeArquivos.ler_texto(caminho: Texto)\n    -> Resultado<Texto, ErroDeArquivo>\nfunção LeituraDeArquivos.ler_octetos(caminho: Texto)\n    -> Resultado<Octetos, ErroDeArquivo>\nfunção LeituraDeArquivos.existe(caminho: Texto) -> Lógico\nfunção LeituraDeArquivos.listar(pasta: Texto)\n    -> Resultado<Lista<Texto>, ErroDeArquivo>\nfunção LeituraDeArquivos.restrita_a(pasta: Texto) -> LeituraDeArquivos\nfunção LeituraDeArquivos.falsa(arquivos: Mapa<Texto, Texto>)\n    -> LeituraDeArquivos\n\nfunção EscritaDeArquivos.escrever_texto(caminho: Texto, conteúdo: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.escrever_octetos(caminho: Texto, conteúdo: Octetos)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.apagar(caminho: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.criar_pasta(caminho: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.mudar_nome(origem: Texto, destino: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.restrita_a(pasta: Texto) -> EscritaDeArquivos\nfunção EscritaDeArquivos.falsa() -> EscritaDeArquivos\ntipo ErroDeArquivo = variantes {\n  NãoEncontrado(Texto),\n  SemPermissão(Texto),\n  ForaDoAlcance(Texto),\n  NãoÉTexto(Texto),\n  FalhaDoSistema(Texto)\n}\nfunção Rede.buscar_texto(endereço: Texto)\n    -> Resultado<Texto, ErroDeRede>\nfunção Rede.enviar_texto(endereço: Texto, conteúdo: Texto)\n    -> Resultado<Texto, ErroDeRede>\nfunção Rede.restrita_a(domínio: Texto) -> Rede\nfunção Rede.falsa(respostas: Mapa<Texto, Texto>) -> Rede\n\nfunção Ambiente.obter(nome: Texto) -> Opcional<Texto>\nfunção Ambiente.restrita_a(nomes: Lista<Texto>) -> Ambiente\nfunção Ambiente.falso(valores: Mapa<Texto, Texto>) -> Ambiente\n\nfunção Diário.registrar(mensagem: Texto) -> Unidade\nfunção Diário.avisar(mensagem: Texto) -> Unidade\nfunção Diário.falso() -> Diário\n\nfunção Argumentos.lista() -> Lista<Texto>\nfunção Argumentos.restritos_ao_vocabulario(vocabulario: Mapa<Texto, Lista<Texto>>)\n    -> Resultado<Lista<Texto>, ErroDeArgumento>\nfunção Argumentos.falsos(valores: Lista<Texto>) -> Argumentos\n\ntipo ErroDeArgumento = variantes {\n  ForaDoVocabulário(Texto, Texto),\n  Ambíguo(Texto, Texto)\n}\ntipo ErroDeRede = variantes {\n  EndereçoInválido(Texto),\n  ForaDoAlcance(Texto),\n  SemResposta(Texto),\n  Resposta(Inteiro, Texto)\n}\nfunção Cor.rgba(vermelho: Inteiro, verde: Inteiro, azul: Inteiro, alfa: Inteiro) -> Cor\nfunção Cor.rgb(vermelho: Inteiro, verde: Inteiro, azul: Inteiro) -> Cor\nfunção Cor.de_hexadecimal(texto: Texto) -> Resultado<Cor, ErroDeAnálise>\nfunção Cor.sobre(fundo: Cor) -> Cor\nfunção Cor.com_alfa(alfa: Inteiro) -> Cor\nfunção Cor.interpolar(outra: Cor, parte: Flutuante) -> Cor\nfunção Cor.para_hexadecimal() -> Texto\nfunção Parada.de(posição: Flutuante, cor: Cor) -> Parada\nfunção Gradiente.linear(de: Cor, para: Cor) -> Gradiente\nfunção Gradiente.radial(de: Cor, para: Cor) -> Gradiente\nfunção Gradiente.de_paradas(paradas: Lista<Parada>) -> Gradiente\nfunção Gradiente.cor_em(parte: Flutuante) -> Cor\nfunção Gradiente.é_radial() -> Lógico\nfunção Ponto.de(x: Flutuante, y: Flutuante) -> Ponto\nfunção Ponto.origem() -> Ponto\nfunção Ponto.somar(vetor: Vetor) -> Ponto\nfunção Ponto.diferença(outro: Ponto) -> Vetor\nfunção Ponto.distância(outro: Ponto) -> Flutuante\nfunção Ponto.interpolar(outro: Ponto, parte: Flutuante) -> Ponto\nfunção Vetor.de(x: Flutuante, y: Flutuante) -> Vetor\nfunção Vetor.zero() -> Vetor\nfunção Vetor.somar(outro: Vetor) -> Vetor\nfunção Vetor.subtrair(outro: Vetor) -> Vetor\nfunção Vetor.escalar(fator: Flutuante) -> Vetor\nfunção Vetor.produto_escalar(outro: Vetor) -> Flutuante\nfunção Vetor.comprimento() -> Flutuante\nfunção Vetor.normalizar() -> Vetor\nfunção Vetor.girar(ângulo: Flutuante) -> Vetor\nfunção Vetor.ângulo() -> Flutuante\nfunção Transformação.identidade() -> Transformação\nfunção Transformação.transladar(dx: Flutuante, dy: Flutuante) -> Transformação\nfunção Transformação.girar(ângulo: Flutuante) -> Transformação\nfunção Transformação.escalar(sx: Flutuante, sy: Flutuante) -> Transformação\nfunção Transformação.cisalhar(kx: Flutuante, ky: Flutuante) -> Transformação\nfunção Transformação.compor(outra: Transformação) -> Transformação\nfunção Transformação.aplicar(ponto: Ponto) -> Ponto\nfunção Transformação.aplicar_vetor(vetor: Vetor) -> Vetor\nfunção Transformação.inverter() -> Opcional<Transformação>\nfunção Imagem.criar(largura: Inteiro, altura: Inteiro, fundo: Cor) -> Imagem\nfunção Imagem.de_grade(grade: Grade<Cor>) -> Imagem\nfunção Imagem.largura() -> Inteiro\nfunção Imagem.altura() -> Inteiro\nfunção Imagem.quantidade() -> Inteiro\nfunção Imagem.está_vazio() -> Lógico\nfunção Imagem.obter(x: Inteiro, y: Inteiro) -> Opcional<Cor>\nfunção Imagem.preencher(cor: Cor) -> Imagem\nfunção Imagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Imagem\nfunção Imagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Imagem\nfunção Imagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Imagem\nfunção Imagem.para_grade() -> Grade<Cor>\nfunção Imagem.para_png() -> Octetos\nfunção Ruído.com_semente(semente: Inteiro) -> Ruído\nfunção Ruído.valor2d(x: Flutuante, y: Flutuante) -> Flutuante\nfunção Ruído.fbm(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.semente() -> Inteiro\nfunção Mistura.normal() -> Mistura\nfunção Mistura.multiplicar() -> Mistura\nfunção Mistura.tela() -> Mistura\nfunção Mistura.sobrepor() -> Mistura\nfunção Mistura.luz_suave() -> Mistura\nfunção Mistura.adicionar() -> Mistura\nfunção Mistura.escurecer() -> Mistura\nfunção Mistura.clarear() -> Mistura\nfunção Mistura.diferença() -> Mistura\nfunção Mistura.nome() -> Texto\nfunção Luz.direcional(direção: Vetor, cor: Cor, intensidade: Flutuante) -> Luz\nfunção Material.de(cor_base: Cor, rugosidade: Flutuante, metalicidade: Flutuante, relevo: Flutuante, iridescência: Flutuante) -> Material\nfunção Cor.misturar(fundo: Cor, modo: Mistura, força: Flutuante) -> Cor\nfunção Cor.luminância() -> Flutuante\nfunção Cor.iridescente(parte: Flutuante, força: Flutuante) -> Cor\nfunção Cor.sombrear(normal: Vetor, vista: Vetor, luz: Luz, material: Material) -> Cor\nfunção Cor.para_linear() -> Cor\nfunção Cor.de_linear() -> Cor\nfunção Vetor.refletir(normal: Vetor) -> Vetor\nfunção Vetor.perpendicular() -> Vetor\nfunção Vetor.produto_cruzado(outro: Vetor) -> Flutuante\nfunção Ruído.gradiente(x: Flutuante, y: Flutuante, escala: Flutuante) -> Vetor\nfunção Ruído.crista(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.turbulência(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.fbm_torcido(x: Flutuante, y: Flutuante, oitavas: Inteiro, torção: Flutuante) -> Flutuante\nfunção Imagem.montador() -> MontadorDeImagem\nfunção Imagem.misturar(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Imagem\nfunção Imagem.desfocar(raio: Flutuante) -> Imagem\nfunção Imagem.brilho(raio: Flutuante, força: Flutuante) -> Imagem\nfunção Imagem.mapear_tom(exposição: Flutuante, contraste: Flutuante, saturação: Flutuante) -> Imagem\nfunção Imagem.vinheta(força: Flutuante, suavidade: Flutuante) -> Imagem\nfunção Imagem.reduzir(fator: Inteiro) -> Imagem\nfunção Imagem.textura_ruído(ruído: Ruído, escala: Flutuante, cor1: Cor, cor2: Cor, força: Flutuante, modo: Mistura) -> Imagem\nfunção Imagem.iluminar_relevo(ruído: Ruído, escala: Flutuante, força: Flutuante, luz: Luz) -> Imagem\nfunção Imagem.névoa(cor: Cor, força: Flutuante, base: Flutuante) -> Imagem\nfunção MontadorDeImagem.largura() -> Inteiro\nfunção MontadorDeImagem.altura() -> Inteiro\nfunção MontadorDeImagem.preencher(cor: Cor) -> Unidade\nfunção MontadorDeImagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Unidade\nfunção MontadorDeImagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Unidade\nfunção MontadorDeImagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Unidade\nfunção MontadorDeImagem.camada(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Unidade\nfunção MontadorDeImagem.congelar() -> Imagem\nfunção Estrangeiras.abrir(nome: Texto) -> Resultado<BibliotecaEstrangeira, ErroEstrangeiro>\nfunção Estrangeiras.restritas_a(nomes: Lista<Texto>) -> Estrangeiras\nfunção Estrangeiras.falsas(nomes: Lista<Texto>) -> Estrangeiras\nfunção BibliotecaEstrangeira.declarar(nome: Texto, assinatura: Texto) -> Resultado<FunçãoEstrangeira, ErroEstrangeiro>\nfunção BibliotecaEstrangeira.fechar() -> Unidade\nfunção BibliotecaEstrangeira.nome() -> Texto\nfunção BibliotecaEstrangeira.está_aberta() -> Lógico\nfunção FunçãoEstrangeira.chamar(argumentos: Lista<ValorEstrangeiro>) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção FunçãoEstrangeira.nome() -> Texto\nfunção FunçãoEstrangeira.assinatura() -> Texto\nfunção ValorEstrangeiro.de_inteiro(valor: Inteiro) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_flutuante(valor: Flutuante) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_texto(valor: Texto) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_octetos(valor: Octetos) -> ValorEstrangeiro\nfunção ValorEstrangeiro.nulo() -> ValorEstrangeiro\nfunção ValorEstrangeiro.unidade() -> ValorEstrangeiro\nfunção ValorEstrangeiro.célula() -> ValorEstrangeiro\nfunção ValorEstrangeiro.memória(quantidade: Inteiro) -> ValorEstrangeiro\nfunção ValorEstrangeiro.como_inteiro() -> Opcional<Inteiro>\nfunção ValorEstrangeiro.como_flutuante() -> Opcional<Flutuante>\nfunção ValorEstrangeiro.como_texto() -> Opcional<Texto>\nfunção ValorEstrangeiro.como_octetos() -> Opcional<Octetos>\nfunção ValorEstrangeiro.como_ponteiro() -> Opcional<ValorEstrangeiro>\nfunção ValorEstrangeiro.é_nulo() -> Lógico\nfunção ValorEstrangeiro.é_ponteiro() -> Lógico\nfunção ValorEstrangeiro.selo() -> Inteiro\nfunção ValorEstrangeiro.ler_inteiro(deslocamento: Inteiro, tamanho: Inteiro) -> Resultado<Inteiro, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_flutuante(deslocamento: Inteiro) -> Resultado<Flutuante, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_texto(deslocamento: Inteiro) -> Resultado<Texto, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_octetos(deslocamento: Inteiro, quantidade: Inteiro) -> Resultado<Octetos, ErroEstrangeiro>\nfunção ValorEstrangeiro.escrever_inteiro(deslocamento: Inteiro, tamanho: Inteiro, valor: Inteiro) -> Resultado<Unidade, ErroEstrangeiro>\nfunção ValorEstrangeiro.escrever_octetos(deslocamento: Inteiro, valor: Octetos) -> Resultado<Unidade, ErroEstrangeiro>\nfunção ValorEstrangeiro.avançar(deslocamento: Inteiro) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção ValorEstrangeiro.conteúdo() -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção Ponto3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Ponto3\nfunção Ponto3.origem() -> Ponto3\nfunção Ponto3.somar(vetor: Vetor3) -> Ponto3\nfunção Ponto3.diferença(outro: Ponto3) -> Vetor3\nfunção Ponto3.distância(outro: Ponto3) -> Flutuante\nfunção Ponto3.interpolar(outro: Ponto3, parte: Flutuante) -> Ponto3\nfunção Vetor3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Vetor3\nfunção Vetor3.zero() -> Vetor3\nfunção Vetor3.somar(outro: Vetor3) -> Vetor3\nfunção Vetor3.subtrair(outro: Vetor3) -> Vetor3\nfunção Vetor3.escalar(fator: Flutuante) -> Vetor3\nfunção Vetor3.produto_escalar(outro: Vetor3) -> Flutuante\nfunção Vetor3.produto_vetorial(outro: Vetor3) -> Vetor3\nfunção Vetor3.comprimento() -> Flutuante\nfunção Vetor3.normalizar() -> Vetor3\nfunção Vetor3.refletir(normal: Vetor3) -> Vetor3\nfunção Textura.lisa(cor: Cor) -> Textura\nfunção Textura.xadrez(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.listras(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.ruído(ruído: Ruído, cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.pontos(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Superfície.de(material: Material, textura: Textura) -> Superfície\nfunção Forma.esfera(centro: Ponto3, raio: Flutuante, superfície: Superfície) -> Forma\nfunção Forma.elipsoide(centro: Ponto3, raios: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.caixa(centro: Ponto3, meias: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.plano(ponto: Ponto3, normal: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.cilindro(base: Ponto3, eixo: Vetor3, raio: Flutuante, altura: Flutuante, superfície: Superfície) -> Forma\nfunção Forma.triângulo(a: Ponto3, b: Ponto3, c: Ponto3, superfície: Superfície) -> Forma\nfunção Luz3.pontual(posição: Ponto3, cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Luz3.direcional(direção: Vetor3, cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Luz3.ambiente(cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Câmera.de(posição: Ponto3, olhar_para: Ponto3, cima: Vetor3, campo_visão: Flutuante) -> Câmera\nfunção Cena.de(fundo: Cor) -> Cena\nfunção Cena.com_forma(forma: Forma) -> Cena\nfunção Cena.com_luz(luz: Luz3) -> Cena\nfunção Cena.quantidade_formas() -> Inteiro\nfunção Cena.quantidade_luzes() -> Inteiro\nfunção Cena.renderizar(câmera: Câmera, largura: Inteiro, altura: Inteiro, amostras: Inteiro) -> Imagem\nfunção Forma.malha(vértices: Lista<Ponto3>, triângulos: Lista<Inteiro>, superfície: Superfície) -> Forma\nfunção Forma.grupo(formas: Lista<Forma>) -> Forma\nfunção Forma.transformada(posição: Ponto3, rotação: Vetor3, escala: Vetor3) -> Forma\nfunção Material.físico(cor, rugosidade, metalicidade, relevo,\n  iridescência, transmissão, subsuperfície, anisotropia) -> Material\nfunção Material.vidro(cor) -> Material\nfunção Material.pele(cor) -> Material\nfunção Material.cabelo(cor) -> Material\nfunção Material.tecido(cor) -> Material\nfunção Material.metal_gasto(cor) -> Material\nfunção Luz3.área(posição: Ponto3, cor: Cor, intensidade: Flutuante,\n  raio: Flutuante) -> Luz3\nfunção Câmera.fotográfica(posição, olhar_para, cima, campo,\n  abertura, foco) -> Câmera\nfunção Imagem.sobrepor(camada: Imagem, x: Inteiro, y: Inteiro,\n  opacidade: Flutuante) -> Imagem\nfunção Imagem.texto(texto: Texto, x: Inteiro, y: Inteiro,\n  tamanho: Inteiro, cor: Cor) -> Imagem\nfunção Vídeo.de(quadros: Lista<Imagem>, quadros_por_segundo: Inteiro) -> Vídeo\nfunção Vídeo.quantidade_quadros() -> Inteiro\nfunção Vídeo.largura() -> Inteiro\nfunção Vídeo.altura() -> Inteiro\nfunção Vídeo.duração() -> Flutuante\nfunção Vídeo.quadro(índice: Inteiro) -> Opcional<Imagem>\nfunção Vídeo.para_gif() -> Octetos\nfunção Flutuante.suavizar() -> Flutuante  // método do valor: parte.suavizar()\n\n## Catálogo de erros e avisos\n- APR001 arquivo não é UTF-8 válido ou tem BOM\n- APR002 caractere de controle cru em literal `Texto\n- APR003 literal `Inteiro` fora do intervalo de 64 bits\n- APR004 literal `Decimal` além de 38 dígitos significativos\n- APR005 literal numérico mal formado (ponto decimal inglês, agrupamento torto), com correção\n- APR006 concordância da escala errada (`1 milhões`, `2 milhão`), com correção\n- APR007 argumento de linha de comando não é UTF-8 válido, recusado pelo hospedeiro\n- APR101 ponto e vírgula ou símbolo que a linguagem não tem\n- APR102 palavra-chave usada como identificador\n- APR103 comparação encadeada\n- APR104 construção fora da gramática, com o esperado nomeado\n- APR201 importe` de nome não declarado `público\n- APR202 módulo importado não encontrado\n- APR203 ciclo de importação\n- APR204 nome repetido ou sombreamento no mesmo escopo\n- APR205 redeclaração de nome reservado do núcleo\n- APR206 importação não usada\n- APR207 nome não declarado, com sugestão quando houver próximo\n- APR301 registro literal sem campo obrigatório\n- APR302 registro literal com campo repetido ou desconhecido\n- APR303 construtor de variante sem tipo conhecido nem qualificação\n- APR304 tipo` sem `registro`, `variantes` ou `distinto\n- APR305 anotação de tipo diferente do valor inicial\n- APR306 condição que não é `Lógico\n- APR307 igualdade ou comparação entre tipos diferentes ou sem igualdade\n- APR308 operador sobre tipo que não o aceita\n- APR309 operação do tipo interno sobre `distinto\n- APR310 função guardada onde a v0.1 não permite\n- APR311 tente` com tipo de erro diferente do retorno da função\n- APR312 tente` sobre valor que não é `Resultado` nem `Opcional\n- APR313 tente` fora de função\n- APR314 ramos de `se` ou braços de `caso` com tipos diferentes\n- APR315 chave repetida em mapa literal\n- APR316 método inexistente, com sugestão do nome mais próximo\n- APR317 ordenar` sobre elemento não comparável\n- APR318 argumento com tipo diferente do parâmetro\n- APR319 quantidade de argumentos diferente da assinatura\n- APR320 resultado(...)` sobre expressão não numérica ou aninhado\n- APR321 para cada` sobre tipo não iterável (só `Lista`, `Intervalo` e `Grade`)\n- APR401 capacidade guardada, devolvida, posta em coleção ou forjada\n- APR402 efeito sem capacidade declarada como parâmetro\n- APR403 capacidade falsa fora de bloco `teste\n- APR404 principal` ausente no `executar`, repetida ou com parâmetro que não é capacidade\n- APR501 caminho de função sem `retorne\n- APR502 valor descartado, incluindo `Resultado` e `Opcional` ignorados\n- APR503 verifique` fora de `teste` ou com expressão que não é `Lógico\n- APR504 atribuição a quem não é `variável` local\n- APR505 seja`, `variável` ou parâmetro não usado\n- APR506 caso` não exaustivo, listando o que falta\n- APR507 função anônima capturando `variável\n- APR508 braço de `caso` inalcançável\n- APR509 pare` ou `continue` fora de `para cada\n- APR601 conta fora de `resultado(...)` estourou ou dividiu por zero\n- APR602 pilha esgotada por recursão sem fim\n- APR603 construção fora do subconjunto do gerador nativo, com o limite nomeado (seção 9.6)\n- APR901 nome fora da convenção da seção 2.3\n- APR902 coleção com nome no singular ou item com nome no plural\n\n## Correspondência inglês -> Aprumo por contexto\nSinônimo em inglês cai no mesmo equivalente; mesma palavra\nem outro contexto pode ter outro equivalente.\n- fn / function / def -> função\n- let / const -> seja — constante; imutável por padrão\n- var / mut -> variável — só local, nunca global\n- return -> retorne\n- if -> se\n- else -> senão — obrigatório: se é expressão\n- match / switch -> caso — exaustivo, conferido pelo compilador\n- try -> tente — propagate, ? operator; propaga Resultado/Opcional, não é exceção\n- module -> módulo\n- import / use -> importe — sempre nomeado, sem curinga\n- type -> tipo\n- struct / record / class -> registro — data only; sem herança, sem método escondido\n- enum / union / sum type -> variantes\n- newtype / distinct type -> distinto\n- public / export -> público\n- private -> (padrão, sem palavra) — o que não é público já é privado\n- test -> teste [palavra-chave no código]\n- assert -> verifique\n- main -> principal — declara as capacidades que o hospedeiro entrega\n- true -> verdadeiro\n- false -> falso\n- and -> e\n- or -> ou\n- not -> não\n- scope -> escopo — concorrência estruturada, fase 2\n- spawn -> dispare — só dentro de escopo, nada solto\n- await -> aguarde\n- async -> (sem palavra) — sem coloração assíncrona: tarefa mora no escopo\n- string / str -> Texto\n- int / integer -> Inteiro\n- float / double -> Flutuante — nunca para dinheiro\n- decimal / money -> Decimal\n- bool / boolean -> Lógico\n- bytes / bytearray -> Octetos\n- date / datetime -> Data\n- duration -> Duração\n- unit / void / NoneType -> Unidade\n- list / array / vec -> Lista\n- map / dict / hashmap -> Mapa [tipo coleção chave-valor]\n- set -> Conjunto\n- option / maybe / optional -> Opcional\n- result / either -> Resultado\n- some -> Algum\n- none / null / nil / undefined -> Nenhum — só dentro de Opcional; nulo solto não existe\n- ok -> Certo\n- err / error value -> Erro\n- exception / throw / raise -> (não existe) [mecanismo de erro da linguagem] — tradução literal: exceção; conceito recusado, erro esperado é Resultado\n- exception / exemption -> exceção [regra guardada como dado, permissão, acesso] — tipo variantes com ExceçãoPara(Admin), tratada no caso\n- exception / unless -> se / caso [regra escrita como lógica no código] — em português a exceção à regra se diz com se: recuse as entradas, se for admin aceite a entrada; no código é se/senão ou caso, sem palavra exceção\n- any / dynamic -> (não existe) — tipo sempre declarado ou inferido com nome\n- filesystem read / fs read -> LeituraDeArquivos\n- filesystem write / fs write -> EscritaDeArquivos\n- network / http client -> Rede\n- clock / time source -> Relógio\n- random / rng -> Aleatório\n- environment variables / env -> Ambiente\n- logger / log -> Diário — registrar/avisar no diário de eventos\n- command line arguments / argv / args -> Argumentos — Argumentos.lista() devolve Lista<Texto> sem o nome do programa; restritos_ao_vocabulario canonicaliza; falsos em teste\n- fake / mock / stub -> falsa — capability; ex.: LeituraDeArquivos.falsa([...]) em teste\n- capability narrowing / restrict -> restrita_a\n- read_text / read_file -> ler_texto\n- write_text / write_file -> escrever_texto\n- trim / strip -> aparar\n- length / size / count / len -> quantidade — um nome só para os quatro sinônimos\n- split -> separar\n- join -> juntar\n- contains / includes -> conter\n- keys -> chaves\n- values -> valores\n- get -> obter — map; devolve Opcional, nunca nulo\n- parse -> analisar — devolve Resultado\n- format -> para_texto [valor virando texto] — value to text\n- map -> transformar [transformar cada item da lista] — transform each\n- filter -> filtrar\n- reduce / fold -> reduzir\n- find / search -> buscar — devolve Opcional\n- sort -> ordenar\n- first / head -> primeiro — devolve Opcional\n- last -> último — devolve Opcional\n- is_empty -> está_vazio\n- push / append / add -> acrescentar — devolve coleção nova, não muta\n- remove / delete -> remover — devolve coleção nova\n- now -> agora — clock\n- today -> hoje\n- choose / pick -> escolher — random\n- shuffle -> embaralhar\n- seed -> semente — random\n- rename -> mudar_nome — file; renomear não está no dicionário; composto verbo_objeto\n- exists -> existe — file\n- path -> caminho\n- folder / directory -> pasta\n- file -> arquivo\n- check -> aprumo verificar — command\n- format -> aprumo formatar [comando da ferramenta] — command\n- test -> aprumo testar [comando da ferramenta] — command\n- run -> aprumo executar — command\n- context pack for AI -> aprumo contexto — gramática + assinaturas + esta correspondência, num arquivo só\n- api listing -> aprumo api\n- checked arithmetic -> resultado(...) [conta que pode falhar ou estourar] — dentro dos parênteses a conta avalia conferida e devolve Certo ou Erro; fora, conta devolve número direto\n- decimal literal -> 19_90 [literal Decimal no código] — sublinhado ocupa o lugar da vírgula decimal brasileira, sem competir com a vírgula de argumentos; ponto separa milhar: 1.000_00\n- scientific notation / exponent notation -> número com escala (64 milhões, 1_5 bilhões) [magnitude de número] — mantissa + palavra de magnitude em português: mil, milhão/milhões, bilhão/bilhões, trilhão/trilhões, com concordância conferida (APR006); sem fileira de zeros e sem 6.4e7\n- percent / percentage -> 10% [razão exata] — literal Decimal dividido por 100; Decimal.para_percentual escreve, grande em escala (64 milhões por cento)\n- vocabulary restriction / allowlist arguments -> restritos_ao_vocabulario [argumentos de linha de comando] — canonicaliza sem acento, abreviação e sinônimo do sentido ancorado; fora recusa com sugestão, ambiguidade é erro nomeado\n- synonym -> sinônimo [vocabulário declarado] — do tesauro pt-BR, só do sentido ancorado pela forma declarada; seção conjunta embutida na compilação\n- acronym / abbreviation -> abreviação [vocabulário declarado] — forma declarada ou prefixo único de pelo menos três letras\n- build profile / release mode -> --perfil rapido / --perfil arvore [escolha no início do projeto] — bifurcação: rapido é o trem-bala de projeto pequeno e rápido, arvore é a árvore que floresce de projeto grande; mesma língua e semântica\n- generational handle / version stamp -> bilhete [referência a fileira montada] — geração+versão conferidos antes de tocar a fileira; bilhete vencido é recusado sem tocar memória errada\n- sin -> seno — Flutuante, ângulo em radiano: x.seno()\n- cos -> cosseno — Flutuante, ângulo em radiano: x.cosseno()\n- tan -> tangente — Flutuante, ângulo em radiano: x.tangente()\n- asin -> arco_seno — fora de [-1, 1] devolve não-número\n- acos -> arco_cosseno — fora de [-1, 1] devolve não-número\n- atan -> arco_tangente\n- atan2 -> arco_tangente2 — y.arco_tangente2(x), quadrante pelos sinais\n- exp -> exponencial — grande demais devolve infinito\n- log / ln -> logaritmo — natural; log(0) é -infinito, negativo é não-número\n- log10 -> logaritmo10\n- log2 -> logaritmo2\n- pow -> potência — base.potência(expoente); inválida devolve não-número\n- sqrt -> raiz_quadrada — negativo devolve não-número\n- cbrt -> raiz_cúbica — aceita negativo\n- hypot -> hipotenusa — a.hipotenusa(b), sem estouro intermediário\n- abs -> absoluto — Flutuante e Inteiro; Inteiro no menor valor é estouro definido\n- sign / signum -> sinal — mesmo tipo: -1, zero ou 1\n- min -> mínimo — dois valores; Flutuante propaga não-número\n- max -> máximo — dois valores; Flutuante propaga não-número\n- clamp -> limitar — x.limitar(mínimo, máximo)\n- floor -> piso — devolve Flutuante\n- ceil -> teto — devolve Flutuante\n- round -> arredondar — meio-para-par, documentado; devolve Flutuante\n- trunc -> truncar — em direção a zero; devolve Flutuante\n- fract -> fração — parte fracionária com o sinal do valor\n- euclidean modulo / rem_euclid -> módulo_euclidiano — resto nunca negativo; Inteiro e Flutuante\n- lerp -> interpolar — Flutuante.interpolar(a, b, parte); fora de [0, 1] extrapola\n- smoothstep -> passo_suave — Flutuante.passo_suave(borda0, borda1, x), preso a [0, 1]\n- pi -> Flutuante.pi() — constante nomeada sem capacidade; nunca aproximação digitada\n- tau -> Flutuante.tau() — exatamente o dobro de pi em double\n- Euler\'s number -> Flutuante.e() — constante nomeada; e sozinho é a conjunção da língua\n- golden ratio -> Flutuante.proporção_áurea() — (1 + raiz(5)) / 2 em double\n- infinity -> Flutuante.infinito() — valor especial de Flutuante, sem capacidade\n- NaN -> Flutuante.não_número() — diferente de si mesmo; domínio inválido devolve direto\n- is_finite -> é_finito\n- is_infinite -> é_infinito\n- is_nan -> é_não_número\n- to_float / as f64 -> para_flutuante — Inteiro/Decimal para Flutuante: double mais próximo, escrito no código\n- float to int conversion -> para_inteiro — Flutuante para Inteiro: trunca e devolve Resultado\n- float to decimal conversion -> para_decimal — Flutuante para Decimal: representação mais curta que volta ao mesmo flutuante, Resultado\n- for each / for loop -> para cada — uma forma só; com índice: para cada nome, índice em coleção\n- break -> pare — só dentro de para cada; fora é APR509\n- continue -> continue — só dentro de para cada; fora é APR509\n- range -> Intervalo — Intervalo.de(início, fim) fim exclusivo; com_passo para passo; vazio sem erro\n- enumerate -> para cada nome, índice em — enumerar é a forma com índice do para cada, sem método concorrente\n- zip -> (sem método) — parear não entra nesta fatia; índice do para cada com obter cobre, sem tipo par\n- grid / matrix -> Grade — Grade<T> largura × altura, ordem de leitura; para cada entrega linha\n- slice -> fatiar — índices presos ao intervalo da lista (clamp), nunca quebra\n- reverse -> inverter — devolve lista nova\n- concat -> concatenar — devolve lista nova\n- generate -> gerar — Lista.gerar(quantidade, função do índice); Grade.gerar(largura, altura, função de x e y)\n- repeat -> repetir — Lista.repetir(valor, quantidade); quantidade menor ou igual a zero é vazia\n- insert -> inserir — fora de 0 até a quantidade devolve Nenhum\n- neighbors -> vizinhos — 4 ortogonais em ordem de leitura: cima, esquerda, direita, baixo\n- width -> largura — Grade.largura()\n- height -> altura — Grade.altura()\n- step -> passo — Intervalo.com_passo(início, fim, passo); passo zero é vazio\n- color -> Cor — canal Inteiro 0-255 com clamp; Cor.rgba/rgb, campos vermelho/verde/azul/alfa\n- alpha -> alfa — alfa reto 0-255; sobre(fundo) compõe, com_alfa troca\n- gradient -> Gradiente — linear/radial de duas cores e de_paradas com paradas múltiplas; cor_em(parte)\n- gradient stop / color stop -> Parada — Parada.de(posição, cor)\n- point -> Ponto — posição x/y Flutuante; y para baixo na tela\n- vector -> Vetor — deslocamento x/y; comprimento, normalizar, girar\n- transform / affine transform -> Transformação — identidade, transladar, girar, escalar, cisalhar, compor, aplicar\n- image / canvas / bitmap -> Imagem — grade de Cor desenhável; desenho devolve imagem nova em lote\n- draw / paint / render -> desenhar — métodos da Imagem: preencher, ponto, linha, retângulo, círculo, elipse, triângulo, polígono\n- line / stroke -> linha — Imagem.linha(de, para, espessura, cor), cápsula de pontas redondas\n- rectangle / rect -> retângulo — preenchido; retângulo_contorno é a moldura\n- circle -> círculo — preenchido; círculo_contorno é o anel\n- ellipse -> elipse — centro, raio_x, raio_y, rotação em radiano\n- polygon -> polígono — preenchido pela regra par-ímpar; triângulo é o caso de três pontos\n- antialiasing / coverage / supersampling -> cobertura — superamostragem fixa 4x4, alfa efetivo = alfa × cobertura\n- fill -> preencher — compõe alfa sobre o já pintado, não substitui\n- outline / stroke (shape) -> contorno — retângulo_contorno e círculo_contorno\n- noise / value noise / fbm -> Ruído — Ruído.com_semente, valor2d em [-1,1], fbm com oitavas; determinístico\n- hash / hashCode -> selo — hash determinístico estável: Inteiro.selo, Texto.selo, Octetos.selo; não criptográfico\n- crc / crc32 / checksum -> crc32 — Octetos.crc32() IEEE, Inteiro não-negativo; adler32 idem\n- deflate / compress / zlib -> comprimir — formato zlib RFC 1950 nível 6; descomprimir devolve Resultado com ErroDeCompressão\n- inflate / decompress / unzip -> descomprimir — teto de 256 MiB contra bomba de descompressão\n- png / encode png / save png -> para_png — Imagem.para_png() -> Octetos, 8 bits RGBA, filtro nenhum; escrever com EscritaDeArquivos\n- read file / readFile -> ler_texto — LeituraDeArquivos.ler_texto, caminho relativo restrito\n- write file / writeFile -> escrever_texto — EscritaDeArquivos.escrever_texto; escrever_octetos para binário/PNG\n- random float / random() -> flutuante — Aleatório.flutuante() em [0,1) determinístico da semente\n- bitwise and / & -> e_bits — bits de Inteiro são métodos, sem operador novo: e_bits, ou_bits, ou_exclusivo, inverter_bits\n- shift left / << -> deslocar_esquerda — deslocar_direita é aritmético; fora de 0-63 é definido\n- hex / to hex -> para_hexadecimal — Cor.para_hexadecimal #RRGGBBAA; Octetos.para_hexadecimal minúsculo sem prefixo\n- big-endian / byte order -> maior_primeiro — maior_primeiro verdadeiro = octeto mais significativo primeiro; falso = little-endian\n- length / magnitude / norm (vector) -> comprimento — Vetor.comprimento(); quantidade continua sendo o tamanho de coleção\n- angle / radians -> ângulo — ângulo sempre em radiano; grau não tem forma canônica\n- blend mode -> Mistura — modo fechado por construtor: normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença; nunca texto solto\n- blend -> misturar — Cor.misturar(fundo, modo, força) e Imagem.misturar(camada, modo, opacidade)\n- light / directional light -> Luz — Luz.direcional(direção, cor, intensidade); direção aponta da superfície para a luz\n- material / PBR material -> Material — Material.de(cor_base, rugosidade, metalicidade, relevo, iridescência)\n- shade / lighting -> sombrear — Cor.sombrear(normal, vista, luz, material): difusa, especular, Fresnel, iridescência\n- canvas builder / batch drawing -> MontadorDeImagem — montador mutável local: pinta no lugar, congelar() entrega Imagem; desenho devolve Unidade\n- freeze / build -> congelar — MontadorDeImagem.congelar() copia uma vez e entrega Imagem imutável\n- blur -> desfocar — Imagem.desfocar(raio): caixa separável pré-multiplicada, borda presa\n- glow / bloom -> brilho — Imagem.brilho(raio, força): soma cópia desfocada pesada pela luminância\n- tone mapping -> mapear_tom — Imagem.mapear_tom(exposição, contraste, saturação) fílmico\n- vignette -> vinheta — Imagem.vinheta(força, suavidade) por distância ao centro\n- fog / atmospheric perspective -> névoa — Imagem.névoa(cor, força, base): véu em passo suave até o chão\n- bump mapping -> iluminar_relevo — Imagem.iluminar_relevo(ruído, escala, força, luz): normal do gradiente do ruído\n- noise texture -> textura_ruído — Imagem.textura_ruído com fbm_torcido entre duas cores pelo modo\n- luminance -> luminância — Cor.luminância() Rec. 709 sobre canal normalizado\n- iridescence -> iridescente — Cor.iridescente(parte, força): paleta cíclica; no sombrear pesa pelo Fresnel\n- domain warping -> fbm_torcido — Ruído.fbm_torcido(x, y, oitavas, torção) determinístico\n- ridged noise -> crista — Ruído.crista em [-1,1]; turbulência é |fbm| mapeado\n- foreign function interface / FFI -> a intérprete — categoria: negociação; não é tradutor de palavra: conhece a língua estrangeira e a Aprumo e traz o sentido (exceção vira Resultado, nulo vira Nenhum, mutação vira versão nova)\n- dynamic library / shared library -> BibliotecaEstrangeira — aberta só pela capacidade Estrangeiras, pelo nome simples exato; restritas_a estreita e compõe interseção\n- symbol / exported function -> declarar — biblioteca.declarar(nome, assinatura em português) devolve FunçãoEstrangeira ou ErroEstrangeiro.SímboloNãoEncontrado\n- function signature / prototype -> assinatura — declarada em português como texto: inteiro32(ponteiro,texto); até 8 parâmetros, sem retorno octetos\n- handle -> bilhete — posse na fronteira: fechar() sobe a geração e função/ponteiro/célula velhos são BilheteVencido sem tocar a biblioteca fechada\n- null pointer -> Nenhum — retorno ponteiro nulo volta nulo e como_ponteiro() devolve Nenhum, com caso cobrado; nulo nunca solto na Aprumo\n- out parameter -> célula — ValorEstrangeiro.célula() é o lugar de saída; conteúdo() lê a versão nova depois da negociação\n- buffer -> memória — ValorEstrangeiro.memória(n) zerado; mutação estrangeira mora nele e a leitura devolve cópia nossa\n- struct layout / field offset -> planta estrangeira — deslocamento e tamanho declarados pela intérprete com procedência de cabeçalho/versão/plataforma; planta errada pode quebrar o processo e não vira Resultado\n- calling convention / ABI -> assinatura declarada — a ponte chama pela convenção da plataforma (libffi no nativo); assinatura mentida é fronteira insegura nomeada\n- callback -> fora nomeado — callback estrangeiro não entrou na fatia 17; contorção é cliente extern "C" sem callback\n- variadic function -> fora nomeado — variádica não entrou; declare a forma fixa que a negociação usa\n- exception (foreign) -> Resultado — estado/exceção estrangeira traduz para Resultado na intérprete; exceção C++ atravessando a fronteira está fora nomeado\n- wrapper / binding -> intérprete — módulo legível em Aprumo por cliente estrangeiro, com API em português; chamar mora dentro dele\n- enhance / sharpen / blur (image filter) -> efeito pronto — produto negociado: GraphicsMagick entrega realce/nitidez/desfoque/relevo/óleo/carvão; cena, cor, ordem e força são decisão da Aprumo\n- scene -> Cena — cena imutável como dado: fundo, formas e luzes; com_forma/com_luz devolvem cena nova\n- render / ray tracing -> Cena.renderizar — traçador de raios próprio: raio primário, sombra por raio e rebote de reflexo até dois saltos, amostras determinísticas\n- camera / field of view -> Câmera.de — posição, olhar_para, cima e campo_visão vertical em radianos preso a [0,05; 2,8]\n- geometry / solid -> Forma — sólido fechado por construtor; forma inválida nunca é acertada pelo raio\n- sphere -> Forma.esfera — centro, raio e superfície\n- ellipsoid -> Forma.elipsoide — centro, raios por eixo e superfície; copa e corpo nascem daqui\n- box -> Forma.caixa — caixa alinhada aos eixos: centro e meias-medidas\n- plane / ground plane -> Forma.plano — plano infinito por ponto e normal; chão da cena\n- cylinder -> Forma.cilindro — cilindro finito com tampas: base, eixo, raio e altura; tronco da árvore\n- triangle / mesh face -> Forma.triângulo — triângulo avulso; malha de triângulos é Forma.malha (fatia 19), malha importada de arquivo fora nomeado\n- texture (procedural) -> Textura — textura procedural fechada: lisa, xadrez, listras, ruído com semente, pontos; sem imagem externa\n- surface / shader -> Superfície — material + textura; albedo é cor da textura multiplicada pela cor_base do material\n- bump mapping / normal perturbation -> Material.relevo — gradiente do ruído perturba a normal antes de sombrear; casca de laranja e de árvore\n- point light -> Luz3.pontual — atenua com intensidade/(1+0,05·d²)\n- directional light (3D) -> Luz3.direcional — direção da superfície para a luz, sem atenuação\n- ambient light -> Luz3.ambiente — soma sem direção, além da base fixa de 5% do albedo\n- shadow ray / cast shadow -> sombra projetada — raio do ponto para cada luz; forma no caminho apaga difusa, especular e iridescência daquela luz\n- reflection bounce -> rebote de reflexo — raio refletido traçado de novo até dois saltos, peso de Fresnel, rugosidade e metalicidade\n- albedo / diffuse color -> albedo — cor da textura × cor_base do material, canal a canal\n- vector3 / point3 -> Vetor3 / Ponto3 — deslocamento e posição no espaço são tipos distintos; ponto menos ponto é vetor\n- mesh -> Forma.malha — vértices Lista<Ponto3> e triângulos Lista<Inteiro> de três em três, anti-horário visto de fora; índice inválido ou degenerado é ignorado\n- vertex / index buffer -> vértices / triângulos — dado explícito da malha: posição por vértice, face por índice; sem UV nesta fatia\n- smooth normal / vertex normal -> normal suave — calculada da própria malha na construção, média das faces ponderada pela área, interpolada no triângulo\n- winding order -> ordem anti-horária de fora — é a ordem dos índices que aponta a normal para fora; invertida sombreia como lado de dentro, sem correção silenciosa\n- group / object / prefab -> Forma.grupo — objeto reutilizável definido uma vez: várias formas e malhas como um valor só\n- instance / transform (position rotation scale) -> Forma.transformada — instância consistente do objeto: posição, rotação em radianos x depois y depois z, escala por eixo; escala zero ou não-finita nunca acerta\n- latent space / weights (generative model) -> saber latente nos pesos — o gerador sabe o detalhe de forma estatística nos pesos, não como código legível; traduzir é tornar explícito como dado na Aprumo\n- transmission / refraction (glass) -> Material.vidro / transmissão — o raio atravessa dobrando pela lei de Snell, índice 1,5, misturado pelo Fresnel\n- subsurface scattering (skin) -> Material.pele / subsuperfície — difusa abraça além do terminador e luz de trás vaza pela borda\n- anisotropy (hair, brushed metal) -> Material.cabelo / anisotropia — brilho estica ao longo da tangente, não ponto redondo\n- fabric / cloth material -> Material.tecido — fosco, relevo alto, subsuperfície leve\n- worn metal / roughness map look -> Material.metal_gasto — metal com rugosidade e relevo de desgaste\n- physical material / PBR material -> Material.físico — rugosidade, metalicidade, relevo, iridescência, transmissão, subsuperfície e anisotropia como dado\n- area light / soft shadow -> Luz3.área — janela com raio; sombra suave pela fração visível amostrada em seis pontos determinísticos\n- depth of field / aperture / focal distance -> Câmera.fotográfica — abertura e foco: amostras no disco da lente convergem no plano de foco\n- overlay / composite layer -> Imagem.sobrepor — camada com deslocamento e opacidade sobre o render\n- text rendering / bitmap font -> Imagem.texto — fonte 5x7 embutida como dado; acento cai para a letra base nesta versão\n- bounding sphere (acceleration) -> esfera envolvente — malha, grupo e transformada cortam o raio antes de testar cada triângulo\n- video / movie -> Vídeo — quadros + ritmo como dado, ritmo preso em 1-60\n- frame -> quadro — imagem de um instante; cena é função do tempo\n- frame rate / fps -> quadros_por_segundo — ritmo do vídeo como dado declarado\n- animation / animate -> animação por tempo — quadro calculado de t: posição, rotação, escala, luz e câmera\n- easing / ease in-out -> suavizar — parte.suavizar() é suavização cúbica presa em 0-1\n- GIF encoding -> Vídeo.para_gif — GIF89a nosso: paleta 3-3-2, pontilhamento determinístico, LZW próprio\n- dithering (Floyd-Steinberg) -> pontilhamento — erro de cor distribuído aos vizinhos, determinístico\n- loop (video) -> laço infinito — GIF repete sem fim pelo bloco NETSCAPE\n- motion blur -> borrão de movimento — fora nomeado: contorno é subquadros misturados\n- keyframe / timeline -> quadro-chave / linha do tempo — fora nomeado nesta fatia; tempo é número do programa\n'
# --- fim do contexto embutido ---

def gerar_contexto():
    """Fluência embutida: imprime o contexto que a ferramenta carrega
    consigo, sem precisar das fontes ao lado (seção 9.4)."""
    return CONTEXTO_EMBUTIDO

def api_publica(modulo):
    """Itens público do módulo (não importados), ordenados por nome."""
    itens = []
    for item in modulo.ast[2]:
        if item[0] == "funcao" and item[3]:
            _, _, _, _, nome, params, retorno, _ = item
            ps = ", ".join(f"{n}: {_tipo_ref(ref)}"
                           for n, ref, _, _ in params)
            itens.append({"nome": nome, "tipo": "função",
                          "assinatura": f"público função {nome}({ps}) "
                                        f"-> {_tipo_ref(retorno)}"})
        elif item[0] == "tipo" and item[3]:
            nome, corpo = item[4], item[5]
            if corpo[0] == "distinto":
                detalhe = "distinto " + _tipo_ref(corpo[1])
            elif corpo[0] == "registro":
                detalhe = "registro { " + ", ".join(
                    f"{n}: {_tipo_ref(ref)}" for n, ref in corpo[1]) + " }"
            else:
                partes = []
                for nome_v, conteudo in corpo[1]:
                    partes.append(nome_v + ("(" + ", ".join(
                        _tipo_ref(c) for c in conteudo) + ")"
                        if conteudo else ""))
                detalhe = "variantes { " + ", ".join(partes) + " }"
            itens.append({"nome": nome, "tipo": "tipo",
                          "assinatura": f"público tipo {nome} = {detalhe}"})
        elif item[0] == "constante" and item[3]:
            nome = item[4]
            guardada = modulo.constantes.get(nome)
            if guardada is not None and len(guardada) > 7:
                tipo = nome_tipo(guardada[7])
            elif item[5] is not None:
                tipo = _tipo_ref(item[5])
            else:
                tipo = "?"
            itens.append({"nome": nome, "tipo": "constante",
                          "assinatura": f"público seja {nome}: {tipo}"})
    return sorted(itens, key=lambda i: i["nome"].casefold())


# ---------------- carregamento e ferramenta ----------------
def carregar(caminho, pilha=()):
    caminho = os.path.abspath(caminho)
    if caminho in pilha:
        raise Diagnostico("APR203", "ciclo de importação: " +
                          " -> ".join(os.path.basename(p) for p in
                                      pilha + (caminho,)), 1, 1, "",
                          arquivo=caminho)
    modulo = Modulo(caminho)
    with open(caminho, "rb") as f: dados = f.read()
    try:
        modulo.fonte = dados.decode("utf-8")
    except UnicodeDecodeError:
        raise Diagnostico("APR001", "arquivo não é UTF-8 válido", 1, 1, "",
                          arquivo=caminho)
    modulo.ast = Analisador(lexar(modulo.fonte, caminho,
                                  modulo.comentarios),
                            caminho).arquivo_ast()
    modulo.avisos = avisos_de(modulo.ast, caminho, modulo.fonte)
    modulos = {caminho: modulo}
    def carregador(alvo, _de):
        outro, sub = carregar(alvo, pilha + (caminho,))
        modulos.update(sub)
        return outro
    Conferidor(modulo, carregador).conferir()
    return modulo, modulos

USO = """uso: aprumo <comando> [arquivo.apr] [--json]
comandos:
  verificar  confere tipos, capacidades, caso e nomes sem executar
  formatar   reescreve o arquivo na forma canônica
  testar     roda os blocos teste com capacidades falsas
  executar   executa principal com capacidades reais
             [arquivo.apr] [-- argumentos do programa]
  compilar   gera C e executável nativo (gcc -O2) [arquivo] [-o saída]
             [--perfil rapido|arvore] (padrão: arvore, projeto grande;
             rapido é o trem-bala de projeto pequeno e rápido)
  contexto   imprime o pacote de contexto para IA
  api        lista itens público com assinaturas
Sem arquivo, usa o principal declarado em aprumo.toml do diretório."""

def _arquivo_do_toml():
    if not os.path.exists("aprumo.toml"):
        return None
    with open("aprumo.toml", encoding="utf-8") as f:
        for linha in f:
            m = re.match(r'\s*principal\s*=\s*"([^"]+)"', linha)
            if m:
                return m.group(1)
    return None

def _imprime_diagnostico(d, json_saida, manifesto=None):
    if json_saida:
        print(json.dumps({"válido": False, "manifesto": manifesto or [],
                          "diagnósticos": [d.json()]},
                         ensure_ascii=False, indent=2))
    else:
        fonte = ""
        try:
            with open(d.arquivo, encoding="utf-8", errors="replace") as f: fonte = f.read()
        except OSError: pass
        print(d.humano(fonte), file=sys.stderr)

def _imprime_avisos(modulo):
    for aviso in modulo.avisos:
        print(aviso.humano(modulo.fonte), file=sys.stderr)

def diagnostico_execucao(e, caminho):
    if isinstance(e, ContaErro):
        return Diagnostico("APR601", f"conta fora de resultado(...) falhou: "
                           f"{e.detalhe}", 1, 1, "", arquivo=caminho)
    return Diagnostico("APR602", "pilha esgotada por recursão sem fim",
                       1, 1, "", arquivo=caminho)

def _compilar(modulo, caminho, saida, json_saida, perfil="arvore"):
    """Fatias 4 e 5: gera C do subconjunto computacional e compila
    com gcc -O2 -pthread -lm -lz -ffp-contract=off (libm para a
    conta de Flutuante da fatia 15A e zlib do sistema para o
    DEFLATE/PNG da 15C; sem contração fundida, para a conta
    direta bater bit a bit com o interpretador). Programa que não
    verifica nem chega aqui (carregar já
    conferiu, mesmo diagnóstico); fora do subconjunto é APR603
    nomeando o limite."""
    import subprocess
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import gerador_c
    try:
        codigo_c = gerador_c.gerar_c(modulo, perfil)
    except gerador_c.ForaDoSubconjunto as f:
        no = f.no or (None, 1, 1)
        d = Diagnostico("APR603", "fora do subconjunto do gerador "
                        f"nativo: {f.limite}", no[1], no[2], "",
                        arquivo=caminho)
        _imprime_diagnostico(d, json_saida)
        return 2
    except Diagnostico as d:
        _imprime_diagnostico(d, json_saida)
        return 2
    base = os.path.splitext(os.path.abspath(caminho))[0]
    executavel = os.path.abspath(saida) if saida else base
    caminho_c = executavel + ".c"
    with open(caminho_c, "w", encoding="utf-8") as f:
        f.write(codigo_c)
    r = subprocess.run(["gcc", "-O2", "-std=gnu11", "-pthread",
                        "-ffp-contract=off", "-Wall",
                        "-Wno-unused-function",
                        "-o", executavel, caminho_c, "-lm", "-lz", "-ldl", "-lffi"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"gcc recusou o C gerado ({caminho_c}):", file=sys.stderr)
        print(r.stderr, file=sys.stderr)
        return 1
    if json_saida:
        print(json.dumps({"compilado": True, "c": caminho_c,
                          "executável": executavel, "perfil": perfil,
                          "manifesto": modulo.manifesto},
                         ensure_ascii=False, indent=2))
    else:
        _imprime_avisos(modulo)
        print(f"compilado: {executavel} (C em {caminho_c})")
    return 0

def principal_cli(argv):
    programa_args = []
    if "--" in argv:
        i = argv.index("--")
        programa_args = argv[i + 1:]
        argv = argv[:i]
    args = [a for a in argv if a != "--json"]
    json_saida = "--json" in argv
    comandos = ("verificar", "formatar", "testar", "executar",
                "compilar", "contexto", "api")
    saida_compilar = None
    perfil_compilar = "arvore"
    if "--perfil" in args:
        i = args.index("--perfil")
        if args[0] != "compilar" or i + 1 >= len(args):
            print(USO, file=sys.stderr); return 2
        perfil_compilar = {"rapido": "rapido", "rápido": "rapido",
                           "arvore": "arvore",
                           "árvore": "arvore"}.get(args[i + 1])
        if perfil_compilar is None:
            print(USO, file=sys.stderr); return 2
        args = args[:i] + args[i + 2:]
    if "-o" in args:
        i = args.index("-o")
        if args[0] != "compilar" or i + 1 >= len(args):
            print(USO, file=sys.stderr); return 2
        saida_compilar = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args or args[0] not in comandos or len(args) > 2 or \
            (args[0] == "contexto" and len(args) != 1) or \
            (programa_args and args[0] != "executar"):
        print(USO, file=sys.stderr); return 2
    comando = args[0]
    if comando == "contexto":
        try:
            sys.stdout.write(gerar_contexto())
        except Diagnostico as d:
            _imprime_diagnostico(d, json_saida); return 2
        return 0
    caminho = args[1] if len(args) == 2 else _arquivo_do_toml()
    if caminho is None:
        print("sem arquivo e sem aprumo.toml com principal no "
              "diretório atual", file=sys.stderr)
        print(USO, file=sys.stderr); return 2
    if not os.path.exists(caminho):
        print(f"arquivo não encontrado: {caminho}", file=sys.stderr)
        return 2
    if comando == "formatar":
        with open(caminho, "rb") as f: dados = f.read()
        try:
            fonte = dados.decode("utf-8")
        except UnicodeDecodeError:
            _imprime_diagnostico(Diagnostico(
                "APR001", "arquivo não é UTF-8 válido", 1, 1, "",
                arquivo=caminho), json_saida)
            return 2
        try:
            formatado, ast = formatar_fonte(fonte, caminho)
        except Diagnostico as d:
            _imprime_diagnostico(d, json_saida); return 2
        avisos = avisos_de(ast, caminho, fonte)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(formatado)
        if json_saida:
            print(json.dumps({"formatado": True, "arquivo": caminho,
                              "diagnósticos": [a.json() for a in avisos]},
                             ensure_ascii=False, indent=2))
        else:
            for aviso in avisos:
                print(aviso.humano(fonte), file=sys.stderr)
            print(f"formatado: {caminho}")
        return 0
    try:
        modulo, modulos = carregar(caminho)
    except Diagnostico as d:
        _imprime_diagnostico(d, json_saida)
        return 2
    if comando == "verificar":
        if json_saida:
            print(json.dumps({"válido": True,
                              "manifesto": modulo.manifesto,
                              "diagnósticos":
                                  [a.json() for a in modulo.avisos]},
                             ensure_ascii=False, indent=2))
        else:
            _imprime_avisos(modulo)
            print(f"válido: {caminho} "
                  f"(manifesto: {json.dumps(modulo.manifesto, ensure_ascii=False)})")
        return 0
    if comando == "api":
        itens = api_publica(modulo)
        if json_saida:
            print(json.dumps({"módulo": modulo.nome, "itens": itens},
                             ensure_ascii=False, indent=2))
        else:
            for item in itens:
                print(item["assinatura"])
        return 0
    if comando == "compilar":
        return _compilar(modulo, caminho, saida_compilar, json_saida,
                         perfil_compilar)
    interpretador = Interpretador(modulos,
                                  os.path.dirname(os.path.abspath(caminho)))
    sys.setrecursionlimit(10000)
    if comando == "testar":
        passaram = falharam = 0
        for item in modulo.testes:
            titulo = item[3]
            try:
                interpretador.bloco(item[4], {}, modulo)
                passaram += 1; print(f"passou: {titulo}")
            except FalhaTeste as f:
                falharam += 1
                linhas = modulo.fonte.split("\n")
                expressao = linhas[f.linha-1].strip() \
                    if f.linha <= len(linhas) else ""
                print(f"falhou: {titulo} ({caminho}, linha {f.linha}: "
                      f"{expressao})")
            except (ContaErro, RecursionError) as e:
                falharam += 1
                print(f"falhou: {titulo} "
                      f"({diagnostico_execucao(e, caminho).mensagem})")
        print(f"{passaram} passaram, {falharam} falharam")
        return 0 if falharam == 0 else 1
    # executar
    for argumento in programa_args:
        try:
            argumento.encode("utf-8")
        except UnicodeEncodeError:
            print("erro APR007\n  argumento não é UTF-8 válido: "
                  "o hospedeiro recusa antes de entrar no programa",
                  file=sys.stderr)
            return 2
    if "principal" not in modulo.funcoes:
        d = Diagnostico("APR404", "módulo executável sem função principal",
                        1, 1, "principal", arquivo=caminho)
        print(d.humano(modulo.fonte), file=sys.stderr); return 2
    item = modulo.funcoes["principal"]
    capacidades = []
    for nome, ref, _, _ in item[5]:
        dados = tuple(programa_args) if ref[1] == "Argumentos" else None
        capacidades.append(Capacidade(ref[1], dados))
    try:
        resultado = interpretador.chama(
            interpretador.funcao_do_modulo(modulo, "principal"),
            capacidades, modulo)
    except (ContaErro, RecursionError) as e:
        d = diagnostico_execucao(e, caminho)
        print(d.humano(modulo.fonte), file=sys.stderr); return 1
    if isinstance(resultado, tuple) and resultado and \
       resultado[0] == "variante" and resultado[2] == "Erro":
        print(f"erro: {mostra(resultado[3][0])}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(principal_cli(sys.argv[1:]))
