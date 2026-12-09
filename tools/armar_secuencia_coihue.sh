#!/usr/bin/env bash
# Pega los tramos de Casa Coihue en la secuencia final, sin recodificar.
#
# Coihue se renderizó repartida en seis contenedores, así que llega en siete pedazos en vez de
# cinco: s3 y s5 vienen partidas en dos. Cada pedazo se codificó por separado con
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
  output/casa_coihue_s1b.mp4   # 205-240
  output/casa_coihue_s2a.mp4
  output/casa_coihue_s2b.mp4
  output/casa_coihue_s3a.mp4
  output/casa_coihue_s3b.mp4
  output/casa_coihue_s3d.mp4   # 216-228: va ANTES que s3c, el orden es por cuadro, no alfabetico
  output/casa_coihue_s3c.mp4   # 229-240
  output/casa_coihue_s4.mp4
  output/casa_coihue_s5a.mp4
  output/casa_coihue_s5b.mp4
)
CUADROS=(204 36 144 48 101 114 13 12 144 87 105)  # lo que debe traer cada tramo; suman 1008 = 42 s a 24 fps
# Once piezas: s1 partida en dos (1-204, 205-240), s2 en dos (1-144, 145-192) y s3 en cuatro
# (1-101, 102-215, 216-228, 229-240). El reparto no fue de diseno: salio de que la flota
# reemplazo contenedores cada 2-3 h y las ramas caidas se le pasaron a los que estaban vivos.
# el tercer tramo de s3 salio de que el contenedor de 102-240 cayo en una maquina 2,1x mas lenta
# que el resto de la flota. Los empalmes internos (144|145, 101|102, 228|229) se verifican como
# los demas con tools/verificar_empalmes.py. El cuarto tramo de s3 salio de que un contenedor
# quedo libre y vivo mientras el del tramo largo arrastraba 2-3 h muertas por caida de host.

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
