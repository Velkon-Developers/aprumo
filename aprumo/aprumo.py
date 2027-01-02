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
 "Vídeo",
 # fatia 22 (seção 7.15): fonte tipográfica verdadeira (TTF)
 "Fonte",
 # fatia web (seção 7.16): página como dado multimodal
 "Página","Elemento","Estilo","Interação",
 # fatia dados (seção 7.17): consulta tipada como dado
 "Consulta",
 # fatia serviço (seção 7.18): API como dado, soquete é capacidade
 "PedidoDoServiço","RespostaDoServiço","RotaDoServiço","ServiçoDeRede",
 # fatia jogo (seção 7.19): jogo como dado sobre página/canvas
 "Jogo",
 # fatia vídeo-rápido (7.13): fundo congelado + diferença
 "MontadorDeVídeo",
 # fatia corvo pet (7.21): pet de tela, cérebro pulsado e corpo
 "Pet","Cérebro","Corpo","Plataforma",
 # projeto 2 (7.22): banco versionado, domínio fora do núcleo
 "BancoVersionado","RespostaDoBanco",
 # projeto 3 (7.23): sandbox de agente, domínio fora do núcleo
 "CaixaDeAreia",
 # projeto 4 (7.25): som procedural, domínio fora do núcleo
 "Som"}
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
 "Aleatório","Ambiente","Diário","Argumentos","Estrangeiras",
 "Servidor"}
ERROS_NUCLEO = {
 "ErroDeTexto": {"NãoÉUtf8": [], "ForaDoIntervalo": ["Inteiro"]},
 "ErroDeConta": {"Estouro": [], "DivisãoPorZero": [], "NãoÉInteiro": [],
                 "IntervaloVazio": [], "NãoÉDecimal": []},
 "ErroDeAnálise": {"FormatoInválido": ["Texto"], "ForaDoIntervalo": ["Texto"]},
 "ErroDeArquivo": {n: ["Texto"] for n in
   ["NãoEncontrado","SemPermissão","ForaDoAlcance","NãoÉTexto","FalhaDoSistema"]},
 "ErroDeRede": {"EndereçoInválido": ["Texto"], "ForaDoAlcance": ["Texto"],
   "SemResposta": ["Texto"], "RespostaDoServiço": ["Inteiro","Texto"]},
 "ErroDeArgumento": {"ForaDoVocabulário": ["Texto","Texto"],
                     "Ambíguo": ["Texto","Texto"]},
 # fatia 15C: descomprimir dado inválido é erro nomeado, não texto
 "ErroDeCompressão": {"DadosInválidos": []},
 # fatia 22 (7.15): TTF inválido ou fora do corte é erro nomeado
 # com detalhe fixo em português, idêntico nos dois motores
 "ErroDeFonte": {n: ["Texto"] for n in
   ["DadosInválidos", "FormatoNãoAceito", "TabelaAusente",
    "TabelaInválida"]},
 # fatia 17: erro estrangeiro traduzido, nunca exceção atravessando
 "ErroEstrangeiro": {n: ["Texto"] for n in
   ["BibliotecaNãoEncontrada","SímboloNãoEncontrado",
    "AssinaturaInválida","ArgumentoInválido","BilheteVencido",
    "ForaDoAlcance","FalhaEstrangeira"]},
 # fatia dados (7.17): intercâmbio tipado e consulta tipada;
 # detalhe é caminho do campo + esperado/encontrado, em português
 "ErroDeDado": {n: ["Texto"] for n in
   ["FormatoInválido","CampoAusente","CampoDesconhecido",
    "TipoDiferente","ForaDoIntervalo","Duplicado",
    "NãoRepresentável"]},
 "ErroDeConsulta": {n: ["Texto"] for n in
   ["FormatoInválido","CampoDesconhecido","SeleçãoAusente",
    "SeleçãoIndevida","ArgumentoDesconhecido","ArgumentoInválido",
    "ConstrutorDesconhecido"]},
 # fatia serviço (7.18): porta é recurso do hospedeiro
 "ErroDeServidor": {"PortaEmUso": ["Inteiro"],
                    "PortaInválida": ["Inteiro"],
                    "FalhaDoSistema": ["Texto"]},
 # projeto 2 (7.22): versão desconhecida é valor, não queda
 "ErroDeBanco": {"VersãoDesconhecida": ["Inteiro"],
                 "ChaveAusente": ["Texto"]},
 # projeto 3 (7.23): política de sandbox recusada é valor
 "ErroDeAgente": {n: ["Texto"] for n in
    ["CapacidadeDesconhecida","CapacidadeProibida",
     "LimiteInválido"]},
 # projeto 4 (7.25): parâmetro de som recusado é valor
 "ErroDeSom": {n: ["Texto"] for n in
    ["ParâmetroInválido","TaxaDiferente","NotaDesconhecida",
     "FormaDesconhecida"]},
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
 "Servidor": ["servir","servir_uma"],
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
            # cadeia pode continuar na linha seguinte com o ponto
            # no início (declaração de estilo encadeada legível)
            if self.atual().tipo == "NL":
                j = self.i
                while j < len(self.toks) and self.toks[j].tipo == "NL":
                    j += 1
                if j < len(self.toks) and _eh(self.toks[j], "."):
                    self.i = j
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
        self.tipos_de_metodo = {}  # id(nó método) -> tipo do receptor,
        # anotado pelo conferidor para dado tipado/consulta (7.17):
        # quem manda na codificação é o tipo declarado, nunca o
        # valor solto (Duração e Inteiro são o mesmo inteiro dentro)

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

    # ---- dado tipado e consulta (fatia dados, seção 7.17) ----
    def corpo_do_tipo(self, nome, vistos=None):
        if nome in self.m.tipos:
            return self.m.tipos[nome][0]
        vistos = vistos if vistos is not None else set()
        for outro in self.m.importados.values():
            if id(outro) in vistos: continue
            vistos.add(id(outro))
            if nome in outro.tipos:
                return outro.tipos[nome][0]
            for neto in outro.importados.values():
                if id(neto) in vistos: continue
                vistos.add(id(neto))
                if nome in neto.tipos:
                    return neto.tipos[nome][0]
        return None
    def sem_representacao(self, tipo, vistos=None):
        """Nome do primeiro tipo sem representação de intercâmbio
        (7.17), ou None se o tipo inteiro codifica/decodifica.
        Recusa é nomeada no conferir, nunca contorno em execução."""
        tipo = resolve(tipo, self.subst)
        vistos = vistos if vistos is not None else set()
        simples = ("Texto","Inteiro","Decimal","Flutuante","Lógico",
                   "Octetos","Data","Duração","Unidade","Cor","Ponto",
                   "Vetor","Ponto3","Vetor3","Intervalo")
        if tipo[0] in simples or tipo[0] == "var":
            return None
        if tipo[0] == "Opcional":
            interno = resolve(tipo[1], self.subst)
            if interno[0] == "Opcional":
                return "Opcional<Opcional<...>> (ausência aninhada " \
                       "não tem forma distinta de ausência)"
            return self.sem_representacao(tipo[1], vistos)
        if tipo[0] in ("Lista","Grade"):
            return self.sem_representacao(tipo[1], vistos)
        if tipo[0] == "Resultado":
            return (self.sem_representacao(tipo[1], vistos) or
                    self.sem_representacao(tipo[2], vistos))
        if tipo[0] == "Mapa":
            chave = resolve(tipo[1], self.subst)
            if chave[0] == "usuario":
                corpo = self.corpo_do_tipo(chave[1])
                if corpo is None or corpo[0] != "distinto":
                    return nome_tipo(chave, self.subst)
                falta = self.sem_representacao(
                    self.tipo_de_ref(corpo[1]), vistos)
                if falta: return falta
            elif chave not in (T("Texto"), T("Inteiro")):
                return nome_tipo(chave, self.subst)
            return self.sem_representacao(tipo[2], vistos)
        if tipo[0] == "Conjunto":
            elem = resolve(tipo[1], self.subst)
            if elem[0] == "usuario":
                corpo = self.corpo_do_tipo(elem[1])
                if corpo is not None and corpo[0] == "distinto":
                    return self.sem_representacao(
                        self.tipo_de_ref(corpo[1]), vistos)
                return nome_tipo(elem, self.subst) + \
                    " em Conjunto (elemento de conjunto de " \
                    "intercâmbio é escalar ou distinto)"
            if elem[0] not in simples:
                return nome_tipo(elem, self.subst) + " em Conjunto"
            return None
        if tipo[0] == "usuario":
            if tipo[1] in vistos: return None
            corpo = self.corpo_do_tipo(tipo[1])
            if corpo is None:
                return tipo[1]
            vistos = vistos | {tipo[1]}
            if corpo[0] == "distinto":
                return self.sem_representacao(
                    self.tipo_de_ref(corpo[1]), vistos)
            if corpo[0] == "registro":
                for _campo, ref in corpo[1]:
                    falta = self.sem_representacao(
                        self.tipo_de_ref(ref), vistos)
                    if falta: return falta
                return None
            if corpo[0] == "variantes":
                for _construtor, refs in corpo[1]:
                    for ref in refs:
                        falta = self.sem_representacao(
                            self.tipo_de_ref(ref), vistos)
                        if falta: return falta
                return None
            return tipo[1]
        return nome_tipo(tipo, self.subst)
    def metodo_dado(self, no, tipo_base, nome, args, escopos, ctx,
                    esperado):
        texto = T("Texto")
        if nome in ("para_json","para_xml","para_yaml"):
            falta = self.sem_representacao(tipo_base)
            if falta:
                self.diag("APR308",
                    f"'{nome}' não representa {falta}: dado de "
                    "intercâmbio só codifica tipo com representação "
                    "declarada (seção 7.17); declare o campo como "
                    "registro/variante/escalar ou nomeie a falta",
                    no, nome)
            self.m.tipos_de_metodo[id(no)] = tipo_base
            return self.chama_tipo(no, ("funcao", (),
                T("Resultado", texto, ("usuario","ErroDeDado"))),
                args, escopos, ctx, esperado)
        if nome in ("consultar","consultar_texto",
                    "consultar_com_variáveis"):
            raiz = resolve(tipo_base, self.subst)
            alvo = raiz[1] if raiz[0] == "Lista" else raiz
            alvo = resolve(alvo, self.subst)
            if alvo[0] != "usuario":
                self.diag("APR308",
                    f"'{nome}' é sobre registro/variante (ou lista "
                    f"deles), não sobre {nome_tipo(raiz, self.subst)}: "
                    "consulta se confere contra o tipo declarado",
                    no, nome)
            self.m.tipos_de_metodo[id(no)] = tipo_base
            if nome == "consultar":
                parametros = [T("Lista", T("Consulta"))]
            elif nome == "consultar_com_variáveis":
                parametros = [T("Lista", T("Consulta")),
                              T("Mapa", texto, T("Inteiro"))]
            else:
                parametros = [texto]
            return self.chama_tipo(no, ("funcao", tuple(parametros),
                T("Resultado", texto, ("usuario","ErroDeConsulta"))),
                args, escopos, ctx, esperado)
        return None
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
        if nome in ("para_json","para_xml","para_yaml",
                    "consultar","consultar_texto",
                    "consultar_com_variáveis"):
            return self.metodo_dado(no, tipo_base, nome, args,
                                    escopos, ctx, esperado)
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
        if nome in ("falsa", "falso", "falsos", "falsas"):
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
                          "Estrangeiras": [T("Lista", T("Texto"))],
                          "Servidor": []}[tipo_nome]
                return self.chama_tipo(no, ("funcao", tuple(params),
                    ("capacidade", tipo_nome)), args, escopos, ctx, esperado)
        # dado tipado (7.17): Tipo.de_json/de_xml/de_yaml(texto)
        # devolve o próprio tipo ou ErroDeDado — nunca mapa solto.
        # Raiz é tipo nomeado (registro/variante/distinto) ou
        # escalar do núcleo; Lista/Mapa raiz decodifica como campo
        # de registro, porque genérico do usuário não existe (13).
        if nome in ("de_json","de_xml","de_yaml"):
            escalares = ("Texto","Inteiro","Decimal","Flutuante",
                         "Lógico","Octetos","Data","Duração",
                         "Unidade","Cor","Ponto","Vetor","Ponto3",
                         "Vetor3","Intervalo")
            if tipo_nome in self.m.tipos or \
               self.corpo_do_tipo(tipo_nome) is not None:
                alvo = ("usuario", tipo_nome)
            elif tipo_nome in escalares:
                alvo = T(tipo_nome)
            else:
                self.diag("APR308",
                    f"'{tipo_nome}.{nome}' não decodifica: raiz de "
                    "dado tipado é registro/variante/distinto ou "
                    "escalar do núcleo (seção 7.17)", no, nome)
            falta = self.sem_representacao(alvo)
            if falta:
                self.diag("APR308",
                    f"'{tipo_nome}.{nome}' não representa {falta} "
                    "(seção 7.17)", no, nome)
            return self.chama_tipo(no, ("funcao", (T("Texto"),),
                T("Resultado", alvo, ("usuario","ErroDeDado"))),
                args, escopos, ctx, esperado)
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

# Declarações de estilo tipadas em português (fila web item 1):
# método em português -> propriedade da folha gerada. O mapa cru
# com chave da folha é saída de emergência nomeada (Estilo.legado),
# nunca o caminho normal numa língua toda em português.
DECLARACOES_DE_ESTILO = {
 "alinhamento_do_texto": "text-align",
 "alinhamento_vertical": "vertical-align",
 "alinhar_a_si": "align-self",
 "alinhar_itens": "align-items",
 "altura": "height",
 "altura_da_linha": "line-height",
 "altura_máxima": "max-height",
 "altura_mínima": "min-height",
 "animação": "animation",
 "aspecto": "aspect-ratio",
 "base_flexível": "flex-basis",
 "borda": "border",
 "borda_direita": "border-right",
 "borda_esquerda": "border-left",
 "borda_inferior": "border-bottom",
 "borda_superior": "border-top",
 "camada": "z-index",
 "colunas_da_grade": "grid-template-columns",
 "contorno": "outline",
 "conteúdo": "content",
 "cor": "color",
 "cor_da_borda": "border-color",
 "cor_de_fundo": "background-color",
 "crescimento_flexível": "flex-grow",
 "cursor": "cursor",
 "decoração_do_texto": "text-decoration",
 "direção_flexível": "flex-direction",
 "direita": "right",
 "encolhimento_flexível": "flex-shrink",
 "espaçamento": "gap",
 "espaçamento_das_letras": "letter-spacing",
 "espaço_em_branco": "white-space",
 "esquerda": "left",
 "estilo_da_borda": "border-style",
 "estilo_da_fonte": "font-style",
 "estilo_da_lista": "list-style",
 "eventos_do_ponteiro": "pointer-events",
 "exibição": "display",
 "família_da_fonte": "font-family",
 "filtro_de_fundo": "backdrop-filter",
 "flexível": "flex",
 "fundo": "background",
 "imagem_de_fundo": "background-image",
 "inferior": "bottom",
 "justificar_a_si": "justify-self",
 "justificar_conteúdo": "justify-content",
 "largura": "width",
 "largura_da_borda": "border-width",
 "largura_máxima": "max-width",
 "largura_mínima": "min-width",
 "linhas_da_grade": "grid-template-rows",
 "margem": "margin",
 "margem_direita": "margin-right",
 "margem_esquerda": "margin-left",
 "margem_inferior": "margin-bottom",
 "margem_superior": "margin-top",
 "margem_vertical": "margin-block",
 "números_da_fonte": "font-variant-numeric",
 "opacidade": "opacity",
 "ordem": "order",
 "peso_da_fonte": "font-weight",
 "posicionar_itens": "place-items",
 "posição": "position",
 "posição_do_fundo": "background-position",
 "posição_do_objeto": "object-position",
 "ajuste_do_objeto": "object-fit",
 "preenchimento": "padding",
 "preenchimento_direito": "padding-right",
 "preenchimento_esquerdo": "padding-left",
 "preenchimento_inferior": "padding-bottom",
 "preenchimento_superior": "padding-top",
 "proporção": "aspect-ratio",
 "quebra_de_palavra": "word-break",
 "quebra_flexível": "flex-wrap",
 "raio_da_borda": "border-radius",
 "repetição_do_fundo": "background-repeat",
 "seleção_do_usuário": "user-select",
 "sombra_da_caixa": "box-shadow",
 "sombra_do_texto": "text-shadow",
 "tamanho_da_fonte": "font-size",
 "tamanho_do_fundo": "background-size",
 "topo": "top",
 "transbordo": "overflow",
 "transbordo_do_texto": "text-overflow",
 "transbordo_horizontal": "overflow-x",
 "transbordo_vertical": "overflow-y",
 "transformação": "transform",
 "transformação_do_texto": "text-transform",
 "transição": "transition",
 "visibilidade": "visibility",
}
# Valor enumerado em português -> valor da folha, por propriedade.
# Valor que não é palavra conhecida (medida, cor, var(--x),
# gradiente) passa como dado, conferido pela forma segura.
VALORES_DE_ESTILO = {
 "display": {"bloco": "block", "flexível": "flex", "grade": "grid",
             "bloco_em_linha": "inline-block", "em_linha": "inline",
             "nenhum": "none", "nenhuma": "none"},
 "position": {"absoluta": "absolute", "fixa": "fixed",
              "relativa": "relative", "estática": "static",
              "pegajosa": "sticky"},
 "flex-direction": {"coluna": "column", "linha": "row",
                    "coluna_inversa": "column-reverse",
                    "linha_inversa": "row-reverse"},
 "flex-wrap": {"sem_quebra": "nowrap", "quebra": "wrap",
               "quebra_inversa": "wrap-reverse"},
 "align-items": {"centro": "center", "início": "flex-start",
                 "fim": "flex-end", "linha_base": "baseline",
                 "esticar": "stretch"},
 "align-self": {"centro": "center", "início": "flex-start",
                "fim": "flex-end", "linha_base": "baseline",
                "esticar": "stretch", "automático": "auto"},
 "justify-content": {"centro": "center", "início": "flex-start",
                     "fim": "flex-end", "espaço_entre": "space-between",
                     "espaço_ao_redor": "space-around",
                     "espaço_uniforme": "space-evenly"},
 "justify-self": {"centro": "center", "início": "start", "fim": "end",
                  "esticar": "stretch"},
 "place-items": {"centro": "center", "início": "start", "fim": "end",
                 "esticar": "stretch"},
 "text-align": {"centro": "center", "esquerda": "left",
                "direita": "right", "justificado": "justify",
                "início": "start", "fim": "end"},
 "vertical-align": {"centro": "middle", "topo": "top",
                    "inferior": "bottom", "linha_base": "baseline"},
 "overflow": {"oculto": "hidden", "visível": "visible",
              "rolagem": "scroll", "automático": "auto"},
 "overflow-x": {"oculto": "hidden", "visível": "visible",
                "rolagem": "scroll", "automático": "auto"},
 "overflow-y": {"oculto": "hidden", "visível": "visible",
                "rolagem": "scroll", "automático": "auto"},
 "object-fit": {"cobrir": "cover", "conter": "contain",
                "preencher": "fill", "nenhum": "none",
                "reduzir": "scale-down"},
 "text-decoration": {"nenhuma": "none", "nenhum": "none",
                     "sublinhado": "underline", "riscado": "line-through"},
 "text-transform": {"maiúsculas": "uppercase", "minúsculas": "lowercase",
                    "capitalizar": "capitalize", "nenhum": "none",
                    "nenhuma": "none"},
 "white-space": {"sem_quebra": "nowrap", "normal": "normal",
                 "pré_formatado": "pre-wrap"},
 "font-variant-numeric": {"números_tabulares": "tabular-nums"},
 "font-style": {"normal": "normal", "itálico": "italic",
                "oblíquo": "oblique"},
 "visibility": {"visível": "visible", "oculta": "hidden",
                "oculto": "hidden"},
 "pointer-events": {"nenhum": "none", "nenhuma": "none",
                    "automático": "auto"},
 "user-select": {"nenhuma": "none", "nenhum": "none", "texto": "text",
                 "tudo": "all", "automática": "auto"},
 "flex": {"nenhum": "none", "nenhuma": "none"},
 "background-repeat": {"sem_repetição": "no-repeat",
                       "repetir": "repeat", "repetir_x": "repeat-x",
                       "repetir_y": "repeat-y"},
 "background-size": {"cobrir": "cover", "conter": "contain",
                     "automático": "auto"},
 "cursor": {"ponteiro": "pointer", "padrão": "default",
            "texto": "text", "espera": "wait", "proibido": "not-allowed"},
}
# Palavra dentro de valor composto (borda, sombra, gradiente...).
PALAVRAS_DE_VALOR = {
 "automático": "auto", "automática": "auto", "centro": "center",
 "sólida": "solid", "tracejada": "dashed", "pontilhada": "dotted",
 "dupla": "double", "nenhuma": "none", "transparente": "transparent",
 "interna": "inset", "gradiente_linear": "linear-gradient",
 "gradiente_radial": "radial-gradient", "repetir": "repeat",
 "borrão": "blur", "calcular": "calc", "ambiente": "env",
 "limitar": "clamp",
 "área_segura_inferior": "safe-area-inset-bottom",
 "área_segura_superior": "safe-area-inset-top",
 "serifada": "serif", "sem_serifa": "sans-serif",
 "monoespaçada": "monospace",
}
def _valor_de_estilo(propriedade, valor):
    texto = str(valor).strip()
    if propriedade == "content":
        # conteúdo de antes/depois: texto do programa vira
        # cadeia da folha; nenhum/nenhuma é ausência nomeada
        if texto in ("nenhum", "nenhuma"):
            return "none"
        if len(texto) >= 2 and texto[0] == texto[-1] == '"':
            return texto
        return '"' + texto.replace("\\", "\\\\").replace(
            '"', '\\"') + '"'
    enumerado = VALORES_DE_ESTILO.get(propriedade, {})
    if texto in enumerado:
        return enumerado[texto]
    texto = re.sub(r"(\d)graus(?![\wÀ-ÿ-])", r"\1deg", texto)
    for palavra, gerada in PALAVRAS_DE_VALOR.items():
        texto = re.sub(r"(?<![\wÀ-ÿ-])" + re.escape(palavra) +
                       r"(?![\wÀ-ÿ-])", gerada, texto)
    return texto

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
     # fatia vídeo-rápido (7.13)
     "MontadorDeVídeo": ["acrescentar","acrescentar_quadro",
                "quantidade_quadros","largura","altura",
                "congelar"],
     # fatia 22 (7.15): fonte TTF como dado
     "Fonte": ["largura","ascendente","descendente","altura_linha",
               "quantidade_glifos","unidades_por_em","selo"],
     # fatia web (7.16)
     "Página": ["com_estilo","com_estilo_dentro_de","com_interação",
                "com_tema","avisos_de_classes","para_html",
                "para_css","para_javascript","título",
                "quantidade_elementos"],
     "Elemento": ["com_classe","classes","com_estilo","com_identificador","para_html",
                  "quantidade_elementos"],
     "Estilo": sorted(DECLARACOES_DE_ESTILO) + [
                "pairando","com_foco","antes","depois","dentro",
                "com_declaracao_legada","para_css"],
     "Interação": ["para_javascript"],
     # fatia serviço (7.18)
     "PedidoDoServiço": ["método","caminho","corpo","consulta","parâmetro",
                "cabeçalho","com_consulta","com_cabeçalho"],
     "RespostaDoServiço": ["estado","corpo","tipo_de_conteúdo",
                  "com_cabeçalho"],
     "RotaDoServiço": ["método","caminho"],
     "ServiçoDeRede": ["atender","quantidade_rotas","banco_atual"],
     # projeto 2 (7.22): banco versionado como dado imutável
     "BancoVersionado": ["gravar","apagar","obter","instantâneo",
              "versões","quantidade_versões","última","pai",
              "mensagem","histórico"],
     "RespostaDoBanco": ["banco","resposta"],
     # projeto 3 (7.23): caixa de areia como dado de política
     "CaixaDeAreia": ["permitir","permitidas","permite",
              "com_tempo_máximo","tempo_máximo",
              "com_saída_máxima","saída_máxima"],
     # projeto 4 (7.25): som como dado imutável
     "Som": ["taxa","duração","quantidade_amostras","pico",
             "energia","amostras","com_ganho","normalizar",
             "misturar","acrescentar","com_envelope",
             "com_filtro_passa_baixas","com_filtro_passa_altas",
             "com_eco","com_reverberação","para_wav","para_svg"],
     # fatia jogo (7.19)
     "Jogo": ["com_cores","com_velocidade","título","largura",
              "altura","alvos","segundos","gênero","mapa",
              "técnicas"],
     # fatia corvo pet (7.21)
     "Pet": ["com_temperamento","com_neurônios","com_semente",
             "com_frases","nome","tamanho","temperamento",
             "neurônios","frases","cérebro","corpo","para_c",
             "para_android"],
     "Cérebro": ["estimular","aprender","emoção","energia",
                 "disparos","neurônios","para_texto"],
     "Corpo": ["com_velocidade","passo","girar","x","y","vx",
               "vy","ângulo","pousado"],
     "Plataforma": ["x","y","largura"],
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
                "sobrepor","texto",
                # fatia 21: tipografia vetorial e movimento
                "texto_vetorial","gradiente_vertical",
                "gradiente_retângulo","retângulo_arredondado",
                "cartão","transicionar",
                # fatia 22 (7.15): texto com fonte TTF verdadeira
                "texto_fonte"],
     "MontadorDeImagem": ["largura","altura","preencher","ponto",
                "linha","retângulo","retângulo_contorno","círculo",
                "círculo_contorno","elipse","triângulo","polígono",
                "camada","congelar","texto_vetorial",
                "gradiente_vertical","gradiente_retângulo",
                "retângulo_arredondado","cartão","transicionar",
                "texto_fonte"],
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
                   "é_não_número","suavizar","suavizar_entrada",
                   "suavizar_saída","suavizar_entrada_saída"],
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
    if tipo[0] == "Consulta":
        return ["para_texto","nome"]
    metodos = list(base.get(tipo[0], []))
    if tipo[0] != "capacidade":
        metodos += ["para_json","para_xml","para_yaml"]
    if tipo[0] in ("usuario","Lista"):
        metodos += ["consultar","consultar_texto",
                    "consultar_com_variáveis"]
    return metodos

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
         "servir": ([inteiro, T("ServiçoDeRede")],
                    T("Resultado", T("Unidade"),
                      ("usuario", "ErroDeServidor"))),
         "servir_uma": ([inteiro, T("ServiçoDeRede")],
                        T("Resultado", T("Unidade"),
                          ("usuario", "ErroDeServidor"))),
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
    if tipo[0] in ("PedidoDoServiço","RespostaDoServiço","RotaDoServiço","ServiçoDeRede"):
        opcional_texto = T("Opcional", texto)
        tabelas_servico = {
         "PedidoDoServiço": {"método": ([], texto), "caminho": ([], texto),
                    "corpo": ([], texto),
                    "consulta": ([texto], opcional_texto),
                    "parâmetro": ([texto], opcional_texto),
                    "cabeçalho": ([texto], opcional_texto),
                    "com_consulta": (
                        [T("Mapa", texto, texto)], T("PedidoDoServiço")),
                    "com_cabeçalho": ([texto, texto],
                                      T("PedidoDoServiço"))},
         "RespostaDoServiço": {"estado": ([], inteiro),
                      "corpo": ([], texto),
                      "tipo_de_conteúdo": ([], texto),
                      "com_cabeçalho": ([texto, texto],
                                        T("RespostaDoServiço"))},
         "RotaDoServiço": {"método": ([], texto), "caminho": ([], texto)},
         "ServiçoDeRede": {"atender": ([T("PedidoDoServiço")], T("RespostaDoServiço")),
                     "quantidade_rotas": ([], inteiro),
                     "banco_atual": ([], T("Opcional", T("BancoVersionado")))},
        }
        return tabelas_servico[tipo[0]].get(nome)
    if tipo == T("BancoVersionado"):
        erro_banco = ("usuario", "ErroDeBanco")
        banco = T("BancoVersionado")
        return {"gravar": ([inteiro, texto, texto, texto],
                    T("Resultado", banco, erro_banco)),
                "apagar": ([inteiro, texto, texto],
                    T("Resultado", banco, erro_banco)),
                "obter": ([inteiro, texto],
                    T("Resultado", T("Opcional", texto), erro_banco)),
                "instantâneo": ([inteiro],
                    T("Resultado", T("Mapa", texto, texto), erro_banco)),
                "versões": ([], T("Lista", inteiro)),
                "quantidade_versões": ([], inteiro),
                "última": ([], inteiro),
                "pai": ([inteiro],
                    T("Resultado", T("Opcional", inteiro), erro_banco)),
                "mensagem": ([inteiro],
                    T("Resultado", texto, erro_banco)),
                "histórico": ([inteiro],
                    T("Resultado", T("Lista", inteiro), erro_banco)),
                }.get(nome)
    if tipo == T("RespostaDoBanco"):
        return {"banco": ([], T("BancoVersionado")),
                "resposta": ([], T("RespostaDoServiço"))}.get(nome)
    if tipo == T("CaixaDeAreia"):
        erro_agente = ("usuario", "ErroDeAgente")
        caixa = T("CaixaDeAreia")
        return {"permitir": ([texto],
                    T("Resultado", caixa, erro_agente)),
                "permitidas": ([], T("Lista", texto)),
                "permite": ([texto], logico),
                "com_tempo_máximo": ([inteiro],
                    T("Resultado", caixa, erro_agente)),
                "tempo_máximo": ([], inteiro),
                "com_saída_máxima": ([inteiro],
                    T("Resultado", caixa, erro_agente)),
                "saída_máxima": ([], inteiro)}.get(nome)
    if tipo == T("Som"):
        flutuante = T("Flutuante")
        erro_som = ("usuario", "ErroDeSom")
        som = T("Som")
        resultado_som = T("Resultado", som, erro_som)
        return {"taxa": ([], inteiro),
                "duração": ([], flutuante),
                "quantidade_amostras": ([], inteiro),
                "pico": ([], flutuante),
                "energia": ([], flutuante),
                "amostras": ([], T("Lista", flutuante)),
                "com_ganho": ([flutuante], resultado_som),
                "normalizar": ([], som),
                "misturar": ([som], resultado_som),
                "acrescentar": ([som], resultado_som),
                "com_envelope": ([flutuante, flutuante,
                                  flutuante, flutuante],
                                 resultado_som),
                "com_filtro_passa_baixas": ([flutuante],
                                            resultado_som),
                "com_filtro_passa_altas": ([flutuante],
                                           resultado_som),
                "com_eco": ([flutuante, flutuante],
                            resultado_som),
                "com_reverberação": ([flutuante], resultado_som),
                "para_wav": ([], T("Octetos")),
                "para_svg": ([inteiro, inteiro], texto)}.get(nome)
    if tipo == T("Jogo"):
        cor = T("Cor")
        return {"com_cores": ([cor, cor, cor], T("Jogo")),
                "com_velocidade": ([inteiro], T("Jogo")),
                "título": ([], texto), "largura": ([], inteiro),
                "altura": ([], inteiro), "alvos": ([], inteiro),
                "segundos": ([], inteiro),
                "gênero": ([], texto),
                "mapa": ([], T("Lista", texto)),
                "técnicas": ([], T("Lista", texto))}.get(nome)
    if tipo == T("Pet"):
        return {"com_temperamento": ([inteiro], T("Pet")),
                "com_neurônios": ([inteiro], T("Pet")),
                "com_semente": ([inteiro], T("Pet")),
                "com_frases": ([T("Lista", texto)], T("Pet")),
                "nome": ([], texto), "tamanho": ([], inteiro),
                "temperamento": ([], inteiro),
                "neurônios": ([], inteiro),
                "frases": ([], T("Lista", texto)),
                "cérebro": ([], T("Cérebro")),
                "corpo": ([], T("Corpo")),
                "para_c": ([], texto),
                "para_android": ([], texto)}.get(nome)
    if tipo == T("Cérebro"):
        flutuante = T("Flutuante")
        return {"estimular": ([texto, flutuante], T("Cérebro")),
                "aprender": ([flutuante], T("Cérebro")),
                "emoção": ([], texto),
                "energia": ([], flutuante),
                "disparos": ([], inteiro),
                "neurônios": ([], inteiro),
                "para_texto": ([], texto)}.get(nome)
    if tipo == T("Corpo"):
        flutuante = T("Flutuante")
        return {"com_velocidade": ([flutuante, flutuante],
                                   T("Corpo")),
                "passo": ([flutuante, flutuante, flutuante,
                           T("Lista", T("Plataforma"))],
                          T("Corpo")),
                "girar": ([flutuante], T("Corpo")),
                "x": ([], flutuante), "y": ([], flutuante),
                "vx": ([], flutuante), "vy": ([], flutuante),
                "ângulo": ([], flutuante),
                "pousado": ([], logico)}.get(nome)
    if tipo == T("Plataforma"):
        flutuante = T("Flutuante")
        return {"x": ([], flutuante), "y": ([], flutuante),
                "largura": ([], flutuante)}.get(nome)
    if tipo == T("Consulta"):
        return {"para_texto": ([], texto),
                "nome": ([], texto)}.get(nome)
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
                   "Forma", "Luz3", "Câmera", "Cena", "Vídeo",
                   "MontadorDeVídeo",
                   "Fonte", "Página", "Elemento", "Estilo",
                   "Interação"):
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
         "MontadorDeVídeo": {
                   "acrescentar": ([imagem], T("Unidade")),
                   "acrescentar_quadro": ([imagem], T("Unidade")),
                   "quantidade_quadros": ([], inteiro),
                   "largura": ([], inteiro),
                   "altura": ([], inteiro),
                   "congelar": ([], T("Vídeo"))},
         "Vídeo": {"quantidade_quadros": ([], inteiro),
                   "largura": ([], inteiro),
                   "altura": ([], inteiro),
                   "duração": ([], flut),
                   "quadro": ([inteiro],
                              T("Opcional", imagem)),
                   "para_gif": ([], T("Octetos"))},
         "Página": {"com_estilo": ([texto, T("Estilo")], T("Página")),
                    "com_estilo_dentro_de": (
                        [texto, texto, T("Estilo")], T("Página")),
                    "com_interação": ([T("Interação")], T("Página")),
                    "com_tema": ([cor, cor, cor], T("Página")),
                    "avisos_de_classes": ([], T("Lista", texto)),
                    "para_html": ([], texto),
                    "para_css": ([], texto),
                    "para_javascript": ([], texto),
                    "título": ([], texto),
                    "quantidade_elementos": ([], inteiro)},
         "Elemento": {"com_classe": ([texto], T("Elemento")),
                      "classes": ([], T("Lista", texto)),
                      "com_identificador": ([texto], T("Elemento")),
                      "com_estilo": ([T("Estilo")], T("Elemento")),
                      "para_html": ([], texto),
                      "quantidade_elementos": ([], inteiro)},
         "Estilo": {**{nome: ([texto], T("Estilo"))
                       for nome in DECLARACOES_DE_ESTILO},
                    # fila web item 3: estado/pseudo e descendente
                    # como regra aninhada em português
                    "pairando": ([T("Estilo")], T("Estilo")),
                    "com_foco": ([T("Estilo")], T("Estilo")),
                    "antes": ([T("Estilo")], T("Estilo")),
                    "depois": ([T("Estilo")], T("Estilo")),
                    "dentro": ([texto, T("Estilo")], T("Estilo")),
                    "com_declaracao_legada": ([texto, texto], T("Estilo")),
                    "para_css": ([], texto)},
         "Interação": {"para_javascript": ([], texto)},
         "Fonte": {"largura": ([texto, flut], flut),
                   "ascendente": ([flut], flut),
                   "descendente": ([flut], flut),
                   "altura_linha": ([flut], flut),
                   "quantidade_glifos": ([], inteiro),
                   "unidades_por_em": ([], inteiro),
                   "selo": ([], inteiro)},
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
                               cor], imagem),
                    "texto_vetorial": ([texto, flut, flut, flut,
                                        flut, flut, cor], imagem),
                    "texto_fonte": ([T("Fonte"), texto, flut, flut,
                                     flut, cor], imagem),
                    "gradiente_vertical": ([cor, cor], imagem),
                    "gradiente_retângulo": ([flut, flut, flut,
                                             flut, cor, cor],
                                            imagem),
                    "retângulo_arredondado": ([flut, flut, flut,
                                               flut, flut, cor],
                                              imagem),
                    "cartão": ([flut, flut, flut, flut, flut,
                                cor, cor], imagem),
                    "transicionar": ([imagem, flut], imagem)},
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
                    "congelar": ([], imagem),
                    "texto_vetorial": ([texto, flut, flut, flut,
                                        flut, flut, cor],
                                       T("Unidade")),
                    "texto_fonte": ([T("Fonte"), texto, flut, flut,
                                     flut, cor], T("Unidade")),
                    "gradiente_vertical": ([cor, cor],
                                           T("Unidade")),
                    "gradiente_retângulo": ([flut, flut, flut,
                                             flut, cor, cor],
                                            T("Unidade")),
                    "retângulo_arredondado": ([flut, flut, flut,
                                               flut, flut, cor],
                                              T("Unidade")),
                    "cartão": ([flut, flut, flut, flut, flut,
                                cor, cor], T("Unidade")),
                    "transicionar": ([imagem, flut],
                                     T("Unidade"))},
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
                  "suavizar": ([], flut),
                  "suavizar_entrada": ([], flut),
                  "suavizar_saída": ([], flut),
                  "suavizar_entrada_saída": ([], flut)}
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
     ("Imagem", "largura_texto_vetorial"): ([texto, flut, flut],
                                            flut),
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
     # fatia 19: material físico das imagens de Caio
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
     # fatia 19: malha e objeto reutilizável das imagens de Caio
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
     ("Vídeo", "montador"): ([T("Imagem"), inteiro],
                            T("MontadorDeVídeo")),
     ("Vídeo", "renderizar"): (
        [inteiro, inteiro,
         ("funcao", (inteiro,), T("Imagem"))], T("Vídeo")),
     ("Vídeo", "de"): ([T("Lista", T("Imagem")), inteiro],
                       T("Vídeo")),
     # fatia 22 (7.15): fonte entra como dado (Octetos), sem
     # capacidade nova; quem lê o arquivo é LeituraDeArquivos
     ("Fonte", "de"): ([T("Octetos")],
                       T("Resultado", T("Fonte"),
                         ("usuario", "ErroDeFonte"))),
     # fatia web (7.16): construtores fechados, sem HTML/JS solto
     ("Página", "de"): ([texto, texto, T("Lista", T("Elemento"))],
                        T("Página")),
     ("Elemento", "título"): ([inteiro, texto], T("Elemento")),
     ("Elemento", "parágrafo"): ([texto], T("Elemento")),
     ("Elemento", "ligação"): ([texto, texto], T("Elemento")),
     ("Elemento", "botão"): ([texto, texto], T("Elemento")),
     ("Elemento", "botão_com_filhos"): (
         [texto, T("Lista", T("Elemento"))], T("Elemento")),
     ("Elemento", "ligação_com_filhos"): (
         [texto, T("Lista", T("Elemento"))], T("Elemento")),
     ("Elemento", "imagem"): ([texto, texto], T("Elemento")),
     ("Elemento", "lista"): ([T("Lista", texto)], T("Elemento")),
     ("Elemento", "cartão"): ([texto, texto], T("Elemento")),
     ("Elemento", "cabeçalho"): ([T("Lista", T("Elemento"))],
                                  T("Elemento")),
     ("Elemento", "navegação"): ([T("Lista", T("Elemento"))],
                                  T("Elemento")),
     ("Elemento", "conteúdo_principal"): (
         [T("Lista", T("Elemento"))], T("Elemento")),
     ("Elemento", "seção"): ([texto, T("Lista", T("Elemento"))],
                              T("Elemento")),
     ("Elemento", "rodapé"): ([T("Lista", T("Elemento"))],
                               T("Elemento")),
     ("Elemento", "formulário"): ([texto, T("Lista", T("Elemento"))],
                                   T("Elemento")),
     ("Elemento", "campo"): ([texto, texto, texto], T("Elemento")),
     ("Elemento", "área_de_texto"): ([texto, texto], T("Elemento")),
     ("Elemento", "código"): ([texto], T("Elemento")),
     ("Elemento", "vídeo"): ([texto, texto], T("Elemento")),
     ("Elemento", "ícone_vetorial"): (
         [texto, T("Lista", texto)], T("Elemento")),
     ("Estilo", "vazio"): ([], T("Estilo")),
     ("Estilo", "dentro_de"): (
         [texto, texto, T("Estilo")], T("Estilo")),
     ("Estilo", "legado"): ([T("Mapa", texto, texto)], T("Estilo")),
     ("Interação", "alternar_classe"): ([texto, texto, texto],
                                         T("Interação")),
     ("Interação", "mostrar_e_ocultar"): ([texto, texto],
                                          T("Interação")),
     ("Interação", "contador"): ([texto, texto, inteiro],
                                  T("Interação")),
     ("Interação", "mostrar_mensagem"): ([texto, texto, texto],
                                          T("Interação")),
     ("Interação", "filtrar_lista"): ([texto, texto],
                                       T("Interação")),
     ("Interação", "alternar_tema"): ([texto], T("Interação")),
     # fatia dados (7.17): consulta como dado fechado
     ("Consulta", "campo"): ([texto], T("Consulta")),
     ("Consulta", "campo_com"): (
         [texto, T("Lista", T("Consulta"))], T("Consulta")),
     ("Consulta", "quando"): (
         [texto, T("Lista", T("Consulta"))], T("Consulta")),
     ("Consulta", "analisar"): (
         [texto], T("Resultado", T("Lista", T("Consulta")),
                    ("usuario", "ErroDeConsulta"))),
     # fatia serviço (7.18): pedido/resposta/rota como dado
     ("PedidoDoServiço", "de"): ([texto, texto, texto], T("PedidoDoServiço")),
     ("RespostaDoServiço", "json"): ([inteiro, texto], T("RespostaDoServiço")),
     ("RespostaDoServiço", "texto"): ([inteiro, texto], T("RespostaDoServiço")),
     ("RespostaDoServiço", "página"): ([T("Página")], T("RespostaDoServiço")),
     ("RespostaDoServiço", "erro"): ([inteiro, texto], T("RespostaDoServiço")),
     ("RotaDoServiço", "obter"): ([texto, ("funcao", (T("PedidoDoServiço"),),
                                  T("RespostaDoServiço"))], T("RotaDoServiço")),
     ("RotaDoServiço", "enviar"): ([texto, ("funcao", (T("PedidoDoServiço"),),
                                   T("RespostaDoServiço"))], T("RotaDoServiço")),
     ("RotaDoServiço", "substituir"): ([texto, ("funcao", (T("PedidoDoServiço"),),
                                       T("RespostaDoServiço"))],
                              T("RotaDoServiço")),
     ("RotaDoServiço", "apagar"): ([texto, ("funcao", (T("PedidoDoServiço"),),
                                   T("RespostaDoServiço"))], T("RotaDoServiço")),
     ("RotaDoServiço", "corrigir"): ([texto, ("funcao", (T("PedidoDoServiço"),),
                                     T("RespostaDoServiço"))], T("RotaDoServiço")),
     ("ServiçoDeRede", "de"): ([T("Lista", T("RotaDoServiço"))], T("ServiçoDeRede")),
     # projeto 2 (7.22): serviço com estado = banco trocado por pedido
     ("ServiçoDeRede", "com_banco"): (
         [T("BancoVersionado"),
          ("funcao", (T("BancoVersionado"), T("PedidoDoServiço")),
           T("RespostaDoBanco"))], T("ServiçoDeRede")),
     ("BancoVersionado", "novo"): ([], T("BancoVersionado")),
     ("RespostaDoBanco", "de"): (
         [T("BancoVersionado"), T("RespostaDoServiço")],
         T("RespostaDoBanco")),
     # projeto 3 (7.23): política nasce fechada, hospedeiro abre
     ("CaixaDeAreia", "padrão"): ([], T("CaixaDeAreia")),
     ("CaixaDeAreia", "com_permitidas"): (
         [T("Lista", texto)],
         T("Resultado", T("CaixaDeAreia"),
           ("usuario", "ErroDeAgente"))),
     # fatia jogo (7.19): tela, jogo de coleta e interação dele
     ("Elemento", "tela"): ([texto, texto, inteiro, inteiro],
                            T("Elemento")),
     ("Jogo", "coleta"): ([texto, inteiro, inteiro, inteiro,
                           inteiro], T("Jogo")),
     # fatia labirinto (7.20): primeira pessoa como dado
     ("Jogo", "labirinto"): ([texto, inteiro, inteiro,
                              T("Lista", texto)], T("Jogo")),
     # fatia labirinto realista (7.24): 24 técnicas nomeadas
     ("Jogo", "labirinto_realista"): (
         [texto, inteiro, inteiro, T("Lista", texto),
          T("Lista", texto)], T("Jogo")),
     ("Jogo", "técnicas_do_realismo"): (
         [], T("Lista", texto)),
     # projeto 4 (7.25): síntese procedural em português
     ("Som", "silêncio"): ([flut],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Som", "tom"): ([flut, flut, texto],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Som", "nota"): ([texto, flut],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Som", "ruído"): ([flut, inteiro],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Som", "melodia"): ([T("Lista", texto), inteiro],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Som", "grãos"): ([flut, inteiro],
         T("Resultado", T("Som"), ("usuario", "ErroDeSom"))),
     ("Elemento", "áudio"): ([texto, texto], T("Elemento")),
     ("Interação", "jogo"): ([T("Jogo"), texto, texto, texto],
                             T("Interação")),
     # fatia corvo pet (7.21): pet, cérebro, corpo e plataforma
     ("Pet", "corvo"): ([texto, inteiro], T("Pet")),
     ("Cérebro", "pulsado"): ([inteiro, inteiro], T("Cérebro")),
     ("Cérebro", "de_texto"): (
         [texto], T("Resultado", T("Cérebro"),
                    ("usuario", "ErroDeAnálise"))),
     ("Corpo", "de"): ([T("Flutuante"), T("Flutuante"),
                        T("Flutuante"), T("Flutuante")], T("Corpo")),
     ("Plataforma", "de"): ([T("Flutuante"), T("Flutuante"),
                             T("Flutuante")], T("Plataforma")),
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

NUMEROS_EXTENSO = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3,
    "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
    "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12,
    "treze": 13, "catorze": 14, "quatorze": 14, "quinze": 15,
    "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19,
    "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50,
    "sessenta": 60, "setenta": 70, "oitenta": 80, "noventa": 90,
    "cem": 100, "cento": 100,
}

def _numero_extenso(texto):
    """Número falado por extenso (zero a cento e noventa e nove):
    'dez', 'vinte e cinco', 'cento e um'. None se não for isso —
    ambiguidade recusa, nunca chuta."""
    palavras = texto.lower().split(" ")
    sinal = 1
    if palavras and palavras[0] == "menos":
        sinal, palavras = -1, palavras[1:]
    if not palavras or any(p == "" for p in palavras):
        return None
    if len(palavras) == 1:
        valor = NUMEROS_EXTENSO.get(palavras[0])
        return None if valor is None else sinal * valor
    if len(palavras) == 3 and palavras[1] == "e":
        maior = NUMEROS_EXTENSO.get(palavras[0])
        menor = NUMEROS_EXTENSO.get(palavras[2])
        if maior is None or menor is None:
            return None
        if maior == 100 and palavras[0] == "cento" and 0 < menor < 100:
            return sinal * (100 + menor)
        if maior >= 20 and maior % 10 == 0 and maior < 100 and 0 < menor < 10:
            return sinal * (maior + menor)
    if len(palavras) == 5 and palavras[1] == "e" and palavras[3] == "e":
        resto = _numero_extenso(" ".join(palavras[2:]))
        if palavras[0] == "cento" and resto is not None and 0 < resto < 100:
            return sinal * (100 + resto)
    return None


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
            extenso = _numero_extenso(partes[0])
            mantissa = Decimal(extenso) if extenso is not None else _decimal_nucleo(partes[0], moeda)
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
    extenso = _numero_extenso(trabalho)
    valor = Decimal(extenso) if extenso is not None else _decimal_nucleo(trabalho, moeda)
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
    # fatia 20: quadros + ritmo como dado; ritmo preso 1-60.
    # fatia vídeo-rápido: guarda partes — primeiro quadro
    # inteiro, seguintes só o recorte do que mudou — em vez
    # de acumular quadro inteiro por quadro na memória
    __slots__ = ("partes", "_largura", "_altura",
                 "quadros_por_segundo")
    def __init__(self, quadros, quadros_por_segundo):
        quadros = tuple(quadros)
        self._largura = quadros[0].largura if quadros else 0
        self._altura = quadros[0].altura if quadros else 0
        partes, anterior = [], None
        for quadro in quadros:
            parte, anterior = _video_parte(
                anterior, quadro, self._largura, self._altura)
            partes.append(parte)
        self.partes = tuple(partes)
        self.quadros_por_segundo = max(
            1, min(60, quadros_por_segundo))
    @classmethod
    def de_partes(cls, partes, largura, altura, ritmo):
        video = cls.__new__(cls)
        video.partes = tuple(partes)
        video._largura, video._altura = largura, altura
        video.quadros_por_segundo = max(1, min(60, ritmo))
        return video
    @property
    def largura(self):
        return self._largura if self.partes else 0
    @property
    def altura(self):
        return self._altura if self.partes else 0
    @property
    def quantidade(self):
        return len(self.partes)
    @property
    def quadros(self):
        return tuple(self.quadros_iter())
    def quadros_iter(self):
        return _video_reconstroi(self.partes, self._largura,
                                 self._altura)
    def quadro_em(self, indice):
        quadro = None
        for quadro in _video_reconstroi(
                self.partes, self._largura, self._altura,
                ate=indice):
            pass
        return quadro
    def __eq__(self, outro):
        return isinstance(outro, VideoValor) and \
            self.partes == outro.partes and \
            self._largura == outro._largura and \
            self._altura == outro._altura and \
            self.quadros_por_segundo == outro.quadros_por_segundo
    def __hash__(self):
        return hash(("Vídeo", self.partes, self._largura,
                     self._altura, self.quadros_por_segundo))

# ---------------- fatia web (7.16): página como dado ----------------
# HTML/CSS/JS são saída gerada, nunca entrada solta: texto é
# escapado, destino perigoso vira "#", declaração de estilo fora
# da forma segura é descartada e interação é construtor fechado
# (sem JavaScript livre). Página/Elemento/Estilo/Interação são
# valores imutáveis; com_* devolve valor novo.
def _web_escapar(texto):
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))

def _web_destino(destino):
    d = str(destino).strip()
    baixo = d.lower()
    if baixo.startswith(("https://", "http://", "mailto:", "#",
                         "/", "./", "../", "data:image/")):
        return d
    if ":" not in d and not d.startswith("//"):
        return d
    return "#"

def _web_nome_seguro(nome):
    # identificador/classe: letras, dígitos, hífen e sublinhado;
    # o resto some (nunca quebra atributo nem seletor)
    limpo = "".join(c for c in str(nome).strip()
                    if c.isalnum() or c in "-_")
    return limpo or "elemento"

def _web_declaracao(propriedade, valor):
    prop = str(propriedade).strip().lower()
    val = str(valor).strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]*", prop):
        return None
    if not val or any(c in val for c in ";{}<>"):
        return None
    if "expression(" in val.lower() or "javascript:" in val.lower():
        return None
    return (prop, val)

class EstiloValor:
    # declarações da própria peça + regras aninhadas (fila web
    # item 3): cada regra é (seletor_interno, EstiloValor), onde
    # o seletor interno nasce só do emissor — ":hover",
    # ":focus-visible", "::before", "::after", " .filha"
    # (descendente relativo) ou ".pai .filha" (dentro_de).
    # Programa nunca escreve seletor cru.
    __slots__ = ("declaracoes", "regras")
    def __init__(self, declaracoes=(), regras=()):
        vistas = {}
        for prop, val in declaracoes:
            d = _web_declaracao(prop, val)
            if d is not None:
                vistas[d[0]] = d[1]
        self.declaracoes = tuple(sorted(vistas.items()))
        self.regras = tuple(regras)
    def com(self, propriedade, valor):
        return EstiloValor(self.declaracoes + ((propriedade, valor),),
                           self.regras)
    def com_regra(self, seletor_interno, estilo):
        return EstiloValor(self.declaracoes,
                           self.regras + ((seletor_interno, estilo),))
    def para_css(self):
        # só as declarações (estilo no elemento); regra aninhada
        # só vale em Página.com_estilo, onde há seletor base
        return "".join(f"{p}: {v}; " for p, v in self.declaracoes).strip()
    def para_css_com_regras(self, seletor_base):
        partes = []
        if seletor_base and self.declaracoes:
            partes.append(seletor_base + "{" + self.para_css() + "}")
        for seletor, estilo in self.regras:
            if seletor.startswith("."):
                alvo = seletor            # dentro_de: absoluto
            else:
                alvo = seletor_base + seletor
            partes.append(estilo.para_css_com_regras(alvo))
        return "".join(partes)
    def __eq__(self, outro):
        return isinstance(outro, EstiloValor) and \
            self.declaracoes == outro.declaracoes and \
            self.regras == outro.regras
    def __hash__(self):
        return hash(("Estilo", self.declaracoes, self.regras))

class ElementoValor:
    # tipo fechado; texto/destino/identificador conforme o tipo,
    # filhos são Elemento, classes e estilo viajam no valor
    __slots__ = ("tipo", "texto", "extra", "filhos", "classes",
                 "estilo", "nivel", "identificador",
                 "largura", "altura", "atributos")
    def __init__(self, tipo, texto="", extra="", filhos=(),
                 classes=(), estilo=None, nivel=0, identificador="",
                 largura=0, altura=0, atributos=()):
        self.tipo, self.texto, self.extra = tipo, str(texto), str(extra)
        self.filhos = tuple(filhos)
        # fila web item 5: classe deduplicada no valor, ordem
        # canônica = primeira declaração; repetir com_classe
        # não muda o valor nem o atributo gerado
        vistas = []
        for classe in classes:
            nome = _web_nome_seguro(classe)
            if nome not in vistas:
                vistas.append(nome)
        self.classes = tuple(vistas)
        self.estilo = estilo or EstiloValor()
        self.nivel = nivel
        self.identificador = str(identificador)
        self.largura, self.altura = int(largura), int(altura)
        # atributos gerados pelo emissor (aria/hidden), nunca do
        # programa: pares (nome, valor); valor None = atributo seco
        self.atributos = tuple(atributos)
    def _copia(self, classes=None, estilo=None, identificador=None,
               filhos=None, atributos=None):
        return ElementoValor(
            self.tipo, self.texto, self.extra,
            self.filhos if filhos is None else filhos,
            self.classes if classes is None else classes,
            self.estilo if estilo is None else estilo, self.nivel,
            self.identificador if identificador is None
            else identificador, self.largura, self.altura,
            self.atributos if atributos is None else atributos)
    def identificador_html(self):
        # onde cada construtor guarda o identificador na saída
        if self.identificador:
            return _web_nome_seguro(self.identificador)
        if self.tipo == "botão_com_filhos":
            return _web_nome_seguro(self.texto) if self.texto else ""
        if self.tipo in ("botão", "lista"):
            return _web_nome_seguro(self.extra) if self.extra else ""
        if self.tipo in ("seção", "formulário", "campo",
                         "área_de_texto", "tela"):
            return _web_nome_seguro(self.texto) if self.texto else ""
        return ""
    def quantidade(self):
        return 1 + sum(f.quantidade() for f in self.filhos)
    def _atributos(self, identificador=None):
        partes = []
        identificador = identificador or self.identificador
        if identificador:
            partes.append(f'id="{_web_escapar(_web_nome_seguro(identificador))}"')
        if self.classes:
            cls = " ".join(_web_nome_seguro(c) for c in self.classes)
            partes.append(f'class="{_web_escapar(cls)}"')
        css = self.estilo.para_css()
        if css:
            partes.append(f'style="{_web_escapar(css)}"')
        for nome, valor in self.atributos:
            if valor is None:
                partes.append(nome)
            else:
                partes.append(f'{nome}="{_web_escapar(str(valor))}"')
        return (" " + " ".join(partes)) if partes else ""
    def _filhos_interativos(self):
        # dentro de botão/ligação só cabe conteúdo de frase:
        # interativo aninhado e bloco viram trecho (span) com as
        # classes, nunca <button>/<a>/<p> dentro de interativo
        partes = []
        for f in self.filhos:
            if f.tipo in ("ícone_vetorial", "imagem", "texto"):
                partes.append(f.para_html())
            elif f.tipo in ("botão", "ligação", "botão_com_filhos",
                            "ligação_com_filhos"):
                interno = _web_escapar(f.texto) if f.tipo in (
                    "botão", "ligação") else f._filhos_interativos()
                partes.append(
                    f"<span{f._atributos()}>{interno}</span>")
            else:
                interno = (_web_escapar(f.texto) if f.texto else
                           "") + f._filhos_interativos()
                partes.append(
                    f"<span{f._atributos()}>{interno}</span>")
        return "".join(partes)
    def para_html(self):
        t, filhos = self.tipo, "".join(f.para_html() for f in self.filhos)
        if t == "título":
            nivel = max(1, min(6, self.nivel))
            return f"<h{nivel}{self._atributos()}>{_web_escapar(self.texto)}</h{nivel}>"
        if t == "parágrafo":
            return f"<p{self._atributos()}>{_web_escapar(self.texto)}</p>"
        if t == "ligação":
            return (f'<a href="{_web_escapar(_web_destino(self.extra))}"'
                    f"{self._atributos()}>{_web_escapar(self.texto)}</a>")
        if t == "botão":
            return (f'<button type="button"{self._atributos(self.extra)}>'
                    f"{_web_escapar(self.texto)}</button>")
        if t == "botão_com_filhos":
            # botão nativo: focável e acionável por teclado
            # (Enter/Espaço) sem JS; filhos são ícone+nome
            return (f'<button type="button"'
                    f"{self._atributos(self.texto)}>"
                    f"{self._filhos_interativos()}</button>")
        if t == "ligação_com_filhos":
            return (f'<a href="{_web_escapar(_web_destino(self.texto))}"'
                    f"{self._atributos()}>"
                    f"{self._filhos_interativos()}</a>")
        if t == "imagem":
            return (f'<img src="{_web_escapar(_web_destino(self.extra))}" '
                    f'alt="{_web_escapar(self.texto)}" loading="lazy"'
                    f"{self._atributos()}>")
        if t == "código":
            return (f"<pre{self._atributos()}><code>"
                    f"{_web_escapar(self.texto)}</code></pre>")
        if t == "ícone_vetorial":
            # caminho como dado (fila web item 3): só comando de
            # traço e número em grade 24x24; caminho fora da
            # forma segura é descartado, nunca marcação solta.
            # Rótulo vazio = decorativo (aria-hidden); com
            # rótulo, imagem nomeada para leitor de tela.
            tracos = ""
            for caminho in self.filhos_texto():
                limpo = str(caminho).strip()
                if limpo and re.fullmatch(
                        r"[MmLlHhVvCcSsQqTtAaZz0-9\s.,\-]+", limpo):
                    tracos += f'<path d="{_web_escapar(limpo)}"/>'
            if self.texto.strip():
                rotulo = (f' role="img" '
                          f'aria-label="{_web_escapar(self.texto)}"')
            else:
                rotulo = ' aria-hidden="true" focusable="false"'
            return (f'<svg viewBox="0 0 24 24" width="24" height="24" '
                    f'fill="none" stroke="currentColor" '
                    f'stroke-width="1.8" stroke-linecap="round" '
                    f'stroke-linejoin="round"{rotulo}'
                    f"{self._atributos()}>{tracos}</svg>")
        if t == "tela":
            largura = max(240, min(1280, self.largura))
            altura = max(180, min(960, self.altura))
            return (f'<canvas id="{_web_escapar(_web_nome_seguro(self.texto))}" '
                    f'width="{largura}" height="{altura}" tabindex="0" '
                    f'role="img" aria-label="{_web_escapar(self.extra)}"'
                    f"{self._atributos()}></canvas>")
        if t == "vídeo":
            return (f'<video controls playsinline preload="metadata" '
                    f'width="1080" height="1920" '
                    f'src="{_web_escapar(_web_destino(self.extra))}" '
                    f'aria-label="{_web_escapar(self.texto)}"'
                    f"{self._atributos()}></video>")
        if t == "áudio":
            return (f'<audio controls preload="metadata" '
                    f'src="{_web_escapar(_web_destino(self.extra))}" '
                    f'aria-label="{_web_escapar(self.texto)}"'
                    f"{self._atributos()}></audio>")
        if t == "lista":
            itens = "".join(f"<li>{_web_escapar(i)}</li>"
                            for i in self.filhos_texto())
            return f"<ul{self._atributos(self.extra or None)}>{itens}</ul>"
        if t == "cartão":
            cls = self._copia(classes=self.classes + ("cartão",))
            return (f"<article{cls._atributos()}>"
                    f"<h3>{_web_escapar(self.texto)}</h3>"
                    f"<p>{_web_escapar(self.extra)}</p></article>")
        if t == "campo":
            tipos = {"texto": "text", "correio": "email",
                     "email": "email", "senha": "password",
                     "número": "number", "numero": "number",
                     "data": "date", "telefone": "tel",
                     "busca": "search"}
            tipo_html = tipos.get(self.extra.strip().lower(), "text")
            ident = _web_nome_seguro(self.texto)
            return (f'<label for="{ident}">{_web_escapar(self.filhos_texto()[0])}</label>'
                    f'<input id="{ident}" name="{ident}" type="{tipo_html}"'
                    f"{self._atributos()}>")
        if t == "área_de_texto":
            ident = _web_nome_seguro(self.texto)
            return (f'<label for="{ident}">{_web_escapar(self.extra)}</label>'
                    f'<textarea id="{ident}" name="{ident}" rows="4"'
                    f"{self._atributos()}></textarea>")
        marcas = {"cabeçalho": "header", "navegação": "nav",
                  "conteúdo_principal": "main", "rodapé": "footer"}
        if t in marcas:
            marca = marcas[t]
            rotulo = ' aria-label="Navegação"' if t == "navegação" else ""
            return f"<{marca}{rotulo}{self._atributos()}>{filhos}</{marca}>"
        if t == "seção":
            return (f"<section{self._atributos(self.texto)}>"
                    f"{filhos}</section>")
        if t == "formulário":
            return (f'<form{self._atributos(self.texto)} method="post">'
                    f"{filhos}</form>")
        return f"<div{self._atributos()}>{_web_escapar(self.texto)}{filhos}</div>"
    def filhos_texto(self):
        # lista/campo guardam textos em filhos como Elemento de texto
        return tuple(f.texto for f in self.filhos)
    def __eq__(self, outro):
        return isinstance(outro, ElementoValor) and \
            (self.tipo, self.texto, self.extra, self.filhos,
             self.classes, self.estilo, self.nivel,
             self.identificador, self.largura, self.altura,
             self.atributos) == \
            (outro.tipo, outro.texto, outro.extra, outro.filhos,
             outro.classes, outro.estilo, outro.nivel,
             outro.identificador, outro.largura, outro.altura,
             outro.atributos)
    def __hash__(self):
        return hash(("Elemento", self.tipo, self.texto, self.extra,
                     self.filhos, self.classes, self.estilo, self.nivel,
                     self.identificador, self.largura, self.altura,
                     self.atributos))

def _web_js_texto(texto):
    return json.dumps(str(texto), ensure_ascii=False)

class InteracaoValor:
    __slots__ = ("tipo", "a", "b", "c", "numero", "jogo")
    def __init__(self, tipo, a="", b="", c="", numero=0, jogo=None):
        self.tipo, self.a, self.b, self.c = tipo, str(a), str(b), str(c)
        self.numero = numero
        self.jogo = jogo
    def para_javascript(self):
        if self.tipo == "jogo" and self.jogo is not None:
            if self.jogo.genero == "labirinto_realista":
                return _labirinto_realista_javascript(
                    self.jogo, self.a, self.b, self.c)
            if self.jogo.genero == "labirinto":
                return _labirinto_javascript(self.jogo, self.a,
                                             self.b, self.c)
            return _jogo_javascript(self.jogo, self.a, self.b,
                                    self.c)
        a = _web_js_texto(_web_nome_seguro(self.a))
        b = _web_js_texto(_web_nome_seguro(self.b))
        if self.tipo == "alternar_classe":
            # classe qualquer não é expansão: sem aria-expanded
            # (semântica de visibilidade é mostrar_e_ocultar)
            classe = _web_js_texto(_web_nome_seguro(self.c))
            return ("(()=>{const botao=document.getElementById(" + a + ");"
                    "const alvo=document.getElementById(" + b + ");"
                    "if(!botao||!alvo)return;"
                    "botao.addEventListener('click',()=>{"
                    "alvo.classList.toggle(" + classe + ");});})();")
        if self.tipo == "mostrar_e_ocultar":
            # visibilidade de verdade: hidden no alvo e
            # aria-expanded = alvo visível, nos dois sentidos;
            # estado inicial já vem certo no HTML (PaginaValor)
            return ("(()=>{const botao=document.getElementById(" + a + ");"
                    "const alvo=document.getElementById(" + b + ");"
                    "if(!botao||!alvo)return;"
                    "botao.setAttribute('aria-controls'," + b + ");"
                    "botao.setAttribute('aria-expanded',"
                    "String(!alvo.hidden));"
                    "botao.addEventListener('click',()=>{"
                    "alvo.hidden=!alvo.hidden;"
                    "botao.setAttribute('aria-expanded',"
                    "String(!alvo.hidden));});})();")
        if self.tipo == "contador":
            return ("(()=>{const botao=document.getElementById(" + a + ");"
                    "const alvo=document.getElementById(" + b + ");"
                    "if(!botao||!alvo)return;let valor=" + str(int(self.numero)) + ";"
                    "alvo.textContent=String(valor);"
                    "botao.addEventListener('click',()=>{valor+=1;"
                    "alvo.textContent=String(valor);});})();")
        if self.tipo == "mostrar_mensagem":
            mensagem = _web_js_texto(self.c)
            return ("(()=>{const form=document.getElementById(" + a + ");"
                    "const alvo=document.getElementById(" + b + ");"
                    "if(!form||!alvo)return;"
                    "form.addEventListener('submit',(evento)=>{"
                    "evento.preventDefault();alvo.textContent=" + mensagem + ";"
                    "alvo.setAttribute('role','status');});})();")
        if self.tipo == "filtrar_lista":
            return ("(()=>{const campo=document.getElementById(" + a + ");"
                    "const lista=document.getElementById(" + b + ");"
                    "if(!campo||!lista)return;"
                    "campo.addEventListener('input',()=>{"
                    "const busca=campo.value.toLocaleLowerCase('pt-BR');"
                    "for(const item of lista.querySelectorAll('li')){"
                    "item.hidden=!item.textContent.toLocaleLowerCase('pt-BR')"
                    ".includes(busca);}});})();")
        if self.tipo == "alternar_tema":
            return ("(()=>{const botao=document.getElementById(" + a + ");"
                    "if(!botao)return;"
                    "botao.addEventListener('click',()=>{"
                    "const raiz=document.documentElement;"
                    "const escuro=raiz.dataset.tema!=='escuro';"
                    "raiz.dataset.tema=escuro?'escuro':'claro';"
                    "botao.setAttribute('aria-pressed',String(escuro));});})();")
        return ""
    def __eq__(self, outro):
        return isinstance(outro, InteracaoValor) and \
            (self.tipo, self.a, self.b, self.c, self.numero,
             self.jogo) == (outro.tipo, outro.a, outro.b, outro.c,
                            outro.numero, outro.jogo)
    def __hash__(self):
        return hash(("Interação", self.tipo, self.a, self.b, self.c,
                     self.numero, self.jogo))

class PaginaValor:
    __slots__ = ("titulo", "descricao", "corpo", "estilos",
                 "interacoes", "tema")
    def __init__(self, titulo, descricao, corpo, estilos=(),
                 interacoes=(), tema=None):
        self.titulo, self.descricao = str(titulo), str(descricao)
        self.corpo = tuple(corpo)
        self.estilos = tuple(estilos)      # (classe, EstiloValor)
        self.interacoes = tuple(interacoes)
        self.tema = tema                   # (fundo, texto, destaque) Cor
    def _copia(self, estilos=None, interacoes=None, tema=None):
        return PaginaValor(
            self.titulo, self.descricao, self.corpo,
            self.estilos if estilos is None else estilos,
            self.interacoes if interacoes is None else interacoes,
            self.tema if tema is None else tema)
    def quantidade(self):
        return sum(e.quantidade() for e in self.corpo)
    def avisos_de_classes(self):
        # fila web item 5: quem manda na cascata é a ordem da
        # folha, não a do atributo class. Duas classes da mesma
        # peça declarando a mesma propriedade é armadilha
        # silenciosa — vira aviso nomeado com a vencedora.
        ordem = {}
        declaracoes = {}
        for indice, (classe, estilo) in enumerate(self.estilos):
            if not classe:
                continue
            nome = _web_nome_seguro(classe)
            ordem[nome] = indice
            declaracoes.setdefault(nome, {}).update(
                dict(estilo.declaracoes))
        avisos = []
        def visita(elemento):
            por_propriedade = {}
            for classe in elemento.classes:
                for propriedade, valor in \
                        declaracoes.get(classe, {}).items():
                    por_propriedade.setdefault(
                        propriedade, []).append((classe, valor))
            for propriedade in sorted(por_propriedade):
                donas = por_propriedade[propriedade]
                if len(donas) < 2:
                    continue
                vencedora = max(donas,
                                key=lambda d: ordem[d[0]])[0]
                ident = elemento.identificador_html() or \
                    elemento.tipo
                avisos.append(
                    "conflito de classe em '" + ident + "': " +
                    ", ".join("." + c for c, _v in donas) +
                    " declaram '" + propriedade +
                    "'; vence ." + vencedora +
                    " pela ordem da folha, não pela ordem do " +
                    "atributo")
            for filho in elemento.filhos:
                visita(filho)
        for elemento in self.corpo:
            visita(elemento)
        return tuple(avisos)
    def para_css(self):
        if self.tema is not None:
            fundo, texto, destaque = (
                "#%02X%02X%02X" % c.canais()[:3] for c in self.tema)
        else:
            fundo, texto, destaque = "#101014", "#f5f0e6", "#d4af37"
        base = (
            ":root{color-scheme:light dark;--fundo:" + fundo +
            ";--texto:" + texto + ";--destaque:" + destaque +
            ";--cartao:color-mix(in srgb,var(--fundo) 88%,var(--texto))}"
            "html[data-tema='claro']{--fundo:#faf7ef;--texto:#1c1a17;"
            "--destaque:#8a6d1f}"
            "html[data-tema='escuro']{--fundo:#101014;--texto:#f5f0e6;"
            "--destaque:#d4af37}"
            "*{box-sizing:border-box}"
            "body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;"
            "background:var(--fundo);color:var(--texto);line-height:1.6}"
            "header,footer{padding:1rem clamp(1rem,5vw,3rem)}"
            "header{display:flex;flex-wrap:wrap;gap:1rem;align-items:center;"
            "justify-content:space-between}"
            "nav{display:flex;flex-wrap:wrap;gap:1rem}"
            "main{max-width:72rem;margin:0 auto;padding:1rem clamp(1rem,5vw,3rem) 3rem}"
            "section{margin-block:2.5rem}"
            "a{color:var(--destaque)}"
            "img{max-width:100%;height:auto;border-radius:.75rem}"
            ".grade{display:grid;gap:1rem;"
            "grid-template-columns:repeat(auto-fit,minmax(min(16rem,100%),1fr))}"
            ".cartão{background:var(--cartao);border:1px solid "
            "color-mix(in srgb,var(--texto) 18%,transparent);"
            "border-radius:1rem;padding:1.25rem}"
            "button{background:var(--destaque);color:#141310;border:0;"
            "border-radius:999px;padding:.65rem 1.2rem;font:inherit;"
            "font-weight:700;cursor:pointer}"
            "label{display:block;font-weight:600;margin-top:1rem}"
            "input,textarea{width:100%;padding:.65rem .8rem;border-radius:.6rem;"
            "border:1px solid color-mix(in srgb,var(--texto) 35%,transparent);"
            "background:transparent;color:inherit;font:inherit}"
            "pre{background:var(--superficie,#1a1714);border:1px solid var(--destaque);"
            "border-radius:1rem;padding:1.25rem;overflow-x:auto;line-height:1.6}"
            "code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.95rem}"
            "video{width:min(100%,22.5rem,45vh);aspect-ratio:9/16;height:auto;"
            "object-fit:contain;border-radius:1rem;border:1px solid var(--destaque);"
            "display:block;margin:1rem auto;background:#000}"
            ":focus-visible{outline:3px solid var(--destaque);outline-offset:2px}"
            ".oculto{display:none}"
            "[hidden]{display:none!important}"
            "@media (max-width:40rem){header{flex-direction:column;"
            "align-items:flex-start}nav{flex-direction:column;gap:.5rem}"
            "main{padding-inline:1rem}}"
            "@media (prefers-reduced-motion:reduce){*{transition:none!important;"
            "animation:none!important;scroll-behavior:auto!important}}")
        extras = "".join(
            estilo.para_css_com_regras(
                "." + _web_nome_seguro(classe) if classe else "")
            for classe, estilo in self.estilos)
        return base + extras
    def para_javascript(self):
        return "\n".join(i.para_javascript() for i in self.interacoes)
    def _corpo_com_visibilidade(self):
        # mostrar_e_ocultar: estado inicial certo desde o HTML.
        # Alvo com classe "oculto" nasce escondido (hidden, sem a
        # classe, para o clique poder mostrar); sem ela, visível.
        # Botão nasce com aria-expanded conforme o alvo e
        # aria-controls apontando para ele.
        pares = [(i.a, i.b) for i in self.interacoes
                 if i.tipo == "mostrar_e_ocultar"]
        if not pares:
            return self.corpo
        def achar(elementos, ident):
            for e in elementos:
                if e.identificador_html() == ident:
                    return e
                achado = achar(e.filhos, ident)
                if achado is not None:
                    return achado
            return None
        visivel = {}
        for _botao, alvo in pares:
            elemento = achar(self.corpo, _web_nome_seguro(alvo))
            visivel[_web_nome_seguro(alvo)] = not (
                elemento is not None and "oculto" in elemento.classes)
        def ajustar(e):
            filhos = tuple(ajustar(f) for f in e.filhos)
            classes, atributos = e.classes, e.atributos
            ident = e.identificador_html()
            for botao, alvo in pares:
                if ident == _web_nome_seguro(botao):
                    atributos = atributos + (
                        ("aria-expanded",
                         "true" if visivel[_web_nome_seguro(alvo)]
                         else "false"),
                        ("aria-controls", _web_nome_seguro(alvo)))
                if ident == _web_nome_seguro(alvo):
                    classes = tuple(c for c in classes
                                    if c != "oculto")
                    if not visivel[ident]:
                        atributos = atributos + (("hidden", None),)
            return e._copia(classes=classes, filhos=filhos,
                            atributos=atributos)
        return tuple(ajustar(e) for e in self.corpo)
    def para_html(self):
        corpo = "".join(e.para_html()
                        for e in self._corpo_com_visibilidade())
        script = self.para_javascript()
        bloco_script = ("<script>\n" + script + "\n</script>") if script else ""
        avisos = "".join(
            "<!-- aviso de estilo: " +
            _web_escapar(aviso).replace("--", "—") + " -->\n"
            for aviso in self.avisos_de_classes())
        return ("<!doctype html>\n<html lang=\"pt-BR\">\n<head>\n"
                "<meta charset=\"utf-8\">\n"
                "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
                f"<title>{_web_escapar(self.titulo)}</title>\n"
                f'<meta name="description" content="{_web_escapar(self.descricao)}">\n'
                f"<style>\n{self.para_css()}\n</style>\n</head>\n<body>\n"
                f"{avisos}{corpo}\n{bloco_script}\n</body>\n</html>\n")
    def __eq__(self, outro):
        return isinstance(outro, PaginaValor) and \
            (self.titulo, self.descricao, self.corpo, self.estilos,
             self.interacoes, self.tema) == \
            (outro.titulo, outro.descricao, outro.corpo, outro.estilos,
             outro.interacoes, outro.tema)
    def __hash__(self):
        return hash(("Página", self.titulo, self.descricao, self.corpo,
                     self.estilos, self.interacoes, self.tema))


# ---------------- dado tipado e consulta (fatia dados, 7.17) ----
# JSON/XML/YAML e consulta estilo GraphQL traduzidos como dado
# conferido contra o tipo declarado (registro/variante/distinto/
# coleção/escalar do núcleo). Nunca mapa solto: analisar devolve o
# próprio tipo ou ErroDeDado com caminho; consulta desconhecida é
# ErroDeConsulta, nunca campo ignorado em silêncio. A árvore
# genérica de análise é interna do motor e não vaza para o
# programa — não existe tipo qualquer na língua.
class _DadoFalha(Exception):
    def __init__(self, variante, detalhe):
        self.variante, self.detalhe = variante, detalhe

def _falha_dado(variante, detalhe):
    raise _DadoFalha(variante, detalhe)

class ConsultaValor:
    """Seleção de consulta como dado fechado: campo com apelido,
    argumentos nomeados e subseleção, ou fragmento `quando
    Construtor` sobre variante. Construir não valida contra tipo
    nenhum; validar é do consultar, contra o tipo do receptor."""
    __slots__ = ("nome", "apelido", "argumentos", "filhos", "quando")
    def __init__(self, nome="", apelido="", argumentos=(),
                 filhos=(), quando=""):
        self.nome, self.apelido = str(nome), str(apelido)
        self.argumentos = tuple(argumentos)  # (nome, (tipo, valor))
        self.filhos = tuple(filhos)
        self.quando = str(quando)
    def para_texto(self):
        if self.quando:
            dentro = " ".join(f.para_texto() for f in self.filhos)
            return f"... quando {self.quando} {{ {dentro} }}"
        texto = (f"{self.apelido}: " if self.apelido else "") + self.nome
        if self.argumentos:
            partes = []
            for nome, (tipo_arg, valor) in self.argumentos:
                if tipo_arg == "texto":
                    partes.append(f"{nome}: " +
                                  json.dumps(valor, ensure_ascii=False))
                elif tipo_arg == "lógico":
                    partes.append(f"{nome}: " +
                                  ("verdadeiro" if valor else "falso"))
                elif tipo_arg == "variável":
                    partes.append(f"{nome}: ${valor}")
                else:
                    partes.append(f"{nome}: {valor}")
            texto += "(" + ", ".join(partes) + ")"
        if self.filhos:
            dentro = " ".join(f.para_texto() for f in self.filhos)
            texto += f" {{ {dentro} }}"
        return texto
    def __eq__(self, outro):
        return isinstance(outro, ConsultaValor) and \
            (self.nome, self.apelido, self.argumentos, self.filhos,
             self.quando) == (outro.nome, outro.apelido,
                              outro.argumentos, outro.filhos,
                              outro.quando)
    def __hash__(self):
        return hash(("Consulta", self.nome, self.apelido,
                     self.argumentos, self.filhos, self.quando))

def _tipo_ref_simples(ref):
    if ref[0] == "funcao_tipo":
        return ("funcao", tuple(_tipo_ref_simples(p) for p in ref[1]),
                _tipo_ref_simples(ref[2]))
    _, nome, args, _l, _c = ref
    if nome in TIPOS_NUCLEO or nome in CAPACIDADES:
        return (nome,) + tuple(_tipo_ref_simples(a) for a in args)
    return ("usuario", nome)

def _corpo_tipo_modulo(modulo, nome, vistos=None):
    if modulo is None:
        return None
    if nome in modulo.tipos:
        return modulo.tipos[nome][0]
    vistos = vistos if vistos is not None else set()
    for outro in modulo.importados.values():
        if id(outro) in vistos:
            continue
        vistos.add(id(outro))
        corpo = _corpo_tipo_modulo(outro, nome, vistos)
        if corpo is not None:
            return corpo
    return None

_PROF_DADO = 256

def _confere_prof(prof, caminho):
    if prof > _PROF_DADO:
        _falha_dado("FormatoInválido",
                    f"{caminho}: aninhamento além de {_PROF_DADO} "
                    "níveis recusado")

def _decimal_texto(valor):
    return format(valor, "f")

def _flutuante_texto(valor, caminho):
    if not math.isfinite(valor):
        _falha_dado("NãoRepresentável",
                    f"{caminho}: Flutuante não finito não tem "
                    "representação em dado de intercâmbio")
    return repr(valor)

def _data_texto(valor):
    return valor.strftime("%Y-%m-%dT%H:%M:%SZ")

def _analisa_data(texto, caminho):
    for formato in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
    _falha_dado("TipoDiferente",
                f"{caminho}: esperado Data ISO 8601 UTC, "
                f"encontrado {texto!r}")

def _analisa_inteiro_texto(texto, caminho, rotulo="Inteiro"):
    if not re.fullmatch(r"-?(0|[1-9]\d*)", texto or ""):
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado {rotulo}, "
                    f"encontrado {texto!r}")
    valor = int(texto)
    if not (INT_MIN <= valor <= INT_MAX):
        _falha_dado("ForaDoIntervalo",
                    f"{caminho}: {rotulo} fora de 64 bits: {texto}")
    return valor

def _analisa_decimal_texto(texto, caminho):
    if not re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?",
                        texto or ""):
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Decimal, "
                    f"encontrado {texto!r}")
    valor = Decimal(texto)
    if len(valor.as_tuple().digits) > 38:
        _falha_dado("ForaDoIntervalo",
                    f"{caminho}: Decimal além de 38 dígitos "
                    f"significativos: {texto}")
    return valor

def _analisa_flutuante_texto(texto, caminho):
    if not re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?",
                        texto or ""):
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Flutuante, "
                    f"encontrado {texto!r}")
    valor = float(texto)
    if math.isinf(valor):
        _falha_dado("ForaDoIntervalo",
                    f"{caminho}: Flutuante fora do intervalo: {texto}")
    return valor

def _analisa_octetos_texto(texto, caminho):
    if len(texto) % 2 or not re.fullmatch(r"[0-9a-fA-F]*", texto):
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Octetos em hexadecimal, "
                    f"encontrado {texto!r}")
    return bytes.fromhex(texto)

def _analisa_cor_texto(texto, caminho):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", texto):
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Cor #RRGGBBAA, "
                    f"encontrado {texto!r}")
    canais = [int(texto[i:i + 2], 16)
              for i in range(1, len(texto), 2)]
    if len(canais) == 3:
        canais.append(255)
    return CorValor(*canais)

def _campos_de(modulo, nome):
    corpo = _corpo_tipo_modulo(modulo, nome)
    return [(campo, _tipo_ref_simples(ref))
            for campo, ref in corpo[1]]

def _variantes_de(modulo, nome):
    corpo = _corpo_tipo_modulo(modulo, nome)
    return {construtor: [_tipo_ref_simples(r) for r in refs]
            for construtor, refs in corpo[1]}

# ---- JSON tipado ----
def _json_de(valor, tipo, modulo, caminho="$", prof=0):
    _confere_prof(prof, caminho)
    if tipo[0] == "var":
        tipo = _tipo_inferido_dado(valor)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return _json_de(valor[2], _tipo_ref_simples(corpo[1]),
                            modulo, caminho, prof + 1)
        if corpo[0] == "registro":
            partes = []
            for campo, tipo_campo in _campos_de(modulo, tipo[1]):
                partes.append(
                    json.dumps(campo, ensure_ascii=False) + ":" +
                    _json_de(valor[2][campo], tipo_campo, modulo,
                             caminho + "." + campo, prof + 1))
            return "{" + ",".join(partes) + "}"
        valores = ",".join(
            _json_de(v, t, modulo, f"{caminho}.valores[{i}]",
                     prof + 1)
            for i, (v, t) in enumerate(zip(
                valor[3], _variantes_de(modulo, tipo[1])[valor[2]])))
        return ('{"construtor":' +
                json.dumps(valor[2], ensure_ascii=False) +
                ',"valores":[' + valores + "]}")
    if nome == "Opcional":
        if valor[2] == "Nenhum":
            return "null"
        return _json_de(valor[3][0], tipo[1], modulo, caminho,
                        prof + 1)
    if nome == "Resultado":
        if valor[2] == "Certo":
            return '{"certo":' + _json_de(
                valor[3][0], tipo[1], modulo, caminho + ".certo",
                prof + 1) + "}"
        return '{"erro":' + _json_de(
            valor[3][0], tipo[2], modulo, caminho + ".erro",
            prof + 1) + "}"
    if nome in ("Lista", "Conjunto"):
        itens = list(valor)
        if nome == "Conjunto":
            itens.sort(key=lambda v: _json_de(
                v, tipo[1], modulo, caminho, prof + 1))
        return "[" + ",".join(
            _json_de(v, tipo[1], modulo, f"{caminho}[{i}]",
                     prof + 1)
            for i, v in enumerate(itens)) + "]"
    if nome == "Grade":
        itens = ",".join(
            _json_de(v, tipo[1], modulo, f"{caminho}.itens[{i}]",
                     prof + 1)
            for i, v in enumerate(valor.dados))
        return (f'{{"largura":{valor.largura},'
                f'"altura":{valor.altura},"itens":[{itens}]}}')
    if nome == "Mapa":
        partes = []
        for chave in sorted(valor, key=chave_ordenacao):
            chave_texto = chave[2] if isinstance(chave, tuple) \
                and chave[0] == "distinto" else chave
            partes.append(
                json.dumps(str(chave_texto), ensure_ascii=False) +
                ":" + _json_de(valor[chave], tipo[2], modulo,
                               caminho + "." + str(chave_texto),
                               prof + 1))
        return "{" + ",".join(partes) + "}"
    if nome in ("Ponto", "Vetor"):
        return ('{"x":' + _flutuante_texto(valor.x, caminho + ".x") +
                ',"y":' + _flutuante_texto(valor.y, caminho + ".y") +
                "}")
    if nome in ("Ponto3", "Vetor3"):
        return ('{"x":' + _flutuante_texto(valor.x, caminho + ".x") +
                ',"y":' + _flutuante_texto(valor.y, caminho + ".y") +
                ',"z":' + _flutuante_texto(valor.z, caminho + ".z") +
                "}")
    if nome == "Intervalo":
        return (f'{{"início":{valor.inicio},"fim":{valor.fim},'
                f'"passo":{valor.passo}}}')
    if nome == "Texto":
        return json.dumps(valor, ensure_ascii=False)
    if nome == "Lógico":
        return "true" if valor else "false"
    if nome in ("Inteiro", "Duração"):
        return str(valor)
    if nome == "Decimal":
        return _decimal_texto(valor)
    if nome == "Flutuante":
        return _flutuante_texto(valor, caminho)
    if nome == "Octetos":
        return json.dumps(valor.hex())
    if nome == "Data":
        return json.dumps(_data_texto(valor))
    if nome == "Cor":
        return json.dumps("#%02X%02X%02X%02X" % valor.canais())
    if nome == "Unidade":
        return "null"
    _falha_dado("NãoRepresentável",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "JSON (seção 7.17)")

def _tipo_inferido_dado(valor):
    # só para variável de tipo não resolvida (coleção vazia):
    # o valor já carrega a própria etiqueta
    if isinstance(valor, tuple) and valor and \
            valor[0] in ("registro", "variante", "distinto"):
        return ("usuario", valor[1])
    if isinstance(valor, bool):
        return T("Lógico")
    if isinstance(valor, int):
        return T("Inteiro")
    if isinstance(valor, Decimal):
        return T("Decimal")
    if isinstance(valor, float):
        return T("Flutuante")
    if isinstance(valor, str):
        return T("Texto")
    if isinstance(valor, bytes):
        return T("Octetos")
    if isinstance(valor, tuple):
        return T("Lista", ("var", 0))
    if isinstance(valor, dict):
        return T("Mapa", T("Texto"), ("var", 0))
    return T("Unidade")

class _LeitorJson:
    def __init__(self, texto):
        self.texto, self.pos = texto, 0
    def falha(self, detalhe):
        _falha_dado("FormatoInválido",
                    f"JSON inválido na posição {self.pos + 1}: "
                    f"{detalhe}")
    def espacos(self):
        while self.pos < len(self.texto) and \
                self.texto[self.pos] in " \t\n\r":
            self.pos += 1
    def valor(self, prof=0):
        _confere_prof(prof, "$")
        self.espacos()
        if self.pos >= len(self.texto):
            self.falha("fim inesperado")
        c = self.texto[self.pos]
        if c == "{":
            return self.objeto(prof)
        if c == "[":
            return self.lista(prof)
        if c == '"':
            return ("texto", self.texto_json())
        if self.texto.startswith("true", self.pos):
            self.pos += 4
            return ("lógico", True)
        if self.texto.startswith("false", self.pos):
            self.pos += 5
            return ("lógico", False)
        if self.texto.startswith("null", self.pos):
            self.pos += 4
            return ("nulo",)
        m = re.match(r"-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?",
                     self.texto[self.pos:])
        if m:
            self.pos += len(m.group(0))
            return ("número", m.group(0))
        self.falha(f"caractere inesperado {c!r}")
    def objeto(self, prof):
        self.pos += 1
        pares, vistas = [], set()
        self.espacos()
        if self.pos < len(self.texto) and \
                self.texto[self.pos] == "}":
            self.pos += 1
            return ("objeto", pares)
        while True:
            self.espacos()
            if self.pos >= len(self.texto) or \
                    self.texto[self.pos] != '"':
                self.falha("esperado nome de campo entre aspas")
            chave = self.texto_json()
            if chave in vistas:
                _falha_dado("Duplicado",
                            f"$: campo repetido {chave!r} em objeto "
                            "JSON")
            vistas.add(chave)
            self.espacos()
            if self.pos >= len(self.texto) or \
                    self.texto[self.pos] != ":":
                self.falha("esperado ':' depois do campo")
            self.pos += 1
            pares.append((chave, self.valor(prof + 1)))
            self.espacos()
            if self.pos < len(self.texto) and \
                    self.texto[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < len(self.texto) and \
                    self.texto[self.pos] == "}":
                self.pos += 1
                return ("objeto", pares)
            self.falha("esperado ',' ou '}' em objeto")
    def lista(self, prof):
        self.pos += 1
        itens = []
        self.espacos()
        if self.pos < len(self.texto) and \
                self.texto[self.pos] == "]":
            self.pos += 1
            return ("lista", itens)
        while True:
            itens.append(self.valor(prof + 1))
            self.espacos()
            if self.pos < len(self.texto) and \
                    self.texto[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < len(self.texto) and \
                    self.texto[self.pos] == "]":
                self.pos += 1
                return ("lista", itens)
            self.falha("esperado ',' ou ']' em lista")
    def texto_json(self):
        inicio = self.pos
        self.pos += 1
        saida = []
        while self.pos < len(self.texto):
            c = self.texto[self.pos]
            if c == '"':
                self.pos += 1
                return "".join(saida)
            if ord(c) < 0x20:
                self.falha("caractere de controle cru em texto")
            if c == "\\":
                self.pos += 1
                if self.pos >= len(self.texto):
                    break
                esc = self.texto[self.pos]
                simples = {'"': '"', "\\": "\\", "/": "/",
                           "b": "\b", "f": "\f", "n": "\n",
                           "r": "\r", "t": "\t"}
                if esc in simples:
                    saida.append(simples[esc])
                    self.pos += 1
                    continue
                if esc == "u":
                    hex4 = self.texto[self.pos + 1:self.pos + 5]
                    if not re.fullmatch(r"[0-9a-fA-F]{4}", hex4):
                        self.falha("escape \\u inválido")
                    codigo = int(hex4, 16)
                    self.pos += 5
                    if 0xD800 <= codigo <= 0xDBFF and \
                            self.texto[self.pos:self.pos + 2] == "\\u":
                        hex4b = self.texto[self.pos + 2:
                                           self.pos + 6]
                        if re.fullmatch(r"[0-9a-fA-F]{4}", hex4b):
                            baixo = int(hex4b, 16)
                            if 0xDC00 <= baixo <= 0xDFFF:
                                codigo = 0x10000 + \
                                    ((codigo - 0xD800) << 10) + \
                                    (baixo - 0xDC00)
                                self.pos += 6
                    if 0xD800 <= codigo <= 0xDFFF:
                        self.falha("surrogado solto em texto")
                    saida.append(chr(codigo))
                    continue
                self.falha(f"escape inválido \\{esc}")
            saida.append(c)
            self.pos += 1
        self.pos = inicio
        self.falha("texto sem fechamento")

def _analisa_json(texto):
    leitor = _LeitorJson(texto)
    no = leitor.valor()
    leitor.espacos()
    if leitor.pos != len(texto):
        leitor.falha("conteúdo depois do valor JSON")
    return no

def _espera_no(no, especie, tipo, caminho):
    if no[0] != especie:
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado {nome_tipo(tipo)}, "
                    f"encontrado {_especie_texto(no)}")

def _especie_texto(no):
    return {"objeto": "objeto", "lista": "lista",
            "texto": "texto", "número": "número " + no[1],
            "lógico": "lógico", "nulo": "null",
            "escalar": "escalar " + repr(no[1]),
            "mapa": "mapa", "elemento": "elemento <" + no[1] + ">"
            }.get(no[0], no[0])

def _objeto_campos(no, esperados, caminho, tipo):
    _espera_no(no, "objeto", tipo, caminho)
    dados = dict(no[1])
    for campo in esperados:
        if campo not in dados:
            _falha_dado("CampoAusente",
                        f"{caminho}.{campo}: campo obrigatório "
                        f"ausente em {nome_tipo(tipo)}")
    for campo in dados:
        if campo not in esperados:
            _falha_dado("CampoDesconhecido",
                        f"{caminho}.{campo}: campo não existe em "
                        f"{nome_tipo(tipo)}")
    return dados

def _chave_mapa_de_texto(texto, tipo_chave, modulo, caminho):
    if tipo_chave[0] == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo_chave[1])
        interno = _chave_mapa_de_texto(
            texto, _tipo_ref_simples(corpo[1]), modulo, caminho)
        return ("distinto", tipo_chave[1], interno)
    if tipo_chave == T("Inteiro"):
        return _analisa_inteiro_texto(texto, caminho,
                                      "chave Inteiro")
    return texto

def _de_json_no(no, tipo, modulo, caminho="$", prof=0):
    _confere_prof(prof, caminho)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return ("distinto", tipo[1], _de_json_no(
                no, _tipo_ref_simples(corpo[1]), modulo, caminho,
                prof + 1))
        if corpo[0] == "registro":
            campos = _campos_de(modulo, tipo[1])
            dados = _objeto_campos(
                no, [c for c, _t in campos], caminho, tipo)
            return ("registro", tipo[1], {
                campo: _de_json_no(dados[campo], tipo_campo,
                                   modulo, caminho + "." + campo,
                                   prof + 1)
                for campo, tipo_campo in campos})
        dados = _objeto_campos(no, ["construtor", "valores"],
                               caminho, tipo)
        _espera_no(dados["construtor"], "texto", T("Texto"),
                   caminho + ".construtor")
        construtor = dados["construtor"][1]
        variantes = _variantes_de(modulo, tipo[1])
        if construtor not in variantes:
            _falha_dado("TipoDiferente",
                        f"{caminho}: construtor {construtor!r} não "
                        f"existe em {tipo[1]}")
        _espera_no(dados["valores"], "lista",
                   T("Lista", T("Texto")), caminho + ".valores")
        valores = dados["valores"][1]
        tipos = variantes[construtor]
        if len(valores) != len(tipos):
            _falha_dado("TipoDiferente",
                        f"{caminho}.valores: {construtor} espera "
                        f"{len(tipos)} valor(es), encontrados "
                        f"{len(valores)}")
        return ("variante", tipo[1], construtor, tuple(
            _de_json_no(v, t, modulo,
                        f"{caminho}.valores[{i}]", prof + 1)
            for i, (v, t) in enumerate(zip(valores, tipos))))
    if nome == "Opcional":
        if no[0] == "nulo":
            return NENHUM
        return algum(_de_json_no(no, tipo[1], modulo, caminho,
                                 prof + 1))
    if nome == "Resultado":
        _espera_no(no, "objeto", tipo, caminho)
        if len(no[1]) != 1 or no[1][0][0] not in ("certo", "erro"):
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado Resultado como "
                        '{"certo":...} ou {"erro":...}')
        chave, conteudo = no[1][0]
        if chave == "certo":
            return certo(_de_json_no(conteudo, tipo[1], modulo,
                                     caminho + ".certo", prof + 1))
        return erro_v(_de_json_no(conteudo, tipo[2], modulo,
                                  caminho + ".erro", prof + 1))
    if nome in ("Lista", "Conjunto"):
        _espera_no(no, "lista", tipo, caminho)
        valores = [_de_json_no(v, tipo[1], modulo,
                               f"{caminho}[{i}]", prof + 1)
                   for i, v in enumerate(no[1])]
        if nome == "Lista":
            return tuple(valores)
        resultado = set()
        for v in valores:
            if v in resultado:
                _falha_dado("Duplicado",
                            f"{caminho}: elemento repetido em "
                            "Conjunto")
            resultado.add(v)
        return frozenset(resultado)
    if nome == "Grade":
        dados = _objeto_campos(no, ["largura", "altura", "itens"],
                               caminho, tipo)
        largura = _de_json_no(dados["largura"], T("Inteiro"),
                              modulo, caminho + ".largura", prof + 1)
        altura = _de_json_no(dados["altura"], T("Inteiro"),
                             modulo, caminho + ".altura", prof + 1)
        _espera_no(dados["itens"], "lista", tipo,
                   caminho + ".itens")
        if largura < 0 or altura < 0 or \
                len(dados["itens"][1]) != largura * altura:
            _falha_dado("TipoDiferente",
                        f"{caminho}: itens não fecham largura × "
                        "altura da Grade")
        return GradeValor(largura, altura, tuple(
            _de_json_no(v, tipo[1], modulo,
                        f"{caminho}.itens[{i}]", prof + 1)
            for i, v in enumerate(dados["itens"][1])))
    if nome == "Mapa":
        _espera_no(no, "objeto", tipo, caminho)
        return {_chave_mapa_de_texto(chave, tipo[1], modulo,
                                     caminho): _de_json_no(
                    conteudo, tipo[2], modulo,
                    caminho + "." + chave, prof + 1)
                for chave, conteudo in no[1]}
    if nome in ("Ponto", "Vetor", "Ponto3", "Vetor3"):
        eixos = ["x", "y"] + (["z"] if nome.endswith("3") else [])
        dados = _objeto_campos(no, eixos, caminho, tipo)
        coords = [_de_json_no(dados[e], T("Flutuante"), modulo,
                              caminho + "." + e, prof + 1)
                  for e in eixos]
        classe = {"Ponto": PontoValor, "Vetor": VetorValor,
                  "Ponto3": Ponto3Valor,
                  "Vetor3": Vetor3Valor}[nome]
        return classe(*coords)
    if nome == "Intervalo":
        dados = _objeto_campos(no, ["início", "fim", "passo"],
                               caminho, tipo)
        return IntervaloValor(*[
            _de_json_no(dados[c], T("Inteiro"), modulo,
                        caminho + "." + c, prof + 1)
            for c in ("início", "fim", "passo")])
    if nome == "Texto":
        _espera_no(no, "texto", tipo, caminho)
        return no[1]
    if nome == "Lógico":
        _espera_no(no, "lógico", tipo, caminho)
        return no[1]
    if nome in ("Inteiro", "Duração"):
        _espera_no(no, "número", tipo, caminho)
        return _analisa_inteiro_texto(no[1], caminho, nome)
    if nome == "Decimal":
        _espera_no(no, "número", tipo, caminho)
        return _analisa_decimal_texto(no[1], caminho)
    if nome == "Flutuante":
        _espera_no(no, "número", tipo, caminho)
        return _analisa_flutuante_texto(no[1], caminho)
    if nome == "Octetos":
        _espera_no(no, "texto", tipo, caminho)
        return _analisa_octetos_texto(no[1], caminho)
    if nome == "Data":
        _espera_no(no, "texto", tipo, caminho)
        return _analisa_data(no[1], caminho)
    if nome == "Cor":
        _espera_no(no, "texto", tipo, caminho)
        return _analisa_cor_texto(no[1], caminho)
    if nome == "Unidade":
        _espera_no(no, "nulo", tipo, caminho)
        return UNIDADE
    _falha_dado("TipoDiferente",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "JSON (seção 7.17)")


# ---- XML tipado ----
def _xml_escapar(texto):
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))

def _xml_partes(valor, tipo, modulo, caminho, prof):
    """(atributos dict, conteúdo) do elemento que guarda valor."""
    _confere_prof(prof, caminho)
    if tipo[0] == "var":
        tipo = _tipo_inferido_dado(valor)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return _xml_partes(valor[2],
                               _tipo_ref_simples(corpo[1]), modulo,
                               caminho, prof + 1)
        if corpo[0] == "registro":
            conteudo = "".join(
                _xml_elemento(campo, valor[2][campo], tipo_campo,
                              modulo, caminho + "." + campo,
                              prof + 1)
                for campo, tipo_campo in _campos_de(modulo, tipo[1]))
            return {}, conteudo
        tipos = _variantes_de(modulo, tipo[1])[valor[2]]
        conteudo = "".join(
            _xml_elemento("valor", v, t, modulo,
                          f"{caminho}.valores[{i}]", prof + 1)
            for i, (v, t) in enumerate(zip(valor[3], tipos)))
        return {"construtor": valor[2]}, conteudo
    if nome == "Opcional":
        if valor[2] == "Nenhum":
            return {"ausente": "sim"}, ""
        return _xml_partes(valor[3][0], tipo[1], modulo, caminho,
                           prof + 1)
    if nome == "Resultado":
        rotulo = "certo" if valor[2] == "Certo" else "erro"
        tipo_interno = tipo[1] if rotulo == "certo" else tipo[2]
        atributos, conteudo = _xml_partes(
            valor[3][0], tipo_interno, modulo,
            caminho + "." + rotulo, prof + 1)
        return {"resultado": rotulo, **atributos}, conteudo
    if nome in ("Lista", "Conjunto"):
        itens = list(valor)
        if nome == "Conjunto":
            itens.sort(key=lambda v: _json_de(
                v, tipo[1], modulo, caminho, prof + 1))
        return {}, "".join(
            _xml_elemento("item", v, tipo[1], modulo,
                          f"{caminho}[{i}]", prof + 1)
            for i, v in enumerate(itens))
    if nome == "Grade":
        conteudo = "".join(
            _xml_elemento("item", v, tipo[1], modulo,
                          f"{caminho}.itens[{i}]", prof + 1)
            for i, v in enumerate(valor.dados))
        return ({"largura": str(valor.largura),
                 "altura": str(valor.altura)}, conteudo)
    if nome == "Mapa":
        partes = []
        for chave in sorted(valor, key=chave_ordenacao):
            chave_texto = chave[2] if isinstance(chave, tuple) \
                and chave[0] == "distinto" else chave
            atributos, conteudo = _xml_partes(
                valor[chave], tipo[2], modulo,
                caminho + "." + str(chave_texto), prof + 1)
            atributos = {"chave": str(chave_texto), **atributos}
            partes.append(_xml_monta("entrada", atributos,
                                     conteudo))
        return {}, "".join(partes)
    if nome in ("Ponto", "Vetor", "Ponto3", "Vetor3"):
        eixos = [("x", valor.x), ("y", valor.y)]
        if nome.endswith("3"):
            eixos.append(("z", valor.z))
        return {}, "".join(
            _xml_elemento(eixo, coord, T("Flutuante"), modulo,
                          caminho + "." + eixo, prof + 1)
            for eixo, coord in eixos)
    if nome == "Intervalo":
        return {}, "".join(
            _xml_elemento(campo, numero, T("Inteiro"), modulo,
                          caminho + "." + campo, prof + 1)
            for campo, numero in (("início", valor.inicio),
                                  ("fim", valor.fim),
                                  ("passo", valor.passo)))
    escalares = {
        "Texto": lambda: valor,
        "Lógico": lambda: "verdadeiro" if valor else "falso",
        "Inteiro": lambda: str(valor),
        "Duração": lambda: str(valor),
        "Decimal": lambda: _decimal_texto(valor),
        "Flutuante": lambda: _flutuante_texto(valor, caminho),
        "Octetos": lambda: valor.hex(),
        "Data": lambda: _data_texto(valor),
        "Cor": lambda: "#%02X%02X%02X%02X" % valor.canais(),
        "Unidade": lambda: "",
    }
    if nome in escalares:
        return {}, _xml_escapar(escalares[nome]())
    _falha_dado("NãoRepresentável",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "XML (seção 7.17)")

def _xml_monta(nome, atributos, conteudo):
    attrs = "".join(f' {chave}="{_xml_escapar(valor)}"'
                    for chave, valor in atributos.items())
    if conteudo == "":
        return f"<{nome}{attrs}/>"
    return f"<{nome}{attrs}>{conteudo}</{nome}>"

def _xml_elemento(nome, valor, tipo, modulo, caminho, prof):
    atributos, conteudo = _xml_partes(valor, tipo, modulo,
                                      caminho, prof)
    return _xml_monta(nome, atributos, conteudo)

def _xml_de(valor, tipo, modulo):
    raiz = tipo[1] if tipo[0] == "usuario" else "valor"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n' +
            _xml_elemento(raiz, valor, tipo, modulo, "$", 0) +
            "\n")

class _LeitorXml:
    # subconjunto seguro: elemento/atributo/texto/CDATA/entidade
    # nomeada e numérica; DOCTYPE é recusado (entidade externa
    # nunca entra), comentário e instrução são ignorados
    def __init__(self, texto):
        self.texto, self.pos = texto, 0
    def falha(self, detalhe):
        _falha_dado("FormatoInválido",
                    f"XML inválido na posição {self.pos + 1}: "
                    f"{detalhe}")
    def documento(self):
        self.ignora_misc()
        no = self.elemento(0)
        self.ignora_misc()
        if self.pos != len(self.texto):
            self.falha("conteúdo depois do elemento raiz")
        return no
    def ignora_misc(self):
        while True:
            while self.pos < len(self.texto) and \
                    self.texto[self.pos] in " \t\n\r":
                self.pos += 1
            if self.texto.startswith("<?", self.pos):
                fim = self.texto.find("?>", self.pos)
                if fim < 0:
                    self.falha("instrução sem fechamento")
                self.pos = fim + 2
                continue
            if self.texto.startswith("<!--", self.pos):
                fim = self.texto.find("-->", self.pos)
                if fim < 0:
                    self.falha("comentário sem fechamento")
                self.pos = fim + 3
                continue
            if self.texto.startswith("<!", self.pos):
                self.falha("DOCTYPE não é aceito em dado tipado")
            return
    def nome_xml(self):
        m = re.match(r"[^\s<>/=!?]+", self.texto[self.pos:])
        if not m or not (m.group(0)[0].isalpha() or
                         m.group(0)[0] == "_"):
            self.falha("nome de elemento inválido")
        self.pos += len(m.group(0))
        return m.group(0)
    def entidades(self, texto):
        def troca(m):
            corpo = m.group(1)
            nomeadas = {"lt": "<", "gt": ">", "amp": "&",
                        "quot": '"', "apos": "'"}
            if corpo in nomeadas:
                return nomeadas[corpo]
            if corpo.startswith("#x") or corpo.startswith("#X"):
                try:
                    return chr(int(corpo[2:], 16))
                except (ValueError, OverflowError):
                    self.falha("referência numérica inválida")
            if corpo.startswith("#"):
                try:
                    return chr(int(corpo[1:]))
                except (ValueError, OverflowError):
                    self.falha("referência numérica inválida")
            self.falha(f"entidade desconhecida &{corpo};")
        return re.sub(r"&([^;\s]+);", troca, texto)
    def elemento(self, prof):
        _confere_prof(prof, "$")
        if not self.texto.startswith("<", self.pos) or \
                self.texto.startswith("</", self.pos):
            self.falha("esperado elemento")
        self.pos += 1
        nome = self.nome_xml()
        atributos = {}
        while True:
            while self.pos < len(self.texto) and \
                    self.texto[self.pos] in " \t\n\r":
                self.pos += 1
            if self.texto.startswith("/>", self.pos):
                self.pos += 2
                return ("elemento", nome, atributos, [], "")
            if self.pos < len(self.texto) and \
                    self.texto[self.pos] == ">":
                self.pos += 1
                break
            atributo = self.nome_xml()
            if atributo in atributos:
                _falha_dado("Duplicado",
                            f"$: atributo repetido {atributo!r} "
                            f"em <{nome}>")
            while self.pos < len(self.texto) and \
                    self.texto[self.pos] in " \t\n\r":
                self.pos += 1
            if self.pos >= len(self.texto) or \
                    self.texto[self.pos] != "=":
                self.falha("esperado '=' em atributo")
            self.pos += 1
            while self.pos < len(self.texto) and \
                    self.texto[self.pos] in " \t\n\r":
                self.pos += 1
            if self.pos >= len(self.texto) or \
                    self.texto[self.pos] not in "\"'":
                self.falha("valor de atributo entre aspas")
            aspas = self.texto[self.pos]
            fim = self.texto.find(aspas, self.pos + 1)
            if fim < 0:
                self.falha("atributo sem fechamento")
            atributos[atributo] = self.entidades(
                self.texto[self.pos + 1:fim])
            self.pos = fim + 1
        filhos, textos = [], []
        while True:
            if self.pos >= len(self.texto):
                self.falha(f"elemento <{nome}> sem fechamento")
            if self.texto.startswith("</", self.pos):
                self.pos += 2
                fechamento = self.nome_xml()
                while self.pos < len(self.texto) and \
                        self.texto[self.pos] in " \t\n\r":
                    self.pos += 1
                if self.pos >= len(self.texto) or \
                        self.texto[self.pos] != ">":
                    self.falha("fechamento inválido")
                self.pos += 1
                if fechamento != nome:
                    self.falha(f"fechamento </{fechamento}> não "
                               f"casa com <{nome}>")
                return ("elemento", nome, atributos, filhos,
                        "".join(textos))
            if self.texto.startswith("<![CDATA[", self.pos):
                fim = self.texto.find("]]>", self.pos)
                if fim < 0:
                    self.falha("CDATA sem fechamento")
                textos.append(self.texto[self.pos + 9:fim])
                self.pos = fim + 3
                continue
            if self.texto.startswith("<!--", self.pos) or \
                    self.texto.startswith("<?", self.pos):
                self.ignora_misc()
                continue
            if self.texto.startswith("<!", self.pos):
                self.falha("DOCTYPE não é aceito em dado tipado")
            if self.texto[self.pos] == "<":
                filhos.append(self.elemento(prof + 1))
                continue
            fim = self.texto.find("<", self.pos)
            if fim < 0:
                self.falha(f"elemento <{nome}> sem fechamento")
            textos.append(self.entidades(
                self.texto[self.pos:fim]))
            self.pos = fim

def _xml_atributos(no, permitidos, caminho):
    for atributo in no[2]:
        if atributo not in permitidos:
            _falha_dado("CampoDesconhecido",
                        f"{caminho}@{atributo}: atributo não "
                        "existe neste tipo")

def _xml_sem_texto_misto(no, caminho):
    if no[3] and no[4].strip():
        _falha_dado("TipoDiferente",
                    f"{caminho}: texto misto com elementos não "
                    "tem tipo declarado")

def _xml_filhos_campos(no, esperados, caminho, tipo):
    _xml_sem_texto_misto(no, caminho)
    dados = {}
    for filho in no[3]:
        if filho[1] in dados:
            _falha_dado("Duplicado",
                        f"{caminho}.{filho[1]}: campo repetido")
        dados[filho[1]] = filho
    for campo in esperados:
        if campo not in dados:
            _falha_dado("CampoAusente",
                        f"{caminho}.{campo}: campo obrigatório "
                        f"ausente em {nome_tipo(tipo)}")
    for campo in dados:
        if campo not in esperados:
            _falha_dado("CampoDesconhecido",
                        f"{caminho}.{campo}: campo não existe em "
                        f"{nome_tipo(tipo)}")
    return dados

def _de_xml_no(no, tipo, modulo, caminho="$", prof=0):
    _confere_prof(prof, caminho)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return ("distinto", tipo[1], _de_xml_no(
                no, _tipo_ref_simples(corpo[1]), modulo, caminho,
                prof + 1))
        if corpo[0] == "registro":
            _xml_atributos(no, (), caminho)
            campos = _campos_de(modulo, tipo[1])
            dados = _xml_filhos_campos(
                no, [c for c, _t in campos], caminho, tipo)
            return ("registro", tipo[1], {
                campo: _de_xml_no(dados[campo], tipo_campo,
                                  modulo, caminho + "." + campo,
                                  prof + 1)
                for campo, tipo_campo in campos})
        _xml_atributos(no, ("construtor",), caminho)
        _xml_sem_texto_misto(no, caminho)
        construtor = no[2].get("construtor")
        variantes = _variantes_de(modulo, tipo[1])
        if construtor not in variantes:
            _falha_dado("TipoDiferente",
                        f"{caminho}: construtor {construtor!r} "
                        f"não existe em {tipo[1]}")
        tipos = variantes[construtor]
        if len(no[3]) != len(tipos) or \
                any(f[1] != "valor" for f in no[3]):
            _falha_dado("TipoDiferente",
                        f"{caminho}: {construtor} espera "
                        f"{len(tipos)} elemento(s) <valor>")
        return ("variante", tipo[1], construtor, tuple(
            _de_xml_no(f, t, modulo, f"{caminho}.valores[{i}]",
                       prof + 1)
            for i, (f, t) in enumerate(zip(no[3], tipos))))
    if nome == "Opcional":
        if no[2].get("ausente") == "sim":
            _xml_atributos(no, ("ausente",), caminho)
            if no[3] or no[4].strip():
                _falha_dado("TipoDiferente",
                            f"{caminho}: ausente=\"sim\" com "
                            "conteúdo")
            return NENHUM
        return algum(_de_xml_no(no, tipo[1], modulo, caminho,
                                prof + 1))
    if nome == "Resultado":
        rotulo = no[2].get("resultado")
        if rotulo not in ("certo", "erro"):
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado atributo "
                        'resultado="certo" ou resultado="erro"')
        interno = ("elemento", no[1],
                   {k: v for k, v in no[2].items()
                    if k != "resultado"}, no[3], no[4])
        tipo_interno = tipo[1] if rotulo == "certo" else tipo[2]
        valor = _de_xml_no(interno, tipo_interno, modulo,
                           caminho + "." + rotulo, prof + 1)
        return certo(valor) if rotulo == "certo" else erro_v(valor)
    if nome in ("Lista", "Conjunto"):
        _xml_atributos(no, (), caminho)
        _xml_sem_texto_misto(no, caminho)
        if any(f[1] != "item" for f in no[3]):
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado só elementos <item>")
        valores = [_de_xml_no(f, tipo[1], modulo,
                              f"{caminho}[{i}]", prof + 1)
                   for i, f in enumerate(no[3])]
        if nome == "Lista":
            return tuple(valores)
        resultado = set()
        for v in valores:
            if v in resultado:
                _falha_dado("Duplicado",
                            f"{caminho}: elemento repetido em "
                            "Conjunto")
            resultado.add(v)
        return frozenset(resultado)
    if nome == "Grade":
        _xml_atributos(no, ("largura", "altura"), caminho)
        _xml_sem_texto_misto(no, caminho)
        largura = _analisa_inteiro_texto(
            no[2].get("largura", ""), caminho + "@largura")
        altura = _analisa_inteiro_texto(
            no[2].get("altura", ""), caminho + "@altura")
        if largura < 0 or altura < 0 or \
                len(no[3]) != largura * altura or \
                any(f[1] != "item" for f in no[3]):
            _falha_dado("TipoDiferente",
                        f"{caminho}: itens não fecham largura × "
                        "altura da Grade")
        return GradeValor(largura, altura, tuple(
            _de_xml_no(f, tipo[1], modulo,
                       f"{caminho}.itens[{i}]", prof + 1)
            for i, f in enumerate(no[3])))
    if nome == "Mapa":
        _xml_atributos(no, (), caminho)
        _xml_sem_texto_misto(no, caminho)
        resultado = {}
        for entrada in no[3]:
            if entrada[1] != "entrada" or \
                    "chave" not in entrada[2]:
                _falha_dado("TipoDiferente",
                            f"{caminho}: esperado "
                            '<entrada chave="...">')
            chave_texto = entrada[2]["chave"]
            chave = _chave_mapa_de_texto(chave_texto, tipo[1],
                                         modulo, caminho)
            if chave in resultado:
                _falha_dado("Duplicado",
                            f"{caminho}.{chave_texto}: chave "
                            "repetida em Mapa")
            interno = ("elemento", entrada[1],
                       {k: v for k, v in entrada[2].items()
                        if k != "chave"}, entrada[3], entrada[4])
            resultado[chave] = _de_xml_no(
                interno, tipo[2], modulo,
                caminho + "." + chave_texto, prof + 1)
        return resultado
    if nome in ("Ponto", "Vetor", "Ponto3", "Vetor3", "Intervalo"):
        _xml_atributos(no, (), caminho)
        if nome == "Intervalo":
            campos = ["início", "fim", "passo"]
            dados = _xml_filhos_campos(no, campos, caminho, tipo)
            return IntervaloValor(*[
                _de_xml_no(dados[c], T("Inteiro"), modulo,
                           caminho + "." + c, prof + 1)
                for c in campos])
        eixos = ["x", "y"] + (["z"] if nome.endswith("3") else [])
        dados = _xml_filhos_campos(no, eixos, caminho, tipo)
        classe = {"Ponto": PontoValor, "Vetor": VetorValor,
                  "Ponto3": Ponto3Valor,
                  "Vetor3": Vetor3Valor}[nome]
        return classe(*[_de_xml_no(dados[e], T("Flutuante"),
                                   modulo, caminho + "." + e,
                                   prof + 1) for e in eixos])
    _xml_atributos(no, (), caminho)
    if no[3]:
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado {nome_tipo(tipo)} como "
                    "texto, encontrados elementos filhos")
    texto = no[4]
    if nome == "Texto":
        return texto
    if nome == "Unidade":
        if texto.strip():
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado Unidade vazia")
        return UNIDADE
    limpo = texto.strip()
    if nome == "Lógico":
        if limpo == "verdadeiro":
            return True
        if limpo == "falso":
            return False
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Lógico "
                    f"verdadeiro/falso, encontrado {limpo!r}")
    if nome in ("Inteiro", "Duração"):
        return _analisa_inteiro_texto(limpo, caminho, nome)
    if nome == "Decimal":
        return _analisa_decimal_texto(limpo, caminho)
    if nome == "Flutuante":
        return _analisa_flutuante_texto(limpo, caminho)
    if nome == "Octetos":
        return _analisa_octetos_texto(limpo, caminho)
    if nome == "Data":
        return _analisa_data(limpo, caminho)
    if nome == "Cor":
        return _analisa_cor_texto(limpo, caminho)
    _falha_dado("TipoDiferente",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "XML (seção 7.17)")

def _analisa_xml(texto, tipo, modulo):
    no = _LeitorXml(texto).documento()
    raiz = tipo[1] if tipo[0] == "usuario" else "valor"
    if no[1] != raiz:
        _falha_dado("TipoDiferente",
                    f"$: esperado elemento raiz <{raiz}>, "
                    f"encontrado <{no[1]}>")
    return _de_xml_no(no, tipo, modulo)

# ---- YAML tipado (subconjunto seguro) ----
def _yaml_escalar(valor, tipo, modulo, caminho):
    """Texto escalar canônico ou None se o valor é bloco."""
    if tipo[0] == "var":
        tipo = _tipo_inferido_dado(valor)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return _yaml_escalar(valor[2],
                                 _tipo_ref_simples(corpo[1]),
                                 modulo, caminho)
        return None
    if nome == "Opcional":
        if valor[2] == "Nenhum":
            return "~"
        return _yaml_escalar(valor[3][0], tipo[1], modulo,
                             caminho)
    if nome in ("Lista", "Conjunto") and not valor:
        return "[]"
    if nome == "Mapa" and not valor:
        return "{}"
    if nome == "Texto":
        return json.dumps(valor, ensure_ascii=False)
    if nome == "Lógico":
        return "true" if valor else "false"
    if nome in ("Inteiro", "Duração"):
        return str(valor)
    if nome == "Decimal":
        return _decimal_texto(valor)
    if nome == "Flutuante":
        return _flutuante_texto(valor, caminho)
    if nome == "Octetos":
        return json.dumps(valor.hex())
    if nome == "Data":
        return json.dumps(_data_texto(valor))
    if nome == "Cor":
        return json.dumps("#%02X%02X%02X%02X" % valor.canais())
    if nome == "Unidade":
        return "~"
    return None

def _yaml_linhas(valor, tipo, modulo, caminho, prof):
    _confere_prof(prof, caminho)
    escalar = _yaml_escalar(valor, tipo, modulo, caminho)
    if escalar is not None:
        return [escalar]
    if tipo[0] == "var":
        tipo = _tipo_inferido_dado(valor)
    nome = tipo[0]
    pares = None
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "registro":
            pares = [(campo, valor[2][campo], tipo_campo)
                     for campo, tipo_campo in
                     _campos_de(modulo, tipo[1])]
        else:
            tipos = _variantes_de(modulo, tipo[1])[valor[2]]
            pares = [("construtor", valor[2], T("Texto")),
                     ("valores", valor[3],
                      T("Lista", ("var", 0)))]
            # valores posicionais têm tipos distintos: bloco
            # montado à mão abaixo
            linhas = ["construtor: " +
                      json.dumps(valor[2], ensure_ascii=False)]
            if not tipos:
                linhas.append("valores: []")
            else:
                linhas.append("valores:")
                for i, (v, t) in enumerate(zip(valor[3], tipos)):
                    linhas += ["  " + linha for linha in
                               _yaml_item(
                                   v, t, modulo,
                                   f"{caminho}.valores[{i}]",
                                   prof + 1)]
            return linhas
    elif nome == "Resultado":
        rotulo = "certo" if valor[2] == "Certo" else "erro"
        tipo_interno = tipo[1] if rotulo == "certo" else tipo[2]
        pares = [(rotulo, valor[3][0], tipo_interno)]
    elif nome == "Opcional":
        return _yaml_linhas(valor[3][0], tipo[1], modulo, caminho,
                            prof + 1)
    elif nome == "Grade":
        pares = [("largura", valor.largura, T("Inteiro")),
                 ("altura", valor.altura, T("Inteiro")),
                 ("itens", valor.dados, T("Lista", tipo[1]))]
    elif nome in ("Ponto", "Vetor", "Ponto3", "Vetor3"):
        pares = [("x", valor.x, T("Flutuante")),
                 ("y", valor.y, T("Flutuante"))]
        if nome.endswith("3"):
            pares.append(("z", valor.z, T("Flutuante")))
    elif nome == "Intervalo":
        pares = [("início", valor.inicio, T("Inteiro")),
                 ("fim", valor.fim, T("Inteiro")),
                 ("passo", valor.passo, T("Inteiro"))]
    elif nome == "Mapa":
        pares = []
        for chave in sorted(valor, key=chave_ordenacao):
            chave_texto = chave[2] if isinstance(chave, tuple) \
                and chave[0] == "distinto" else chave
            rotulo = chave_texto if isinstance(chave_texto, str) \
                and re.fullmatch(r"[^\s:#\[\]{}&*!|>'\"%@`,]+",
                                 chave_texto) else \
                json.dumps(str(chave_texto), ensure_ascii=False)
            pares.append((rotulo, valor[chave], tipo[2],
                          str(chave_texto)))
    if pares is not None:
        if not pares:
            return ["{}"]
        linhas = []
        for par in pares:
            campo, conteudo, tipo_campo = par[0], par[1], par[2]
            rotulo_caminho = par[3] if len(par) > 3 else campo
            linhas += _yaml_campo(
                campo, conteudo, tipo_campo, modulo,
                caminho + "." + rotulo_caminho, prof + 1)
        return linhas
    if nome in ("Lista", "Conjunto"):
        itens = list(valor)
        if nome == "Conjunto":
            itens.sort(key=lambda v: _json_de(
                v, tipo[1], modulo, caminho, prof + 1))
        linhas = []
        for i, item in enumerate(itens):
            linhas += _yaml_item(item, tipo[1], modulo,
                                 f"{caminho}[{i}]", prof + 1)
        return linhas
    _falha_dado("NãoRepresentável",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "YAML (seção 7.17)")

def _yaml_campo(campo, valor, tipo, modulo, caminho, prof):
    escalar = _yaml_escalar(valor, tipo, modulo, caminho)
    if escalar is not None:
        return [f"{campo}: {escalar}"]
    return [f"{campo}:"] + ["  " + linha for linha in
                            _yaml_linhas(valor, tipo, modulo,
                                         caminho, prof)]

def _yaml_item(valor, tipo, modulo, caminho, prof):
    escalar = _yaml_escalar(valor, tipo, modulo, caminho)
    if escalar is not None:
        return ["- " + escalar]
    linhas = _yaml_linhas(valor, tipo, modulo, caminho, prof)
    return ["- " + linhas[0]] + ["  " + linha
                                 for linha in linhas[1:]]

def _yaml_de(valor, tipo, modulo):
    return "\n".join(_yaml_linhas(valor, tipo, modulo, "$", 0)) \
        + "\n"

def _yaml_sem_comentario(linha):
    dentro, escape = None, False
    for i, c in enumerate(linha):
        if escape:
            escape = False
            continue
        if dentro == '"' and c == "\\":
            escape = True
            continue
        if c in "\"'":
            dentro = None if dentro == c else (dentro or c)
            continue
        if c == "#" and dentro is None and \
                (i == 0 or linha[i - 1] in " \t"):
            return linha[:i].rstrip()
    return linha.rstrip()

class _LeitorYaml:
    # subconjunto seguro: mapa/sequência por indentação e escalar
    # puro ou entre aspas; âncora, apelido, etiqueta, fluxo e
    # bloco literal são recusados nomeando a falta — resolução
    # surpresa (on virando lógico) não entra: quem decide o tipo
    # do escalar é o esquema declarado
    def __init__(self, texto):
        self.linhas = []
        for numero, bruta in enumerate(texto.split("\n"), 1):
            if "\t" in bruta[:len(bruta) - len(bruta.lstrip())]:
                _falha_dado("FormatoInválido",
                            f"YAML linha {numero}: tabulação na "
                            "indentação não é aceita")
            linha = _yaml_sem_comentario(bruta)
            if not linha.strip():
                continue
            indent = len(linha) - len(linha.lstrip(" "))
            self.linhas.append((indent, linha.strip(), numero))
        self.pos = 0
    def falha(self, detalhe):
        numero = self.linhas[self.pos][2] \
            if self.pos < len(self.linhas) else \
            (self.linhas[-1][2] if self.linhas else 1)
        _falha_dado("FormatoInválido",
                    f"YAML inválido na linha {numero}: {detalhe}")
    def documento(self):
        if not self.linhas:
            _falha_dado("FormatoInválido", "YAML vazio")
        no = self.bloco(self.linhas[0][0], 0)
        if self.pos != len(self.linhas):
            self.falha("conteúdo fora da indentação do documento")
        return no
    def bloco(self, indent, prof):
        _confere_prof(prof, "$")
        if self.pos >= len(self.linhas):
            return ("nulo",)
        atual_indent, conteudo, _n = self.linhas[self.pos]
        if atual_indent < indent:
            return ("nulo",)
        if conteudo == "-" or conteudo.startswith("- "):
            return self.sequencia(indent, prof)
        if self._chave_valor(conteudo) is not None:
            return self.mapa(indent, prof)
        self.pos += 1
        return self.escalar(conteudo)
    def _chave_valor(self, conteudo):
        if conteudo.startswith('"'):
            try:
                chave, fim = json.JSONDecoder().raw_decode(conteudo)
            except ValueError:
                return None
            resto = conteudo[fim:]
            if resto == ":" or resto.startswith(": "):
                return chave, resto[1:].strip()
            return None
        m = re.match(r"^([^:\s][^:]*?):(?:\s+(.*))?$", conteudo)
        if not m:
            return None
        return m.group(1).strip(), (m.group(2) or "").strip()
    def mapa(self, indent, prof):
        pares, vistas = [], set()
        while self.pos < len(self.linhas):
            atual_indent, conteudo, _n = self.linhas[self.pos]
            if atual_indent != indent:
                break
            par = self._chave_valor(conteudo)
            if par is None:
                break
            chave, resto = par
            if chave in vistas:
                _falha_dado("Duplicado",
                            f"$: chave repetida {chave!r} em mapa "
                            "YAML")
            vistas.add(chave)
            self.pos += 1
            if resto:
                valor = self.escalar(resto)
            elif self.pos < len(self.linhas) and \
                    self.linhas[self.pos][0] > indent:
                valor = self.bloco(self.linhas[self.pos][0],
                                   prof + 1)
            elif self.pos < len(self.linhas) and \
                    self.linhas[self.pos][0] == indent and \
                    (self.linhas[self.pos][1] == "-" or
                     self.linhas[self.pos][1].startswith("- ")):
                valor = self.sequencia(indent, prof + 1)
            else:
                valor = ("nulo",)
            pares.append((chave, valor))
        return ("mapa", pares)
    def sequencia(self, indent, prof):
        itens = []
        while self.pos < len(self.linhas):
            atual_indent, conteudo, _n = self.linhas[self.pos]
            if atual_indent != indent or not (
                    conteudo == "-" or conteudo.startswith("- ")):
                break
            resto = conteudo[1:].strip()
            self.pos += 1
            if not resto:
                if self.pos < len(self.linhas) and \
                        self.linhas[self.pos][0] > indent:
                    itens.append(self.bloco(
                        self.linhas[self.pos][0], prof + 1))
                else:
                    itens.append(("nulo",))
                continue
            if self._chave_valor(resto) is not None:
                # mapa começando na linha do item: reinsere como
                # linha virtual na coluna do conteúdo
                self.linhas.insert(
                    self.pos, (indent + 2, resto, _n))
                itens.append(self.mapa(indent + 2, prof + 1))
                continue
            itens.append(self.escalar(resto))
        return ("lista", itens)
    def escalar(self, texto):
        if texto in ("~", "null"):
            return ("nulo",)
        if texto == "[]":
            return ("lista", [])
        if texto == "{}":
            return ("mapa", [])
        if texto[0] in "&*!|>[]{}":
            self.falha("âncora/apelido/etiqueta/fluxo/bloco "
                       "literal fora do subconjunto YAML tipado")
        if texto.startswith('"'):
            try:
                valor, fim = json.JSONDecoder().raw_decode(texto)
            except ValueError:
                self.falha("texto entre aspas inválido")
            if texto[fim:].strip():
                self.falha("conteúdo depois do texto entre aspas")
            return ("escalar", valor, True)
        if texto.startswith("'") and texto.endswith("'") and \
                len(texto) >= 2:
            return ("escalar", texto[1:-1].replace("''", "'"),
                    True)
        return ("escalar", texto, False)

def _yaml_mapa_campos(no, esperados, caminho, tipo):
    _espera_no(no, "mapa", tipo, caminho)
    dados = dict(no[1])
    for campo in esperados:
        if campo not in dados:
            _falha_dado("CampoAusente",
                        f"{caminho}.{campo}: campo obrigatório "
                        f"ausente em {nome_tipo(tipo)}")
    for campo in dados:
        if campo not in esperados:
            _falha_dado("CampoDesconhecido",
                        f"{caminho}.{campo}: campo não existe em "
                        f"{nome_tipo(tipo)}")
    return dados

def _yaml_texto_escalar(no, tipo, caminho):
    if no[0] != "escalar":
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado {nome_tipo(tipo)}, "
                    f"encontrado {_especie_texto(no)}")
    return no[1], no[2]

def _de_yaml_no(no, tipo, modulo, caminho="$", prof=0):
    _confere_prof(prof, caminho)
    nome = tipo[0]
    if nome == "usuario":
        corpo = _corpo_tipo_modulo(modulo, tipo[1])
        if corpo[0] == "distinto":
            return ("distinto", tipo[1], _de_yaml_no(
                no, _tipo_ref_simples(corpo[1]), modulo, caminho,
                prof + 1))
        if corpo[0] == "registro":
            campos = _campos_de(modulo, tipo[1])
            dados = _yaml_mapa_campos(
                no, [c for c, _t in campos], caminho, tipo)
            return ("registro", tipo[1], {
                campo: _de_yaml_no(dados[campo], tipo_campo,
                                   modulo, caminho + "." + campo,
                                   prof + 1)
                for campo, tipo_campo in campos})
        dados = _yaml_mapa_campos(no, ["construtor", "valores"],
                                  caminho, tipo)
        construtor, _q = _yaml_texto_escalar(
            dados["construtor"], T("Texto"),
            caminho + ".construtor")
        variantes = _variantes_de(modulo, tipo[1])
        if construtor not in variantes:
            _falha_dado("TipoDiferente",
                        f"{caminho}: construtor {construtor!r} "
                        f"não existe em {tipo[1]}")
        _espera_no(dados["valores"], "lista", tipo,
                   caminho + ".valores")
        valores = dados["valores"][1]
        tipos = variantes[construtor]
        if len(valores) != len(tipos):
            _falha_dado("TipoDiferente",
                        f"{caminho}.valores: {construtor} espera "
                        f"{len(tipos)} valor(es), encontrados "
                        f"{len(valores)}")
        return ("variante", tipo[1], construtor, tuple(
            _de_yaml_no(v, t, modulo, f"{caminho}.valores[{i}]",
                        prof + 1)
            for i, (v, t) in enumerate(zip(valores, tipos))))
    if nome == "Opcional":
        if no[0] == "nulo":
            return NENHUM
        return algum(_de_yaml_no(no, tipo[1], modulo, caminho,
                                 prof + 1))
    if nome == "Resultado":
        _espera_no(no, "mapa", tipo, caminho)
        if len(no[1]) != 1 or no[1][0][0] not in ("certo", "erro"):
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado Resultado como mapa "
                        "certo:/erro:")
        chave, conteudo = no[1][0]
        if chave == "certo":
            return certo(_de_yaml_no(conteudo, tipo[1], modulo,
                                     caminho + ".certo", prof + 1))
        return erro_v(_de_yaml_no(conteudo, tipo[2], modulo,
                                  caminho + ".erro", prof + 1))
    if nome in ("Lista", "Conjunto"):
        _espera_no(no, "lista", tipo, caminho)
        valores = [_de_yaml_no(v, tipo[1], modulo,
                               f"{caminho}[{i}]", prof + 1)
                   for i, v in enumerate(no[1])]
        if nome == "Lista":
            return tuple(valores)
        resultado = set()
        for v in valores:
            if v in resultado:
                _falha_dado("Duplicado",
                            f"{caminho}: elemento repetido em "
                            "Conjunto")
            resultado.add(v)
        return frozenset(resultado)
    if nome == "Grade":
        dados = _yaml_mapa_campos(
            no, ["largura", "altura", "itens"], caminho, tipo)
        largura = _de_yaml_no(dados["largura"], T("Inteiro"),
                              modulo, caminho + ".largura",
                              prof + 1)
        altura = _de_yaml_no(dados["altura"], T("Inteiro"),
                             modulo, caminho + ".altura", prof + 1)
        _espera_no(dados["itens"], "lista", tipo,
                   caminho + ".itens")
        if largura < 0 or altura < 0 or \
                len(dados["itens"][1]) != largura * altura:
            _falha_dado("TipoDiferente",
                        f"{caminho}: itens não fecham largura × "
                        "altura da Grade")
        return GradeValor(largura, altura, tuple(
            _de_yaml_no(v, tipo[1], modulo,
                        f"{caminho}.itens[{i}]", prof + 1)
            for i, v in enumerate(dados["itens"][1])))
    if nome == "Mapa":
        _espera_no(no, "mapa", tipo, caminho)
        return {_chave_mapa_de_texto(chave, tipo[1], modulo,
                                     caminho): _de_yaml_no(
                    conteudo, tipo[2], modulo,
                    caminho + "." + chave, prof + 1)
                for chave, conteudo in no[1]}
    if nome in ("Ponto", "Vetor", "Ponto3", "Vetor3", "Intervalo"):
        if nome == "Intervalo":
            campos = ["início", "fim", "passo"]
            dados = _yaml_mapa_campos(no, campos, caminho, tipo)
            return IntervaloValor(*[
                _de_yaml_no(dados[c], T("Inteiro"), modulo,
                            caminho + "." + c, prof + 1)
                for c in campos])
        eixos = ["x", "y"] + (["z"] if nome.endswith("3") else [])
        dados = _yaml_mapa_campos(no, eixos, caminho, tipo)
        classe = {"Ponto": PontoValor, "Vetor": VetorValor,
                  "Ponto3": Ponto3Valor,
                  "Vetor3": Vetor3Valor}[nome]
        return classe(*[_de_yaml_no(dados[e], T("Flutuante"),
                                   modulo, caminho + "." + e,
                                   prof + 1) for e in eixos])
    texto, citado = _yaml_texto_escalar(no, tipo, caminho) \
        if nome != "Unidade" else (None, False)
    if nome == "Texto":
        return texto
    if nome == "Unidade":
        if no[0] != "nulo":
            _falha_dado("TipoDiferente",
                        f"{caminho}: esperado Unidade (~)")
        return UNIDADE
    if citado:
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado {nome_tipo(tipo)} sem "
                    f"aspas, encontrado texto {texto!r}")
    if nome == "Lógico":
        if texto == "true":
            return True
        if texto == "false":
            return False
        _falha_dado("TipoDiferente",
                    f"{caminho}: esperado Lógico true/false, "
                    f"encontrado {texto!r} (on/sim não viram "
                    "lógico: quem decide é o esquema)")
    if nome in ("Inteiro", "Duração"):
        return _analisa_inteiro_texto(texto, caminho, nome)
    if nome == "Decimal":
        return _analisa_decimal_texto(texto, caminho)
    if nome == "Flutuante":
        return _analisa_flutuante_texto(texto, caminho)
    if nome == "Octetos":
        return _analisa_octetos_texto(texto, caminho)
    if nome == "Data":
        return _analisa_data(texto, caminho)
    if nome == "Cor":
        return _analisa_cor_texto(texto, caminho)
    _falha_dado("TipoDiferente",
                f"{caminho}: {nome_tipo(tipo)} sem representação "
                "YAML (seção 7.17)")

def _analisa_yaml(texto, tipo, modulo):
    return _de_yaml_no(_LeitorYaml(texto).documento(), tipo,
                       modulo)

def _codifica_dado(valor, tipo, modulo, formato):
    try:
        if formato == "json":
            return certo(_json_de(valor, tipo, modulo))
        if formato == "xml":
            return certo(_xml_de(valor, tipo, modulo))
        return certo(_yaml_de(valor, tipo, modulo))
    except _DadoFalha as f:
        return erro_v(variante("ErroDeDado", f.variante, f.detalhe))

def _decodifica_dado(texto, tipo, modulo, formato):
    try:
        if formato == "json":
            valor = _de_json_no(_analisa_json(texto), tipo, modulo)
        elif formato == "xml":
            valor = _analisa_xml(texto, tipo, modulo)
        else:
            valor = _analisa_yaml(texto, tipo, modulo)
        return certo(valor)
    except _DadoFalha as f:
        return erro_v(variante("ErroDeDado", f.variante, f.detalhe))

# ---- consulta tipada estilo GraphQL ----
class _ConsultaFalha(Exception):
    def __init__(self, variante, detalhe):
        self.variante, self.detalhe = variante, detalhe

def _falha_consulta(variante, detalhe):
    raise _ConsultaFalha(variante, detalhe)

def _analisa_consulta(texto):
    pos = [0]
    def falha(detalhe):
        _falha_consulta("FormatoInválido",
                        f"consulta inválida na posição "
                        f"{pos[0] + 1}: {detalhe}")
    def espacos():
        while pos[0] < len(texto):
            if texto[pos[0]] in " \t\n\r,":
                pos[0] += 1
            elif texto[pos[0]] == "#":
                while pos[0] < len(texto) and \
                        texto[pos[0]] != "\n":
                    pos[0] += 1
            else:
                return
    def nome_consulta():
        espacos()
        m = re.match(r"[^\W\d]\w*", texto[pos[0]:], re.UNICODE)
        if not m:
            falha("esperado nome de campo")
        pos[0] += len(m.group(0))
        return m.group(0)
    def selecoes(prof):
        _confere_prof_consulta(prof)
        espacos()
        com_chaves = pos[0] < len(texto) and texto[pos[0]] == "{"
        if com_chaves:
            pos[0] += 1
        resultado = []
        while True:
            espacos()
            if pos[0] >= len(texto):
                if com_chaves:
                    falha("seleção sem fechamento '}'")
                return resultado
            if texto[pos[0]] == "}":
                if not com_chaves:
                    falha("'}' sem abertura")
                pos[0] += 1
                return resultado
            resultado.append(campo(prof + 1))
    def _confere_prof_consulta(prof):
        if prof > 64:
            falha("aninhamento de consulta além de 64 níveis")
    def campo(prof):
        espacos()
        if texto.startswith("...", pos[0]):
            pos[0] += 3
            palavra = nome_consulta()
            if palavra != "quando":
                falha("fragmento é '... quando Construtor { ... }'")
            construtor = nome_consulta()
            filhos = selecoes(prof + 1)
            if not filhos:
                falha("fragmento quando sem seleção")
            return ConsultaValor(filhos=filhos, quando=construtor)
        primeiro = nome_consulta()
        apelido = ""
        espacos()
        if pos[0] < len(texto) and texto[pos[0]] == ":":
            pos[0] += 1
            apelido, primeiro = primeiro, nome_consulta()
        argumentos = []
        espacos()
        if pos[0] < len(texto) and texto[pos[0]] == "(":
            pos[0] += 1
            while True:
                espacos()
                if pos[0] < len(texto) and texto[pos[0]] == ")":
                    pos[0] += 1
                    break
                nome_arg = nome_consulta()
                espacos()
                if pos[0] >= len(texto) or texto[pos[0]] != ":":
                    falha("esperado ':' em argumento")
                pos[0] += 1
                argumentos.append((nome_arg, valor_arg()))
        filhos = []
        espacos()
        if pos[0] < len(texto) and texto[pos[0]] == "{":
            filhos = selecoes(prof + 1)
            if not filhos:
                falha("subseleção vazia")
        return ConsultaValor(primeiro, apelido, argumentos, filhos)
    def valor_arg():
        espacos()
        if pos[0] >= len(texto):
            falha("argumento sem valor")
        c = texto[pos[0]]
        if c == "$":
            pos[0] += 1
            return ("variável", nome_consulta())
        if c == '"':
            try:
                valor, fim = json.JSONDecoder().raw_decode(
                    texto[pos[0]:])
            except ValueError:
                falha("texto de argumento inválido")
            pos[0] += fim
            return ("texto", valor)
        m = re.match(r"-?\d+", texto[pos[0]:])
        if m:
            pos[0] += len(m.group(0))
            return ("inteiro", int(m.group(0)))
        palavra = nome_consulta()
        if palavra in ("verdadeiro", "true"):
            return ("lógico", True)
        if palavra in ("falso", "false"):
            return ("lógico", False)
        falha(f"valor de argumento não aceito: {palavra!r} "
              "(inteiro, texto, lógico ou $variável)")
    espacos()
    if texto.startswith("consulta", pos[0]) and \
            not re.match(r"\w", texto[pos[0] + 8:pos[0] + 9]):
        pos[0] += 8
        espacos()
        if pos[0] < len(texto) and texto[pos[0]] != "{":
            nome_consulta()  # nome da operação, não muda a seleção
        espacos()
        if pos[0] < len(texto) and texto[pos[0]] == "(":
            falha("definição de variável fora desta fatia; "
                  "variável entra por consultar_com_variáveis")
    resultado = selecoes(0)
    espacos()
    if pos[0] != len(texto):
        falha("conteúdo depois da consulta")
    if not resultado:
        falha("consulta vazia")
    return resultado

def _desembrulha_consulta(tipo):
    while tipo[0] in ("Opcional", "Lista"):
        tipo = tipo[1]
    return tipo

def _composto_consulta(tipo, modulo):
    alvo = _desembrulha_consulta(tipo)
    if alvo[0] != "usuario":
        return False
    corpo = _corpo_tipo_modulo(modulo, alvo[1])
    return corpo is not None and corpo[0] in ("registro",
                                              "variantes")

def _argumento_inteiro(selecao, nome, variaveis, caminho):
    for nome_arg, (tipo_arg, valor) in selecao.argumentos:
        if nome_arg != nome:
            continue
        if tipo_arg == "variável":
            if valor not in variaveis:
                _falha_consulta(
                    "ArgumentoInválido",
                    f"{caminho}: variável ${valor} não foi "
                    "entregue em consultar_com_variáveis")
            valor = variaveis[valor]
        elif tipo_arg != "inteiro":
            _falha_consulta(
                "ArgumentoInválido",
                f"{caminho}: argumento {nome} é Inteiro")
        if valor < 0:
            _falha_consulta(
                "ArgumentoInválido",
                f"{caminho}: argumento {nome} não é negativo")
        return valor
    return None

def _confere_argumentos(selecao, permitidos, caminho):
    for nome_arg, _valor in selecao.argumentos:
        if nome_arg not in permitidos:
            _falha_consulta(
                "ArgumentoDesconhecido",
                f"{caminho}: argumento {nome_arg!r} não existe "
                "neste campo" +
                (f" (permitidos: {', '.join(permitidos)})"
                 if permitidos else ""))

def _resolve_consulta(valor, tipo, selecoes, modulo, variaveis,
                      caminho="$", prof=0):
    """JSON da resposta (texto) só com o selecionado."""
    if prof > 64:
        _falha_consulta("FormatoInválido",
                        f"{caminho}: consulta profunda demais")
    if tipo[0] == "Opcional":
        if valor[2] == "Nenhum":
            return "null"
        return _resolve_consulta(valor[3][0], tipo[1], selecoes,
                                 modulo, variaveis, caminho,
                                 prof + 1)
    if tipo[0] == "Lista":
        itens = list(valor)
        return "[" + ",".join(
            _resolve_consulta(item, tipo[1], selecoes, modulo,
                              variaveis, f"{caminho}[{i}]",
                              prof + 1)
            for i, item in enumerate(itens)) + "]"
    if tipo[0] != "usuario":
        _falha_consulta("SeleçãoIndevida",
                        f"{caminho}: seleção sobre "
                        f"{nome_tipo(tipo)} não é registro/"
                        "variante")
    corpo = _corpo_tipo_modulo(modulo, tipo[1])
    if corpo[0] == "distinto":
        return _resolve_consulta(
            valor[2], _tipo_ref_simples(corpo[1]), selecoes,
            modulo, variaveis, caminho, prof + 1)
    partes, chaves = [], set()
    def acrescenta(chave, json_texto):
        if chave in chaves:
            _falha_consulta(
                "FormatoInválido",
                f"{caminho}: campo repetido na seleção: {chave!r} "
                "(use apelido para repetir)")
        chaves.add(chave)
        partes.append(json.dumps(chave, ensure_ascii=False) +
                      ":" + json_texto)
    if corpo[0] == "registro":
        campos = dict(_campos_de(modulo, tipo[1]))
        for selecao in selecoes:
            if selecao.quando:
                _falha_consulta(
                    "SeleçãoIndevida",
                    f"{caminho}: fragmento quando é sobre "
                    f"variante, não sobre registro {tipo[1]}")
            chave = selecao.apelido or selecao.nome
            if selecao.nome == "__tipo":
                _confere_argumentos(selecao, (), caminho)
                if selecao.filhos:
                    _falha_consulta("SeleçãoIndevida",
                                    f"{caminho}.__tipo: campo "
                                    "escalar sem subseleção")
                acrescenta(chave, json.dumps(tipo[1],
                                             ensure_ascii=False))
                continue
            if selecao.nome not in campos:
                _falha_consulta(
                    "CampoDesconhecido",
                    f"{caminho}.{selecao.nome}: campo não existe "
                    f"em {tipo[1]} (campos: "
                    f"{', '.join(campos)})")
            tipo_campo = campos[selecao.nome]
            valor_campo = valor[2][selecao.nome]
            caminho_campo = caminho + "." + selecao.nome
            if _composto_consulta(tipo_campo, modulo):
                if not selecao.filhos:
                    _falha_consulta(
                        "SeleçãoAusente",
                        f"{caminho_campo}: {nome_tipo(tipo_campo)} "
                        "pede subseleção { ... }")
                if tipo_campo[0] == "Lista" or \
                        (tipo_campo[0] == "Opcional" and
                         tipo_campo[1][0] == "Lista"):
                    _confere_argumentos(
                        selecao, ("limite", "deslocamento"),
                        caminho_campo)
                    limite = _argumento_inteiro(
                        selecao, "limite", variaveis, caminho_campo)
                    deslocamento = _argumento_inteiro(
                        selecao, "deslocamento", variaveis,
                        caminho_campo) or 0
                    if tipo_campo[0] == "Lista":
                        itens = list(valor_campo)[deslocamento:]
                        if limite is not None:
                            itens = itens[:limite]
                        valor_campo = tuple(itens)
                    elif valor_campo[2] == "Algum":
                        itens = list(
                            valor_campo[3][0])[deslocamento:]
                        if limite is not None:
                            itens = itens[:limite]
                        valor_campo = algum(tuple(itens))
                else:
                    _confere_argumentos(selecao, (), caminho_campo)
                acrescenta(chave, _resolve_consulta(
                    valor_campo, tipo_campo, selecao.filhos,
                    modulo, variaveis, caminho_campo, prof + 1))
            else:
                _confere_argumentos(selecao, (), caminho_campo)
                if selecao.filhos:
                    _falha_consulta(
                        "SeleçãoIndevida",
                        f"{caminho_campo}: {nome_tipo(tipo_campo)} "
                        "é folha, sem subseleção")
                try:
                    acrescenta(chave, _json_de(
                        valor_campo, tipo_campo, modulo,
                        caminho_campo))
                except _DadoFalha as f:
                    _falha_consulta("SeleçãoIndevida", f.detalhe)
        return "{" + ",".join(partes) + "}"
    # variantes: construtor, valores e fragmento quando
    variantes = _variantes_de(modulo, tipo[1])
    for selecao in selecoes:
        if selecao.quando:
            if selecao.quando not in variantes:
                _falha_consulta(
                    "ConstrutorDesconhecido",
                    f"{caminho}: construtor {selecao.quando!r} "
                    f"não existe em {tipo[1]}")
            if valor[2] != selecao.quando:
                continue
            tipos = variantes[selecao.quando]
            if len(tipos) == 1 and \
                    _composto_consulta(tipos[0], modulo):
                dentro = _resolve_consulta(
                    valor[3][0], tipos[0], selecao.filhos, modulo,
                    variaveis, caminho, prof + 1)
                # funde os campos do fragmento na resposta
                for par in _pares_json_resposta(dentro):
                    acrescenta(par[0], par[1])
            elif len(selecao.filhos) == 1 and \
                    selecao.filhos[0].nome in ("valor", "valores") \
                    and not selecao.filhos[0].filhos:
                folha = selecao.filhos[0]
                _confere_argumentos(folha, (), caminho)
                if folha.nome == "valor" and len(tipos) == 1:
                    texto_json = _json_de(valor[3][0], tipos[0],
                                          modulo, caminho)
                elif folha.nome == "valores":
                    texto_json = "[" + ",".join(
                        _json_de(v, t, modulo, caminho)
                        for v, t in zip(valor[3], tipos)) + "]"
                else:
                    _falha_consulta(
                        "SeleçãoIndevida",
                        f"{caminho}: {selecao.quando} tem "
                        f"{len(tipos)} valor(es); selecione "
                        "valores")
                acrescenta(folha.apelido or folha.nome, texto_json)
            else:
                _falha_consulta(
                    "SeleçãoIndevida",
                    f"{caminho}: fragmento quando "
                    f"{selecao.quando} seleciona os campos do "
                    "conteúdo registro ou a folha valor/valores")
            continue
        chave = selecao.apelido or selecao.nome
        _confere_argumentos(selecao, (), caminho)
        if selecao.filhos:
            _falha_consulta(
                "SeleçãoIndevida",
                f"{caminho}.{selecao.nome}: folha de variante "
                "sem subseleção (use ... quando Construtor)")
        if selecao.nome == "__tipo":
            acrescenta(chave, json.dumps(tipo[1],
                                         ensure_ascii=False))
        elif selecao.nome == "construtor":
            acrescenta(chave, json.dumps(valor[2],
                                         ensure_ascii=False))
        elif selecao.nome == "valores":
            tipos = variantes[valor[2]]
            acrescenta(chave, "[" + ",".join(
                _json_de(v, t, modulo, caminho)
                for v, t in zip(valor[3], tipos)) + "]")
        else:
            _falha_consulta(
                "CampoDesconhecido",
                f"{caminho}.{selecao.nome}: variante {tipo[1]} "
                "seleciona construtor, valores ou ... quando "
                "Construtor { ... }")
    return "{" + ",".join(partes) + "}"

def _pares_json_resposta(texto_json):
    no = _analisa_json(texto_json)
    # reconstrói cada valor como JSON canônico pelo nó analisado
    def escreve(no):
        if no[0] == "objeto":
            return "{" + ",".join(
                json.dumps(c, ensure_ascii=False) + ":" +
                escreve(v) for c, v in no[1]) + "}"
        if no[0] == "lista":
            return "[" + ",".join(escreve(v) for v in no[1]) + "]"
        if no[0] == "texto":
            return json.dumps(no[1], ensure_ascii=False)
        if no[0] == "número":
            return no[1]
        if no[0] == "lógico":
            return "true" if no[1] else "false"
        return "null"
    return [(chave, escreve(conteudo)) for chave, conteudo in no[1]]

def _executa_consulta(valor, tipo, selecoes, modulo,
                      variaveis=None):
    try:
        return certo(_resolve_consulta(
            valor, tipo, selecoes, modulo, variaveis or {}))
    except _ConsultaFalha as f:
        return erro_v(variante("ErroDeConsulta", f.variante,
                               f.detalhe))
    except _DadoFalha as f:
        return erro_v(variante("ErroDeConsulta",
                               "SeleçãoIndevida", f.detalhe))


# ---------------- serviço e API (fatia serviço, 7.18) ----------
# RotaDoServiço/pedido/resposta como dado em português; rotear é puro
# (ServiçoDeRede.atender, testável sem soquete) e só a capacidade
# Servidor abre porta. HTTP é saída/entrada do hospedeiro, nunca
# texto montado na mão pelo programa.
class PedidoValor:
    __slots__ = ("metodo", "caminho", "corpo", "consulta",
                 "cabecalhos", "parametros")
    def __init__(self, metodo, caminho, corpo="", consulta=None,
                 cabecalhos=None, parametros=None):
        self.metodo, self.caminho = str(metodo), str(caminho)
        self.corpo = str(corpo)
        self.consulta = dict(consulta or {})
        self.cabecalhos = {str(k).lower(): str(v) for k, v in
                           (cabecalhos or {}).items()}
        self.parametros = dict(parametros or {})
    def _copia(self, **mudancas):
        dados = {"metodo": self.metodo, "caminho": self.caminho,
                 "corpo": self.corpo, "consulta": self.consulta,
                 "cabecalhos": self.cabecalhos,
                 "parametros": self.parametros}
        dados.update(mudancas)
        return PedidoValor(**dados)
    def __eq__(self, outro):
        return isinstance(outro, PedidoValor) and \
            (self.metodo, self.caminho, self.corpo, self.consulta,
             self.cabecalhos, self.parametros) == \
            (outro.metodo, outro.caminho, outro.corpo,
             outro.consulta, outro.cabecalhos, outro.parametros)
    def __hash__(self):
        return hash(("PedidoDoServiço", self.metodo, self.caminho,
                     self.corpo))

class RespostaValor:
    __slots__ = ("estado", "corpo", "tipo_conteudo", "cabecalhos")
    def __init__(self, estado, corpo, tipo_conteudo,
                 cabecalhos=()):
        self.estado = max(100, min(599, int(estado)))
        self.corpo, self.tipo_conteudo = str(corpo), tipo_conteudo
        self.cabecalhos = tuple(cabecalhos)
    def com_cabecalho(self, nome, valor):
        limpo = lambda t: str(t).replace("\r", "").replace("\n", "")
        return RespostaValor(
            self.estado, self.corpo, self.tipo_conteudo,
            self.cabecalhos + ((limpo(nome), limpo(valor)),))
    def __eq__(self, outro):
        return isinstance(outro, RespostaValor) and \
            (self.estado, self.corpo, self.tipo_conteudo,
             self.cabecalhos) == (outro.estado, outro.corpo,
                                  outro.tipo_conteudo,
                                  outro.cabecalhos)
    def __hash__(self):
        return hash(("RespostaDoServiço", self.estado, self.corpo,
                     self.tipo_conteudo, self.cabecalhos))

def _resposta_erro_json(estado, mensagem):
    return RespostaValor(
        estado,
        json.dumps({"erro": mensagem}, ensure_ascii=False,
                   separators=(",", ":")),
        "application/json; charset=utf-8")

class RotaValor:
    __slots__ = ("metodo", "caminho", "tratador")
    def __init__(self, metodo, caminho, tratador):
        self.metodo, self.caminho = str(metodo), str(caminho)
        self.tratador = tratador
    def __eq__(self, outro):
        return isinstance(outro, RotaValor) and \
            (self.metodo, self.caminho) == (outro.metodo,
                                            outro.caminho) and \
            self.tratador is outro.tratador
    def __hash__(self):
        return hash(("RotaDoServiço", self.metodo, self.caminho))

class ServicoValor:
    # rotas puras (7.18) ou, no projeto 2 (7.22), banco imutável
    # trocado a cada pedido pelo tratador puro: o hospedeiro guarda
    # só a referência atual, a história mora no valor do banco.
    __slots__ = ("rotas", "banco", "tratador_banco")
    def __init__(self, rotas, banco=None, tratador_banco=None):
        self.rotas = tuple(rotas)
        self.banco = banco
        self.tratador_banco = tratador_banco
    def __eq__(self, outro):
        return isinstance(outro, ServicoValor) and \
            self.rotas == outro.rotas and \
            self.banco == outro.banco and \
            self.tratador_banco is outro.tratador_banco
    def __hash__(self):
        return hash(("ServiçoDeRede", self.rotas))

class BancoVersionadoValor:
    """Banco versionado (7.22): cada versão guarda pai, mensagem
    e só a diferença (chave -> valor, None = apagada). Ramo novo
    compartilha toda a história do pai sem copiar dado; viagem no
    tempo é ler qualquer versão pelo caminho de pais."""
    __slots__ = ("versoes",)
    def __init__(self, versoes=None):
        self.versoes = versoes if versoes is not None else \
            ((-1, "versão inicial", {}),)
    def _existe(self, versao):
        return isinstance(versao, int) and \
            0 <= versao < len(self.versoes)
    def _erro(self, versao):
        return erro_v(variante("ErroDeBanco",
                               "VersãoDesconhecida", versao))
    def gravar(self, pai, chave, valor, mensagem):
        if not self._existe(pai):
            return self._erro(pai)
        return certo(BancoVersionadoValor(
            self.versoes + ((pai, mensagem, {chave: valor}),)))
    def apagar(self, pai, chave, mensagem):
        if not self._existe(pai):
            return self._erro(pai)
        return certo(BancoVersionadoValor(
            self.versoes + ((pai, mensagem, {chave: None}),)))
    def obter(self, versao, chave):
        if not self._existe(versao):
            return self._erro(versao)
        atual = versao
        while atual >= 0:
            pai, _msg, diferenca = self.versoes[atual]
            if chave in diferenca:
                valor = diferenca[chave]
                return certo(algum(valor) if valor is not None
                             else NENHUM)
            atual = pai
        return certo(NENHUM)
    def instantaneo(self, versao):
        if not self._existe(versao):
            return self._erro(versao)
        cadeia, atual = [], versao
        while atual >= 0:
            cadeia.append(atual)
            atual = self.versoes[atual][0]
        dados = {}
        for numero in reversed(cadeia):
            for chave, valor in self.versoes[numero][2].items():
                if valor is None:
                    dados.pop(chave, None)
                else:
                    dados[chave] = valor
        return certo(dados)
    def historico(self, versao):
        if not self._existe(versao):
            return self._erro(versao)
        cadeia, atual = [], versao
        while atual >= 0:
            cadeia.append(atual)
            atual = self.versoes[atual][0]
        return certo(tuple(reversed(cadeia)))
    def __eq__(self, outro):
        return isinstance(outro, BancoVersionadoValor) and \
            self.versoes == outro.versoes
    def __hash__(self):
        return hash(("BancoVersionado", len(self.versoes)))

class CaixaDeAreiaValor:
    """Sandbox de agente (7.23): política como dado imutável.
    Nasce fechada (Diário e Argumentos); hospedeiro abre nome a
    nome. Estrangeiras e Servidor nunca entram: código de agente
    não carrega biblioteca nativa nem abre porta. Quem executa é
    o hospedeiro MCP, conferindo o manifesto da assinatura
    contra esta política antes de rodar."""
    __slots__ = ("permitidas", "tempo_maximo", "saida_maxima")
    PROIBIDAS = ("Estrangeiras", "Servidor")
    def __init__(self, permitidas=("Diário", "Argumentos"),
                 tempo_maximo=5, saida_maxima=200000):
        self.permitidas = tuple(dict.fromkeys(permitidas))
        self.tempo_maximo = tempo_maximo
        self.saida_maxima = saida_maxima
    def _erro(self, variante_nome, detalhe):
        return erro_v(variante("ErroDeAgente", variante_nome,
                               detalhe))
    def validar_nome(self, nome):
        if nome not in CAPACIDADES:
            return self._erro("CapacidadeDesconhecida", nome)
        if nome in self.PROIBIDAS:
            return self._erro("CapacidadeProibida", nome)
        return None
    def permitir(self, nome):
        erro = self.validar_nome(nome)
        if erro is not None:
            return erro
        return certo(CaixaDeAreiaValor(
            self.permitidas + (nome,), self.tempo_maximo,
            self.saida_maxima))
    def com_tempo_maximo(self, segundos):
        if not 1 <= segundos <= 30:
            return self._erro("LimiteInválido",
                              "tempo_máximo fora de 1 a 30 segundos: "
                              + str(segundos))
        return certo(CaixaDeAreiaValor(
            self.permitidas, segundos, self.saida_maxima))
    def com_saida_maxima(self, caracteres):
        if not 1000 <= caracteres <= 1000000:
            return self._erro("LimiteInválido",
                              "saída_máxima fora de 1000 a "
                              "1000000 caracteres: "
                              + str(caracteres))
        return certo(CaixaDeAreiaValor(
            self.permitidas, self.tempo_maximo, caracteres))
    def __eq__(self, outro):
        return isinstance(outro, CaixaDeAreiaValor) and \
            self.permitidas == outro.permitidas and \
            self.tempo_maximo == outro.tempo_maximo and \
            self.saida_maxima == outro.saida_maxima
    def __hash__(self):
        return hash(("CaixaDeAreia", self.permitidas,
                     self.tempo_maximo, self.saida_maxima))

class RespostaBancoValor:
    __slots__ = ("banco", "resposta")
    def __init__(self, banco, resposta):
        self.banco, self.resposta = banco, resposta
    def __eq__(self, outro):
        return isinstance(outro, RespostaBancoValor) and \
            self.banco == outro.banco and \
            self.resposta == outro.resposta
    def __hash__(self):
        return hash(("RespostaDoBanco", self.resposta))

class SomValor:
    """Som procedural (7.25): amostras mono imutáveis em
    Flutuante, taxa fixa de 44100 Hz. Síntese é conta pura —
    oscilador, harmônicos, ruído com semente, grãos (partículas
    sonoras), envelope ADSR, filtro de um polo, eco e
    reverberação por pentes — sem biblioteca externa e sem
    capacidade: escrever o WAV é EscritaDeArquivos de quem
    chama, tocar é do hospedeiro/navegador."""
    __slots__ = ("amostras", "taxa")
    TAXA = 44100
    def __init__(self, amostras, taxa=44100):
        self.amostras = tuple(amostras)
        self.taxa = taxa
    def _erro(self, variante_nome, detalhe):
        return erro_v(variante("ErroDeSom", variante_nome,
                               detalhe))
    @staticmethod
    def _duracao_valida(duracao):
        return isinstance(duracao, (int, float)) and \
            math.isfinite(duracao) and 0 < duracao <= 120
    @classmethod
    def _quantidade(cls, duracao):
        return max(1, int(round(duracao * cls.TAXA)))
    @classmethod
    def silencio(cls, duracao):
        if not cls._duracao_valida(duracao):
            return cls._erro_estatico(
                "duração fora de 0 a 120 segundos: "
                + repr(duracao))
        return certo(cls([0.0] * cls._quantidade(duracao)))
    @staticmethod
    def _erro_estatico(detalhe):
        return erro_v(variante("ErroDeSom",
                               "ParâmetroInválido", detalhe))
    @classmethod
    def tom(cls, frequencia, duracao, forma):
        if not cls._duracao_valida(duracao):
            return cls._erro_estatico(
                "duração fora de 0 a 120 segundos: "
                + repr(duracao))
        if not (isinstance(frequencia, (int, float)) and
                math.isfinite(frequencia) and
                20 <= frequencia < cls.TAXA / 2):
            return cls._erro_estatico(
                "frequência fora de 20 Hz a Nyquist: "
                + repr(frequencia))
        forma = sem_acento(str(forma).strip().lower())
        if forma not in ("senoidal", "triangular",
                         "quadrada", "serra"):
            return erro_v(variante(
                "ErroDeSom", "FormaDesconhecida",
                "forma de onda desconhecida: " + str(forma)
                + " (senoidal, triangular, quadrada, serra)"))
        n = cls._quantidade(duracao)
        amostras = []
        for i in range(n):
            fase = (frequencia * i / cls.TAXA) % 1.0
            if forma == "senoidal":
                valor = math.sin(2 * math.pi * fase)
            elif forma == "triangular":
                valor = 4 * abs(fase - 0.5) - 1
            elif forma == "quadrada":
                valor = 1.0 if fase < 0.5 else -1.0
            else:
                valor = 2 * fase - 1
            # clique de borda não é música: fade curto nas pontas
            borda = min(i, n - 1 - i, 64) / 64
            amostras.append(0.8 * valor * borda)
        return certo(cls(amostras))
    @classmethod
    def _frequencia_nota(cls, nome):
        texto = sem_acento(str(nome).strip().lower())
        if texto in ("pausa", "silencio"):
            return 0.0
        bases = {"do": 0, "re": 2, "mi": 4, "fa": 5,
                 "sol": 7, "la": 9, "si": 11}
        oitava = 4
        if texto and texto[-1].isdigit():
            oitava = int(texto[-1])
            texto = texto[:-1]
        ajuste = 0
        for sufixo, delta in (("sustenido", 1), ("bemol", -1),
                              ("#", 1), ("b", -1)):
            if texto.endswith(sufixo) and \
                    texto[:-len(sufixo)] in bases:
                ajuste = delta
                texto = texto[:-len(sufixo)]
                break
        if texto not in bases or not 0 <= oitava <= 8:
            return None
        midi = 12 * (oitava + 1) + bases[texto] + ajuste
        return 440.0 * 2 ** ((midi - 69) / 12)
    @classmethod
    def nota(cls, nome, duracao):
        if not cls._duracao_valida(duracao):
            return cls._erro_estatico(
                "duração fora de 0 a 120 segundos: "
                + repr(duracao))
        frequencia = cls._frequencia_nota(nome)
        if frequencia is None:
            return erro_v(variante(
                "ErroDeSom", "NotaDesconhecida",
                "nota desconhecida: " + str(nome)
                + " (dó ré mi fá sol lá si, sustenido/bemol, "
                + "oitava 0-8, ou pausa)"))
        n = cls._quantidade(duracao)
        if frequencia == 0:
            return certo(cls([0.0] * n))
        amostras = []
        for i in range(n):
            t = i / cls.TAXA
            # timbre de corda dedilhada: harmônicos que apagam
            valor = 0.0
            for harmonico, peso in ((1, 1.0), (2, 0.45),
                                    (3, 0.22), (4, 0.10),
                                    (5, 0.05)):
                valor += peso * math.sin(
                    2 * math.pi * frequencia * harmonico * t) \
                    * math.exp(-t * (1.2 + harmonico))
            ataque = min(1.0, i / (0.008 * cls.TAXA))
            soltura = min(1.0, (n - i) / (0.03 * cls.TAXA))
            amostras.append(0.62 * valor * ataque * soltura)
        return certo(cls(amostras))
    @classmethod
    def ruido(cls, duracao, semente):
        if not cls._duracao_valida(duracao):
            return cls._erro_estatico(
                "duração fora de 0 a 120 segundos: "
                + repr(duracao))
        estado = (int(semente) * 2654435761 + 1013904223) \
            & 0xFFFFFFFF
        amostras, anterior = [], 0.0
        for _ in range(cls._quantidade(duracao)):
            estado = (estado * 1664525 + 1013904223) \
                & 0xFFFFFFFF
            branco = estado / 0x80000000 - 1.0
            # rosa aproximado: integra e vaza, sem estourar
            anterior = 0.92 * anterior + 0.08 * branco
            amostras.append(max(-0.9, min(0.9, anterior * 3)))
        return certo(cls(amostras))
    @classmethod
    def melodia(cls, notas, andamento):
        if not notas or len(notas) > 512:
            return cls._erro_estatico(
                "melodia precisa de 1 a 512 notas")
        if not 20 <= andamento <= 300:
            return cls._erro_estatico(
                "andamento fora de 20 a 300 batidas por minuto: "
                + repr(andamento))
        duracao_nota = 60.0 / andamento
        amostras = []
        for nome in notas:
            parte = cls.nota(nome, duracao_nota)
            if parte[2] == "Erro":
                return parte
            amostras.extend(parte[3][0].amostras)
        return certo(cls(amostras))
    @classmethod
    def graos(cls, duracao, semente):
        """Motor de partículas sonoras: grãos senoidais curtos
        em alturas pentatônicas, nascimento determinístico."""
        if not cls._duracao_valida(duracao):
            return cls._erro_estatico(
                "duração fora de 0 a 120 segundos: "
                + repr(duracao))
        n = cls._quantidade(duracao)
        amostras = [0.0] * n
        estado = (int(semente) * 2246822519 + 3266489917) \
            & 0xFFFFFFFF
        def sorteia():
            nonlocal estado
            estado = (estado * 1664525 + 1013904223) \
                & 0xFFFFFFFF
            return estado / 0x100000000
        escala = [220.0, 261.63, 293.66, 329.63, 392.0,
                  440.0, 523.25, 587.33, 659.25, 783.99]
        quantidade = max(8, int(duracao * 36))
        for _ in range(quantidade):
            inicio = int(sorteia() * max(1, n - 1))
            comprimento = int((0.03 + sorteia() * 0.14)
                              * cls.TAXA)
            frequencia = escala[int(sorteia() * len(escala)) \
                                % len(escala)]
            ganho = 0.10 + sorteia() * 0.22
            for j in range(comprimento):
                posicao = inicio + j
                if posicao >= n:
                    break
                janela = math.sin(math.pi * j / comprimento)
                amostras[posicao] += ganho * janela * math.sin(
                    2 * math.pi * frequencia * j / cls.TAXA)
        return certo(cls(amostras))
    def pico(self):
        return max((abs(a) for a in self.amostras),
                   default=0.0)
    def energia(self):
        if not self.amostras:
            return 0.0
        return math.sqrt(sum(a * a for a in self.amostras)
                         / len(self.amostras))
    def com_ganho(self, ganho):
        if not (isinstance(ganho, (int, float)) and
                math.isfinite(ganho) and 0 <= ganho <= 4):
            return self._erro("ParâmetroInválido",
                              "ganho fora de 0 a 4: "
                              + repr(ganho))
        return certo(SomValor([a * ganho
                               for a in self.amostras],
                              self.taxa))
    def normalizar(self):
        pico = self.pico()
        if pico == 0:
            return self
        fator = 0.89 / pico
        return SomValor([a * fator for a in self.amostras],
                        self.taxa)
    def _mesma_taxa(self, outro):
        if self.taxa != outro.taxa:
            return self._erro("TaxaDiferente",
                              "taxas diferentes: "
                              + str(self.taxa) + " e "
                              + str(outro.taxa))
        return None
    def misturar(self, outro):
        erro = self._mesma_taxa(outro)
        if erro is not None:
            return erro
        n = max(len(self.amostras), len(outro.amostras))
        return certo(SomValor([
            (self.amostras[i] if i < len(self.amostras)
             else 0.0) +
            (outro.amostras[i] if i < len(outro.amostras)
             else 0.0) for i in range(n)], self.taxa))
    def acrescentar(self, outro):
        erro = self._mesma_taxa(outro)
        if erro is not None:
            return erro
        return certo(SomValor(self.amostras + outro.amostras,
                              self.taxa))
    def com_envelope(self, ataque, decaimento, sustentacao,
                     soltura):
        tempos = (ataque, decaimento, soltura)
        if any(not math.isfinite(t) or t < 0 for t in tempos) \
                or not 0 <= sustentacao <= 1 \
                or sum(tempos) > len(self.amostras) / self.taxa:
            return self._erro(
                "ParâmetroInválido",
                "envelope inválido: tempos não negativos, "
                "sustentação 0 a 1 e soma dentro da duração")
        n = len(self.amostras)
        a = int(ataque * self.taxa)
        d = int(decaimento * self.taxa)
        r = int(soltura * self.taxa)
        amostras = []
        for i, valor in enumerate(self.amostras):
            if i < a:
                nivel = i / a if a else 1.0
            elif i < a + d:
                nivel = 1 - (1 - sustentacao) * \
                    ((i - a) / d if d else 1.0)
            elif i >= n - r:
                nivel = sustentacao * \
                    ((n - i) / r if r else 0.0)
            else:
                nivel = sustentacao
            amostras.append(valor * nivel)
        return certo(SomValor(amostras, self.taxa))
    def _filtro(self, corte, passa_baixas):
        if not (isinstance(corte, (int, float)) and
                math.isfinite(corte) and
                20 <= corte < self.taxa / 2):
            return self._erro("ParâmetroInválido",
                              "corte fora de 20 Hz a "
                              "Nyquist: " + repr(corte))
        alfa = 1 - math.exp(-2 * math.pi * corte / self.taxa)
        amostras, estado, anterior = [], 0.0, 0.0
        for valor in self.amostras:
            estado += alfa * (valor - estado)
            amostras.append(estado if passa_baixas
                            else valor - estado)
            anterior = valor
        return certo(SomValor(amostras, self.taxa))
    def com_eco(self, atraso, retorno):
        if not (math.isfinite(atraso) and
                0.01 <= atraso <= 2 and
                math.isfinite(retorno) and
                0 <= retorno <= 0.9):
            return self._erro(
                "ParâmetroInválido",
                "eco pede atraso 0,01 a 2 s e retorno 0 a 0,9")
        passo = int(atraso * self.taxa)
        amostras = list(self.amostras) + \
            [0.0] * (passo * 3)
        for i in range(passo, len(amostras)):
            amostras[i] += retorno * amostras[i - passo]
        return certo(SomValor(amostras, self.taxa))
    def com_reverberacao(self, mistura):
        if not (math.isfinite(mistura) and
                0 <= mistura <= 1):
            return self._erro("ParâmetroInválido",
                              "mistura de reverberação fora "
                              "de 0 a 1: " + repr(mistura))
        cauda = int(0.6 * self.taxa)
        molhado = [0.0] * (len(self.amostras) + cauda)
        for atraso_ms, retorno in ((29.7, 0.72), (37.1, 0.68),
                                   (41.1, 0.64), (43.7, 0.60)):
            passo = int(atraso_ms * self.taxa / 1000)
            pente = [0.0] * len(molhado)
            for i in range(len(molhado)):
                entrada = self.amostras[i] \
                    if i < len(self.amostras) else 0.0
                anterior = pente[i - passo] if i >= passo \
                    else 0.0
                pente[i] = entrada + retorno * anterior
            for i in range(len(molhado)):
                molhado[i] += pente[i] / 4
        amostras = []
        for i in range(len(molhado)):
            seco = self.amostras[i] \
                if i < len(self.amostras) else 0.0
            amostras.append(seco * (1 - mistura)
                            + molhado[i] * mistura)
        return certo(SomValor(amostras, self.taxa))
    def para_wav(self):
        dados = bytearray()
        for valor in self.amostras:
            preso = max(-1.0, min(1.0, valor))
            inteiro = int(round(preso * 32767))
            dados += inteiro.to_bytes(2, "little",
                                      signed=True)
        cabecalho = (
            b"RIFF" + (36 + len(dados)).to_bytes(4, "little")
            + b"WAVEfmt " + (16).to_bytes(4, "little")
            + (1).to_bytes(2, "little")
            + (1).to_bytes(2, "little")
            + self.taxa.to_bytes(4, "little")
            + (self.taxa * 2).to_bytes(4, "little")
            + (2).to_bytes(2, "little")
            + (16).to_bytes(2, "little")
            + b"data" + len(dados).to_bytes(4, "little"))
        return bytes(cabecalho) + bytes(dados)
    def para_svg(self, largura, altura):
        largura = max(80, min(2400, int(largura)))
        altura = max(40, min(800, int(altura)))
        pontos = []
        n = max(1, len(self.amostras))
        for x in range(largura):
            inicio = x * n // largura
            fim = max(inicio + 1, (x + 1) * n // largura)
            trecho = self.amostras[inicio:fim]
            pico = max((abs(a) for a in trecho), default=0.0)
            y = altura / 2 - pico * altura * 0.46
            pontos.append(f"{x},{y:.1f}")
        espelho = []
        for x in range(largura - 1, -1, -1):
            inicio = x * n // largura
            fim = max(inicio + 1, (x + 1) * n // largura)
            trecho = self.amostras[inicio:fim]
            pico = max((abs(a) for a in trecho), default=0.0)
            y = altura / 2 + pico * altura * 0.46
            espelho.append(f"{x},{y:.1f}")
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {largura} {altura}" '
            f'role="img" aria-label="forma de onda">'
            f'<rect width="{largura}" height="{altura}" '
            f'fill="#0b0b0d"/>'
            f'<polygon points="{" ".join(pontos + espelho)}" '
            f'fill="#c9a227"/></svg>')
    def __eq__(self, outro):
        return isinstance(outro, SomValor) and \
            self.taxa == outro.taxa and \
            self.amostras == outro.amostras
    def __hash__(self):
        return hash(("Som", self.taxa, len(self.amostras)))


def _segmentos_caminho(caminho):
    limpo = caminho.strip()
    if not limpo.startswith("/"):
        limpo = "/" + limpo
    if len(limpo) > 1 and limpo.endswith("/"):
        limpo = limpo.rstrip("/") or "/"
    if limpo == "/":
        return ()
    return tuple(limpo[1:].split("/"))

def _casa_rota(rota, pedido):
    modelo = _segmentos_caminho(rota.caminho)
    caminho = _segmentos_caminho(pedido.caminho)
    if len(modelo) != len(caminho):
        return None
    parametros = {}
    for esperado, recebido in zip(modelo, caminho):
        if esperado.startswith(":") and len(esperado) > 1:
            parametros[esperado[1:]] = recebido
        elif esperado != recebido:
            return None
    return parametros

_METODOS_HTTP = {"GET": "obter", "POST": "enviar",
                 "PUT": "substituir", "DELETE": "apagar",
                 "PATCH": "corrigir", "HEAD": "obter"}

def _servir_http(porta, servico, interpretador, modulo, uma):
    """Soquete do hospedeiro atrás da capacidade Servidor.
    Liga só em 127.0.0.1 nesta fatia (sem TLS nem endereço
    configurável, nomeado na seção 7.18). PedidoDoServiço torto vira
    resposta de erro, nunca queda do serviço."""
    import socket
    if not (1 <= porta <= 65535):
        return erro_v(variante("ErroDeServidor", "PortaInválida",
                               porta))
    soquete = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    soquete.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        soquete.bind(("127.0.0.1", porta))
        soquete.listen(16)
    except OSError as e:
        soquete.close()
        if e.errno in (48, 98, 10048):
            return erro_v(variante("ErroDeServidor", "PortaEmUso",
                                   porta))
        return erro_v(variante("ErroDeServidor",
                               "FalhaDoSistema", str(e)))
    try:
        while True:
            conexao, _endereco = soquete.accept()
            try:
                _atende_conexao(conexao, servico, interpretador,
                                modulo)
            except (OSError, ConnectionError):
                pass
            finally:
                conexao.close()
            if uma:
                return certo(UNIDADE)
    except KeyboardInterrupt:
        return certo(UNIDADE)
    finally:
        soquete.close()

def _atende_conexao(conexao, servico, interpretador, modulo):
    conexao.settimeout(30)
    dados = b""
    while b"\r\n\r\n" not in dados and len(dados) <= 65536:
        pedaco = conexao.recv(8192)
        if not pedaco:
            break
        dados += pedaco
    if b"\r\n\r\n" not in dados:
        resposta = _resposta_erro_json(400, "pedido inválido")
        _envia_resposta(conexao, resposta, False)
        return
    cabeca, resto = dados.split(b"\r\n\r\n", 1)
    linhas = cabeca.decode("iso-8859-1").split("\r\n")
    partes = linhas[0].split(" ")
    if len(partes) != 3 or not partes[2].startswith("HTTP/"):
        _envia_resposta(conexao,
                        _resposta_erro_json(400, "pedido inválido"),
                        False)
        return
    metodo_http, alvo = partes[0].upper(), partes[1]
    cabecalhos = {}
    for linha in linhas[1:]:
        if ":" in linha:
            nome, valor = linha.split(":", 1)
            cabecalhos[nome.strip().lower()] = valor.strip()
    if "transfer-encoding" in cabecalhos:
        _envia_resposta(conexao, _resposta_erro_json(
            411, "corpo em pedaços fora desta fatia; envie "
            "Content-Length"), False)
        return
    try:
        tamanho = int(cabecalhos.get("content-length", "0"))
    except ValueError:
        tamanho = -1
    if tamanho < 0:
        _envia_resposta(conexao,
                        _resposta_erro_json(400, "pedido inválido"),
                        False)
        return
    if tamanho > 1024 * 1024:
        _envia_resposta(conexao, _resposta_erro_json(
            413, "corpo além de 1 MiB recusado"), False)
        return
    corpo_bytes = resto
    while len(corpo_bytes) < tamanho:
        pedaco = conexao.recv(min(8192, tamanho - len(corpo_bytes)))
        if not pedaco:
            break
        corpo_bytes += pedaco
    try:
        corpo = corpo_bytes[:tamanho].decode("utf-8")
    except UnicodeDecodeError:
        _envia_resposta(conexao, _resposta_erro_json(
            400, "corpo não é UTF-8 válido"), False)
        return
    from urllib.parse import urlsplit, unquote, parse_qsl
    dividido = urlsplit(alvo)
    caminho = unquote(dividido.path or "/")
    consulta = dict(parse_qsl(dividido.query,
                              keep_blank_values=True))
    metodo = _METODOS_HTTP.get(metodo_http, metodo_http.lower())
    pedido = PedidoValor(metodo, caminho, corpo, consulta,
                         cabecalhos)
    resposta = interpretador.atender_servico(servico, pedido,
                                             modulo)
    _envia_resposta(conexao, resposta, metodo_http == "HEAD")

_RAZOES_HTTP = {200: "OK", 201: "Created", 204: "No Content",
                400: "Bad Request", 404: "Not Found",
                405: "Method Not Allowed", 411: "Length Required",
                413: "Content Too Large",
                500: "Internal Server Error"}

def _envia_resposta(conexao, resposta, sem_corpo):
    corpo = resposta.corpo.encode("utf-8")
    razao = _RAZOES_HTTP.get(resposta.estado, "RespostaDoServiço")
    cabecalhos = [f"HTTP/1.1 {resposta.estado} {razao}",
                  f"Content-Type: {resposta.tipo_conteudo}",
                  f"Content-Length: {len(corpo)}",
                  "Connection: close"]
    for nome, valor in resposta.cabecalhos:
        cabecalhos.append(f"{nome}: {valor}")
    conexao.sendall(("\r\n".join(cabecalhos) + "\r\n\r\n").encode(
        "iso-8859-1") + (b"" if sem_corpo else corpo))


# ---------------- jogo jogável (fatia jogo, 7.19) ---------------
# Jogo como dado fechado sobre Página/Elemento/Interação (7.16):
# gênero de coleta declarado em português, JavaScript gerado pelo
# construtor — nunca JS livre. Lógica Aprumo no navegador espera
# o gerador WASM (pesquisa); aqui o mecanismo traduzido é jogo
# como dado conferido, com teclado, ponteiro, placar e fim.
class JogoValor:
    __slots__ = ("titulo", "largura", "altura", "alvos",
                 "segundos", "velocidade", "fundo", "jogador",
                 "alvo", "genero", "mapa", "tecnicas")
    def __init__(self, titulo, largura, altura, alvos, segundos,
                 velocidade=260, fundo=None, jogador=None,
                 alvo=None, genero="coleta", mapa=(),
                 tecnicas=()):
        self.titulo = str(titulo)
        self.largura = max(240, min(1280, int(largura)))
        self.altura = max(180, min(960, int(altura)))
        self.alvos = max(1, min(50, int(alvos)))
        self.segundos = max(5, min(600, int(segundos)))
        self.velocidade = max(60, min(600, int(velocidade)))
        self.fundo = fundo or CorValor(16, 16, 20, 255)
        self.jogador = jogador or CorValor(212, 175, 55, 255)
        self.alvo = alvo or CorValor(196, 122, 66, 255)
        self.genero = genero
        # mapa do labirinto: linhas de texto como dado conferido,
        # presas a um tamanho jogável (7.20)
        self.mapa = tuple(str(linha)[:64] for linha in mapa)[:64]
        self.tecnicas = tuple(
            t for t in (str(x) for x in tecnicas)
            if t in TECNICAS_DO_REALISMO)
    def _copia(self, **mudancas):
        dados = {"titulo": self.titulo, "largura": self.largura,
                 "altura": self.altura, "alvos": self.alvos,
                 "segundos": self.segundos,
                 "velocidade": self.velocidade,
                 "fundo": self.fundo, "jogador": self.jogador,
                 "alvo": self.alvo, "genero": self.genero,
                 "mapa": self.mapa,
                 "tecnicas": self.tecnicas}
        dados.update(mudancas)
        return JogoValor(**dados)
    def __eq__(self, outro):
        return isinstance(outro, JogoValor) and \
            (self.titulo, self.largura, self.altura, self.alvos,
             self.segundos, self.velocidade, self.fundo,
             self.jogador, self.alvo, self.genero, self.mapa,
             self.tecnicas) == \
            (outro.titulo, outro.largura, outro.altura, outro.alvos,
             outro.segundos, outro.velocidade, outro.fundo,
             outro.jogador, outro.alvo, outro.genero, outro.mapa,
             outro.tecnicas)
    def __hash__(self):
        return hash(("Jogo", self.titulo, self.largura,
                     self.altura, self.alvos, self.segundos,
                     self.velocidade, self.fundo, self.jogador,
                     self.alvo, self.genero, self.mapa,
                     self.tecnicas))

# ---------------- pet de tela (fatia corvo pet, 7.21) -----------
# Pet como dado fechado, inspirado no mecanismo de pet de
# desktop com rede neural pulsada (crédito de inspiração ao
# Pestinha, mille-okws/pestinha; código, frases e imagens são
# nossos, sem copiar o projeto GPL). Cérebro e Corpo são
# valores puros e testáveis na língua; a janela sobre a tela é
# programa C gerado por Pet.para_c() a partir do runtime
# próprio da casa (aprumo/corvo_pet_runtime.c.txt), nunca C
# escrito à mão pelo programa Aprumo.
_CANAIS_PET = ("carinho", "cutucada", "arremesso", "tédio",
               "trabalho", "cursor", "castigo", "bolinha")
_EMOCOES_PET = ("feliz", "contente", "curioso", "observando",
                "bravo", "triste", "assustado", "dormindo")

class CerebroValor:
    """Rede neural pulsada própria: neurônios de integração e
    disparo com vazamento, canais de entrada nomeados, motores
    de emoção e aprendizado por recompensa. Valor imutável:
    estimular/aprender devolvem cérebro novo."""
    __slots__ = ("neuronios", "semente", "potenciais", "pesos",
                 "disparos", "energia", "ultima_recompensa")
    def __init__(self, neuronios=470, semente=42, potenciais=None,
                 pesos=None, disparos=0, energia=0.8,
                 ultima_recompensa=0.0):
        self.neuronios = max(16, min(4096, int(neuronios)))
        self.semente = int(semente)
        if potenciais is None:
            estado = (self.semente * 2654435761) & 0xFFFFFFFF
            pot = []
            for _ in range(self.neuronios):
                estado = (estado * 1664525 + 1013904223) & 0xFFFFFFFF
                pot.append((estado / 0xFFFFFFFF) * 0.4)
            potenciais = tuple(pot)
        self.potenciais = tuple(potenciais)
        self.pesos = tuple(pesos) if pesos is not None else \
            tuple(1.0 for _ in _CANAIS_PET)
        self.disparos = int(disparos)
        self.energia = max(0.0, min(1.0, float(energia)))
        self.ultima_recompensa = float(ultima_recompensa)
    def _copia(self, **mudancas):
        dados = {"neuronios": self.neuronios, "semente": self.semente,
                 "potenciais": self.potenciais, "pesos": self.pesos,
                 "disparos": self.disparos, "energia": self.energia,
                 "ultima_recompensa": self.ultima_recompensa}
        dados.update(mudancas)
        return CerebroValor(**dados)
    def estimular(self, canal, forca):
        indice = _CANAIS_PET.index(canal) if canal in _CANAIS_PET \
            else 3
        peso = self.pesos[indice]
        entrada = max(-2.0, min(2.0, float(forca))) * peso
        pot = []
        disparos = self.disparos
        for i, p in enumerate(self.potenciais):
            # cada canal acende uma faixa própria da rede; o
            # vazamento puxa o potencial de volta ao repouso
            faixa = (i * len(_CANAIS_PET)) // self.neuronios
            ganho = entrada if faixa == indice else entrada * 0.08
            novo = p * 0.86 + ganho * 0.55
            if novo >= 1.0:
                disparos += 1
                novo = 0.05
            pot.append(max(-0.5, min(0.99, novo)))
        energia = self.energia
        if canal == "tédio":
            energia -= 0.02 * abs(float(forca))
        elif canal in ("carinho", "bolinha"):
            energia += 0.01 * abs(float(forca))
        return self._copia(potenciais=tuple(pot),
                           disparos=disparos, energia=energia)
    def aprender(self, recompensa):
        r = max(-1.0, min(1.0, float(recompensa)))
        pesos = tuple(max(0.2, min(2.5, p + 0.05 * r))
                      for p in self.pesos)
        return self._copia(pesos=pesos, ultima_recompensa=r)
    def emocao(self):
        if self.energia <= 0.12:
            return "dormindo"
        medias = []
        for faixa in range(len(_CANAIS_PET)):
            trecho = [p for i, p in enumerate(self.potenciais)
                      if (i * len(_CANAIS_PET)) // self.neuronios
                      == faixa]
            medias.append(sum(trecho) / max(1, len(trecho)))
        # canal dominante vira emoção nomeada; carinho/bolinha
        # puxam para feliz, castigo/arremesso para bravo ou
        # assustado conforme a recompensa recente
        dominante = max(range(len(medias)), key=lambda i: medias[i])
        if medias[dominante] < 0.18:
            return "observando"
        mapa = {"carinho": "feliz", "cutucada": "curioso",
                "arremesso": "assustado", "tédio": "triste",
                "trabalho": "contente", "cursor": "curioso",
                "castigo": "bravo", "bolinha": "feliz"}
        emocao = mapa[_CANAIS_PET[dominante]]
        if self.ultima_recompensa < -0.5 and emocao == "feliz":
            return "bravo"
        return emocao
    def para_texto(self):
        return json.dumps({
            "neuronios": self.neuronios, "semente": self.semente,
            "pesos": [round(p, 6) for p in self.pesos],
            "disparos": self.disparos,
            "energia": round(self.energia, 6)},
            ensure_ascii=False, sort_keys=True)
    @staticmethod
    def de_texto(texto):
        try:
            dados = json.loads(texto)
            pesos = tuple(float(p) for p in dados["pesos"])
            if len(pesos) != len(_CANAIS_PET):
                return None
            return CerebroValor(int(dados["neuronios"]),
                                int(dados["semente"]), pesos=pesos,
                                disparos=int(dados["disparos"]),
                                energia=float(dados["energia"]))
        except (ValueError, KeyError, TypeError):
            return None
    def __eq__(self, outro):
        return isinstance(outro, CerebroValor) and \
            (self.neuronios, self.semente, self.potenciais,
             self.pesos, self.disparos, self.energia) == \
            (outro.neuronios, outro.semente, outro.potenciais,
             outro.pesos, outro.disparos, outro.energia)
    def __hash__(self):
        return hash(("Cérebro", self.neuronios, self.semente,
                     self.potenciais, self.pesos, self.disparos))

class PlataformaValor:
    """Topo de janela como dado: só geometria, nunca título
    nem conteúdo (privacidade da seção 7.21)."""
    __slots__ = ("x", "y", "largura")
    def __init__(self, x, y, largura):
        self.x = float(x); self.y = float(y)
        self.largura = max(0.0, float(largura))
    def __eq__(self, outro):
        return isinstance(outro, PlataformaValor) and \
            (self.x, self.y, self.largura) == \
            (outro.x, outro.y, outro.largura)
    def __hash__(self):
        return hash(("Plataforma", self.x, self.y, self.largura))

class CorpoValor:
    """Corpo físico puro: posição, velocidade, ângulo e passo
    com gravidade, quique e pouso em plataforma."""
    __slots__ = ("x", "y", "largura", "altura", "vx", "vy",
                 "angulo", "pousado")
    def __init__(self, x, y, largura, altura, vx=0.0, vy=0.0,
                 angulo=0.0, pousado=False):
        self.x = float(x); self.y = float(y)
        self.largura = max(8.0, float(largura))
        self.altura = max(8.0, float(altura))
        self.vx = float(vx); self.vy = float(vy)
        self.angulo = float(angulo) % 360.0
        self.pousado = bool(pousado)
    def _copia(self, **mudancas):
        dados = {"x": self.x, "y": self.y, "largura": self.largura,
                 "altura": self.altura, "vx": self.vx, "vy": self.vy,
                 "angulo": self.angulo, "pousado": self.pousado}
        dados.update(mudancas)
        return CorpoValor(**dados)
    def passo(self, segundos, gravidade, chao, plataformas):
        dt = max(0.0, min(0.1, float(segundos)))
        vy = self.vy + float(gravidade) * dt
        x = self.x + self.vx * dt
        y = self.y + vy * dt
        pousado = False
        # pouso: caindo e cruzando o topo de plataforma ou chão
        superficies = [(p.y, p.x, p.x + p.largura)
                       for p in plataformas]
        superficies.append((float(chao), -1e9, 1e9))
        for topo, esquerda, direita in superficies:
            if vy >= 0 and self.y + self.altura <= topo + 1 and \
               y + self.altura >= topo and \
               x + self.largura > esquerda and x < direita:
                y = topo - self.altura
                vy = -vy * 0.45 if vy > 260 else 0.0
                pousado = vy == 0.0
                break
        vx = self.vx * (0.82 if pousado else 0.995)
        if abs(vx) < 1.0:
            vx = 0.0
        return self._copia(x=x, y=y, vx=vx, vy=vy,
                           pousado=pousado)
    def __eq__(self, outro):
        return isinstance(outro, CorpoValor) and \
            (self.x, self.y, self.largura, self.altura, self.vx,
             self.vy, self.angulo, self.pousado) == \
            (outro.x, outro.y, outro.largura, outro.altura,
             outro.vx, outro.vy, outro.angulo, outro.pousado)
    def __hash__(self):
        return hash(("Corpo", self.x, self.y, self.vx, self.vy))

_FRASES_CORVO = (
    "Ex Tenebris, petisco.",
    "Eu vi você compilar. Orgulho.",
    "Um corvo não espera. Ele observa.",
    "Carinho registrado na memória.",
    "Hoje o império é esta tela.",
)

class PetValor:
    __slots__ = ("nome", "tamanho", "temperamento", "neuronios",
                 "semente", "frases")
    def __init__(self, nome, tamanho=120, temperamento=50,
                 neuronios=470, semente=42, frases=_FRASES_CORVO):
        self.nome = str(nome)[:60] or "Corvo"
        self.tamanho = max(48, min(320, int(tamanho)))
        self.temperamento = max(0, min(100, int(temperamento)))
        self.neuronios = max(16, min(4096, int(neuronios)))
        self.semente = int(semente)
        self.frases = tuple(str(f)[:120] for f in frases)[:64] \
            or _FRASES_CORVO
    def _copia(self, **mudancas):
        dados = {"nome": self.nome, "tamanho": self.tamanho,
                 "temperamento": self.temperamento,
                 "neuronios": self.neuronios,
                 "semente": self.semente, "frases": self.frases}
        dados.update(mudancas)
        return PetValor(**dados)
    def para_c(self):
        caminho = os.path.join(os.path.dirname(
            os.path.abspath(__file__)), "corvo_pet_runtime.c.txt")
        with open(caminho, encoding="utf-8") as arq:
            runtime = arq.read()
        frases_c = ", ".join(
            json.dumps(f, ensure_ascii=False) for f in self.frases)
        cabecalho = (
            "/* Gerado pela Aprumo (Pet.para_c, seção 7.21). "
            "Pet de tela\n"
            "   inspirado no mecanismo de pet com rede neural "
            "pulsada;\n"
            "   crédito de inspiração ao Pestinha "
            "(mille-okws/pestinha).\n"
            "   Código, frases e desenho são da casa. */\n"
            f"#define PET_NOME {json.dumps(self.nome, ensure_ascii=False)}\n"
            f"#define PET_TAMANHO {self.tamanho}\n"
            f"#define PET_NEURONIOS {self.neuronios}\n"
            f"#define PET_SEMENTE {self.semente}\n"
            f"#define PET_TEMPERAMENTO {self.temperamento}\n"
            f"static const char *PET_FRASES[] = "
            f"{{{frases_c}}};\n"
            f"#define PET_QUANTIDADE_FRASES "
            f"{len(self.frases)}\n")
        return cabecalho + runtime
    def para_android(self):
        caminho = os.path.join(os.path.dirname(
            os.path.abspath(__file__)),
            "corvo_pet_android.kt.txt")
        with open(caminho, encoding="utf-8") as arq:
            runtime = arq.read()
        # pacote primeiro: constante antes do pacote não
        # compila em Kotlin; o runtime traz o pacote dele
        runtime = runtime.replace(
            "package com.velkon.corvopet\n", "", 1)
        frases_kt = ", ".join(
            json.dumps(f, ensure_ascii=False) for f in self.frases)
        cabecalho = (
            "// Gerado pela Aprumo (Pet.para_android, seção "
            "7.21). Pet de\n"
            "// celular inspirado no mecanismo de pet com rede "
            "neural\n"
            "// pulsada; crédito de inspiração ao Pestinha "
            "(mille-okws/pestinha).\n"
            "// Código, frases e desenho são da casa.\n"
            "package com.velkon.corvopet\n")
        configuracao = (
            f"const val PET_NOME = "
            f"{json.dumps(self.nome, ensure_ascii=False)}\n"
            f"const val PET_TAMANHO = {self.tamanho}\n"
            f"const val PET_NEURONIOS = {self.neuronios}\n"
            f"const val PET_SEMENTE = {self.semente}\n"
            f"const val PET_TEMPERAMENTO = {self.temperamento}\n"
            f"val PET_FRASES = listOf({frases_kt})\n\n")
        # importação vem antes de declaração em Kotlin: a
        # configuração entra depois das importações do runtime
        runtime = runtime.replace(
            "// Cérebro pulsado:", configuracao +
            "// Cérebro pulsado:", 1)
        return cabecalho + runtime
    def __eq__(self, outro):
        return isinstance(outro, PetValor) and \
            (self.nome, self.tamanho, self.temperamento,
             self.neuronios, self.semente, self.frases) == \
            (outro.nome, outro.tamanho, outro.temperamento,
             outro.neuronios, outro.semente, outro.frases)
    def __hash__(self):
        return hash(("Pet", self.nome, self.tamanho,
                     self.temperamento, self.neuronios,
                     self.semente, self.frases))


def _cor_css(cor):
    return "#%02x%02x%02x" % cor.canais()[:3]

def _jogo_javascript(jogo, tela, placar, mensagem):
    config = json.dumps({
        "titulo": jogo.titulo, "largura": jogo.largura,
        "altura": jogo.altura, "alvos": jogo.alvos,
        "segundos": jogo.segundos,
        "velocidade": jogo.velocidade,
        "fundo": _cor_css(jogo.fundo),
        "jogador": _cor_css(jogo.jogador),
        "alvo": _cor_css(jogo.alvo),
    }, ensure_ascii=False)
    return (
        "(()=>{const config=" + config + ";"
        "const tela=document.getElementById(" +
        _web_js_texto(_web_nome_seguro(tela)) + ");"
        "const placar=document.getElementById(" +
        _web_js_texto(_web_nome_seguro(placar)) + ");"
        "const mensagem=document.getElementById(" +
        _web_js_texto(_web_nome_seguro(mensagem)) + ");"
        "if(!tela||!tela.getContext)return;"
        "const ctx=tela.getContext('2d');"
        "tela.width=config.largura;tela.height=config.altura;"
        "let semente=1234567;"
        "const aleatorio=()=>{semente=(semente*1103515245+12345)%2147483648;"
        "return semente/2147483648;};"
        "let jogador,alvos,pontos,restante,estado,pausado;"
        "const teclas=new Set();let ponteiro=null;let ultimo=0;"
        "function reinicia(){semente=1234567;"
        "jogador={x:config.largura/2,y:config.altura/2,r:16};"
        "alvos=[{x:config.largura*0.75,y:config.altura/2,r:12}];"
        "while(alvos.length<config.alvos){alvos.push({"
        "x:30+aleatorio()*(config.largura-60),"
        "y:30+aleatorio()*(config.altura-60),r:12});}"
        "pontos=0;restante=config.segundos;estado='jogando';"
        "pausado=false;ponteiro=null;atualiza();}"
        "function atualiza(){"
        "tela.dataset.estado=pausado?'pausado':estado;"
        "tela.dataset.pontos=String(pontos);"
        "tela.dataset.restantes=String(alvos.length);"
        "if(placar)placar.textContent='Pontos: '+pontos+' de '+"
        "config.alvos+' · Tempo: '+Math.ceil(restante)+' s';}"
        "function termina(venceu){estado=venceu?'venceu':'perdeu';"
        "if(mensagem)mensagem.textContent=venceu?"
        "'Você venceu! Coletou todos os alvos. Aperte R para jogar de novo.':"
        "'Tempo esgotado. Aperte R para tentar de novo.';"
        "atualiza();}"
        "function desenha(){ctx.fillStyle=config.fundo;"
        "ctx.fillRect(0,0,config.largura,config.altura);"
        "ctx.strokeStyle='rgba(255,255,255,0.08)';ctx.beginPath();"
        "for(let x=40;x<config.largura;x+=40){ctx.moveTo(x,0);"
        "ctx.lineTo(x,config.altura);}"
        "for(let y=40;y<config.altura;y+=40){ctx.moveTo(0,y);"
        "ctx.lineTo(config.largura,y);}ctx.stroke();"
        "ctx.fillStyle=config.alvo;"
        "for(const alvo of alvos){ctx.save();"
        "ctx.translate(alvo.x,alvo.y);ctx.rotate(Math.PI/4);"
        "ctx.fillRect(-alvo.r*0.75,-alvo.r*0.75,alvo.r*1.5,alvo.r*1.5);"
        "ctx.restore();}"
        "ctx.fillStyle=config.jogador;ctx.beginPath();"
        "ctx.arc(jogador.x,jogador.y,jogador.r,0,Math.PI*2);ctx.fill();"
        "ctx.fillStyle=config.fundo;ctx.beginPath();"
        "ctx.arc(jogador.x+5,jogador.y-4,3,0,Math.PI*2);ctx.fill();"
        "ctx.fillStyle=config.jogador;"
        "ctx.fillRect(0,0,config.largura*Math.max(0,restante)/config.segundos,5);}"
        "function passo(dt){if(estado!=='jogando'||pausado)return;"
        "let dx=0,dy=0;"
        "if(teclas.has('arrowleft')||teclas.has('a'))dx-=1;"
        "if(teclas.has('arrowright')||teclas.has('d'))dx+=1;"
        "if(teclas.has('arrowup')||teclas.has('w'))dy-=1;"
        "if(teclas.has('arrowdown')||teclas.has('s'))dy+=1;"
        "if(dx||dy){const norma=Math.hypot(dx,dy);"
        "jogador.x+=dx/norma*config.velocidade*dt;"
        "jogador.y+=dy/norma*config.velocidade*dt;}"
        "else if(ponteiro){const px=ponteiro.x-jogador.x;"
        "const py=ponteiro.y-jogador.y;const dist=Math.hypot(px,py);"
        "if(dist>4){const anda=Math.min(dist,config.velocidade*dt);"
        "jogador.x+=px/dist*anda;jogador.y+=py/dist*anda;}}"
        "jogador.x=Math.max(jogador.r,Math.min(config.largura-jogador.r,jogador.x));"
        "jogador.y=Math.max(jogador.r,Math.min(config.altura-jogador.r,jogador.y));"
        "alvos=alvos.filter(alvo=>{"
        "const dist=Math.hypot(alvo.x-jogador.x,alvo.y-jogador.y);"
        "if(dist<alvo.r+jogador.r){pontos+=1;return false;}"
        "return true;});"
        "restante-=dt;"
        "if(pontos>=config.alvos){termina(true);return;}"
        "if(restante<=0){restante=0;termina(false);return;}"
        "atualiza();}"
        "function quadro(agora){const dt=ultimo?"
        "Math.min(0.05,(agora-ultimo)/1000):0;ultimo=agora;"
        "passo(dt);desenha();requestAnimationFrame(quadro);}"
        "tela.addEventListener('keydown',evento=>{"
        "const tecla=evento.key.toLowerCase();"
        "if(['arrowleft','arrowright','arrowup','arrowdown',' '].includes(tecla))"
        "evento.preventDefault();"
        "if(tecla==='p'&&estado==='jogando'){pausado=!pausado;atualiza();}"
        "if(tecla==='r'||(tecla==='enter'&&estado!=='jogando'))"
        "{if(mensagem)mensagem.textContent='';reinicia();}"
        "teclas.add(tecla);});"
        "tela.addEventListener('keyup',evento=>{"
        "teclas.delete(evento.key.toLowerCase());});"
        "const posicao=evento=>{const caixa=tela.getBoundingClientRect();"
        "return{x:(evento.clientX-caixa.left)*config.largura/caixa.width,"
        "y:(evento.clientY-caixa.top)*config.altura/caixa.height};};"
        "tela.addEventListener('pointerdown',evento=>{"
        "ponteiro=posicao(evento);tela.focus();});"
        "tela.addEventListener('pointermove',evento=>{"
        "if(ponteiro)ponteiro=posicao(evento);});"
        "tela.addEventListener('pointerup',()=>{ponteiro=null;});"
        "tela.addEventListener('pointercancel',()=>{ponteiro=null;});"
        "reinicia();desenha();requestAnimationFrame(quadro);})();")


# ---------------- labirinto em primeira pessoa (7.20) ----------
# Mecanismo traduzido do gênero clássico de tiro em primeira
# pessoa: mapa é dado em português, raio por coluna (DDA),
# parede texturizada por procedimento, figura ordenada por
# distância com névoa, chão e teto projetados, materiais
# por tipo de parede (# pedra, % metal, & pedra escura,
# P porta) com variação por bloco e sujeira, figuras e
# arma pré-desenhadas recortadas pela profundidade,
# vida/munição/chave/porta/saída como estado do
# jogo gerado. Fase, arte e nomes são próprios da casa; nada
# de mapa, ativo ou marca de terceiro. JS é saída gerada.
_LABIRINTO_JS = r'''(()=>{const config=__CONFIG__;
const tela=document.getElementById(__TELA__);
const placar=document.getElementById(__PLACAR__);
const mensagem=document.getElementById(__MENSAGEM__);
if(!tela||!tela.getContext)return;
const ctx=tela.getContext('2d');
const L=config.largura,A=config.altura;
tela.width=L;tela.height=A;
tela.style.touchAction='none';
const mapa=config.mapa,ML=mapa.length,MC=Math.max(...mapa.map(l=>l.length));
const celula=(x,y)=>{const cx=Math.floor(x),cy=Math.floor(y);
 if(cx<0||cy<0||cy>=ML||cx>=mapa[cy].length)return'#';
 return mapa[cy][cx];};
let jogador,inimigos,objetos,portas,estado,pausado,ultimo=0,tempo=0;
let clarão=0,recuo=0,danoTela=0,quadros=0,quadrosTempo=0,fps=0;
let marcaAcerto=0,corvoSecreto=0,sequencia='';
// som gerado (fila Labirinto): oscilador curto, só depois de
// gesto de quem joga; sem arquivo, sem ativo de terceiro
let audio=null;
function som(frequencia,duracao,tipo){
 try{
  const Contexto=window.AudioContext||window.webkitAudioContext;
  if(!Contexto)return;
  if(!audio)audio=new Contexto();
  if(audio.state==='suspended')audio.resume();
  const oscilador=audio.createOscillator();
  const ganho=audio.createGain();
  oscilador.type=tipo||'square';
  oscilador.frequency.value=frequencia;
  ganho.gain.setValueAtTime(0.08,audio.currentTime);
  ganho.gain.exponentialRampToValueAtTime(0.001,audio.currentTime+duracao);
  oscilador.connect(ganho);ganho.connect(audio.destination);
  oscilador.start();oscilador.stop(audio.currentTime+duracao);
 }catch(erro){}
}
function objetivoAtual(){
 // objetivo do momento: chave, depois porta, depois saída
 let alvo=null,nome='saída';
 if(!jogador.chave){
  alvo=objetos.find(o=>o.tipo==='chave');nome='chave dourada';
 }else if(portas.size>0){
  const [px,py]=[...portas][0].split(',').map(Number);
  alvo={x:px+0.5,y:py+0.5};nome='porta';
 }else{
  alvo=objetos.find(o=>o.tipo==='saida');nome='saída';
 }
 if(!alvo)return{nome,distancia:0,direcao:'frente',seta:'↑'};
 const dx=alvo.x-jogador.x,dy=alvo.y-jogador.y;
 const distancia=Math.hypot(dx,dy);
 let dif=Math.atan2(dy,dx)-jogador.ang;
 while(dif>Math.PI)dif-=2*Math.PI;
 while(dif<-Math.PI)dif+=2*Math.PI;
 const absoluto=Math.abs(dif);
 const direcao=absoluto<Math.PI/4?'frente':
  absoluto>3*Math.PI/4?'atrás':(dif>0?'direita':'esquerda');
 const seta=direcao==='frente'?'↑':direcao==='atrás'?'↓':
  direcao==='direita'?'→':'←';
 return{nome,distancia,direcao,seta};
}
const teclas=new Set();
function reinicia(){
 jogador={x:1.5,y:1.5,ang:0,vida:100,municao:24,chave:false};
 inimigos=[];objetos=[];portas=new Set();
 for(let y=0;y<ML;y++)for(let x=0;x<mapa[y].length;x++){
  const c=mapa[y][x];
  if(c==='J'){jogador.x=x+0.5;jogador.y=y+0.5;}
  else if(c==='I')inimigos.push({x:x+0.5,y:y+0.5,vida:100,ataque:0,morto:0});
  else if(c==='C')objetos.push({tipo:'chave',x:x+0.5,y:y+0.5});
  else if(c==='M')objetos.push({tipo:'municao',x:x+0.5,y:y+0.5});
  else if(c==='V')objetos.push({tipo:'vida',x:x+0.5,y:y+0.5});
  else if(c==='P')portas.add(x+','+y);
  else if(c==='S')objetos.push({tipo:'saida',x:x+0.5,y:y+0.5});
 }
 estado='jogando';pausado=false;tempo=0;clarão=0;recuo=0;danoTela=0;
 marcaAcerto=0;corvoSecreto=0;sequencia='';
 if(mensagem)mensagem.textContent='Ache a chave dourada, abra a porta e alcance a saída. Cuidado com os guardiões.';
 atualiza();
}
function solida(x,y){
 const c=celula(x,y);
 if(c==='#'||c==='%'||c==='&')return true;
 if(c==='P')return portas.has(Math.floor(x)+','+Math.floor(y));
 return false;
}
function livre(x,y){
 const r=0.22;
 return !solida(x-r,y-r)&&!solida(x+r,y-r)&&!solida(x-r,y+r)&&!solida(x+r,y+r);
}
function visivel(x1,y1,x2,y2){
 const d=Math.hypot(x2-x1,y2-y1),passos=Math.max(1,Math.ceil(d*8));
 for(let i=1;i<passos;i++){
  const t=i/passos;
  if(solida(x1+(x2-x1)*t,y1+(y2-y1)*t))return false;
 }
 return true;
}
function atualiza(){
 tela.dataset.estado=pausado?'pausado':estado;
 tela.dataset.vida=String(Math.max(0,Math.ceil(jogador.vida)));
 tela.dataset.municao=String(jogador.municao);
 tela.dataset.chave=jogador.chave?'sim':'não';
 tela.dataset.inimigos=String(inimigos.filter(i=>i.vida>0).length);
 tela.dataset.quadrosPorSegundo=String(fps);
 tela.dataset.posicao=jogador.x.toFixed(2)+','+jogador.y.toFixed(2);
 const objetivo=objetivoAtual();
 tela.dataset.objetivo=objetivo.nome;
 tela.dataset.distanciaObjetivo=objetivo.distancia.toFixed(1);
 tela.dataset.direcaoObjetivo=objetivo.direcao;
 if(placar)placar.textContent='Vida: '+Math.max(0,Math.ceil(jogador.vida))+
  ' · Munição: '+jogador.municao+
  ' · Chave: '+(jogador.chave?'na mão':'não achou')+
  ' · Guardiões: '+inimigos.filter(i=>i.vida>0).length+
  ' · Objetivo: '+objetivo.seta+' '+objetivo.nome+' a '+
  objetivo.distancia.toFixed(0)+' ('+objetivo.direcao+')'+
  ' · Tempo: '+Math.floor(tempo)+' s';
}
function termina(venceu){
 estado=venceu?'venceu':'perdeu';
 som(venceu?880:160,venceu?0.35:0.5,venceu?'triangle':'sawtooth');
 if(mensagem)mensagem.textContent=venceu?
  'Você escapou do labirinto em '+Math.floor(tempo)+' s. Aperte R para jogar de novo.':
  'Você caiu no labirinto. Aperte R para tentar de novo.';
 atualiza();
}
function atira(){
 if(estado!=='jogando'||pausado)return;
 if(jogador.municao<=0){
  if(mensagem)mensagem.textContent='Sem munição! Ache uma caixa de munição.';
  return;
 }
 jogador.municao--;clarão=0.09;recuo=1;som(180,0.08,'square');
 let melhor=null,melhorDist=1e9;
 for(const i of inimigos){
  if(i.vida<=0)continue;
  const dx=i.x-jogador.x,dy=i.y-jogador.y,d=Math.hypot(dx,dy);
  let dif=Math.atan2(dy,dx)-jogador.ang;
  while(dif>Math.PI)dif-=2*Math.PI;
  while(dif<-Math.PI)dif+=2*Math.PI;
  if(Math.abs(dif)<Math.atan2(0.42,d)&&d<melhorDist&&
     visivel(jogador.x,jogador.y,i.x,i.y)){melhor=i;melhorDist=d;}
 }
 if(melhor){
  marcaAcerto=0.28;som(660,0.09,'triangle');
  tela.dataset.ultimoAcerto='sim';
  melhor.vida-=50;
  if(melhor.vida<=0){melhor.morto=0.6;
   if(mensagem)mensagem.textContent='Guardião derrubado!';}
  else if(mensagem)mensagem.textContent='Acertou o guardião!';
 }else tela.dataset.ultimoAcerto='não';
 atualiza();
}
function usa(){
 if(estado!=='jogando'||pausado)return;
 const fx=jogador.x+Math.cos(jogador.ang)*0.9;
 const fy=jogador.y+Math.sin(jogador.ang)*0.9;
 if(celula(fx,fy)==='P'){
  const chavePorta=Math.floor(fx)+','+Math.floor(fy);
  if(!portas.has(chavePorta))return;
  if(jogador.chave){portas.delete(chavePorta);som(520,0.18,'triangle');
   if(mensagem)mensagem.textContent='A chave girou. A porta abriu!';}
  else{som(140,0.15,'square');
   if(mensagem)mensagem.textContent='Porta trancada. Falta a chave dourada.';}
 }
}
function passo(dt){
 if(estado!=='jogando'||pausado)return;
 tempo+=dt;
 const vel=3.1*dt,giro=2.5*dt;
 if(teclas.has('arrowleft')||teclas.has('q'))jogador.ang-=giro;
 if(teclas.has('arrowright')||teclas.has('e'))jogador.ang+=giro;
 let frente=0,lado=0;
 if(teclas.has('arrowup')||teclas.has('w'))frente+=1;
 if(teclas.has('arrowdown')||teclas.has('s'))frente-=1;
 if(teclas.has('a'))lado-=1;
 if(teclas.has('d'))lado+=1;
 const dx=(Math.cos(jogador.ang)*frente-Math.sin(jogador.ang)*lado)*vel;
 const dy=(Math.sin(jogador.ang)*frente+Math.cos(jogador.ang)*lado)*vel;
 if(livre(jogador.x+dx,jogador.y))jogador.x+=dx;
 if(livre(jogador.x,jogador.y+dy))jogador.y+=dy;
 // porta encostada: abre com chave, avisa sem
 for(const chavePorta of portas){
  const [px,py]=chavePorta.split(',').map(Number);
  if(Math.hypot(px+0.5-jogador.x,py+0.5-jogador.y)<1.05){
   if(jogador.chave){portas.delete(chavePorta);
    if(mensagem)mensagem.textContent='A chave girou. A porta abriu!';}
   else if(mensagem)mensagem.textContent='Porta trancada. Falta a chave dourada.';
  }
 }
 objetos=objetos.filter(o=>{
  if(o.tipo==='saida')return true;
  if(Math.hypot(o.x-jogador.x,o.y-jogador.y)>0.55)return true;
  if(o.tipo==='chave'){jogador.chave=true;som(990,0.2,'triangle');
   if(mensagem)mensagem.textContent='Chave dourada na mão! Vá até a porta.';}
  else if(o.tipo==='municao'){jogador.municao+=12;som(440,0.1,'square');
   if(mensagem)mensagem.textContent='Munição +12.';}
  else if(o.tipo==='vida'){jogador.vida=Math.min(100,jogador.vida+40);som(740,0.14,'sine');
   if(mensagem)mensagem.textContent='Vida +40.';}
  return false;
 });
 for(const i of inimigos){
  if(i.vida<=0){if(i.morto>0)i.morto-=dt;continue;}
  const dx=jogador.x-i.x,dy=jogador.y-i.y,d=Math.hypot(dx,dy);
  i.ataque-=dt;
  if(d<7&&visivel(i.x,i.y,jogador.x,jogador.y)){
   if(d>0.85){
    const vx=dx/d*1.35*dt,vy=dy/d*1.35*dt;
    if(livre(i.x+vx,i.y))i.x+=vx;
    if(livre(i.x,i.y+vy))i.y+=vy;
   }else if(i.ataque<=0){
    i.ataque=1.1;jogador.vida-=8;danoTela=0.35;som(110,0.2,'sawtooth');
    if(mensagem)mensagem.textContent='O guardião te acertou!';
   }
  }
 }
 if(celula(jogador.x,jogador.y)==='S'){termina(true);return;}
 if(jogador.vida<=0){termina(false);return;}
 marcaAcerto=Math.max(0,marcaAcerto-dt);
 corvoSecreto=Math.max(0,corvoSecreto-dt);
 clarão=Math.max(0,clarão-dt);
 recuo=Math.max(0,recuo-dt*7);
 danoTela=Math.max(0,danoTela-dt);
 atualiza();
}
function raio(ang){
 const dx=Math.cos(ang),dy=Math.sin(ang);
 let mx=Math.floor(jogador.x),my=Math.floor(jogador.y);
 const ddx=Math.abs(1/(dx||1e-9)),ddy=Math.abs(1/(dy||1e-9));
 let passoX,passoY,distX,distY;
 if(dx<0){passoX=-1;distX=(jogador.x-mx)*ddx;}
 else{passoX=1;distX=(mx+1-jogador.x)*ddx;}
 if(dy<0){passoY=-1;distY=(jogador.y-my)*ddy;}
 else{passoY=1;distY=(my+1-jogador.y)*ddy;}
 let lado=0,tipo='#';
 for(let n=0;n<64;n++){
  if(distX<distY){distX+=ddx;mx+=passoX;lado=0;}
  else{distY+=ddy;my+=passoY;lado=1;}
  const c=(my>=0&&my<ML&&mx>=0&&mx<mapa[my].length)?mapa[my][mx]:'#';
  if(c==='#'||c==='%'||c==='&'||(c==='P'&&portas.has(mx+','+my))){tipo=c;break;}
 }
 const dist=lado===0?distX-ddx:distY-ddy;
 let paredeX=lado===0?jogador.y+dist*dy:jogador.x+dist*dx;
 paredeX-=Math.floor(paredeX);
 return{dist:Math.max(dist,0.0001),lado,tipo,paredeX,mx,my};
}
// ---- texturas procedurais da língua (fatia texturas) ----
// O que faltava no motor, nomeado: parede era cor chapada por
// fileira, sem amostragem; chão e teto eram gradiente, sem
// projeção; não havia material por tipo de parede, variação
// por bloco, sujeira, névoa nem figura pré-desenhada. Aqui o
// mecanismo clássico entra traduzido: textura 64x64 gerada
// por procedimento determinístico (pedra, pedra escura,
// metal, porta, chão, teto), amostrada por coluna com
// variação por bloco, chão e teto projetados por linha,
// luz por distância com névoa, figuras e arma pré-desenhadas
// em telas próprias e recortadas pela profundidade da coluna.
// Arte própria da casa, nenhum ativo de terceiro.
const RW=360,RH=240;
const telaBaixa=document.createElement('canvas');
telaBaixa.width=RW;telaBaixa.height=RH;
const ctxBaixo=telaBaixa.getContext('2d');
const quadroBaixo=ctxBaixo.createImageData(RW,RH);
const profundidade=new Float32Array(RW);
function ruido(x,y,s){
 let n=(x*374761393+y*668265263+s*974634211)>>>0;
 n=(n^(n>>13))*1274126177>>>0;
 return ((n^(n>>16))>>>0)/4294967295;
}
function textura64(pinta){
 const dados=new Uint8ClampedArray(64*64*3);
 for(let y=0;y<64;y++)for(let x=0;x<64;x++){
  const cor=pinta(x,y),i=(y*64+x)*3;
  dados[i]=cor[0];dados[i+1]=cor[1];dados[i+2]=cor[2];
 }
 return dados;
}
function tijolo(base,morte,semente,alturaFileira,larguraTijolo){
 return (x,y)=>{
  const fileira=Math.floor(y/alturaFileira);
  const desloc=(fileira%2)*(larguraTijolo/2);
  const bx=Math.floor((x+desloc)/larguraTijolo);
  const dentroX=(x+desloc)%larguraTijolo,dentroY=y%alturaFileira;
  const grao=ruido(x,y,semente)*22-11;
  const mancha=ruido(Math.floor(x/6),Math.floor(y/6),semente+9);
  let k=0.86+ruido(bx,fileira,semente+3)*0.30;
  if(mancha>0.78)k*=0.72;
  if(y>52)k*=1-(y-52)*0.018;
  if(dentroY===0||dentroX===0)return morte;
  if(dentroY===1)k*=1.22;
  if(dentroY===alturaFileira-1)k*=0.62;
  if(ruido(x,y,semente+21)>0.985)k*=0.45;
  return[base[0]*k+grao,base[1]*k+grao,base[2]*k+grao*0.8];
 };
}
const texturaPedra=textura64(tijolo([122,96,72],[44,34,26],11,8,16));
const texturaPedraEscura=textura64(tijolo([74,66,78],[26,22,32],37,8,16));
const texturaMetal=textura64((x,y)=>{
 const painelX=Math.floor(x/32),painelY=Math.floor(y/32);
 const grao=ruido(x,y,53)*16-8;
 let k=0.84+ruido(painelX,painelY,59)*0.28;
 const ferrugem=ruido(Math.floor(x/4),Math.floor(y/9),61);
 if(x%32===0||y%32===0)k*=0.45;
 if(x%32===1||y%32===1)k*=1.25;
 const rebite=(x%32===4||x%32===27)&&(y%32===4||y%32===27);
 if(rebite)return[168,150,128];
 if(ferrugem>0.80)return[104*k+grao,58*k,34*k];
 if(ruido(x,y,67)>0.992)k*=1.5;
 return[92*k+grao,96*k+grao,104*k+grao];
});
const texturaPorta=textura64((x,y)=>{
 const grao=ruido(x,y,71)*18-9;
 if(x<4||x>59||y<3||y>60){
  const k=(x===4||x===59||y===3)?1.25:0.8;
  return[70*k+grao,72*k+grao,80*k+grao];
 }
 const tabua=Math.floor(x/9);
 let k=0.82+ruido(tabua,0,73)*0.34;
 if(x%9===0)k*=0.5;
 if(y===14||y===46)k*=0.55;
 const veio=Math.sin((x+ruido(x,y,79)*4)*1.7)*7;
 const dx=x-32,dy=y-32,dist=Math.hypot(dx,dy);
 if(dist<9&&dist>6.5)return[212,175,55];
 if(dist<=3)return[24,18,12];
 if(Math.abs(x-32)<2&&y>32&&y<40)return[212,175,55];
 return[104*k+veio+grao,70*k+veio*0.6,40*k];
});
const texturaChao=textura64((x,y)=>{
 const lajota=(Math.floor(x/32)+Math.floor(y/32))%2;
 const grao=ruido(x,y,83)*20-10;
 let k=(lajota?0.92:1.08)*(0.85+ruido(Math.floor(x/8),Math.floor(y/8),89)*0.3);
 if(x%32===0||y%32===0)k*=0.42;
 if(ruido(Math.floor(x/5),Math.floor(y/5),97)>0.82)k*=0.66;
 return[96*k+grao,78*k+grao,60*k+grao*0.8];
});
const texturaTeto=textura64((x,y)=>{
 const grao=ruido(x,y,101)*14-7;
 let k=0.8+ruido(Math.floor(x/16),Math.floor(y/16),103)*0.3;
 if(y%16<3)k*=0.45;
 if(x%32===0)k*=0.6;
 if(ruido(x,y,107)>0.99)k*=0.4;
 return[64*k+grao,54*k+grao,46*k+grao];
});
function telaPropria(largura,altura,pinta){
 const c=document.createElement('canvas');
 c.width=largura;c.height=altura;
 pinta(c.getContext('2d'),largura,altura);
 return c;
}
function figuraGuardiao(quadroAnim){
 return telaPropria(96,128,(g)=>{
  const passo=quadroAnim===1?5:(quadroAnim===2?-5:0);
  const ataque=quadroAnim===3;
  g.fillStyle='rgba(0,0,0,0.45)';
  g.beginPath();g.ellipse(48,122,30,6,0,0,Math.PI*2);g.fill();
  const manto=g.createLinearGradient(0,20,0,124);
  manto.addColorStop(0,'#3a2438');manto.addColorStop(0.55,'#241628');
  manto.addColorStop(1,'#120c16');
  g.fillStyle=manto;
  g.beginPath();
  g.moveTo(20+passo,124);g.lineTo(30,52);g.lineTo(38,26);
  g.lineTo(58,26);g.lineTo(66,52);g.lineTo(76-passo,124);
  g.lineTo(62,116);g.lineTo(52,124);g.lineTo(42,115);
  g.lineTo(32,124);g.closePath();g.fill();
  g.strokeStyle='rgba(120,84,140,0.55)';g.lineWidth=2;
  for(const dx of[-14,-5,5,14]){
   g.beginPath();g.moveTo(48+dx*0.6,44);
   g.quadraticCurveTo(48+dx,84,48+dx*1.25,118);g.stroke();
  }
  const armadura=g.createLinearGradient(30,40,66,86);
  armadura.addColorStop(0,'#6d6a72');armadura.addColorStop(0.5,'#3c3a44');
  armadura.addColorStop(1,'#22202a');
  g.fillStyle=armadura;
  g.beginPath();
  g.moveTo(32,46);g.lineTo(64,46);g.lineTo(60,82);g.lineTo(48,90);
  g.lineTo(36,82);g.closePath();g.fill();
  g.strokeStyle='#191720';g.lineWidth=2;g.stroke();
  g.fillStyle='#c47a42';
  g.beginPath();g.arc(48,62,7,0,Math.PI*2);g.fill();
  g.fillStyle='#e8c84a';
  g.beginPath();g.arc(48,62,3.4,0,Math.PI*2);g.fill();
  g.fillStyle='#2c1e33';
  g.beginPath();g.arc(48,30,17,Math.PI,0);g.lineTo(65,48);
  g.quadraticCurveTo(48,38,31,48);g.closePath();g.fill();
  g.fillStyle='#17101d';
  g.beginPath();g.ellipse(48,36,11,13,0,0,Math.PI*2);g.fill();
  g.fillStyle='#ffd94a';
  g.shadowColor='#ffb020';g.shadowBlur=7;
  g.beginPath();g.arc(43,35,2.6,0,Math.PI*2);g.fill();
  g.beginPath();g.arc(53,35,2.6,0,Math.PI*2);g.fill();
  g.shadowBlur=0;
  g.strokeStyle='#d8d2c4';g.lineWidth=2;
  for(const dx of[-5,0,5]){
   g.beginPath();g.moveTo(48+dx,44);g.lineTo(48+dx*0.7,49);g.stroke();
  }
  const bracoY=ataque?18:66,maoX=ataque?16:22;
  g.strokeStyle='#2c1e33';g.lineWidth=11;g.lineCap='round';
  g.beginPath();g.moveTo(34,50);g.lineTo(maoX,bracoY);g.stroke();
  g.beginPath();g.moveTo(62,50);g.lineTo(96-maoX,bracoY);g.stroke();
  g.strokeStyle='#d8d2c4';g.lineWidth=2.4;
  for(const lado of[-1,1])for(let n=0;n<3;n++){
   const hx=48+lado*(48-maoX),hy=bracoY;
   g.beginPath();g.moveTo(hx,hy);
   g.lineTo(hx+lado*(7+n*3),hy+9-n*3);g.stroke();
  }
  g.fillStyle='#191720';g.fillRect(34,86,28,7);
  g.fillStyle='#e8c84a';g.fillRect(44,87,8,5);
 });
}
const figurasGuardiao=[0,1,2,3].map(figuraGuardiao);
const figuraChave=telaPropria(72,72,(g)=>{
 g.strokeStyle='rgba(255,190,60,0.35)';g.lineWidth=10;
 g.beginPath();g.arc(24,36,13,0,Math.PI*2);g.stroke();
 const ouro=g.createLinearGradient(8,18,64,54);
 ouro.addColorStop(0,'#ffe98a');ouro.addColorStop(0.55,'#e8c84a');
 ouro.addColorStop(1,'#9a7418');
 g.strokeStyle=ouro;g.lineWidth=7;g.lineCap='round';
 g.beginPath();g.arc(24,36,13,0,Math.PI*2);g.stroke();
 g.beginPath();g.moveTo(35,36);g.lineTo(64,36);
 g.moveTo(52,36);g.lineTo(52,50);g.moveTo(64,36);g.lineTo(64,54);g.stroke();
 g.fillStyle='#fff3b0';g.beginPath();g.arc(19,29,3,0,Math.PI*2);g.fill();
});
const figuraMunicao=telaPropria(80,64,(g)=>{
 g.fillStyle='rgba(0,0,0,0.4)';
 g.beginPath();g.ellipse(40,58,30,5,0,0,Math.PI*2);g.fill();
 const caixa=g.createLinearGradient(0,22,0,58);
 caixa.addColorStop(0,'#5d4a26');caixa.addColorStop(1,'#33270f');
 g.fillStyle=caixa;g.fillRect(10,26,60,30);
 g.strokeStyle='#191207';g.lineWidth=3;g.strokeRect(10,26,60,30);
 g.fillStyle='#241a08';g.fillRect(10,26,60,8);
 for(let n=0;n<5;n++){
  const x=18+n*11;
  g.fillStyle='#8a6a2a';g.fillRect(x,10,7,18);
  g.fillStyle='#e8c84a';g.beginPath();
  g.moveTo(x,10);g.lineTo(x+3.5,2);g.lineTo(x+7,10);g.closePath();g.fill();
 }
 g.fillStyle='#e8c84a';g.font='bold 11px sans-serif';
 g.textAlign='center';g.fillText('MUNIÇÃO',40,49);
});
const figuraVida=telaPropria(72,64,(g)=>{
 g.fillStyle='rgba(0,0,0,0.4)';
 g.beginPath();g.ellipse(36,58,27,5,0,0,Math.PI*2);g.fill();
 const caixa=g.createLinearGradient(0,14,0,56);
 caixa.addColorStop(0,'#f3ede3');caixa.addColorStop(1,'#b9b0a0');
 g.fillStyle=caixa;g.fillRect(8,16,56,40);
 g.strokeStyle='#6d675c';g.lineWidth=3;g.strokeRect(8,16,56,40);
 g.fillStyle='#c0392b';
 g.fillRect(31,22,10,28);g.fillRect(22,31,28,10);
});
const figuraSaida=telaPropria(96,128,(g)=>{
 const brilho=g.createRadialGradient(48,64,6,48,64,58);
 brilho.addColorStop(0,'rgba(255,224,130,0.95)');
 brilho.addColorStop(0.55,'rgba(232,200,74,0.45)');
 brilho.addColorStop(1,'rgba(232,200,74,0)');
 g.fillStyle=brilho;g.fillRect(0,0,96,128);
 g.strokeStyle='#e8c84a';g.lineWidth=6;
 g.beginPath();g.moveTo(24,124);g.lineTo(24,48);
 g.quadraticCurveTo(48,12,72,48);g.lineTo(72,124);g.stroke();
 g.fillStyle='#fff3b0';g.font='bold 15px sans-serif';
 g.textAlign='center';g.fillText('SAÍDA',48,70);
});
const figuraArma=telaPropria(240,300,(g)=>{
 const madeira=g.createLinearGradient(70,150,170,300);
 madeira.addColorStop(0,'#6d4a2a');madeira.addColorStop(0.5,'#4a2f18');
 madeira.addColorStop(1,'#2c1a0c');
 g.fillStyle=madeira;
 g.beginPath();
 g.moveTo(72,300);g.lineTo(92,176);g.lineTo(148,176);
 g.lineTo(168,300);g.closePath();g.fill();
 g.strokeStyle='rgba(20,10,4,0.65)';g.lineWidth=2;
 for(let n=0;n<6;n++){
  g.beginPath();g.moveTo(88+n*12,296);
  g.quadraticCurveTo(96+n*10,232,104+n*8,182);g.stroke();
 }
 const metal=g.createLinearGradient(96,0,144,0);
 metal.addColorStop(0,'#17181c');metal.addColorStop(0.38,'#5d6068');
 metal.addColorStop(0.55,'#2c2e34');metal.addColorStop(1,'#101114');
 g.fillStyle=metal;g.fillRect(104,26,32,158);
 g.fillStyle='#0a0b0d';g.fillRect(112,8,16,30);
 g.fillStyle='#7d8089';g.fillRect(117,2,6,12);
 g.fillStyle='#3a3c42';g.fillRect(96,150,48,34);
 g.strokeStyle='#141518';g.lineWidth=3;g.strokeRect(96,150,48,34);
 g.fillStyle='#c47a42';g.beginPath();g.arc(120,167,6,0,Math.PI*2);g.fill();
 const bomba=g.createLinearGradient(92,108,148,108);
 bomba.addColorStop(0,'#7d5630');bomba.addColorStop(0.5,'#54371c');
 bomba.addColorStop(1,'#33200f');
 g.fillStyle=bomba;g.fillRect(94,104,52,42);
 g.strokeStyle='rgba(16,8,2,0.8)';g.lineWidth=3;
 for(let y=110;y<146;y+=8){
  g.beginPath();g.moveTo(94,y);g.lineTo(146,y);g.stroke();
 }
 g.fillStyle='#241a12';
 g.beginPath();g.ellipse(88,252,30,42,-0.35,0,Math.PI*2);g.fill();
 g.beginPath();g.ellipse(154,262,30,44,0.35,0,Math.PI*2);g.fill();
 g.strokeStyle='rgba(212,175,55,0.5)';g.lineWidth=3;
 g.beginPath();g.ellipse(88,252,30,42,-0.35,0.4,2.4);g.stroke();
 g.beginPath();g.ellipse(154,262,30,44,0.35,0.7,2.7);g.stroke();
});
function desenha(){
 const fov=1.15;
 const andando=teclas.size&&estado==='jogando'&&!pausado;
 const balancoCabeca=andando?Math.sin(tempo*9)*2.2:0;
 const horizonte=RH*0.52+balancoCabeca;
 const dados=quadroBaixo.data;
 const dirX=Math.cos(jogador.ang),dirY=Math.sin(jogador.ang);
 const plano=Math.tan(fov/2);
 const planoX=-dirY*plano,planoY=dirX*plano;
 // chão e teto projetados por linha, com névoa
 for(let y=Math.floor(horizonte)+1;y<RH;y++){
  const p=y-horizonte;
  const distLinha=(0.5*RH)/p;
  const passoX=distLinha*2*planoX/RW,passoY=distLinha*2*planoY/RW;
  let chaoX=jogador.x+distLinha*(dirX-planoX);
  let chaoY=jogador.y+distLinha*(dirY-planoY);
  const neblina=Math.exp(-distLinha*0.20);
  const luzChao=(0.22+0.78*neblina);
  const yTeto=Math.max(0,Math.floor(2*horizonte-y));
  for(let x=0;x<RW;x++){
   const tx=Math.floor(((chaoX%1)+1)%1*64)&63;
   const ty=Math.floor(((chaoY%1)+1)%1*64)&63;
   const ti=(ty*64+tx)*3;
   let i=(y*RW+x)*4;
   dados[i]=texturaChao[ti]*luzChao+18*(1-neblina);
   dados[i+1]=texturaChao[ti+1]*luzChao+13*(1-neblina);
   dados[i+2]=texturaChao[ti+2]*luzChao+9*(1-neblina);
   dados[i+3]=255;
   i=(yTeto*RW+x)*4;
   const luzTeto=luzChao*0.62;
   dados[i]=texturaTeto[ti]*luzTeto+10*(1-neblina);
   dados[i+1]=texturaTeto[ti+1]*luzTeto+8*(1-neblina);
   dados[i+2]=texturaTeto[ti+2]*luzTeto+7*(1-neblina);
   dados[i+3]=255;
   chaoX+=passoX;chaoY+=passoY;
  }
 }
 // paredes amostradas por coluna, material e variação por bloco
 for(let x=0;x<RW;x++){
  const cam=2*x/RW-1,ang=jogador.ang+cam*fov/2;
  const r=raio(ang);
  const corrigida=r.dist*Math.cos(ang-jogador.ang);
  profundidade[x]=corrigida;
  const alturaParede=RH/Math.max(corrigida,0.0001);
  const topo=horizonte-alturaParede/2;
  const inicio=Math.max(0,Math.ceil(topo));
  const fim=Math.min(RH-1,Math.floor(topo+alturaParede));
  const textura=r.tipo==='P'?texturaPorta:
   r.tipo==='%'?texturaMetal:
   r.tipo==='&'?texturaPedraEscura:texturaPedra;
  let texX=Math.floor(r.paredeX*64);
  if((r.lado===0&&Math.cos(ang)>0)||(r.lado===1&&Math.sin(ang)<0))
   texX=63-texX;
  texX=Math.max(0,Math.min(63,texX));
  const variacao=0.86+ruido(r.mx,r.my,131)*0.28;
  const tom=ruido(r.mx,r.my,137);
  const neblina=Math.exp(-corrigida*0.20);
  const luz=(0.20+0.80*neblina)*(r.lado?0.70:1)*variacao;
  const passoTex=64/alturaParede;
  let texPos=(inicio-topo)*passoTex;
  for(let y=inicio;y<=fim;y++){
   const texY=Math.floor(texPos)&63;
   const ti=(texY*64+texX)*3;
   const i=(y*RW+x)*4;
   const pertoBase=texY>54?0.82:1;
   dados[i]=textura[ti]*luz*pertoBase*(0.94+tom*0.12)+20*(1-neblina);
   dados[i+1]=textura[ti+1]*luz*pertoBase+14*(1-neblina);
   dados[i+2]=textura[ti+2]*luz*pertoBase*(1.06-tom*0.12)+10*(1-neblina);
   dados[i+3]=255;
   texPos+=passoTex;
  }
 }
 ctxBaixo.putImageData(quadroBaixo,0,0);
 ctx.imageSmoothingEnabled=false;
 ctx.drawImage(telaBaixa,0,0,L,A);
 ctx.imageSmoothingEnabled=true;
 const horizonteTela=horizonte/RH*A;
 // figuras pré-desenhadas, recortadas pela profundidade
 const figuras=[];
 for(const o of objetos)figuras.push({tipo:o.tipo,x:o.x,y:o.y});
 for(const i of inimigos)if(i.vida>0||i.morto>0)
  figuras.push({tipo:'inimigo',x:i.x,y:i.y,vida:i.vida,
   morto:i.morto,ataque:i.ataque});
 figuras.sort((a,b)=>
  Math.hypot(b.x-jogador.x,b.y-jogador.y)-
  Math.hypot(a.x-jogador.x,a.y-jogador.y));
 for(const fig of figuras){
  const dx=fig.x-jogador.x,dy=fig.y-jogador.y;
  const dist=Math.hypot(dx,dy);
  let dif=Math.atan2(dy,dx)-jogador.ang;
  while(dif>Math.PI)dif-=2*Math.PI;
  while(dif<-Math.PI)dif+=2*Math.PI;
  if(Math.abs(dif)>1.05||dist<0.22)continue;
  const telaX=L/2+Math.tan(dif)/plano*L/2;
  const tam=A/dist;
  const neblina=Math.exp(-dist*0.20);
  let imagem,largura,altura,base;
  if(fig.tipo==='inimigo'){
   const animando=fig.vida>0&&dist<7;
   const quadroAnim=fig.vida<=0?0:
    (dist<1.25&&fig.ataque>0.55)?3:
    animando?(Math.floor(tempo*5+fig.x*3+fig.y)%2?1:2):0;
   imagem=figurasGuardiao[quadroAnim];
   altura=tam*0.96;largura=altura*0.75;
   base=horizonteTela+tam/2;
   if(fig.vida<=0){
    const queda=1-Math.max(0,fig.morto)/0.6;
    altura*=1-queda*0.55;base+=queda*tam*0.05;
   }
  }else if(fig.tipo==='saida'){
   imagem=figuraSaida;altura=tam*1.02;largura=altura*0.75;
   base=horizonteTela+tam/2;
  }else{
   imagem=fig.tipo==='chave'?figuraChave:
    fig.tipo==='municao'?figuraMunicao:figuraVida;
   largura=tam*0.42;altura=largura*imagem.height/imagem.width;
   const flutua=Math.sin(tempo*3+fig.x+fig.y)*tam*0.025;
   base=horizonteTela+tam/2-flutua;
  }
  const esquerda=telaX-largura/2,topoFig=base-altura;
  ctx.save();
  ctx.globalAlpha=0.35+0.65*neblina;
  const fatia=4;
  for(let sx=0;sx<largura;sx+=fatia){
   const coluna=Math.floor((esquerda+sx)/L*RW);
   if(coluna<0||coluna>=RW)continue;
   if(dist>profundidade[coluna]+0.12)continue;
   ctx.drawImage(imagem,
    sx/largura*imagem.width,0,
    Math.max(1,fatia/largura*imagem.width),imagem.height,
    esquerda+sx,topoFig,fatia+1,altura);
  }
  ctx.restore();
  const colunaCentro=Math.max(0,Math.min(RW-1,Math.floor(telaX/L*RW)));
  if(fig.tipo==='inimigo'&&fig.vida>0&&dist<8&&dist<=profundidade[colunaCentro]+0.12){
   ctx.fillStyle='rgba(0,0,0,0.65)';
   ctx.fillRect(esquerda,topoFig-13,largura,6);
   ctx.fillStyle='#c0392b';
   ctx.fillRect(esquerda,topoFig-13,
    largura*Math.max(0,fig.vida)/100,6);
  }
 }
 // névoa e vinheta de atmosfera
 const vinheta=ctx.createRadialGradient(
  L/2,A/2,A*0.34,L/2,A/2,A*0.86);
 vinheta.addColorStop(0,'rgba(0,0,0,0)');
 vinheta.addColorStop(1,'rgba(5,3,2,0.52)');
 ctx.fillStyle=vinheta;ctx.fillRect(0,0,L,A);
 // arma pré-desenhada com balanço, recuo e clarão
 const balancoX=andando?Math.sin(tempo*7)*7:Math.sin(tempo*1.6)*2;
 const balancoY=andando?Math.abs(Math.cos(tempo*7))*6:0;
 const armaLargura=L*0.44,armaAltura=armaLargura*1.25;
 ctx.drawImage(figuraArma,
  L/2-armaLargura/2+balancoX,
  A-armaAltura+58+balancoY+recuo*22,
  armaLargura,armaAltura);
 if(clarão>0){
  const cx=L/2+balancoX,cy=A-armaAltura+54+balancoY+recuo*22;
  const fogo=ctx.createRadialGradient(cx,cy,2,cx,cy,86);
  fogo.addColorStop(0,'rgba(255,244,190,0.98)');
  fogo.addColorStop(0.35,'rgba(255,176,48,0.88)');
  fogo.addColorStop(1,'rgba(255,110,20,0)');
  ctx.fillStyle=fogo;
  ctx.beginPath();
  for(let n=0;n<12;n++){
   const a=n*Math.PI/6,r=n%2?34:82;
   const px=cx+Math.cos(a)*r,py=cy+Math.sin(a)*r*0.72;
   if(n===0)ctx.moveTo(px,py);else ctx.lineTo(px,py);
  }
  ctx.closePath();ctx.fill();
 }
 // mira
 ctx.strokeStyle='rgba(243,237,227,0.92)';ctx.lineWidth=2;
 ctx.beginPath();
 ctx.moveTo(L/2-14,horizonteTela);ctx.lineTo(L/2-5,horizonteTela);
 ctx.moveTo(L/2+5,horizonteTela);ctx.lineTo(L/2+14,horizonteTela);
 ctx.moveTo(L/2,horizonteTela-14);ctx.lineTo(L/2,horizonteTela-5);
 ctx.moveTo(L/2,horizonteTela+5);ctx.lineTo(L/2,horizonteTela+14);
 ctx.stroke();
 // marca de acerto: X curto sobre a mira (fila Labirinto)
 if(marcaAcerto>0){
  ctx.strokeStyle='rgba(232,200,74,0.98)';ctx.lineWidth=3;
  ctx.beginPath();
  ctx.moveTo(L/2-18,horizonteTela-18);ctx.lineTo(L/2-7,horizonteTela-7);
  ctx.moveTo(L/2+18,horizonteTela-18);ctx.lineTo(L/2+7,horizonteTela-7);
  ctx.moveTo(L/2-18,horizonteTela+18);ctx.lineTo(L/2-7,horizonteTela+7);
  ctx.moveTo(L/2+18,horizonteTela+18);ctx.lineTo(L/2+7,horizonteTela+7);
  ctx.stroke();
 }
 // objetivo no topo: seta, nome e distância em células
 const objetivoHud=objetivoAtual();
 ctx.fillStyle='rgba(8,7,6,0.62)';
 ctx.fillRect(L/2-190,10,380,38);
 ctx.strokeStyle='rgba(212,175,55,0.75)';ctx.lineWidth=1;
 ctx.strokeRect(L/2-190,10,380,38);
 ctx.fillStyle='#f3ede3';ctx.font='bold 19px sans-serif';
 ctx.textAlign='center';
 ctx.fillText('Objetivo: '+objetivoHud.seta+' '+objetivoHud.nome+
  ' · '+objetivoHud.distancia.toFixed(0)+' · '+objetivoHud.direcao,
  L/2,35);
 // easter egg curto: digitar corvo chama o corvo dourado
 if(corvoSecreto>0){
  ctx.fillStyle='rgba(212,175,55,0.95)';
  ctx.font='bold 54px sans-serif';ctx.textAlign='center';
  ctx.fillText('🐦‍⬛',L/2,110);
  ctx.font='bold 20px sans-serif';
  ctx.fillText('O corvo viu você.',L/2,140);
 }
 // barra de estado com material
 const barra=ctx.createLinearGradient(0,A-50,0,A);
 barra.addColorStop(0,'#2c241b');barra.addColorStop(0.12,'#17120d');
 barra.addColorStop(1,'#0b0907');
 ctx.fillStyle=barra;ctx.fillRect(0,A-50,L,50);
 ctx.fillStyle='#c47a42';ctx.fillRect(0,A-50,L,3);
 ctx.font='bold 20px sans-serif';ctx.textAlign='left';
 ctx.fillStyle=jogador.vida<=30?'#e05252':'#e8c84a';
 ctx.fillText('VIDA '+Math.max(0,Math.ceil(jogador.vida)),16,A-17);
 ctx.fillStyle='#e8c84a';
 ctx.fillText('MUNIÇÃO '+jogador.municao,168,A-17);
 ctx.fillText('CHAVE '+(jogador.chave?'SIM':'NÃO'),362,A-17);
 ctx.textAlign='right';
 ctx.fillText('GUARDIÕES '+inimigos.filter(i=>i.vida>0).length,L-16,A-17);
 if(danoTela>0){
  ctx.fillStyle='rgba(160,20,20,'+(danoTela*0.9)+')';
  ctx.fillRect(0,0,L,A);
 }
 if(pausado||estado!=='jogando'){
  ctx.fillStyle='rgba(8,7,6,0.55)';ctx.fillRect(0,0,L,A);
  ctx.fillStyle='#f3ede3';ctx.font='bold 44px sans-serif';
  ctx.textAlign='center';
  ctx.fillText(pausado?'PAUSADO':(estado==='venceu'?'VOCÊ ESCAPOU':'VOCÊ CAIU'),
   L/2,A/2);
  ctx.font='20px sans-serif';
  ctx.fillText(pausado?'P continua':'R joga de novo',L/2,A/2+40);
 }
}
function quadro(agora){
 const dt=ultimo?Math.min(0.05,(agora-ultimo)/1000):0;
 ultimo=agora;
 passo(dt);desenha();
 quadros++;quadrosTempo+=dt;
 if(quadrosTempo>=1){fps=Math.round(quadros/quadrosTempo);
  quadros=0;quadrosTempo=0;atualiza();}
 requestAnimationFrame(quadro);
}
tela.addEventListener('keydown',evento=>{
 const tecla=evento.key.toLowerCase();
 if(['arrowleft','arrowright','arrowup','arrowdown',' '].includes(tecla))
  evento.preventDefault();
 if(tecla==='p'&&estado==='jogando'){pausado=!pausado;atualiza();}
 if(tecla==='r'||(tecla==='enter'&&estado!=='jogando'))reinicia();
 if(tecla===' '||tecla==='f')atira();
 if(tecla==='e')usa();
 sequencia=(sequencia+tecla).slice(-5);
 if(sequencia==='corvo'){corvoSecreto=2.5;som(1180,0.25,'triangle');
  tela.dataset.corvoSecreto='sim';
  if(mensagem)mensagem.textContent='O corvo viu você. Continue: ache a chave, abra a porta, alcance a saída.';}
 teclas.add(tecla);
});
tela.addEventListener('keyup',evento=>{
 teclas.delete(evento.key.toLowerCase());
});
let arrasto=null;
tela.addEventListener('pointerdown',evento=>{
 tela.focus();
 arrasto={x:evento.clientX,y:evento.clientY,moveu:false};
});
tela.addEventListener('pointermove',evento=>{
 if(!arrasto)return;
 const dx=evento.clientX-arrasto.x;
 if(Math.abs(dx)>3)arrasto.moveu=true;
 jogador.ang+=dx*0.005;
 arrasto.x=evento.clientX;arrasto.y=evento.clientY;
});
tela.addEventListener('pointerup',evento=>{
 if(arrasto&&!arrasto.moveu)atira();
 arrasto=null;
});
tela.addEventListener('pointercancel',()=>{arrasto=null;});
// botões de toque gerados sobre a tela (celular)
const caixa=document.createElement('div');
caixa.style.cssText='position:relative;max-width:100%';
tela.parentNode.insertBefore(caixa,tela);
caixa.appendChild(tela);
tela.style.width='100%';tela.style.height='auto';tela.style.display='block';
function botao(rotulo,estilo,acao){
 const b=document.createElement('button');
 b.type='button';b.textContent=rotulo;b.setAttribute('aria-label',rotulo);
 b.style.cssText='position:absolute;z-index:3;min-width:48px;min-height:48px;'+
  'border-radius:999px;border:1px solid rgba(232,200,74,0.7);'+
  'background:rgba(14,13,12,0.55);color:#f3ede3;font-weight:800;'+
  'font-size:15px;touch-action:none;user-select:none;-webkit-user-select:none;'+estilo;
 const liga=e=>{e.preventDefault();tela.focus();acao(true);};
 const desliga=e=>{e.preventDefault();acao(false);};
 b.addEventListener('pointerdown',liga);
 b.addEventListener('pointerup',desliga);
 b.addEventListener('pointercancel',desliga);
 b.addEventListener('pointerleave',desliga);
 caixa.appendChild(b);
 return b;
}
const segura=tecla=>ligado=>{
 if(ligado)teclas.add(tecla);else teclas.delete(tecla);
};
botao('▲','left:64px;bottom:118px',segura('w'));
botao('▼','left:64px;bottom:56px',segura('s'));
botao('◀','left:6px;bottom:87px',segura('arrowleft'));
botao('▶','left:122px;bottom:87px',segura('arrowright'));
botao('ATIRAR','right:10px;bottom:96px;padding:0 14px',
 ligado=>{if(ligado)atira();});
botao('USAR','right:10px;bottom:36px;padding:0 14px',
 ligado=>{if(ligado)usa();});
reinicia();desenha();requestAnimationFrame(quadro);
})();
'''


# 24 técnicas do realismo (7.24), nomes em português como
# dado: cada uma é mecanismo no runtime gerado, não enfeite.
TECNICAS_DO_REALISMO = (
    "operacao-booleana", "chanfro", "kit-modular",
    "projecao-triplanar", "deslocamento", "ambientacao",
    "tracado-de-caminhos", "reducao-de-ruido",
    "poeira-em-suspensao", "anisotropia", "desgaste-de-borda",
    "mira-holografica", "recuo-por-mola", "luz-dinamica",
    "corpo-rigido", "simulacao-de-fluidos",
    "distorcao-de-calor", "paralaxe", "ricochete",
    "fratura-de-voronoi", "destruicao-procedural",
    "exposicao-automatica", "flare-anamorfico",
    "grao-de-filme",
    # reel @mmkddidatic (02/01/2027): truques nomeados
    "instanciamento", "marcha-de-raios",
    "sombra-por-oclusao", "tremor-de-camera",
    "vegetacao-procedural", "feixe-volumetrico")

_LABIRINTO_REALISTA_JS = r'''
(()=>{const cfg=__CONFIG__,cv=document.getElementById(__TELA__),pl=document.getElementById(__PLACAR__),ms=document.getElementById(__MENSAGEM__);if(!cv)return;
const gl=cv.getContext('webgl',{antialias:true});if(!gl){ms.textContent='WebGL não disponível neste navegador.';return}
gl.getExtension('OES_standard_derivatives');
const W=cv.width,H=cv.height,mapa=cfg.mapa.map(l=>l.split('')),MW=mapa[0].length,MH=mapa.length;
let px=1.5,py=1.5,ang=.18,pitch=0,vida=100,mun=24,chave=false,tempo=0,rodando=false,ultimo=0,recuo=0,recuoVel=0,clar=0,tremor=0,bob=0,morto=false;
const inimigos=[],itens=[],props=[],vidros=[],particulas=[],tochas=[];
mapa.forEach((l,y)=>l.forEach((c,x)=>{
 if(c==='J'){px=x+.5;py=y+.5;mapa[y][x]='.'}
 if(c==='I'){inimigos.push({x:x+.5,y:y+.5,vida:3,fase:Math.random()*6.28,flash:0});mapa[y][x]='.'}
 if('CMV'.includes(c)){itens.push({x:x+.5,y:y+.5,tipo:c});mapa[y][x]='.'}
 if(c==='B'){props.push({x:x+.5,y:y+.5,tipo:'barril',vida:2});mapa[y][x]='.'}
 if(c==='X'){props.push({x:x+.5,y:y+.5,tipo:'caixa',vida:2});mapa[y][x]='.'}
 if(c==='G'){vidros.push({x,y,quebrado:false});mapa[y][x]='.'}
}));
const parede=(x,y)=>{const c=(mapa[Math.floor(y)]||[])[Math.floor(x)];return c&&'#%&D'.includes(c)?c:null};
// tochas em paredes voltadas para corredor
for(let y=1;y<MH-1;y++)for(let x=1;x<MW-1;x++){if(!parede(x+.5,y+.5))continue;
 const dirs=[[0,1],[0,-1],[1,0],[-1,0]];
 for(const[dx,dy]of dirs){if(!parede(x+dx+.5,y+dy+.5)&&(x*7+y*13)%5===0){tochas.push({x:x+.5+dx*.56,y:y+.5+dy*.56,z:1.72,dx,dy,fase:x*1.7+y});break}}}
// ---------- texturas procedurais ----------
function telaTex(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return[c,c.getContext('2d')]}
let semente=1234567;const rnd=()=>{semente=(semente*1103515245+12345)&0x7fffffff;return semente/0x7fffffff};
function ruido(g,w,h,n,alfa,claro){for(let i=0;i<n;i++){const v=rnd();g.fillStyle=claro&&v>.5?`rgba(255,246,225,${alfa*rnd()})`:`rgba(0,0,0,${alfa*rnd()})`;g.fillRect(rnd()*w,rnd()*h,1+rnd()*3,1+rnd()*3)}}
function manchas(g,w,h,n,cor,alfa,rmax){for(let i=0;i<n;i++){const x=rnd()*w,y=rnd()*h,r=8+rnd()*rmax,gr=g.createRadialGradient(x,y,0,x,y,r);gr.addColorStop(0,cor.replace('A',alfa*rnd()));gr.addColorStop(1,cor.replace('A',0));g.fillStyle=gr;g.beginPath();g.arc(x,y,r,0,7);g.fill()}}
function pedra(base,mortar,musgo){const[c,g]=telaTex(512,512);g.fillStyle=mortar;g.fillRect(0,0,512,512);
 const linhas=6;for(let j=0;j<linhas;j++){const y=j*512/linhas,hh=512/linhas,des=(j%2)*128;
  for(let i=-1;i<3;i++){const x=i*256+des,l=0.82+rnd()*.36;
   const gr=g.createLinearGradient(x,y,x+248,y+hh);gr.addColorStop(0,`rgb(${base[0]*l|0},${base[1]*l|0},${base[2]*l|0})`);gr.addColorStop(.5,`rgb(${base[0]*(l+.14)|0},${base[1]*(l+.14)|0},${base[2]*(l+.12)|0})`);gr.addColorStop(1,`rgb(${base[0]*(l-.12)|0},${base[1]*(l-.12)|0},${base[2]*(l-.1)|0})`);
   g.fillStyle=gr;g.fillRect(x+4,y+4,248,hh-8);
   g.fillStyle='rgba(255,244,214,.20)';g.fillRect(x+4,y+4,248,3);g.fillRect(x+4,y+4,3,hh-8);
   g.fillStyle='rgba(0,0,0,.38)';g.fillRect(x+4,y+hh-7,248,3);g.fillRect(x+249,y+4,3,hh-8);
   for(let k=0;k<26;k++){g.strokeStyle=`rgba(0,0,0,${.05+rnd()*.12})`;g.beginPath();let cx=x+10+rnd()*230,cy=y+8+rnd()*(hh-16);g.moveTo(cx,cy);for(let s2=0;s2<4;s2++){cx+=(rnd()-.5)*36;cy+=(rnd()-.5)*14;g.lineTo(cx,cy)}g.stroke()}
  }}
 ruido(g,512,512,9000,.16,true);manchas(g,512,512,26,'rgba(20,16,10,A)',.34,90);manchas(g,512,512,16,'rgba(255,240,210,A)',.10,70);
 if(musgo){for(let i=0;i<260;i++){const y=512-Math.pow(rnd(),2)*190;g.fillStyle=`rgba(${34+rnd()*30|0},${74+rnd()*44|0},${30+rnd()*22|0},${.25+rnd()*.5})`;g.beginPath();g.arc(rnd()*512,y,2+rnd()*9,0,7);g.fill()}}
 const gr2=g.createLinearGradient(0,380,0,512);gr2.addColorStop(0,'rgba(0,0,0,0)');gr2.addColorStop(1,'rgba(0,0,0,.42)');g.fillStyle=gr2;g.fillRect(0,380,512,132);
 return c}
function metal(){const[c,g]=telaTex(512,512);const gr=g.createLinearGradient(0,0,512,512);gr.addColorStop(0,'#6d7683');gr.addColorStop(.45,'#454c57');gr.addColorStop(.55,'#79828f');gr.addColorStop(1,'#39404a');g.fillStyle=gr;g.fillRect(0,0,512,512);
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){const x=i*128,y=j*128;g.strokeStyle='rgba(12,14,18,.85)';g.lineWidth=5;g.strokeRect(x+3,y+3,122,122);g.strokeStyle='rgba(230,238,248,.28)';g.lineWidth=2;g.strokeRect(x+7,y+7,114,114);
  [[16,16],[112,16],[16,112],[112,112]].forEach(([rx,ry])=>{const rg=g.createRadialGradient(x+rx-3,y+ry-3,1,x+rx,y+ry,9);rg.addColorStop(0,'#e8eef6');rg.addColorStop(.55,'#7d8794');rg.addColorStop(1,'#22262d');g.fillStyle=rg;g.beginPath();g.arc(x+rx,y+ry,8,0,7);g.fill()})}
 for(let i=0;i<70;i++){const x=rnd()*512;g.strokeStyle=`rgba(146,82,40,${.12+rnd()*.3})`;g.lineWidth=1+rnd()*5;g.beginPath();g.moveTo(x,rnd()*300);g.lineTo(x+(rnd()-.5)*24,300+rnd()*212);g.stroke()}
 ruido(g,512,512,5000,.13,true);manchas(g,512,512,20,'rgba(120,62,28,A)',.30,80);return c}
function madeira(porta){const[c,g]=telaTex(512,512);
 for(let i=0;i<6;i++){const x=i*512/6,l=.8+rnd()*.4,gr=g.createLinearGradient(x,0,x+85,0);gr.addColorStop(0,`rgb(${96*l|0},${64*l|0},${36*l|0})`);gr.addColorStop(.5,`rgb(${128*l|0},${88*l|0},${50*l|0})`);gr.addColorStop(1,`rgb(${84*l|0},${54*l|0},${30*l|0})`);g.fillStyle=gr;g.fillRect(x,0,86,512);
  for(let k=0;k<34;k++){g.strokeStyle=`rgba(46,26,12,${.14+rnd()*.3})`;g.lineWidth=1+rnd()*2;g.beginPath();let gx=x+6+rnd()*74;g.moveTo(gx,0);for(let y=0;y<=512;y+=64)g.lineTo(gx+Math.sin(y*.02+k)*5,y);g.stroke()}
  g.fillStyle='rgba(0,0,0,.55)';g.fillRect(x,0,3,512)}
 ruido(g,512,512,4200,.13,true);
 if(porta){[58,246,434].forEach(y=>{const gr=g.createLinearGradient(0,y,0,y+44);gr.addColorStop(0,'#59616c');gr.addColorStop(.5,'#2c313a');gr.addColorStop(1,'#171b21');g.fillStyle=gr;g.fillRect(0,y,512,44);
   for(let x=34;x<512;x+=64){const rg=g.createRadialGradient(x-3,y+18,1,x,y+22,10);rg.addColorStop(0,'#f2d98c');rg.addColorStop(.5,'#a97f2c');rg.addColorStop(1,'#4c380f');g.fillStyle=rg;g.beginPath();g.arc(x,y+22,9,0,7);g.fill()}});
  g.strokeStyle='#c9a13c';g.lineWidth=7;g.beginPath();g.arc(256,256,72,0,7);g.stroke();g.fillStyle='#e7c65e';g.beginPath();g.arc(256,256,16,0,7);g.fill();
  g.strokeStyle='rgba(231,198,94,.85)';g.lineWidth=5;g.beginPath();g.moveTo(256,184);g.lineTo(256,328);g.moveTo(184,256);g.lineTo(328,256);g.stroke()}
 return c}
function chao(){const[c,g]=telaTex(512,512);g.fillStyle='#241e18';g.fillRect(0,0,512,512);
 for(let j=0;j<4;j++)for(let i=0;i<4;i++){const x=i*128+(j%2)*18-9,y=j*128,l=.78+rnd()*.44,gr=g.createRadialGradient(x+64,y+64,8,x+64,y+64,96);gr.addColorStop(0,`rgb(${104*l|0},${92*l|0},${76*l|0})`);gr.addColorStop(1,`rgb(${58*l|0},${50*l|0},${42*l|0})`);g.fillStyle=gr;
  g.beginPath();g.roundRect(x+5,y+5,118,118,16);g.fill();g.strokeStyle='rgba(255,240,210,.14)';g.lineWidth=2;g.stroke()}
 ruido(g,512,512,10000,.17,true);manchas(g,512,512,30,'rgba(8,10,14,A)',.4,110);manchas(g,512,512,14,'rgba(70,96,52,A)',.25,70);return c}
function grama(){const[c,g]=telaTex(256,256);g.clearRect(0,0,256,256);
 for(let i=0;i<340;i++){const x=8+rnd()*240,h=70+rnd()*180,cur=(rnd()-.5)*70,verde=70+rnd()*90;
  g.strokeStyle=`rgba(${verde*.45|0},${verde|0},${verde*.42|0},.96)`;g.lineWidth=2.4+rnd()*2.6;g.beginPath();g.moveTo(x,256);g.quadraticCurveTo(x+cur*.3,256-h*.6,x+cur,256-h);g.stroke()}
 for(let i=0;i<26;i++){g.fillStyle=rnd()>.5?'#e8d98a':'#c9d6ff';g.beginPath();g.arc(rnd()*256,120+rnd()*110,2.4,0,7);g.fill()}
 return c}
function guardiao(){const[c,g]=telaTex(384,512);g.clearRect(0,0,384,512);
 const manto=g.createLinearGradient(0,60,0,512);manto.addColorStop(0,'#2b2e38');manto.addColorStop(.55,'#171922');manto.addColorStop(1,'#0a0b10');
 g.fillStyle=manto;g.beginPath();g.moveTo(192,38);g.quadraticCurveTo(286,70,300,190);g.quadraticCurveTo(322,360,338,512);g.lineTo(292,470);g.lineTo(252,512);g.lineTo(206,466);g.lineTo(160,512);g.lineTo(118,466);g.lineTo(72,512);g.quadraticCurveTo(66,340,88,190);g.quadraticCurveTo(100,72,192,38);g.fill();
 for(let i=0;i<26;i++){g.strokeStyle=`rgba(190,200,225,${.04+rnd()*.09})`;g.lineWidth=3+rnd()*7;g.beginPath();const x=92+rnd()*200;g.moveTo(x,130);g.quadraticCurveTo(x+(rnd()-.5)*50,320,x+(rnd()-.5)*80,505);g.stroke()}
 // capuz e rosto
 const cap=g.createRadialGradient(170,86,8,192,118,96);cap.addColorStop(0,'#454b5c');cap.addColorStop(.65,'#20232e');cap.addColorStop(1,'#0d0f16');g.fillStyle=cap;g.beginPath();g.ellipse(192,116,82,92,0,0,7);g.fill();
 g.fillStyle='#05060a';g.beginPath();g.ellipse(192,128,55,68,0,0,7);g.fill();
 g.shadowColor='#ffcf4d';g.shadowBlur=22;g.fillStyle='#ffe27a';g.beginPath();g.ellipse(170,122,9,5,0,0,7);g.ellipse(214,122,9,5,0,0,7);g.fill();g.shadowBlur=0;
 // armadura
 for(let j=0;j<4;j++){const y=212+j*44,w2=118-j*10,gr=g.createLinearGradient(192-w2,y,192+w2,y+42);gr.addColorStop(0,'#39404e');gr.addColorStop(.5,'#8d97a8');gr.addColorStop(1,'#2c323e');g.fillStyle=gr;g.beginPath();g.roundRect(192-w2,y,w2*2,40,14);g.fill();g.strokeStyle='rgba(10,12,16,.8)';g.stroke()}
 g.fillStyle='#c9a13c';g.beginPath();g.arc(192,244,17,0,7);g.fill();g.fillStyle='#5d430e';g.beginPath();g.arc(192,244,8,0,7);g.fill();
 // braços e garras
 [-1,1].forEach(lado=>{g.strokeStyle='#191c26';g.lineWidth=42;g.lineCap='round';g.beginPath();g.moveTo(192+lado*104,226);g.quadraticCurveTo(192+lado*142,330,192+lado*126,414);g.stroke();
  g.strokeStyle='#aeb8c8';g.lineWidth=6;for(let k=-1;k<2;k++){g.beginPath();g.moveTo(192+lado*126+k*13,424);g.quadraticCurveTo(192+lado*132+k*18,462,192+lado*118+k*22,488);g.stroke()}});
 ruido(g,384,512,1600,.10,true);return c}
function armaTex(){const[c,g]=telaTex(640,640);g.clearRect(0,0,640,640);
 const cx=320;
 // coronha e corpo em perspectiva
 let gr=g.createLinearGradient(cx-150,640,cx+150,250);gr.addColorStop(0,'#3a2413');gr.addColorStop(.5,'#7a4c24');gr.addColorStop(1,'#4a2d16');g.fillStyle=gr;
 g.beginPath();g.moveTo(cx-168,640);g.quadraticCurveTo(cx-118,430,cx-58,330);g.lineTo(cx+58,330);g.quadraticCurveTo(cx+118,430,cx+168,640);g.closePath();g.fill();
 for(let i=0;i<44;i++){g.strokeStyle=`rgba(30,16,6,${.16+rnd()*.28})`;g.lineWidth=2;g.beginPath();const x=cx-130+rnd()*260;g.moveTo(x,640);g.quadraticCurveTo(x+(rnd()-.5)*40,470,cx+(rnd()-.5)*90,345);g.stroke()}
 // guarda-mão de madeira
 gr=g.createLinearGradient(cx-64,0,cx+64,0);gr.addColorStop(0,'#4a2c14');gr.addColorStop(.42,'#96602e');gr.addColorStop(.58,'#7c4c22');gr.addColorStop(1,'#38200e');g.fillStyle=gr;
 g.beginPath();g.moveTo(cx-64,356);g.lineTo(cx-34,168);g.lineTo(cx+34,168);g.lineTo(cx+64,356);g.closePath();g.fill();
 for(let i=0;i<30;i++){g.strokeStyle=`rgba(40,20,7,${.2+rnd()*.3})`;g.beginPath();const x=cx-52+rnd()*104;g.moveTo(x,352);g.lineTo(cx+(x-cx)*.45,176);g.stroke()}
 // cano metálico
 gr=g.createLinearGradient(cx-26,0,cx+26,0);gr.addColorStop(0,'#11141a');gr.addColorStop(.34,'#788394');gr.addColorStop(.5,'#d7e0ec');gr.addColorStop(.66,'#596270');gr.addColorStop(1,'#0c0f14');g.fillStyle=gr;
 g.beginPath();g.moveTo(cx-25,330);g.lineTo(cx-11,58);g.lineTo(cx+11,58);g.lineTo(cx+25,330);g.closePath();g.fill();
 g.fillStyle='#05070a';g.beginPath();g.ellipse(cx,58,12,6,0,0,7);g.fill();g.strokeStyle='#aeb9ca';g.lineWidth=3;g.beginPath();g.ellipse(cx,58,12,6,0,0,7);g.stroke();
 // ferrolho, mira, detalhes
 gr=g.createLinearGradient(cx-70,300,cx+70,430);gr.addColorStop(0,'#697386');gr.addColorStop(.5,'#242a35');gr.addColorStop(1,'#4c5566');g.fillStyle=gr;g.beginPath();g.roundRect(cx-46,330,92,74,14);g.fill();
 g.fillStyle='#151a22';g.fillRect(cx-5,96,10,54);g.fillStyle='#ff5347';g.beginPath();g.arc(cx,92,6,0,7);g.fill();
 g.strokeStyle='rgba(255,90,76,.9)';g.lineWidth=3;g.beginPath();g.arc(cx,92,24,0,7);g.stroke();
 // luvas
 [-1,1].forEach(lado=>{const hx=cx+lado*132,hy=612;const hg=g.createRadialGradient(hx-24,hy-34,8,hx,hy,105);hg.addColorStop(0,'#5c4630');hg.addColorStop(.6,'#33241a');hg.addColorStop(1,'#17100b');g.fillStyle=hg;
  g.beginPath();g.ellipse(hx,hy,86,104,lado*.28,0,7);g.fill();
  for(let k=0;k<4;k++){g.strokeStyle='rgba(12,8,5,.75)';g.lineWidth=7;g.beginPath();g.moveTo(hx-lado*54,hy-58+k*30);g.quadraticCurveTo(hx-lado*8,hy-70+k*30,hx+lado*38,hy-46+k*30);g.stroke()}
  g.strokeStyle='rgba(230,200,150,.28)';g.lineWidth=3;g.beginPath();g.ellipse(hx,hy,80,98,lado*.28,Math.PI*1.05,Math.PI*1.55);g.stroke()});
 return c}
function spriteSimples(desenho){const[c,g]=telaTex(256,256);g.clearRect(0,0,256,256);desenho(g);return c}
const TEX={
 pedra:pedra([104,97,86],'#3a332b',true),escura:pedra([74,70,82],'#26242e',true),metal:metal(),porta:madeira(true),madeira:madeira(false),chao:chao(),grama:grama(),guardiao:guardiao(),arma:armaTex(),
 barril:(()=>{const c=madeira(false),g=c.getContext('2d');[52,226,400].forEach(y=>{const gr=g.createLinearGradient(0,y,0,y+34);gr.addColorStop(0,'#7b8492');gr.addColorStop(.5,'#303641');gr.addColorStop(1,'#151a21');g.fillStyle=gr;g.fillRect(0,y,512,34)});return c})(),
 caixa:(()=>{const c=madeira(false),g=c.getContext('2d');g.strokeStyle='#3d2712';g.lineWidth=42;g.strokeRect(21,21,470,470);g.beginPath();g.moveTo(0,0);g.lineTo(512,512);g.moveTo(512,0);g.lineTo(0,512);g.stroke();return c})(),
 chave:spriteSimples(g=>{g.shadowColor='#ffcf4d';g.shadowBlur=26;g.strokeStyle='#e7c65e';g.lineWidth=20;g.beginPath();g.arc(92,128,52,0,7);g.stroke();g.beginPath();g.moveTo(138,128);g.lineTo(228,128);g.moveTo(196,128);g.lineTo(196,172);g.moveTo(228,128);g.lineTo(228,184);g.stroke()}),
 municao:spriteSimples(g=>{g.fillStyle='#3d4a2e';g.beginPath();g.roundRect(38,92,180,104,12);g.fill();g.fillStyle='#c9a13c';g.font='bold 44px sans-serif';g.textAlign='center';g.fillText('24',128,158);for(let i=0;i<5;i++){g.fillStyle='#d8b45a';g.fillRect(62+i*28,52,15,44);g.fillStyle='#8a5a24';g.fillRect(62+i*28,88,15,12)}}),
 vida:spriteSimples(g=>{g.fillStyle='#e8e2d4';g.beginPath();g.roundRect(48,68,160,128,16);g.fill();g.fillStyle='#b3312a';g.fillRect(112,88,32,88);g.fillRect(84,116,88,32)}),
 chama:spriteSimples(g=>{let gr=g.createRadialGradient(128,150,4,128,140,112);gr.addColorStop(0,'rgba(255,255,235,1)');gr.addColorStop(.28,'rgba(255,196,72,.95)');gr.addColorStop(.62,'rgba(238,106,28,.55)');gr.addColorStop(1,'rgba(180,40,8,0)');g.fillStyle=gr;g.beginPath();g.moveTo(128,8);g.quadraticCurveTo(196,118,178,182);g.quadraticCurveTo(160,238,128,244);g.quadraticCurveTo(92,236,76,180);g.quadraticCurveTo(58,112,128,8);g.fill()}),
 fumaca:spriteSimples(g=>{const gr=g.createRadialGradient(128,128,4,128,128,124);gr.addColorStop(0,'rgba(225,228,235,.55)');gr.addColorStop(1,'rgba(225,228,235,0)');g.fillStyle=gr;g.beginPath();g.arc(128,128,124,0,7);g.fill()}),
 sombra:spriteSimples(g=>{const gr=g.createRadialGradient(128,128,4,128,128,124);gr.addColorStop(0,'rgba(0,0,0,.62)');gr.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=gr;g.beginPath();g.arc(128,128,124,0,7);g.fill()})
};
function texturaGL(c,rep){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,rep?gl.REPEAT:gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,rep?gl.REPEAT:gl.CLAMP_TO_EDGE);
 if((c.width&(c.width-1))===0&&(c.height&(c.height-1))===0)gl.generateMipmap(gl.TEXTURE_2D);else gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);return t}
const MAT={};
[['pedra',1,.06],['escura',1,.05],['metal',1,.85],['porta',0,.18],['madeira',1,.08],['chao',1,.38],['barril',1,.14],['caixa',0,.06]].forEach(([n,rep,spec])=>MAT[n]={tex:texturaGL(TEX[n],rep),spec,opaco:true});
[['grama',0],['guardiao',0],['chave',0],['municao',0],['vida',0],['chama',0],['fumaca',0],['sombra',0],['arma',0]].forEach(([n])=>MAT[n]={tex:texturaGL(TEX[n],false),spec:0,alpha:true});
// ---------- shaders ----------
function programa(vs,fs){function sh(tipo,src){const s=gl.createShader(tipo);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(s));return s}
 const p=gl.createProgram();gl.attachShader(p,sh(gl.VERTEX_SHADER,vs));gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs));gl.linkProgram(p);
 const u={};const n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);for(let i=0;i<n;i++){const inf=gl.getActiveUniform(p,i);u[inf.name]=gl.getUniformLocation(p,inf.name)}
 return{p,u}}
const VS=`attribute vec3 pos;attribute vec3 nor;attribute vec2 uv;uniform mat4 mvp;uniform mat4 modelo;uniform float tempo;uniform float vento;
varying vec3 vPos;varying vec3 vNor;varying vec2 vUv;
void main(){vec3 p=pos;if(vento>0.5){p.x+=sin(tempo*1.7+pos.x*2.1+pos.z*1.3)*0.045*uv.y;p.z+=cos(tempo*1.3+pos.z*2.4)*0.03*uv.y;}
 vec4 wp=modelo*vec4(p,1.0);vPos=wp.xyz;vNor=normalize(nor);vUv=uv;gl_Position=mvp*vec4(p,1.0);}`;
const FS=`#extension GL_OES_standard_derivatives:enable
precision highp float;varying vec3 vPos;varying vec3 vNor;varying vec2 vUv;
uniform sampler2D tex;uniform sampler2D sombraTex;uniform mat4 luzMvp;uniform vec3 olho;uniform vec3 solDir;uniform float spec;uniform float alphaTeste;uniform float emissivo;uniform float tempo;
uniform vec4 tochas[6];uniform float clar;
float desembrulha(vec4 v){return dot(v,vec4(1.0,1.0/255.0,1.0/65025.0,1.0/16581375.0));}
void main(){vec4 cor=texture2D(tex,vUv);if(alphaTeste>0.5&&cor.a<0.42)discard;
 vec3 N=normalize(vNor);
 // relevo pela luminância da textura (bump por derivada)
 float lum=dot(cor.rgb,vec3(.299,.587,.114));
 vec3 dpx=dFdx(vPos),dpy=dFdy(vPos);float dlx=dFdx(lum),dly=dFdy(lum);
 vec3 r1=cross(dpy,N),r2=cross(N,dpx);float det=dot(dpx,r1);
 if(abs(det)>1e-6){vec3 grad=(r1*dlx+r2*dly)/det;N=normalize(N-grad*0.55);}
 vec3 V=normalize(olho-vPos);
 float dif=max(dot(N,solDir),0.0);
 // sombra do sol (mapa de sombra PCF)
 vec4 lp=luzMvp*vec4(vPos,1.0);vec3 proj=lp.xyz/lp.w*0.5+0.5;float sombra=1.0;
 if(proj.x>0.0&&proj.x<1.0&&proj.y>0.0&&proj.y<1.0&&proj.z<1.0){float soma=0.0;
  for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){float prof=desembrulha(texture2D(sombraTex,proj.xy+vec2(float(i),float(j))/1024.0));soma+=proj.z-0.0016>prof?0.32:1.0;}
  sombra=soma/9.0;}
 vec3 luz=vec3(0.30,0.34,0.44)*(0.55+0.45*N.y)+vec3(1.05,0.82,0.58)*dif*sombra;
 vec3 Hv=normalize(solDir+V);luz+=vec3(1.0,0.88,0.68)*pow(max(dot(N,Hv),0.0),42.0)*spec*sombra;
 for(int i=0;i<6;i++){vec3 tp=tochas[i].xyz;float d=length(tp-vPos);if(d<7.0){vec3 L=(tp-vPos)/max(d,0.001);
   float at=tochas[i].w/(1.0+d*d*0.55);luz+=vec3(1.0,0.58,0.24)*max(dot(N,L),0.0)*at;
   vec3 H2=normalize(L+V);luz+=vec3(1.0,0.62,0.3)*pow(max(dot(N,H2),0.0),30.0)*spec*at;}}
 float dist=length(olho-vPos);
 vec3 final=cor.rgb*luz+cor.rgb*emissivo;
 float nevoa=1.0-exp(-dist*0.055);final=mix(final,vec3(0.13,0.14,0.20),nevoa*0.72);
 gl_FragColor=vec4(final,alphaTeste>0.5?cor.a:1.0);}`;
const prog=programa(VS,FS);
const progProf=programa(`attribute vec3 pos;attribute vec3 nor;attribute vec2 uv;uniform mat4 mvp;varying vec2 vUv;void main(){vUv=uv;gl_Position=mvp*vec4(pos+nor*0.0,1.0);}`,
`precision highp float;varying vec2 vUv;uniform sampler2D tex;uniform float alphaTeste;
vec4 embrulha(float d){vec4 v=fract(d*vec4(1.0,255.0,65025.0,16581375.0));v-=v.yzww*vec4(1.0/255.0,1.0/255.0,1.0/255.0,0.0);return v;}
void main(){if(alphaTeste>0.5&&texture2D(tex,vUv).a<0.42)discard;gl_FragColor=embrulha(gl_FragCoord.z);}`);
const progPos=programa(`attribute vec2 pos;attribute vec2 uv;varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(pos,0.0,1.0);}`,
`precision highp float;varying vec2 vUv;uniform sampler2D tex;uniform float tempo;uniform float clar;uniform float dano;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
void main(){vec2 d=vUv-0.5;float r2=dot(d,d);
 vec2 uv=vUv+d*r2*0.055; // distorção de lente leve
 float aber=0.0016+r2*0.004;
 vec3 cor;cor.r=texture2D(tex,uv+d*aber).r;cor.g=texture2D(tex,uv).g;cor.b=texture2D(tex,uv-d*aber).b;
 cor=cor/(cor+0.72)*1.72; // curva de exposição (tone mapping)
 cor=mix(cor,cor*vec3(1.03,1.0,0.96),0.4);
 cor+=(hash(vUv*vec2(1920.0,1080.0)+fract(tempo))-0.5)*0.028; // grão
 cor*=1.0-r2*0.62; // vinheta
 cor+=vec3(1.0,0.72,0.34)*clar*0.10;
 cor=mix(cor,vec3(0.45,0.05,0.04),dano*0.45);
 gl_FragColor=vec4(cor,1.0);}`);
const progSprite=programa(`attribute vec3 pos;attribute vec4 cor;attribute float tam;uniform mat4 mvp;varying vec4 vCor;
void main(){vCor=cor;vec4 p=mvp*vec4(pos,1.0);gl_PointSize=tam/max(0.4,-p.z);gl_Position=p;}`,
`precision highp float;varying vec4 vCor;uniform sampler2D tex;
void main(){vec4 t=texture2D(tex,gl_PointCoord);gl_FragColor=vec4(vCor.rgb,vCor.a*t.a);}`);
// FBO cena + sombra
function fbo(w,h){const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 const f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);
 const rb=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,rb);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,w,h);
 gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,rb);gl.bindFramebuffer(gl.FRAMEBUFFER,null);return{f,t}}
const cenaFbo=fbo(W,H),sombraFbo=fbo(1024,1024);
// ---------- matrizes ----------
const I=()=>[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
function mul(a,b){const o=new Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+r]*b[c*4+k];o[c*4+r]=s}return o}
function persp(fov,asp,n,f){const t=1/Math.tan(fov/2);return[t/asp,0,0,0,0,t,0,0,0,0,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]}
function ortho(l,r,b,t,n,f){return[2/(r-l),0,0,0,0,2/(t-b),0,0,0,0,-2/(f-n),0,-(r+l)/(r-l),-(t+b)/(t-b),-(f+n)/(f-n),1]}
function olha(olho,alvo,cima){let zx=olho[0]-alvo[0],zy=olho[1]-alvo[1],zz=olho[2]-alvo[2];let l=Math.hypot(zx,zy,zz);zx/=l;zy/=l;zz/=l;
 let xx=cima[1]*zz-cima[2]*zy,xy=cima[2]*zx-cima[0]*zz,xz=cima[0]*zy-cima[1]*zx;l=Math.hypot(xx,xy,xz)||1;xx/=l;xy/=l;xz/=l;
 const yx=zy*xz-zz*xy,yy=zz*xx-zx*xz,yz=zx*xy-zy*xx;
 return[xx,yx,zx,0,xy,yy,zy,0,xz,yz,zz,0,-(xx*olho[0]+xy*olho[1]+xz*olho[2]),-(yx*olho[0]+yy*olho[1]+yz*olho[2]),-(zx*olho[0]+zy*olho[1]+zz*olho[2]),1]}
function trans(x,y,z){const m=I();m[12]=x;m[13]=y;m[14]=z;return m}
function rotY(a){const c=Math.cos(a),s=Math.sin(a);return[c,0,-s,0,0,1,0,0,s,0,c,0,0,0,0,1]}
// ---------- geometria ----------
function lote(){return{verts:[]}}
function quad(L,a,b,c,d,n,uvs){uvs=uvs||[[0,0],[1,0],[1,1],[0,1]];
 [a,b,c,a,c,d].forEach((p,i)=>{const u=uvs[[0,1,2,0,2,3][i]];L.verts.push(p[0],p[1],p[2],n[0],n[1],n[2],u[0],u[1])})}
function caixa(L,cx,cy,cz,sx,sy,sz,uvRep){const x0=cx-sx/2,x1=cx+sx/2,y0=cy-sy/2,y1=cy+sy/2,z0=cz-sz/2,z1=cz+sz/2,r=uvRep||1;
 quad(L,[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1],[0,0,1],[[0,0],[r,0],[r,r],[0,r]]);
 quad(L,[x1,y0,z0],[x0,y0,z0],[x0,y1,z0],[x1,y1,z0],[0,0,-1],[[0,0],[r,0],[r,r],[0,r]]);
 quad(L,[x1,y0,z1],[x1,y0,z0],[x1,y1,z0],[x1,y1,z1],[1,0,0],[[0,0],[r,0],[r,r],[0,r]]);
 quad(L,[x0,y0,z0],[x0,y0,z1],[x0,y1,z1],[x0,y1,z0],[-1,0,0],[[0,0],[r,0],[r,r],[0,r]]);
 quad(L,[x0,y1,z1],[x1,y1,z1],[x1,y1,z0],[x0,y1,z0],[0,1,0],[[0,0],[r,0],[r,r],[0,r]]);
 quad(L,[x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x0,y0,z1],[0,-1,0],[[0,0],[r,0],[r,r],[0,r]])}
function cilindro(L,cx,cy,cz,raio,alt,seg){for(let i=0;i<seg;i++){const a0=i/seg*6.283,a1=(i+1)/seg*6.283;
 const p=(a,y)=>[cx+Math.cos(a)*raio,y,cz+Math.sin(a)*raio],n=[Math.cos((a0+a1)/2),0,Math.sin((a0+a1)/2)];
 quad(L,p(a0,cy-alt/2),p(a1,cy-alt/2),p(a1,cy+alt/2),p(a0,cy+alt/2),n,[[i/seg*2,0],[(i+1)/seg*2,0],[(i+1)/seg*2,1],[i/seg*2,1]]);
 quad(L,[cx,cy+alt/2,cz],p(a0,cy+alt/2),p(a1,cy+alt/2),[cx,cy+alt/2,cz],[0,1,0],[[.5,.5],[.5+Math.cos(a0)*.5,.5+Math.sin(a0)*.5],[.5+Math.cos(a1)*.5,.5+Math.sin(a1)*.5],[.5,.5]])}}
function bufferDe(verts){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.STATIC_DRAW);return{b,n:verts.length/8}}
let estatico={};
function construirEstatico(){
 const lotes={pedra:lote(),escura:lote(),metal:lote(),porta:lote(),chao:lote(),madeira:lote()};
 const ALT=2.35;
 for(let y=0;y<MH;y++)for(let x=0;x<MW;x++){const c=mapa[y][x];if(!'#%&D'.includes(c))continue;
  const mat=c==='#'?'pedra':c==='%'?'metal':c==='&'?'escura':'porta',L=lotes[mat];
  const livre=(dx,dy)=>!parede(x+dx+.5,y+dy+.5);
  if(livre(0,1))quad(L,[x,0,y+1],[x+1,0,y+1],[x+1,ALT,y+1],[x,ALT,y+1],[0,0,1],[[0,0],[1.7,0],[1.7,1.7],[0,1.7]]);
  if(livre(0,-1))quad(L,[x+1,0,y],[x,0,y],[x,ALT,y],[x+1,ALT,y],[0,0,-1],[[0,0],[1.7,0],[1.7,1.7],[0,1.7]]);
  if(livre(1,0))quad(L,[x+1,0,y+1],[x+1,0,y],[x+1,ALT,y],[x+1,ALT,y+1],[1,0,0],[[0,0],[1.7,0],[1.7,1.7],[0,1.7]]);
  if(livre(-1,0))quad(L,[x,0,y],[x,0,y+1],[x,ALT,y+1],[x,ALT,y],[-1,0,0],[[0,0],[1.7,0],[1.7,1.7],[0,1.7]]);
  // topo e cornija de pedra
  quad(lotes.escura,[x-.03,ALT,y+1.03],[x+1.03,ALT,y+1.03],[x+1.03,ALT,y-.03],[x-.03,ALT,y-.03],[0,1,0],[[0,0],[1,0],[1,1],[0,1]]);
  caixa(lotes.escura,x+.5,ALT+.07,y+.5,1.1,.14,1.1,.5);
  // rodapé escuro
  if(livre(0,1))quad(lotes.escura,[x,0,y+1.012],[x+1,0,y+1.012],[x+1,.34,y+1.012],[x,.34,y+1.012],[0,0,1],[[0,0],[1,0],[1,.3],[0,.3]]);
  if(livre(0,-1))quad(lotes.escura,[x+1,0,y-.012],[x,0,y-.012],[x,.34,y-.012],[x+1,.34,y-.012],[0,0,-1],[[0,0],[1,0],[1,.3],[0,.3]]);
  if(livre(1,0))quad(lotes.escura,[x+1.012,0,y+1],[x+1.012,0,y],[x+1.012,.34,y],[x+1.012,.34,y+1],[1,0,0],[[0,0],[1,0],[1,.3],[0,.3]]);
  if(livre(-1,0))quad(lotes.escura,[x-.012,0,y],[x-.012,0,y+1],[x-.012,.34,y+1],[x-.012,.34,y],[-1,0,0],[[0,0],[1,0],[1,.3],[0,.3]]);
 }
 // chão
 quad(lotes.chao,[-6,0,MH+6],[MW+6,0,MH+6],[MW+6,0,-6],[-6,0,-6],[0,1,0],[[0,0],[MW+12,0],[MW+12,MH+12],[0,MH+12]]);
 // suportes das tochas
 tochas.forEach(t=>{caixa(lotes.madeira,t.x-t.dx*.1,1.42,t.y-t.dy*.1,.09,.62,.09,.3)});
 estatico={};for(const n in lotes)if(lotes[n].verts.length)estatico[n]=bufferDe(lotes[n].verts);
}
construirEstatico();
// vegetação fixa (posições determinísticas em células livres, perto das paredes)
const plantas=[];{let sd=987654;const r2=()=>{sd=(sd*1103515245+12345)&0x7fffffff;return sd/0x7fffffff};
 for(let i=0;i<520;i++){const x=.25+r2()*(MW-.5),y=.25+r2()*(MH-.5);if(parede(x,y))continue;
  const pertoParede=parede(x+.55,y)||parede(x-.55,y)||parede(x,y+.55)||parede(x,y-.55);
  if(!pertoParede&&r2()>.25)continue;plantas.push({x,y,rot:r2()*3.14,tam:.26+r2()*.36})}}
const arbustos=[];{let sd=24680;const r2=()=>{sd=(sd*1103515245+12345)&0x7fffffff;return sd/0x7fffffff};
 for(let i=0;i<46;i++){const x=.4+r2()*(MW-.8),y=.4+r2()*(MH-.8);if(parede(x,y))continue;arbustos.push({x,y,tam:.5+r2()*.55})}}
// céu: cúpula com gradiente por vértice via textura gerada
const ceuTex=(()=>{const[c,g]=telaTex(512,256);const gr=g.createLinearGradient(0,0,0,256);
 gr.addColorStop(0,'#1b2a4a');gr.addColorStop(.42,'#4a5a7d');gr.addColorStop(.68,'#c98a4e');gr.addColorStop(.82,'#e8b06a');gr.addColorStop(1,'#5a4632');g.fillStyle=gr;g.fillRect(0,0,512,256);
 for(let i=0;i<130;i++){g.fillStyle=`rgba(255,255,255,${rnd()*.5})`;g.fillRect(rnd()*512,rnd()*90,1.6,1.6)}
 for(let i=0;i<46;i++){const x=rnd()*512,y=36+rnd()*120,r=26+rnd()*70;const cg=g.createRadialGradient(x,y,2,x,y,r);cg.addColorStop(0,'rgba(255,226,196,.34)');cg.addColorStop(1,'rgba(255,226,196,0)');g.fillStyle=cg;g.beginPath();g.ellipse(x,y,r*1.9,r*.42,0,0,7);g.fill()}
 const sol=g.createRadialGradient(128,196,2,128,196,74);sol.addColorStop(0,'rgba(255,250,224,1)');sol.addColorStop(.18,'rgba(255,214,140,.9)');sol.addColorStop(1,'rgba(255,170,80,0)');g.fillStyle=sol;g.beginPath();g.arc(128,196,74,0,7);g.fill();
 // montanhas distantes
 g.fillStyle='#2c3348';g.beginPath();g.moveTo(0,256);for(let x=0;x<=512;x+=32)g.lineTo(x,196+Math.sin(x*.021)*26+rnd()*14);g.lineTo(512,256);g.fill();
 return texturaGL(c,true)})();
MAT.ceu={tex:ceuTex,spec:0,emissivo:1};
// ---------- desenho ----------
const solDir=(()=>{const v=[-.55,.72,-.42],l=Math.hypot(...v);return v.map(x=>x/l)})();
function limparAtributos(){for(let i=0;i<8;i++)gl.disableVertexAttribArray(i)}
function desenharLote(mat,buf,vp,modelo,opcoes){limparAtributos();
 opcoes=opcoes||{};const M=MAT[mat];
 gl.bindBuffer(gl.ARRAY_BUFFER,buf.b);
 const aPos=gl.getAttribLocation(prog.p,'pos'),aNor=gl.getAttribLocation(prog.p,'nor'),aUv=gl.getAttribLocation(prog.p,'uv');
 gl.enableVertexAttribArray(aPos);gl.enableVertexAttribArray(aNor);gl.enableVertexAttribArray(aUv);
 gl.vertexAttribPointer(aPos,3,gl.FLOAT,false,32,0);gl.vertexAttribPointer(aNor,3,gl.FLOAT,false,32,12);gl.vertexAttribPointer(aUv,2,gl.FLOAT,false,32,24);
 gl.uniformMatrix4fv(prog.u.mvp,false,mul(vp,modelo||I()));
 gl.uniformMatrix4fv(prog.u.modelo,false,modelo||I());
 gl.uniform1f(prog.u.tempo,tempo);gl.uniform1f(prog.u.vento,opcoes.vento?1:0);
 gl.uniform1f(prog.u.spec,M.spec||0);gl.uniform1f(prog.u.alphaTeste,M.alpha?1:0);gl.uniform1f(prog.u.emissivo,opcoes.emissivo||M.emissivo||0);
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,M.tex);gl.uniform1i(prog.u.tex,0);
 gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,sombraFbo.t);gl.uniform1i(prog.u.sombraTex,1);
 if(M.alpha){gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)}
 gl.drawArrays(gl.TRIANGLES,0,buf.n);
 if(M.alpha)gl.disable(gl.BLEND);
}
function loteDinamico(mat,construir,vp,opcoes){const L=lote();construir(L);if(!L.verts.length)return;
 const buf=bufferDe(L.verts);desenharLote(mat,buf,vp,I(),opcoes);gl.deleteBuffer(buf.b)}
function billboard(L,x,y,z,larg,alt){const dx=Math.cos(ang),dz=Math.sin(ang),rx=-dz,rz=dx;
 const a=[x-rx*larg/2,y,z-rz*larg/2],b=[x+rx*larg/2,y,z+rz*larg/2],c=[x+rx*larg/2,y+alt,z+rz*larg/2],d=[x-rx*larg/2,y+alt,z-rz*larg/2];
 quad(L,a,b,c,d,[-dx,0,-dz])}
let danoFlash=0;
function cena(vp,olho,luzVp,paraSombra){
 // céu
 if(!paraSombra){const L=lote();const seg=24;
  for(let i=0;i<seg;i++){const a0=i/seg*6.283,a1=(i+1)/seg*6.283,R=60;
   quad(L,[olho[0]+Math.cos(a0)*R,-2,olho[2]+Math.sin(a0)*R],[olho[0]+Math.cos(a1)*R,-2,olho[2]+Math.sin(a1)*R],
        [olho[0]+Math.cos(a1)*R,34,olho[2]+Math.sin(a1)*R],[olho[0]+Math.cos(a0)*R,34,olho[2]+Math.sin(a0)*R],
        [-Math.cos(a0),0,-Math.sin(a0)],[[i/seg*3,0],[(i+1)/seg*3,0],[(i+1)/seg*3,1],[i/seg*3,1]])}
  const buf=bufferDe(L.verts);gl.depthMask(false);desenharLote('ceu',buf,vp,I(),{emissivo:1});gl.depthMask(true);gl.deleteBuffer(buf.b)}
 for(const n in estatico){if(paraSombra&&n==='chao')continue;desenharLote(n,estatico[n],vp,I())}
 // props
 props.forEach(p=>{if(p.tipo==='barril')loteDinamico('barril',L=>cilindro(L,p.x,.46,p.y,.34,.92,18),vp);
  else loteDinamico('caixa',L=>caixa(L,p.x,.36,p.y,.72,.72,.72),vp)});
 // vidro
 vidros.forEach(v=>{if(v.quebrado)return;loteDinamico('metal',L=>{caixa(L,v.x+.06,1.1,v.y+.5,.09,2.2,.09);caixa(L,v.x+.94,1.1,v.y+.5,.09,2.2,.09);caixa(L,v.x+.5,2.16,v.y+.5,1,.09,.09)},vp);
  if(!paraSombra){const L=lote();quad(L,[v.x+.08,.12,v.y+.5],[v.x+.92,.12,v.y+.5],[v.x+.92,2.1,v.y+.5],[v.x+.08,2.1,v.y+.5],[0,0,1]);
   const buf=bufferDe(L.verts);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE);
   // vidro: usa textura da chama como brilho fraco via emissivo baixo — cor pelo blending aditivo
   desenharLote('fumaca',buf,vp,I(),{emissivo:.16});gl.disable(gl.BLEND);gl.deleteBuffer(buf.b)}});
 if(paraSombra)return;
 // sombras de contato
 loteDinamico('sombra',L=>{const chaoQuad=(x,y,r)=>quad(L,[x-r,.015,y+r],[x+r,.015,y+r],[x+r,.015,y-r],[x-r,.015,y-r],[0,1,0]);
  props.forEach(p=>chaoQuad(p.x,p.y,.5));inimigos.forEach(o=>chaoQuad(o.x,o.y,.55));arbustos.forEach(a=>chaoQuad(a.x,a.y,a.tam*.8))},vp,{emissivo:1});
 // vegetação em cruz com vento
 loteDinamico('grama',L=>{plantas.forEach(p=>{const d=Math.hypot(p.x-px,p.y-py);if(d>11)return;
   [p.rot,p.rot+1.57].forEach(r=>{const dx=Math.cos(r)*p.tam/2,dz=Math.sin(r)*p.tam/2;
    quad(L,[p.x-dx,0,p.y-dz],[p.x+dx,0,p.y+dz],[p.x+dx,p.tam,p.y+dz],[p.x-dx,p.tam,p.y-dz],[0,0,1])})})},vp,{vento:true});
 loteDinamico('grama',L=>{arbustos.forEach(a=>{[0,1.05,2.1].forEach(r=>{const dx=Math.cos(r)*a.tam/2,dz=Math.sin(r)*a.tam/2;
    quad(L,[a.x-dx,0,a.y-dz],[a.x+dx,0,a.y+dz],[a.x+dx,a.tam*.9,a.y+dz],[a.x-dx,a.tam*.9,a.y-dz],[0,0,1])})})},vp,{vento:true});
 // itens flutuando e girando
 itens.forEach(it=>{if(it.x<-50)return;const mat=it.tipo==='C'?'chave':it.tipo==='M'?'municao':'vida';
  loteDinamico(mat,L=>billboard(L,it.x,.42+Math.sin(tempo*2.4+it.x)*.07,it.y,.52,.52),vp,{emissivo:.55})});
 // guardiões
 inimigos.forEach(o=>{const passo=Math.sin(tempo*5+o.fase)*.05;
  loteDinamico('guardiao',L=>billboard(L,o.x,passo,o.y,1.05,1.92),vp,{emissivo:o.flash>0?.9:.06})});
 // chamas das tochas
 loteDinamico('chama',L=>{tochas.forEach(t=>{const d=Math.hypot(t.x-px,t.y-py);if(d>13)return;
   billboard(L,t.x,1.62,t.y,.34+Math.sin(tempo*11+t.fase)*.035,.52)})},vp,{emissivo:1.15});
}
function desenhar(){
 const olho=[px,1.62+Math.sin(bob)*.035,py];
 const tremX=tremor>0?(Math.random()-.5)*.03*tremor:0,tremY=tremor>0?(Math.random()-.5)*.024*tremor:0;
 const alvo=[px+Math.cos(ang+tremX),1.58+pitch+tremY,py+Math.sin(ang+tremX)];
 const vista=olha(olho,alvo,[0,1,0]),proj=persp(1.18,W/H,.06,90),vp=mul(proj,vista);
 // mapa de sombra do sol
 const centro=[px,0,py],solPos=[centro[0]+solDir[0]*22,solDir[1]*22,centro[2]+solDir[2]*22];
 const luzVista=olha(solPos,centro,[0,1,0]),luzProj=ortho(-13,13,-13,13,2,48),luzVp=mul(luzProj,luzVista);
 gl.bindFramebuffer(gl.FRAMEBUFFER,sombraFbo.f);gl.viewport(0,0,1024,1024);
 gl.clearColor(1,1,1,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);
 // desenha profundidade reusando cena com programa de profundidade: troca temporária
 gl.useProgram(progProf.p);
 // monkey: desenharLote usa prog; para sombra, renderiza só estático+props manualmente
 (function(){limparAtributos();const aPos=gl.getAttribLocation(progProf.p,'pos'),aNor=gl.getAttribLocation(progProf.p,'nor'),aUv=gl.getAttribLocation(progProf.p,'uv');
  gl.enableVertexAttribArray(aPos);gl.enableVertexAttribArray(aNor);gl.enableVertexAttribArray(aUv);
  gl.uniformMatrix4fv(progProf.u.mvp,false,luzVp);gl.uniform1f(progProf.u.alphaTeste,0);
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,MAT.pedra.tex);gl.uniform1i(progProf.u.tex,0);
  for(const n in estatico){if(n==='chao')continue;const buf=estatico[n];gl.bindBuffer(gl.ARRAY_BUFFER,buf.b);
   gl.vertexAttribPointer(aPos,3,gl.FLOAT,false,32,0);gl.vertexAttribPointer(aNor,3,gl.FLOAT,false,32,12);gl.vertexAttribPointer(aUv,2,gl.FLOAT,false,32,24);
   gl.drawArrays(gl.TRIANGLES,0,buf.n)}
  props.forEach(p=>{const L=lote();if(p.tipo==='barril')cilindro(L,p.x,.46,p.y,.34,.92,14);else caixa(L,p.x,.36,p.y,.72,.72,.72);
   const buf=bufferDe(L.verts);gl.bindBuffer(gl.ARRAY_BUFFER,buf.b);
   gl.vertexAttribPointer(aPos,3,gl.FLOAT,false,32,0);gl.vertexAttribPointer(aNor,3,gl.FLOAT,false,32,12);gl.vertexAttribPointer(aUv,2,gl.FLOAT,false,32,24);
   gl.drawArrays(gl.TRIANGLES,0,buf.n);gl.deleteBuffer(buf.b)});
 })();
 // cena principal no FBO
 gl.bindFramebuffer(gl.FRAMEBUFFER,cenaFbo.f);gl.viewport(0,0,W,H);
 gl.clearColor(.10,.12,.18,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.disable(gl.BLEND);
 gl.useProgram(prog.p);
 gl.uniform3fv(prog.u.olho,olho);gl.uniform3fv(prog.u.solDir,solDir);
 gl.uniformMatrix4fv(prog.u.luzMvp,false,luzVp);gl.uniform1f(prog.u.clar,clar);
 const perto=tochas.slice().sort((a,b)=>(Math.hypot(a.x-px,a.y-py)-Math.hypot(b.x-px,b.y-py))).slice(0,6);
 const arr=new Float32Array(24);perto.forEach((t,i)=>{arr[i*4]=t.x;arr[i*4+1]=1.78;arr[i*4+2]=t.y;arr[i*4+3]=1.25+Math.sin(tempo*10+t.fase)*.22+clar*0});
 if(clar>0.02&&perto.length<6){const i=perto.length;arr[i*4]=px+Math.cos(ang)*.7;arr[i*4+1]=1.45;arr[i*4+2]=py+Math.sin(ang)*.7;arr[i*4+3]=clar*2.6}
 gl.uniform4fv(prog.u['tochas[0]'],arr);
 cena(vp,olho,luzVp,false);
 // partículas
 if(particulas.length){gl.useProgram(progSprite.p);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE);gl.depthMask(false);
  const dados=[];particulas.forEach(p=>dados.push(p.x,p.z,p.y,p.r,p.g,p.b,p.a,p.tam));
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(dados),gl.DYNAMIC_DRAW);
  limparAtributos();const aPos=gl.getAttribLocation(progSprite.p,'pos'),aCor=gl.getAttribLocation(progSprite.p,'cor'),aTam=gl.getAttribLocation(progSprite.p,'tam');
  gl.enableVertexAttribArray(aPos);gl.enableVertexAttribArray(aCor);gl.enableVertexAttribArray(aTam);
  gl.vertexAttribPointer(aPos,3,gl.FLOAT,false,32,0);gl.vertexAttribPointer(aCor,4,gl.FLOAT,false,32,12);gl.vertexAttribPointer(aTam,1,gl.FLOAT,false,32,28);
  gl.uniformMatrix4fv(progSprite.u.mvp,false,vp);
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,MAT.fumaca.tex);gl.uniform1i(progSprite.u.tex,0);
  gl.drawArrays(gl.POINTS,0,particulas.length);gl.deleteBuffer(buf);gl.depthMask(true);gl.disable(gl.BLEND)}
 // arma (quad ortográfico com textura detalhada)
 gl.useProgram(prog.p);gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
 const balX=Math.sin(bob*.5)*.012,balY=Math.abs(Math.cos(bob*.5))*.014+recuo*.05;
 const L=lote();const gw=.62,gh=.86,gx=-gw/2+balX,gy=-1.02+balY;
 quad(L,[gx,gy,0],[gx+gw,gy,0],[gx+gw,gy+gh,0],[gx,gy+gh,0],[0,0,1]);
 const bufArma=bufferDe(L.verts);
 gl.uniform3fv(prog.u.olho,[0,0,5]);gl.uniform4fv(prog.u['tochas[0]'],new Float32Array(24));
 desenharLote('arma',bufArma,I(),I(),{emissivo:.92});gl.deleteBuffer(bufArma.b);
 if(clar>0.05){const Lf=lote();const fx=balX,fy=gy+gh-.03;
  quad(Lf,[fx-.17,fy-.1,0],[fx+.17,fy-.1,0],[fx+.17,fy+.24,0],[fx-.17,fy+.24,0],[0,0,1]);
  const bf=bufferDe(Lf.verts);gl.blendFunc(gl.SRC_ALPHA,gl.ONE);desenharLote('chama',bf,I(),I(),{emissivo:1.4});gl.deleteBuffer(bf.b)}
 gl.disable(gl.BLEND);gl.enable(gl.DEPTH_TEST);
 // pós-processamento
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,W,H);gl.disable(gl.DEPTH_TEST);
 gl.useProgram(progPos.p);
 const quadBuf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,quadBuf);
 gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,0,0,1,-1,1,0,-1,1,0,1,1,1,1,1]),gl.STATIC_DRAW);
 limparAtributos();const aPos=gl.getAttribLocation(progPos.p,'pos'),aUv=gl.getAttribLocation(progPos.p,'uv');
 gl.enableVertexAttribArray(aPos);gl.enableVertexAttribArray(aUv);
 gl.vertexAttribPointer(aPos,2,gl.FLOAT,false,16,0);gl.vertexAttribPointer(aUv,2,gl.FLOAT,false,16,8);
 gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,cenaFbo.t);gl.uniform1i(progPos.u.tex,0);
 gl.uniform1f(progPos.u.tempo,tempo);gl.uniform1f(progPos.u.clar,clar);gl.uniform1f(progPos.u.dano,danoFlash);
 gl.drawArrays(gl.TRIANGLE_STRIP,0,4);gl.deleteBuffer(quadBuf);
 pl.textContent='Vida: '+Math.max(0,Math.round(vida))+' · Munição: '+mun+(chave?' · Chave dourada':'')+' · Realista: 3D WebGL';
}
// ---------- jogo ----------
const tecla={};
addEventListener('keydown',e=>{tecla[e.key.toLowerCase()]=true;if(e.key===' '){e.preventDefault();atirar()}if(e.key.toLowerCase()==='e')usar();if(e.key.toLowerCase()==='r')location.reload()});
addEventListener('keyup',e=>tecla[e.key.toLowerCase()]=false);
let arr=null,arrY=null,moveu=false;
cv.addEventListener('pointerdown',e=>{arr=e.clientX;arrY=e.clientY;moveu=false;rodando=true});
cv.addEventListener('pointermove',e=>{if(arr!==null){const dx=e.clientX-arr,dy=e.clientY-arrY;if(Math.abs(dx)+Math.abs(dy)>4)moveu=true;ang+=dx*.0052;pitch=Math.max(-.42,Math.min(.42,pitch-dy*.003));arr=e.clientX;arrY=e.clientY}});
cv.addEventListener('pointerup',()=>{if(!moveu)atirar();arr=null});
cv.style.touchAction='none';
// botões de toque
cv.style.maxWidth='100%';cv.style.height='auto';cv.style.display='block';
const pai=cv.parentElement;if(pai){const inv=document.createElement('div');inv.style.cssText='position:relative;max-width:100%;width:fit-content';pai.insertBefore(inv,cv);inv.appendChild(cv);pai._inv=inv;
 const botoes=[['◀',()=>ang-=.32,'left:8px;bottom:64px'],['▶',()=>ang+=.32,'left:76px;bottom:64px'],
  ['▲',()=>andar(.42),'left:42px;bottom:118px'],['ATIRAR',()=>{rodando=true;atirar()},'right:8px;bottom:64px'],
  ['USAR',()=>usar(),'right:8px;bottom:118px']];
 botoes.forEach(([rot,acao,estilo])=>{const b=document.createElement('button');b.textContent=rot;b.type='button';
  b.style.cssText='position:absolute;'+estilo+';z-index:5;background:rgba(16,14,10,.62);color:#f2e3bb;border:1px solid rgba(212,175,55,.65);border-radius:12px;padding:12px 14px;font:700 13px system-ui;touch-action:none';
  b.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();rodando=true;acao()});pai._inv.appendChild(b)})}
function andar(dist){const nx=px+Math.cos(ang)*dist,ny=py+Math.sin(ang)*dist;
 if(!parede(nx,py))px=nx;if(!parede(px,ny))py=ny;bob+=dist*4}
function usar(){const x=Math.floor(px+Math.cos(ang)*.9),y=Math.floor(py+Math.sin(ang)*.9);
 if(mapa[y]&&mapa[y][x]==='D'){if(chave){mapa[y][x]='.';construirEstatico();ms.textContent='Porta aberta. A saída está logo ali.'}else ms.textContent='Precisa da chave dourada.'}}
function explodir(x,y,z,n,cor,vel){for(let i=0;i<n;i++)particulas.push({x,y,z,vx:(Math.random()-.5)*vel,vy:(Math.random()-.5)*vel,vz:Math.random()*vel*.8,
 r:cor[0],g:cor[1],b:cor[2],a:.9,tam:26+Math.random()*40,vida:.5+Math.random()*.7})}
function atirar(){if(!rodando||morto||mun<=0)return;mun--;clar=1;tremor=1;recuoVel+=7;
 const dx=Math.cos(ang),dy=Math.sin(ang);let melhor=null,md=1e9;
 inimigos.concat(props).forEach(o=>{const vx=o.x-px,vy=o.y-py,d=vx*dx+vy*dy,perp=Math.abs(vx*dy-vy*dx);
  if(d>0&&perp<.38&&d<md){md=d;melhor=o}});
 vidros.forEach(v=>{if(!v.quebrado&&Math.abs(v.x+.5-px)<2.4&&Math.abs(v.y+.5-py)<2.4){v.quebrado=true;explodir(v.x+.5,v.y+.5,1.2,34,[.75,.88,1],2.4);ms.textContent='Vidro estilhaçado.'}});
 if(melhor){melhor.vida--;if(melhor.flash!==undefined)melhor.flash=1;explodir(melhor.x,melhor.y,1.1,18,[1,.62,.25],2.6);
  if(melhor.vida<=0){if(melhor.tipo){explodir(melhor.x,melhor.y,.6,42,[.72,.52,.3],3);props.splice(props.indexOf(melhor),1);ms.textContent=melhor.tipo==='barril'?'Barril destruído.':'Caixa destruída.'}
   else{explodir(melhor.x,melhor.y,1.1,46,[.55,.6,.75],3);inimigos.splice(inimigos.indexOf(melhor),1);ms.textContent='Guardião caiu.'}}}
 else{let d=.1;while(d<14&&!parede(px+dx*d,py+dy*d))d+=.05;explodir(px+dx*d,py+dy*d,1.45,12,[1,.8,.42],1.8)}
 explodir(px+dx*.8,py+dy*.8,1.42,8,[.85,.86,.9],.7);
}
function passo(t){const dt=Math.min(.05,(t-ultimo)/1000||0);ultimo=t;tempo+=dt;
 recuoVel+=(-recuo*110-recuoVel*13)*dt;recuo+=recuoVel*dt;clar=Math.max(0,clar-dt*7);tremor=Math.max(0,tremor-dt*5);danoFlash=Math.max(0,danoFlash-dt*2.2);
 inimigos.forEach(o=>o.flash=Math.max(0,o.flash-dt*5));
 for(let i=particulas.length-1;i>=0;i--){const p=particulas[i];p.vida-=dt;p.x+=p.vx*dt;p.y+=p.vy*dt;p.z+=p.vz*dt;p.vz-=3.4*dt;p.a=Math.max(0,p.vida);
  if(p.vida<=0)particulas.splice(i,1)}
 if(Math.random()<dt*7&&tochas.length){const tc=tochas[Math.random()*tochas.length|0];
  if(Math.hypot(tc.x-px,tc.y-py)<8)particulas.push({x:tc.x,y:tc.y,z:1.95,vx:(Math.random()-.5)*.12,vy:(Math.random()-.5)*.12,vz:.34,r:.8,g:.8,b:.84,a:.30,tam:30,vida:1.6})}
 if(rodando&&!morto){const vel=2.7*dt;let mx=0,my=0,andou=false;
  if(tecla['w']||tecla['arrowup']){mx+=Math.cos(ang)*vel;my+=Math.sin(ang)*vel;andou=true}
  if(tecla['s']||tecla['arrowdown']){mx-=Math.cos(ang)*vel;my-=Math.sin(ang)*vel;andou=true}
  if(tecla['a']){mx+=Math.cos(ang-1.57)*vel;my+=Math.sin(ang-1.57)*vel;andou=true}
  if(tecla['d']){mx+=Math.cos(ang+1.57)*vel;my+=Math.sin(ang+1.57)*vel;andou=true}
  if(tecla['arrowleft'])ang-=2.2*dt;if(tecla['arrowright'])ang+=2.2*dt;
  if(!parede(px+mx,py))px+=mx;if(!parede(px,py+my))py+=my;if(andou)bob+=dt*9;
  itens.forEach(it=>{if(Math.hypot(it.x-px,it.y-py)<.55){if(it.tipo==='C'){chave=true;ms.textContent='Chave dourada.'}if(it.tipo==='M'){mun+=8;ms.textContent='+8 de munição.'}if(it.tipo==='V'){vida=Math.min(100,vida+30);ms.textContent='+30 de vida.'}it.x=-99}});
  inimigos.forEach(o=>{const d=Math.hypot(o.x-px,o.y-py);
   if(d>0.72&&d<6.5&&!parede((o.x+px)/2,(o.y+py)/2)){o.x+=(px-o.x)/d*dt*.62;o.y+=(py-o.y)/d*dt*.62}
   if(d<.85&&Math.random()<dt*.85){vida-=9;danoFlash=1;if(vida<=0){morto=true;ms.textContent='Você caiu. R reinicia.'}}});
  const c=(mapa[Math.floor(py)]||[])[Math.floor(px)];
  if(c==='S'){ms.textContent='Você escapou do labirinto realista em '+Math.floor(tempo)+' s.';rodando=false}}
 desenhar();requestAnimationFrame(passo)}
ms.textContent='Clique na tela para jogar a versão realista em 3D.';
requestAnimationFrame(passo)})();
'''

def _labirinto_realista_javascript(jogo, tela, placar, mensagem):
    config = json.dumps({
        "titulo": jogo.titulo, "largura": jogo.largura,
        "altura": jogo.altura, "mapa": list(jogo.mapa),
        "tecnicas": list(jogo.tecnicas),
    }, ensure_ascii=False)
    return (_LABIRINTO_REALISTA_JS
            .replace("__CONFIG__", config)
            .replace("__TELA__",
                     _web_js_texto(_web_nome_seguro(tela)))
            .replace("__PLACAR__",
                     _web_js_texto(_web_nome_seguro(placar)))
            .replace("__MENSAGEM__",
                     _web_js_texto(_web_nome_seguro(mensagem))))

def _labirinto_javascript(jogo, tela, placar, mensagem):
    config = json.dumps({
        "titulo": jogo.titulo, "largura": jogo.largura,
        "altura": jogo.altura, "mapa": list(jogo.mapa),
    }, ensure_ascii=False)
    return (_LABIRINTO_JS
            .replace("__CONFIG__", config)
            .replace("__TELA__",
                     _web_js_texto(_web_nome_seguro(tela)))
            .replace("__PLACAR__",
                     _web_js_texto(_web_nome_seguro(placar)))
            .replace("__MENSAGEM__",
                     _web_js_texto(_web_nome_seguro(mensagem))))

# ---------------- vídeo rápido (fatia vídeo-rápido, 7.13) ----
# Hipótese de Caio: princípio do MontadorDeImagem/congelar()
# aplicado ao vídeo — fundo congelado, só a diferença entre
# quadros guardada, renderização dos quadros em paralelo nos
# núcleos. Vídeo guarda partes (primeiro quadro inteiro, os
# seguintes como recorte do que mudou), nunca a lista de
# quadros inteiros acumulando memória por quadro.

def _video_parte(anterior, quadro, largura, altura):
    """Recorte (x0, y0, largura, altura, octetos RGBA) do que
    mudou contra o quadro anterior já reconstruído; quadro
    igual vira recorte vazio. Dimensão diferente é recortada/
    completada de preto, como a codificação sempre fez."""
    dados = quadro.dados
    if quadro.largura != largura or quadro.altura != altura:
        completo = bytearray(largura * altura * 4)
        for y in range(min(altura, quadro.altura)):
            origem = y * quadro.largura * 4
            destino = y * largura * 4
            copia = min(largura, quadro.largura) * 4
            completo[destino:destino + copia] = \
                dados[origem:origem + copia]
        dados = bytes(completo)
    if anterior is None:
        return (0, 0, largura, altura, bytes(dados)), bytes(dados)
    x0, y0, x1, y1 = largura, altura, -1, -1
    passo = largura * 4
    for y in range(altura):
        linha = y * passo
        if dados[linha:linha + passo] == \
                anterior[linha:linha + passo]:
            continue
        if y < y0:
            y0 = y
        y1 = y
        for x in range(largura):
            i = linha + x * 4
            if dados[i:i + 4] != anterior[i:i + 4]:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
    if x1 < 0:
        return (0, 0, 0, 0, b""), bytes(dados)
    recorte = bytearray()
    for y in range(y0, y1 + 1):
        i = (y * largura + x0) * 4
        recorte += dados[i:i + (x1 - x0 + 1) * 4]
    return (x0, y0, x1 - x0 + 1, y1 - y0 + 1,
            bytes(recorte)), bytes(dados)

def _video_reconstroi(partes, largura, altura, ate=None):
    """Gera quadros reconstruídos um a um (nunca todos de uma
    vez): aplica cada recorte sobre o anterior."""
    atual = bytearray(largura * altura * 4)
    for indice, (x0, y0, larg, alt, dados) in enumerate(partes):
        if ate is not None and indice > ate:
            return
        for y in range(alt):
            origem = y * larg * 4
            destino = ((y0 + y) * largura + x0) * 4
            atual[destino:destino + larg * 4] = \
                dados[origem:origem + larg * 4]
        yield ImagemValor(largura, altura, bytes(atual))

class MontadorVideoValor:
    # fundo congelado + camadas: cada quadro compõe sobre o
    # fundo (ou entra pronto) e só a diferença fica guardada;
    # congelar() entrega o Vídeo, como MontadorDeImagem
    __slots__ = ("fundo", "ritmo", "partes", "anterior")
    def __init__(self, fundo, ritmo):
        self.fundo = fundo
        self.ritmo = ritmo
        self.partes = []
        self.anterior = None
    def _guarda(self, quadro):
        parte, self.anterior = _video_parte(
            self.anterior, quadro,
            self.fundo.largura, self.fundo.altura)
        self.partes.append(parte)
    def acrescentar_camada(self, camada):
        dados = bytearray(self.fundo.dados)
        largura = min(self.fundo.largura, camada.largura)
        altura = min(self.fundo.altura, camada.altura)
        for y in range(altura):
            for x in range(largura):
                cor = camada.em(x, y)
                if cor.alfa:
                    _pinta_pixel(dados, self.fundo.largura,
                                 x, y, cor, 1.0)
        self._guarda(ImagemValor(self.fundo.largura,
                                 self.fundo.altura,
                                 bytes(dados)))
    def congelar(self):
        return VideoValor.de_partes(
            self.partes, self.fundo.largura,
            self.fundo.altura, self.ritmo)
    def __eq__(self, outro):
        return self is outro
    def __hash__(self):
        return id(self)

_VIDEO_PARALELO = None

def _video_quadro_paralelo(indice):
    interpretador, funcao, modulo = _VIDEO_PARALELO
    imagem = interpretador.chama(funcao, [indice], modulo)
    return (imagem.largura, imagem.altura, bytes(imagem.dados))

def _video_renderizar(interpretador, quantidade, ritmo,
                      funcao, modulo):
    """Quadros são função pura do índice: o hospedeiro pode
    renderizar em paralelo nos núcleos e guarda só a
    diferença, em ordem — resultado idêntico ao sequencial.
    Pouco quadro ou sem fork, sequencial mesmo."""
    quantidade = max(0, quantidade)
    montador = None
    def guarda(imagem):
        nonlocal montador
        if montador is None:
            montador = MontadorVideoValor(imagem, ritmo)
        montador._guarda(imagem)
    nucleos = 1
    try:
        nucleos = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        nucleos = os.cpu_count() or 1
    if quantidade >= 8 and nucleos > 1:
        try:
            import multiprocessing
            global _VIDEO_PARALELO
            _VIDEO_PARALELO = (interpretador, funcao, modulo)
            contexto = multiprocessing.get_context("fork")
            with contexto.Pool(nucleos) as piscina:
                for largura, altura, dados in piscina.imap(
                        _video_quadro_paralelo,
                        range(quantidade), chunksize=1):
                    guarda(ImagemValor(largura, altura, dados))
            _VIDEO_PARALELO = None
        except Exception:
            _VIDEO_PARALELO = None
            montador = None
    if montador is None:
        for indice in range(quantidade):
            guarda(interpretador.chama(funcao, [indice], modulo))
    if montador is None:
        return VideoValor((), ritmo)
    return montador.congelar()

def _gif_paleta(quantidade, quadros, largura, altura):
    """Paleta adaptativa de 255 cores por corte mediano
    determinístico sobre amostra dos quadros, com o índice
    255 reservado ao transparente da diferença entre
    quadros: amostra de até
    65536 pontos com passo fixo sobre a ordem quadro/linha/
    coluna (fora do quadro vale preto); caixa escolhida pela
    maior população, desempate pela maior amplitude e pelo
    menor índice; canal de maior amplitude, desempate
    vermelho/verde/azul; corte na mediana ponderada; cor da
    paleta é a média ponderada meio-para-cima. Mesma conta
    inteira nos dois motores: mesmo byte."""
    total = quantidade * largura * altura
    passo = 1 if total <= 65536 else (total + 65535) // 65536
    contagem = {}
    indice = 0
    for quadro in quadros:
        for y in range(altura):
            for x in range(largura):
                if indice % passo == 0:
                    cor = quadro.em(x, y) \
                        if quadro.dentro(x, y) \
                        else CorValor(0, 0, 0)
                    chave = (cor.vermelho, cor.verde, cor.azul)
                    contagem[chave] = contagem.get(chave, 0) + 1
                indice += 1
    cores = [[r, g, b, contagem[(r, g, b)]]
             for (r, g, b) in sorted(contagem)]
    def resumo(caixa):
        populacao = sum(c[3] for c in caixa)
        amplitude = 0
        for canal in range(3):
            valores = [c[canal] for c in caixa]
            amplitude = max(amplitude,
                            max(valores) - min(valores))
        return [caixa, populacao, amplitude]
    caixas = [resumo(cores)] if cores else []
    while len(caixas) < 255:
        melhor = -1
        melhor_chave = None
        for i, (caixa, populacao, amplitude) in enumerate(caixas):
            if len(caixa) < 2 or amplitude == 0:
                continue
            chave = (populacao, amplitude, -i)
            if melhor_chave is None or chave > melhor_chave:
                melhor, melhor_chave = i, chave
        if melhor < 0:
            break
        caixa, populacao, _ = caixas[melhor]
        canal = 0
        maior = -1
        for c in range(3):
            valores = [cor[c] for cor in caixa]
            amplitude = max(valores) - min(valores)
            if amplitude > maior:
                maior, canal = amplitude, c
        caixa.sort(key=lambda cor: (cor[canal], cor[0], cor[1],
                                    cor[2]))
        acumulado = 0
        corte = len(caixa) - 1
        for i, cor in enumerate(caixa):
            acumulado += cor[3]
            if acumulado * 2 >= populacao:
                corte = i + 1
                break
        corte = min(max(corte, 1), len(caixa) - 1)
        caixas[melhor] = resumo(caixa[:corte])
        caixas.append(resumo(caixa[corte:]))
    paleta = []
    for caixa, populacao, _ in caixas:
        paleta.append(tuple(
            (2 * sum(cor[canal] * cor[3] for cor in caixa) +
             populacao) // (2 * populacao)
            for canal in range(3)))
    # completa a tabela de 256: o índice 255 é o transparente
    # reservado (preto na tabela, nunca escolhido como cor)
    while len(paleta) < 256:
        paleta.append((0, 0, 0))
    return paleta

def _gif_indices(quadro, largura, altura, paleta, cache):
    # cor mais próxima da paleta adaptativa sobre o valor já
    # com erro do pontilhamento, arredondado e preso; empate
    # pelo menor índice; pontilhamento Floyd-Steinberg
    # determinístico, idêntico nos dois motores.
    # fatia vídeo-rápido: erro mora em duas linhas (a atual e
    # a seguinte), não na imagem inteira alocada por quadro;
    # cache de cor tem teto e limpa sem mudar resultado
    # (é só memória de conta já feita); pixel lê octetos
    # direto, sem construir Cor por ponto
    dados = quadro.dados
    largura_quadro = quadro.largura
    erro_atual = [[0.0, 0.0, 0.0] for _ in range(largura)]
    erro_seguinte = [[0.0, 0.0, 0.0] for _ in range(largura)]
    indices = bytearray()
    piso = math.floor
    for y in range(altura):
        dentro_y = y < quadro.altura
        for x in range(largura):
            if dentro_y and x < largura_quadro:
                i = (y * largura_quadro + x) * 4
                vermelho, verde, azul = dados[i], dados[i + 1], \
                    dados[i + 2]
            else:
                vermelho = verde = azul = 0
            erro = erro_atual[x]
            v0 = vermelho + erro[0]
            v1 = verde + erro[1]
            v2 = azul + erro[2]
            a0 = min(255, max(0, int(piso(v0 + 0.5))))
            a1 = min(255, max(0, int(piso(v1 + 0.5))))
            a2 = min(255, max(0, int(piso(v2 + 0.5))))
            chave = (a0 << 16) | (a1 << 8) | a2
            escolhido = cache.get(chave)
            if escolhido is None:
                melhor = None
                escolhido = 0
                # só as 255 cores: 255 é o transparente
                for i, (pr, pg, pb) in enumerate(paleta[:255]):
                    distancia = (a0 - pr) ** 2 + (a1 - pg) ** 2 + \
                        (a2 - pb) ** 2
                    if melhor is None or distancia < melhor:
                        melhor, escolhido = distancia, i
                if len(cache) >= 65536:
                    cache.clear()
                cache[chave] = escolhido
            indices.append(escolhido)
            pr, pg, pb = paleta[escolhido]
            r0, r1, r2 = v0 - pr, v1 - pg, v2 - pb
            if x + 1 < largura:
                alvo = erro_atual[x + 1]
                alvo[0] += r0 * 7/16
                alvo[1] += r1 * 7/16
                alvo[2] += r2 * 7/16
            if y + 1 < altura:
                if x > 0:
                    alvo = erro_seguinte[x - 1]
                    alvo[0] += r0 * 3/16
                    alvo[1] += r1 * 3/16
                    alvo[2] += r2 * 3/16
                alvo = erro_seguinte[x]
                alvo[0] += r0 * 5/16
                alvo[1] += r1 * 5/16
                alvo[2] += r2 * 5/16
                if x + 1 < largura:
                    alvo = erro_seguinte[x + 1]
                    alvo[0] += r0 * 1/16
                    alvo[1] += r1 * 1/16
                    alvo[2] += r2 * 1/16
        erro_atual, erro_seguinte = erro_seguinte, \
            [[0.0, 0.0, 0.0] for _ in range(largura)]
    return bytes(indices)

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
    if largura <= 0 or altura <= 0 or not video.quantidade:
        largura, altura = 1, 1
    dados = bytearray(b"GIF89a")
    dados += largura.to_bytes(2, "little")
    dados += altura.to_bytes(2, "little")
    dados += bytes([0xf7, 0, 0])
    paleta = _gif_paleta(
        max(1, video.quantidade),
        video.quadros_iter() if video.quantidade
        else iter((ImagemValor(1, 1, bytes(4)),)),
        largura, altura)
    for vermelho, verde, azul in paleta:
        dados += bytes([vermelho, verde, azul])
    dados += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    atraso = max(2, int(100.0 / video.quadros_por_segundo + 0.5))
    cache = {}
    anterior = None
    quadros = video.quadros_iter() if video.quantidade \
        else iter((ImagemValor(1, 1, bytes(4)),))
    for quadro in quadros:
        indices = _gif_indices(quadro, largura, altura,
                               paleta, cache)
        if anterior is None:
            # primeiro quadro inteiro, sem transparente;
            # disposal 1 (mantém o quadro) nos dois casos,
            # para o seguinte compor sobre este
            x0 = y0 = 0
            largura_recorte, altura_recorte = largura, altura
            pixels = indices
            pacote, transparente = 0x04, 0
        else:
            # diferença contra o quadro anterior já
            # quantizado: recorta na caixa envolvente do que
            # mudou e marca o igual dentro dela com o índice
            # transparente 255; sem mudança nenhuma, um ponto
            # transparente de 1x1 só para guardar o atraso
            x0, y0 = largura, altura
            x1 = y1 = -1
            for y in range(altura):
                linha = y * largura
                if indices[linha:linha + largura] == \
                        anterior[linha:linha + largura]:
                    continue
                for x in range(largura):
                    if indices[linha + x] != anterior[linha + x]:
                        if x < x0:
                            x0 = x
                        if x > x1:
                            x1 = x
                        if y < y0:
                            y0 = y
                        if y > y1:
                            y1 = y
            pacote, transparente = 0x05, 255
            if x1 < 0:
                x0 = y0 = 0
                largura_recorte = altura_recorte = 1
                pixels = [255]
            else:
                largura_recorte = x1 - x0 + 1
                altura_recorte = y1 - y0 + 1
                pixels = [
                    255 if indices[y * largura + x] ==
                    anterior[y * largura + x]
                    else indices[y * largura + x]
                    for y in range(y0, y1 + 1)
                    for x in range(x0, x1 + 1)]
        anterior = indices
        dados += b"\x21\xf9\x04" + bytes([pacote])
        dados += atraso.to_bytes(2, "little")
        dados += bytes([transparente, 0])
        dados += b"\x2c" + x0.to_bytes(2, "little")
        dados += y0.to_bytes(2, "little")
        dados += largura_recorte.to_bytes(2, "little")
        dados += altura_recorte.to_bytes(2, "little") + b"\x00"
        dados.append(8)
        comprimido = _gif_lzw(pixels)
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
# sustenta celular, personagem e cena nas imagens de Caio,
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

# fatia 21: tipografia vetorial e movimento — fonte de traços
# como dado da linguagem (curvas aproximadas por segmentos na
# própria tabela, acento pt-BR desenhado, não caído para a base),
# gradiente, cartão com sombra suave e transição cruzada.
# Tabela compacta: glifo = caractere ":" avanço ":" traços, traços
# separados por "/", ponto = x e y em 1/200 da altura de caixa
# alta deslocados de +100 em base 36 (2+2 caracteres). Coordenada
# do glifo: y para baixo, topo da caixa alta 0, linha de base 1,
# altura-x 0,32, descendente até ~1,28, acento acima de 0.
# A mesma tabela, byte a byte, vive no gerador C.
_FONTE_VETORIAL_TABELA = (
    ' :24:;!:29:3w2s3w6k/3w7y3w8c;":2r:3n2s3h40/4s2s4l40;#:48:4j2s418'
    'c/5w2s5e8c/3a4s6n4s/356g6i6g;$:3v:5s3k5n3e5h375a30512w4s2t4j2s49'
    '2u402y3s343m3b3h3j3e3s3e413g4b3j4k3n4r3t4y41544a5a4m5f4w5k565p5f'
    '5u5n605t675y6f606o616y5z7a5w7k5q7t5i805a86508a4p8c4e8c448a3u863l'
    '803f7s3b7j387c/4p2c4p8s;%:58:452w4b2x4h2z4m334r384v3e4y3m503u514'
    '2504a4z4i4w4q4t4x4p534k574e5a485c425c3w5a3r573m533i4x3e4q3c4i3a4'
    'a3a423b3u3d3m3g3e3k383o333u2z3z2x452w/6n2s458c/6n5s6t5t6z5v745z7'
    '9647c6a7f6i7h6q7i6y7i767h7e7e7m7b7t767z71836w866q886k886e8669836'
    '37z5z7t5w7m5t7e5s765s6y5s6q5u6i5x6a6164665z6b5v6h5t6n5s;&:4h:607'
    'k5t7d5j73586r4x6f4n644d5s445i3w573s4w3r4h3v41413o4a3d4l344w30573'
    '25h385n3g5p3p5o405j4c5b4n504z4o5c4e5o465z3x6a3r6l3n6w3o7b3t7p418'
    "04c874r8c558c5i855v7u657o6d7t6j846n8c;':1v:3u2s3l40;(:2i:55324z2"
    'u4s2p4l2o4f2r482x42373x3k3t403q4h3o503n5k3o643q6n3t743x7k427x488'
    '74f8d4l8g4s8f4z8a5582;):2i:2w32332u392p3g2o3n2r3t2x3z37443k49404'
    'c4h4e504e5k4e644c6n4974447k3z7x3t873n8d3g8g398f338a2w82;*:30:4a4'
    'c4a6s/3a4w5a68/5a4w3a68;+:3h:4j4g4j7k/3a605s60;,:24:437o427w4186'
    '3z8g3u8o3n8v3j90;-:2r:3a605160;.:24:3u7y3u8c;/:30:552s3e8c;0:3v:'
    '4p2s4z2u592z5h385p3k5v3y604e644w655f645y626h5y6y5s7d5l7r5d815488'
    '4u8c4l8c4b8842813u7r3n7d3h6y3d6h3a5y3a5f3b4w3f4e3j3y3q3k3y38462z'
    '4g2u4p2s;1:3v:3w3s4s304s8c/3w8c5n8c;2:3v:3n403r3r3x3e45344g2z4t2'
    'w552w5g305p375w3g5z3q5y415w4c5t4k5o4t5e58585h515s4t654k6j4c6w447'
    '93x7k3s7s3l853j893j8c/3j8c608c;3:3v:3n3k3v3d47334j2w4v2w582z5j34'
    '5q3c5v3m5w3w5t475m4i5e4s554z4v544n58/4n584w5b585e5j5k5r5s5x61606'
    'c606q5x765s7k5j7w58864w8c4i8d44893s843l7w3h7n3e7g;4:3v:5e8c5e2s3'
    'e6s696s;5:3v:5w2s3s2s3n54/3n543x504a4u4n4s504v5d505n585u5i5z5u60'
    '68606l5x6z5t7d5n7o5d7z50884n8c4a8b3x863n803h7s3e7j3c7c;6:3v:5s3o'
    '5j3g58364w304l334a3a413k3t3w3n4b3j4s3g563f5m3e613e6g3g6u3j763n7i'
    '3s7s41824c894n8c508b5d875n805u7q5z7d60705x6n5r6a5j60585u4v5s4j5s'
    '475x3v663n6c;7:3v:3e2s652s4n8c;8:3v:4p2s4x2t542w5b305h365m3e5q3m'
    '5t3w5u465t4f5s4p5o4y5k565e5d585i515m4t5o4m5o4e5m475i415d3v563r4y'
    '3n4p3m4f3l463m3w3p3m3t3e3y3644304a2w4i2t4p2s/4p5g4y5h575k5f5o5m5'
    'u5s625w6a5z6k606u60735y7d5u7m5p7u5j815b86538a4u8c4l8c4c8a44863w8'
    '13q7u3l7m3h7d3f733e6u3g6k3j6a3n623t5u405o485k4h5h4p5g;9:3v:3n7g3'
    'v7o477y4j844u81557u5e7k5m785s6t5w6c5y5y605i6153604o5z4a5w3y5s3m5'
    'n3c5e32532v4s2s4f2t422x3s343l3e3g3r3e443h4h3o4u3w54475a4k5c4w5c5'
    '8575k4y5s4s;::24:3u4w3u5a/3u7y3u8c;;:24:3u4w3u5a/437o427w41863z8'
    'g3u8o3n8v3j90;<:38:5e443j5o5e78;=:3h:3a545s54/3a6k5s6k;>:38:3e44'
    '5a5o3e78;?:3h:3j3w3n3n3t3a41304c2w4p2u512w5a325i3a5n3k5o3u5n465j'
    '4g5b4o504w4s544n5e4k5p4j5w/4j7y4j8c;@:5q:5n3063326j376x3f7a3r7k4'
    '47s4k7y51805j7z627v6j7p707f7f747r6q816b885v8c5f8c4z884k81467r3v7'
    'f3l703f6j3b623a5j3c513i4k3q44403r4d3f4r3757325n30/5n4k5v4l624o69'
    '4s6f4y6k556o5d6q5m6r5v6r656p6e6l6m6g6t6a6z63745w775o785g77597552'
    '714w6v4q6o4m6g4k674j5y4j5p4l5g6r7g7n7o;A:44:358c4u2s6i8c/3u6k5u6'
    'k;B:3v:3c2s3c8c/3c2s552s552s5d2t5k2w5q305w37613e643n663w6746664g'
    '644p614y5w555q5c5k5g5d5j555k3c5k/3c5k5a5k5a5k5h5l5o5o5v5s615z656'
    '6696f6b6o6c6y6b78697h657q617x5v845o885h8b5a8c3c8c;C:3z:5s3d5j335'
    '92w4y2s4o2t4d2x43343u3f3m3t3g493c4r3a5a3a5u3c6d3g6v3m7b3u7p43804'
    'd874o8b4y8c59885j815s7r;D:3z:3c2s3c8c/3c2s4w2s4w2s562u5f305o395v'
    '3l6140664i6850695k6864666m61745v7j5o7v5f84568a4w8c3c8c;E:3m:602s'
    '3c2s3c8c608c/3c5k5n5k;F:3h:5w2s3c2s3c8c/3c5k5j5k;G:48:5w3d5n335c'
    '2w512s4q2s4g2w45333w3e3o3r3i463d4o3a563a5p3c683f6q3l763s7l417w4b'
    '854m8a4x8c588a5i855s7w617k687567645a64;H:3z:3c2s3c8c/672s678c/3c'
    '5k675k;I:29:352s4n2s/3w2s3w8c/358c4n8c;J:3d:412s5n2s/5e2s5e705e7'
    '05d795b7i577r527y4w844p884i8b4a8c428b3u883n843h7y3c7r397i3679357'
    '03568;K:3z:3c2s3c8c/652s3q5o/4854698c;L:3h:3c2s3c8c5w8c;M:5h:3a8'
    'c3a2s5j687r2s7r8c;N:48:3c8c3c2s6g8c6g2s;O:48:4w2s572u5i2z5s38603'
    'k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7'
    'r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s;P:3v:3c2s3'
    'c8c/3c2s512s512s592t5h2w5o315v37603f643o663y6748664i644s60515v59'
    '5o5f5h5k595n515o3c5o;Q:48:4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i'
    '5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a'
    '5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/5e706i8g;R:3z:3c2s3c8c/3c2s51'
    '2s512s592t5h2w5o315v37603f643o663y6748664i644s60515v595o5f5h5k59'
    '5n515o3c5o/4w5o525z5a6f5j6w5r7a607p68826e8c;S:3q:5s3k5n3e5h375a3'
    '0512w4s2t4j2s492u402y3s343m3b3h3j3e3s3e413g4b3j4k3n4r3t4y41544a5'
    'a4m5f4w5k565p5f5u5n605t675y6f606o616y5z7a5w7k5q7t5i805a86508a4p8'
    'c4e8c448a3u863l803f7s3b7j387c;T:3v:312s6e2s/4p2s4p8c;U:44:3c2s3c'
    '6k3c6k3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b'
    '6w6c6k6c2s;V:44:332s4u8c6l2s;W:5v:312s4a8c5p4c758c8e2s;X:3v:3a2s'
    '658c/652s3a8c;Y:3z:352s4s586e2s/4s584s8c;Z:3q:3a2s602s3a8c608c;['
    ':2i:4n2s3n2s3n8c4n8c;\\:30:3e2s558c;]:2i:3e2s4e2s4e8c3e8c;^:30:3a'
    '584a405a58;_:3h:35905w90;`:1v:3l2s3w40;a:3m:5n545j4y5d4q554k4v4i'
    '4k4i4a4k404o3q4t3j503e593b5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a'
    '4n8c4x8b56885e845j7x5l7q5n7k/5n4o5n8c;b:3q:3e2s3e8c/4w4k554l5e4p'
    '5n4v5u53605d655o6860696d696q6772637e5x7p5r7x5j845a89518c4r8c4i89'
    '4a84427x3v7p3p7e3m723j6q3j6d3k603n5o3s5d3y53464v4e4p4n4l4w4k;c:3'
    '8:574y504r4s4n4k4k4c4k444n3w4s3p503j593f5k3c5w3a693a6n3c703f7c3j'
    '7n3p7w3w8444894c8c4k8c4s895085577y;d:3q:4e4k4o4l4x4p554v5c535i5d'
    '5n5o5q605r6d5r6q5p725l7e5f7p597x51844s894j8c4a8c40893s843k7x3d7p'
    '387e3472316q316d3260355o3a5d3g533o4v3w4p454l4e4k/5w2s5w8c;e:3h:5'
    'p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3'
    'g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c;f:29:4n'
    '3c4i374c30452w3z2x3u313q383o3d3n3k3n443n4e3n4q3n553n5l3n623n6i3n'
    '6z3n7e3n7s3n833n8c/33544n54;g:3m:4g4k4p4l4w4p534v5a535f5d5j5o5m6'
    '05n6d5n6q5l725h7e5d7p577x50844s894l8c4c8c44893x843q7x3k7p3g7e3c7'
    '23a6q3a6d3b603e5o3i5d3n533t4v414p484l4g4k/5n4s5n885n885n8i5m8w5j'
    '985d9i559q4w9w4m9z4b9y419w3t9q3n9i3j9c;h:3q:3e2s3e8c/3e643f5t3i5'
    'j3m593s503z4t474o4g4l4p4k4z4l574o5g4t5n505t595x5j605t6064608c;i:'
    '1v:3q4s3q8c/3q3i3q3w;j:20:454s458g458g438q41943w9g3q9n3h9s3a9u34'
    '9s309n2w9k/453i453w;k:3h:3e2s3e8c/5s4o3s6o/4a645w8c;l:1v:3q2s3q3'
    '03q3b3q3o3p423p4i3p4y3p5f3p5w3p6c3p6q3p743p7f3q7o3q873s883u883y8'
    'b448c488c;m:5m:3c4s3c8c/3c643d5t3f5j3j593o503u4t414o494l4g4k4o4l'
    '4w4o534t59505e595i5j5k5t5l645l8c/5l645m5t5o5j5s595x50634t6a4o6h4'
    'l6p4k6x4l754o7c4t7i507n597q5j7t5t7t647t8c;n:3q:3e4s3e8c/3e643f5t'
    '3i5j3m593s503z4t474o4g4l4p4k4z4l574o5g4t5n505t595x5j605t6064608c'
    ';o:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57'
    '844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w'
    '4v434p4c4l4l4k;p:3q:3e4s3e9w/4w4k554l5e4p5n4v5u53605d655o6860696'
    'd696q6772637e5x7p5r7x5j845a89518c4r8c4i894a84427x3v7p3p7e3m723j6'
    'q3j6d3k603n5o3s5d3y53464v4e4p4n4l4w4k;q:3q:4e4k4o4l4x4p554v5c535'
    'i5d5n5o5q605r6d5r6q5p725l7e5f7p597x51844s894j8c4a8c40893s843k7x3'
    'd7p387e3472316q316d3260355o3a5d3g533o4v3w4p454l4e4k/5w4s5w9w/5w9'
    'w6c9e;r:2i:3e4s3e8c/3e683f5y3g5k3j583q4z404s4a4o4k4p4t4u51505459'
    '555k555s;s:34:5a5855524z4u4s4o4j4l4a4j414k3t4o3m4t3h503e583d5g3e'
    '5o3h5v3l623s68416e4d6j4n6o4w6t546y5a745d7c5f7k5e7s5a7z54854w8a4m'
    '8d4b8d418c3r873i813c7w;t:2i:413k413t4145414j404z405g405x406e406t'
    '4076417g437y46834a864g8a4o8b4u8c/38504w50;u:3q:3e4s3e703e703f793'
    'i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s;'
    'v:3d:354s4g8c5s4s;w:54:314s418c5c5g6n8c7n4s;x:38:3a4s5j8c/5j4s3a'
    '8c;y:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k9t3b9v359'
    'w;z:34:3c4s5e4s3c8c5e8c;{:2r:4s2s4l2t4c2v4530423b413q4144414g424'
    'r41503t583j5e3e5k3j5q3t5w4164426d416o4170417e427t45844c894l8b4s8'
    'c;|:1v:3q2s3q8c;}:2r:3j2s3p2t3y2v4530483b493q4a44494g484r4a504h5'
    '84r5e4w5k4r5q4h5w4a64486d496o4a70497e487t45843y893p8b3j8c;~:3h:3'
    '5643c5v3m5i3w5c465j4h5x4s64535x5e5k5n5c5t5f5y5m605s;¡:29:3w2s3w3'
    '6/3w4k3w8c;§:3h:5j3o5e3h583751304r2w4f2v452w3x313p383l3g3k3p3n3z'
    '3s48414e4c4j4n4o4x4u57505e585i5i5k5t5j645f6d586m516s4r6w4f6x456w'
    '3x6q3q6i3l6c/5j5o5e5h585751504r4w4f4v454w3x513p583l5g3k5p3n5z3s6'
    '8416e4c6j4n6o4x6u57715e785i7g5k7o5j7w5e8356884w8c4k8d478b3w883p8'
    '23k7u3h7o;«:3z:4w4c3n5o4w70/654c4w5o6570;°:2i:412w462x4c2y4h314l'
    '354p394r3f4t3k4u3q4u3x4s424q484n4d4j4h4e4k494n444o3y4o3t4n3n4k3j'
    '4h3f4d3c483942383x383q393k3a3f3d393h353l313q2y3v2x412w;·:1v:3q5u'
    '3q66;»:3z:4n4c5w5o4n70/3e4c4n5o3e70;¿:3h:3j783n7h3t7u41844c884p8'
    'a51885a825i7u5n7k5o7a5n6y5j6o5b6g50684s604n5q4k5f4j58/4j2s4j36;À'
    ':44:358c4u2s6i8c/3u6k5u6k/5c2c4c1c;Á:44:358c4u2s6i8c/3u6k5u6k/4c'
    '2c5c1c;Â:44:358c4u2s6i8c/3u6k5u6k/412c4u1e5n2c;Ã:44:358c4u2s6i8c'
    '/3u6k5u6k/3w22411v471l4e1g4l1n4s1z4y2655215b1q5g1k5m1n5q1t5u1y;Ä'
    ':44:358c4u2s6i8c/3u6k5u6k/481u4826/5g1u5g26;Ç:3z:5s3d5j33592w4y2'
    's4o2t4d2x43343u3f3m3t3g493c4r3a5a3a5u3c6d3g6v3m7b3u7p43804d874o8'
    'b4y8c59885j815s7r/538g508n4w8w4s944n994h9d4c9e48994592438w;È:3m:'
    '602s3c2s3c8c608c/3c5k5n5k/532c431c;É:3m:602s3c2s3c8c608c/3c5k5n5'
    'k/432c531c;Ê:3m:602s3c2s3c8c608c/3c5k5n5k/3s2c4l1e5e2c;Ë:3m:602s'
    '3c2s3c8c608c/3c5k5n5k/3z1u3z26/571u5726;Ì:29:352s4n2s/3w2s3w8c/3'
    '58c4n8c/4e2c3e1c;Í:29:352s4n2s/3w2s3w8c/358c4n8c/3e2c4e1c;Î:29:3'
    '52s4n2s/3w2s3w8c/358c4n8c/332c3w1e4p2c;Ï:29:352s4n2s/3w2s3w8c/35'
    '8c4n8c/3a1u3a26/4j1u4j26;Ñ:48:3c8c3c2s6g8c6g2s/3z22431v4a1l4g1g4'
    'n1n4u1z512657215d1q5j1k5o1n5t1t5w1y;Ò:48:4w2s572u5i2z5s38603k683'
    'y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7'
    'd3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/5e2c4e1c;Ó:48:'
    '4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88'
    '528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z'
    '4l2u4w2s/4e2c5e1c;Ô:48:4w2s572u5i2z5s38603k683y6d4e6h4w6i5f6i5y6'
    'f6h6b6y647d5w7r5n815d88528c4r8c4g8845813w7r3o7d3i6y3d6h3b5y3a5f3'
    'c4w3f4e3l3y3s3k41384b2z4l2u4w2s/432c4w1e5p2c;Õ:48:4w2s572u5i2z5s'
    '38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8845'
    '813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/3z224'
    '31v4a1l4g1g4n1n4u1z512657215d1q5j1k5o1n5t1t5w1y;Ö:48:4w2s572u5i2'
    'z5s38603k683y6d4e6h4w6i5f6i5y6f6h6b6y647d5w7r5n815d88528c4r8c4g8'
    '845813w7r3o7d3i6y3d6h3b5y3a5f3c4w3f4e3l3y3s3k41384b2z4l2u4w2s/4a'
    '1u4a26/5j1u5j26;Ù:44:3c2s3c6k3c6k3d6w3g783l7k3s7t408149874j8b4u8'
    'c548b5e875o815w7t637k68786b6w6c6k6c2s/5c2c4c1c;Ú:44:3c2s3c6k3c6k'
    '3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b6w6c6k'
    '6c2s/4c2c5c1c;Û:44:3c2s3c6k3c6k3d6w3g783l7k3s7t408149874j8b4u8c5'
    '48b5e875o815w7t637k68786b6w6c6k6c2s/412c4u1e5n2c;Ü:44:3c2s3c6k3c'
    '6k3d6w3g783l7k3s7t408149874j8b4u8c548b5e875o815w7t637k68786b6w6c'
    '6k6c2s/481u4826/5g1u5g26;Ý:3z:352s4s586e2s/4s584s8c/4a2c5a1c;à:3'
    'm:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b5k3a5w3a6a3b6q3e'
    '743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n7k/5n4o5n8c/533u'
    '432u;á:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b5k3a5w3a'
    '6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n7k/5n4o5'
    'n8c/433u532u;â:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b'
    '5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n'
    '7k/5n4o5n8c/3s3u4l2w5e3u;ã:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q'
    '4t3j503e593b5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e'
    '845j7x5l7q5n7k/5n4o5n8c/3n3k3s3d3y33452y4c354j3h4p3o4w3j52385732'
    '5d355h3b5l3g;ä:3m:5n545j4y5d4q554k4v4i4k4i4a4k404o3q4t3j503e593b'
    '5k3a5w3a6a3b6q3e743j7g3p7r3w8045864e8a4n8c4x8b56885e845j7x5l7q5n'
    '7k/5n4o5n8c/3z3c3z3o/573c573o;ç:38:574y504r4s4n4k4k4c4k444n3w4s3'
    'p503j593f5k3c5w3a693a6n3c703f7c3j7n3p7w3w8444894c8c4k8c4s8950855'
    '77y/4p8g4n8n4j8w4e944999439d3z9e3v993s923q8w;è:3h:5p605n5q5j5c5e'
    '50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3g753l7h3s7s40'
    '8149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/513u412u;é:3h:5p605n'
    '5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c6s3g753l'
    '7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/413u512u;ê:3'
    'h:5p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c5s3a643a6g3c'
    '6s3g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3c6c5p6c/3q3u'
    '4j2w5c3u;ë:3h:5p605n5q5j5c5e50564s4x4n4n4k4c4l414p3s4w3l553g5g3c'
    '5s3a643a6g3c6s3g753l7h3s7s408149884j8c4u8c55895e845k7x5p7q5s7k/3'
    'c6c5p6c/3w3c3w3o/553c553o;ì:1v:3q4s3q8c/483u382u;í:1v:3q4s3q8c/3'
    '83u482u;î:1v:3q4s3q8c/2w3u3q2w4j3u;ï:1v:3q4s3q8c/333c333o/4c3c4c'
    '3o;ñ:3q:3e4s3e8c/3e643f5t3i5j3m593s503z4t474o4g4l4p4k4z4l574o5g4'
    't5n505t595x5j605t6064608c/3q3k3u3d4133482y4e354l3h4s3o4y3j54385a'
    '325f355k3b5n3g;ò:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t72'
    '5q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b60'
    '3e5o3j5d3o533w4v434p4c4l4l4k/533u432u;ó:3m:4l4k4u4l524p5a4v5h535'
    'n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3'
    'l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/433u532u;ô:3'
    'm:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6d5w6q5t725q7e5l7p5e7x57844y'
    '894p8c4g8c48893z843s7x3l7p3g7e3d723a6q3a6d3b603e5o3j5d3o533w4v43'
    '4p4c4l4l4k/3s3u4l2w5e3u;õ:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v605w6'
    'd5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d723a6'
    'q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/3n3k3s3d3y33452y4c354j3h4p'
    '3o4w3j523857325d355h3b5l3g;ö:3m:4l4k4u4l524p5a4v5h535n5d5s5o5v60'
    '5w6d5w6q5t725q7e5l7p5e7x57844y894p8c4g8c48893z843s7x3l7p3g7e3d72'
    '3a6q3a6d3b603e5o3j5d3o533w4v434p4c4l4l4k/3z3c3z3o/573c573o;ù:3q:'
    '3e4s3e703e703f793i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r'
    '5x7i60796070604s/553u452u;ú:3q:3e4s3e703e703f793i7i3m7r3s7y3z844'
    '7884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s/453u552u;û:3q:3e'
    '4s3e703e703f793i7i3m7r3s7y3z8447884g8b4p8c4z8b57885g845n7y5t7r5x'
    '7i60796070604s/3u3u4n2w5g3u;ü:3q:3e4s3e703e703f793i7i3m7r3s7y3z8'
    '447884g8b4p8c4z8b57885g845n7y5t7r5x7i60796070604s/413c413o/5a3c5'
    'a3o;ý:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k9t3b9v35'
    '9w/3z3u4y2u;ÿ:3d:354s4g745s4s/4g744g7e4e7s4c874a8k458z3z9d3s9o3k'
    '9t3b9v359w/3u3c3u3o/533c533o;–:3h:3a605s60;—:58:35607n60;•:2i:41'
    '5m4162;…:4h:3n7y3n8c/517y518c/6e7y6e8c;€:3z:603g5r365g30552w4u2x'
    '4j3149383z3i3r3w3l4b3h4s3f5b3f5t3h6c3l6t3r783z7m497w4j834u875588'
    '5g845r7y607o/3a505a50/3a645a64'
)
_FONTE_VETORIAL = None
_DIGITOS36 = "0123456789abcdefghijklmnopqrstuvwxyz"

def _de_base36(texto):
    return _DIGITOS36.index(texto[0]) * 36 + \
        _DIGITOS36.index(texto[1])

def _fonte_vetorial():
    global _FONTE_VETORIAL
    if _FONTE_VETORIAL is not None:
        return _FONTE_VETORIAL
    tabela = _FONTE_VETORIAL_TABELA
    fonte = {}
    i = 0
    while i < len(tabela):
        caractere = tabela[i]
        avanco = _de_base36(tabela[i + 2:i + 4]) / 200.0
        i += 5
        fim = tabela.find(";", i)
        if fim < 0:
            fim = len(tabela)
        corpo = tabela[i:fim]
        i = fim + 1
        segmentos = []
        if corpo:
            for traco in corpo.split("/"):
                pontos = [
                    ((_de_base36(traco[j:j + 2]) - 100) / 200.0,
                     (_de_base36(traco[j + 2:j + 4]) - 100) / 200.0)
                    for j in range(0, len(traco), 4)]
                if len(pontos) == 1:
                    segmentos.append((pontos[0], pontos[0]))
                else:
                    segmentos.extend(zip(pontos, pontos[1:]))
        fonte[caractere] = (avanco, tuple(segmentos))
    _FONTE_VETORIAL = fonte
    return fonte

# caractere fora da fonte: caixa vazia visível, nunca some
_GLIFO_DESCONHECIDO = (0.70, (
    ((0.08, 0.0), (0.62, 0.0)), ((0.62, 0.0), (0.62, 1.0)),
    ((0.62, 1.0), (0.08, 1.0)), ((0.08, 1.0), (0.08, 0.0))))

def _largura_texto_vetorial(texto, tamanho, espacamento):
    if not texto or not _finito(tamanho, espacamento) or \
            tamanho <= 0.0:
        return 0.0
    fonte = _fonte_vetorial()
    soma = 0.0
    for caractere in texto:
        soma += fonte.get(caractere, _GLIFO_DESCONHECIDO)[0]
    return soma * tamanho + espacamento * (len(texto) - 1)

def _imagem_texto_vetorial(imagem, texto, x, y, tamanho, peso,
                           espacamento, cor):
    """(x, y) é o topo da caixa alta na origem do primeiro
    glifo; tamanho é a altura da caixa alta em pontos, peso é
    a espessura do traço como fração do tamanho (0,13 normal,
    0,20 pesado, preso a [0,02, 0,40]) e espaçamento é o
    acréscimo entre glifos em pontos. Antisserrilhamento por
    cobertura suave: distância do centro do ponto ao segmento
    contra o raio do traço, união pelo máximo."""
    if imagem.largura == 0 or cor.alfa == 0 or not texto or \
            not _finito(x, y, tamanho, peso, espacamento) or \
            tamanho <= 0.0:
        return imagem
    peso = min(0.40, max(0.02, peso))
    raio = peso * tamanho / 2.0
    fonte = _fonte_vetorial()
    cobertura = {}
    cursor = x
    for caractere in texto:
        avanco, segmentos = fonte.get(caractere,
                                      _GLIFO_DESCONHECIDO)
        if cursor + avanco * tamanho + raio >= 0.0 and \
                cursor - raio < imagem.largura:
            for (gx1, gy1), (gx2, gy2) in segmentos:
                x1 = cursor + gx1 * tamanho
                y1 = y + gy1 * tamanho
                x2 = cursor + gx2 * tamanho
                y2 = y + gy2 * tamanho
                px0 = max(0, int(math.floor(
                    min(x1, x2) - raio - 1.0)))
                py0 = max(0, int(math.floor(
                    min(y1, y2) - raio - 1.0)))
                px1 = min(imagem.largura, int(math.ceil(
                    max(x1, x2) + raio + 1.0)))
                py1 = min(imagem.altura, int(math.ceil(
                    max(y1, y2) + raio + 1.0)))
                dx, dy = x2 - x1, y2 - y1
                comprimento2 = dx * dx + dy * dy
                for py in range(py0, py1):
                    centro_y = py + 0.5
                    for px in range(px0, px1):
                        centro_x = px + 0.5
                        if comprimento2 == 0.0:
                            parte = 0.0
                        else:
                            parte = ((centro_x - x1) * dx +
                                     (centro_y - y1) * dy) / \
                                comprimento2
                            parte = 0.0 if parte < 0.0 else \
                                1.0 if parte > 1.0 else parte
                        ex = centro_x - (x1 + parte * dx)
                        ey = centro_y - (y1 + parte * dy)
                        distancia = math.sqrt(ex * ex + ey * ey)
                        valor = raio + 0.5 - distancia
                        if valor <= 0.0:
                            continue
                        if valor > 1.0:
                            valor = 1.0
                        chave = (px, py)
                        if valor > cobertura.get(chave, 0.0):
                            cobertura[chave] = valor
        cursor += avanco * tamanho + espacamento
    if not cobertura:
        return imagem
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    for (px, py), valor in cobertura.items():
        _pinta_pixel(dados, imagem.largura, px, py, cor, valor)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

# ---------------- fonte tipográfica verdadeira (fatia 22, 7.15) ----
# TTF (TrueType, contorno quadrático glyf) lido por parser nosso
# nos dois motores: cmap formato 4, glyf simples e composto,
# hmtx, head/hhea/maxp, loca curto ou longo. A fonte é valor:
# guarda os octetos como dado (quem lê o arquivo é a capacidade
# LeituraDeArquivos) e valida a estrutura inteira na carga —
# TTF inválido ou fora do corte (CFF/OTTO, coleção ttcf, cmap
# sem formato 4) é ErroDeFonte nomeado, nunca quebra. Soma de
# verificação das tabelas não é conferida; instruções de
# hinting são ignoradas (sem ajuste à grade). Preenchimento
# pela regra nonzero, curva quadrática achatada em 16 segmentos
# fixos e antisserrilhamento por superamostragem determinística
# 4x4 com máscara de subamostras unida na cadeia inteira antes
# de compor: mesmo pixel nos dois motores e perfis.
class _FonteInvalida(Exception):
    def __init__(self, variante, detalhe):
        self.variante, self.detalhe = variante, detalhe

def _fonte_falha(variante, detalhe):
    raise _FonteInvalida(variante, detalhe)

class FonteValor:
    """Fonte TTF validada: octetos + tabelas analisadas.
    Igualdade e selo são os dos octetos."""
    __slots__ = ("octetos", "unidades_por_em", "ascendente_unidades",
                 "descendente_unidades", "linha_unidades",
                 "quantidade_glifos", "_tabelas", "_cmap",
                 "_loca", "_avancos", "_metricas", "_cache")
    def __init__(self, octetos):
        self.octetos = bytes(octetos)
        self._cache = {}
        self._analisar()
    def _u16(self, pos):
        return (self.octetos[pos] << 8) | self.octetos[pos + 1]
    def _i16(self, pos):
        v = self._u16(pos)
        return v - 65536 if v >= 32768 else v
    def _u32(self, pos):
        return int.from_bytes(self.octetos[pos:pos + 4], "big")
    def _analisar(self):
        dados = self.octetos
        if len(dados) < 12:
            _fonte_falha("DadosInválidos", "cabeçalho curto")
        assinatura = self._u32(0)
        if assinatura == 0x4F54544F:  # OTTO
            _fonte_falha("FormatoNãoAceito",
                         "contorno CFF (OTTO) fora desta fatia")
        if assinatura == 0x74746366:  # ttcf
            _fonte_falha("FormatoNãoAceito",
                         "coleção de fontes (ttcf) fora desta fatia")
        if assinatura not in (0x00010000, 0x74727565):  # 1.0, true
            _fonte_falha("DadosInválidos", "assinatura desconhecida")
        quantidade_tabelas = self._u16(4)
        if quantidade_tabelas == 0 or \
                12 + 16 * quantidade_tabelas > len(dados):
            _fonte_falha("DadosInválidos",
                         "diretório de tabelas cortado")
        tabelas = {}
        for i in range(quantidade_tabelas):
            pos = 12 + 16 * i
            etiqueta_bytes = dados[pos:pos + 4]
            if any(b < 0x20 or b > 0x7E for b in etiqueta_bytes):
                _fonte_falha("DadosInválidos",
                             "etiqueta de tabela inválida")
            etiqueta = etiqueta_bytes.decode("ascii")
            if etiqueta in tabelas:
                _fonte_falha("DadosInválidos",
                             "tabela repetida no diretório")
            deslocamento = self._u32(pos + 8)
            comprimento = self._u32(pos + 12)
            if deslocamento > len(dados) or \
                    comprimento > len(dados) - deslocamento:
                _fonte_falha("DadosInválidos",
                             "tabela fora dos octetos")
            tabelas[etiqueta] = (deslocamento, comprimento)
        self._tabelas = tabelas
        for nome in ("head", "hhea", "maxp", "hmtx", "cmap",
                     "glyf", "loca"):
            if nome not in tabelas:
                _fonte_falha("TabelaAusente", nome)
        head, head_len = tabelas["head"]
        if head_len < 54 or self._u32(head + 12) != 0x5F0F3CF5:
            _fonte_falha("TabelaInválida", "head")
        self.unidades_por_em = self._u16(head + 18)
        if not 16 <= self.unidades_por_em <= 16384:
            _fonte_falha("TabelaInválida", "head")
        formato_loca = self._i16(head + 50)
        if formato_loca not in (0, 1) or self._i16(head + 52) != 0:
            _fonte_falha("TabelaInválida", "head")
        maxp, maxp_len = tabelas["maxp"]
        if maxp_len < 6:
            _fonte_falha("TabelaInválida", "maxp")
        self.quantidade_glifos = self._u16(maxp + 4)
        if self.quantidade_glifos == 0:
            _fonte_falha("TabelaInválida", "maxp")
        hhea, hhea_len = tabelas["hhea"]
        if hhea_len < 36:
            _fonte_falha("TabelaInválida", "hhea")
        self.ascendente_unidades = self._i16(hhea + 4)
        self.descendente_unidades = self._i16(hhea + 6)
        self.linha_unidades = self._i16(hhea + 8)
        metricas = self._u16(hhea + 34)
        if not 1 <= metricas <= self.quantidade_glifos:
            _fonte_falha("TabelaInválida", "hhea")
        hmtx, hmtx_len = tabelas["hmtx"]
        if hmtx_len < 4 * metricas + \
                2 * (self.quantidade_glifos - metricas):
            _fonte_falha("TabelaInválida", "hmtx")
        self._avancos = tuple(
            self._u16(hmtx + 4 * min(g, metricas - 1))
            for g in range(self.quantidade_glifos))
        loca, loca_len = tabelas["loca"]
        passo = 2 if formato_loca == 0 else 4
        if loca_len < passo * (self.quantidade_glifos + 1):
            _fonte_falha("TabelaInválida", "loca")
        glyf_len = tabelas["glyf"][1]
        deslocamentos = []
        for g in range(self.quantidade_glifos + 1):
            if formato_loca == 0:
                valor = self._u16(loca + 2 * g) * 2
            else:
                valor = self._u32(loca + 4 * g)
            if valor > glyf_len or \
                    (deslocamentos and valor < deslocamentos[-1]):
                _fonte_falha("TabelaInválida", "loca")
            deslocamentos.append(valor)
        self._loca = tuple(deslocamentos)
        self._analisar_cmap()
        # valida cada glifo e o grafo de compostos (ciclo,
        # profundidade, encaixe por ponto, métrica emprestada)
        self._metricas = {}
        contagens = {}
        for g in range(self.quantidade_glifos):
            self._contagem_pontos(g, contagens, ())
    def _analisar_cmap(self):
        cmap, cmap_len = self._tabelas["cmap"]
        if cmap_len < 4 or self._u16(cmap) != 0:
            _fonte_falha("TabelaInválida", "cmap")
        registros = self._u16(cmap + 2)
        if cmap_len < 4 + 8 * registros:
            _fonte_falha("TabelaInválida", "cmap")
        melhor = None
        for i in range(registros):
            pos = cmap + 4 + 8 * i
            plataforma = self._u16(pos)
            codificacao = self._u16(pos + 2)
            deslocamento = self._u32(pos + 4)
            if deslocamento + 2 > cmap_len:
                _fonte_falha("TabelaInválida", "cmap")
            if self._u16(cmap + deslocamento) != 4:
                continue
            if plataforma == 3 and codificacao == 1:
                prioridade = 0
            elif plataforma == 0:
                prioridade = 1
            elif plataforma == 3:
                prioridade = 2
            else:
                prioridade = 3
            if melhor is None or prioridade < melhor[0]:
                melhor = (prioridade, cmap + deslocamento)
        if melhor is None:
            _fonte_falha("FormatoNãoAceito",
                         "cmap sem formato 4 (BMP)")
        sub = melhor[1]
        if sub + 16 > cmap + cmap_len:
            _fonte_falha("TabelaInválida", "cmap")
        comprimento = self._u16(sub + 2)
        if comprimento < 16 or sub + comprimento > cmap + cmap_len:
            _fonte_falha("TabelaInválida", "cmap")
        seg_x2 = self._u16(sub + 6)
        if seg_x2 == 0 or seg_x2 % 2 != 0:
            _fonte_falha("TabelaInválida", "cmap")
        seg = seg_x2 // 2
        if 16 + 8 * seg > comprimento:
            _fonte_falha("TabelaInválida", "cmap")
        fins = tuple(self._u16(sub + 14 + 2 * i) for i in range(seg))
        inicios = tuple(self._u16(sub + 16 + 2 * seg + 2 * i)
                        for i in range(seg))
        deltas = tuple(self._i16(sub + 16 + 4 * seg + 2 * i)
                       for i in range(seg))
        desvios = tuple(self._u16(sub + 16 + 6 * seg + 2 * i)
                        for i in range(seg))
        if fins[-1] != 0xFFFF:
            _fonte_falha("TabelaInválida", "cmap")
        for i in range(seg):
            if inicios[i] > fins[i] or \
                    (i and inicios[i] <= fins[i - 1]):
                _fonte_falha("TabelaInválida", "cmap")
            if desvios[i]:
                endereco = 16 + 6 * seg + 2 * i + desvios[i] + \
                    2 * (fins[i] - inicios[i])
                if endereco + 2 > comprimento:
                    _fonte_falha("TabelaInválida", "cmap")
        self._cmap = (sub, inicios, fins, deltas, desvios)
    def glifo_de(self, codigo):
        """Código Unicode -> índice do glifo; fora do BMP ou sem
        mapa é o glifo 0 (.notdef da própria fonte)."""
        if codigo > 0xFFFF:
            return 0
        sub, inicios, fins, deltas, desvios = self._cmap
        lo, hi = 0, len(fins) - 1
        while lo <= hi:
            meio = (lo + hi) // 2
            if codigo > fins[meio]:
                lo = meio + 1
            elif codigo < inicios[meio]:
                hi = meio - 1
            else:
                if desvios[meio] == 0:
                    glifo = (codigo + deltas[meio]) % 65536
                else:
                    pos = sub + 16 + 6 * len(fins) + 2 * meio + \
                        desvios[meio] + 2 * (codigo - inicios[meio])
                    glifo = self._u16(pos)
                    if glifo:
                        glifo = (glifo + deltas[meio]) % 65536
                return glifo if glifo < self.quantidade_glifos else 0
        return 0
    def _glifo_bruto(self, glifo):
        """('vazio',) | ('simples', contornos) |
        ('composto', componentes); contorno é tupla de
        (x, y, na_curva) em unidades da fonte."""
        inicio = self._loca[glifo]
        fim = self._loca[glifo + 1]
        if inicio == fim:
            return ("vazio",)
        glyf = self._tabelas["glyf"][0]
        pos = glyf + inicio
        limite = glyf + fim
        if fim - inicio < 10:
            _fonte_falha("TabelaInválida", "glyf")
        contornos_qtd = self._i16(pos)
        if contornos_qtd < -1:
            _fonte_falha("TabelaInválida", "glyf")
        if contornos_qtd >= 0:
            if contornos_qtd == 0:
                return ("simples", ())
            if pos + 10 + 2 * contornos_qtd + 2 > limite:
                _fonte_falha("TabelaInválida", "glyf")
            fins = [self._u16(pos + 10 + 2 * i)
                    for i in range(contornos_qtd)]
            if any(fins[i] <= fins[i - 1]
                   for i in range(1, contornos_qtd)):
                _fonte_falha("TabelaInválida", "glyf")
            pontos_qtd = fins[-1] + 1
            cursor = pos + 10 + 2 * contornos_qtd
            instrucoes = self._u16(cursor)
            cursor += 2 + instrucoes
            if cursor > limite:
                _fonte_falha("TabelaInválida", "glyf")
            bandeiras = []
            while len(bandeiras) < pontos_qtd:
                if cursor >= limite:
                    _fonte_falha("TabelaInválida", "glyf")
                bandeira = self.octetos[cursor]
                cursor += 1
                bandeiras.append(bandeira)
                if bandeira & 0x08:
                    if cursor >= limite:
                        _fonte_falha("TabelaInválida", "glyf")
                    repete = self.octetos[cursor]
                    cursor += 1
                    bandeiras.extend([bandeira] * repete)
            if len(bandeiras) != pontos_qtd:
                _fonte_falha("TabelaInválida", "glyf")
            xs = []
            x = 0
            for bandeira in bandeiras:
                if bandeira & 0x02:
                    if cursor >= limite:
                        _fonte_falha("TabelaInválida", "glyf")
                    delta = self.octetos[cursor]
                    cursor += 1
                    x += delta if bandeira & 0x10 else -delta
                elif not bandeira & 0x10:
                    if cursor + 2 > limite:
                        _fonte_falha("TabelaInválida", "glyf")
                    x += self._i16(cursor)
                    cursor += 2
                xs.append(x)
            ys = []
            y = 0
            for bandeira in bandeiras:
                if bandeira & 0x04:
                    if cursor >= limite:
                        _fonte_falha("TabelaInválida", "glyf")
                    delta = self.octetos[cursor]
                    cursor += 1
                    y += delta if bandeira & 0x20 else -delta
                elif not bandeira & 0x20:
                    if cursor + 2 > limite:
                        _fonte_falha("TabelaInválida", "glyf")
                    y += self._i16(cursor)
                    cursor += 2
                ys.append(y)
            contornos = []
            comeco = 0
            for fim_contorno in fins:
                contornos.append(tuple(
                    (float(xs[i]), float(ys[i]),
                     bool(bandeiras[i] & 0x01))
                    for i in range(comeco, fim_contorno + 1)))
                comeco = fim_contorno + 1
            return ("simples", tuple(contornos))
        componentes = []
        cursor = pos + 10
        while True:
            if cursor + 4 > limite:
                _fonte_falha("TabelaInválida", "glyf")
            bandeiras = self._u16(cursor)
            componente = self._u16(cursor + 2)
            cursor += 4
            if componente >= self.quantidade_glifos:
                _fonte_falha("TabelaInválida", "glyf")
            if bandeiras & 0x0001:
                if cursor + 4 > limite:
                    _fonte_falha("TabelaInválida", "glyf")
                arg1 = self._i16(cursor)
                arg2 = self._i16(cursor + 2)
                cursor += 4
            else:
                if cursor + 2 > limite:
                    _fonte_falha("TabelaInválida", "glyf")
                if bandeiras & 0x0002:
                    arg1 = self.octetos[cursor]
                    arg1 -= 256 if arg1 >= 128 else 0
                    arg2 = self.octetos[cursor + 1]
                    arg2 -= 256 if arg2 >= 128 else 0
                else:
                    arg1 = self.octetos[cursor]
                    arg2 = self.octetos[cursor + 1]
                cursor += 2
            a = d = 1.0
            b = c = 0.0
            if bandeiras & 0x0008:
                if cursor + 2 > limite:
                    _fonte_falha("TabelaInválida", "glyf")
                a = d = self._i16(cursor) / 16384.0
                cursor += 2
            elif bandeiras & 0x0040:
                if cursor + 4 > limite:
                    _fonte_falha("TabelaInválida", "glyf")
                a = self._i16(cursor) / 16384.0
                d = self._i16(cursor + 2) / 16384.0
                cursor += 4
            elif bandeiras & 0x0080:
                if cursor + 8 > limite:
                    _fonte_falha("TabelaInválida", "glyf")
                a = self._i16(cursor) / 16384.0
                b = self._i16(cursor + 2) / 16384.0
                c = self._i16(cursor + 4) / 16384.0
                d = self._i16(cursor + 6) / 16384.0
                cursor += 8
            componentes.append((bandeiras, componente, arg1, arg2,
                                a, b, c, d))
            if not bandeiras & 0x0020:
                break
        if any(comp[0] & 0x0100 for comp in componentes):
            if cursor + 2 > limite:
                _fonte_falha("TabelaInválida", "glyf")
            instrucoes = self._u16(cursor)
            if cursor + 2 + instrucoes > limite:
                _fonte_falha("TabelaInválida", "glyf")
        return ("composto", tuple(componentes))
    def _contagem_pontos(self, glifo, contagens, pilha):
        if glifo in contagens:
            return contagens[glifo]
        if glifo in pilha or len(pilha) > 16:
            _fonte_falha("TabelaInválida",
                         "glyf: composto cíclico ou fundo demais")
        bruto = self._glifo_bruto(glifo)
        if bruto[0] == "vazio":
            total = 0
        elif bruto[0] == "simples":
            total = sum(len(contorno) for contorno in bruto[1])
        else:
            total = 0
            for bandeiras, componente, arg1, arg2, *_ in bruto[1]:
                pontos = self._contagem_pontos(
                    componente, contagens, pilha + (glifo,))
                if not bandeiras & 0x0002:
                    # encaixe por ponto: índice no acumulado e
                    # no componente; ponto fantasma não entra
                    if not 0 <= arg1 < total or \
                            not 0 <= arg2 < pontos:
                        _fonte_falha(
                            "TabelaInválida",
                            "glyf: ponto de encaixe fora do glifo")
                if bandeiras & 0x0200 and \
                        glifo not in self._metricas:
                    self._metricas[glifo] = componente
                total += pontos
        contagens[glifo] = total
        return total
    def avanco(self, glifo):
        emprestado = self._metricas.get(glifo)
        if emprestado is not None:
            return self.avanco(emprestado)
        return self._avancos[glifo]
    def largura(self, texto, tamanho):
        if not texto or not math.isfinite(tamanho) or \
                tamanho <= 0.0:
            return 0.0
        soma = 0
        for caractere in texto:
            soma += self.avanco(self.glifo_de(ord(caractere)))
        return float(soma) * (tamanho / self.unidades_por_em)
    def contornos(self, glifo):
        """Contornos em unidades da fonte, composto já montado
        (escala, rotação e encaixe aplicados)."""
        if glifo in self._cache:
            return self._cache[glifo]
        bruto = self._glifo_bruto(glifo)
        if bruto[0] == "vazio":
            resultado = ()
        elif bruto[0] == "simples":
            resultado = bruto[1]
        else:
            montados = []
            acumulado = []
            for bandeiras, componente, arg1, arg2, a, b, c, d \
                    in bruto[1]:
                transformados = []
                for contorno in self.contornos(componente):
                    novo = tuple(
                        (a * px + b * py, c * px + d * py, na_curva)
                        for px, py, na_curva in contorno)
                    transformados.append(novo)
                planos = [ponto for contorno in transformados
                          for ponto in contorno]
                if bandeiras & 0x0002:
                    dx, dy = float(arg1), float(arg2)
                else:
                    base = acumulado[arg1]
                    alvo = planos[arg2]
                    dx = base[0] - alvo[0]
                    dy = base[1] - alvo[1]
                for contorno in transformados:
                    deslocado = tuple(
                        (px + dx, py + dy, na_curva)
                        for px, py, na_curva in contorno)
                    montados.append(deslocado)
                    acumulado.extend(deslocado)
            resultado = tuple(montados)
        self._cache[glifo] = resultado
        return resultado
    def __eq__(self, outro):
        return isinstance(outro, FonteValor) and \
            self.octetos == outro.octetos
    def __hash__(self):
        return hash(("Fonte", self.octetos))

def _fonte_de(octetos):
    try:
        return certo(FonteValor(octetos))
    except _FonteInvalida as e:
        return erro_v(variante("ErroDeFonte", e.variante, e.detalhe))

def _achata_contorno(contorno, cursor, y, escala):
    """Contorno quadrático -> polígono em pontos de tela.
    Curva vira 16 segmentos fixos, mesma conta nos motores."""
    pontos = [(cursor + px * escala, y - py * escala, na_curva)
              for px, py, na_curva in contorno]
    if not pontos:
        return ()
    if pontos[0][2]:
        comeco = pontos[0]
        resto = pontos[1:]
    elif pontos[-1][2]:
        comeco = pontos[-1]
        resto = pontos[:-1]
    else:
        comeco = ((pontos[0][0] + pontos[-1][0]) / 2.0,
                  (pontos[0][1] + pontos[-1][1]) / 2.0, True)
        resto = pontos
    poligono = [(comeco[0], comeco[1])]
    atual = comeco
    i = 0
    while i < len(resto):
        ponto = resto[i]
        if ponto[2]:
            poligono.append((ponto[0], ponto[1]))
            atual = ponto
            i += 1
        else:
            seguinte = resto[i + 1] if i + 1 < len(resto) else comeco
            if seguinte[2]:
                destino = seguinte
                i += 2
            else:
                destino = ((ponto[0] + seguinte[0]) / 2.0,
                           (ponto[1] + seguinte[1]) / 2.0, True)
                i += 1
            for passo in range(1, 17):
                t = passo / 16.0
                u = 1.0 - t
                poligono.append((
                    u * u * atual[0] + 2.0 * u * t * ponto[0] +
                    t * t * destino[0],
                    u * u * atual[1] + 2.0 * u * t * ponto[1] +
                    t * t * destino[1]))
            atual = destino
    return tuple(poligono)

def _imagem_texto_fonte(imagem, fonte, texto, x, y, tamanho, cor):
    """(x, y) é a origem da linha de base; tamanho é o corpo
    (em) em pontos. Cobertura 4x4 pela regra nonzero, unida
    por máscara de subamostras na cadeia inteira."""
    if imagem.largura == 0 or cor.alfa == 0 or not texto or \
            not _finito(x, y, tamanho) or tamanho <= 0.0:
        return imagem
    escala = tamanho / fonte.unidades_por_em
    poligonos = []
    cursor = x
    for caractere in texto:
        glifo = fonte.glifo_de(ord(caractere))
        for contorno in fonte.contornos(glifo):
            poligono = _achata_contorno(contorno, cursor, y, escala)
            if len(poligono) >= 2:
                poligonos.append(poligono)
        cursor += fonte.avanco(glifo) * escala
    if not poligonos:
        return imagem
    x0 = min(p[0] for poligono in poligonos for p in poligono)
    x1 = max(p[0] for poligono in poligonos for p in poligono)
    y0 = min(p[1] for poligono in poligonos for p in poligono)
    y1 = max(p[1] for poligono in poligonos for p in poligono)
    if not _finito(x0, x1, y0, y1):
        return imagem
    px0 = max(0, int(math.floor(x0)))
    py0 = max(0, int(math.floor(y0)))
    px1 = min(imagem.largura, int(math.ceil(x1)))
    py1 = min(imagem.altura, int(math.ceil(y1)))
    if px0 >= px1 or py0 >= py1:
        return imagem
    largura_caixa = px1 - px0
    mascara = [0] * (largura_caixa * (py1 - py0))
    # cruzamentos por sublinha global k: ys = (k + 0,5) / 4
    cruzamentos = {}
    for poligono in poligonos:
        for i in range(len(poligono)):
            ex1, ey1 = poligono[i]
            ex2, ey2 = poligono[(i + 1) % len(poligono)]
            if ey1 == ey2:
                continue
            direcao = 1 if ey2 > ey1 else -1
            menor = ey1 if ey1 < ey2 else ey2
            maior = ey2 if ey1 < ey2 else ey1
            k0 = int(math.ceil(4.0 * menor - 0.5))
            k1 = int(math.ceil(4.0 * maior - 0.5)) - 1
            if k0 < py0 * 4:
                k0 = py0 * 4
            if k1 > py1 * 4 - 1:
                k1 = py1 * 4 - 1
            for k in range(k0, k1 + 1):
                ys = (k + 0.5) / 4.0
                xc = ex1 + (ys - ey1) * (ex2 - ex1) / (ey2 - ey1)
                cruzamentos.setdefault(k, []).append((xc, direcao))
    for k, lista in cruzamentos.items():
        lista.sort()
        py = k // 4
        sy = k % 4
        enrolamento = 0
        anterior = None
        for xc, direcao in lista:
            if anterior is not None and enrolamento != 0 and \
                    xc > anterior:
                inicio = max(px0, int(math.floor(anterior)))
                fim = min(px1, int(math.ceil(xc)))
                for px in range(inicio, fim):
                    bits = 0
                    for sx in range(4):
                        xs = px + (sx + 0.5) / 4.0
                        if anterior <= xs < xc:
                            bits |= 1 << sx
                    if bits:
                        mascara[(py - py0) * largura_caixa +
                                (px - px0)] |= bits << (sy * 4)
            enrolamento += direcao
            anterior = xc
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    for py in range(py0, py1):
        for px in range(px0, px1):
            bits = mascara[(py - py0) * largura_caixa + (px - px0)]
            if bits:
                _pinta_pixel(dados, imagem.largura, px, py, cor,
                             bin(bits).count("1") / 16.0)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _distancia_arredondado(centro_x, centro_y, x, y, largura,
                           altura, raio):
    qx = abs(centro_x - (x + largura / 2.0)) - \
        (largura / 2.0 - raio)
    qy = abs(centro_y - (y + altura / 2.0)) - \
        (altura / 2.0 - raio)
    ax = qx if qx > 0.0 else 0.0
    ay = qy if qy > 0.0 else 0.0
    return math.sqrt(ax * ax + ay * ay) + \
        min(max(qx, qy), 0.0) - raio

def _raio_preso(raio, largura, altura):
    if not math.isfinite(raio) or raio < 0.0:
        return 0.0
    return min(raio, largura / 2.0, altura / 2.0)

def _pinta_arredondado(dados, imagem, x, y, largura, altura,
                       raio, cor):
    px0 = max(0, int(math.floor(x - 1.0)))
    py0 = max(0, int(math.floor(y - 1.0)))
    px1 = min(imagem.largura, int(math.ceil(x + largura + 1.0)))
    py1 = min(imagem.altura, int(math.ceil(y + altura + 1.0)))
    for py in range(py0, py1):
        for px in range(px0, px1):
            distancia = _distancia_arredondado(
                px + 0.5, py + 0.5, x, y, largura, altura, raio)
            valor = 0.5 - distancia
            if valor > 0.0:
                _pinta_pixel(dados, imagem.largura, px, py, cor,
                             1.0 if valor > 1.0 else valor)

def _imagem_retangulo_arredondado(imagem, x, y, largura, altura,
                                  raio, cor):
    if imagem.largura == 0 or cor.alfa == 0 or \
            not _finito(x, y, largura, altura) or \
            largura <= 0.0 or altura <= 0.0:
        return imagem
    raio = _raio_preso(raio, largura, altura)
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    _pinta_arredondado(dados, imagem, x, y, largura, altura,
                       raio, cor)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _imagem_cartao(imagem, x, y, largura, altura, raio, cor,
                   sombra):
    """Cartão arredondado com sombra suave deslocada para
    baixo: deslocamento max(2, 0,4·raio) e queda suave da
    cobertura pela distância à forma (passo suave sobre
    max(3, 0,6·raio)), sem convolução. A cor da sombra manda
    no alfa: sombra transparente é cartão sem sombra."""
    if imagem.largura == 0 or \
            not _finito(x, y, largura, altura) or \
            largura <= 0.0 or altura <= 0.0:
        return imagem
    raio = _raio_preso(raio, largura, altura)
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    if sombra.alfa > 0:
        suavidade = max(3.0, raio * 0.6)
        deslocamento = max(2.0, raio * 0.4)
        sy = y + deslocamento
        px0 = max(0, int(math.floor(x - suavidade - 1.0)))
        py0 = max(0, int(math.floor(sy - suavidade - 1.0)))
        px1 = min(imagem.largura, int(math.ceil(
            x + largura + suavidade + 1.0)))
        py1 = min(imagem.altura, int(math.ceil(
            sy + altura + suavidade + 1.0)))
        for py in range(py0, py1):
            for px in range(px0, px1):
                distancia = _distancia_arredondado(
                    px + 0.5, py + 0.5, x, sy, largura, altura,
                    raio)
                parte = 0.5 - distancia / (2.0 * suavidade)
                if parte <= 0.0:
                    continue
                if parte > 1.0:
                    parte = 1.0
                valor = parte * parte * (3.0 - 2.0 * parte)
                _pinta_pixel(dados, imagem.largura, px, py,
                             sombra, valor)
    if cor.alfa > 0:
        _pinta_arredondado(dados, imagem, x, y, largura, altura,
                           raio, cor)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _imagem_gradiente_vertical(imagem, cor_cima, cor_baixo):
    """Preenche a imagem inteira de cima para baixo,
    compondo sobre o que já está (cor opaca substitui)."""
    if imagem.largura == 0:
        return imagem
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    for py in range(imagem.altura):
        parte = py / (imagem.altura - 1) \
            if imagem.altura > 1 else 0.0
        cor = cor_cima.interpolar(cor_baixo, parte)
        if cor.alfa == 255:
            inicio = py * imagem.largura * 4
            dados[inicio:inicio + imagem.largura * 4] = \
                bytes(cor.canais()) * imagem.largura
        elif cor.alfa > 0:
            for px in range(imagem.largura):
                _pinta_pixel(dados, imagem.largura, px, py, cor,
                             1.0)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _imagem_gradiente_retangulo(imagem, x, y, largura, altura,
                                cor_cima, cor_baixo):
    if imagem.largura == 0 or \
            not _finito(x, y, largura, altura) or \
            largura <= 0.0 or altura <= 0.0:
        return imagem
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    px0 = max(0, int(math.floor(x - 1.0)))
    py0 = max(0, int(math.floor(y - 1.0)))
    px1 = min(imagem.largura, int(math.ceil(x + largura + 1.0)))
    py1 = min(imagem.altura, int(math.ceil(y + altura + 1.0)))
    for py in range(py0, py1):
        centro_y = py + 0.5
        parte = (centro_y - y) / altura
        parte = 0.0 if parte < 0.0 else \
            1.0 if parte > 1.0 else parte
        cor = cor_cima.interpolar(cor_baixo, parte)
        if cor.alfa == 0:
            continue
        for px in range(px0, px1):
            centro_x = px + 0.5
            borda = min(centro_x - x, x + largura - centro_x,
                        centro_y - y, y + altura - centro_y)
            valor = borda + 0.5
            if valor > 0.0:
                _pinta_pixel(dados, imagem.largura, px, py, cor,
                             1.0 if valor > 1.0 else valor)
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

def _imagem_transicionar(imagem, outra, parte):
    """Mistura cruzada ponto a ponto: parte 0 é esta imagem,
    parte 1 é a outra; fora da outra vale transparente, então
    quadro menor desvanece na borda. Parte presa a [0, 1]."""
    parte = _parte_presas(parte)
    if imagem.largura == 0 or parte == 0.0:
        return imagem
    if parte == 1.0 and outra.largura == imagem.largura and \
            outra.altura == imagem.altura and \
            not isinstance(imagem.dados, bytearray):
        return outra
    em_lote = isinstance(imagem.dados, bytearray)
    dados = imagem.dados if em_lote else bytearray(imagem.dados)
    for py in range(imagem.altura):
        for px in range(imagem.largura):
            base = imagem.em(px, py)
            frente = outra.em(px, py) \
                if outra.dentro(px, py) else CorValor(0, 0, 0, 0)
            i = (py * imagem.largura + px) * 4
            dados[i:i + 4] = bytes(
                base.interpolar(frente, parte).canais())
    return ImagemValor(imagem.largura, imagem.altura,
                       dados if em_lote else bytes(dados))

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
        return (f"Vídeo {{ quadros: {v.quantidade}, "
                f"quadros_por_segundo: {v.quadros_por_segundo} }}")
    if isinstance(v, PaginaValor):
        return (f"Página {{ título: {mostra(v.titulo)}, "
                f"elementos: {v.quantidade()} }}")
    if isinstance(v, ElementoValor):
        return f"Elemento.{v.tipo}"
    if isinstance(v, EstiloValor):
        return f"Estilo {{ {v.para_css()} }}"
    if isinstance(v, InteracaoValor):
        return f"Interação.{v.tipo}"
    if isinstance(v, ConsultaValor):
        return "Consulta { " + v.para_texto() + " }"
    if isinstance(v, PedidoValor):
        return f"PedidoDoServiço {{ {v.metodo} {v.caminho} }}"
    if isinstance(v, RespostaValor):
        return f"RespostaDoServiço {{ estado: {v.estado} }}"
    if isinstance(v, RotaValor):
        return f"RotaDoServiço.{v.metodo}({v.caminho})"
    if isinstance(v, ServicoValor):
        return f"ServiçoDeRede {{ rotas: {len(v.rotas)} }}"
    if isinstance(v, JogoValor):
        return (f"Jogo {{ título: {v.titulo}, gênero: {v.genero}, "
                f"alvos: {v.alvos}, segundos: {v.segundos} }}")
    if isinstance(v, PetValor):
        return (f"Pet {{ nome: {v.nome}, tamanho: {v.tamanho}, "
                f"neurônios: {v.neuronios} }}")
    if isinstance(v, CerebroValor):
        return (f"Cérebro {{ neurônios: {v.neuronios}, "
                f"emoção: {v.emocao()}, disparos: {v.disparos} }}")
    if isinstance(v, CorpoValor):
        return (f"Corpo {{ x: {v.x}, y: {v.y}, "
                f"pousado: {v.pousado} }}")
    if isinstance(v, PlataformaValor):
        return (f"Plataforma {{ x: {v.x}, y: {v.y}, "
                f"largura: {v.largura} }}")
    if isinstance(v, FonteValor):
        return (f"Fonte {{ quantidade_glifos: "
                f"{v.quantidade_glifos}, unidades_por_em: "
                f"{v.unidades_por_em} }}")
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
                      FonteValor, PaginaValor, ElementoValor,
                      EstiloValor, InteracaoValor, ConsultaValor,
                           PedidoValor, RespostaValor, RotaValor,
                           ServicoValor, JogoValor, PetValor, CerebroValor,
                      CorpoValor, PlataformaValor,
                           MontadorVideoValor,
                      PedidoValor, RespostaValor, RotaValor,
                      ServicoValor, JogoValor, PetValor, CerebroValor,
                      CorpoValor, PlataformaValor,
                      MontadorVideoValor,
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
                           FonteValor, PaginaValor, ElementoValor,
                           EstiloValor, InteracaoValor, ConsultaValor,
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
            # mesma fórmula, sem objeto de cor por pixel
            # (fila web item 7: vinheta era metade do herói)
            dados = bytearray(valor.dados)
            piso = math.floor
            for y in range(valor.altura):
                dy = y - cy
                for x in range(valor.largura):
                    d = math.hypot(x - cx, dy) / maximo
                    t = (d - (1.0 - suavidade)) / suavidade
                    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
                    fator = 1.0 - forca * t * t * (3.0 - 2.0 * t)
                    if fator >= 1.0:
                        continue
                    i = (y * valor.largura + x) * 4
                    dados[i] = int(piso(dados[i] * fator + 0.5))
                    dados[i + 1] = int(piso(dados[i + 1] * fator
                                            + 0.5))
                    dados[i + 2] = int(piso(dados[i + 2] * fator
                                            + 0.5))
            return _imagem_de_dados(valor, dados)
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
        if nome == "texto_vetorial":
            return _imagem_texto_vetorial(
                valor, a[0], a[1], a[2], a[3], a[4], a[5], a[6])
        if nome == "texto_fonte":
            return _imagem_texto_fonte(
                valor, a[0], a[1], a[2], a[3], a[4], a[5])
        if nome == "gradiente_vertical":
            return _imagem_gradiente_vertical(valor, a[0], a[1])
        if nome == "gradiente_retângulo":
            return _imagem_gradiente_retangulo(
                valor, a[0], a[1], a[2], a[3], a[4], a[5])
        if nome == "retângulo_arredondado":
            return _imagem_retangulo_arredondado(
                valor, a[0], a[1], a[2], a[3], a[4], a[5])
        if nome == "cartão":
            return _imagem_cartao(
                valor, a[0], a[1], a[2], a[3], a[4], a[5], a[6])
        if nome == "transicionar":
            return _imagem_transicionar(valor, a[0], a[1])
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
            return self.metodo_de_tipo(base[3], nome, args(), modulo)
        valor = self.expressao(base, ambiente, modulo)
        a = args()
        if nome in ("para_json","para_xml","para_yaml",
                    "consultar","consultar_texto",
                    "consultar_com_variáveis"):
            tipo_base = modulo.tipos_de_metodo.get(id(no))
            if tipo_base is None:
                raise AssertionError(
                    f"tipo do receptor de {nome} não anotado")
            if nome.startswith("para_"):
                return _codifica_dado(valor, tipo_base, modulo,
                                      nome[5:])
            if nome == "consultar":
                return _executa_consulta(valor, tipo_base, a[0],
                                         modulo)
            if nome == "consultar_com_variáveis":
                return _executa_consulta(valor, tipo_base, a[0],
                                         modulo, dict(a[1]))
            try:
                selecoes = _analisa_consulta(a[0])
            except _ConsultaFalha as f:
                return erro_v(variante("ErroDeConsulta",
                                       f.variante, f.detalhe))
            return _executa_consulta(valor, tipo_base, selecoes,
                                     modulo)
        if isinstance(valor, ConsultaValor):
            if nome == "para_texto": return valor.para_texto()
            if nome == "nome": return valor.nome or valor.quando
        if isinstance(valor, JogoValor):
            if nome == "com_cores":
                return valor._copia(fundo=a[0], jogador=a[1],
                                    alvo=a[2])
            if nome == "com_velocidade":
                return valor._copia(velocidade=a[0])
            if nome == "título": return valor.titulo
            if nome == "largura": return valor.largura
            if nome == "altura": return valor.altura
            if nome == "alvos": return valor.alvos
            if nome == "segundos": return valor.segundos
            if nome == "gênero": return valor.genero
            if nome == "mapa": return tuple(valor.mapa)
            if nome == "técnicas": return tuple(valor.tecnicas)
        if isinstance(valor, PetValor):
            if nome == "com_temperamento":
                return valor._copia(temperamento=a[0])
            if nome == "com_neurônios":
                return valor._copia(neuronios=a[0])
            if nome == "com_semente":
                return valor._copia(semente=a[0])
            if nome == "com_frases":
                return valor._copia(frases=tuple(a[0]))
            if nome == "nome": return valor.nome
            if nome == "tamanho": return valor.tamanho
            if nome == "temperamento": return valor.temperamento
            if nome == "neurônios": return valor.neuronios
            if nome == "frases": return tuple(valor.frases)
            if nome == "cérebro":
                return CerebroValor(valor.neuronios, valor.semente)
            if nome == "corpo":
                return CorpoValor(0.0, 0.0, float(valor.tamanho),
                                  float(valor.tamanho))
            if nome == "para_c": return valor.para_c()
            if nome == "para_android": return valor.para_android()
        if isinstance(valor, CerebroValor):
            if nome == "estimular":
                return valor.estimular(a[0], a[1])
            if nome == "aprender": return valor.aprender(a[0])
            if nome == "emoção": return valor.emocao()
            if nome == "energia": return valor.energia
            if nome == "disparos": return valor.disparos
            if nome == "neurônios": return valor.neuronios
            if nome == "para_texto": return valor.para_texto()
        if isinstance(valor, CorpoValor):
            if nome == "com_velocidade":
                return valor._copia(vx=a[0], vy=a[1],
                                    pousado=False)
            if nome == "passo":
                return valor.passo(a[0], a[1], a[2], a[3])
            if nome == "girar":
                return valor._copia(angulo=valor.angulo + a[0])
            if nome == "x": return valor.x
            if nome == "y": return valor.y
            if nome == "vx": return valor.vx
            if nome == "vy": return valor.vy
            if nome == "ângulo": return valor.angulo
            if nome == "pousado": return valor.pousado
        if isinstance(valor, PlataformaValor):
            if nome == "x": return valor.x
            if nome == "y": return valor.y
            if nome == "largura": return valor.largura
        if isinstance(valor, PedidoValor):
            if nome == "método": return valor.metodo
            if nome == "caminho": return valor.caminho
            if nome == "corpo": return valor.corpo
            if nome == "consulta":
                return algum(valor.consulta[a[0]]) \
                    if a[0] in valor.consulta else NENHUM
            if nome == "parâmetro":
                return algum(valor.parametros[a[0]]) \
                    if a[0] in valor.parametros else NENHUM
            if nome == "cabeçalho":
                chave = a[0].lower()
                return algum(valor.cabecalhos[chave]) \
                    if chave in valor.cabecalhos else NENHUM
            if nome == "com_consulta":
                return valor._copia(consulta=dict(a[0]))
            if nome == "com_cabeçalho":
                cabecalhos = dict(valor.cabecalhos)
                cabecalhos[a[0].lower()] = a[1]
                return valor._copia(cabecalhos=cabecalhos)
        if isinstance(valor, RespostaValor):
            if nome == "estado": return valor.estado
            if nome == "corpo": return valor.corpo
            if nome == "tipo_de_conteúdo":
                return valor.tipo_conteudo
            if nome == "com_cabeçalho":
                return valor.com_cabecalho(a[0], a[1])
        if isinstance(valor, RotaValor):
            if nome == "método": return valor.metodo
            if nome == "caminho": return valor.caminho
        if isinstance(valor, ServicoValor):
            if nome == "atender":
                return self.atender_servico(valor, a[0], modulo)
            if nome == "quantidade_rotas":
                return len(valor.rotas)
            if nome == "banco_atual":
                return algum(valor.banco) \
                    if valor.banco is not None else NENHUM
        if isinstance(valor, BancoVersionadoValor):
            if nome == "gravar":
                return valor.gravar(a[0], a[1], a[2], a[3])
            if nome == "apagar":
                return valor.apagar(a[0], a[1], a[2])
            if nome == "obter": return valor.obter(a[0], a[1])
            if nome == "instantâneo":
                return valor.instantaneo(a[0])
            if nome == "versões":
                return tuple(range(len(valor.versoes)))
            if nome == "quantidade_versões":
                return len(valor.versoes)
            if nome == "última": return len(valor.versoes) - 1
            if nome == "pai":
                if not valor._existe(a[0]):
                    return valor._erro(a[0])
                pai = valor.versoes[a[0]][0]
                return certo(algum(pai) if pai >= 0 else NENHUM)
            if nome == "mensagem":
                if not valor._existe(a[0]):
                    return valor._erro(a[0])
                return certo(valor.versoes[a[0]][1])
            if nome == "histórico": return valor.historico(a[0])
        if isinstance(valor, RespostaBancoValor):
            if nome == "banco": return valor.banco
            if nome == "resposta": return valor.resposta
        if isinstance(valor, CaixaDeAreiaValor):
            if nome == "permitir": return valor.permitir(a[0])
            if nome == "permitidas": return valor.permitidas
            if nome == "permite": return a[0] in valor.permitidas
            if nome == "com_tempo_máximo":
                return valor.com_tempo_maximo(a[0])
            if nome == "tempo_máximo": return valor.tempo_maximo
            if nome == "com_saída_máxima":
                return valor.com_saida_maxima(a[0])
            if nome == "saída_máxima": return valor.saida_maxima
        if isinstance(valor, SomValor):
            if nome == "taxa": return valor.taxa
            if nome == "duração":
                return len(valor.amostras) / valor.taxa
            if nome == "quantidade_amostras":
                return len(valor.amostras)
            if nome == "pico": return valor.pico()
            if nome == "energia": return valor.energia()
            if nome == "amostras": return valor.amostras
            if nome == "com_ganho": return valor.com_ganho(a[0])
            if nome == "normalizar": return valor.normalizar()
            if nome == "misturar": return valor.misturar(a[0])
            if nome == "acrescentar":
                return valor.acrescentar(a[0])
            if nome == "com_envelope":
                return valor.com_envelope(a[0], a[1], a[2], a[3])
            if nome == "com_filtro_passa_baixas":
                return valor._filtro(a[0], True)
            if nome == "com_filtro_passa_altas":
                return valor._filtro(a[0], False)
            if nome == "com_eco":
                return valor.com_eco(a[0], a[1])
            if nome == "com_reverberação":
                return valor.com_reverberacao(a[0])
            if nome == "para_wav": return valor.para_wav()
            if nome == "para_svg":
                return valor.para_svg(a[0], a[1])
        if isinstance(valor, Capacidade):
            return self.metodo_capacidade(valor, nome, a, modulo)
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
        if isinstance(valor, FonteValor):
            if nome == "largura":
                return valor.largura(a[0], a[1])
            if nome in ("ascendente", "descendente",
                        "altura_linha"):
                if not math.isfinite(a[0]) or a[0] <= 0.0:
                    return 0.0
                escala = a[0] / valor.unidades_por_em
                if nome == "ascendente":
                    return valor.ascendente_unidades * escala
                if nome == "descendente":
                    return -valor.descendente_unidades * escala
                return (valor.ascendente_unidades -
                        valor.descendente_unidades +
                        valor.linha_unidades) * escala
            if nome == "quantidade_glifos":
                return valor.quantidade_glifos
            if nome == "unidades_por_em":
                return valor.unidades_por_em
            if nome == "selo":
                return _selo_octetos(valor.octetos)
        if isinstance(valor, MontadorVideoValor):
            if nome == "acrescentar":
                valor.acrescentar_camada(a[0]); return UNIDADE
            if nome == "acrescentar_quadro":
                valor._guarda(a[0]); return UNIDADE
            if nome == "quantidade_quadros":
                return len(valor.partes)
            if nome == "largura": return valor.fundo.largura
            if nome == "altura": return valor.fundo.altura
            if nome == "congelar": return valor.congelar()
        if isinstance(valor, VideoValor):
            if nome == "quantidade_quadros":
                return valor.quantidade
            if nome == "largura": return valor.largura
            if nome == "altura": return valor.altura
            if nome == "duração":
                return valor.quantidade / \
                    valor.quadros_por_segundo
            if nome == "quadro":
                return algum(valor.quadro_em(a[0])) \
                    if 0 <= a[0] < valor.quantidade else NENHUM
            if nome == "para_gif":
                return _video_para_gif(valor)
        if isinstance(valor, PaginaValor):
            if nome == "com_estilo":
                return valor._copia(estilos=valor.estilos + ((a[0], a[1]),))
            if nome == "com_estilo_dentro_de":
                regra = EstiloValor(regras=((
                    "." + _web_nome_seguro(a[0]) + " ." +
                    _web_nome_seguro(a[1]), a[2]),))
                return valor._copia(estilos=valor.estilos + (("", regra),))
            if nome == "com_interação":
                return valor._copia(interacoes=valor.interacoes + (a[0],))
            if nome == "com_tema":
                return valor._copia(tema=(a[0], a[1], a[2]))
            if nome == "avisos_de_classes":
                return valor.avisos_de_classes()
            if nome == "para_html": return valor.para_html()
            if nome == "para_css": return valor.para_css()
            if nome == "para_javascript": return valor.para_javascript()
            if nome == "título": return valor.titulo
            if nome == "quantidade_elementos": return valor.quantidade()
        if isinstance(valor, ElementoValor):
            if nome == "com_classe":
                return valor._copia(classes=valor.classes + (a[0],))
            if nome == "classes": return valor.classes
            if nome == "com_identificador":
                return valor._copia(identificador=a[0])
            if nome == "com_estilo":
                return valor._copia(estilo=EstiloValor(
                    valor.estilo.declaracoes + a[0].declaracoes,
                    valor.estilo.regras + a[0].regras))
            if nome == "para_html": return valor.para_html()
            if nome == "quantidade_elementos": return valor.quantidade()
        if isinstance(valor, EstiloValor):
            if nome in DECLARACOES_DE_ESTILO:
                propriedade = DECLARACOES_DE_ESTILO[nome]
                return valor.com(propriedade,
                                 _valor_de_estilo(propriedade, a[0]))
            # fila web item 3: estado/pseudo/descendente em
            # português; seletor interno nasce do emissor
            if nome == "pairando":
                return valor.com_regra(":hover", a[0])
            if nome == "com_foco":
                return valor.com_regra(":focus-visible", a[0])
            if nome == "antes":
                return valor.com_regra("::before", a[0])
            if nome == "depois":
                return valor.com_regra("::after", a[0])
            if nome == "dentro":
                return valor.com_regra(
                    " ." + _web_nome_seguro(a[0]), a[1])
            if nome == "com_declaracao_legada":
                return valor.com(a[0], a[1])
            if nome == "para_css": return valor.para_css()
        if isinstance(valor, InteracaoValor):
            if nome == "para_javascript": return valor.para_javascript()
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
            if nome in ("suavizar_entrada", "suavizar_saída",
                        "suavizar_entrada_saída"):
                if math.isnan(valor): return math.nan
                parte = min(1.0, max(0.0, valor))
                if nome == "suavizar_entrada":
                    return parte * parte * parte
                if nome == "suavizar_saída":
                    resto = 1.0 - parte
                    return 1.0 - resto * resto * resto
                if parte < 0.5:
                    return 4.0 * parte * parte * parte
                resto = -2.0 * parte + 2.0
                return 1.0 - resto * resto * resto / 2.0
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
    def metodo_de_tipo(self, tipo_nome, nome, a, modulo=None):
        if nome in ("de_json", "de_xml", "de_yaml"):
            if modulo is not None and \
                    _corpo_tipo_modulo(modulo, tipo_nome) is not None:
                alvo = ("usuario", tipo_nome)
            else:
                alvo = T(tipo_nome)
            return _decodifica_dado(a[0], alvo, modulo, nome[3:])
        if tipo_nome == "Consulta":
            if nome == "campo":
                return ConsultaValor(a[0])
            if nome == "campo_com":
                return ConsultaValor(a[0], filhos=tuple(a[1]))
            if nome == "quando":
                return ConsultaValor(filhos=tuple(a[1]),
                                     quando=a[0])
            if nome == "analisar":
                try:
                    return certo(tuple(_analisa_consulta(a[0])))
                except _ConsultaFalha as f:
                    return erro_v(variante("ErroDeConsulta",
                                           f.variante, f.detalhe))
        if tipo_nome == "PedidoDoServiço" and nome == "de":
            return PedidoValor(a[0], a[1], a[2])
        if tipo_nome == "RespostaDoServiço":
            if nome == "json":
                return RespostaValor(
                    a[0], a[1], "application/json; charset=utf-8")
            if nome == "texto":
                return RespostaValor(
                    a[0], a[1], "text/plain; charset=utf-8")
            if nome == "página":
                return RespostaValor(
                    200, a[0].para_html(),
                    "text/html; charset=utf-8")
            if nome == "erro":
                return _resposta_erro_json(a[0], a[1])
        if tipo_nome == "RotaDoServiço" and nome in (
                "obter","enviar","substituir","apagar","corrigir"):
            return RotaValor(nome, a[0], a[1])
        if tipo_nome == "ServiçoDeRede" and nome == "de":
            return ServicoValor(tuple(a[0]))
        if tipo_nome == "ServiçoDeRede" and nome == "com_banco":
            return ServicoValor((), banco=a[0], tratador_banco=a[1])
        if tipo_nome == "BancoVersionado" and nome == "novo":
            return BancoVersionadoValor()
        if tipo_nome == "RespostaDoBanco" and nome == "de":
            return RespostaBancoValor(a[0], a[1])
        if tipo_nome == "Som":
            if nome == "silêncio":
                return SomValor.silencio(a[0])
            if nome == "tom":
                return SomValor.tom(a[0], a[1], a[2])
            if nome == "nota":
                return SomValor.nota(a[0], a[1])
            if nome == "ruído":
                return SomValor.ruido(a[0], a[1])
            if nome == "melodia":
                return SomValor.melodia(a[0], a[1])
            if nome == "grãos":
                return SomValor.graos(a[0], a[1])
        if tipo_nome == "CaixaDeAreia" and nome == "padrão":
            return CaixaDeAreiaValor()
        if tipo_nome == "CaixaDeAreia" and nome == "com_permitidas":
            caixa = CaixaDeAreiaValor(permitidas=())
            for nome_cap in a[0]:
                resultado = caixa.permitir(nome_cap)
                if resultado[2] == "Erro":
                    return resultado
                caixa = resultado[3][0]
            return certo(caixa)
        if nome in ("falsa", "falso", "falsos", "falsas") and tipo_nome in CAPACIDADES:
            dados = a[0] if a else None
            if tipo_nome == "Servidor": dados = "falso"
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
        if tipo_nome == "Imagem" and \
                nome == "largura_texto_vetorial":
            return _largura_texto_vetorial(a[0], a[1], a[2])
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
        if tipo_nome == "Vídeo" and nome == "montador":
            return MontadorVideoValor(a[0], a[1])
        if tipo_nome == "Vídeo" and nome == "renderizar":
            return _video_renderizar(self, a[0], a[1], a[2],
                                     modulo)
        if tipo_nome == "Fonte" and nome == "de":
            return _fonte_de(a[0])
        # fatia web (7.16)
        if tipo_nome == "Página" and nome == "de":
            return PaginaValor(a[0], a[1], a[2])
        if tipo_nome == "Elemento":
            if nome == "título":
                return ElementoValor("título", a[1], nivel=a[0])
            if nome == "parágrafo":
                return ElementoValor("parágrafo", a[0])
            if nome == "ligação":
                return ElementoValor("ligação", a[0], a[1])
            if nome == "botão":
                return ElementoValor("botão", a[0], a[1])
            if nome == "botão_com_filhos":
                return ElementoValor("botão_com_filhos", a[0],
                                     filhos=a[1])
            if nome == "ligação_com_filhos":
                return ElementoValor("ligação_com_filhos", a[0],
                                     filhos=a[1])
            if nome == "imagem":
                return ElementoValor("imagem", a[0], a[1])
            if nome == "lista":
                return ElementoValor(
                    "lista", filhos=tuple(
                        ElementoValor("texto", item) for item in a[0]))
            if nome == "cartão":
                return ElementoValor("cartão", a[0], a[1])
            if nome in ("cabeçalho", "navegação",
                        "conteúdo_principal", "rodapé"):
                return ElementoValor(nome, filhos=a[0])
            if nome in ("seção", "formulário"):
                return ElementoValor(nome, a[0], filhos=a[1])
            if nome == "campo":
                return ElementoValor(
                    "campo", a[0], a[2],
                    filhos=(ElementoValor("texto", a[1]),))
            if nome == "área_de_texto":
                return ElementoValor("área_de_texto", a[0], a[1])
            if nome == "tela":
                return ElementoValor("tela", a[0], a[1],
                                     largura=a[2], altura=a[3])
            if nome == "código":
                return ElementoValor("código", a[0])
            if nome == "vídeo":
                return ElementoValor("vídeo", a[0], a[1])
            if nome == "áudio":
                return ElementoValor("áudio", a[0], a[1])
            if nome == "ícone_vetorial":
                return ElementoValor(
                    "ícone_vetorial", a[0],
                    filhos=tuple(ElementoValor("texto", caminho)
                                 for caminho in a[1]))
        if tipo_nome == "Estilo":
            if nome == "vazio": return EstiloValor()
            if nome == "dentro_de":
                return EstiloValor(regras=((
                    "." + _web_nome_seguro(a[0]) + " ." +
                    _web_nome_seguro(a[1]), a[2]),))
            if nome == "legado": return EstiloValor(tuple(a[0].items()))
        if tipo_nome == "Interação":
            if nome == "alternar_classe":
                return InteracaoValor(nome, a[0], a[1], a[2])
            if nome == "mostrar_e_ocultar":
                return InteracaoValor(nome, a[0], a[1])
            if nome == "contador":
                return InteracaoValor(nome, a[0], a[1], numero=a[2])
            if nome == "mostrar_mensagem":
                return InteracaoValor(nome, a[0], a[1], a[2])
            if nome == "filtrar_lista":
                return InteracaoValor(nome, a[0], a[1])
            if nome == "alternar_tema":
                return InteracaoValor(nome, a[0])
            if nome == "jogo":
                return InteracaoValor(nome, a[1], a[2], a[3],
                                      jogo=a[0])
        if tipo_nome == "Jogo" and nome == "coleta":
            return JogoValor(a[0], a[1], a[2], a[3], a[4])
        if tipo_nome == "Jogo" and nome == "labirinto":
            inimigos = sum(linha.count("I") for linha in a[3])
            return JogoValor(a[0], a[1], a[2], inimigos, 0,
                             genero="labirinto", mapa=tuple(a[3]))
        if tipo_nome == "Jogo" and nome == "labirinto_realista":
            inimigos = sum(linha.count("I") for linha in a[3])
            return JogoValor(a[0], a[1], a[2], inimigos, 0,
                             genero="labirinto_realista",
                             mapa=tuple(a[3]),
                             tecnicas=tuple(a[4]))
        if tipo_nome == "Jogo" and \
                nome == "técnicas_do_realismo":
            return tuple(TECNICAS_DO_REALISMO)
        if tipo_nome == "Pet" and nome == "corvo":
            return PetValor(a[0], a[1])
        if tipo_nome == "Cérebro" and nome == "pulsado":
            return CerebroValor(a[0], a[1])
        if tipo_nome == "Cérebro" and nome == "de_texto":
            cerebro = CerebroValor.de_texto(a[0])
            if cerebro is None:
                return erro_v(variante("ErroDeAnálise",
                                       "FormatoInválido", a[0]))
            return certo(cerebro)
        if tipo_nome == "Corpo" and nome == "de":
            return CorpoValor(a[0], a[1], a[2], a[3])
        if tipo_nome == "Plataforma" and nome == "de":
            return PlataformaValor(a[0], a[1], a[2])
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

    def atender_servico(self, servico, pedido, modulo):
        """Roteamento puro (7.18): primeira rota que casa método
        e caminho; caminho sem método é 405, sem rota é 404,
        tratador que estoura conta é 500 — nunca queda muda.
        Com banco (7.22), o tratador puro recebe o banco atual e
        devolve RespostaDoBanco; só então a referência troca —
        pedido que falha não grava versão."""
        if servico.tratador_banco is not None:
            try:
                troca = self.chama(servico.tratador_banco,
                                   [servico.banco, pedido], modulo)
            except (ContaErro, RecursionError):
                return _resposta_erro_json(
                    500, "erro interno do serviço")
            if not isinstance(troca, RespostaBancoValor):
                return _resposta_erro_json(
                    500, "tratador do banco não devolveu "
                    "RespostaDoBanco")
            servico.banco = troca.banco
            return troca.resposta
        metodos_do_caminho = []
        for rota in servico.rotas:
            parametros = _casa_rota(rota, pedido)
            if parametros is None:
                continue
            if rota.metodo != pedido.metodo:
                if rota.metodo not in metodos_do_caminho:
                    metodos_do_caminho.append(rota.metodo)
                continue
            completo = pedido._copia(parametros=parametros)
            try:
                return self.chama(rota.tratador, [completo],
                                  modulo)
            except (ContaErro, RecursionError):
                return _resposta_erro_json(
                    500, "erro interno do serviço")
        if metodos_do_caminho:
            return _resposta_erro_json(
                405, "método não permitido neste caminho"
                ).com_cabecalho(
                    "Allow", ", ".join(metodos_do_caminho))
        return _resposta_erro_json(
            404, "rota não encontrada: " + pedido.caminho)
    def metodo_capacidade(self, cap, nome, a, modulo=None):
        if nome == "restrita_a":
            return cap.restringe(a[0])
        erro = lambda v, caminho: erro_v(variante("ErroDeArquivo", v, caminho))
        if cap.tipo == "Argumentos":
            if nome == "restritos_ao_vocabulario":
                return restringir_argumentos(tuple(cap.dados or ()),
                                             a[0])
            return tuple(cap.dados or ())
        if cap.tipo == "Servidor":
            if cap.dados == "falso":
                return certo(UNIDADE)
            return _servir_http(a[0], a[1], self, modulo,
                                nome == "servir_uma")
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
                        return erro_v(variante("ErroDeRede", "RespostaDoServiço",
                                               resposta.status, dados))
                    return certo(dados)
            except urllib.error.HTTPError as e:
                return erro_v(variante("ErroDeRede", "RespostaDoServiço", e.code,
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
           "  imagens de Caio, cobertura simples de todas):",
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
           "  casa (pontilhamento, LZW próprio, diferença",
           "  entre quadros com transparente e recorte na",
           "  caixa do que mudou, mesmo byte nos motores).",
           "  Vídeo rápido (7.13): Vídeo.montador(fundo, ritmo)",
           "  congela fundo, acrescentar(camada)/",
           "  acrescentar_quadro guardam só a diferença,",
           "  congelar() entrega; Vídeo guarda partes, não",
           "  quadros inteiros acumulando. Vídeo.renderizar(",
           "  quantidade, ritmo, função(quadro) -> Imagem)",
           "  paraleliza nos núcleos, resultado idêntico.",
           "  MP4/som/borrão de movimento/GPU fora nomeados.",
           "- Tipografia e movimento (fatia 21): título e",
           "  interface usam img.texto_vetorial(texto, x, y,",
           "  tamanho, peso, espaçamento, cor) — fonte de",
           "  traços da casa com acento pt-BR desenhado, y é",
           "  o topo da caixa alta, tamanho é a altura dela,",
           "  peso 0,13 normal/0,20 pesado; medir antes com",
           "  Imagem.largura_texto_vetorial(texto, tamanho,",
           "  espaçamento). texto 5x7 é só ficha miúda.",
           "  Curvas: parte.suavizar_entrada()/suavizar_",
           "  saída()/suavizar_entrada_saída() cúbicas presas",
           "  em 0-1. Fundo e cartão: gradiente_vertical/",
           "  gradiente_retângulo, retângulo_arredondado e",
           "  cartão(x, y, largura, altura, raio, cor,",
           "  sombra) com sombra suave; montador tem os",
           "  mesmos comandos devolvendo Unidade. Cena troca",
           "  com img.transicionar(outra, parte). GIF agora",
           "  tem paleta adaptativa de 255 cores por corte",
           "  mediano determinístico + índice 255 transparente",
           "  da diferença entre quadros, sem cubo 3-3-2.",
           "- Fonte verdadeira (fatia 22, 7.15): arquivo TTF",
           "  entra como dado — octetos lidos pela capacidade",
           "  LeituraDeArquivos, fonte = Fonte.de(octetos)",
           "  com erro nomeado ErroDeFonte; peso é o arquivo",
           "  (400/700/900 são três valores). Desenhar:",
           "  img.texto_fonte(fonte, texto, x, y, tamanho,",
           "  cor) com (x, y) na linha de base e tamanho o",
           "  corpo (em) em pontos; medir antes com",
           "  fonte.largura(texto, tamanho) e métricas",
           "  fonte.ascendente/descendente/altura_linha(",
           "  tamanho). Contorno quadrático preenchido",
           "  nonzero, superamostragem 4x4, mesmo pixel nos",
           "  motores/perfis; montador tem texto_fonte igual",
           "  devolvendo Unidade. CFF/OTTO, ttcf, cmap sem",
           "  formato 4, kerning, hinting e shaping fora",
           "  nomeados; sem glifo usa o .notdef da fonte.",
           "- Página web (fatia web, 7.16): página é dado —",
           "  Página.de(título, descrição, [Elemento...]) com",
           "  Elemento.título(nível,texto)/parágrafo/ligação/",
           "  botão(texto,id)/botão_com_filhos(id,[ícone,nome])/",
           "  ligação_com_filhos(destino,[ícone,nome]) — botão/",
           "  ligação nativos focáveis por teclado, sem",
           "  interativo aninhado (emissor vira trecho);",
           "  imagem(alternativo,origem)/lista/",
           "  cartão/cabeçalho/navegação/conteúdo_principal/",
           "  seção(id,filhos)/rodapé/formulário(id,filhos)/",
           "  campo(id,rótulo,tipo)/área_de_texto/código(texto)/",
           "  vídeo(rótulo,origem); com_classe/",
           "  com_estilo devolvem Elemento novo. Estilo é",
           "  declaração tipada em português encadeada:",
           "  Estilo.vazio().tamanho_da_fonte(\"1.25rem\")",
           "  .cor(\"var(--destaque)\").largura_máxima(\"44rem\")",
           "  .margem(\"0 automático\").exibição(\"bloco\");",
           "  valor enumerado também em português (bloco/",
           "  flexível/grade/centro/sólida/automático), o",
           "  emissor traduz. Mapa cru com chave da folha é",
           "  só emergência nomeada: Estilo.legado(mapa) e",
           "  com_declaracao_legada(propriedade,valor).",
           "  Descendente/estado/pseudo sem seletor cru:",
           "  estilo.dentro(filha,estilo)/pairando(estilo)/",
           "  com_foco(estilo)/antes(estilo)/depois(estilo)",
           "  (conteúdo(texto) no pseudo), Estilo.dentro_de",
           "  (pai,filha,estilo) e Página.com_estilo_dentro",
           "  _de(pai,filha,estilo); regra aninhada só em",
           "  com_estilo. Ícone é Elemento.ícone_vetorial",
           "  (rótulo,[caminhos]) traço 24x24, rótulo vazio",
           "  decorativo. Página.",
           "  com_estilo(classe,estilo)/com_tema(fundo,texto,",
           "  destaque)/com_interação(Interação...). Interação",
           "  fechada: mostrar_e_ocultar(botão,alvo)/",
           "  alternar_classe/contador/mostrar_mensagem/",
           "  filtrar_lista/alternar_tema — sem JS",
           "  livre nem HTML solto; com_classe repetido",
           "  deduplica no valor (ordem da primeira",
           "  declaração, elemento.classes()); conflito de",
           "  propriedade entre classes da mesma peça vira",
           "  aviso nomeado em pagina.avisos_de_classes() e",
           "  comentário no HTML, vencedora pela ordem da",
           "  folha. Texto escapado, destino",
           "  perigoso vira #. Saída: pagina.para_html() (HTML",
           "  semântico pt-BR + CSS responsivo + JS embutidos),",
           "  para_css()/para_javascript() separados; escrever",
           "  é EscritaDeArquivos. Banco fora nomeado.",
           "- Dado tipado e consulta (fatia dados, 7.17): quem",
           "  manda é o tipo declarado — valor.para_json/xml/yaml()",
           "  e Tipo.de_json/xml/yaml(texto) devolvem Resultado com",
           "  ErroDeDado nomeado e caminho ($.campo), nunca mapa",
           "  solto. Registro é objeto de campos, variante é",
           "  {construtor,valores}, Opcional é ausência, Resultado",
           "  é certo/erro; Decimal exato, Inteiro 64 bits sem perda",
           "  silenciosa, YAML subconjunto seguro (on não vira",
           "  lógico), XML sem DOCTYPE. Consulta estilo GraphQL:",
           "  registro.consultar_texto(\"{ nome endereço { cidade } }\")",
           "  ou Consulta.campo/campo_com/quando + consultar;",
           "  seleção conferida contra o tipo, resposta JSON só com",
           "  o pedido, apelido/limite/$variável/... quando",
           "  Construtor entram; campo desconhecido é ErroDeConsulta.",
           "- ServiçoDeRede e API (fatia serviço, 7.18): rota/pedido/",
           "  resposta são dado — ServiçoDeRede.de([RotaDoServiço.obter(\"/itens\", f),",
           "  RotaDoServiço.enviar(\"/consulta\", g)]); servico.atender(pedido)",
           "  roteia puro e testável (404/405/500 JSON da casa),",
           "  parâmetro é segmento :nome, método é verbo português",
           "  (obter/enviar/substituir/apagar/corrigir). RespostaDoServiço.",
           "  json/texto/página/erro(estado, corpo). Abrir porta é",
           "  capacidade Servidor na assinatura de principal:",
           "  servidor.servir(porta, servico) ou servir_uma;",
           "  Servidor.falso() só em teste. Hospedeiro liga só em",
           "  127.0.0.1, sem TLS nesta fatia, corpo até 1 MiB.",
           "- Jogo jogável (fatias jogo 7.19 e labirinto 7.20):",
           "  Elemento.tela (canvas acessível com rótulo) +",
           "  Jogo.coleta(título, largura, altura, alvos,",
           "  segundos) ou Jogo.labirinto(título, largura,",
           "  altura, mapa: Lista<Texto>) — primeira pessoa",
           "  por raios, mapa como dado (# parede, J jogador,",
           "  I inimigo, C chave, P porta, S saída, M munição,",
           "  V vida), vida/munição/chave no placar, HUD de",
           "  objetivo (seta/distância/direção da chave,",
           "  porta e saída), marca de acerto, som gerado",
           "  curto, teclado, ponteiro e toque;",
           "  com_cores/com_velocidade e",
           "  Interação.jogo(jogo, tela, placar, mensagem).",
           "  JS é saída gerada, nunca escrita à mão; lógica",
           "  FPS no navegador é runtime gerado fechado, não",
           "  Aprumo executando — Aprumo no navegador",
           "  espera WASM. Realista (7.24):",
           "  Jogo.labirinto_realista(título, largura, altura,",
           "  mapa, técnicas) com as 24 técnicas nomeadas de",
           "  Jogo.técnicas_do_realismo() como dado (operação",
           "  booleana, chanfro, kit modular, triplanar,",
           "  deslocamento, ambientação, traçado de caminhos",
           "  aproximado, redução de ruído, poeira,",
           "  anisotropia, desgaste, mira holográfica, recuo",
           "  por mola, luz dinâmica, corpo rígido, fluidos",
           "  por partícula, calor, paralaxe, ricochete,",
           "  Voronoi, destruição procedural, exposição,",
           "  flare anamórfico, grão de filme); mapa ganha",
           "  B barril, X caixa, G vidro, D porta",
           "- Pet de tela (fatia corvo pet, 7.21):",
           "  Pet.corvo(nome, tamanho) com_temperamento/",
           "  com_neurônios/com_semente/com_frases; cérebro() é",
           "  Cérebro pulsado puro (estimular(canal, força),",
           "  aprender(recompensa), emoção(), energia()); corpo()",
           "  é Corpo físico puro (passo(dt, gravidade, chão,",
           "  plataformas: Lista<Plataforma>), pouso em topo de",
           "  janela só com geometria, nunca título/conteúdo);",
           "  para_c() gera programa de tela C próprio (janela",
           "  transparente sempre no topo no formato da carinha:",
           "  telinha com dois olhos expressivos, sem corpo;",
           "  física, memória local, bandeja/menu, pânico",
           "  Ctrl+Alt+Shift+B); para_android() gera o",
           "  aplicativo Android completo (Kotlin como saída,",
           "  sobreposição explicada em português antes de",
           "  pedir, carinho por vaivém do dedo, arrastar/",
           "  arremessar, travessura, sono/protesto, memória",
           "  só no aparelho, sem rede, pânico recolher na",
           "  notificação). Inspirado no",
           "  mecanismo do Pestinha, código e frases nossos",
           "- Banco versionado (projeto 2, 7.22):",
           "  BancoVersionado.novo() é valor imutável; gravar(pai,",
           "  chave, valor, mensagem) e apagar(pai, chave, mensagem)",
           "  devolvem Resultado<BancoVersionado, ErroDeBanco> com",
           "  versão nova guardando só a diferença — ramo a partir de",
           "  qualquer pai, sem copiar a história. obter(versão,",
           "  chave), instantâneo(versão), histórico(versão), pai,",
           "  mensagem, versões, última: ler versão antiga é viagem",
           "  no tempo. Serviço com estado é ServiçoDeRede.com_banco",
           "  (banco, tratador) com tratador puro (banco, pedido) ->",
           "  RespostaDoBanco.de(banco_novo, resposta); o hospedeiro",
           "  só troca a referência depois do pedido. Domínio fora",
           "  do núcleo: aprumo contexto dominio:banco",
           "- Som procedural (projeto 4, 7.25):",
                         "- Sandbox de agente MCP (projeto 3, 7.23):",
           "  CaixaDeAreia.padrão() é política como dado — só",
           "  Diário e Argumentos; permitir(nome) devolve",
           "  Resultado<CaixaDeAreia, ErroDeAgente> e recusa",
           "  Estrangeiras/Servidor sempre. aprumo mcp serve",
           "  ferramentas executar_aprumo/verificar_aprumo/",
           "  contexto_aprumo por stdio; hospedeiro concede com",
           "  --permitir Nome[:restrição], manifesto da",
           "  assinatura fora da concessão recusa APR701 antes",
           "  de executar, importe recusa APR703, tempo esgotado",
           "  APR702, código grande APR704, Erro de principal",
           "  APR705, trabalhador caído APR706. Sem Rede nem",
           "  EscritaDeArquivos concedidas, o",
           "  script fisicamente não as recebe. Domínio fora do",
           "  núcleo: aprumo contexto dominio:agente",
           "- Som procedural (projeto 4, 7.25):",
           "  Som.tom(frequência, duração, forma) com forma",
           "  senoidal/triangular/quadrada/serra; Som.nota(nome,",
           "  duração) em português (dó ré mi fá sol lá si,",
           "  sustenido/bemol, oitava, pausa) com harmônicos;",
           "  Som.melodia(notas, andamento), Som.ruído(duração,",
           "  semente) determinístico e Som.grãos(duração,",
           "  semente) — partículas sonoras pentatônicas.",
           "  Som é valor imutável mono 44100 Hz: misturar,",
           "  acrescentar, com_ganho, normalizar, com_envelope",
           "  (ataque, decaimento, sustentação, soltura),",
           "  com_filtro_passa_baixas/altas(corte), com_eco",
           "  (atraso, retorno), com_reverberação(mistura),",
           "  pico/energia/duração e para_wav() -> Octetos PCM",
           "  16 bits nosso, sem biblioteca externa; escrever é",
           "  EscritaDeArquivos, tocar é do hospedeiro. Erro é",
           "  Resultado<Som, ErroDeSom> nomeando. Domínio fora",
           "  do núcleo: aprumo contexto dominio:som",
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
    # Fatia 3 (01/01/2027): arte/3D/vídeo fora do núcleo.
    # As regras dessas fatias saem de "Regras" para seção de domínio;
    # núcleo = tipos, capacidades, conta conferida, erros. O completo
    # mantém todas as linhas, só muda a ordem/seção.
    _dominio_prefixos = ("- Sandbox de agente MCP (projeto 3, 7.23):",
                         "- Banco versionado (projeto 2, 7.22):",
                         "- Pet de tela (fatia corvo pet, 7.21):",
                         "- Potência e realismo (fatia 16)",
                         "- O construtor nosso (fatia 18)",
                         "- Camadas das imagens (fatia 19",
                         "- Vídeo nosso (fatia 20)",
                         "- Tipografia e movimento (fatia 21)",
                         "- Fonte verdadeira (fatia 22")
    _nucleo, _dominio, _coletando = [], [], False
    for _linha in out:
        if _linha.startswith(_dominio_prefixos):
            _coletando = True
        elif _linha.startswith("- "):
            _coletando = False
        (_dominio if _coletando else _nucleo).append(_linha)
    out = _nucleo + ["", "## Domínios (bibliotecas de domínio, fora do",
                     "núcleo; manifestos em dominios/arte/, dominios/pet/, dominios/banco/, dominios/agente/ e dominios/som/)"] + _dominio
    out += ["", "## Exemplos canônicos mínimos (um por construção;",
            "copie a forma, não o domínio; código válido e testado)",
            "Não existe: se sem senão, tipo X registro sem =, último",
            "valor solto como retorno, método inventado (dividir/tamanho),",
            "se como comando no laço, ErroDeArquivo(\"…\") como construtor.",
            "Método só o que a biblioteca assina; na dúvida, caso/se.",
            '// função: retorne é obrigatório; última expressão sozinha não devolve',
            'função dobro(n: Inteiro) -> Inteiro {',
            '  retorne n * 2',
            '}',
            '',
            '// se é expressão, senão sempre; ramo é valor, não comando solto',
            'função sinal(n: Inteiro) -> Texto {',
            '  retorne se n >= 0 {',
            '    "não negativo"',
            '  } senão {',
            '    "negativo"',
            '  }',
            '}',
            '',
            '// registro: tipo Nome = registro { ... }; construir Nome { campo: valor }',
            'tipo Livro = registro { título: Texto, páginas: Inteiro }',
            '',
            'função longo(livro: Livro) -> Lógico {',
            '  retorne livro.páginas > 300',
            '}',
            '',
            '// variante + caso exaustivo: braço é Padrão => valor (sem verifique dentro)',
            'tipo Tinta = variantes { Vermelha, Verde, Azul }',
            '',
            'função nome_da_tinta(tinta: Tinta) -> Texto {',
            '  retorne caso tinta {',
            '    Vermelha => "vermelha"',
            '    Verde => "verde"',
            '    Azul => "azul"',
            '  }',
            '}',
            '',
            '// Resultado: Certo/Erro são valores; caso abre, tente propaga',
            'função metade(n: Inteiro) -> Resultado<Inteiro, Texto> {',
            '  retorne se n % 2 == 0 {',
            '    Certo(n / 2)',
            '  } senão {',
            '    Erro("ímpar")',
            '  }',
            '}',
            '',
            'função quarto(n: Inteiro) -> Resultado<Inteiro, Texto> {',
            '  seja meia = tente metade(n)',
            '  retorne metade(meia)',
            '}',
            '',
            '// conta conferida: resultado(conta) devolve Resultado',
            'função taxa_conferida(base: Decimal) -> Resultado<Decimal, ErroDeConta> {',
            '  retorne resultado(base * 5%)',
            '}',
            '',
            '// lista: variável local muda, para cada percorre, seja é constante',
            'função somar_todos(valores: Lista<Inteiro>) -> Inteiro {',
            '  variável total = 0',
            '  para cada valor em valores {',
            '    total = total + valor',
            '  }',
            '  retorne total',
            '}',
            '',
            '// laço com condição: se segue expressão, nunca comando solto;',
            '// atribua o valor dos dois ramos (senão devolve o acumulado)',
            'função contar_grandes(pesos: Lista<Inteiro>) -> Inteiro {',
            '  variável total = 0',
            '  para cada peso em pesos {',
            '    total = se peso > 100 {',
            '      total + 1',
            '    } senão {',
            '      total',
            '    }',
            '  }',
            '  retorne total',
            '}',
            '',
            '// texto: separar devolve Lista<Texto>, quantidade conta, aparar apara pontas',
            'função quantas_partes(texto: Texto) -> Inteiro {',
            '  retorne se texto.aparar().está_vazio() {',
            '    0',
            '  } senão {',
            '    texto.aparar().separar(",").quantidade()',
            '  }',
            '}',
            '',
            '// capacidade é parâmetro; em teste, falsa com mapa literal ["nome" => valor]',
            'função ler_titulo(arquivos: LeituraDeArquivos)',
            '    -> Resultado<Texto, ErroDeArquivo> {',
            '  seja conteúdo = tente arquivos.ler_texto("titulo.txt")',
            '  retorne Certo(conteúdo.aparar())',
            '}',
            '',
            '// erro nomeado é variante qualificada do tipo, nunca o tipo',
            '// como construtor: nada de ErroDeArquivo("...") nem Erro("...")',
            '// onde o tipo do erro é ErroDeArquivo. Variantes dele, todas',
            '// carregando o caminho (Texto): NãoEncontrado, SemPermissão,',
            '// ForaDoAlcance, NãoÉTexto, FalhaDoSistema. ErroDeConta:',
            '// Estouro, DivisãoPorZero, NãoÉInteiro, IntervaloVazio,',
            '// NãoÉDecimal — sem valor carregado. Construir e abrir:',
            'função ler_obrigatório(arquivos: LeituraDeArquivos, caminho: Texto)',
            '    -> Resultado<Texto, ErroDeArquivo> {',
            '  seja conteúdo = tente arquivos.ler_texto(caminho)',
            '  retorne se conteúdo.aparar().está_vazio() {',
            '    Erro(ErroDeArquivo.NãoÉTexto(caminho))',
            '  } senão {',
            '    Certo(conteúdo.aparar())',
            '  }',
            '}',
            '',
            'função caminho_do_erro(erro: ErroDeArquivo) -> Texto {',
            '  retorne caso erro {',
            '    ErroDeArquivo.NãoEncontrado(caminho) => caminho',
            '    ErroDeArquivo.SemPermissão(caminho) => caminho',
            '    ErroDeArquivo.ForaDoAlcance(caminho) => caminho',
            '    ErroDeArquivo.NãoÉTexto(caminho) => caminho',
            '    ErroDeArquivo.FalhaDoSistema(caminho) => caminho',
            '  }',
            '}',
            '',
            'teste "exemplos canônicos" {',
            '  verifique dobro(3) == 6',
            '  verifique sinal(-1) == "negativo"',
            '  seja livro = Livro { título: "Dom Casmurro", páginas: 256 }',
            '  verifique longo(livro) == falso',
            '  verifique nome_da_tinta(Verde) == "verde"',
            '  verifique quarto(8) == Certo(2)',
            '  verifique quarto(6) == Erro("ímpar")',
            '  verifique taxa_conferida(100_00) == Certo(5_00)',
            '  verifique somar_todos([1, 2, 3]) == 6',
            '  verifique quantas_partes("a, b") == 2',
            '  verifique contar_grandes([50, 101, 200]) == 2',
            '  verifique contar_grandes([]) == 0',
            '  verifique ler_titulo(LeituraDeArquivos.falsa(',
            '    ["titulo.txt" => "  Aprumo  "])) == Certo("Aprumo")',
            '  verifique ler_obrigatório(LeituraDeArquivos.falsa(',
            '    ["a.txt" => "  "]), "a.txt") ==',
            '    Erro(ErroDeArquivo.NãoÉTexto("a.txt"))',
            '  verifique caminho_do_erro(',
            '    ErroDeArquivo.NãoEncontrado("x.txt")) == "x.txt"',
            '}',
            ]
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
    _tipos_arte = {"Cor", "Gradiente", "Parada", "Ponto", "Vetor",
                   "Transformação", "Imagem", "Ruído", "Mistura", "Luz",
                   "Material", "MontadorDeImagem", "Ponto3", "Vetor3",
                   "Textura", "Superfície", "Forma", "Luz3", "Câmera",
                   "Cena", "Vídeo", "Fonte", "MontadorDeVídeo"}
    out += ["", "## Tipos do núcleo"]
    _linhas_arte = []
    for celulas in _linhas_tabela(_secao(spec, "4. Sistema de tipos")):
        if celulas[0].split("<")[0] in TIPOS_NUCLEO:
            linha = f"- {celulas[0]} — {celulas[1]}; {celulas[2]}"
            if celulas[0].split("<")[0] in _tipos_arte:
                _linhas_arte.append(linha)
            else:
                out.append(linha)
    out += ["", "## Domínio arte/3D/vídeo — tipos (fora do núcleo)"]
    out += _linhas_arte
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
CONTEXTO_SELO = 'a94e35678bd26cb4'
CONTEXTO_EMBUTIDO = '# Aprumo v0.1 — contexto para IA\nLinguagem em português inteiro, feita para IA escrever sem\nadivinhar. Fluência embutida na ferramenta, gerada de\nESPECIFICACAO-v0.1.md e da correspondência; divergência com\na especificação é bug da ferramenta.\nSelo das fontes: a94e35678bd26cb4\n\n## Regras que não se adivinha\n- Capacidade é parâmetro: disco, rede, relógio, aleatório,\n  ambiente, diário e argumentos só existem se entrarem na\n  assinatura. Argumentos.lista() devolve Lista<Texto>;\n  restritos_ao_vocabulario(mapa) canonicaliza o digitado\n  (sem acento, abreviação, sinônimo do sentido ancorado)\n  ou recusa nomeando sugestão/ambiguidade.\n  Função sem capacidade é pura. Só o hospedeiro cria capacidade\n  real para principal; teste cria falsa (LeituraDeArquivos.falsa).\n- Erro esperado é valor: Resultado<T, E> (Certo/Erro) e\n  Opcional<T> (Algum/Nenhum), caso exaustivo, tente propaga.\n  Sem nulo, sem tipo qualquer, sem exceção de fluxo, sem\n  conversão implícita, sem sombreamento, nome não usado é erro.\n- Conta devolve número direto; resultado(conta) confere e\n  devolve Resultado. Decimal é 19_90 (sublinhado = vírgula),\n  milhar com ponto: 1.000_00. Magnitude é número com escala\n  em português: 64 milhões, 1_5 bilhões (concordância\n  conferida, APR006). Percentual é razão exata: 10% é\n  10/100; Decimal.analisar aceita 10%, R$ 1.500 e\n  64 milhões; para_percentual escreve escala quando\n  grande (64 milhões por cento). Dinheiro é Decimal.\n- Conta de verdade (fatia 15A): constante é função do tipo\n  Flutuante.pi()/tau()/e()/proporção_áurea()/infinito()/\n  não_número(), sem capacidade e sem aproximação digitada.\n  Método do valor: x.seno(), x.raiz_quadrada(), x.piso(),\n  x.limitar(mínimo, máximo); sem dono: Flutuante.interpolar\n  (a, b, parte) e Flutuante.passo_suave(borda0, borda1, x).\n  Domínio inválido de Flutuante devolve não-número direto\n  (raiz de negativo, log de negativo; log(0) é -infinito);\n  conversão para Inteiro/Decimal devolve Resultado.\n  Ângulo é radiano. Último bit pode mudar entre motores:\n  conformidade compara com tolerância.\n- A intérprete (fatia 17): negociar produto pronto\n  estrangeiro e trazer o sentido — exceção/estado vira\n  Resultado, nulo vira Nenhum (como_ponteiro), mutação\n  mora em célula/memória e a leitura devolve versão\n  nova, recurso só pela capacidade Estrangeiras\n  (restritas_a nomes exatos, compõe interseção).\n  Assinatura declarada em português como texto:\n  "inteiro32(ponteiro,texto)"; argumento que não\n  traduz não chama. fechar() vence o bilhete de função/\n  ponteiro/célula. chamar mora na intérprete legível em\n  Aprumo por cliente; assinatura/planta mentida pode\n  quebrar o processo e não vira Resultado — fronteira\n  insegura nomeada. Callback/variádica/struct por valor/\n  C++ mangled/Python embutido fora nomeados.\n- Página web (fatia web, 7.16): página é dado —\n  Página.de(título, descrição, [Elemento...]) com\n  Elemento.título(nível,texto)/parágrafo/ligação/\n  botão(texto,id)/botão_com_filhos(id,[ícone,nome])/\n  ligação_com_filhos(destino,[ícone,nome]) — botão/\n  ligação nativos focáveis por teclado, sem\n  interativo aninhado (emissor vira trecho);\n  imagem(alternativo,origem)/lista/\n  cartão/cabeçalho/navegação/conteúdo_principal/\n  seção(id,filhos)/rodapé/formulário(id,filhos)/\n  campo(id,rótulo,tipo)/área_de_texto/código(texto)/\n  vídeo(rótulo,origem); com_classe/\n  com_estilo devolvem Elemento novo. Estilo é\n  declaração tipada em português encadeada:\n  Estilo.vazio().tamanho_da_fonte("1.25rem")\n  .cor("var(--destaque)").largura_máxima("44rem")\n  .margem("0 automático").exibição("bloco");\n  valor enumerado também em português (bloco/\n  flexível/grade/centro/sólida/automático), o\n  emissor traduz. Mapa cru com chave da folha é\n  só emergência nomeada: Estilo.legado(mapa) e\n  com_declaracao_legada(propriedade,valor).\n  Descendente/estado/pseudo sem seletor cru:\n  estilo.dentro(filha,estilo)/pairando(estilo)/\n  com_foco(estilo)/antes(estilo)/depois(estilo)\n  (conteúdo(texto) no pseudo), Estilo.dentro_de\n  (pai,filha,estilo) e Página.com_estilo_dentro\n  _de(pai,filha,estilo); regra aninhada só em\n  com_estilo. Ícone é Elemento.ícone_vetorial\n  (rótulo,[caminhos]) traço 24x24, rótulo vazio\n  decorativo. Página.\n  com_estilo(classe,estilo)/com_tema(fundo,texto,\n  destaque)/com_interação(Interação...). Interação\n  fechada: mostrar_e_ocultar(botão,alvo)/\n  alternar_classe/contador/mostrar_mensagem/\n  filtrar_lista/alternar_tema — sem JS\n  livre nem HTML solto; com_classe repetido\n  deduplica no valor (ordem da primeira\n  declaração, elemento.classes()); conflito de\n  propriedade entre classes da mesma peça vira\n  aviso nomeado em pagina.avisos_de_classes() e\n  comentário no HTML, vencedora pela ordem da\n  folha. Texto escapado, destino\n  perigoso vira #. Saída: pagina.para_html() (HTML\n  semântico pt-BR + CSS responsivo + JS embutidos),\n  para_css()/para_javascript() separados; escrever\n  é EscritaDeArquivos. Banco fora nomeado.\n- Dado tipado e consulta (fatia dados, 7.17): quem\n  manda é o tipo declarado — valor.para_json/xml/yaml()\n  e Tipo.de_json/xml/yaml(texto) devolvem Resultado com\n  ErroDeDado nomeado e caminho ($.campo), nunca mapa\n  solto. Registro é objeto de campos, variante é\n  {construtor,valores}, Opcional é ausência, Resultado\n  é certo/erro; Decimal exato, Inteiro 64 bits sem perda\n  silenciosa, YAML subconjunto seguro (on não vira\n  lógico), XML sem DOCTYPE. Consulta estilo GraphQL:\n  registro.consultar_texto("{ nome endereço { cidade } }")\n  ou Consulta.campo/campo_com/quando + consultar;\n  seleção conferida contra o tipo, resposta JSON só com\n  o pedido, apelido/limite/$variável/... quando\n  Construtor entram; campo desconhecido é ErroDeConsulta.\n- ServiçoDeRede e API (fatia serviço, 7.18): rota/pedido/\n  resposta são dado — ServiçoDeRede.de([RotaDoServiço.obter("/itens", f),\n  RotaDoServiço.enviar("/consulta", g)]); servico.atender(pedido)\n  roteia puro e testável (404/405/500 JSON da casa),\n  parâmetro é segmento :nome, método é verbo português\n  (obter/enviar/substituir/apagar/corrigir). RespostaDoServiço.\n  json/texto/página/erro(estado, corpo). Abrir porta é\n  capacidade Servidor na assinatura de principal:\n  servidor.servir(porta, servico) ou servir_uma;\n  Servidor.falso() só em teste. Hospedeiro liga só em\n  127.0.0.1, sem TLS nesta fatia, corpo até 1 MiB.\n- Jogo jogável (fatias jogo 7.19 e labirinto 7.20):\n  Elemento.tela (canvas acessível com rótulo) +\n  Jogo.coleta(título, largura, altura, alvos,\n  segundos) ou Jogo.labirinto(título, largura,\n  altura, mapa: Lista<Texto>) — primeira pessoa\n  por raios, mapa como dado (# parede, J jogador,\n  I inimigo, C chave, P porta, S saída, M munição,\n  V vida), vida/munição/chave no placar, HUD de\n  objetivo (seta/distância/direção da chave,\n  porta e saída), marca de acerto, som gerado\n  curto, teclado, ponteiro e toque;\n  com_cores/com_velocidade e\n  Interação.jogo(jogo, tela, placar, mensagem).\n  JS é saída gerada, nunca escrita à mão; lógica\n  FPS no navegador é runtime gerado fechado, não\n  Aprumo executando — Aprumo no navegador\n  espera WASM. Realista (7.24):\n  Jogo.labirinto_realista(título, largura, altura,\n  mapa, técnicas) com as 24 técnicas nomeadas de\n  Jogo.técnicas_do_realismo() como dado (operação\n  booleana, chanfro, kit modular, triplanar,\n  deslocamento, ambientação, traçado de caminhos\n  aproximado, redução de ruído, poeira,\n  anisotropia, desgaste, mira holográfica, recuo\n  por mola, luz dinâmica, corpo rígido, fluidos\n  por partícula, calor, paralaxe, ricochete,\n  Voronoi, destruição procedural, exposição,\n  flare anamórfico, grão de filme); mapa ganha\n  B barril, X caixa, G vidro, D porta\n- Som procedural (projeto 4, 7.25):\n- Som procedural (projeto 4, 7.25):\n  Som.tom(frequência, duração, forma) com forma\n  senoidal/triangular/quadrada/serra; Som.nota(nome,\n  duração) em português (dó ré mi fá sol lá si,\n  sustenido/bemol, oitava, pausa) com harmônicos;\n  Som.melodia(notas, andamento), Som.ruído(duração,\n  semente) determinístico e Som.grãos(duração,\n  semente) — partículas sonoras pentatônicas.\n  Som é valor imutável mono 44100 Hz: misturar,\n  acrescentar, com_ganho, normalizar, com_envelope\n  (ataque, decaimento, sustentação, soltura),\n  com_filtro_passa_baixas/altas(corte), com_eco\n  (atraso, retorno), com_reverberação(mistura),\n  pico/energia/duração e para_wav() -> Octetos PCM\n  16 bits nosso, sem biblioteca externa; escrever é\n  EscritaDeArquivos, tocar é do hospedeiro. Erro é\n  Resultado<Som, ErroDeSom> nomeando. Domínio fora\n  do núcleo: aprumo contexto dominio:som\n- se é expressão e senão é obrigatório. Repetição é para\n  cada nome[, índice] em Lista/Intervalo/Grade (linha a\n  linha), com pare/continue só dentro do laço; Intervalo.de/\n  com_passo tem fim exclusivo e vazio sem erro; Grade<T> é\n  largura × altura em ordem de leitura. seja é constante,\n  variável só\n  local, coleção alterada devolve coleção nova.\n- distinto separa identidade de texto. Tipo no singular,\n  coleção no plural regular. Um nome por operação.\n- Linha é unidade de sentido: quebra por estrutura, não por\n  largura de tela. Nome pelo contexto: função declarada com\n  nome maiúsculo é função e só gera aviso APR901; convenção\n  avisa, contexto decide.\n- Comandos: aprumo verificar|formatar|testar|executar|contexto|api\n  [--json]. Diagnóstico tem código APR estável e correção.\n\n\n## Domínios (bibliotecas de domínio, fora do\nnúcleo; manifestos em dominios/arte/, dominios/pet/, dominios/banco/, dominios/agente/ e dominios/som/)\n- Potência e realismo (fatia 16): Mistura é modo fechado\n  por construtor (Mistura.tela()), nunca texto; Luz.\n  direcional(direção p/ a luz, cor, intensidade) e\n  Material.de(base, rugosidade, metalicidade, relevo,\n  iridescência); Cor.sombrear(normal, vista, luz,\n  material) tem difusa/especular/Fresnel/iridescência.\n  Desenho em lote é MontadorDeImagem: img.montador(),\n  desenhar pinta no lugar e devolve Unidade (comando,\n  sem atribuição), congelar() entrega Imagem. Camada:\n  Imagem.misturar(camada, modo, opacidade), desfocar,\n  brilho, mapear_tom, vinheta, reduzir (supersampling),\n  textura_ruído, iluminar_relevo, névoa.\n- O construtor nosso (fatia 18): cena é dado —\n  Forma.esfera/elipsoide/caixa/plano/cilindro/\n  triângulo com Superfície.de(material, textura);\n  Textura é procedural (lisa/xadrez/listras/ruído/\n  pontos) e albedo é textura × cor_base (textura\n  como declarada pede cor_base branca). Luz3.\n  pontual/direcional/ambiente, Câmera.de(posição,\n  olhar_para, cima, campo_visão) e Cena.de(fundo)\n  .com_forma/.com_luz (cena nova, antiga válida).\n  renderizar(câmera, largura, altura, amostras)\n  traça raio primário, sombra projetada por raio e\n  rebote de reflexo até dois saltos; amostras é\n  grade determinística 1–4, mesmo pixel nos dois\n  motores/perfis. Forma inválida nunca é acertada.\n  CSG/textura externa/path tracing completo/\n  cáustica/volume/animação/BVH fora nomeados.\n- Camadas das imagens (fatia 19, dados das\n  imagens de Caio, cobertura simples de todas):\n  Forma.malha(vértices, triângulos por índice de\n  três em três anti-horário de fora, superfície)\n  com normal suave por vértice calculada da\n  malha; índice inválido/degenerado é ignorado.\n  Forma.grupo([formas]) é objeto reutilizável\n  definido uma vez; forma.transformada(posição,\n  rotação radianos x→y→z, escala por eixo) é\n  instância consistente dele; escala zero ou\n  não-finita nunca acerta. Material.físico(cor,\n  rugosidade, metalicidade, relevo, iridescência,\n  transmissão, subsuperfície, anisotropia) e\n  receitas Material.vidro/pele/cabelo/tecido/\n  metal_gasto(cor): vidro atravessa por Snell,\n  pele espalha e vaza, cabelo estica o brilho.\n  Luz3.área(posição, cor, intensidade, raio) é\n  janela com sombra suave por fração visível.\n  Câmera.fotográfica(posição, olhar, cima, campo,\n  abertura, foco) borra fora do plano de foco\n  (amostras > 1). Imagem.sobrepor(camada, x, y,\n  opacidade) e Imagem.texto(texto, x, y, tamanho,\n  cor) com fonte 5x7 embutida compõem o quadro.\n  Subdivisão/UV/luz global completa/interface em\n  perspectiva fora nomeados.\n- Vídeo nosso (fatia 20): quadro é função do tempo\n  escrita pelo programa, parte.suavizar() suaviza\n  entrada/saída; Vídeo.de(quadros, quadros_por_\n  segundo 1-60) guarda quadros+ritmo como valor,\n  quantidade_quadros/largura/altura/duração/\n  quadro(i); video.para_gif() codifica GIF89a na\n  casa (pontilhamento, LZW próprio, diferença\n  entre quadros com transparente e recorte na\n  caixa do que mudou, mesmo byte nos motores).\n  Vídeo rápido (7.13): Vídeo.montador(fundo, ritmo)\n  congela fundo, acrescentar(camada)/\n  acrescentar_quadro guardam só a diferença,\n  congelar() entrega; Vídeo guarda partes, não\n  quadros inteiros acumulando. Vídeo.renderizar(\n  quantidade, ritmo, função(quadro) -> Imagem)\n  paraleliza nos núcleos, resultado idêntico.\n  MP4/som/borrão de movimento/GPU fora nomeados.\n- Tipografia e movimento (fatia 21): título e\n  interface usam img.texto_vetorial(texto, x, y,\n  tamanho, peso, espaçamento, cor) — fonte de\n  traços da casa com acento pt-BR desenhado, y é\n  o topo da caixa alta, tamanho é a altura dela,\n  peso 0,13 normal/0,20 pesado; medir antes com\n  Imagem.largura_texto_vetorial(texto, tamanho,\n  espaçamento). texto 5x7 é só ficha miúda.\n  Curvas: parte.suavizar_entrada()/suavizar_\n  saída()/suavizar_entrada_saída() cúbicas presas\n  em 0-1. Fundo e cartão: gradiente_vertical/\n  gradiente_retângulo, retângulo_arredondado e\n  cartão(x, y, largura, altura, raio, cor,\n  sombra) com sombra suave; montador tem os\n  mesmos comandos devolvendo Unidade. Cena troca\n  com img.transicionar(outra, parte). GIF agora\n  tem paleta adaptativa de 255 cores por corte\n  mediano determinístico + índice 255 transparente\n  da diferença entre quadros, sem cubo 3-3-2.\n- Fonte verdadeira (fatia 22, 7.15): arquivo TTF\n  entra como dado — octetos lidos pela capacidade\n  LeituraDeArquivos, fonte = Fonte.de(octetos)\n  com erro nomeado ErroDeFonte; peso é o arquivo\n  (400/700/900 são três valores). Desenhar:\n  img.texto_fonte(fonte, texto, x, y, tamanho,\n  cor) com (x, y) na linha de base e tamanho o\n  corpo (em) em pontos; medir antes com\n  fonte.largura(texto, tamanho) e métricas\n  fonte.ascendente/descendente/altura_linha(\n  tamanho). Contorno quadrático preenchido\n  nonzero, superamostragem 4x4, mesmo pixel nos\n  motores/perfis; montador tem texto_fonte igual\n  devolvendo Unidade. CFF/OTTO, ttcf, cmap sem\n  formato 4, kerning, hinting e shaping fora\n  nomeados; sem glifo usa o .notdef da fonte.\n- Pet de tela (fatia corvo pet, 7.21):\n  Pet.corvo(nome, tamanho) com_temperamento/\n  com_neurônios/com_semente/com_frases; cérebro() é\n  Cérebro pulsado puro (estimular(canal, força),\n  aprender(recompensa), emoção(), energia()); corpo()\n  é Corpo físico puro (passo(dt, gravidade, chão,\n  plataformas: Lista<Plataforma>), pouso em topo de\n  janela só com geometria, nunca título/conteúdo);\n  para_c() gera programa de tela C próprio (janela\n  transparente sempre no topo no formato da carinha:\n  telinha com dois olhos expressivos, sem corpo;\n  física, memória local, bandeja/menu, pânico\n  Ctrl+Alt+Shift+B); para_android() gera o\n  aplicativo Android completo (Kotlin como saída,\n  sobreposição explicada em português antes de\n  pedir, carinho por vaivém do dedo, arrastar/\n  arremessar, travessura, sono/protesto, memória\n  só no aparelho, sem rede, pânico recolher na\n  notificação). Inspirado no\n  mecanismo do Pestinha, código e frases nossos\n- Banco versionado (projeto 2, 7.22):\n  BancoVersionado.novo() é valor imutável; gravar(pai,\n  chave, valor, mensagem) e apagar(pai, chave, mensagem)\n  devolvem Resultado<BancoVersionado, ErroDeBanco> com\n  versão nova guardando só a diferença — ramo a partir de\n  qualquer pai, sem copiar a história. obter(versão,\n  chave), instantâneo(versão), histórico(versão), pai,\n  mensagem, versões, última: ler versão antiga é viagem\n  no tempo. Serviço com estado é ServiçoDeRede.com_banco\n  (banco, tratador) com tratador puro (banco, pedido) ->\n  RespostaDoBanco.de(banco_novo, resposta); o hospedeiro\n  só troca a referência depois do pedido. Domínio fora\n  do núcleo: aprumo contexto dominio:banco\n- Sandbox de agente MCP (projeto 3, 7.23):\n  CaixaDeAreia.padrão() é política como dado — só\n  Diário e Argumentos; permitir(nome) devolve\n  Resultado<CaixaDeAreia, ErroDeAgente> e recusa\n  Estrangeiras/Servidor sempre. aprumo mcp serve\n  ferramentas executar_aprumo/verificar_aprumo/\n  contexto_aprumo por stdio; hospedeiro concede com\n  --permitir Nome[:restrição], manifesto da\n  assinatura fora da concessão recusa APR701 antes\n  de executar, importe recusa APR703, tempo esgotado\n  APR702, código grande APR704, Erro de principal\n  APR705, trabalhador caído APR706. Sem Rede nem\n  EscritaDeArquivos concedidas, o\n  script fisicamente não as recebe. Domínio fora do\n  núcleo: aprumo contexto dominio:agente\n\n## Exemplos canônicos mínimos (um por construção;\ncopie a forma, não o domínio; código válido e testado)\nNão existe: se sem senão, tipo X registro sem =, último\nvalor solto como retorno, método inventado (dividir/tamanho),\nse como comando no laço, ErroDeArquivo("…") como construtor.\nMétodo só o que a biblioteca assina; na dúvida, caso/se.\n// função: retorne é obrigatório; última expressão sozinha não devolve\nfunção dobro(n: Inteiro) -> Inteiro {\n  retorne n * 2\n}\n\n// se é expressão, senão sempre; ramo é valor, não comando solto\nfunção sinal(n: Inteiro) -> Texto {\n  retorne se n >= 0 {\n    "não negativo"\n  } senão {\n    "negativo"\n  }\n}\n\n// registro: tipo Nome = registro { ... }; construir Nome { campo: valor }\ntipo Livro = registro { título: Texto, páginas: Inteiro }\n\nfunção longo(livro: Livro) -> Lógico {\n  retorne livro.páginas > 300\n}\n\n// variante + caso exaustivo: braço é Padrão => valor (sem verifique dentro)\ntipo Tinta = variantes { Vermelha, Verde, Azul }\n\nfunção nome_da_tinta(tinta: Tinta) -> Texto {\n  retorne caso tinta {\n    Vermelha => "vermelha"\n    Verde => "verde"\n    Azul => "azul"\n  }\n}\n\n// Resultado: Certo/Erro são valores; caso abre, tente propaga\nfunção metade(n: Inteiro) -> Resultado<Inteiro, Texto> {\n  retorne se n % 2 == 0 {\n    Certo(n / 2)\n  } senão {\n    Erro("ímpar")\n  }\n}\n\nfunção quarto(n: Inteiro) -> Resultado<Inteiro, Texto> {\n  seja meia = tente metade(n)\n  retorne metade(meia)\n}\n\n// conta conferida: resultado(conta) devolve Resultado\nfunção taxa_conferida(base: Decimal) -> Resultado<Decimal, ErroDeConta> {\n  retorne resultado(base * 5%)\n}\n\n// lista: variável local muda, para cada percorre, seja é constante\nfunção somar_todos(valores: Lista<Inteiro>) -> Inteiro {\n  variável total = 0\n  para cada valor em valores {\n    total = total + valor\n  }\n  retorne total\n}\n\n// laço com condição: se segue expressão, nunca comando solto;\n// atribua o valor dos dois ramos (senão devolve o acumulado)\nfunção contar_grandes(pesos: Lista<Inteiro>) -> Inteiro {\n  variável total = 0\n  para cada peso em pesos {\n    total = se peso > 100 {\n      total + 1\n    } senão {\n      total\n    }\n  }\n  retorne total\n}\n\n// texto: separar devolve Lista<Texto>, quantidade conta, aparar apara pontas\nfunção quantas_partes(texto: Texto) -> Inteiro {\n  retorne se texto.aparar().está_vazio() {\n    0\n  } senão {\n    texto.aparar().separar(",").quantidade()\n  }\n}\n\n// capacidade é parâmetro; em teste, falsa com mapa literal ["nome" => valor]\nfunção ler_titulo(arquivos: LeituraDeArquivos)\n    -> Resultado<Texto, ErroDeArquivo> {\n  seja conteúdo = tente arquivos.ler_texto("titulo.txt")\n  retorne Certo(conteúdo.aparar())\n}\n\n// erro nomeado é variante qualificada do tipo, nunca o tipo\n// como construtor: nada de ErroDeArquivo("...") nem Erro("...")\n// onde o tipo do erro é ErroDeArquivo. Variantes dele, todas\n// carregando o caminho (Texto): NãoEncontrado, SemPermissão,\n// ForaDoAlcance, NãoÉTexto, FalhaDoSistema. ErroDeConta:\n// Estouro, DivisãoPorZero, NãoÉInteiro, IntervaloVazio,\n// NãoÉDecimal — sem valor carregado. Construir e abrir:\nfunção ler_obrigatório(arquivos: LeituraDeArquivos, caminho: Texto)\n    -> Resultado<Texto, ErroDeArquivo> {\n  seja conteúdo = tente arquivos.ler_texto(caminho)\n  retorne se conteúdo.aparar().está_vazio() {\n    Erro(ErroDeArquivo.NãoÉTexto(caminho))\n  } senão {\n    Certo(conteúdo.aparar())\n  }\n}\n\nfunção caminho_do_erro(erro: ErroDeArquivo) -> Texto {\n  retorne caso erro {\n    ErroDeArquivo.NãoEncontrado(caminho) => caminho\n    ErroDeArquivo.SemPermissão(caminho) => caminho\n    ErroDeArquivo.ForaDoAlcance(caminho) => caminho\n    ErroDeArquivo.NãoÉTexto(caminho) => caminho\n    ErroDeArquivo.FalhaDoSistema(caminho) => caminho\n  }\n}\n\nteste "exemplos canônicos" {\n  verifique dobro(3) == 6\n  verifique sinal(-1) == "negativo"\n  seja livro = Livro { título: "Dom Casmurro", páginas: 256 }\n  verifique longo(livro) == falso\n  verifique nome_da_tinta(Verde) == "verde"\n  verifique quarto(8) == Certo(2)\n  verifique quarto(6) == Erro("ímpar")\n  verifique taxa_conferida(100_00) == Certo(5_00)\n  verifique somar_todos([1, 2, 3]) == 6\n  verifique quantas_partes("a, b") == 2\n  verifique contar_grandes([50, 101, 200]) == 2\n  verifique contar_grandes([]) == 0\n  verifique ler_titulo(LeituraDeArquivos.falsa(\n    ["titulo.txt" => "  Aprumo  "])) == Certo("Aprumo")\n  verifique ler_obrigatório(LeituraDeArquivos.falsa(\n    ["a.txt" => "  "]), "a.txt") ==\n    Erro(ErroDeArquivo.NãoÉTexto("a.txt"))\n  verifique caminho_do_erro(\n    ErroDeArquivo.NãoEncontrado("x.txt")) == "x.txt"\n}\n## Gramática (EBNF)\narquivo        = [ modulo ] { item } ;\nmodulo         = "módulo" nome ;\nitem           = importe | declaracao_tipo | constante | funcao | teste ;\nconstante      = [ "público" ] "seja" NOME [ ":" tipo_ref ] "=" expressao ;\nimporte        = "importe" texto_literal "{" nome_importado\n                 { "," nome_importado } "}" ;\nnome_importado = nome | Nome ;\n\ndeclaracao_tipo = [ "público" ] "tipo" Nome "=" corpo_tipo ;\ncorpo_tipo     = "registro" "{" campo { "," campo } [ "," ] "}"\n               | "variantes" "{" variante { "," variante } [ "," ] "}"\n               | "distinto" tipo_ref ;\ncampo          = nome ":" tipo_ref ;\nvariante       = Nome [ "(" tipo_ref { "," tipo_ref } ")" ] ;\n\nfuncao         = [ "público" ] "função" nome_funcao "(" [ parametros ] ")"\n                 "->" tipo_ref bloco ;\nparametros     = parametro { "," parametro } ;\nparametro      = nome ":" tipo_ref ;\n\nteste          = "teste" texto_literal bloco ;\n\nbloco          = "{" { comando } [ expressao ] "}" ;\ncomando        = "seja" nome [ ":" tipo_ref ] "=" expressao\n               | "variável" nome [ ":" tipo_ref ] "=" expressao\n               | nome "=" expressao\n               | "retorne" expressao\n               | "verifique" expressao\n               | "para" "cada" nome [ "," nome ] "em" expressao bloco\n               | "pare"\n               | "continue"\n               | expressao ;\n\nexpressao      = expressao_ou ;\nexpressao_ou   = expressao_e { "ou" expressao_e } ;\nexpressao_e    = comparacao { "e" comparacao } ;\ncomparacao     = soma [ op_comparacao soma ] ;\nsoma           = produto { ( "+" | "-" ) produto } ;\nproduto        = unario { ( "*" | "/" | "%" ) unario } ;\nunario         = [ "não" | "-" ] posfixo ;\nposfixo        = primario { "." nome [ "(" [ argumentos ] ")" ]\n                          | "com" "{" nome ":" expressao\n                              { "," nome ":" expressao } "}" } ;\nprimario       = literal\n               | nome_funcao [ "(" [ argumentos ] ")" ]\n               | Nome "{" nome ":" expressao { "," nome ":" expressao } "}"\n               | "se" expressao bloco "senão" bloco\n               | "caso" expressao "{" braco { braco } "}"\n               | "tente" expressao\n               | "resultado" "(" expressao ")"\n               | "função" "(" [ parametros ] ")" "->" tipo_ref bloco\n               | "[" [ expressao { "," expressao } ] "]"\n               | "[" expressao "=>" expressao\n                     { "," expressao "=>" expressao } "]"\n               | "(" expressao ")" ;\nbraco          = padrao "=>" ( expressao | bloco ) ;\npadrao         = literal\n               | Nome [ "(" [ padrao { "," padrao } ] ")" ]\n               | nome\n               | "_" ;\nargumentos     = expressao { "," expressao } ;\n\ntipo_ref       = Nome [ "<" tipo_ref { "," tipo_ref } ">" ]\n               | "(" [ tipo_ref { "," tipo_ref } ] ")" "->" tipo_ref ;\nnome           = identificador minusculo ;\nNome           = identificador Maiusculo ;\nnome_funcao    = nome | Nome ;\nliteral        = texto_literal | numero [ escala ] [ "%" ]\n               | "verdadeiro"\n               | "falso" | "unidade" ;\nnumero         = inteiro_literal | decimal_literal\n               | flutuante_literal ;\nescala         = "mil" | "milhão" | "milhões" | "bilhão"\n               | "bilhões" | "trilhão" | "trilhões" ;\n\n## Palavras-chave (forma canônica; entrada sem acento é\naceita e o formatador corrige)\n- módulo (entrada: modulo) — declara o módulo do arquivo\n- importe — importa nomes de outro módulo\n- tipo — declara registro, variantes ou distinto\n- registro — tipo com campos nomeados\n- variantes — tipo com alternativas fechadas\n- distinto — tipo novo sobre um tipo existente\n- função (entrada: funcao) — declara função ou função anônima\n- público (entrada: publico) — torna item visível fora do módulo\n- seja — constante local\n- variável (entrada: variavel) — variável local mutável\n- retorne — devolve valor da função\n- se — expressão condicional\n- senão (entrada: senao) — ramo obrigatório do `se\n- caso — escolha exaustiva por padrão\n- tente — propaga `Erro`/`Nenhum` para quem chamou\n- teste — bloco de teste\n- verifique — afirmação, só dentro de `teste\n- verdadeiro — literal `Lógico\n- falso — literal `Lógico\n- e — conjunção lógica, com curto-circuito\n- ou — disjunção lógica, com curto-circuito\n- não (entrada: nao) — negação lógica\n- com — cópia de registro com campo trocado\n- resultado — conta conferida: devolve `Resultado` (seção 6.3)\n- para — repetição `para cada` (fatia 15B)\n- cada — repetição `para cada` (fatia 15B)\n- em — coleção do `para cada` (fatia 15B)\n- pare — sai do `para cada` mais interno (fatia 15B)\n- continue — pula para a próxima volta do `para cada` (fatia 15B)\n- reservadas para o futuro, proibidas como nome: escopo, dispare, aguarde\n\n## Literais\n- "Olá, Caio" : Texto — aspas duplas; escapes `\\"`, `\\\\`, `\\n`, `\\t`, `\\r`, `\\u{...}\n- 42`, `-7`, `1.000.000 : Inteiro — decimal; ponto separa milhar em grupos de três, como em português; sinal faz parte do literal\n- 19_90`, `1.000_00`, `-0_5 : Decimal — _` ocupa o lugar da vírgula decimal; ponto separa milhar (ver abaixo)\n- 10%`, `19_90%`, `64 milhões% : Decimal — percentual exato: dividido por 100 (ver abaixo)\n- 1.5e3`, `2.0` com sufixo : Flutuante — exige expoente ou sufixo `f`: `2.0f\n- verdadeiro`, `falso : Lógico — palavras-chave\n- unidade : Unidade — constante do núcleo, único valor do tipo\n- [1, 2, 3] : Lista<Inteiro> — lista literal; `[]` exige tipo pelo contexto\n- ["nome" => "Caio"] : Mapa<Texto, Texto> — mapa literal, ao menos um par\n\n## Tipos do núcleo\n- Lógico — verdadeiro`, `falso; sem verdade implícita de outro tipo\n- Inteiro — inteiro de 64 bits com sinal; estouro nunca volta silencioso (seção 6.3)\n- Decimal — decimal exato, até 38 dígitos; dinheiro é `Decimal`, nunca `Flutuante\n- Flutuante — ponto flutuante binário de 64 bits; medida aproximada; não usar para dinheiro\n- Texto — sequência imutável de pontos de código Unicode; sempre UTF-8 válido por construção\n- Octetos — sequência imutável de octetos; dado binário sem interpretação\n- Data — instante em UTC, precisão de segundo; texto é ISO 8601 com `Z\n- Duração — intervalo de tempo em segundos inteiros; pode ser negativa\n- Unidade — só `unidade; ausência de valor útil, explícita\n- Lista<T> — sequência imutável ordenada; alterar devolve lista nova\n- Mapa<C, V> — associação imutável chave → valor; chave: `Texto`, `Inteiro` ou distinto deles\n- Conjunto<T> — coleção imutável sem repetição; elemento com igualdade definida\n- Opcional<T> — Algum(valor)` ou `Nenhum; ausência explícita; não há nulo\n- Resultado<T, E> — Certo(valor)` ou `Erro(erro); falha esperada como valor\n- Intervalo — faixa de `Inteiro` com início, fim exclusivo e passo; vazio sem erro quando o passo não anda para o fim (fatia 15B)\n- Grade<T> — grade imutável largura × altura, ordem de leitura; alterar devolve grade nova (fatia 15B)\n- Página — página web como dado: título, descrição, corpo, estilos, interações, tema; para_html()` gera HTML/CSS/JS (fatia web, 7.16)\n- Elemento — elemento semântico fechado por construtor; cabeçalho/navegação/principal/seção/formulário (fatia web)\n- Estilo — declarações de estilo tipadas em português como dado seguro; Estilo.vazio().tamanho_da_fonte("1.25rem").cor(...)`; mapa cru só `Estilo.legado(mapa)` (fatia web)\n- Interação — comportamento fechado por construtor, sem JS livre; alternar/contador/mensagem/filtro/tema (fatia web)\n- Consulta — seleção de consulta tipada como dado fechado; campo/campo_com/quando; consultar confere contra o tipo (fatia dados, 7.17)\n- PedidoDoServiço — pedido de serviço como dado: método, caminho, corpo, consulta, cabeçalho, parâmetro; tratador recebe, teste constrói à mão (fatia serviço, 7.18)\n- RespostaDoServiço — resposta como dado: estado, corpo, tipo de conteúdo; construtores json/texto/página/erro (fatia serviço)\n- RotaDoServiço — método + modelo de caminho + tratador; segmento `:nome` captura parâmetro (fatia serviço)\n- ServiçoDeRede — lista de rotas roteável sem soquete; atender(pedido)` puro (fatia serviço)\n- Jogo — jogo como dado: coleta (título, tamanho, alvos, segundos) ou labirinto em primeira pessoa (título, tamanho, mapa); Interação.jogo` gera o comportamento na tela (fatias jogo 7.19 e labirinto 7.20)\n\n## Domínio arte/3D/vídeo — tipos (fora do núcleo)\n- Cor — cor RGBA, canal `Inteiro` 0–255; alfa reto, não pré-multiplicado (fatia 15C)\n- Parada — posição `Flutuante` + `Cor; parada de gradiente (fatia 15C)\n- Gradiente — paradas ordenadas, linear ou radial; cor_em(parte)` (fatia 15C)\n- Ponto — x`, `y` em `Flutuante; posição; `y` cresce para baixo na tela (fatia 15C)\n- Vetor — x`, `y` em `Flutuante; deslocamento, distinto de `Ponto` (fatia 15C)\n- Transformação — transformação afim 2D; compor, aplicar, inverter (fatia 15C)\n- Imagem — grade de `Cor` desenhável; desenho devolve imagem nova; `para_png()` (fatia 15C)\n- Ruído — ruído de valor 2D com semente; determinístico entre motores (fatia 15C)\n- Mistura — modo de mistura fechado por construtor; normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença (fatia 16)\n- Luz — luz direcional: direção, cor, intensidade; direção aponta da superfície para a luz (fatia 16)\n- Material — cor base, rugosidade, metalicidade, relevo, iridescência; parâmetros em [0,1] presos (fatia 16)\n- MontadorDeImagem — montador mutável local de desenho em lote; pinta no lugar; `congelar()` entrega `Imagem` (fatia 16)\n- Ponto3 — x`, `y`, `z` em `Flutuante; posição no espaço, mão direita, `y` para cima (fatia 18)\n- Vetor3 — x`, `y`, `z` em `Flutuante; deslocamento no espaço, distinto de `Ponto3` (fatia 18)\n- Textura — textura procedural fechada por construtor; lisa/xadrez/listras/ruído/pontos (fatia 18)\n- Superfície — material + textura; albedo é textura × `cor_base` (fatia 18)\n- Forma — sólido fechado por construtor; esfera/elipsoide/caixa/plano/cilindro/triângulo (fatia 18)\n- Luz3 — luz no espaço; pontual/direcional/ambiente (fatia 18)\n- Câmera — posição, olhar, cima, campo de visão; campo vertical em radianos (fatia 18)\n- Cena — cena imutável: fundo, formas, luzes; renderizar` traça raios e devolve `Imagem` (fatia 18)\n- Vídeo — quadros + ritmo como dado; para_gif()` codifica na casa (fatia 20)\n- Fonte — fonte tipográfica TTF validada, octetos como dado; Fonte.de(octetos)`, seção 7.15 (fatia 22)\n- Capacidades: Aleatório, Ambiente, Argumentos, Diário, EscritaDeArquivos, Estrangeiras, LeituraDeArquivos, Rede, Relógio, Servidor\n\n## Assinaturas da biblioteca núcleo\nfunção Texto.quantidade() -> Inteiro\nfunção Texto.está_vazio() -> Lógico\nfunção Texto.aparar() -> Texto\nfunção Texto.separar(separador: Texto) -> Lista<Texto>\nfunção Texto.conter(trecho: Texto) -> Lógico\nfunção Texto.para_octetos() -> Octetos\nfunção Octetos.quantidade() -> Inteiro\nfunção Octetos.para_texto() -> Resultado<Texto, ErroDeTexto>\nfunção Octetos.de(números: Lista<Inteiro>) -> Resultado<Octetos, ErroDeTexto>\nfunção Texto.selo() -> Inteiro\nfunção Octetos.está_vazio() -> Lógico\nfunção Octetos.obter(índice: Inteiro) -> Opcional<Inteiro>\nfunção Octetos.fatiar(início: Inteiro, fim: Inteiro) -> Octetos\nfunção Octetos.concatenar(outro: Octetos) -> Octetos\nfunção Octetos.acrescentar(octeto: Inteiro) -> Resultado<Octetos, ErroDeTexto>\nfunção Octetos.repetir(quantidade: Inteiro) -> Octetos\nfunção Octetos.para_lista() -> Lista<Inteiro>\nfunção Octetos.para_hexadecimal() -> Texto\nfunção Octetos.de_hexadecimal(texto: Texto) -> Resultado<Octetos, ErroDeAnálise>\nfunção Octetos.de_inteiro16(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.de_inteiro32(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.de_inteiro64(número: Inteiro, maior_primeiro: Lógico) -> Octetos\nfunção Octetos.para_inteiro16(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.para_inteiro32(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.para_inteiro64(maior_primeiro: Lógico) -> Opcional<Inteiro>\nfunção Octetos.crc32() -> Inteiro\nfunção Octetos.adler32() -> Inteiro\nfunção Octetos.comprimir() -> Octetos\nfunção Octetos.descomprimir() -> Resultado<Octetos, ErroDeCompressão>\nfunção Octetos.selo() -> Inteiro\ntipo ErroDeTexto = variantes { NãoÉUtf8, ForaDoIntervalo(Inteiro) }\ntipo ErroDeCompressão = variantes { DadosInválidos }\nfunção Lista<T>.quantidade() -> Inteiro\nfunção Lista<T>.está_vazio() -> Lógico\nfunção Lista<T>.primeiro() -> Opcional<T>\nfunção Lista<T>.último() -> Opcional<T>\nfunção Lista<T>.obter(índice: Inteiro) -> Opcional<T>\nfunção Lista<T>.conter(valor: T) -> Lógico\nfunção Lista<T>.acrescentar(valor: T) -> Lista<T>\nfunção Lista<T>.remover(valor: T) -> Lista<T>\nfunção Lista<T>.transformar<U>(f: (T) -> U) -> Lista<U>\nfunção Lista<T>.filtrar(f: (T) -> Lógico) -> Lista<T>\nfunção Lista<T>.buscar(f: (T) -> Lógico) -> Opcional<T>\nfunção Lista<T>.reduzir<U>(inicial: U, f: (U, T) -> U) -> U\nfunção Lista<T>.ordenar() -> Lista<T>\nfunção Lista<Texto>.juntar(separador: Texto) -> Texto\nfunção Lista<T>.vazia() -> Lista<T>\nfunção Lista.gerar<T>(quantidade: Inteiro, f: (Inteiro) -> T) -> Lista<T>\nfunção Lista.repetir<T>(valor: T, quantidade: Inteiro) -> Lista<T>\nfunção Lista<T>.fatiar(início: Inteiro, fim: Inteiro) -> Lista<T>\nfunção Lista<T>.inverter() -> Lista<T>\nfunção Lista<T>.concatenar(outra: Lista<T>) -> Lista<T>\nfunção Lista<T>.definir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>\nfunção Lista<T>.inserir(índice: Inteiro, valor: T) -> Opcional<Lista<T>>\nfunção Lista<T>.remover_em(índice: Inteiro) -> Opcional<Lista<T>>\n\nfunção Intervalo.de(início: Inteiro, fim: Inteiro) -> Intervalo\nfunção Intervalo.com_passo(início: Inteiro, fim: Inteiro, passo: Inteiro) -> Intervalo\nfunção Intervalo.início() -> Inteiro\nfunção Intervalo.fim() -> Inteiro\nfunção Intervalo.passo() -> Inteiro\nfunção Intervalo.quantidade() -> Inteiro\nfunção Intervalo.está_vazio() -> Lógico\nfunção Intervalo.conter(valor: Inteiro) -> Lógico\nfunção Intervalo.primeiro() -> Opcional<Inteiro>\nfunção Intervalo.último() -> Opcional<Inteiro>\nfunção Intervalo.para_lista() -> Lista<Inteiro>\nfunção Intervalo.transformar<U>(f: (Inteiro) -> U) -> Lista<U>\nfunção Intervalo.filtrar(f: (Inteiro) -> Lógico) -> Lista<Inteiro>\nfunção Intervalo.reduzir<U>(inicial: U, f: (U, Inteiro) -> U) -> U\n\nfunção Grade.criar<T>(largura: Inteiro, altura: Inteiro, valor: T) -> Grade<T>\nfunção Grade.gerar<T>(largura: Inteiro, altura: Inteiro, f: (Inteiro, Inteiro) -> T) -> Grade<T>\nfunção Grade<T>.largura() -> Inteiro\nfunção Grade<T>.altura() -> Inteiro\nfunção Grade<T>.quantidade() -> Inteiro\nfunção Grade<T>.está_vazio() -> Lógico\nfunção Grade<T>.obter(x: Inteiro, y: Inteiro) -> Opcional<T>\nfunção Grade<T>.definir(x: Inteiro, y: Inteiro, valor: T) -> Opcional<Grade<T>>\nfunção Grade<T>.transformar<U>(f: (T) -> U) -> Grade<U>\nfunção Grade<T>.vizinhos(x: Inteiro, y: Inteiro) -> Lista<T>\nfunção Grade<T>.para_lista() -> Lista<T>\n\nfunção Mapa<C, V>.quantidade() -> Inteiro\nfunção Mapa<C, V>.está_vazio() -> Lógico\nfunção Mapa<C, V>.obter(chave: C) -> Opcional<V>\nfunção Mapa<C, V>.conter(chave: C) -> Lógico\nfunção Mapa<C, V>.definir(chave: C, valor: V) -> Mapa<C, V>\nfunção Mapa<C, V>.remover(chave: C) -> Mapa<C, V>\nfunção Mapa<C, V>.chaves() -> Lista<C>\nfunção Mapa<C, V>.valores() -> Lista<V>\nfunção Mapa<C, V>.vazio() -> Mapa<C, V>\n\nfunção Conjunto<T>.quantidade() -> Inteiro\nfunção Conjunto<T>.está_vazio() -> Lógico\nfunção Conjunto<T>.conter(valor: T) -> Lógico\nfunção Conjunto<T>.acrescentar(valor: T) -> Conjunto<T>\nfunção Conjunto<T>.remover(valor: T) -> Conjunto<T>\nfunção Conjunto<T>.para_lista() -> Lista<T>\nfunção Conjunto.de<T>(valores: Lista<T>) -> Conjunto<T>\nfunção Conjunto<T>.vazio() -> Conjunto<T>\nfunção Inteiro.para_texto() -> Texto\nfunção Decimal.para_texto() -> Texto\nfunção Decimal.para_percentual() -> Texto\nfunção Flutuante.para_texto() -> Texto\nfunção Lógico.para_texto() -> Texto\nfunção Data.para_texto() -> Texto\nfunção Inteiro.para_decimal() -> Decimal\nfunção Inteiro.para_flutuante() -> Flutuante\nfunção Decimal.para_flutuante() -> Flutuante\nfunção Decimal.para_inteiro() -> Resultado<Inteiro, ErroDeConta>\nfunção Flutuante.para_inteiro() -> Resultado<Inteiro, ErroDeConta>\nfunção Flutuante.para_decimal() -> Resultado<Decimal, ErroDeConta>\nfunção Inteiro.analisar(texto: Texto) -> Resultado<Inteiro, ErroDeAnálise>\nfunção Decimal.analisar(texto: Texto) -> Resultado<Decimal, ErroDeAnálise>\nfunção Flutuante.analisar(texto: Texto) -> Resultado<Flutuante, ErroDeAnálise>\nfunção Flutuante.pi() -> Flutuante\nfunção Flutuante.tau() -> Flutuante\nfunção Flutuante.e() -> Flutuante\nfunção Flutuante.proporção_áurea() -> Flutuante\nfunção Flutuante.infinito() -> Flutuante\nfunção Flutuante.não_número() -> Flutuante\nfunção Flutuante.interpolar(a: Flutuante, b: Flutuante, parte: Flutuante) -> Flutuante\nfunção Flutuante.passo_suave(borda0: Flutuante, borda1: Flutuante, x: Flutuante) -> Flutuante\nfunção Flutuante.seno() -> Flutuante\nfunção Flutuante.cosseno() -> Flutuante\nfunção Flutuante.tangente() -> Flutuante\nfunção Flutuante.arco_seno() -> Flutuante\nfunção Flutuante.arco_cosseno() -> Flutuante\nfunção Flutuante.arco_tangente() -> Flutuante\nfunção Flutuante.arco_tangente2(x: Flutuante) -> Flutuante\nfunção Flutuante.exponencial() -> Flutuante\nfunção Flutuante.logaritmo() -> Flutuante\nfunção Flutuante.logaritmo10() -> Flutuante\nfunção Flutuante.logaritmo2() -> Flutuante\nfunção Flutuante.potência(expoente: Flutuante) -> Flutuante\nfunção Flutuante.raiz_quadrada() -> Flutuante\nfunção Flutuante.raiz_cúbica() -> Flutuante\nfunção Flutuante.hipotenusa(outro: Flutuante) -> Flutuante\nfunção Flutuante.absoluto() -> Flutuante\nfunção Flutuante.sinal() -> Flutuante\nfunção Flutuante.mínimo(outro: Flutuante) -> Flutuante\nfunção Flutuante.máximo(outro: Flutuante) -> Flutuante\nfunção Flutuante.limitar(mínimo: Flutuante, máximo: Flutuante) -> Flutuante\nfunção Flutuante.piso() -> Flutuante\nfunção Flutuante.teto() -> Flutuante\nfunção Flutuante.arredondar() -> Flutuante\nfunção Flutuante.truncar() -> Flutuante\nfunção Flutuante.fração() -> Flutuante\nfunção Flutuante.módulo_euclidiano(divisor: Flutuante) -> Flutuante\nfunção Flutuante.é_finito() -> Lógico\nfunção Flutuante.é_infinito() -> Lógico\nfunção Flutuante.é_não_número() -> Lógico\nfunção Inteiro.absoluto() -> Inteiro\nfunção Inteiro.sinal() -> Inteiro\nfunção Inteiro.mínimo(outro: Inteiro) -> Inteiro\nfunção Inteiro.máximo(outro: Inteiro) -> Inteiro\nfunção Inteiro.limitar(mínimo: Inteiro, máximo: Inteiro) -> Inteiro\nfunção Inteiro.módulo_euclidiano(divisor: Inteiro) -> Inteiro\nfunção Inteiro.e_bits(outro: Inteiro) -> Inteiro\nfunção Inteiro.ou_bits(outro: Inteiro) -> Inteiro\nfunção Inteiro.ou_exclusivo(outro: Inteiro) -> Inteiro\nfunção Inteiro.inverter_bits() -> Inteiro\nfunção Inteiro.deslocar_esquerda(quantidade: Inteiro) -> Inteiro\nfunção Inteiro.deslocar_direita(quantidade: Inteiro) -> Inteiro\nfunção Inteiro.selo() -> Inteiro\ntipo ErroDeConta = variantes { Estouro, DivisãoPorZero, NãoÉInteiro, IntervaloVazio, NãoÉDecimal }\ntipo ErroDeAnálise = variantes { FormatoInválido(Texto), ForaDoIntervalo(Texto) }\nfunção Data.analisar(texto: Texto) -> Resultado<Data, ErroDeAnálise>\nfunção Data.somar(duração: Duração) -> Data\nfunção Data.diferença(outra: Data) -> Duração\nfunção Duração.de_segundos(segundos: Inteiro) -> Duração\nfunção Duração.de_minutos(minutos: Inteiro) -> Duração\nfunção Duração.de_horas(horas: Inteiro) -> Duração\nfunção Duração.em_segundos() -> Inteiro\nfunção Relógio.agora() -> Data\nfunção Relógio.hoje() -> Data\nfunção Relógio.falso(instante: Data) -> Relógio\n\nfunção Aleatório.flutuante() -> Flutuante\nfunção Aleatório.inteiro_entre(mínimo: Inteiro, máximo: Inteiro)\n    -> Resultado<Inteiro, ErroDeConta>\nfunção Aleatório.escolher<T>(valores: Lista<T>) -> Opcional<T>\nfunção Aleatório.embaralhar<T>(valores: Lista<T>) -> Lista<T>\nfunção Aleatório.falso(semente: Inteiro) -> Aleatório\nfunção LeituraDeArquivos.ler_texto(caminho: Texto)\n    -> Resultado<Texto, ErroDeArquivo>\nfunção LeituraDeArquivos.ler_octetos(caminho: Texto)\n    -> Resultado<Octetos, ErroDeArquivo>\nfunção LeituraDeArquivos.existe(caminho: Texto) -> Lógico\nfunção LeituraDeArquivos.listar(pasta: Texto)\n    -> Resultado<Lista<Texto>, ErroDeArquivo>\nfunção LeituraDeArquivos.restrita_a(pasta: Texto) -> LeituraDeArquivos\nfunção LeituraDeArquivos.falsa(arquivos: Mapa<Texto, Texto>)\n    -> LeituraDeArquivos\n\nfunção EscritaDeArquivos.escrever_texto(caminho: Texto, conteúdo: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.escrever_octetos(caminho: Texto, conteúdo: Octetos)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.apagar(caminho: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.criar_pasta(caminho: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.mudar_nome(origem: Texto, destino: Texto)\n    -> Resultado<Unidade, ErroDeArquivo>\nfunção EscritaDeArquivos.restrita_a(pasta: Texto) -> EscritaDeArquivos\nfunção EscritaDeArquivos.falsa() -> EscritaDeArquivos\ntipo ErroDeArquivo = variantes {\n  NãoEncontrado(Texto),\n  SemPermissão(Texto),\n  ForaDoAlcance(Texto),\n  NãoÉTexto(Texto),\n  FalhaDoSistema(Texto)\n}\nfunção Rede.buscar_texto(endereço: Texto)\n    -> Resultado<Texto, ErroDeRede>\nfunção Rede.enviar_texto(endereço: Texto, conteúdo: Texto)\n    -> Resultado<Texto, ErroDeRede>\nfunção Rede.restrita_a(domínio: Texto) -> Rede\nfunção Rede.falsa(respostas: Mapa<Texto, Texto>) -> Rede\n\nfunção Ambiente.obter(nome: Texto) -> Opcional<Texto>\nfunção Ambiente.restrita_a(nomes: Lista<Texto>) -> Ambiente\nfunção Ambiente.falso(valores: Mapa<Texto, Texto>) -> Ambiente\n\nfunção Diário.registrar(mensagem: Texto) -> Unidade\nfunção Diário.avisar(mensagem: Texto) -> Unidade\nfunção Diário.falso() -> Diário\n\nfunção Argumentos.lista() -> Lista<Texto>\nfunção Argumentos.restritos_ao_vocabulario(vocabulario: Mapa<Texto, Lista<Texto>>)\n    -> Resultado<Lista<Texto>, ErroDeArgumento>\nfunção Argumentos.falsos(valores: Lista<Texto>) -> Argumentos\n\ntipo ErroDeArgumento = variantes {\n  ForaDoVocabulário(Texto, Texto),\n  Ambíguo(Texto, Texto)\n}\ntipo ErroDeRede = variantes {\n  EndereçoInválido(Texto),\n  ForaDoAlcance(Texto),\n  SemResposta(Texto),\n  RespostaDoServiço(Inteiro, Texto)\n}\nfunção Cor.rgba(vermelho: Inteiro, verde: Inteiro, azul: Inteiro, alfa: Inteiro) -> Cor\nfunção Cor.rgb(vermelho: Inteiro, verde: Inteiro, azul: Inteiro) -> Cor\nfunção Cor.de_hexadecimal(texto: Texto) -> Resultado<Cor, ErroDeAnálise>\nfunção Cor.sobre(fundo: Cor) -> Cor\nfunção Cor.com_alfa(alfa: Inteiro) -> Cor\nfunção Cor.interpolar(outra: Cor, parte: Flutuante) -> Cor\nfunção Cor.para_hexadecimal() -> Texto\nfunção Parada.de(posição: Flutuante, cor: Cor) -> Parada\nfunção Gradiente.linear(de: Cor, para: Cor) -> Gradiente\nfunção Gradiente.radial(de: Cor, para: Cor) -> Gradiente\nfunção Gradiente.de_paradas(paradas: Lista<Parada>) -> Gradiente\nfunção Gradiente.cor_em(parte: Flutuante) -> Cor\nfunção Gradiente.é_radial() -> Lógico\nfunção Ponto.de(x: Flutuante, y: Flutuante) -> Ponto\nfunção Ponto.origem() -> Ponto\nfunção Ponto.somar(vetor: Vetor) -> Ponto\nfunção Ponto.diferença(outro: Ponto) -> Vetor\nfunção Ponto.distância(outro: Ponto) -> Flutuante\nfunção Ponto.interpolar(outro: Ponto, parte: Flutuante) -> Ponto\nfunção Vetor.de(x: Flutuante, y: Flutuante) -> Vetor\nfunção Vetor.zero() -> Vetor\nfunção Vetor.somar(outro: Vetor) -> Vetor\nfunção Vetor.subtrair(outro: Vetor) -> Vetor\nfunção Vetor.escalar(fator: Flutuante) -> Vetor\nfunção Vetor.produto_escalar(outro: Vetor) -> Flutuante\nfunção Vetor.comprimento() -> Flutuante\nfunção Vetor.normalizar() -> Vetor\nfunção Vetor.girar(ângulo: Flutuante) -> Vetor\nfunção Vetor.ângulo() -> Flutuante\nfunção Transformação.identidade() -> Transformação\nfunção Transformação.transladar(dx: Flutuante, dy: Flutuante) -> Transformação\nfunção Transformação.girar(ângulo: Flutuante) -> Transformação\nfunção Transformação.escalar(sx: Flutuante, sy: Flutuante) -> Transformação\nfunção Transformação.cisalhar(kx: Flutuante, ky: Flutuante) -> Transformação\nfunção Transformação.compor(outra: Transformação) -> Transformação\nfunção Transformação.aplicar(ponto: Ponto) -> Ponto\nfunção Transformação.aplicar_vetor(vetor: Vetor) -> Vetor\nfunção Transformação.inverter() -> Opcional<Transformação>\nfunção Imagem.criar(largura: Inteiro, altura: Inteiro, fundo: Cor) -> Imagem\nfunção Imagem.de_grade(grade: Grade<Cor>) -> Imagem\nfunção Imagem.largura() -> Inteiro\nfunção Imagem.altura() -> Inteiro\nfunção Imagem.quantidade() -> Inteiro\nfunção Imagem.está_vazio() -> Lógico\nfunção Imagem.obter(x: Inteiro, y: Inteiro) -> Opcional<Cor>\nfunção Imagem.preencher(cor: Cor) -> Imagem\nfunção Imagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Imagem\nfunção Imagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Imagem\nfunção Imagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Imagem\nfunção Imagem.para_grade() -> Grade<Cor>\nfunção Imagem.para_png() -> Octetos\nfunção Ruído.com_semente(semente: Inteiro) -> Ruído\nfunção Ruído.valor2d(x: Flutuante, y: Flutuante) -> Flutuante\nfunção Ruído.fbm(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.semente() -> Inteiro\nfunção Mistura.normal() -> Mistura\nfunção Mistura.multiplicar() -> Mistura\nfunção Mistura.tela() -> Mistura\nfunção Mistura.sobrepor() -> Mistura\nfunção Mistura.luz_suave() -> Mistura\nfunção Mistura.adicionar() -> Mistura\nfunção Mistura.escurecer() -> Mistura\nfunção Mistura.clarear() -> Mistura\nfunção Mistura.diferença() -> Mistura\nfunção Mistura.nome() -> Texto\nfunção Luz.direcional(direção: Vetor, cor: Cor, intensidade: Flutuante) -> Luz\nfunção Material.de(cor_base: Cor, rugosidade: Flutuante, metalicidade: Flutuante, relevo: Flutuante, iridescência: Flutuante) -> Material\nfunção Cor.misturar(fundo: Cor, modo: Mistura, força: Flutuante) -> Cor\nfunção Cor.luminância() -> Flutuante\nfunção Cor.iridescente(parte: Flutuante, força: Flutuante) -> Cor\nfunção Cor.sombrear(normal: Vetor, vista: Vetor, luz: Luz, material: Material) -> Cor\nfunção Cor.para_linear() -> Cor\nfunção Cor.de_linear() -> Cor\nfunção Vetor.refletir(normal: Vetor) -> Vetor\nfunção Vetor.perpendicular() -> Vetor\nfunção Vetor.produto_cruzado(outro: Vetor) -> Flutuante\nfunção Ruído.gradiente(x: Flutuante, y: Flutuante, escala: Flutuante) -> Vetor\nfunção Ruído.crista(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.turbulência(x: Flutuante, y: Flutuante, oitavas: Inteiro) -> Flutuante\nfunção Ruído.fbm_torcido(x: Flutuante, y: Flutuante, oitavas: Inteiro, torção: Flutuante) -> Flutuante\nfunção Imagem.montador() -> MontadorDeImagem\nfunção Imagem.misturar(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Imagem\nfunção Imagem.desfocar(raio: Flutuante) -> Imagem\nfunção Imagem.brilho(raio: Flutuante, força: Flutuante) -> Imagem\nfunção Imagem.mapear_tom(exposição: Flutuante, contraste: Flutuante, saturação: Flutuante) -> Imagem\nfunção Imagem.vinheta(força: Flutuante, suavidade: Flutuante) -> Imagem\nfunção Imagem.reduzir(fator: Inteiro) -> Imagem\nfunção Imagem.textura_ruído(ruído: Ruído, escala: Flutuante, cor1: Cor, cor2: Cor, força: Flutuante, modo: Mistura) -> Imagem\nfunção Imagem.iluminar_relevo(ruído: Ruído, escala: Flutuante, força: Flutuante, luz: Luz) -> Imagem\nfunção Imagem.névoa(cor: Cor, força: Flutuante, base: Flutuante) -> Imagem\nfunção MontadorDeImagem.largura() -> Inteiro\nfunção MontadorDeImagem.altura() -> Inteiro\nfunção MontadorDeImagem.preencher(cor: Cor) -> Unidade\nfunção MontadorDeImagem.ponto(x: Inteiro, y: Inteiro, cor: Cor) -> Unidade\nfunção MontadorDeImagem.linha(de: Ponto, para: Ponto, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.retângulo_contorno(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.círculo(centro: Ponto, raio: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.círculo_contorno(centro: Ponto, raio: Flutuante, espessura: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.elipse(centro: Ponto, raio_x: Flutuante, raio_y: Flutuante, rotação: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.triângulo(a: Ponto, b: Ponto, c: Ponto, cor: Cor) -> Unidade\nfunção MontadorDeImagem.polígono(pontos: Lista<Ponto>, cor: Cor) -> Unidade\nfunção MontadorDeImagem.camada(camada: Imagem, modo: Mistura, opacidade: Flutuante) -> Unidade\nfunção MontadorDeImagem.congelar() -> Imagem\nfunção Estrangeiras.abrir(nome: Texto) -> Resultado<BibliotecaEstrangeira, ErroEstrangeiro>\nfunção Estrangeiras.restritas_a(nomes: Lista<Texto>) -> Estrangeiras\nfunção Estrangeiras.falsas(nomes: Lista<Texto>) -> Estrangeiras\nfunção BibliotecaEstrangeira.declarar(nome: Texto, assinatura: Texto) -> Resultado<FunçãoEstrangeira, ErroEstrangeiro>\nfunção BibliotecaEstrangeira.fechar() -> Unidade\nfunção BibliotecaEstrangeira.nome() -> Texto\nfunção BibliotecaEstrangeira.está_aberta() -> Lógico\nfunção FunçãoEstrangeira.chamar(argumentos: Lista<ValorEstrangeiro>) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção FunçãoEstrangeira.nome() -> Texto\nfunção FunçãoEstrangeira.assinatura() -> Texto\nfunção ValorEstrangeiro.de_inteiro(valor: Inteiro) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_flutuante(valor: Flutuante) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_texto(valor: Texto) -> ValorEstrangeiro\nfunção ValorEstrangeiro.de_octetos(valor: Octetos) -> ValorEstrangeiro\nfunção ValorEstrangeiro.nulo() -> ValorEstrangeiro\nfunção ValorEstrangeiro.unidade() -> ValorEstrangeiro\nfunção ValorEstrangeiro.célula() -> ValorEstrangeiro\nfunção ValorEstrangeiro.memória(quantidade: Inteiro) -> ValorEstrangeiro\nfunção ValorEstrangeiro.como_inteiro() -> Opcional<Inteiro>\nfunção ValorEstrangeiro.como_flutuante() -> Opcional<Flutuante>\nfunção ValorEstrangeiro.como_texto() -> Opcional<Texto>\nfunção ValorEstrangeiro.como_octetos() -> Opcional<Octetos>\nfunção ValorEstrangeiro.como_ponteiro() -> Opcional<ValorEstrangeiro>\nfunção ValorEstrangeiro.é_nulo() -> Lógico\nfunção ValorEstrangeiro.é_ponteiro() -> Lógico\nfunção ValorEstrangeiro.selo() -> Inteiro\nfunção ValorEstrangeiro.ler_inteiro(deslocamento: Inteiro, tamanho: Inteiro) -> Resultado<Inteiro, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_flutuante(deslocamento: Inteiro) -> Resultado<Flutuante, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_texto(deslocamento: Inteiro) -> Resultado<Texto, ErroEstrangeiro>\nfunção ValorEstrangeiro.ler_octetos(deslocamento: Inteiro, quantidade: Inteiro) -> Resultado<Octetos, ErroEstrangeiro>\nfunção ValorEstrangeiro.escrever_inteiro(deslocamento: Inteiro, tamanho: Inteiro, valor: Inteiro) -> Resultado<Unidade, ErroEstrangeiro>\nfunção ValorEstrangeiro.escrever_octetos(deslocamento: Inteiro, valor: Octetos) -> Resultado<Unidade, ErroEstrangeiro>\nfunção ValorEstrangeiro.avançar(deslocamento: Inteiro) -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção ValorEstrangeiro.conteúdo() -> Resultado<ValorEstrangeiro, ErroEstrangeiro>\nfunção Ponto3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Ponto3\nfunção Ponto3.origem() -> Ponto3\nfunção Ponto3.somar(vetor: Vetor3) -> Ponto3\nfunção Ponto3.diferença(outro: Ponto3) -> Vetor3\nfunção Ponto3.distância(outro: Ponto3) -> Flutuante\nfunção Ponto3.interpolar(outro: Ponto3, parte: Flutuante) -> Ponto3\nfunção Vetor3.de(x: Flutuante, y: Flutuante, z: Flutuante) -> Vetor3\nfunção Vetor3.zero() -> Vetor3\nfunção Vetor3.somar(outro: Vetor3) -> Vetor3\nfunção Vetor3.subtrair(outro: Vetor3) -> Vetor3\nfunção Vetor3.escalar(fator: Flutuante) -> Vetor3\nfunção Vetor3.produto_escalar(outro: Vetor3) -> Flutuante\nfunção Vetor3.produto_vetorial(outro: Vetor3) -> Vetor3\nfunção Vetor3.comprimento() -> Flutuante\nfunção Vetor3.normalizar() -> Vetor3\nfunção Vetor3.refletir(normal: Vetor3) -> Vetor3\nfunção Textura.lisa(cor: Cor) -> Textura\nfunção Textura.xadrez(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.listras(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.ruído(ruído: Ruído, cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Textura.pontos(cor1: Cor, cor2: Cor, escala: Flutuante) -> Textura\nfunção Superfície.de(material: Material, textura: Textura) -> Superfície\nfunção Forma.esfera(centro: Ponto3, raio: Flutuante, superfície: Superfície) -> Forma\nfunção Forma.elipsoide(centro: Ponto3, raios: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.caixa(centro: Ponto3, meias: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.plano(ponto: Ponto3, normal: Vetor3, superfície: Superfície) -> Forma\nfunção Forma.cilindro(base: Ponto3, eixo: Vetor3, raio: Flutuante, altura: Flutuante, superfície: Superfície) -> Forma\nfunção Forma.triângulo(a: Ponto3, b: Ponto3, c: Ponto3, superfície: Superfície) -> Forma\nfunção Luz3.pontual(posição: Ponto3, cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Luz3.direcional(direção: Vetor3, cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Luz3.ambiente(cor: Cor, intensidade: Flutuante) -> Luz3\nfunção Câmera.de(posição: Ponto3, olhar_para: Ponto3, cima: Vetor3, campo_visão: Flutuante) -> Câmera\nfunção Cena.de(fundo: Cor) -> Cena\nfunção Cena.com_forma(forma: Forma) -> Cena\nfunção Cena.com_luz(luz: Luz3) -> Cena\nfunção Cena.quantidade_formas() -> Inteiro\nfunção Cena.quantidade_luzes() -> Inteiro\nfunção Cena.renderizar(câmera: Câmera, largura: Inteiro, altura: Inteiro, amostras: Inteiro) -> Imagem\nfunção Forma.malha(vértices: Lista<Ponto3>, triângulos: Lista<Inteiro>, superfície: Superfície) -> Forma\nfunção Forma.grupo(formas: Lista<Forma>) -> Forma\nfunção Forma.transformada(posição: Ponto3, rotação: Vetor3, escala: Vetor3) -> Forma\nfunção Material.físico(cor, rugosidade, metalicidade, relevo,\n  iridescência, transmissão, subsuperfície, anisotropia) -> Material\nfunção Material.vidro(cor) -> Material\nfunção Material.pele(cor) -> Material\nfunção Material.cabelo(cor) -> Material\nfunção Material.tecido(cor) -> Material\nfunção Material.metal_gasto(cor) -> Material\nfunção Luz3.área(posição: Ponto3, cor: Cor, intensidade: Flutuante,\n  raio: Flutuante) -> Luz3\nfunção Câmera.fotográfica(posição, olhar_para, cima, campo,\n  abertura, foco) -> Câmera\nfunção Imagem.sobrepor(camada: Imagem, x: Inteiro, y: Inteiro,\n  opacidade: Flutuante) -> Imagem\nfunção Imagem.texto(texto: Texto, x: Inteiro, y: Inteiro,\n  tamanho: Inteiro, cor: Cor) -> Imagem\nfunção Vídeo.de(quadros: Lista<Imagem>, quadros_por_segundo: Inteiro) -> Vídeo\nfunção Vídeo.quantidade_quadros() -> Inteiro\nfunção Vídeo.largura() -> Inteiro\nfunção Vídeo.altura() -> Inteiro\nfunção Vídeo.duração() -> Flutuante\nfunção Vídeo.quadro(índice: Inteiro) -> Opcional<Imagem>\nfunção Vídeo.para_gif() -> Octetos\nfunção Vídeo.montador(fundo: Imagem, quadros_por_segundo: Inteiro) -> MontadorDeVídeo\nfunção MontadorDeVídeo.acrescentar(camada: Imagem) -> Unidade\nfunção MontadorDeVídeo.acrescentar_quadro(quadro: Imagem) -> Unidade\nfunção MontadorDeVídeo.quantidade_quadros() -> Inteiro\nfunção MontadorDeVídeo.largura() -> Inteiro\nfunção MontadorDeVídeo.altura() -> Inteiro\nfunção MontadorDeVídeo.congelar() -> Vídeo\nfunção Vídeo.renderizar(quantidade: Inteiro, quadros_por_segundo: Inteiro,\n    quadro: (Inteiro) -> Imagem) -> Vídeo\nfunção Flutuante.suavizar() -> Flutuante  // método do valor: parte.suavizar()\nfunção Imagem.texto_vetorial(texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, peso: Flutuante, espaçamento: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.largura_texto_vetorial(texto: Texto, tamanho: Flutuante, espaçamento: Flutuante) -> Flutuante\nfunção MontadorDeImagem.texto_vetorial(texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, peso: Flutuante, espaçamento: Flutuante, cor: Cor) -> Unidade\nfunção Flutuante.suavizar_entrada() -> Flutuante\nfunção Flutuante.suavizar_saída() -> Flutuante\nfunção Flutuante.suavizar_entrada_saída() -> Flutuante\nfunção Imagem.gradiente_vertical(cor_cima: Cor, cor_baixo: Cor) -> Imagem\nfunção Imagem.gradiente_retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor_cima: Cor, cor_baixo: Cor) -> Imagem\nfunção Imagem.retângulo_arredondado(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor) -> Imagem\nfunção Imagem.cartão(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor, sombra: Cor) -> Imagem\nfunção Imagem.transicionar(outra: Imagem, parte: Flutuante) -> Imagem\nfunção MontadorDeImagem.gradiente_vertical(cor_cima: Cor, cor_baixo: Cor) -> Unidade\nfunção MontadorDeImagem.gradiente_retângulo(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, cor_cima: Cor, cor_baixo: Cor) -> Unidade\nfunção MontadorDeImagem.retângulo_arredondado(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor) -> Unidade\nfunção MontadorDeImagem.cartão(x: Flutuante, y: Flutuante, largura: Flutuante, altura: Flutuante, raio: Flutuante, cor: Cor, sombra: Cor) -> Unidade\nfunção MontadorDeImagem.transicionar(outra: Imagem, parte: Flutuante) -> Unidade\nfunção Fonte.de(octetos: Octetos) -> Resultado<Fonte, ErroDeFonte>\nfunção Fonte.largura(texto: Texto, tamanho: Flutuante) -> Flutuante\nfunção Fonte.ascendente(tamanho: Flutuante) -> Flutuante\nfunção Fonte.descendente(tamanho: Flutuante) -> Flutuante\nfunção Fonte.altura_linha(tamanho: Flutuante) -> Flutuante\nfunção Fonte.quantidade_glifos() -> Inteiro\nfunção Fonte.unidades_por_em() -> Inteiro\nfunção Fonte.selo() -> Inteiro\nfunção Imagem.texto_fonte(fonte: Fonte, texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, cor: Cor) -> Imagem\nfunção MontadorDeImagem.texto_fonte(fonte: Fonte, texto: Texto, x: Flutuante, y: Flutuante, tamanho: Flutuante, cor: Cor) -> Unidade\nfunção Página.de(título: Texto, descrição: Texto, corpo: Lista<Elemento>) -> Página\nfunção Página.com_estilo(classe: Texto, estilo: Estilo) -> Página\nfunção Página.com_estilo_dentro_de(classe_pai: Texto, classe_filha: Texto, estilo: Estilo) -> Página\nfunção Página.com_interação(interação: Interação) -> Página\nfunção Página.com_tema(fundo: Cor, texto: Cor, destaque: Cor) -> Página\nfunção Página.avisos_de_classes() -> Lista<Texto>\nfunção Página.para_html() -> Texto\nfunção Página.para_css() -> Texto\nfunção Página.para_javascript() -> Texto\nfunção Página.título() -> Texto\nfunção Página.quantidade_elementos() -> Inteiro\nfunção Elemento.título(nível: Inteiro, texto: Texto) -> Elemento\nfunção Elemento.parágrafo(texto: Texto) -> Elemento\nfunção Elemento.ligação(texto: Texto, destino: Texto) -> Elemento\nfunção Elemento.botão(texto: Texto, identificador: Texto) -> Elemento\nfunção Elemento.botão_com_filhos(identificador: Texto, filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.ligação_com_filhos(destino: Texto, filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.imagem(alternativo: Texto, origem: Texto) -> Elemento\nfunção Elemento.lista(itens: Lista<Texto>) -> Elemento\nfunção Elemento.cartão(título: Texto, texto: Texto) -> Elemento\nfunção Elemento.cabeçalho(filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.navegação(filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.conteúdo_principal(filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.seção(identificador: Texto, filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.rodapé(filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.formulário(identificador: Texto, filhos: Lista<Elemento>) -> Elemento\nfunção Elemento.campo(identificador: Texto, rótulo: Texto, tipo: Texto) -> Elemento\nfunção Elemento.área_de_texto(identificador: Texto, rótulo: Texto) -> Elemento\nfunção Elemento.código(texto: Texto) -> Elemento\nfunção Elemento.vídeo(rótulo: Texto, origem: Texto) -> Elemento\nfunção Elemento.ícone_vetorial(rótulo: Texto, caminhos: Lista<Texto>) -> Elemento\nfunção Elemento.com_classe(classe: Texto) -> Elemento\nfunção Elemento.classes() -> Lista<Texto>\nfunção Elemento.com_estilo(estilo: Estilo) -> Elemento\nfunção Elemento.com_identificador(identificador: Texto) -> Elemento\nfunção Elemento.para_html() -> Texto\nfunção Elemento.quantidade_elementos() -> Inteiro\nfunção Estilo.vazio() -> Estilo\nfunção Estilo.ajuste_do_objeto(valor: Texto) -> Estilo\nfunção Estilo.alinhamento_do_texto(valor: Texto) -> Estilo\nfunção Estilo.alinhamento_vertical(valor: Texto) -> Estilo\nfunção Estilo.alinhar_a_si(valor: Texto) -> Estilo\nfunção Estilo.alinhar_itens(valor: Texto) -> Estilo\nfunção Estilo.altura(valor: Texto) -> Estilo\nfunção Estilo.altura_da_linha(valor: Texto) -> Estilo\nfunção Estilo.altura_máxima(valor: Texto) -> Estilo\nfunção Estilo.altura_mínima(valor: Texto) -> Estilo\nfunção Estilo.animação(valor: Texto) -> Estilo\nfunção Estilo.aspecto(valor: Texto) -> Estilo\nfunção Estilo.base_flexível(valor: Texto) -> Estilo\nfunção Estilo.borda(valor: Texto) -> Estilo\nfunção Estilo.borda_direita(valor: Texto) -> Estilo\nfunção Estilo.borda_esquerda(valor: Texto) -> Estilo\nfunção Estilo.borda_inferior(valor: Texto) -> Estilo\nfunção Estilo.borda_superior(valor: Texto) -> Estilo\nfunção Estilo.camada(valor: Texto) -> Estilo\nfunção Estilo.colunas_da_grade(valor: Texto) -> Estilo\nfunção Estilo.contorno(valor: Texto) -> Estilo\nfunção Estilo.conteúdo(valor: Texto) -> Estilo\nfunção Estilo.cor(valor: Texto) -> Estilo\nfunção Estilo.cor_da_borda(valor: Texto) -> Estilo\nfunção Estilo.cor_de_fundo(valor: Texto) -> Estilo\nfunção Estilo.crescimento_flexível(valor: Texto) -> Estilo\nfunção Estilo.cursor(valor: Texto) -> Estilo\nfunção Estilo.decoração_do_texto(valor: Texto) -> Estilo\nfunção Estilo.direita(valor: Texto) -> Estilo\nfunção Estilo.direção_flexível(valor: Texto) -> Estilo\nfunção Estilo.encolhimento_flexível(valor: Texto) -> Estilo\nfunção Estilo.espaçamento(valor: Texto) -> Estilo\nfunção Estilo.espaçamento_das_letras(valor: Texto) -> Estilo\nfunção Estilo.espaço_em_branco(valor: Texto) -> Estilo\nfunção Estilo.esquerda(valor: Texto) -> Estilo\nfunção Estilo.estilo_da_borda(valor: Texto) -> Estilo\nfunção Estilo.estilo_da_fonte(valor: Texto) -> Estilo\nfunção Estilo.estilo_da_lista(valor: Texto) -> Estilo\nfunção Estilo.eventos_do_ponteiro(valor: Texto) -> Estilo\nfunção Estilo.exibição(valor: Texto) -> Estilo\nfunção Estilo.família_da_fonte(valor: Texto) -> Estilo\nfunção Estilo.filtro_de_fundo(valor: Texto) -> Estilo\nfunção Estilo.flexível(valor: Texto) -> Estilo\nfunção Estilo.fundo(valor: Texto) -> Estilo\nfunção Estilo.imagem_de_fundo(valor: Texto) -> Estilo\nfunção Estilo.inferior(valor: Texto) -> Estilo\nfunção Estilo.justificar_a_si(valor: Texto) -> Estilo\nfunção Estilo.justificar_conteúdo(valor: Texto) -> Estilo\nfunção Estilo.largura(valor: Texto) -> Estilo\nfunção Estilo.largura_da_borda(valor: Texto) -> Estilo\nfunção Estilo.largura_máxima(valor: Texto) -> Estilo\nfunção Estilo.largura_mínima(valor: Texto) -> Estilo\nfunção Estilo.linhas_da_grade(valor: Texto) -> Estilo\nfunção Estilo.margem(valor: Texto) -> Estilo\nfunção Estilo.margem_direita(valor: Texto) -> Estilo\nfunção Estilo.margem_esquerda(valor: Texto) -> Estilo\nfunção Estilo.margem_inferior(valor: Texto) -> Estilo\nfunção Estilo.margem_superior(valor: Texto) -> Estilo\nfunção Estilo.margem_vertical(valor: Texto) -> Estilo\nfunção Estilo.números_da_fonte(valor: Texto) -> Estilo\nfunção Estilo.opacidade(valor: Texto) -> Estilo\nfunção Estilo.ordem(valor: Texto) -> Estilo\nfunção Estilo.peso_da_fonte(valor: Texto) -> Estilo\nfunção Estilo.posicionar_itens(valor: Texto) -> Estilo\nfunção Estilo.posição(valor: Texto) -> Estilo\nfunção Estilo.posição_do_fundo(valor: Texto) -> Estilo\nfunção Estilo.posição_do_objeto(valor: Texto) -> Estilo\nfunção Estilo.preenchimento(valor: Texto) -> Estilo\nfunção Estilo.preenchimento_direito(valor: Texto) -> Estilo\nfunção Estilo.preenchimento_esquerdo(valor: Texto) -> Estilo\nfunção Estilo.preenchimento_inferior(valor: Texto) -> Estilo\nfunção Estilo.preenchimento_superior(valor: Texto) -> Estilo\nfunção Estilo.proporção(valor: Texto) -> Estilo\nfunção Estilo.quebra_de_palavra(valor: Texto) -> Estilo\nfunção Estilo.quebra_flexível(valor: Texto) -> Estilo\nfunção Estilo.raio_da_borda(valor: Texto) -> Estilo\nfunção Estilo.repetição_do_fundo(valor: Texto) -> Estilo\nfunção Estilo.seleção_do_usuário(valor: Texto) -> Estilo\nfunção Estilo.sombra_da_caixa(valor: Texto) -> Estilo\nfunção Estilo.sombra_do_texto(valor: Texto) -> Estilo\nfunção Estilo.tamanho_da_fonte(valor: Texto) -> Estilo\nfunção Estilo.tamanho_do_fundo(valor: Texto) -> Estilo\nfunção Estilo.topo(valor: Texto) -> Estilo\nfunção Estilo.transbordo(valor: Texto) -> Estilo\nfunção Estilo.transbordo_do_texto(valor: Texto) -> Estilo\nfunção Estilo.transbordo_horizontal(valor: Texto) -> Estilo\nfunção Estilo.transbordo_vertical(valor: Texto) -> Estilo\nfunção Estilo.transformação(valor: Texto) -> Estilo\nfunção Estilo.transformação_do_texto(valor: Texto) -> Estilo\nfunção Estilo.transição(valor: Texto) -> Estilo\nfunção Estilo.visibilidade(valor: Texto) -> Estilo\nfunção Estilo.dentro_de(classe_pai: Texto, classe_filha: Texto, estilo: Estilo) -> Estilo\nfunção Estilo.dentro(classe_filha: Texto, estilo: Estilo) -> Estilo\nfunção Estilo.pairando(estilo: Estilo) -> Estilo\nfunção Estilo.com_foco(estilo: Estilo) -> Estilo\nfunção Estilo.antes(estilo: Estilo) -> Estilo\nfunção Estilo.depois(estilo: Estilo) -> Estilo\nfunção Estilo.legado(declarações: Mapa<Texto, Texto>) -> Estilo\nfunção Estilo.com_declaracao_legada(propriedade: Texto, valor: Texto) -> Estilo\nfunção Estilo.para_css() -> Texto\nfunção Interação.alternar_classe(botão: Texto, alvo: Texto, classe: Texto) -> Interação\nfunção Interação.mostrar_e_ocultar(botão: Texto, alvo: Texto) -> Interação\nfunção Interação.contador(botão: Texto, alvo: Texto, inicial: Inteiro) -> Interação\nfunção Interação.mostrar_mensagem(formulário: Texto, alvo: Texto, mensagem: Texto) -> Interação\nfunção Interação.filtrar_lista(campo: Texto, lista: Texto) -> Interação\nfunção Interação.alternar_tema(botão: Texto) -> Interação\nfunção Interação.para_javascript() -> Texto\nfunção valor.para_json() -> Resultado<Texto, ErroDeDado>\nfunção valor.para_xml() -> Resultado<Texto, ErroDeDado>\nfunção valor.para_yaml() -> Resultado<Texto, ErroDeDado>\nfunção Tipo.de_json(texto: Texto) -> Resultado<Tipo, ErroDeDado>\nfunção Tipo.de_xml(texto: Texto) -> Resultado<Tipo, ErroDeDado>\nfunção Tipo.de_yaml(texto: Texto) -> Resultado<Tipo, ErroDeDado>\nfunção Consulta.campo(nome: Texto) -> Consulta\nfunção Consulta.campo_com(nome: Texto, filhos: Lista<Consulta>) -> Consulta\nfunção Consulta.quando(construtor: Texto, filhos: Lista<Consulta>) -> Consulta\nfunção Consulta.analisar(texto: Texto)\n    -> Resultado<Lista<Consulta>, ErroDeConsulta>\nfunção Consulta.para_texto() -> Texto\nfunção Consulta.nome() -> Texto\nfunção registro_ou_variante.consultar(seleções: Lista<Consulta>)\n    -> Resultado<Texto, ErroDeConsulta>\nfunção registro_ou_variante.consultar_texto(consulta: Texto)\n    -> Resultado<Texto, ErroDeConsulta>\nfunção registro_ou_variante.consultar_com_variáveis(\n    seleções: Lista<Consulta>, variáveis: Mapa<Texto, Inteiro>)\n    -> Resultado<Texto, ErroDeConsulta>\ntipo ErroDeDado = variantes {\n  FormatoInválido(Texto), CampoAusente(Texto),\n  CampoDesconhecido(Texto), TipoDiferente(Texto),\n  ForaDoIntervalo(Texto), Duplicado(Texto),\n  NãoRepresentável(Texto)\n}\ntipo ErroDeConsulta = variantes {\n  FormatoInválido(Texto), CampoDesconhecido(Texto),\n  SeleçãoAusente(Texto), SeleçãoIndevida(Texto),\n  ArgumentoDesconhecido(Texto), ArgumentoInválido(Texto),\n  ConstrutorDesconhecido(Texto)\n}\nfunção PedidoDoServiço.de(método: Texto, caminho: Texto, corpo: Texto) -> PedidoDoServiço\nfunção PedidoDoServiço.com_consulta(consulta: Mapa<Texto, Texto>) -> PedidoDoServiço\nfunção PedidoDoServiço.com_cabeçalho(nome: Texto, valor: Texto) -> PedidoDoServiço\nfunção PedidoDoServiço.método() -> Texto\nfunção PedidoDoServiço.caminho() -> Texto\nfunção PedidoDoServiço.corpo() -> Texto\nfunção PedidoDoServiço.consulta(nome: Texto) -> Opcional<Texto>\nfunção PedidoDoServiço.parâmetro(nome: Texto) -> Opcional<Texto>\nfunção PedidoDoServiço.cabeçalho(nome: Texto) -> Opcional<Texto>\nfunção RespostaDoServiço.json(estado: Inteiro, corpo: Texto) -> RespostaDoServiço\nfunção RespostaDoServiço.texto(estado: Inteiro, corpo: Texto) -> RespostaDoServiço\nfunção RespostaDoServiço.página(página: Página) -> RespostaDoServiço\nfunção RespostaDoServiço.erro(estado: Inteiro, mensagem: Texto) -> RespostaDoServiço\nfunção RespostaDoServiço.com_cabeçalho(nome: Texto, valor: Texto) -> RespostaDoServiço\nfunção RespostaDoServiço.estado() -> Inteiro\nfunção RespostaDoServiço.corpo() -> Texto\nfunção RespostaDoServiço.tipo_de_conteúdo() -> Texto\nfunção RotaDoServiço.obter(caminho: Texto,\n    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço\nfunção RotaDoServiço.enviar(caminho: Texto,\n    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço\nfunção RotaDoServiço.substituir(caminho: Texto,\n    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço\nfunção RotaDoServiço.apagar(caminho: Texto,\n    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço\nfunção RotaDoServiço.corrigir(caminho: Texto,\n    tratador: (PedidoDoServiço) -> RespostaDoServiço) -> RotaDoServiço\nfunção RotaDoServiço.método() -> Texto\nfunção RotaDoServiço.caminho() -> Texto\nfunção ServiçoDeRede.de(rotas: Lista<RotaDoServiço>) -> ServiçoDeRede\nfunção ServiçoDeRede.atender(pedido: PedidoDoServiço) -> RespostaDoServiço\nfunção ServiçoDeRede.quantidade_rotas() -> Inteiro\nfunção Servidor.servir(porta: Inteiro, serviço: ServiçoDeRede)\n    -> Resultado<Unidade, ErroDeServidor>\nfunção Servidor.servir_uma(porta: Inteiro, serviço: ServiçoDeRede)\n    -> Resultado<Unidade, ErroDeServidor>\nfunção Servidor.falso() -> Servidor\ntipo ErroDeServidor = variantes {\n  PortaEmUso(Inteiro), PortaInválida(Inteiro),\n  FalhaDoSistema(Texto)\n}\nfunção Elemento.tela(identificador: Texto, rótulo: Texto,\n    largura: Inteiro, altura: Inteiro) -> Elemento\nfunção Jogo.coleta(título: Texto, largura: Inteiro,\n    altura: Inteiro, alvos: Inteiro, segundos: Inteiro) -> Jogo\nfunção Jogo.com_cores(fundo: Cor, jogador: Cor, alvo: Cor) -> Jogo\nfunção Jogo.com_velocidade(velocidade: Inteiro) -> Jogo\nfunção Jogo.título() -> Texto\nfunção Jogo.largura() -> Inteiro\nfunção Jogo.altura() -> Inteiro\nfunção Jogo.alvos() -> Inteiro\nfunção Jogo.segundos() -> Inteiro\nfunção Interação.jogo(jogo: Jogo, tela: Texto, placar: Texto,\n    mensagem: Texto) -> Interação\nfunção Jogo.labirinto(título: Texto, largura: Inteiro,\n    altura: Inteiro, mapa: Lista<Texto>) -> Jogo\nfunção Jogo.gênero() -> Texto\nfunção Jogo.mapa() -> Lista<Texto>\nfunção Pet.corvo(nome: Texto, tamanho: Inteiro) -> Pet\nfunção Pet.com_temperamento(temperamento: Inteiro) -> Pet\nfunção Pet.com_neurônios(neurônios: Inteiro) -> Pet\nfunção Pet.com_semente(semente: Inteiro) -> Pet\nfunção Pet.com_frases(frases: Lista<Texto>) -> Pet\nfunção Pet.nome() -> Texto\nfunção Pet.tamanho() -> Inteiro\nfunção Pet.temperamento() -> Inteiro\nfunção Pet.neurônios() -> Inteiro\nfunção Pet.frases() -> Lista<Texto>\nfunção Pet.cérebro() -> Cérebro\nfunção Pet.corpo() -> Corpo\nfunção Pet.para_c() -> Texto\nfunção Pet.para_android() -> Texto\nfunção Cérebro.pulsado(neurônios: Inteiro,\n    semente: Inteiro) -> Cérebro\nfunção Cérebro.de_texto(texto: Texto)\n    -> Resultado<Cérebro, ErroDeAnálise>\nfunção Cérebro.estimular(canal: Texto,\n    força: Flutuante) -> Cérebro\nfunção Cérebro.aprender(recompensa: Flutuante) -> Cérebro\nfunção Cérebro.emoção() -> Texto\nfunção Cérebro.energia() -> Flutuante\nfunção Cérebro.disparos() -> Inteiro\nfunção Cérebro.neurônios() -> Inteiro\nfunção Cérebro.para_texto() -> Texto\nfunção Corpo.de(x: Flutuante, y: Flutuante,\n    largura: Flutuante, altura: Flutuante) -> Corpo\nfunção Corpo.com_velocidade(vx: Flutuante,\n    vy: Flutuante) -> Corpo\nfunção Corpo.passo(segundos: Flutuante,\n    gravidade: Flutuante, chão: Flutuante,\n    plataformas: Lista<Plataforma>) -> Corpo\nfunção Corpo.girar(graus: Flutuante) -> Corpo\nfunção Corpo.x() -> Flutuante\nfunção Corpo.y() -> Flutuante\nfunção Corpo.vx() -> Flutuante\nfunção Corpo.vy() -> Flutuante\nfunção Corpo.ângulo() -> Flutuante\nfunção Corpo.pousado() -> Lógico\nfunção Plataforma.de(x: Flutuante, y: Flutuante,\n    largura: Flutuante) -> Plataforma\nfunção Plataforma.x() -> Flutuante\nfunção Plataforma.y() -> Flutuante\nfunção Plataforma.largura() -> Flutuante\nfunção BancoVersionado.novo() -> BancoVersionado\nfunção BancoVersionado.gravar(pai: Inteiro, chave: Texto,\n    valor: Texto, mensagem: Texto)\n    -> Resultado<BancoVersionado, ErroDeBanco>\nfunção BancoVersionado.apagar(pai: Inteiro, chave: Texto,\n    mensagem: Texto)\n    -> Resultado<BancoVersionado, ErroDeBanco>\nfunção BancoVersionado.obter(versao: Inteiro, chave: Texto)\n    -> Resultado<Opcional<Texto>, ErroDeBanco>\nfunção BancoVersionado.instantâneo(versao: Inteiro)\n    -> Resultado<Mapa<Texto, Texto>, ErroDeBanco>\nfunção BancoVersionado.versões() -> Lista<Inteiro>\nfunção BancoVersionado.quantidade_versões() -> Inteiro\nfunção BancoVersionado.última() -> Inteiro\nfunção BancoVersionado.pai(versao: Inteiro)\n    -> Resultado<Opcional<Inteiro>, ErroDeBanco>\nfunção BancoVersionado.mensagem(versao: Inteiro)\n    -> Resultado<Texto, ErroDeBanco>\nfunção BancoVersionado.histórico(versao: Inteiro)\n    -> Resultado<Lista<Inteiro>, ErroDeBanco>\nfunção RespostaDoBanco.de(banco: BancoVersionado,\n    resposta: RespostaDoServiço) -> RespostaDoBanco\nfunção RespostaDoBanco.banco() -> BancoVersionado\nfunção RespostaDoBanco.resposta() -> RespostaDoServiço\nfunção ServiçoDeRede.com_banco(banco: BancoVersionado,\n    tratador: (BancoVersionado, PedidoDoServiço)\n      -> RespostaDoBanco) -> ServiçoDeRede\nfunção ServiçoDeRede.banco_atual()\n    -> Opcional<BancoVersionado>\nfunção CaixaDeAreia.padrão() -> CaixaDeAreia\nfunção CaixaDeAreia.com_permitidas(nomes: Lista<Texto>)\n    -> Resultado<CaixaDeAreia, ErroDeAgente>\nfunção CaixaDeAreia.permitir(nome: Texto)\n    -> Resultado<CaixaDeAreia, ErroDeAgente>\nfunção CaixaDeAreia.permitidas() -> Lista<Texto>\nfunção CaixaDeAreia.permite(nome: Texto) -> Lógico\nfunção CaixaDeAreia.com_tempo_máximo(segundos: Inteiro)\n    -> Resultado<CaixaDeAreia, ErroDeAgente>\nfunção CaixaDeAreia.tempo_máximo() -> Inteiro\nfunção CaixaDeAreia.com_saída_máxima(caracteres: Inteiro)\n    -> Resultado<CaixaDeAreia, ErroDeAgente>\nfunção CaixaDeAreia.saída_máxima() -> Inteiro\nfunção Jogo.labirinto_realista(título: Texto,\n    largura: Inteiro, altura: Inteiro, mapa: Lista<Texto>,\n    técnicas: Lista<Texto>) -> Jogo\nfunção Jogo.técnicas_do_realismo() -> Lista<Texto>\nfunção Jogo.técnicas() -> Lista<Texto>\nfunção Som.silêncio(duração: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.tom(frequência: Flutuante, duração: Flutuante,\n    forma: Texto) -> Resultado<Som, ErroDeSom>\nfunção Som.nota(nome: Texto, duração: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.ruído(duração: Flutuante, semente: Inteiro)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.melodia(notas: Lista<Texto>, andamento: Inteiro)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.grãos(duração: Flutuante, semente: Inteiro)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.taxa() -> Inteiro\nfunção Som.duração() -> Flutuante\nfunção Som.quantidade_amostras() -> Inteiro\nfunção Som.pico() -> Flutuante\nfunção Som.energia() -> Flutuante\nfunção Som.amostras() -> Lista<Flutuante>\nfunção Som.com_ganho(ganho: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.normalizar() -> Som\nfunção Som.misturar(outro: Som) -> Resultado<Som, ErroDeSom>\nfunção Som.acrescentar(outro: Som)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.com_envelope(ataque: Flutuante,\n    decaimento: Flutuante, sustentação: Flutuante,\n    soltura: Flutuante) -> Resultado<Som, ErroDeSom>\nfunção Som.com_filtro_passa_baixas(corte: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.com_filtro_passa_altas(corte: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.com_eco(atraso: Flutuante, retorno: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.com_reverberação(mistura: Flutuante)\n    -> Resultado<Som, ErroDeSom>\nfunção Som.para_wav() -> Octetos\nfunção Som.para_svg(largura: Inteiro, altura: Inteiro)\n    -> Texto\nfunção Elemento.áudio(rótulo: Texto, origem: Texto)\n    -> Elemento\n\n## Catálogo de erros e avisos\n- APR001 arquivo não é UTF-8 válido ou tem BOM\n- APR002 caractere de controle cru em literal `Texto\n- APR003 literal `Inteiro` fora do intervalo de 64 bits\n- APR004 literal `Decimal` além de 38 dígitos significativos\n- APR005 literal numérico mal formado (ponto decimal inglês, agrupamento torto), com correção\n- APR006 concordância da escala errada (`1 milhões`, `2 milhão`), com correção\n- APR007 argumento de linha de comando não é UTF-8 válido, recusado pelo hospedeiro\n- APR101 ponto e vírgula ou símbolo que a linguagem não tem\n- APR102 palavra-chave usada como identificador\n- APR103 comparação encadeada\n- APR104 construção fora da gramática, com o esperado nomeado\n- APR201 importe` de nome não declarado `público\n- APR202 módulo importado não encontrado\n- APR203 ciclo de importação\n- APR204 nome repetido ou sombreamento no mesmo escopo\n- APR205 redeclaração de nome reservado do núcleo\n- APR206 importação não usada\n- APR207 nome não declarado, com sugestão quando houver próximo\n- APR301 registro literal sem campo obrigatório\n- APR302 registro literal com campo repetido ou desconhecido\n- APR303 construtor de variante sem tipo conhecido nem qualificação\n- APR304 tipo` sem `registro`, `variantes` ou `distinto\n- APR305 anotação de tipo diferente do valor inicial\n- APR306 condição que não é `Lógico\n- APR307 igualdade ou comparação entre tipos diferentes ou sem igualdade\n- APR308 operador sobre tipo que não o aceita\n- APR309 operação do tipo interno sobre `distinto\n- APR310 função guardada onde a v0.1 não permite\n- APR311 tente` com tipo de erro diferente do retorno da função\n- APR312 tente` sobre valor que não é `Resultado` nem `Opcional\n- APR313 tente` fora de função\n- APR314 ramos de `se` ou braços de `caso` com tipos diferentes\n- APR315 chave repetida em mapa literal\n- APR316 método inexistente, com sugestão do nome mais próximo\n- APR317 ordenar` sobre elemento não comparável\n- APR318 argumento com tipo diferente do parâmetro\n- APR319 quantidade de argumentos diferente da assinatura\n- APR320 resultado(...)` sobre expressão não numérica ou aninhado\n- APR321 para cada` sobre tipo não iterável (só `Lista`, `Intervalo` e `Grade`)\n- APR401 capacidade guardada, devolvida, posta em coleção ou forjada\n- APR402 efeito sem capacidade declarada como parâmetro\n- APR403 capacidade falsa fora de bloco `teste\n- APR404 principal` ausente no `executar`, repetida ou com parâmetro que não é capacidade\n- APR501 caminho de função sem `retorne\n- APR502 valor descartado, incluindo `Resultado` e `Opcional` ignorados\n- APR503 verifique` fora de `teste` ou com expressão que não é `Lógico\n- APR504 atribuição a quem não é `variável` local\n- APR505 seja`, `variável` ou parâmetro não usado\n- APR506 caso` não exaustivo, listando o que falta\n- APR507 função anônima capturando `variável\n- APR508 braço de `caso` inalcançável\n- APR509 pare` ou `continue` fora de `para cada\n- APR601 conta fora de `resultado(...)` estourou ou dividiu por zero\n- APR602 pilha esgotada por recursão sem fim\n- APR603 construção fora do subconjunto do gerador nativo, com o limite nomeado (seção 9.6)\n- APR901 nome fora da convenção da seção 2.3\n- APR902 coleção com nome no singular ou item com nome no plural\n\n## Correspondência inglês -> Aprumo por contexto\nSinônimo em inglês cai no mesmo equivalente; mesma palavra\nem outro contexto pode ter outro equivalente.\n- fn / function / def -> função\n- let / const -> seja — constante; imutável por padrão\n- var / mut -> variável — só local, nunca global\n- return -> retorne\n- if -> se\n- else -> senão — obrigatório: se é expressão\n- match / switch -> caso — exaustivo, conferido pelo compilador\n- try -> tente — propagate, ? operator; propaga Resultado/Opcional, não é exceção\n- module -> módulo\n- import / use -> importe — sempre nomeado, sem curinga\n- type -> tipo\n- struct / record / class -> registro — data only; sem herança, sem método escondido\n- enum / union / sum type -> variantes\n- newtype / distinct type -> distinto\n- public / export -> público\n- private -> (padrão, sem palavra) — o que não é público já é privado\n- test -> teste\n- assert -> verifique\n- main -> principal — declara as capacidades que o hospedeiro entrega\n- true -> verdadeiro\n- false -> falso\n- and -> e\n- or -> ou\n- not -> não\n- scope -> escopo — concorrência estruturada, fase 2\n- spawn -> dispare — só dentro de escopo, nada solto\n- await -> aguarde\n- async -> (sem palavra) — sem coloração assíncrona: tarefa mora no escopo\n- string / str -> Texto\n- int / integer -> Inteiro\n- float / double -> Flutuante — nunca para dinheiro\n- decimal / money -> Decimal\n- bool / boolean -> Lógico\n- bytes / bytearray -> Octetos\n- date / datetime -> Data\n- duration -> Duração\n- unit / void / NoneType -> Unidade\n- list / array / vec -> Lista\n- map / dict / hashmap -> Mapa\n- set -> Conjunto\n- option / maybe / optional -> Opcional\n- result / either -> Resultado\n- some -> Algum\n- none / null / nil / undefined -> Nenhum — só dentro de Opcional; nulo solto não existe\n- ok -> Certo\n- err / error value -> Erro\n- exception / throw / raise -> (não existe) — tradução literal: exceção; conceito recusado, erro esperado é Resultado\n- exception / exemption -> exceção — tipo variantes com ExceçãoPara(Admin), tratada no caso\n- exception / unless -> se / caso — em português a exceção à regra se diz com se: recuse as entradas, se for admin aceite a entrada; no código é se/senão ou caso, sem palavra exceção\n- any / dynamic -> (não existe) — tipo sempre declarado ou inferido com nome; dado de intercâmbio é tipado pelo registro, mapa solto não entra (7.17)\n- filesystem read / fs read -> LeituraDeArquivos\n- filesystem write / fs write -> EscritaDeArquivos\n- network / http client -> Rede\n- clock / time source -> Relógio\n- random / rng -> Aleatório\n- environment variables / env -> Ambiente\n- logger / log -> Diário — registrar/avisar no diário de eventos\n- command line arguments / argv / args -> Argumentos — Argumentos.lista() devolve Lista<Texto> sem o nome do programa; restritos_ao_vocabulario canonicaliza; falsos em teste\n- fake / mock / stub -> falsa — capability; ex.: LeituraDeArquivos.falsa([...]) em teste\n- capability narrowing / restrict -> restrita_a\n- read_text / read_file -> ler_texto\n- write_text / write_file -> escrever_texto\n- trim / strip -> aparar\n- length / size / count / len -> quantidade — um nome só para os quatro sinônimos\n- split -> separar\n- join -> juntar\n- contains / includes -> conter\n- keys -> chaves\n- values -> valores\n- get -> obter — map; devolve Opcional, nunca nulo\n- parse -> analisar — devolve Resultado\n- format -> para_texto — value to text\n- map -> transformar — transform each\n- filter -> filtrar\n- reduce / fold -> reduzir\n- find / search -> buscar — devolve Opcional\n- sort -> ordenar\n- first / head -> primeiro — devolve Opcional\n- last -> último — devolve Opcional\n- is_empty -> está_vazio\n- push / append / add -> acrescentar — devolve coleção nova, não muta\n- remove / delete -> remover — devolve coleção nova\n- now -> agora — clock\n- today -> hoje\n- choose / pick -> escolher — random\n- shuffle -> embaralhar\n- seed -> semente — random\n- rename -> mudar_nome — file; renomear não está no dicionário; composto verbo_objeto\n- exists -> existe — file\n- path -> caminho\n- folder / directory -> pasta\n- file -> arquivo\n- check -> aprumo verificar — command\n- format -> aprumo formatar — command\n- test -> aprumo testar — command\n- run -> aprumo executar — command\n- context pack for AI -> aprumo contexto — gramática + assinaturas + esta correspondência, num arquivo só\n- api listing -> aprumo api\n- checked arithmetic -> resultado(...) — dentro dos parênteses a conta avalia conferida e devolve Certo ou Erro; fora, conta devolve número direto\n- decimal literal -> 19_90 — sublinhado ocupa o lugar da vírgula decimal brasileira, sem competir com a vírgula de argumentos; ponto separa milhar: 1.000_00\n- scientific notation / exponent notation -> número com escala (64 milhões, 1_5 bilhões) — mantissa + palavra de magnitude em português: mil, milhão/milhões, bilhão/bilhões, trilhão/trilhões, com concordância conferida (APR006); sem fileira de zeros e sem 6.4e7\n- percent / percentage -> 10% — literal Decimal dividido por 100; Decimal.para_percentual escreve, grande em escala (64 milhões por cento)\n- vocabulary restriction / allowlist arguments -> restritos_ao_vocabulario — canonicaliza sem acento, abreviação e sinônimo do sentido ancorado; fora recusa com sugestão, ambiguidade é erro nomeado\n- synonym -> sinônimo — do tesauro pt-BR, só do sentido ancorado pela forma declarada; seção conjunta embutida na compilação\n- acronym / abbreviation -> abreviação — forma declarada ou prefixo único de pelo menos três letras\n- build profile / release mode -> --perfil rapido / --perfil arvore — bifurcação: rapido é o trem-bala de projeto pequeno e rápido, arvore é a árvore que floresce de projeto grande; mesma língua e semântica\n- generational handle / version stamp -> bilhete — geração+versão conferidos antes de tocar a fileira; bilhete vencido é recusado sem tocar memória errada\n- sin -> seno — Flutuante, ângulo em radiano: x.seno()\n- cos -> cosseno — Flutuante, ângulo em radiano: x.cosseno()\n- tan -> tangente — Flutuante, ângulo em radiano: x.tangente()\n- asin -> arco_seno — fora de [-1, 1] devolve não-número\n- acos -> arco_cosseno — fora de [-1, 1] devolve não-número\n- atan -> arco_tangente\n- atan2 -> arco_tangente2 — y.arco_tangente2(x), quadrante pelos sinais\n- exp -> exponencial — grande demais devolve infinito\n- log / ln -> logaritmo — natural; log(0) é -infinito, negativo é não-número\n- log10 -> logaritmo10\n- log2 -> logaritmo2\n- pow -> potência — base.potência(expoente); inválida devolve não-número\n- sqrt -> raiz_quadrada — negativo devolve não-número\n- cbrt -> raiz_cúbica — aceita negativo\n- hypot -> hipotenusa — a.hipotenusa(b), sem estouro intermediário\n- abs -> absoluto — Flutuante e Inteiro; Inteiro no menor valor é estouro definido\n- sign / signum -> sinal — mesmo tipo: -1, zero ou 1\n- min -> mínimo — dois valores; Flutuante propaga não-número\n- max -> máximo — dois valores; Flutuante propaga não-número\n- clamp -> limitar — x.limitar(mínimo, máximo)\n- floor -> piso — devolve Flutuante\n- ceil -> teto — devolve Flutuante\n- round -> arredondar — meio-para-par, documentado; devolve Flutuante\n- trunc -> truncar — em direção a zero; devolve Flutuante\n- fract -> fração — parte fracionária com o sinal do valor\n- euclidean modulo / rem_euclid -> módulo_euclidiano — resto nunca negativo; Inteiro e Flutuante\n- lerp -> interpolar — Flutuante.interpolar(a, b, parte); fora de [0, 1] extrapola\n- smoothstep -> passo_suave — Flutuante.passo_suave(borda0, borda1, x), preso a [0, 1]\n- pi -> Flutuante.pi() — constante nomeada sem capacidade; nunca aproximação digitada\n- tau -> Flutuante.tau() — exatamente o dobro de pi em double\n- Euler\'s number -> Flutuante.e() — constante nomeada; e sozinho é a conjunção da língua\n- golden ratio -> Flutuante.proporção_áurea() — (1 + raiz(5)) / 2 em double\n- infinity -> Flutuante.infinito() — valor especial de Flutuante, sem capacidade\n- NaN -> Flutuante.não_número() — diferente de si mesmo; domínio inválido devolve direto\n- is_finite -> é_finito\n- is_infinite -> é_infinito\n- is_nan -> é_não_número\n- to_float / as f64 -> para_flutuante — Inteiro/Decimal para Flutuante: double mais próximo, escrito no código\n- float to int conversion -> para_inteiro — Flutuante para Inteiro: trunca e devolve Resultado\n- float to decimal conversion -> para_decimal — Flutuante para Decimal: representação mais curta que volta ao mesmo flutuante, Resultado\n- for each / for loop -> para cada — uma forma só; com índice: para cada nome, índice em coleção\n- break -> pare — só dentro de para cada; fora é APR509\n- continue -> continue — só dentro de para cada; fora é APR509\n- range -> Intervalo — Intervalo.de(início, fim) fim exclusivo; com_passo para passo; vazio sem erro\n- enumerate -> para cada nome, índice em — enumerar é a forma com índice do para cada, sem método concorrente\n- zip -> (sem método) — parear não entra nesta fatia; índice do para cada com obter cobre, sem tipo par\n- grid / matrix -> Grade — Grade<T> largura × altura, ordem de leitura; para cada entrega linha\n- slice -> fatiar — índices presos ao intervalo da lista (clamp), nunca quebra\n- reverse -> inverter — devolve lista nova\n- concat -> concatenar — devolve lista nova\n- generate -> gerar — Lista.gerar(quantidade, função do índice); Grade.gerar(largura, altura, função de x e y)\n- repeat -> repetir — Lista.repetir(valor, quantidade); quantidade menor ou igual a zero é vazia\n- insert -> inserir — fora de 0 até a quantidade devolve Nenhum\n- neighbors -> vizinhos — 4 ortogonais em ordem de leitura: cima, esquerda, direita, baixo\n- width -> largura — Grade.largura()\n- height -> altura — Grade.altura()\n- step -> passo — Intervalo.com_passo(início, fim, passo); passo zero é vazio\n- color -> Cor — canal Inteiro 0-255 com clamp; Cor.rgba/rgb, campos vermelho/verde/azul/alfa\n- alpha -> alfa — alfa reto 0-255; sobre(fundo) compõe, com_alfa troca\n- gradient -> Gradiente — linear/radial de duas cores e de_paradas com paradas múltiplas; cor_em(parte)\n- gradient stop / color stop -> Parada — Parada.de(posição, cor)\n- point -> Ponto — posição x/y Flutuante; y para baixo na tela\n- vector -> Vetor — deslocamento x/y; comprimento, normalizar, girar\n- transform / affine transform -> Transformação — identidade, transladar, girar, escalar, cisalhar, compor, aplicar\n- image / canvas / bitmap -> Imagem; na página, Elemento.tela (canvas do jogo, 7.19) — grade de Cor desenhável; desenho devolve imagem nova em lote\n- draw / paint / render -> desenhar — métodos da Imagem: preencher, ponto, linha, retângulo, círculo, elipse, triângulo, polígono\n- line / stroke -> linha — Imagem.linha(de, para, espessura, cor), cápsula de pontas redondas\n- rectangle / rect -> retângulo — preenchido; retângulo_contorno é a moldura\n- circle -> círculo — preenchido; círculo_contorno é o anel\n- ellipse -> elipse — centro, raio_x, raio_y, rotação em radiano\n- polygon -> polígono — preenchido pela regra par-ímpar; triângulo é o caso de três pontos\n- antialiasing / coverage / supersampling -> cobertura — superamostragem fixa 4x4, alfa efetivo = alfa × cobertura\n- fill -> preencher — compõe alfa sobre o já pintado, não substitui\n- outline / stroke (shape) -> contorno — retângulo_contorno e círculo_contorno\n- noise / value noise / fbm -> Ruído — Ruído.com_semente, valor2d em [-1,1], fbm com oitavas; determinístico\n- hash / hashCode -> selo — hash determinístico estável: Inteiro.selo, Texto.selo, Octetos.selo; não criptográfico\n- crc / crc32 / checksum -> crc32 — Octetos.crc32() IEEE, Inteiro não-negativo; adler32 idem\n- deflate / compress / zlib -> comprimir — formato zlib RFC 1950 nível 6; descomprimir devolve Resultado com ErroDeCompressão\n- inflate / decompress / unzip -> descomprimir — teto de 256 MiB contra bomba de descompressão\n- png / encode png / save png -> para_png — Imagem.para_png() -> Octetos, 8 bits RGBA, filtro nenhum; escrever com EscritaDeArquivos\n- read file / readFile -> ler_texto — LeituraDeArquivos.ler_texto, caminho relativo restrito\n- write file / writeFile -> escrever_texto — EscritaDeArquivos.escrever_texto; escrever_octetos para binário/PNG\n- random float / random() -> flutuante — Aleatório.flutuante() em [0,1) determinístico da semente\n- bitwise and / & -> e_bits — bits de Inteiro são métodos, sem operador novo: e_bits, ou_bits, ou_exclusivo, inverter_bits\n- shift left / << -> deslocar_esquerda — deslocar_direita é aritmético; fora de 0-63 é definido\n- hex / to hex -> para_hexadecimal — Cor.para_hexadecimal #RRGGBBAA; Octetos.para_hexadecimal minúsculo sem prefixo\n- big-endian / byte order -> maior_primeiro — maior_primeiro verdadeiro = octeto mais significativo primeiro; falso = little-endian\n- length / magnitude / norm (vector) -> comprimento — Vetor.comprimento(); quantidade continua sendo o tamanho de coleção\n- angle / radians -> ângulo — ângulo sempre em radiano; grau não tem forma canônica\n- blend mode -> Mistura — modo fechado por construtor: normal/multiplicar/tela/sobrepor/luz_suave/adicionar/escurecer/clarear/diferença; nunca texto solto\n- blend -> misturar — Cor.misturar(fundo, modo, força) e Imagem.misturar(camada, modo, opacidade)\n- light / directional light -> Luz — Luz.direcional(direção, cor, intensidade); direção aponta da superfície para a luz\n- material / PBR material -> Material — Material.de(cor_base, rugosidade, metalicidade, relevo, iridescência)\n- shade / lighting -> sombrear — Cor.sombrear(normal, vista, luz, material): difusa, especular, Fresnel, iridescência\n- canvas builder / batch drawing -> MontadorDeImagem; jogo de coleta: Jogo.coleta + Interação.jogo (7.19) — montador mutável local: pinta no lugar, congelar() entrega Imagem; desenho devolve Unidade\n- freeze / build -> congelar — MontadorDeImagem.congelar() copia uma vez e entrega Imagem imutável\n- blur -> desfocar — Imagem.desfocar(raio): caixa separável pré-multiplicada, borda presa\n- glow / bloom -> brilho — Imagem.brilho(raio, força): soma cópia desfocada pesada pela luminância\n- tone mapping -> mapear_tom — Imagem.mapear_tom(exposição, contraste, saturação) fílmico\n- vignette -> vinheta — Imagem.vinheta(força, suavidade) por distância ao centro\n- fog / atmospheric perspective -> névoa — Imagem.névoa(cor, força, base): véu em passo suave até o chão\n- bump mapping -> iluminar_relevo — Imagem.iluminar_relevo(ruído, escala, força, luz): normal do gradiente do ruído\n- noise texture -> textura_ruído — Imagem.textura_ruído com fbm_torcido entre duas cores pelo modo\n- luminance -> luminância — Cor.luminância() Rec. 709 sobre canal normalizado\n- iridescence -> iridescente — Cor.iridescente(parte, força): paleta cíclica; no sombrear pesa pelo Fresnel\n- domain warping -> fbm_torcido — Ruído.fbm_torcido(x, y, oitavas, torção) determinístico\n- ridged noise -> crista — Ruído.crista em [-1,1]; turbulência é |fbm| mapeado\n- foreign function interface / FFI -> a intérprete — categoria: negociação; não é tradutor de palavra: conhece a língua estrangeira e a Aprumo e traz o sentido (exceção vira Resultado, nulo vira Nenhum, mutação vira versão nova)\n- dynamic library / shared library -> BibliotecaEstrangeira — aberta só pela capacidade Estrangeiras, pelo nome simples exato; restritas_a estreita e compõe interseção\n- symbol / exported function -> declarar — biblioteca.declarar(nome, assinatura em português) devolve FunçãoEstrangeira ou ErroEstrangeiro.SímboloNãoEncontrado\n- function signature / prototype -> assinatura — declarada em português como texto: inteiro32(ponteiro,texto); até 8 parâmetros, sem retorno octetos\n- handle -> bilhete — posse na fronteira: fechar() sobe a geração e função/ponteiro/célula velhos são BilheteVencido sem tocar a biblioteca fechada\n- null pointer -> Nenhum — retorno ponteiro nulo volta nulo e como_ponteiro() devolve Nenhum, com caso cobrado; nulo nunca solto na Aprumo\n- out parameter -> célula — ValorEstrangeiro.célula() é o lugar de saída; conteúdo() lê a versão nova depois da negociação\n- buffer -> memória — ValorEstrangeiro.memória(n) zerado; mutação estrangeira mora nele e a leitura devolve cópia nossa\n- struct layout / field offset -> planta estrangeira — deslocamento e tamanho declarados pela intérprete com procedência de cabeçalho/versão/plataforma; planta errada pode quebrar o processo e não vira Resultado\n- calling convention / ABI -> assinatura declarada — a ponte chama pela convenção da plataforma (libffi no nativo); assinatura mentida é fronteira insegura nomeada\n- callback -> fora nomeado — callback estrangeiro não entrou na fatia 17; contorção é cliente extern "C" sem callback\n- variadic function -> fora nomeado — variádica não entrou; declare a forma fixa que a negociação usa\n- exception (foreign) -> Resultado — estado/exceção estrangeira traduz para Resultado na intérprete; exceção C++ atravessando a fronteira está fora nomeado\n- wrapper / binding -> intérprete — módulo legível em Aprumo por cliente estrangeiro, com API em português; chamar mora dentro dele\n- enhance / sharpen / blur (image filter) -> efeito pronto — produto negociado: GraphicsMagick entrega realce/nitidez/desfoque/relevo/óleo/carvão; cena, cor, ordem e força são decisão da Aprumo\n- scene -> Cena — cena imutável como dado: fundo, formas e luzes; com_forma/com_luz devolvem cena nova\n- render / ray tracing -> Cena.renderizar — traçador de raios próprio: raio primário, sombra por raio e rebote de reflexo até dois saltos, amostras determinísticas\n- camera / field of view -> Câmera.de — posição, olhar_para, cima e campo_visão vertical em radianos preso a [0,05; 2,8]\n- geometry / solid -> Forma — sólido fechado por construtor; forma inválida nunca é acertada pelo raio\n- sphere -> Forma.esfera — centro, raio e superfície\n- ellipsoid -> Forma.elipsoide — centro, raios por eixo e superfície; copa e corpo nascem daqui\n- box -> Forma.caixa — caixa alinhada aos eixos: centro e meias-medidas\n- plane / ground plane -> Forma.plano — plano infinito por ponto e normal; chão da cena\n- cylinder -> Forma.cilindro — cilindro finito com tampas: base, eixo, raio e altura; tronco da árvore\n- triangle / mesh face -> Forma.triângulo — triângulo avulso; malha de triângulos é Forma.malha (fatia 19), malha importada de arquivo fora nomeado\n- texture (procedural) -> Textura — textura procedural fechada: lisa, xadrez, listras, ruído com semente, pontos; sem imagem externa\n- surface / shader -> Superfície — material + textura; albedo é cor da textura multiplicada pela cor_base do material\n- bump mapping / normal perturbation -> Material.relevo — gradiente do ruído perturba a normal antes de sombrear; casca de laranja e de árvore\n- point light -> Luz3.pontual — atenua com intensidade/(1+0,05·d²)\n- directional light (3D) -> Luz3.direcional — direção da superfície para a luz, sem atenuação\n- ambient light -> Luz3.ambiente — soma sem direção, além da base fixa de 5% do albedo\n- shadow ray / cast shadow -> sombra projetada — raio do ponto para cada luz; forma no caminho apaga difusa, especular e iridescência daquela luz\n- reflection bounce -> rebote de reflexo — raio refletido traçado de novo até dois saltos, peso de Fresnel, rugosidade e metalicidade\n- albedo / diffuse color -> albedo — cor da textura × cor_base do material, canal a canal\n- vector3 / point3 -> Vetor3 / Ponto3 — deslocamento e posição no espaço são tipos distintos; ponto menos ponto é vetor\n- mesh -> Forma.malha — vértices Lista<Ponto3> e triângulos Lista<Inteiro> de três em três, anti-horário visto de fora; índice inválido ou degenerado é ignorado\n- vertex / index buffer -> vértices / triângulos — dado explícito da malha: posição por vértice, face por índice; sem UV nesta fatia\n- smooth normal / vertex normal -> normal suave — calculada da própria malha na construção, média das faces ponderada pela área, interpolada no triângulo\n- winding order -> ordem anti-horária de fora — é a ordem dos índices que aponta a normal para fora; invertida sombreia como lado de dentro, sem correção silenciosa\n- group / object / prefab -> Forma.grupo — objeto reutilizável definido uma vez: várias formas e malhas como um valor só\n- instance / transform (position rotation scale) -> Forma.transformada — instância consistente do objeto: posição, rotação em radianos x depois y depois z, escala por eixo; escala zero ou não-finita nunca acerta\n- latent space / weights (generative model) -> saber latente nos pesos — o gerador sabe o detalhe de forma estatística nos pesos, não como código legível; traduzir é tornar explícito como dado na Aprumo\n- transmission / refraction (glass) -> Material.vidro / transmissão — o raio atravessa dobrando pela lei de Snell, índice 1,5, misturado pelo Fresnel\n- subsurface scattering (skin) -> Material.pele / subsuperfície — difusa abraça além do terminador e luz de trás vaza pela borda\n- anisotropy (hair, brushed metal) -> Material.cabelo / anisotropia — brilho estica ao longo da tangente, não ponto redondo\n- fabric / cloth material -> Material.tecido — fosco, relevo alto, subsuperfície leve\n- worn metal / roughness map look -> Material.metal_gasto — metal com rugosidade e relevo de desgaste\n- physical material / PBR material -> Material.físico — rugosidade, metalicidade, relevo, iridescência, transmissão, subsuperfície e anisotropia como dado\n- area light / soft shadow -> Luz3.área — janela com raio; sombra suave pela fração visível amostrada em seis pontos determinísticos\n- depth of field / aperture / focal distance -> Câmera.fotográfica — abertura e foco: amostras no disco da lente convergem no plano de foco\n- overlay / composite layer -> Imagem.sobrepor — camada com deslocamento e opacidade sobre o render\n- text rendering / bitmap font -> Imagem.texto — fonte 5x7 embutida como dado para ficha miúda; título com arquivo usa Imagem.texto_fonte (fatia 22), sem arquivo Imagem.texto_vetorial (fatia 21)\n- bounding sphere (acceleration) -> esfera envolvente — malha, grupo e transformada cortam o raio antes de testar cada triângulo\n- video / movie -> Vídeo — quadros + ritmo como dado, ritmo preso em 1-60\n- frame -> quadro — imagem de um instante; cena é função do tempo\n- frame rate / fps -> quadros_por_segundo — ritmo do vídeo como dado declarado\n- animation / animate -> animação por tempo — quadro calculado de t: posição, rotação, escala, luz e câmera\n- easing / ease in-out -> suavizar — parte.suavizar() é suavização cúbica presa em 0-1\n- GIF encoding -> Vídeo.para_gif — GIF89a nosso: paleta adaptativa de 255 cores + índice transparente, diferença entre quadros recortada na caixa do que mudou, pontilhamento, LZW próprio\n- dithering (Floyd-Steinberg) -> pontilhamento — erro de cor distribuído aos vizinhos, determinístico\n- loop (video) -> laço infinito — GIF repete sem fim pelo bloco NETSCAPE\n- motion blur -> borrão de movimento — fora nomeado: contorno é subquadros misturados\n- keyframe / timeline -> quadro-chave / linha do tempo — fora nomeado nesta fatia; tempo é número do programa\n- vector font / stroke font -> Imagem.texto_vetorial — fonte de traços como dado da linguagem, acento pt-BR desenhado; (texto, x, y, tamanho, peso, espaçamento, cor), y é o topo da caixa alta\n- measure text / text width -> Imagem.largura_texto_vetorial — método do tipo: largura total com espaçamento, para centrar antes de desenhar\n- font weight / bold -> peso — em texto_vetorial é espessura do traço como fração do tamanho (0,13 normal, 0,20 pesado); em Fonte o peso é o arquivo (Archivo 400/700/900 são três valores)\n- letter-spacing / tracking -> espaçamento — acréscimo entre glifos em pontos em texto_vetorial, pode ser negativo\n- antialiasing / coverage -> cobertura suave — texto vetorial, arredondado e cartão por distância; texto_fonte por superamostragem 4x4 com máscara de subamostras\n- ease-in -> suavizar_entrada — parte ao cubo, presa em 0-1: começa devagar\n- ease-out -> suavizar_saída — 1-(1-parte) ao cubo, presa em 0-1: termina devagar\n- ease-in-out (cubic) -> suavizar_entrada_saída — cúbica dos dois lados, presa em 0-1\n- linear gradient (vertical) -> Imagem.gradiente_vertical — preenche a imagem de cima para baixo compondo sobre o fundo; gradiente_retângulo faz num retângulo\n- rounded rectangle / border-radius -> Imagem.retângulo_arredondado — forma pela distância com sinal, raio preso à metade do menor lado\n- card / drop shadow / box-shadow -> Imagem.cartão — arredondado com sombra suave deslocada para baixo; alfa da cor da sombra manda\n- crossfade / dissolve transition -> Imagem.transicionar — mistura cruzada ponto a ponto com parte presa em 0-1; fora da outra vale transparente\n- adaptive palette / median cut quantization -> paleta adaptativa — 255 cores por corte mediano determinístico sobre amostra dos quadros no para_gif, índice 255 reservado ao transparente, substituindo o cubo fixo 3-3-2\n- frame differencing / disposal method -> diferença entre quadros (partes do Vídeo e recorte do GIF, 7.13) — só o recorte do que mudou fica guardado; fundo parado não acumula\n- font / typeface -> Fonte — fonte TTF validada como valor; octetos como dado, arquivo lido pela capacidade (fatia 22, seção 7.15)\n- load font / font file / TrueType / TTF -> Fonte.de — Fonte.de(octetos) -> Resultado<Fonte, ErroDeFonte>; parser nosso cmap formato 4 e glyf simples/composto, validação inteira na carga\n- outline font / filled glyph / text with font -> Imagem.texto_fonte — (fonte, texto, x, y, tamanho, cor); (x, y) é a origem da linha de base, tamanho é o corpo (em) em pontos; montador tem o mesmo comando devolvendo Unidade\n- measure text with font / advance width -> Fonte.largura — fonte.largura(texto, tamanho) soma avanços de hmtx vezes a escala, para centrar antes de desenhar\n- baseline -> linha de base — y de texto_fonte é a linha de base, não o topo da caixa alta como em texto_vetorial\n- ascender / descender / line height -> Fonte.ascendente / Fonte.descendente / Fonte.altura_linha — métricas do hhea em pontos no tamanho dado; descendente é profundidade positiva abaixo da base\n- units per em / em size / font size -> Fonte.unidades_por_em / tamanho — escala do desenho é tamanho dividido por unidades_por_em\n- glyph / composite glyph -> glifo / glifo composto — composto monta componente com escala, matriz 2x2, encaixe por ponto e métrica emprestada; quantidade em fonte.quantidade_glifos()\n- .notdef / missing glyph / tofu -> glifo 0 — código sem mapa usa o .notdef da própria fonte com o avanço dele; na Archivo é vazio, avança e não pinta\n- kerning / hinting / shaping / ligature -> fora nomeado (7.15) — avanço é só o de hmtx; sem ajuste de par, sem ajuste à grade e sem modelagem de texto; acento pré-composto é glifo do arquivo\n- CFF / OpenType OTTO / variable font / font collection -> ErroDeFonte.FormatoNãoAceito — contorno cúbico, coleção ttcf e cmap sem formato 4 são erro nomeado na carga, nunca quebra\n- web page / page -> Página — página web como dado imutável; HTML/CSS/JS são saída gerada (7.16)\n- element / DOM node -> Elemento — construtor fechado: cabeçalho, navegação, seção, cartão, formulário; sem HTML solto\n- stylesheet / style declarations -> Estilo — declarações como dado seguro; fora da forma segura é descartada na geração\n- event listener / click handler -> Interação — comportamento fechado por construtor; sem JavaScript livre\n- header -> Elemento.cabeçalho\n- nav / navigation -> Elemento.navegação — com aria-label gerado\n- main -> Elemento.conteúdo_principal — um por página, por desenho do programa\n- section -> Elemento.seção — identificador + filhos\n- footer -> Elemento.rodapé\n- heading / h1-h6 -> Elemento.título — nível preso em 1-6\n- paragraph -> Elemento.parágrafo — texto escapado na geração\n- link / anchor / href -> Elemento.ligação — destino perigoso vira #\n- button -> Elemento.botão — texto + identificador para a Interação\n- image / img / alt text -> Elemento.imagem — alternativo obrigatório por assinatura\n- list / ul / li -> Elemento.lista\n- card / article -> Elemento.cartão — article com título e texto\n- form -> Elemento.formulário\n- input / form field / label -> Elemento.campo — rótulo ligado por for/id; tipo em português (correio, senha, número)\n- textarea -> Elemento.área_de_texto\n- class / className -> com_classe — devolve Elemento novo; classe só com letra, dígito, hífen, sublinhado\n- id / identifier -> com_identificador\n- inline style -> Elemento.com_estilo — estilo como dado no elemento\n- CSS rule / selector -> Página.com_estilo — classe + Estilo viram regra na folha gerada\n- theme / color scheme / dark mode -> Página.com_tema / Interação.alternar_tema — tema é Cor da casa; alternar troca data-tema claro/escuro\n- responsive design / media query -> folha gerada responsiva — grade auto-fit, clamp e @media de tela estreita nascem na para_css; consulta nomeada pelo programa é fatia futura\n- flexbox / grid layout -> cabeçalho flexível / classe grade — layout da folha gerada; eixo nomeado em português é fatia futura\n- toggle class -> Interação.alternar_classe — com aria-expanded\n- counter -> Interação.contador\n- submit handler / preventDefault -> Interação.mostrar_mensagem — mensagem sem recarregar, role=status\n- live filter / search filter -> Interação.filtrar_lista — filtra li ao digitar\n- render to HTML / innerHTML -> para_html — gera documento inteiro escapado; innerHTML solto não existe\n- fetch / HTTP request -> fora nomeado (7.16) — rede no navegador não entrou; Rede é capacidade do hospedeiro, servidor é Servidor/ServiçoDeRede (7.18)\n- server / routes -> Servidor (capacidade) + ServiçoDeRede/RotaDoServiço — rota/pedido/resposta como dado; rotear puro, soquete só pela capacidade (7.18)\n- JSON -> para_json / Tipo.de_json(texto) — dado tipado pelo registro/variante declarado; analisar devolve o tipo ou ErroDeDado com caminho, nunca mapa solto (7.17)\n- XML -> para_xml / Tipo.de_xml(texto) — árvore tipada pelo esquema; DOCTYPE recusado, lógico verdadeiro/falso (7.17)\n- YAML / config file -> para_yaml / Tipo.de_yaml(texto) — subconjunto seguro; esquema decide o escalar, on/sim não viram lógico; âncora/etiqueta fora nomeados (7.17)\n- GraphQL query / schema -> Consulta + consultar/consultar_texto — seleção conferida contra registro/variante; esquema é o tipo declarado, resposta JSON só com o pedido (7.17)\n- goroutine / channel / actor / process -> escopo/dispare (reservado) — concorrência estruturada já reservada; canal/processo nomeado em português é a fatia\n- ownership / borrowing / lifetime -> posse (proposto) — Aprumo é imutável por padrão; posse explícita só onde houver recurso/mutação local\n- trait / interface / protocol -> capacidade declarada (proposto) — contrato nomeado sem herança; registro continua só dado\n- async / await / promise / future -> aguarde (reservado) — sem coloração assíncrona: tarefa mora no escopo\n- stream / observable -> fluxo (proposto) — sequência no tempo com cancelamento dentro do escopo\n- generics / type parameters -> fora nomeado (seção 13) — genérico do usuário além do núcleo continua fora por decisão\n- macro / metaprogramming -> (não existe) — recusado pelo desenho; gerador de código é ferramenta, não macro\n- exception -> (não existe) — já traduzido: erro esperado é Resultado\n- code block / pre -> Elemento.código — bloco de código escapado como dado (7.16)\n- video element -> Elemento.vídeo — vídeo com controles, origem conferida (7.16)\n- serialize / encode / marshal -> para_json/para_xml/para_yaml — codifica pelo tipo declarado; Flutuante não finito é ErroDeDado.NãoRepresentável\n- deserialize / decode / unmarshal / parse JSON -> Tipo.de_json/de_xml/de_yaml — devolve Resultado<Tipo, ErroDeDado>; campo ausente/desconhecido/repetido nomeado com caminho\n- field selection / selection set -> Consulta.campo/campo_com — seleção como dado fechado; subseleção obrigatória em campo composto\n- alias (GraphQL) -> apelido: campo — na sintaxe da consulta; campo repetido sem apelido recusa\n- inline fragment / union fragment -> ... quando Construtor { ... } — fragmento sobre variante, conferido contra os construtores do tipo\n- query variables -> consultar_com_variáveis — variável $nome só Inteiro (limite/deslocamento), entregue como Mapa<Texto, Inteiro>\n- __typename / introspection -> __tipo — nome do tipo registro/variante; introspecção além disso fora nomeada\n- request / HTTP request object -> PedidoDoServiço — método em português (obter/enviar/...), caminho, corpo, consulta, cabeçalho, parâmetro\n- response / HTTP response -> RespostaDoServiço — estado/corpo/tipo de conteúdo como dado; construtores json/texto/página/erro\n- route / endpoint / handler registration -> RotaDoServiço.obter/enviar/substituir/apagar/corrigir — GET/POST/PUT/DELETE/PATCH viram verbo português; :nome captura parâmetro\n- router / dispatch -> ServiçoDeRede.atender — roteamento puro e testável sem soquete; 404/405/500 JSON da casa\n- listen / serve / bind port -> Servidor.servir/servir_uma — capacidade: só hospedeiro entrega a real; falso só em teste; 127.0.0.1 nesta fatia\n- session / cookie -> fora nomeado (7.18) — sessão como valor com dono é fatia futura; nada de global\n- path parameter / route param -> pedido.parâmetro(nome) — segmento :nome do modelo de caminho\n- query string parameter -> pedido.consulta(nome) — consulta ?nome=valor como Mapa<Texto, Texto>\n- game (playable) -> Jogo.coleta e Jogo.labirinto (gêneros fechados, 7.19/7.20) — jogo é dado sobre a página; JS gerado, nunca escrito à mão\n- game loop / requestAnimationFrame -> laço gerado por Interação.jogo — passo de tempo limitado; lógica Aprumo no navegador espera WASM\n- keyboard input -> controles gerados do jogo (setas/WASD, P pausa, R reinicia) — sem ouvinte solto fora de Interação\n- score / timer (game) -> placar e mensagem nomeados em Interação.jogo — estado também em dataset da tela\n- pause / restart (game) -> P pausa, R reinicia, gerado por Interação.jogo — partida reproduzível: primeiro alvo fixo, demais de semente fixa\n- sprite / physics engine -> figura pré-desenhada gerada no labirinto (7.20), recortada pela profundidade; física fora nomeada — inimigo e objeto são desenho gerado ordenado por distância; sem motor de física\n- video builder / frame accumulator -> MontadorDeVídeo (Vídeo.montador + acrescentar + congelar) — fundo congelado, camada móvel compõe, só a diferença guarda\n- parallel rendering / multicore -> Vídeo.renderizar(quantidade, ritmo, quadro) — quadro é função pura do índice; hospedeiro paraleliza nos núcleos, resultado idêntico\n- static background / cached layer -> fundo congelado do MontadorDeVídeo — princípio do MontadorDeImagem/congelar() aplicado ao vídeo\n- first-person shooter / FPS -> Jogo.labirinto (primeira pessoa como dado, 7.20) — mapa em português linha a linha; raio por coluna gerado, fase e arte de quem escreve\n- raycasting -> raio por coluna gerado por Interação.jogo — DDA sobre a grade do mapa, textura procedural 64x64 amostrada por coluna, chão/teto projetados, névoa\n- level map / tile map (game) -> mapa: Lista<Texto> de Jogo.labirinto — # pedra, % metal, & pedra escura, J jogador, I inimigo, C chave, P porta, S saída, M munição, V vida\n- health / ammo / key / door (game) -> vida, munição, chave e porta no estado gerado — placar nomeado e dataset da tela; porta só abre com a chave\n- touch controls (game) -> botões de toque gerados sobre a tela — mover, virar, atirar e usar no celular, sem ouvinte solto fora de Interação\n- desktop pet / virtual pet -> Pet.corvo(nome, tamanho) (7.21) — janela transparente sempre no topo; personagem e frases de quem escreve\n- spiking neural network (SNN) -> Cérebro.pulsado(neurônios, semente) — integração e disparo com vazamento; canais nomeados em português\n- leaky integrate-and-fire neuron -> Cérebro.estimular(canal, força) — dispara ao cruzar o limiar e volta ao repouso\n- emotion engine / mood -> Cérebro.emoção() — feliz, contente, curioso, observando, bravo, triste, assustado, dormindo\n- reinforcement / reward learning -> Cérebro.aprender(recompensa) — carinho reforça pesos; consequência enfraquece\n- always on top / overlay window -> programa gerado por Pet.para_c() — transparente, sem moldura, formato do pet\n- window geometry / title bar landing -> Plataforma.de(x, y, largura) — só geometria; nunca título nem conteúdo\n- idle time -> ambiente do programa gerado — privacidade: cursor, ociosidade e nome do processo; nada sai da máquina\n- system tray -> menu da bandeja no programa gerado (Windows) — no Linux/X11 o menu do pet cobre, nomeado\n- panic hotkey / kill switch -> Ctrl+Alt+Shift+B no programa gerado — desliga na hora e fica desligado até religar\n- persistent memory (pet) -> Cérebro.para_texto() / Cérebro.de_texto(texto) — pesos e contadores em arquivo local; escrever é capacidade\n- physics body / gravity / bounce -> Corpo.passo(segundos, gravidade, chão, plataformas) — puro e testável na língua\n- overlay permission / draw over other apps -> programa gerado por Pet.para_android() — explicada em português na tela de controle antes de pedir; só para a carinha aparecer por cima\n- foreground service (pet) -> notificação do programa gerado por Pet.para_android() — ações travessura, dormir e desligar (pânico) na notificação\n- mobile desktop pet / screen pet app -> Pet.para_android() — aplicativo Android completo gerado; carinho por vaivém do dedo, memória só no aparelho, sem rede\n- time-travel database -> BancoVersionado — ler qualquer versão antiga pelo caminho de pais\n- versioned database / branching database -> BancoVersionado.gravar(pai, chave, valor, mensagem) — cada gravação é ramo imutável a partir do pai, só a diferença\n- snapshot -> BancoVersionado.instantâneo(versão) — mapa materializado daquela versão\n- branch (version) -> versão filha de um pai — ramo isolado: gravar a partir de versão antiga não toca as outras\n- commit -> gravar com mensagem — mensagem mora na versão, histórico devolve o caminho\n- stateful service / state handler -> ServiçoDeRede.com_banco(banco, tratador) — tratador puro devolve RespostaDoBanco; hospedeiro troca a referência\n- merge (branches) -> não existe nesta fatia — fusão de ramos divergentes fora nomeada, sem chute\n- sandbox -> CaixaDeAreia — política como dado: nasce fechada, hospedeiro abre nome a nome\n- Model Context Protocol / MCP -> aprumo mcp — servidor MCP por stdio com ferramentas em português\n- tool calling -> executar_aprumo / verificar_aprumo / contexto_aprumo — ferramentas do servidor MCP da caixa\n- capability-based security -> manifesto da assinatura conferido contra a concessão — sem concessão, a capacidade fisicamente não chega ao script\n- allowlist (capabilities) -> CaixaDeAreia.permitir(nome) — abrir nome a nome; Estrangeiras e Servidor nunca entram\n- timeout (sandbox) -> APR702 tempo esgotado na caixa — laço sem fim termina nomeado, sem travar o servidor\n- boolean operation -> Jogo.labirinto_realista técnica operacao-booleana (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- bevel -> Jogo.labirinto_realista técnica chanfro (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- modular kit -> Jogo.labirinto_realista técnica kit-modular (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- triplanar mapping -> Jogo.labirinto_realista técnica projecao-triplanar (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- displacement mapping -> Jogo.labirinto_realista técnica deslocamento (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- set dressing -> Jogo.labirinto_realista técnica ambientacao (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- path tracing -> Jogo.labirinto_realista técnica tracado-de-caminhos (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- denoiser -> Jogo.labirinto_realista técnica reducao-de-ruido (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- airborne dust -> Jogo.labirinto_realista técnica poeira-em-suspensao (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- anisotropy -> Jogo.labirinto_realista técnica anisotropia (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- edge wear -> Jogo.labirinto_realista técnica desgaste-de-borda (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- holographic sight -> Jogo.labirinto_realista técnica mira-holografica (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- spring recoil -> Jogo.labirinto_realista técnica recuo-por-mola (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- dynamic light -> Jogo.labirinto_realista técnica luz-dinamica (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- rigid body -> Jogo.labirinto_realista técnica corpo-rigido (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- fluid simulation -> Jogo.labirinto_realista técnica simulacao-de-fluidos (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- heat haze -> Jogo.labirinto_realista técnica distorcao-de-calor (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- parallax mapping -> Jogo.labirinto_realista técnica paralaxe (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- ricochet -> Jogo.labirinto_realista técnica ricochete (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- Voronoi fracture -> Jogo.labirinto_realista técnica fratura-de-voronoi (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- procedural destruction -> Jogo.labirinto_realista técnica destruicao-procedural (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- auto exposure -> Jogo.labirinto_realista técnica exposicao-automatica (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- anamorphic flare -> Jogo.labirinto_realista técnica flare-anamorfico (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- film grain -> Jogo.labirinto_realista técnica grao-de-filme (7.24) — técnica nomeada como dado em português, mecanismo no construtor nosso\n- instancing -> Jogo.labirinto_realista técnica instanciamento (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- ray marching -> Jogo.labirinto_realista técnica marcha-de-raios (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- occlusion shadow -> Jogo.labirinto_realista técnica sombra-por-oclusao (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- camera shake -> Jogo.labirinto_realista técnica tremor-de-camera (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- procedural vegetation -> Jogo.labirinto_realista técnica vegetacao-procedural (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- volumetric light shaft -> Jogo.labirinto_realista técnica feixe-volumetrico (7.24) — truque nomeado do reel three.js trazido como mecanismo\n- sound -> Som (7.25) — valor imutável mono 44100 Hz\n- oscillator -> Som.tom (7.25) — forma nomeada em português\n- sine wave -> Som.tom forma senoidal (7.25)\n- square wave -> Som.tom forma quadrada (7.25)\n- sawtooth wave -> Som.tom forma serra (7.25)\n- note -> Som.nota (7.25) — dó ré mi fá sol lá si, oitava, pausa\n- melody -> Som.melodia (7.25) — uma nota por batida, andamento em bpm\n- noise -> Som.ruído (7.25) — rosa determinístico com semente\n- granular synthesis -> Som.grãos (7.25) — partículas sonoras pentatônicas\n- particle engine -> Som.grãos (7.25) — grão é partícula com janela e altura\n- envelope ADSR -> Som.com_envelope (7.25) — ataque, decaimento, sustentação, soltura\n- low-pass filter -> Som.com_filtro_passa_baixas (7.25) — um polo, corte em Hz\n- high-pass filter -> Som.com_filtro_passa_altas (7.25) — um polo, corte em Hz\n- echo delay -> Som.com_eco (7.25) — atraso e retorno nomeados\n- reverb -> Som.com_reverberação (7.25) — rede de pentes, mistura 0 a 1\n- mix down -> Som.misturar (7.25) — soma amostra a amostra\n- normalize audio -> Som.normalizar (7.25) — pico alvo 0,89\n- wav file -> Som.para_wav (7.25) — PCM 16 bits codificado pela língua\n- waveform -> Som.para_svg (7.25) — forma de onda como dado\n- audio player -> Elemento.áudio (7.25) — player na página como dado\n'
# --- fim do contexto embutido ---

def gerar_contexto(camada="completo"):
    """Contexto em camadas (fatia 1 do plano de 01/01/2027).

    completo (padrão, idêntico ao histórico) | nucleo (regras,
    gramática, palavras-chave, literais, tipos, erros) | biblioteca
    (assinaturas; biblioteca:<Domínio> filtra pelo dono, ex.
    biblioteca:Texto) | correspondencia (EN->Aprumo). Núcleo sempre;
    biblioteca/correspondência sob demanda — 71% do completo é isso.
    """
    if camada in ("completo", None):
        return CONTEXTO_EMBUTIDO
    secoes, titulo = [], None
    for linha in CONTEXTO_EMBUTIDO.split("\n"):
        if linha.startswith("## "):
            titulo = linha[3:]
            secoes.append((titulo, [linha]))
        elif titulo is None:
            if not secoes: secoes.append(("", []))
            secoes[0][1].append(linha)
        else:
            secoes[-1][1].append(linha)
    def junta(nomes):
        out = list(secoes[0][1])
        for nome, linhas in secoes[1:]:
            if any(nome.startswith(n) for n in nomes):
                out += linhas
        return "\n".join(out).rstrip() + "\n"
    if camada in ("nucleo", "núcleo"):
        return junta(("Regras", "Exemplos canônicos", "Gramática",
                      "Palavras-chave",
                      "Literais", "Tipos do núcleo",
                      "Catálogo de erros"))
    if camada.startswith(("cabecalho:", "cabeçalho:", "selos:",
                            "resolver:", "resolver-selos:")):
        # Cabeçalho só de selos (Caio, 01/01/2027): no início do
        # código/pedido vão só os selos das requisições; a
        # ferramenta resolve cada selo para o bloco verificado no
        # momento do uso. Selo = sha256(fontes + bloco + conteúdo)
        # [:12]: fonte mudou, conteúdo/selo das fontes muda e o
        # selo velho vence (APR202), nunca resolve conteúdo novo
        # em silêncio. `contexto cabecalho:bloco:base,bloco:...`
        # emite só os selos; `contexto resolver:<hex>,<hex>`
        # devolve os blocos conferidos, na ordem pedida.
        import hashlib
        def selo_bloco(bloco, conteudo):
            bruto = f"{CONTEXTO_SELO}\n{bloco}\n{conteudo}"
            return hashlib.sha256(bruto.encode()).hexdigest()[:12]
        if camada.startswith(("cabecalho:", "cabeçalho:", "selos:")):
            blocos = [b.strip() for b in
                      camada.split(":", 1)[1].split(",") if b.strip()]
            selos = [selo_bloco(b, gerar_contexto(b)) for b in blocos]
            return (f"// selos Aprumo (fontes {CONTEXTO_SELO}): "
                    + ", ".join(selos) + "\n")
        pedidos = [s.strip() for s in
                   camada.split(":", 1)[1].split(",") if s.strip()]
        candidatos = ["bloco:base", "bloco:cabeca",
                      "bloco:exemplo-teste", "bloco:literais",
                      "bloco:exemplos"]
        candidatos += [f"bloco:exemplo-{s}" for s in
                       ("funcao", "se", "registro", "variante",
                        "resultado", "conta", "lista",
                        "laco-condicional", "texto", "capacidade",
                        "erro-nomeado")]
        donos = sorted({l.split(" ", 2)[1].split(".")[0].split("<")[0]
                        for l in gerar_contexto("biblioteca").split("\n")
                        if l.startswith(("função ", "tipo "))})
        candidatos += [f"bloco:assinaturas-{d}" for d in donos]
        indice = {}
        for bloco in candidatos:
            try:
                conteudo = gerar_contexto(bloco)
            except Diagnostico:
                continue
            indice[selo_bloco(bloco, conteudo)] = conteudo
        partes = []
        for selo in pedidos:
            if selo not in indice:
                raise Diagnostico(
                    "APR202", f"selo vencido ou desconhecido: {selo} "
                    "(a fonte mudou? peça um cabeçalho novo)",
                    1, 1, "", arquivo="aprumo contexto")
            partes.append(indice[selo].rstrip())
        return "\n\n".join(partes) + "\n"
    if camada.startswith("bloco:"):
        # Puxada preguiçosa por bloco de tarefa (Caio, 01/01/2027):
        # catálogo barato na abertura; cada bloco só é pedido no
        # momento exato do uso, em lote da tarefa — nunca o
        # contexto inteiro adiantado. bloco:catalogo lista os
        # blocos; bloco:cabeca, bloco:exemplo-<construção>,
        # bloco:literais, bloco:assinaturas-<Dono>, bloco:exemplos.
        nome = camada.split(":", 1)[1]
        cabeca = ("# Aprumo — cabeça densa\n"
                  "Português inteiro. Tipos: Inteiro, Decimal (19_90; "
                  "10% exato), Flutuante (2.0f), Texto, Lógico "
                  "(verdadeiro/falso), Lista<T>, Mapa<C,V>, "
                  "Opcional<T> (Algum/Nenhum), Resultado<T,E> "
                  "(Certo/Erro), Unidade. Sem nulo, sem conversão "
                  "implícita, sem sombreamento, nome não usado é "
                  "erro. Capacidade (arquivo, diário...) só como "
                  "parâmetro. Conta devolve número; resultado(conta) "
                  "confere. Operadores: + - * / % == != < <= > >= "
                  "e ou não. Campo registro.campo; lista por para "
                  "cada/métodos. Opcional abre só com caso: caso x "
                  "{ Algum(v) => v Nenhum => padrão }. resultado é "
                  "palavra-chave, nunca nome de variável. "
                  "Declarar: seja nome = valor (constante), "
                  "variável nome = valor (muda); nunca valor nome, "
                  "nunca nome: Tipo = valor solto.\n"
                  "Não existe: se sem senão, tipo X registro sem =, "
                  "último valor solto como retorno, método inventado "
                  "(dividir/tamanho), se como comando no laço, "
                  "ErroDeArquivo(\"…\") como construtor. Método só o "
                  "que a biblioteca assina; na dúvida, caso/se.\n")
        enxuto = gerar_contexto("tarefa:")
        exemplos = enxuto[enxuto.index("## Exemplos"):
                          enxuto.index("## Literais")]
        literais = enxuto[enxuto.index("## Literais"):]
        # pedaços de exemplo por construção (comentário // abre)
        pedacos, atual = {}, None
        slugs = [("// função:", "funcao"), ("// se é expressão", "se"),
                 ("// registro:", "registro"),
                 ("// variante", "variante"),
                 ("// Resultado:", "resultado"),
                 ("// conta conferida", "conta"),
                 ("// lista:", "lista"),
                 ("// laço com condição", "laco-condicional"),
                 ("// texto:", "texto"),
                 ("// capacidade", "capacidade"),
                 ("// erro nomeado", "erro-nomeado")]
        for linha in exemplos.split("\n"):
            if linha.startswith('teste "exemplos'):
                atual = None
            for marca, slug in slugs:
                if linha.startswith(marca):
                    atual = slug
                    pedacos[atual] = []
            if atual:
                pedacos[atual].append(linha)
        if nome in ("cabeca", "cabeça"):
            return cabeca
        if nome == "exemplo-teste":
            return ("// teste é bloco próprio, nunca função de teste:\n"
                    "teste \"nome\" {\n"
                    "  verifique dobro(3) == 6\n"
                    "}\n")
        if nome == "base":
            # abertura de sessão da puxada preguiçosa: o mínimo que
            # o modelo não sabe pedir (retorne, se/senão, forma do
            # teste) — medido em 01/01/2027: sem base, pass@1 0/6
            # com a função certa e o teste inventado.
            return (cabeca + "\n" +
                    "\n".join(pedacos["funcao"]).rstrip() + "\n\n" +
                    "\n".join(pedacos["se"]).rstrip() + "\n\n" +
                    gerar_contexto("bloco:exemplo-teste"))
        if nome == "literais":
            return literais.rstrip() + "\n"
        if nome == "exemplos":
            return exemplos.rstrip() + "\n"
        if nome.startswith("exemplo-"):
            slug = nome.split("-", 1)[1]
            if slug in pedacos:
                return "\n".join(pedacos[slug]).rstrip() + "\n"
        if nome.startswith("assinaturas-"):
            dono = nome.split("-", 1)[1]
            assinaturas = gerar_contexto(f"biblioteca:{dono}")
            linhas = [l for l in assinaturas.split("\n")
                      if l.startswith(("função ", "tipo ", "}"))
                      or (l[:1].isspace() and l.strip())]
            if linhas:
                return (f"## Assinaturas {dono}\n"
                        + "\n".join(linhas) + "\n")
        if nome in ("catalogo", "catálogo"):
            itens = [("bloco:base", "abertura de sessão: cabeça + "
                       "função + se/senão + forma do teste"),
                     ("bloco:cabeca", "tipos, operadores, o que não existe"),
                     ("bloco:exemplo-teste", "forma do bloco teste"),
                     ("bloco:literais", "formas de literal")]
            itens += [(f"bloco:exemplo-{s}", f"exemplo canônico: {s}")
                      for s in pedacos]
            itens += [("bloco:exemplos", "todos os exemplos (caro)"),
                      ("bloco:assinaturas-<Dono>",
                       "assinaturas só do dono pedido, ex. "
                       "bloco:assinaturas-Texto, -Lista, -Mapa, "
                       "-Decimal, -Inteiro, -LeituraDeArquivos")]
            out = ["# Aprumo — catálogo de blocos (peça só o bloco "
                   "da tarefa, no momento do uso; lote pequeno)"]
            for bloco, desc in itens:
                if "<" in bloco:
                    out.append(f"- {bloco} — {desc}")
                else:
                    tam = len(gerar_contexto(bloco).encode())
                    out.append(f"- {bloco} ({tam} B) — {desc}")
            return "\n".join(out) + "\n"
        raise Diagnostico("APR202", f"bloco desconhecido: {nome} "
                          "(veja bloco:catalogo)",
                          1, 1, "", arquivo="aprumo contexto")
    if camada == "enxuto" or camada.startswith("tarefa:"):
        # Contexto denso por tarefa (01/01/2027): exemplos canônicos
        # + literais + regras essenciais + só as assinaturas dos
        # domínios pedidos (tarefa:Texto,Lista). Sem regra de web,
        # jogo, estrangeiras nem catálogo de erros: quem escreve
        # função pequena não paga o resto da língua em tokens.
        dominios = ([d for d in camada.split(":", 1)[1].split(",") if d]
                    if ":" in camada else ["Texto", "Lista"])
        cabeca = ("# Aprumo — contexto enxuto por tarefa\n"
                  "Português inteiro. Tipos: Inteiro, Decimal (19_90; "
                  "10% exato), Flutuante (2.0f), Texto, Lógico "
                  "(verdadeiro/falso), Lista<T>, Mapa<C,V>, "
                  "Opcional<T> (Algum/Nenhum), Resultado<T,E> "
                  "(Certo/Erro), Unidade. Sem nulo, sem conversão "
                  "implícita, sem sombreamento, nome não usado é "
                  "erro. Capacidade (arquivo, diário...) só como "
                  "parâmetro. Conta devolve número; resultado(conta) "
                  "confere. Operadores: + - * / % == != < <= > >= "
                  "e ou não. Campo registro.campo; lista por para cada/métodos. "
                  "Opcional abre só com caso: caso x { Algum(v) => v "
                  "Nenhum => padrão }. resultado é palavra-chave, "
                  "nunca nome de variável.\n")
        texto = junta(("Exemplos canônicos", "Literais"))
        # troca o cabeçalho histórico pelo enxuto
        texto = cabeca + texto[texto.index("## Exemplos"):]
        for dominio in dominios:
            if dominio in ("Registro", "Variante"):
                continue
            assinaturas = gerar_contexto(f"biblioteca:{dominio}")
            linhas = [l for l in assinaturas.split("\n")
                      if l.startswith(("função ", "tipo ", "}"))
                      or (l[:1].isspace() and l.strip())]
            if linhas:
                texto += (f"\n## Assinaturas {dominio}\n"
                          + "\n".join(linhas) + "\n")
        return texto.rstrip() + "\n"
    if camada == "correspondencia" or camada == "correspondência":
        return junta(("Correspondência",))
    if (camada.startswith(("correspondencia:", "correspondência:",
                            "selo:", "assinatura:"))):
        # Puxada por selo (sugestão do Caio, 01/01/2027): precisa
        # de uma palavra/assinatura, puxa só ela pelo selo
        # verificado, sem carregar a correspondência/biblioteca
        # inteira no contexto. Selo da entrada = sha256 da linha
        # (12 hex); quem recebe confere recomputando. Índice é
        # derivado do contexto embutido selado pelas fontes.
        import hashlib
        def selo_de(linha):
            return hashlib.sha256(linha.encode()).hexdigest()[:12]
        selo_fontes = next((l.split(": ", 1)[1] for l in
                            CONTEXTO_EMBUTIDO.split("\n")
                            if l.startswith("Selo das fontes:")), "?")
        if camada.startswith("assinatura:"):
            alvo = camada.split(":", 1)[1]
            linhas = [l for l in CONTEXTO_EMBUTIDO.split("\n")
                      if l.startswith(("função ", "tipo "))
                      and l.split(" ", 2)[1].split("(")[0]
                      .split("<")[0] == alvo]
        else:
            entradas = [l for l in junta(("Correspondência",)).split("\n")
                        if l.startswith("- ")]
            if camada.startswith("selo:"):
                alvo = camada.split(":", 1)[1]
                linhas = [l for l in entradas if selo_de(l) == alvo]
            else:
                alvo = camada.split(":", 1)[1].lower()
                linhas = [l for l in entradas
                          if alvo in [t.strip().lower() for t in
                                      l[2:].split("->")[0].split("/")]]
        if not linhas:
            raise Diagnostico("APR202", f"sem entrada para {camada} "
                              "na correspondência/biblioteca selada",
                              1, 1, "", arquivo="aprumo contexto")
        out = [f"# Aprumo — entrada por selo (fontes {selo_fontes})"]
        out += [f"{l}\n  selo: {selo_de(l)}" for l in linhas]
        return "\n".join(out) + "\n"
    if camada in ("dominio:som", "domínio:som", "som"):
        donos = ("Som", "ErroDeSom", "Elemento")
        texto = junta(("Domínios", "Assinaturas da biblioteca"))
        linhas, mantem = [], False
        for l in texto.split("\n"):
            if l.startswith("## Assinaturas"):
                mantem = True
            elif l.startswith("- Som procedural"):
                mantem = True
            elif l.startswith("- "):
                mantem = False
            elif l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].split(".")[0].split("<")[0] in donos
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass
            elif l.startswith("## Domínios"):
                mantem = True
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    if camada in ("dominio:agente", "domínio:agente", "agente"):
        donos = ("CaixaDeAreia", "ErroDeAgente")
        texto = junta(("Domínios", "Assinaturas da biblioteca"))
        linhas, mantem = [], False
        for l in texto.split("\n"):
            if l.startswith("## Assinaturas"):
                mantem = True
            elif l.startswith("- Sandbox de agente"):
                mantem = True
            elif l.startswith("- "):
                mantem = False
            elif l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].split(".")[0].split("<")[0] in donos
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass
            elif l.startswith("## Domínios"):
                mantem = True
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    if camada in ("dominio:banco", "domínio:banco", "banco"):
        donos = ("BancoVersionado", "RespostaDoBanco",
                 "ErroDeBanco", "ServiçoDeRede")
        texto = junta(("Domínios", "Assinaturas da biblioteca"))
        linhas, mantem = [], False
        for l in texto.split("\n"):
            if l.startswith("## Assinaturas"):
                mantem = True
            elif l.startswith("- Banco versionado"):
                mantem = True
            elif l.startswith("- "):
                mantem = False
            elif l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].split(".")[0].split("<")[0] in donos
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass
            elif l.startswith("## Domínios"):
                mantem = True
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    if camada in ("dominio:pet", "domínio:pet", "pet"):
        donos = ("Pet", "Cérebro", "Corpo", "Plataforma")
        texto = junta(("Domínios", "Assinaturas da biblioteca"))
        linhas, mantem = [], False
        for l in texto.split("\n"):
            if l.startswith("## Assinaturas"):
                mantem = True
            elif l.startswith("- Pet de tela"):
                mantem = True
            elif l.startswith("- "):
                mantem = False
            elif l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].split(".")[0].split("<")[0] in donos
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass
            elif l.startswith("## Domínios"):
                mantem = True
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    if camada in ("dominio:arte", "domínio:arte", "arte"):
        donos = ("Imagem", "MontadorDeImagem", "Vídeo", "MontadorDeVídeo",
                 "Cena", "Forma", "Superfície", "Textura", "Material",
                 "Cor", "Luz", "Luz3", "Câmera", "Fonte", "Mistura",
                 "ErroDeFonte")
        texto = junta(("Domínio arte", "Assinaturas da biblioteca"))
        linhas, mantem = [], True
        for l in texto.split("\n"):
            if l.startswith("## Assinaturas"):
                mantem = True
            elif l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].split(".")[0].split("<")[0] in donos
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass
            elif l.startswith("## Domínio"):
                mantem = True
            else:
                # regras do domínio ficam; fora das assinaturas, mantém
                mantem = mantem or not l.startswith("função ")
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    if camada == "biblioteca" or camada.startswith("biblioteca:"):
        texto = junta(("Assinaturas da biblioteca",))
        if ":" not in camada:
            return texto
        dominio = camada.split(":", 1)[1]
        linhas, mantem = [], True
        for l in texto.split("\n"):
            if l.startswith(("função ", "tipo ")):
                mantem = l.split(" ", 2)[1].startswith(dominio)
            elif (l[:1].isspace() and l.strip()) or l.startswith("}"):
                pass  # continuação/fecho da assinatura anterior
            else:
                mantem = True
            if mantem:
                linhas.append(l)
        return "\n".join(linhas).rstrip() + "\n"
    raise Diagnostico("APR202", f"camada de contexto desconhecida: "
                      f"{camada} (use nucleo, dominio:arte, biblioteca[:Domínio], "
                      "correspondencia ou completo)", 1, 1, "",
                      arquivo="aprumo contexto")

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
  contexto [enxuto|tarefa:Domínio,...|nucleo|dominio:arte|dominio:pet|dominio:banco|dominio:agente|biblioteca[:Domínio]|correspondencia|completo]
  api        lista itens público com assinaturas
  mcp        servidor MCP (sandbox de agente) por stdio
             [--permitir Nome[:restrição]] [--tempo N]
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
    base = os.path.splitext(os.path.abspath(caminho))[0]
    executavel = os.path.abspath(saida) if saida else base
    caminho_c = executavel + ".c"
    try:
        codigo_c = gerador_c.gerar_c(
            modulo, perfil, os.path.basename(caminho_c))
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
    with open(caminho_c, "w", encoding="utf-8") as f:
        f.write(codigo_c)
    # mapa de origem: linha do C gerado -> linha Aprumo
    caminho_mapa = caminho_c + ".mapa-de-origem.json"
    with open(caminho_mapa, "w", encoding="utf-8") as f:
        json.dump(gerador_c.mapa_de_origem(
            codigo_c, caminho, caminho_c), f,
            ensure_ascii=False, indent=2)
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
                          "mapa_de_origem": caminho_mapa,
                          "executável": executavel, "perfil": perfil,
                          "manifesto": modulo.manifesto},
                         ensure_ascii=False, indent=2))
    else:
        _imprime_avisos(modulo)
        print(f"compilado: {executavel} (C em {caminho_c}, "
              f"mapa de origem em {caminho_mapa})")
    return 0

# ---------------- projeto 3 (7.23): sandbox MCP ----------------
# Servidor MCP (Model Context Protocol) por stdio: JSON-RPC 2.0,
# uma mensagem por linha. Compatível com o handshake initialize
# (revisões até 2025-11-25) e com server/discover + _meta da
# revisão 2026-07-28. A segurança não mora no protocolo: mora no
# manifesto de capacidades da assinatura, conferido contra a
# política do hospedeiro ANTES de executar, em processo filho com
# teto de tempo, memória e saída, ambiente limpo e pasta
# temporária. Sem Rede/EscritaDeArquivos na concessão, o script
# fisicamente não recebe essas capacidades; declarar sem
# concessão recusa nomeando; usar sem declarar é APR402 do
# conferidor. Estrangeiras e Servidor nunca entram na caixa.

MCP_VERSOES = ("2026-07-28", "2025-11-25", "2025-06-18",
               "2025-03-26", "2024-11-05")
MCP_FERRAMENTAS = [
    {"name": "executar_aprumo",
     "description": "Executa código Aprumo na caixa de areia. "
       "principal declara capacidades na assinatura; só as "
       "concedidas pelo hospedeiro existem. Sem Rede nem "
       "EscritaDeArquivos concedidas, não há rede nem disco. "
       "Saída é o que Diário.registrar escreve.",
     "inputSchema": {"type": "object",
       "properties": {
         "codigo": {"type": "string",
                    "description": "programa .apr completo "
                    "com função principal"},
         "argumentos": {"type": "array",
                        "items": {"type": "string"},
                        "description": "Argumentos.lista()"}},
       "required": ["codigo"]},
     "annotations": {"readOnlyHint": False,
                     "destructiveHint": False,
                     "openWorldHint": False}},
    {"name": "verificar_aprumo",
     "description": "Verifica código Aprumo sem executar e "
       "devolve manifesto de capacidades e diagnósticos APR "
       "com correção em português.",
     "inputSchema": {"type": "object",
       "properties": {"codigo": {"type": "string"}},
       "required": ["codigo"]},
     "annotations": {"readOnlyHint": True,
                     "openWorldHint": False}},
    {"name": "contexto_aprumo",
     "description": "Contexto da língua em camadas para "
       "escrever Aprumo sem adivinhar: nucleo, enxuto, "
       "tarefa:Texto,Lista, dominio:agente, completo.",
     "inputSchema": {"type": "object",
       "properties": {"camada": {"type": "string",
                                 "default": "enxuto"}}},
     "annotations": {"readOnlyHint": True,
                     "openWorldHint": False}},
]

def _mcp_concessoes_padrao():
    return {"Diário": None, "Argumentos": None}

def _mcp_parse_concessoes(argv):
    """--permitir Nome[:restrição] repetível; --tempo N;
    --saida N. Devolve (concessoes, tempo, saida) ou levanta
    ValueError nomeando o erro de uso."""
    concessoes = _mcp_concessoes_padrao()
    tempo, saida = 5, 200000
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--permitir" and i + 1 < len(argv):
            nome, _, restricao = argv[i + 1].partition(":")
            caixa = CaixaDeAreiaValor(permitidas=())
            erro = caixa.validar_nome(nome)
            if erro is not None:
                raise ValueError(
                    f"capacidade recusada na caixa: {nome} "
                    f"({erro[3][0][2]})")
            if nome in ("LeituraDeArquivos",
                        "EscritaDeArquivos") and not restricao:
                raise ValueError(
                    f"{nome} exige restrição de pasta: "
                    f"--permitir {nome}:/caminho/da/pasta")
            if nome == "Rede" and not restricao:
                raise ValueError(
                    "Rede exige domínio: "
                    "--permitir Rede:exemplo.com")
            concessoes[nome] = restricao or None
            i += 2
        elif arg == "--tempo" and i + 1 < len(argv):
            tempo = int(argv[i + 1]); i += 2
        elif arg == "--saida" and i + 1 < len(argv):
            saida = int(argv[i + 1]); i += 2
        else:
            raise ValueError(f"argumento desconhecido: {arg}")
    caixa = CaixaDeAreiaValor(
        permitidas=tuple(concessoes))
    for resultado in (caixa.com_tempo_maximo(tempo),
                      caixa.com_saida_maxima(saida)):
        if resultado[2] == "Erro":
            raise ValueError(resultado[3][0][3][0])
    return concessoes, tempo, saida

def _mcp_recusa(codigo, mensagem, manifesto=None):
    return {"válido": False, "executado": False,
            "manifesto": manifesto or [],
            "diagnósticos": [{"código": codigo,
                              "mensagem": mensagem}]}

def _mcp_trabalhador(pedido):
    """Roda no processo filho: confere manifesto contra a
    concessão, recusa importe, executa com capacidades
    estreitadas e captura o Diário. Devolve dict JSON."""
    import io, tempfile
    codigo = pedido.get("codigo", "")
    concessoes = pedido.get("concessoes", {})
    argumentos = pedido.get("argumentos", [])
    saida_maxima = pedido.get("saida", 200000)
    if len(codigo) > 200000:
        return _mcp_recusa(
            "APR704", "código além de 200000 caracteres: "
            "divida o programa ou peça teto maior ao hospedeiro")
    try:
        ast = Analisador(lexar(codigo, "agente.apr"),
                         "agente.apr").arquivo_ast()
    except Diagnostico as d:
        return _mcp_recusa(d.codigo, d.mensagem)
    for item in ast[2]:
        if item[0] == "importe":
            return _mcp_recusa(
                "APR703", "importe não existe na caixa de "
                "areia: programa de agente é um arquivo só, "
                "sem ler módulo do hospedeiro")
    with tempfile.TemporaryDirectory(
            prefix="aprumo-agente-") as pasta:
        caminho = os.path.join(pasta, "agente.apr")
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(codigo)
        try:
            modulo, modulos = carregar(caminho)
        except Diagnostico as d:
            return _mcp_recusa(d.codigo, d.mensagem)
        manifesto = list(modulo.manifesto)
        if pedido.get("somente_verificar"):
            return {"válido": True, "executado": False,
                    "manifesto": manifesto,
                    "diagnósticos": [a.json()
                                     for a in modulo.avisos]}
        nao_concedidas = [c for c in manifesto
                          if c not in concessoes]
        if nao_concedidas:
            return _mcp_recusa(
                "APR701",
                "capacidade declarada sem concessão do "
                "hospedeiro: " + ", ".join(nao_concedidas) +
                ". A caixa só entrega " +
                ", ".join(sorted(concessoes)) +
                "; remova da assinatura ou peça concessão "
                "a quem hospeda", manifesto)
        if "principal" not in modulo.funcoes:
            return _mcp_recusa(
                "APR404", "módulo executável sem função "
                "principal", manifesto)
        item = modulo.funcoes["principal"]
        capacidades = []
        for _nome, ref, _, _ in item[5]:
            tipo_cap = ref[1]
            restricao = concessoes.get(tipo_cap)
            if tipo_cap == "Argumentos":
                capacidades.append(Capacidade(
                    tipo_cap, tuple(argumentos)))
            elif tipo_cap in ("LeituraDeArquivos",
                              "EscritaDeArquivos"):
                # raiz é a pasta concedida; caminho do script
                # resolve dentro dela, nunca fora
                capacidades.append(Capacidade(
                    tipo_cap, None,
                    os.path.abspath(restricao)))
            elif tipo_cap == "Rede":
                capacidades.append(Capacidade(
                    tipo_cap, None, restricao))
            elif tipo_cap == "Ambiente":
                nomes = [n for n in (restricao or "").split(",")
                         if n]
                capacidades.append(Capacidade(
                    tipo_cap,
                    {n: os.environ[n] for n in nomes
                     if n in os.environ}, nomes))
            elif tipo_cap == "Aleatório":
                semente = int(restricao) if restricao and \
                    re.fullmatch(r"[+-]?\d+", restricao) else 42
                capacidades.append(Capacidade(
                    tipo_cap, GeradorAleatorio(semente)))
            else:
                capacidades.append(Capacidade(tipo_cap))
        interpretador = Interpretador(modulos, pasta)
        sys.setrecursionlimit(10000)
        captura = io.StringIO()
        stdout_real = sys.stdout
        try:
            sys.stdout = captura
            resultado = interpretador.chama(
                interpretador.funcao_do_modulo(
                    modulo, "principal"),
                capacidades, modulo)
        except (ContaErro, RecursionError) as e:
            sys.stdout = stdout_real
            d = diagnostico_execucao(e, "agente.apr")
            saida = captura.getvalue()[:saida_maxima]
            return {"válido": True, "executado": True,
                    "manifesto": manifesto, "saída": saida,
                    "erro": {"código": d.codigo,
                             "mensagem": d.mensagem}}
        finally:
            sys.stdout = stdout_real
        saida = captura.getvalue()
        truncada = len(saida) > saida_maxima
        resposta = {"válido": True, "executado": True,
                    "manifesto": manifesto,
                    "saída": saida[:saida_maxima],
                    "saída_truncada": truncada}
        if isinstance(resultado, tuple) and resultado and \
           resultado[0] == "variante" and \
           resultado[2] == "Erro":
            resposta["erro"] = {
                "código": "APR705",
                "mensagem": "principal devolveu Erro: " +
                            mostra(resultado[3][0])}
        return resposta

def _mcp_executar_isolado(pedido, tempo):
    """Processo filho com teto de tempo/memória, ambiente
    limpo e stdin fechado depois do pedido. Timeout e queda
    viram erro nomeado, nunca trava o servidor."""
    import subprocess
    dados = json.dumps(pedido, ensure_ascii=False).encode()
    def limites():
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU,
                               (tempo + 2, tempo + 2))
            resource.setrlimit(resource.RLIMIT_AS,
                               (512 * 1024 * 1024,
                                512 * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_FSIZE,
                               (16 * 1024 * 1024,
                                16 * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_NOFILE,
                               (64, 64))
        except Exception:
            pass
    try:
        processo = subprocess.run(
            [sys.executable, os.path.abspath(__file__),
             "mcp-executar"],
            input=dados, capture_output=True, timeout=tempo,
            env={"PATH": os.environ.get("PATH", ""),
                 "LANG": "C.UTF-8"},
            preexec_fn=limites if os.name == "posix" else None)
    except subprocess.TimeoutExpired:
        return _mcp_recusa(
            "APR702", f"tempo esgotado na caixa: {tempo}s. "
            "Laço ou recursão sem fim termina aqui, nomeado")
    if processo.returncode != 0 or not processo.stdout:
        detalhe = processo.stderr.decode(
            "utf-8", "replace").strip()[-500:]
        return _mcp_recusa(
            "APR706", "trabalhador da caixa caiu sem "
            f"resposta (código {processo.returncode}): "
            + detalhe)
    try:
        return json.loads(processo.stdout.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _mcp_recusa(
            "APR706", "trabalhador da caixa devolveu "
            "resposta ilegível")

def _mcp_resultado_ferramenta(dados):
    texto = json.dumps(dados, ensure_ascii=False, indent=2)
    erro = (not dados.get("válido")) or ("erro" in dados)
    return {"content": [{"type": "text", "text": texto}],
            "structuredContent": dados,
            "isError": erro}

def servidor_mcp(argv):
    try:
        concessoes, tempo, saida = _mcp_parse_concessoes(argv)
    except ValueError as e:
        print(f"aprumo mcp: {e}", file=sys.stderr)
        print("uso: aprumo mcp [--permitir Nome[:restrição]]"
              " [--tempo N] [--saida N]", file=sys.stderr)
        return 2
    def responde(id_, resultado=None, erro=None):
        mensagem = {"jsonrpc": "2.0", "id": id_}
        if erro is not None:
            mensagem["error"] = erro
        else:
            mensagem["result"] = resultado
        sys.stdout.write(json.dumps(
            mensagem, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    for linha in sys.stdin:
        linha = linha.strip()
        if not linha:
            continue
        try:
            pedido = json.loads(linha)
        except ValueError:
            responde(None, erro={"code": -32700,
                                 "message": "JSON inválido"})
            continue
        metodo = pedido.get("method", "")
        id_ = pedido.get("id")
        params = pedido.get("params") or {}
        if metodo.startswith("notifications/"):
            continue
        if metodo == "initialize":
            pedida = params.get("protocolVersion")
            versao = pedida if pedida in MCP_VERSOES \
                else "2025-06-18"
            responde(id_, {
                "protocolVersion": versao,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "aprumo",
                               "version": "0.2"},
                "instructions": "Aprumo em caixa de areia: "
                  "capacidade só existe se concedida pelo "
                  "hospedeiro. Concedidas agora: " +
                  ", ".join(sorted(concessoes)) + "."})
        elif metodo == "server/discover":
            responde(id_, {
                "supportedVersions": list(MCP_VERSOES),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "aprumo",
                               "version": "0.2"}})
        elif metodo == "ping":
            responde(id_, {})
        elif metodo == "tools/list":
            responde(id_, {"tools": MCP_FERRAMENTAS})
        elif metodo == "tools/call":
            nome = params.get("name")
            args = params.get("arguments") or {}
            if nome == "contexto_aprumo":
                try:
                    texto = gerar_contexto(
                        args.get("camada", "enxuto"))
                    responde(id_, {
                        "content": [{"type": "text",
                                     "text": texto}],
                        "isError": False})
                except Diagnostico as d:
                    responde(id_, _mcp_resultado_ferramenta(
                        _mcp_recusa(d.codigo, d.mensagem)))
            elif nome in ("executar_aprumo",
                          "verificar_aprumo"):
                codigo = args.get("codigo")
                if not isinstance(codigo, str):
                    responde(id_, erro={
                        "code": -32602,
                        "message": "codigo é obrigatório "
                                   "(texto .apr)"})
                    continue
                dados = _mcp_executar_isolado({
                    "codigo": codigo,
                    "argumentos": args.get("argumentos", []),
                    "concessoes": concessoes,
                    "saida": saida,
                    "somente_verificar":
                        nome == "verificar_aprumo"}, tempo)
                responde(id_,
                         _mcp_resultado_ferramenta(dados))
            else:
                responde(id_, erro={
                    "code": -32602,
                    "message": f"ferramenta desconhecida: "
                               f"{nome}"})
        else:
            responde(id_, erro={
                "code": -32601,
                "message": f"método desconhecido: {metodo}"})
    return 0

def principal_cli(argv):
    programa_args = []
    if "--" in argv:
        i = argv.index("--")
        programa_args = argv[i + 1:]
        argv = argv[:i]
    args = [a for a in argv if a != "--json"]
    json_saida = "--json" in argv
    if argv and argv[0] == "mcp":
        return servidor_mcp(argv[1:])
    if argv and argv[0] == "mcp-executar":
        pedido = json.loads(sys.stdin.read() or "{}")
        print(json.dumps(_mcp_trabalhador(pedido),
                         ensure_ascii=False))
        return 0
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
            (args[0] == "contexto" and len(args) > 2) or \
            (programa_args and args[0] != "executar"):
        print(USO, file=sys.stderr); return 2
    comando = args[0]
    if comando == "contexto":
        try:
            sys.stdout.write(gerar_contexto(args[1] if len(args) == 2 else "completo"))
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
