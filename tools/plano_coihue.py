#!/usr/bin/env python3
"""Sección 4 del recorrido de Casa Coihue: de la cenital con el techo cortado a la planta de arquitectura.

Toma el último cuadro de s3 (cenital cortada, casa a lo largo de la pantalla) y la planta sin cotas
(assets/coihue/planta_sin_cotas.png), la calza encima con los puntos que guarda el render de s3
(frames_coihue/s3/plano.json) y arma la transición, sin textos (para editar):
  cenital quieta -> el entorno se funde a Azul Origen y aparece la planta en líneas Niebla sobre la
  casa -> planta quieta -> vuelve a la cenital (empalma con el primer cuadro de s5).

Casa Coihue es de **un solo piso**, así que acá no va la lámina de dos plantas lado a lado que
cierra Boldo: la planta se queda calzada sobre la casa, que es lo que hace Peumo.

Uso: python3 tools/plano_coihue.py [frames_coihue/s3] [frames_coihue/s4]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S3 = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "frames_coihue", "s3")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "frames_coihue", "s4")
# La lámina es **PNG bajada del sitio**, no el PDF del Drive: se abre directo en vez de pasarla por
# pdftoppm. Eso cambia la escala de trabajo y con ella el engrosado de líneas, ver MinFilter abajo.
LAMINA = os.path.join(ROOT, "assets", "coihue", "planta_sin_cotas.png")
L, D = 19.81, 13.76
# Posición del origen del modelo dentro de la lámina, y escala del dibujo. No medir a ojo ni
# heredar los de otra casa: cada lámina tiene su encuadre y su escala. Salen de
# `tools/calibrar_planta.py frames_coihue/s3 assets/coihue/planta_sin_cotas.png todo 19.81 13.76`
# con FRANJA=0.13 (la banda azul de marca del encabezado es un bloque de tinta grande y sin
# estructura, y le compite al dibujo en la correlación). A lo que imprime hay que **sumarle lo
# recortado**: int(1628 * 0.13) = 211 filas, así que PY0 = 1149,8 + 211.
# Alineación 7,91, y el diagnóstico muestra las paredes del dibujo sobre los muros del modelo y
# hasta los muebles dibujados sobre los del 3D (camas, sofá, mesa, cocina).
PX0, PY0, PPM = 79.3, 1360.8, 64.1
# Recorte de la lámina, en metros del modelo. Ojo: NO son 0..L y 0..D. Medido sobre esta lámina por
# el calibrador, el dibujo va de -0,30 a 19,77 en x y de -0,18 a 13,69 en y, o sea calza casi
# exacto con la caja del modelo. El recorte deja fuera el encabezado de marca, que en metros del
# modelo cae entre y 17,9 y 21,2 (la banda azul con el logo y "PLANTA Y DISTRIBUCIÓN").
MX0, MX1 = -0.45, 19.95
MY0, MY1 = -0.40, 13.90
AZUL = np.array([1, 30, 47], float)          # Azul Origen #011E2F
NIEBLA = np.array([241, 244, 243], float)    # Niebla #F1F4F3
HOLD0, FADE_IN, HOLD1, FADE_OUT = 24, 36, 60, 24     # 144 cuadros = 6 s a 24 fps
# Desvanecimiento diferencial (el entorno se apaga antes que la casa, para que la atención caiga
# sobre ella): acá va apagado, como en Peumo y Boldo. Cualquier diferencia de ritmo entre casa y
# entorno deja un contorno alrededor de la silueta, y el borde de la planta cae sobre el trigal,
# que es textura fina y de contraste alto: el halo se nota más que sobre arena.
DIFERENCIAL = False


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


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
    # para cada pixel de pantalla: metros = Ainv @ (p - o); planta = (PX0 + mx * PPM, PY0 - my * PPM)
    M = np.array([[PPM, 0], [0, -PPM]]) @ Ainv
    off = np.array([PX0, PY0]) - M @ o
    # MinFilter(3) y no (9): la lámina del sitio son 64 px/m contra los 374 px/m de un PDF a 300
    # dpi, así que con 9 las paredes saldrían de catorce centímetros. Con 3 la línea llega a la
    # pantalla en unos 2,4 px, que es lo que se lee a 720 px de ancho.
    plan = Image.open(LAMINA).convert("L").filter(ImageFilter.MinFilter(3))
    # se reduce con antialias a ~2 px por pixel de pantalla antes de la afín (sin escalones)
    ppm_scr = float(np.linalg.norm(ex - o)) / L
    k = min(1.0, 2.0 * ppm_scr / PPM)
    plan = plan.resize((round(plan.width * k), round(plan.height * k)), Image.LANCZOS)
    M, off = M * k, off * k
    # Image.transform AFFINE recibe (a, b, c, d, e, f): entrada = (a x + b y + c, d x + e y + f)
    warped = plan.transform((W, H), Image.AFFINE, (M[0, 0], M[0, 1], off[0], M[1, 0], M[1, 1], off[1]),
                            resample=Image.BICUBIC, fillcolor=255)
    ink = 1.0 - np.asarray(warped, float)[..., None] / 255.0      # 1 = línea negra del dibujo
    yy, xx = np.mgrid[0:H, 0:W]
    m = np.einsum("ij,jhw->ihw", Ainv, np.stack([xx - o[0], yy - o[1]]))
    # de la lámina sólo la planta (con terraza y porche): sin encabezado, logo ni rótulos de hoja
    planta = ((m[0] > MX0) & (m[0] < MX1) & (m[1] > MY0) & (m[1] < MY1)).astype(float)[..., None]
    ink = ink * planta
    lamina = AZUL * (1 - ink) + NIEBLA * ink
    if DIFERENCIAL:
        # la silueta sale de la tinta misma (cierre morfológico que rellena los recintos), no de un
        # rectángulo: el rectángulo de 0..L x 0..D es más grande que la casa, ver MX0/MY0 arriba
        sil = Image.fromarray((np.clip(ink[..., 0], 0, 1) * 255).astype(np.uint8))
        sil = sil.filter(ImageFilter.MaxFilter(45)).filter(ImageFilter.MinFilter(31))
        casa = np.asarray(sil.filter(ImageFilter.GaussianBlur(6)), float)[..., None] / 255.0
        casa = np.clip(casa * 1.6, 0.0, 1.0)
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
        a = a_env * (1 - casa) + a_casa * casa if DIFERENCIAL else a_env
        img = render * (1 - a) + lamina * a
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"f_{f + 1:04d}.png"))
    print("listo:", n, "cuadros en", OUT)


main()
