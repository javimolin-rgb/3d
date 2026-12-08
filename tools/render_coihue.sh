#!/usr/bin/env bash
# Renderiza las secciones del recorrido de dron de Casa Coihue (casa_coihue_3d.py --vista dron),
# que es de un solo piso: no hay sección s3p (la pausa por piso de RECETA.md §1 es para las
# casas de más de un piso).
# en orden. Reanudable: borra los marcadores vacíos y salta los cuadros ya guardados.
# Avance legible en PROGRESO_RENDER.txt y PROGRESO_ultimo_cuadro.jpg (raíz del repo, ignorados por git).
# Uso: setsid nohup tools/render_coihue.sh s1 [s2 ...] > /dev/null 2>&1 &
#      (cuadros en frames_coihue/<sección>/f_*.png, registro en frames_coihue/<sección>/render.log)
PY=${PY:-python3}
RAMA=${RAMA:-javieramolin/dazzling-newton-r0ded6}
cd "$(dirname "$0")/.."
progreso() {
  while true; do
    {
      echo "Render del recorrido de dron Casa Coihue"
      echo "Actualizado: $(TZ=America/Santiago date '+%d-%m %H:%M') (hora de Chile)"
      echo
      for t in "$@"; do
        # Ojo: hay que anclar la búsqueda a la línea de SECCIONES. Buscar '\"s3\":' suelto en el
        # archivo encuentra antes VIDEO_G0, que son cuadros de inicio en el video completo y no
        # totales de sección: para s1 da 0 y la división por cero deja el archivo sin escribir.
        n=$(python3 -c "
import re
src = open('casa_coihue_3d.py').read()
sec = re.search(r'^SECCIONES = \{(.*)\}', src, re.M).group(1)
print(int(re.search(r'\"$t\": (\d+)', sec).group(1)))")
        [ -z "$n" ] || [ "$n" -eq 0 ] && n=1
        # TOT_<tramo> pisa el total: cuando la seccion se reparte entre contenedores, este
        # contenedor rinde sólo un rango y el total de SECCIONES ya no es el suyo.
        eval "ov=\${TOT_$t:-}"
        [ -n "$ov" ] && n=$ov
        k=$(find frames_coihue/$t -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
        printf "  %s: %3d / %3d cuadros (%3d %%)\n" "$t" "$k" "$n" $((100 * k / n))
      done
      # Secciones repartidas en otros contenedores: sus cuadros no están en este disco, así que
      # el avance llega por mensaje y se deja en PROGRESO_paralelo.txt para que el usuario vea
      # el total en un solo archivo.
      # Las secciones que van en otros contenedores empujan su cuenta a avance/<tramo>.txt en la
      # rama; acá se leen con fetch, sin tocar el árbol de trabajo ni el render en curso.
      [ -f PROGRESO_paralelo.txt ] && cat PROGRESO_paralelo.txt
      if git fetch -q origin "$RAMA" 2>/dev/null; then
        # sólo los .txt de conteo: los contenedores suben también sus scripts a avance/
        for a in $(git ls-tree --name-only FETCH_HEAD avance/ 2>/dev/null | grep '\.txt$' | grep -v s3a); do
          git show "FETCH_HEAD:$a" 2>/dev/null
        done
      fi
      # s4 se excluye: son los cuadros compuestos por tools/plano_coihue.py, no render, y
      # aparecen de golpe (144 en un minuto), con lo que el ritmo marcaba cientos por hora.
      ritmo=$(find frames_coihue -path '*/s4/*' -prune -o -name 'f_*.png' -size +10k -mmin -60 -print 2>/dev/null | wc -l)
      [ "$ritmo" -gt 0 ] && printf "Ritmo: %d cuadros/hora\n" "$ritmo"
      if ps aux | grep "vista dron" | grep -v grep > /dev/null; then
        echo "Blender: renderizando"
      else
        echo "Blender: DETENIDO"
      fi
    } > PROGRESO_RENDER.txt.tmp && mv PROGRESO_RENDER.txt.tmp PROGRESO_RENDER.txt
    ult=$(ls -t frames_coihue/*/f_*.png 2>/dev/null | head -1)
    if [ -n "$ult" ] && [ "$(stat -c %s "$ult")" -gt 10240 ]; then
      ffmpeg -loglevel error -y -i "$ult" -vf scale=360:-1 PROGRESO_ultimo_cuadro.jpg
    fi
    sleep 60
  done
}
if [ -n "$SOLO_PROGRESO" ]; then   # reengancha el avance a un render que ya está corriendo
  progreso "$@"
  exit 0
fi
progreso "$@" &
PROG=$!
for t in "$@"; do
  mkdir -p frames_coihue/$t
  find frames_coihue/$t -name "f_*.png" -size -10k -delete
  "$PY" casa_coihue_3d.py -- --vista dron --tramo $t --out "$PWD/frames_coihue/$t/f_" \
    --res 720x1280 --samples 32 >> frames_coihue/$t/render.log 2>&1 < /dev/null
done
sleep 65
kill $PROG
