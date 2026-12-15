#!/usr/bin/env bash
# Las fotos de aprobación de Casa Ciprés (RECETA.md §0). PY=<python con bpy>.
# Cuatro esquinas, la vista al mar desde el living y un detalle del frente vidriado.
set -u
cd "$(dirname "$0")/.."
PY=${PY:-$PWD/venv-bpy/bin/python}
RES=${RES:-720x1280}
SAMPLES=${SAMPLES:-32}
DEST=${DEST:-output/cipres_propuesta}
mkdir -p "$DEST"
shot() {  # nombre vista
  [ -s "$DEST/$1.png" ] && { echo "$1 ya estaba"; return; }
  echo "== $1  $(date +%H:%M:%S)"
  "$PY" casa_cipres_3d.py -- --vista "$2" --still 1 --res "$RES" --samples "$SAMPLES" \
      --out "$DEST/$1.png" 2>&1 | grep -E "Saved|Error"
}
shot izq        izq
shot der        der
shot izq_atras  izq_atras
shot der_atras  der_atras
shot mar        mar
shot detalle    detalle
echo "FOTOS LISTAS $(date +%H:%M:%S)"
