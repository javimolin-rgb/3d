#!/bin/bash
# Cola de ESTE contenedor: s3 211-215 (s3e) y despues s1 238-240 (s1c).
# El rango va ESCRITO AQUI y el script esta en la rama a proposito: un recorte
# mandado a un contenedor caido no se aplica (no se lee hasta que vuelve), asi que
# el rango tiene que vivir donde el relanzamiento lo vuelva a leer, no en la cabeza
# de nadie ni en un proceso que la caida se lleva. Si a este contenedor le recortan
# el rango, se cambia este archivo y se empuja.
# Orden: s3e primero, que son los caros (cerca de la cenital, ~6 min/cuadro).
cd /home/user/3d
PY=$PWD/venv-bpy/bin/python
while true; do
  n3=$(find frames_coihue/s3e -name 'f_*.png' -size +10k | wc -l)
  n1=$(find frames_coihue/s1c -name 'f_*.png' -size +10k | wc -l)
  if [ "$n3" -lt 5 ]; then
    find frames_coihue/s3e -name 'f_*.png' -size -10k -delete
    $PY casa_coihue_3d.py -- --vista dron --tramo s3 --desde 211 --hasta 215 \
      --res 720x1280 --samples 32 --out "$PWD/frames_coihue/s3e/f_" \
      >> frames_coihue/s3e/render.log 2>&1
  elif [ "$n1" -lt 3 ]; then
    find frames_coihue/s1c -name 'f_*.png' -size -10k -delete
    $PY casa_coihue_3d.py -- --vista dron --tramo s1 --desde 238 --hasta 240 \
      --res 720x1280 --samples 32 --out "$PWD/frames_coihue/s1c/f_" \
      >> frames_coihue/s1c/render.log 2>&1
  else
    break
  fi
  sleep 10
done
