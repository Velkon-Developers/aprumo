#!/bin/sh
# Reproduz as medições de benchmarks/ (Aprumo × Rust × Blood × C).
#
# Método (o mesmo dos números publicados no README desta pasta):
# mesmo programa, mesmo algoritmo, mesma entrada e saída idêntica
# conferida entre os lados; cada repetição é um processo novo,
# tempo de parede incluindo a partida; 1 aquecimento descartado;
# mediana reportada. Curto (conta/lista/texto): 30 repetições.
# Grande: 11 repetições e pico de memória por filho (wait4).
#
# Cronômetro: hyperfine, se estiver no PATH; senão o fallback
# nomeado abaixo — Python 3 com time.perf_counter() e
# wait4/ru_maxrss por filho para o pico de memória.
# (Na máquina das medições publicadas, hyperfine não estava no
# PATH: os números vieram do fallback Python.)
#
# Uso: ./run.sh [curto|grande|tudo]   (padrão: tudo)
# Variáveis: APRUMO (ferramenta), RUSTC, BLOOD, GCC, REP_CURTO,
# REP_GRANDE. Lado sem ferramenta no PATH é pulado e nomeado,
# nunca medido pela metade em silêncio.
set -eu
cd "$(dirname "$0")"
MODO="${1:-tudo}"
# ferramenta da casa: caminho relativo a benchmarks/
APRUMO_BIN="${APRUMO:-../aprumo/aprumo}"
RUSTC="${RUSTC:-rustc}"
BLOOD="${BLOOD:-blood}"
GCC="${GCC:-gcc}"
REP_CURTO="${REP_CURTO:-30}"
REP_GRANDE="${REP_GRANDE:-11}"
mkdir -p build
# Blood e rustc costumam morar fora do PATH; aceitar os lugares
# usuais sem esconder a escolha.
command -v "$RUSTC" >/dev/null 2>&1 || { [ -x "$HOME/.cargo/bin/rustc" ] && RUSTC="$HOME/.cargo/bin/rustc"; }
command -v "$BLOOD" >/dev/null 2>&1 || { [ -x "$HOME/.blood/bin/blood" ] && BLOOD="$HOME/.blood/bin/blood"; }

echo "== ferramentas =="
[ -x "$APRUMO_BIN" ] && echo "aprumo: $APRUMO_BIN" || echo "aprumo: AUSENTE ($APRUMO_BIN)"
command -v "$GCC" >/dev/null 2>&1 && "$GCC" --version | head -1 || echo "gcc: AUSENTE"
command -v "$RUSTC" >/dev/null 2>&1 && "$RUSTC" --version || echo "rustc: AUSENTE (lado Rust pulado)"
command -v "$BLOOD" >/dev/null 2>&1 && "$BLOOD" --version 2>/dev/null | head -1 || echo "blood: AUSENTE (lado Blood pulado)"
if command -v hyperfine >/dev/null 2>&1; then
  echo "cronômetro: hyperfine ($(command -v hyperfine))"
else
  echo "cronômetro: fallback Python (time.perf_counter + wait4/ru_maxrss); hyperfine fora do PATH"
fi

# compila um programa nos lados disponíveis; lista "rótulo caminho"
# um por linha em build/<nome>.lados
compila() {
  nome="$1"; perfis="$2"
  : > "build/$nome.lados"
  for perfil in $perfis; do
    if "$APRUMO_BIN" compilar "$nome.apr" --perfil "$perfil" -o "build/$nome-aprumo-$perfil" >/dev/null 2>"build/$nome-aprumo-$perfil.log"; then
      echo "Aprumo-$perfil build/$nome-aprumo-$perfil" >> "build/$nome.lados"
    else
      echo "pulado: Aprumo-$perfil $nome (ver build/$nome-aprumo-$perfil.log)" >&2
    fi
  done
  if [ -f "$nome.rs" ] && command -v "$RUSTC" >/dev/null 2>&1; then
    "$RUSTC" -O -o "build/$nome-rust" "$nome.rs" && echo "Rust build/$nome-rust" >> "build/$nome.lados"
  fi
  if [ -f "$nome.blood" ] && command -v "$BLOOD" >/dev/null 2>&1; then
    # package.blood ao lado; entrada x1_<nome>.main, como na medição original
    if "$BLOOD" build --release "x1_$nome.main" -o "build/$nome-blood" >/dev/null 2>"build/$nome-blood.log"; then
      echo "Blood build/$nome-blood" >> "build/$nome.lados"
    else
      echo "pulado: Blood $nome (ver build/$nome-blood.log)" >&2
    fi
  fi
  if [ -f "$nome.c" ] && command -v "$GCC" >/dev/null 2>&1; then
    "$GCC" -O2 -std=gnu11 -o "build/$nome-c" "$nome.c" && echo "C build/$nome-c" >> "build/$nome.lados"
  fi
}

mede() {
  nome="$1"; rep="$2"
  echo "== $nome (mediana de $rep, 1 aquecimento descartado) =="
  if command -v hyperfine >/dev/null 2>&1; then
    set --
    while read -r rotulo bin; do
      echo "$rotulo saída: $(./"$bin")"
      set -- "$@" --command-name "$rotulo" "./$bin"
    done < "build/$nome.lados"
    hyperfine --warmup 1 --runs "$rep" "$@"
  else
    REP="$rep" NOME="$nome" python3 - <<'PYEOF'
import os, statistics, time
nome, rep = os.environ["NOME"], int(os.environ["REP"])
lados = [l.split() for l in open(f"build/{nome}.lados") if l.strip()]

def roda(binario):
    # fork/exec + wait4: tempo de parede e ru_maxrss DESTE filho,
    # sem o pico dos compiladores contaminar a leitura.
    leitura, escrita = os.pipe()
    t0 = time.perf_counter()
    pid = os.fork()
    if pid == 0:
        os.dup2(escrita, 1); os.close(leitura); os.close(escrita)
        os.execv(f"./{binario}", [binario])
    os.close(escrita)
    saida = b""
    while True:
        bloco = os.read(leitura, 65536)
        if not bloco: break
        saida += bloco
    os.close(leitura)
    _, status, uso = os.wait4(pid, 0)
    dt = (time.perf_counter() - t0) * 1000
    if status != 0: raise SystemExit(f"{binario} saiu com status {status}")
    return dt, uso.ru_maxrss / 1024, saida.decode().strip()

saidas = {}
for rotulo, binario in lados:
    tempos, picos = [], []
    for i in range(rep + 1):
        dt, pico, saida = roda(binario)
        saidas.setdefault(rotulo, saida)
        if i: tempos.append(dt); picos.append(pico)  # descarta aquecimento
    print(f"{rotulo:16s} mediana {statistics.median(tempos):8.1f} ms"
          f"  mín {min(tempos):8.1f} ms  pico {statistics.median(picos):.1f} MiB"
          f"  saída {saidas[rotulo]}")
unicas = set(saidas.values())
print("saída idêntica nos lados:", "sim" if len(unicas) == 1 else f"NÃO {saidas}")
PYEOF
  fi
}

case "$MODO" in
  curto|tudo)
    for nome in conta lista texto; do compila "$nome" "rapido arvore"; mede "$nome" "$REP_CURTO"; done
    ;;
esac
case "$MODO" in
  grande|tudo)
    compila grande "arvore rapido"; mede grande "$REP_GRANDE"
    ;;
esac
