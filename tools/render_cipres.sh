#!/usr/bin/env bash
# Renderiza las secciones del recorrido de dron de Casa Cipres (casa_cipres_3d.py --vista dron),
# en orden. Reanudable: borra los marcadores vacíos y salta los cuadros ya guardados.
# Avance legible en PROGRESO_RENDER.txt y PROGRESO_ultimo_cuadro.jpg (raíz del repo, ignorados por git).
# Uso: setsid nohup tools/render_cipres.sh s1 [s2 ...] > /dev/null 2>&1 &
#      (cuadros en frames_cipres/<sección>/f_*.png, registro en frames_cipres/<sección>/render.log)
PY=${PY:-python3}
cd "$(dirname "$0")/.."
progreso() {
  while true; do
    {
      echo "Render del recorrido de dron Casa Cipres"
      echo "Actualizado: $(TZ=America/Santiago date '+%d-%m %H:%M') (hora de Chile)"
      echo
      hechos=0; todos=0
      for t in "$@"; do
        n=$(python3 -c "import re;print(re.search(r'\"$t\": (\d+)', open('casa_cipres_3d.py').read()).group(1))")
        k=$(find frames_cipres/$t -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
        hechos=$((hechos + k)); todos=$((todos + n))
        printf "  %s: %3d / %3d cuadros (%3d %%)\n" "$t" "$k" "$n" $((100 * k / n))
      done
      echo
      printf "Total: %d / %d cuadros (%d %%)\n" "$hechos" "$todos" $((100 * hechos / todos))
      ritmo=$(find frames_cipres -name 'f_*.png' -size +10k -mmin -60 2>/dev/null | wc -l)
      if [ "$ritmo" -gt 0 ]; then
        falta=$(( (todos - hechos) * 60 / ritmo ))
        printf "Ritmo: %d cuadros/hora; faltan unas %d h %02d min\n" "$ritmo" $((falta / 60)) $((falta % 60))
      fi
      if ps aux | grep "vista dron" | grep -v grep > /dev/null; then
        echo "Blender: renderizando"
      else
        echo "Blender: DETENIDO"
      fi
    } > PROGRESO_RENDER.txt.tmp && mv PROGRESO_RENDER.txt.tmp PROGRESO_RENDER.txt
    ult=$(ls -t frames_cipres/*/f_*.png 2>/dev/null | head -1)
    if [ -n "$ult" ] && [ "$(stat -c %s "$ult")" -gt 10240 ]; then
      ffmpeg -loglevel error -y -i "$ult" -vf scale=360:-1 PROGRESO_ultimo_cuadro.jpg
    fi
    sleep 60
  done
}
progreso "$@" &
PROG=$!
for t in "$@"; do
  mkdir -p frames_cipres/$t
  find frames_cipres/$t -name "f_*.png" -size -10k -delete
  "$PY" casa_cipres_3d.py -- --vista dron --tramo $t --out "$PWD/frames_cipres/$t/f_" \
    --res 720x1280 --samples 32 >> frames_cipres/$t/render.log 2>&1 < /dev/null
done
sleep 65
kill $PROG
