#!/bin/bash
# Respaldo de s5. Este contenedor cerro su cola (s2 145-192 y s3 229-240) y quedo libre y vivo,
# mientras las ramas de s5 llevan horas caidas. Rinde, en orden:
#   1) s5 188-192 en frames_coihue/s5d/  -- los 5 cuadros que le faltan a s5c (168-187 rendidos)
#   2) s5 88-167  en frames_coihue/s5e/  -- respaldo del tramo de s5b, caido 14 h
# Si la rama original revive y entrega su tramo, el de aqui se descarta: los cuadros son
# identicos salvo el ultimo bit (nucleo de Cycles del host), que esta medido por debajo del
# ruido de codificacion. El rango va escrito aqui dentro y el script esta en la rama, asi que un
# relanzamiento tras una caida lee el rango del checkout y no de un proceso ni de un mensaje.
cd /home/user/3d
PY=$PWD/venv-bpy/bin/python
while true; do
  nd=$(find frames_coihue/s5d -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
  ne=$(find frames_coihue/s5e -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
  if [ "$nd" -lt 5 ]; then
    find frames_coihue/s5d -name 'f_*.png' -size -10k -delete 2>/dev/null
    $PY casa_coihue_3d.py -- --vista dron --tramo s5 --desde 188 --hasta 192 \
      --res 720x1280 --samples 32 --out frames_coihue/s5d/f_ >> render_s5d.log 2>&1
  elif [ "$ne" -lt 80 ]; then
    find frames_coihue/s5e -name 'f_*.png' -size -10k -delete 2>/dev/null
    $PY casa_coihue_3d.py -- --vista dron --tramo s5 --desde 88 --hasta 167 \
      --res 720x1280 --samples 32 --out frames_coihue/s5e/f_ >> render_s5e.log 2>&1
  else
    break
  fi
  sleep 10
done
