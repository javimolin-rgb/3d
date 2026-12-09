#!/usr/bin/env bash
# Empuja el avance de este contenedor (cola 102-240 de s3) a la rama cada 15 min,
# y relanza Blender si se murió. Sin gasto de tokens.
cd /home/user/3d || exit 1
R=javieramolin/dazzling-newton-r0ded6
CMD_RENDER='/home/user/3d/venv-bpy/bin/python casa_coihue_3d.py -- --vista dron --tramo s3 --desde 102 --hasta 215 --out /home/user/3d/frames_coihue/s3/f_ --res 720x1280 --samples 32'
while [ ! -f avance/STOP ]; do
  n=$(find frames_coihue/s3 -name "f_*.png" -size +10k | wc -l)
  printf "  s3 cola 102-215 : %3d / 114 cuadros\n" "$n" > avance/s3b.txt

  # Blender muerto y faltan cuadros -> relanzar desde el ultimo cuadro (use_overwrite=False)
  if [ "$n" -lt 114 ] && [ "$(ps aux | grep 'vista dron' | grep -v grep | wc -l)" -eq 0 ]; then
    find frames_coihue -name 'f_*.png' -size -10k -delete
    setsid nohup $CMD_RENDER >> frames_coihue/s3/render.log 2>&1 < /dev/null &
    echo "$(date -u +%FT%TZ) relanzado en n=$n" >> avance/relanzamientos.log
  fi

  # commit solo si cambio el conteo
  if ! git diff --quiet -- avance/s3b.txt 2>/dev/null || [ -z "$(git ls-files avance/s3b.txt)" ]; then
    git add avance/s3b.txt
    git commit -q -m "avance s3b: $n/114

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_013App5NavUMngJ2hUVDRZNX" 2>/dev/null
  fi

  for i in 1 2 3; do
    if git fetch -q origin "$R" 2>/dev/null; then
      # si el merge falla, abortarlo: nunca dejar el arbol en MERGING
      if git merge -q --no-edit FETCH_HEAD 2>/dev/null; then
        git push -q origin "HEAD:$R" 2>/dev/null && break
      else
        git merge --abort 2>/dev/null
      fi
    fi
    sleep 20
  done
  sleep 900
done
