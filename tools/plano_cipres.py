#!/usr/bin/env python3
"""Sección 4 del recorrido de Casa Ciprés: de la cenital con el techo cortado a la planta de arquitectura.

Mismo paso que en Huingán —de la que hereda esta casa—: toma el último cuadro de s3 (cenital
cortada, casa a lo largo de la pantalla), calza encima la planta sin cotas con las esquinas que
guarda el render (`frames_cipres/s3/plano.json`) y arma la transición, sin textos (para editar):
  cenital quieta -> el entorno se funde a Azul Origen y aparece la planta en líneas Niebla sobre la
  casa -> planta quieta -> vuelve a la cenital (empalma con el primer cuadro de s5).

**Sólo el primer piso.** La lámina que publica el sitio trae dos dibujos, "PRIMER PISO" y "SEGUNDO
PISO", pero el modelo que llegó del Drive es de un piso con doble altura: medida la geometría de
`assets/cipres/casa.blend`, por encima de 1,9 m no hay nada construido salvo la lámpara colgante.
Mostrar las dos plantas como en Boldo enseñaría un nivel que el recorrido 3D no tiene en ninguna
toma. Por eso `RECORTE` se queda con el bloque de arriba de la lámina.

La lámina es **PNG** bajado del sitio (no el PDF del Drive, que para esta casa no existe), así que
se abre directo en vez de pasarla por `pdftoppm`, y las líneas se engrosan con MinFilter(3) y no
con (9): a 56 px/m, un (9) deja paredes de 16 cm.

Va **espejada en vertical**: en esta lámina el eje Y del modelo crece hacia abajo del papel, al
revés que en el PDF de Huingán, y sin el espejo el dibujo cae girado sobre la casa.

Los tres números de calibración (PX0, PY0, PPM) son de esta lámina y de este recorte; no se heredan
de otra casa. `tools/calibrar_planta.py` por sí solo no los encuentra: su búsqueda converge a la
escala correcta pero se va de posición, porque la duna y el matorral alrededor de la casa le dan
más gradiente que las paredes. Se sacaron acotando la búsqueda a escalas físicamente posibles y al
dibujo caído sobre la casa, y se verificaron mirando la superposición.

Uso: python3 tools/plano_cipres.py [frames_cipres/s3] [frames_cipres/s4]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S3 = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "frames_cipres", "s3")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "frames_cipres", "s4")
LAMINA = os.path.join(ROOT, "assets", "cipres", "planta_sin_cotas.png")
L, D = 12.18, 9.24
RECORTE = (300, 258, 1100, 900)   # el bloque del 1er piso dentro de la lámina de 1400x1628
# origen del modelo (x = 0, y = 0) dentro del recorte ya espejado, y escala del dibujo
PX0, PY0, PPM = 63.25, 626.90, 56.210
# hasta dónde llega el dibujo, en metros del modelo: la terraza sobresale 1,6 m del fondo de la casa
MX0, MX1, MY0, MY1 = -0.6, L + 0.5, -0.3, 11.1
AZUL = np.array([1, 30, 47], float)          # Azul Origen #011E2F
NIEBLA = np.array([241, 244, 243], float)    # Niebla #F1F4F3
HOLD0, FADE_IN, HOLD1, FADE_OUT = 24, 36, 60, 24


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def planta_png():
    return (Image.open(LAMINA).convert("L").crop(RECORTE)
            .transpose(Image.FLIP_TOP_BOTTOM))


def main():
    frames = sorted(f for f in os.listdir(S3) if f.startswith("f_") and f.endswith(".png"))
    base = Image.open(os.path.join(S3, frames[-1])).convert("RGB")
    W, H = base.size
    info = json.load(open(os.path.join(S3, "plano.json")))
    sx, sy = W / info["res"][0], H / info["res"][1]
    o, ex, ey = (np.array(info["pts"][k]) * (sx, sy) for k in ("o", "x", "y"))
    # afín pantalla -> planta: pantalla = o + (ex - o) * x / L + (ey - o) * y / D, con
    # planta: px = PX0 + x * PPM, py = PY0 - y * PPM
    A = np.column_stack([(ex - o) / L, (ey - o) / D])          # 2x2: (x, y) metros -> pantalla
    Ainv = np.linalg.inv(A)
    M = np.array([[PPM, 0], [0, -PPM]]) @ Ainv
    off = np.array([PX0, PY0]) - M @ o
    plan = planta_png().filter(ImageFilter.MinFilter(3))       # líneas más gruesas: se leen a 720 px
    # se reduce con antialias a ~2 px por pixel de pantalla antes de la afín (sin escalones)
    ppm_scr = float(np.linalg.norm(ex - o)) / L
    k = min(1.0, 2.0 * ppm_scr / PPM)
    plan = plan.resize((round(plan.width * k), round(plan.height * k)), Image.LANCZOS)
    M, off = M * k, off * k
    # Image.transform AFFINE recibe (a, b, c, d, e, f): entrada = (a x + b y + c, d x + e y + f)
    warped = plan.transform((W, H), Image.AFFINE, (M[0, 0], M[0, 1], off[0], M[1, 0], M[1, 1], off[1]),
                            resample=Image.BICUBIC, fillcolor=255)
    ink = 1.0 - np.asarray(warped, float)[..., None] / 255.0   # 1 = línea negra del dibujo
    # máscara de la casa (para que la cenital se apague más lento sobre la casa que en el entorno)
    yy, xx = np.mgrid[0:H, 0:W]
    m = np.einsum("ij,jhw->ihw", Ainv, np.stack([xx - o[0], yy - o[1]]))
    # de la lámina sólo la planta (con terraza y pilotes): sin título, logo ni rótulo de hoja
    planta = ((m[0] > MX0) & (m[0] < MX1) & (m[1] > MY0) & (m[1] < MY1)).astype(float)[..., None]
    ink = ink * planta
    lamina = AZUL * (1 - ink) + NIEBLA * ink
    casa = ((m[0] > -0.3) & (m[0] < L + 0.3) & (m[1] > -0.3) & (m[1] < D + 1.8)).astype(float)[..., None]
    render = np.asarray(base, float)
    os.makedirs(OUT, exist_ok=True)
    n = HOLD0 + FADE_IN + HOLD1 + FADE_OUT
    for f in range(n):
        if f < HOLD0:
            a_env = a_casa = 0.0
        elif f < HOLD0 + FADE_IN:
            t = (f - HOLD0) / FADE_IN
            a_env, a_casa = smooth(t * 1.4), smooth(t * 1.4 - 0.4)
        elif f < HOLD0 + FADE_IN + HOLD1:
            a_env = a_casa = 1.0
        else:
            t = 1 - (f - HOLD0 - FADE_IN - HOLD1) / FADE_OUT
            a_env, a_casa = smooth(t * 1.4 - 0.4), smooth(t * 1.4)
        a = a_env * (1 - casa) + a_casa * casa
        img = render * (1 - a) + lamina * a
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"f_{f + 1:04d}.png"))
    print("listo:", n, "cuadros en", OUT)


main()
