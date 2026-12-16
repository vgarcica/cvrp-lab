#!/usr/bin/env bash
# Descarga (commits fijados) y compila los rivales del estado del arte en rivales/ (ignorado por git).
# Linux o WSL2 (Ubuntu). Requisitos: git, cmake >= 3.22, g++ >= 9, make, JDK >= 11 (javac, jar).
#   sudo apt install -y git cmake g++ make default-jdk
#
#   bash scripts/rivales/compilar_rivales.sh            # todos
#   bash scripts/rivales/compilar_rivales.sh hgs ails   # sólo algunos: hgs filo filo2 ails
#
# Resultado: rivales/bin/{hgs, filo, filo_it, filo2, filo2_it, AILSII.jar} y rivales/VERSIONES.txt
#   filo / filo2       : terminación por tiempo (TIMEBASED_TERMINATION / ENABLE_TIMELIMIT)
#   filo_it / filo2_it : terminación por iteraciones (configuración de los artículos originales)
# Los binarios C++ se compilan con -march=native: no se copian a otra máquina; se recompilan.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST="$RAIZ/rivales"
SRC="$DEST/src"
BIN="$DEST/bin"
LOCAL="$DEST/local"
AQUI="$RAIZ/scripts/rivales"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 2)}"
mkdir -p "$SRC" "$BIN" "$LOCAL"

# repo  commit (fijado el 16-12-2026; cambiarlo sólo a propósito y anotarlo en docs/ESTADO_DEL_ARTE.md)
HGS_REPO=vidalt/HGS-CVRP;        HGS_COMMIT=1a927955cd2861a29d978f0d359d6e647db9319c
COBRA_REPO=acco93/cobra;         COBRA_COMMIT=58513f3d4ddda98815a3899b43111c2025fde14a
FILO_REPO=acco93/filo;           FILO_COMMIT=0fe9474c0030c7ce7a461ed316fef77702468c5e
FILO2_REPO=acco93/filo2;         FILO2_COMMIT=17b8f844b4779832d673b59d6ba28aedee1cba52
AILS_REPO=vinymax10/AILS-CVRP;   AILS_COMMIT=e631331c76f001e652af9895e27f0fd8da8698c0

