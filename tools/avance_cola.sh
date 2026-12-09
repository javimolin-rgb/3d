#!/bin/bash
cd /home/user/3d
while true; do
  n2=$(find frames_coihue/s2 -name 'f_*.png' -size +10k | wc -l)
  n3=$(find frames_coihue/s3c -name 'f_*.png' -size +10k | wc -l)
  c2=""; [ "$n2" -ge 48 ] && c2="  COMPLETO"
  c3=""; [ "$n3" -ge 12 ] && c3="  COMPLETO"
  printf '  s2 cola 145-192 : %3d /  48 cuadros%s\n' "$n2" "$c2" > avance/s2b.txt
  printf '  s3 cola 229-240 : %3d /  12 cuadros%s\n' "$n3" "$c3" > avance/s3c.txt
  git add avance/s2b.txt avance/s3c.txt 2>/dev/null
  if ! git diff --cached --quiet; then
    git -c user.name=claude -c user.email=noreply@anthropic.com commit -q -m "avance: cola s2/s3 de Coihue" 2>/dev/null
    git fetch -q origin javieramolin/dazzling-newton-r0ded6 2>/dev/null && git merge --no-edit -q FETCH_HEAD 2>/dev/null
    git push -q origin HEAD:javieramolin/dazzling-newton-r0ded6 2>/dev/null
  fi
  [ "$n2" -ge 48 ] && [ "$n3" -ge 12 ] && break
  sleep 300
done
