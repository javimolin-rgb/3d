#!/bin/bash
cd /home/user/3d
while true; do
  git fetch -q origin javieramolin/dazzling-newton-r0ded6 2>/dev/null
  git merge --no-edit -q FETCH_HEAD 2>/dev/null
  viv="renderizando"
  ps aux | grep "vista dron" | grep -v grep > /dev/null || viv="detenido (se relanza solo)"
  {
    echo "Render del recorrido de dron Casa Coihue"
    echo "Actualizado: $(TZ=America/Santiago date '+%d-%m %H:%M') (hora de Chile)"
    echo
    echo "  Piezas listas (MP4 entregado):"
    for p in s2a s3a s3d s4 s5a; do
      [ -f output/casa_coihue_$p.mp4 ] && echo "    $p  listo"
    done
    echo
    echo "  En curso, cada tramo en su contenedor:"
    for f in avance/s1.txt avance/s1b.txt avance/s2.txt avance/s2b.txt \
             avance/s3b.txt avance/s3c.txt avance/s3d.txt avance/s5a.txt avance/s5b.txt; do
      [ -f "$f" ] && cat "$f"
    done
    tot=0
    for f in avance/*.txt; do
      n=$(grep -oE '[0-9]+ / ' "$f" | head -1 | tr -d ' /')
      [ -n "$n" ] && tot=$((tot+n))
    done
    echo
    echo "  Total de cuadros rendidos: $tot / 864 (mas los 144 de s4, ya listos)"
    echo "Blender aqui: $viv"
  } > PROGRESO_RENDER.txt
  sleep 240
done
