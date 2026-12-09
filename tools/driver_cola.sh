#!/bin/bash
# Cola de ESTE contenedor: s2 180-192 y despues s3 229-239 (s3c).
cd /home/user/3d
PY=$PWD/venv-bpy/bin/python
while true; do
  n2=$(find frames_coihue/s2 -name 'f_*.png' -size +10k | wc -l)
  n3=$(find frames_coihue/s3c -name 'f_*.png' -size +10k | wc -l)
  if [ "$n2" -lt 48 ]; then
    find frames_coihue/s2 -name 'f_*.png' -size -10k -delete
    $PY casa_coihue_3d.py -- --vista dron --tramo s2 --desde 180 --hasta 192 \
      --out frames_coihue/s2/f_ >> render_s2cola.log 2>&1
  elif [ "$n3" -lt 12 ]; then
    find frames_coihue/s3c -name 'f_*.png' -size -10k -delete
    $PY casa_coihue_3d.py -- --vista dron --tramo s3 --desde 229 --hasta 239 \
      --out frames_coihue/s3c/f_ >> render_s3cola.log 2>&1
  else
    break
  fi
  sleep 10
done
