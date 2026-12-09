#!/bin/bash
cd /home/user/3d
while true; do
  nd=$(find frames_coihue/s5d -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
  ne=$(find frames_coihue/s5e -name 'f_*.png' -size +10k 2>/dev/null | wc -l)
  cd_=""; [ "$nd" -ge 5 ] && cd_="  COMPLETO"
  ce=""; [ "$ne" -ge 80 ] && ce="  COMPLETO"
  printf '  s5 cola 188-192 : %3d /   5 cuadros%s\n' "$nd" "$cd_" > avance/s5d.txt
  printf '  s5 resp 88-167  : %3d /  80 cuadros%s\n' "$ne" "$ce" > avance/s5e.txt
  git add avance/s5d.txt avance/s5e.txt 2>/dev/null
  if ! git diff --cached --quiet; then
    git -c user.name=claude -c user.email=noreply@anthropic.com commit -q -m "avance: respaldo de s5 (188-192 y 88-167)" 2>/dev/null
    git fetch -q origin javieramolin/dazzling-newton-r0ded6 2>/dev/null && git merge --no-edit -q FETCH_HEAD 2>/dev/null
    git push -q origin HEAD:javieramolin/dazzling-newton-r0ded6 2>/dev/null
  fi
  [ "$nd" -ge 5 ] && [ "$ne" -ge 80 ] && break
  sleep 300
done
