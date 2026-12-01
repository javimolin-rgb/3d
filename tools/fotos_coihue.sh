#!/usr/bin/env bash
# Las fotos de aprobación de Casa Coihue (RECETA.md §0). PY=<python con bpy>.
# Cuatro ángulos más dos de control:
#   izq / der              los dos del frente vidriado, bajos, con el trigal por delante
#   izq_atras / der_atras   desde la fachada de acceso y el camino
#   trigo                   a ras del trigal: la que decide si "se nota el trigo", que es lo que
#                           pidió el usuario, y la única que muestra las espigas caña por caña
#   corte_test / corte_sin  la **misma** toma alta con el techo a medio abrir y sin cortar.
#                           Es la revisión 2 de CLAUDE.md, y se comprueba comparando las dos:
#                           si el corte está bien hecho (sólo para los rayos de cámara) la
#                           diferencia entre ambas queda confinada a la casa y la sombra sobre
#                           el trigo es idéntica. Si el corte se estuviera comiendo las sombras,
#                           con el sol a 9° la sombra mide treinta metros y la diferencia se
#                           extendería por medio cuadro.
#                             python3 -c "import numpy as np; from PIL import Image; \
#                               a,b=[np.asarray(Image.open('output/coihue_propuesta/%s.png'%n) \
#                               .convert('RGB')).astype(float) for n in ('corte_test','corte_sin')]; \
#                               print(np.abs(a-b).mean())"
set -u
cd "$(dirname "$0")/.."
PY=${PY:-$PWD/venv-bpy/bin/python}
RES=${RES:-720x1280}
SAMPLES=${SAMPLES:-32}
DEST=${DEST:-output/coihue_propuesta}
mkdir -p "$DEST"
shot() {  # nombre vista [extra...]
  local nom=$1 vista=$2; shift 2
  [ -s "$DEST/$nom.png" ] && { echo "$nom ya estaba"; return; }
  echo "== $nom  $(date +%H:%M:%S)"
  "$PY" casa_coihue_3d.py -- --vista "$vista" --still 1 --res "$RES" --samples "$SAMPLES" \
      --out "$DEST/$nom.png" "$@" 2>&1 | grep -E "Saved|Error|Traceback" 
}
shot izq        izq
shot der        der
shot izq_atras  izq_atras
shot der_atras  der_atras
shot trigo      trigo
shot corte_test corte_test --dof 0
shot corte_sin  corte_sin  --dof 0
echo "FOTOS LISTAS $(date +%H:%M:%S)"
