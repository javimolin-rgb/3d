#!/bin/bash
# Cola COMPLETA de lo que falta de Casa Coihue, todo en ESTE contenedor.
# Decision del usuario: no mas sesiones paralelas (consumen creditos), se termina aqui.
#
# Las piezas que faltan son las que quedaron en discos de contenedores que nunca empujaron su
# MP4, asi que hay que re-renderizarlas. Rangos y carpetas (tambien en rango/coihue.txt):
#   s5 88-126   frames_coihue/s5e   39 cuadros
#   s1 205-240  frames_coihue/s1b   36 cuadros
#   s3 102-215  frames_coihue/s3b  114 cuadros
#   s5 127-167  frames_coihue/s5f   41 cuadros  <- ultimo: otro contenedor lo tenia en 11/41 y
#                                                 su tarea programada no se pudo apagar, asi que
#                                                 si lo entrega antes, el guardia de abajo lo salta
# Cada tramo se salta si su MP4 ya esta en output/, que es como se aprovecha una pieza que llegue
# de otra parte sin tener que tocar este script.
# El rango va escrito aqui dentro y el script esta en la rama, asi que un relanzamiento tras una
# caida lee el rango del checkout y no de un proceso que se perdio.
cd /home/user/3d
PY=$PWD/venv-bpy/bin/python
n() { find "frames_coihue/$1" -name 'f_*.png' -size +10k 2>/dev/null | wc -l; }
falta() {  # falta <carpeta> <pieza> <total>
  [ -s "output/casa_coihue_$2.mp4" ] && return 1
  [ "$(n "$1")" -lt "$3" ]
}
corre() {  # corre <carpeta> <tramo> <desde> <hasta>
  find "frames_coihue/$1" -name 'f_*.png' -size -10k -delete 2>/dev/null
  $PY casa_coihue_3d.py -- --vista dron --tramo "$2" --desde "$3" --hasta "$4" \
    --res 720x1280 --samples 32 --out "frames_coihue/$1/f_" >> "render_$1.log" 2>&1
}
while true; do
  if   falta s5e s5e  39; then corre s5e s5  88 126
  elif falta s1b s1b  36; then corre s1b s1 205 240
  elif falta s3b s3b 114; then corre s3b s3 102 215
  elif falta s5f s5f  41; then corre s5f s5 127 167
  else break
  fi
  sleep 10
done
