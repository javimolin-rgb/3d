#!/usr/bin/env bash
# Pega los tramos de Casa Coihue en la secuencia final, sin recodificar.
#
# Coihue se renderizó repartida en seis contenedores, así que llega en trece pedazos en vez de
# cinco: s1 y s2 en dos, s3 y s5 en cuatro. Cada pedazo se codificó por separado con
# `LOOK=dia tools/armar_video.sh ... 24`, y eso vale porque la corrección de color de ese script
# **no depende del tiempo**: el `eq` es por cuadro y la viñeta va con `enable='lt(t,1000)'`, que
# con el valor por defecto está activa en todo el clip. Por eso los pedazos salen con el mismo
# look y se pegan con el demuxer `concat` con `-c copy`, sin perder una generación.
#
# El orden es s1 -> s2 -> s3 -> s4 -> s5, con s4 (la planta) entre la cenital y el alejamiento.
#
# Uso: tools/armar_secuencia_coihue.sh [salida.mp4]
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${1:-output/casa_coihue_secuencia.mp4}"
TRAMOS=(
  output/casa_coihue_s1a.mp4   # s1 1-204
  output/casa_coihue_s1b.mp4   # s1 205-240
  output/casa_coihue_s2a.mp4   # s2 1-144
  output/casa_coihue_s2b.mp4   # s2 145-192
  output/casa_coihue_s3a.mp4   # s3 1-101
  output/casa_coihue_s3b.mp4   # s3 102-215
  output/casa_coihue_s3d.mp4   # s3 216-228: va ANTES que s3c, el orden es por cuadro, no alfabetico
  output/casa_coihue_s3c.mp4   # s3 229-240
  output/casa_coihue_s4.mp4    # la planta calzada sobre la cenital
  output/casa_coihue_s5a.mp4   # s5 1-87
  output/casa_coihue_s5e.mp4   # s5 88-126
  output/casa_coihue_s5f.mp4   # s5 127-167
  output/casa_coihue_s5c.mp4   # s5 168-192
)
CUADROS=(204 36 144 48 101 114 13 12 144 87 39 41 25)  # suman 1008 = 42 s a 24 fps
# Trece piezas: s1 en dos (1-204, 205-240), s2 en dos (1-144, 145-192), s3 en cuatro (1-101,
# 102-215, 216-228, 229-240) y s5 en cuatro (1-87, 88-126, 127-167, 168-192).
#
# El reparto no fue de diseno. La casa se lanzo en seis contenedores en paralelo y la flota los
# reemplazo cada 2-3 h, con ~3 h muertas cada vez y un ciclo de trabajo medido de 38-43 %: las
# ramas caidas se le fueron pasando a las que estaban de pie, y de ahi los cortes raros. Despues
# el usuario pidio terminar en un solo contenedor para no gastar creditos en sesiones paralelas,
# asi que las piezas que seguian en discos de contenedores caidos (s1 205-240, s3 102-215 y
# s5 88-167) se re-renderizaron en uno solo. Los cortes que quedan son los que ya tenian cuadros
# entregados a los dos lados.
#
# Los doce empalmes internos se verifican con tools/verificar_empalmes.py sobre los PNG crudos y
# contra los vecinos inmediatos de CADA lado: la base local varia mucho dentro de una seccion
# (en s2, de 2,20 al arranque a 8,53 al final; en s5, 5,10 en el 168 y 1,67 en el 192), asi que
# una base medida en otra parte del clip hace leer un empalme limpio como un salto del 200 %.
# Verificados ya: 144|145 (-0,1 %) y 228|229 (-0,0 %).

falta=0
for t in "${TRAMOS[@]}"; do
  [ -s "$t" ] || { echo "FALTA: $t"; falta=1; }
done
[ "$falta" = 0 ] || { echo "No están todos los tramos."; exit 1; }

# Los parámetros de codificación tienen que coincidir o `concat -c copy` produce un archivo que
# algunos reproductores cortan en la juntura. Se comparan contra el primero.
ref=""
total=0
echo "tramo                              cuadros  esperados  codec/formato"
for i in "${!TRAMOS[@]}"; do
  t="${TRAMOS[$i]}"
  n=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames \
      -of csv=p=0 "$t")
  par=$(ffprobe -v error -select_streams v:0 \
        -show_entries stream=codec_name,width,height,pix_fmt,profile,level,r_frame_rate \
        -of csv=p=0 "$t")
  printf "%-34s %7s  %9s  %s\n" "$(basename "$t")" "$n" "${CUADROS[$i]}" "$par"
  [ "$n" = "${CUADROS[$i]}" ] || { echo "  ^ cuadros distintos de lo esperado"; falta=1; }
  if [ -z "$ref" ]; then ref="$par"; elif [ "$par" != "$ref" ]; then
    echo "  ^ no coincide con el primer tramo: no se puede pegar sin recodificar"; falta=1
  fi
  total=$((total + n))
done
[ "$falta" = 0 ] || { echo; echo "Revisar lo marcado antes de pegar."; exit 1; }

lista=$(mktemp)
for t in "${TRAMOS[@]}"; do printf "file '%s/%s'\n" "$PWD" "$t" >> "$lista"; done
ffmpeg -loglevel error -y -f concat -safe 0 -i "$lista" -c copy -movflags +faststart "$OUT"
rm -f "$lista"

n=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$OUT")
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT")
echo
echo "listo: $OUT"
printf "%s cuadros (suma de los tramos: %s), %.1f s\n" "$n" "$total" "$dur"
[ "$n" = 1008 ] || echo "OJO: la receta pide 1008 cuadros (42 s a 24 fps)"
