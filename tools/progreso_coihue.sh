#!/bin/bash
# Medidor de avance de Casa Coihue, legible por el usuario en PROGRESO_RENDER.txt.
# Trece piezas que suman 1008 cuadros (42 s a 24 fps). Las que estan LISTAS tienen su MP4 en
# output/; las que faltan se leen de los PNG en disco de este contenedor, no de avance/, porque
# los contadores de avance/ lagean y en esta casa ya indujeron tres decisiones equivocadas.
cd /home/user/3d
PIEZAS="s1a:1-204:204 s1b:205-240:36 s2a:1-144:144 s2b:145-192:48 s3a:1-101:101 \
s3b:102-215:114 s3d:216-228:13 s3c:229-240:12 s4:planta:144 s5a:1-87:87 \
s5e:88-126:39 s5f:127-167:41 s5c:168-192:25"
CARPETA_s1b=s1b; CARPETA_s3b=s3b; CARPETA_s5e=s5e; CARPETA_s5f=s5f
while true; do
  viv="renderizando"
  ps aux | grep "vista dron" | grep -v grep > /dev/null || viv="detenido (el guardia lo relanza solo)"
  hechos=0; faltan=0
  {
    echo "Casa Coihue - recorrido de dron, 1008 cuadros (42 s)"
    echo "Actualizado: $(TZ=America/Santiago date '+%d-%m %H:%M') (hora de Chile)"
    echo
    echo "  seccion / cuadros        avance            estado"
    echo "  ---------------------------------------------------------------"
    for p in $PIEZAS; do
      id=${p%%:*}; resto=${p#*:}; rango=${resto%%:*}; tot=${resto##*:}
      if [ -s "output/casa_coihue_$id.mp4" ]; then
        printf '  %-4s %-12s  %4d / %4d     LISTO (MP4 entregado)\n' "$id" "$rango" "$tot" "$tot"
        hechos=$((hechos+tot))
      else
        c=$(find "frames_coihue/$id" -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
        pct=$((c*100/tot))
        printf '  %-4s %-12s  %4d / %4d     %3d %%  (se rinde aqui)\n' "$id" "$rango" "$c" "$tot" "$pct"
        hechos=$((hechos+c)); faltan=$((faltan+tot-c))
      fi
    done
    echo "  ---------------------------------------------------------------"
    printf '  TOTAL                   %4d / 1008     %d %%\n' "$hechos" "$((hechos*100/1008))"
    echo
    echo "  Faltan $faltan cuadros, todos en este contenedor."
    echo "  Blender: $viv"
  } > PROGRESO_RENDER.txt
  sleep 180
done
