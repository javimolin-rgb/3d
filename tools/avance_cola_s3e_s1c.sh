#!/bin/bash
cd /home/user/3d
R=javieramolin/dazzling-newton-r0ded6
while true; do
  n3=$(find frames_coihue/s3e -name 'f_*.png' -size +10k | wc -l)
  n1=$(find frames_coihue/s1c -name 'f_*.png' -size +10k | wc -l)
  c3=""; [ "$n3" -ge 5 ] && c3="  COMPLETO"
  c1=""; [ "$n1" -ge 3 ] && c1="  COMPLETO"
  printf '  s3 cola 211-215 : %3d /   5 cuadros%s\n' "$n3" "$c3" > avance/s3e.txt
  printf '  s1 cola 238-240 : %3d /   3 cuadros%s\n' "$n1" "$c1" > avance/s1c.txt
  git add avance/s3e.txt avance/s1c.txt 2>/dev/null
  if ! git diff --cached --quiet; then
    git -c user.name=claude -c user.email=noreply@anthropic.com commit -q -m "avance: cola s3e/s1c de Coihue" 2>/dev/null
    git fetch -q origin $R 2>/dev/null && git merge --no-edit -q FETCH_HEAD 2>/dev/null || git merge --abort 2>/dev/null
    git push -q origin HEAD:$R 2>/dev/null
  fi
  [ "$n3" -ge 5 ] && [ "$n1" -ge 3 ] && break
  sleep 300
done