# clonar <repo> <commit> [patrones sparse-checkout...]: sólo ese commit, sin historial y, si se dan
# patrones, sin las carpetas pesadas (filo y filo2 incluyen ~0,7 y ~2,5 GB de resultados).
clonar() {
  local repo="$1" commit="$2"; shift 2
  local dir="$SRC/$(basename "$repo")"
  if [ ! -d "$dir/.git" ]; then
    git init -q "$dir"
    git -C "$dir" remote add origin "https://github.com/$repo.git"
  fi
  if [ $# -gt 0 ]; then
    git -C "$dir" sparse-checkout set --no-cone "$@"
  fi
  git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$commit"
  git -C "$dir" checkout -q --force FETCH_HEAD
  echo "$repo $commit" >> "$DEST/VERSIONES.tmp"
}

compilar_hgs() {
  echo "== HGS-CVRP (Vidal 2022)"
  clonar "$HGS_REPO" "$HGS_COMMIT"
  cmake -S "$SRC/HGS-CVRP" -B "$SRC/HGS-CVRP/build" -DCMAKE_BUILD_TYPE=Release >/dev/null
  cmake --build "$SRC/HGS-CVRP/build" --target bin -j "$JOBS" >/dev/null
  cp "$SRC/HGS-CVRP/build/hgs" "$BIN/hgs"
}

compilar_filo() {
  echo "== COBRA + FILO (Accorsi y Vigo 2021)"
  clonar "$COBRA_REPO" "$COBRA_COMMIT" '/*' '!/instances/'
  cmake -S "$SRC/cobra" -B "$SRC/cobra/build" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX="$LOCAL" >/dev/null
  cmake --build "$SRC/cobra/build" -j "$JOBS" >/dev/null
  cmake --install "$SRC/cobra/build" >/dev/null
  clonar "$FILO_REPO" "$FILO_COMMIT" '/*' '!/results/' '!/docs/' '!/images/'
  for variante in tiempo it; do
    local b="$SRC/filo/build_$variante" extra=""
    [ "$variante" = tiempo ] && extra="-DTIMEBASED_TERMINATION=ON"
    cmake -S "$SRC/filo" -B "$b" -DCMAKE_BUILD_TYPE=Release -DENABLE_VERBOSE=ON $extra \
          -DCMAKE_PREFIX_PATH="$LOCAL" >/dev/null
    cmake --build "$b" -j "$JOBS" >/dev/null
  done
  cp "$SRC/filo/build_tiempo/filo" "$BIN/filo"
  cp "$SRC/filo/build_it/filo" "$BIN/filo_it"
}

compilar_filo2() {
  echo "== FILO2 (Accorsi y Vigo 2024)"
  clonar "$FILO2_REPO" "$FILO2_COMMIT" '/*' '!/results/' '!/instances/' '!/imgs/'
  for variante in tiempo it; do
    local b="$SRC/filo2/build_$variante" extra=""
    [ "$variante" = tiempo ] && extra="-DENABLE_TIMELIMIT=ON"
    cmake -S "$SRC/filo2" -B "$b" -DCMAKE_BUILD_TYPE=Release -DENABLE_VERBOSE=ON $extra >/dev/null
    cmake --build "$b" -j "$JOBS" >/dev/null 2>&1
  done
  cp "$SRC/filo2/build_tiempo/filo2" "$BIN/filo2"
  cp "$SRC/filo2/build_it/filo2" "$BIN/filo2_it"
}

compilar_ails() {
  echo "== AILS-II (Máximo, Cordeau y Nascimento 2024)"
  clonar "$AILS_REPO" "$AILS_COMMIT" '/*' '!/data/' '!/results/'
  local s="$SRC/AILS-CVRP" b="$SRC/AILS-CVRP/build_cvrplab"
  rm -rf "$b" "$s/src_cvrplab"; mkdir -p "$b"
  # Copia de trabajo con dos cambios documentados (docs/ESTADO_DEL_ARTE.md, "AILS-II"):
  #   1) semilla: new Random() -> new Random(Auxiliary.Semilla.siguiente())
  #   2) envoltorio SearchMethod.CvrpLab: -seed, -out (escribe la mejor solución). El algoritmo no cambia.
  cp -r "$s/src" "$s/src_cvrplab"
  grep -rl "new Random()" "$s/src_cvrplab" | xargs sed -i 's/new Random()/new Random(Auxiliary.Semilla.siguiente())/g'
  cp "$AQUI/Semilla.java" "$s/src_cvrplab/Auxiliary/Semilla.java"
  cp "$AQUI/CvrpLab.java" "$s/src_cvrplab/SearchMethod/CvrpLab.java"
  find "$s/src_cvrplab" -name "*.java" > "$b/fuentes.txt"
  javac -nowarn -encoding UTF-8 -d "$b" @"$b/fuentes.txt" 2>&1 | grep -v "^Note:" || true
  jar cfe "$BIN/AILSII.jar" SearchMethod.CvrpLab -C "$b" .
}

objetivos=("$@")
[ ${#objetivos[@]} -eq 0 ] && objetivos=(hgs filo filo2 ails)
rm -f "$DEST/VERSIONES.tmp"
for o in "${objetivos[@]}"; do
  case "$o" in
    hgs) compilar_hgs ;;
    filo) compilar_filo ;;
    filo2) compilar_filo2 ;;
    ails) compilar_ails ;;
    *) echo "Desconocido: $o (hgs filo filo2 ails)"; exit 1 ;;
  esac
done
{
  echo "# Rivales compilados el $(date -Iseconds) en $(uname -srm)"
  echo "# $(g++ --version | head -1) | $(cmake --version | head -1) | $(javac -version 2>&1 | grep -i javac)"
  [ -f "$DEST/VERSIONES.tmp" ] && sort -u "$DEST/VERSIONES.tmp"
} > "$DEST/VERSIONES.txt"
rm -f "$DEST/VERSIONES.tmp"
echo "Listo: $(ls "$BIN" | tr '\n' ' ')"
cat "$DEST/VERSIONES.txt"
