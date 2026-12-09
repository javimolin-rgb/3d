#!/usr/bin/env bash
# Pega los tramos de Casa Coihue en la secuencia final, sin recodificar.
#
# Coihue se renderizó repartida en seis contenedores, así que llega en catorce pedazos en vez de
# cinco: s2 en dos, s1 y s5 en tres, s3 en cinco. Cada pedazo se codificó por separado con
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
  output/casa_coihue_s1a.mp4   # 1-204
  output/casa_coihue_s1b.mp4   # 205-237
  output/casa_coihue_s1c.mp4   # 238-240
  output/casa_coihue_s2a.mp4
  output/casa_coihue_s2b.mp4
  output/casa_coihue_s3a.mp4
  output/casa_coihue_s3b.mp4   # 102-210
  output/casa_coihue_s3e.mp4   # 211-215
  output/casa_coihue_s3d.mp4   # 216-228: va ANTES que s3c, el orden es por cuadro, no alfabetico
  output/casa_coihue_s3c.mp4   # 229-240
  output/casa_coihue_s4.mp4
  output/casa_coihue_s5a.mp4
  output/casa_coihue_s5b.mp4   # 88-167
  output/casa_coihue_s5c.mp4   # 168-192
)
CUADROS=(204 33 3 144 48 101 109 5 13 12 144 87 80 25)  # lo que debe traer cada tramo; suman 1008 = 42 s a 24 fps
# Catorce piezas: s1 en tres (1-204, 205-237, 238-240), s2 en dos (1-144, 145-192), s3 en
# cinco (1-101, 102-210, 211-215, 216-228, 229-240) y s5 en tres (1-87, 88-167, 168-192). El reparto no fue de diseno: salio de que la flota
# reemplazo contenedores cada 2-3 h y las ramas caidas se le pasaron a los que estaban vivos.
# el tercer tramo de s3 salio de que el contenedor de 102-240 cayo en una maquina 2,1x mas lenta
# que el resto de la flota. Los once empalmes internos (204|205, 144|145, 101|102, 215|216, 228|229, 167|168 y los
# demas) se verifican como
# los demas con tools/verificar_empalmes.py. El cuarto tramo de s3 salio de que un contenedor
# quedo libre y vivo mientras el del tramo largo arrastraba 2-3 h muertas por caida de host.
# s5 tambien quedo en tres (1-87, 88-167, 168-192) por lo mismo: la cola de s5 llevaba 8 h caida
# y se le paso a un contenedor que acababa de cerrar s2 y seguia de pie. Las dos colas de ocho
# cuadros (s3 211-215 y s1 238-240) salieron de lo mismo: ocho cuadros en manos de un contenedor
# vivo valen ~40 min, contra 2-8 h de espera en una rama caida, y una caida a mitad de camino en
# un tramo de ocho cuadros cuesta minutos, no horas. El rango vigente de cada tramo esta en
# rango/coihue.txt, que es lo que un contenedor debe leer al relanzarse.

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
