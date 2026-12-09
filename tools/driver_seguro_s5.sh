#!/bin/bash
# Respaldo de s5. Este contenedor cerro su cola (s2 145-192 y s3 229-240) y quedo libre y vivo,
# mientras las ramas de s5 llevan horas caidas. Rinde, en orden:
#   s5 88-167 en frames_coihue/s5e/ -- respaldo de la primera mitad del tramo de s5b (caido 14 h); la segunda, 127-167, la toma el contenedor que cerro s5c. El corte en 126 va por costo acumulado, no por cantidad: en s5 el costo baja al descender (~5,5 min/cuadro en el 88 contra ~4,2 en el 167), asi que la mitad en cuadros le dejaria la parte cara a uno solo.
# El tramo s5d (188-192) se cancelo: s5c tenia 21 cuadros en disco (168-188), no 20 como decia
# su contador, le faltaban cuatro y los estaba rindiendo, asi que los entrega el mismo
# contenedor y se ahorra el empalme 187|188.
# Si la rama original revive y entrega su tramo, el de aqui se descarta: los cuadros son
# identicos salvo el ultimo bit (nucleo de Cycles del host), que esta medido por debajo del
# ruido de codificacion. El rango va escrito aqui dentro y el script esta en la rama, asi que un
# relanzamiento tras una caida lee el rango del checkout y no de un proceso ni de un mensaje.
cd /home/user/3d
PY=$PWD/venv-bpy/bin/python
while true; do
  ne=$(find frames_coihue/s5e -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
  if [ "$ne" -lt 39 ]; then
    find frames_coihue/s5e -name 'f_*.png' -size -10k -delete 2>/dev/null
    $PY casa_coihue_3d.py -- --vista dron --tramo s5 --desde 88 --hasta 126 \
      --res 720x1280 --samples 32 --out frames_coihue/s5e/f_ >> render_s5e.log 2>&1
  else
    break
  fi
  sleep 10
done
