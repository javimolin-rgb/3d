#!/usr/bin/env python3
"""Verifica los empalmes de una sección repartida entre contenedores, sobre los PNG crudos.

Por qué crudos y no sobre el MP4: H.264 predice entre cuadros vecinos y achica la diferencia
entre los pares que caen dentro de un mismo archivo (x0,82 de media en Peumo), mientras que el
par del empalme cruza dos codificaciones y no recibe ese descuento. Medido sobre el MP4, un
empalme limpio puede leerse como un salto.

Y por qué contra los vecinos inmediatos: la diferencia entre cuadros vecinos **no es constante**
a lo largo de una toma, porque cambia con la velocidad de la cámara. En s5 de Peumo la base era
5,9 al principio y 7,8 junto al empalme: con la base vieja, un empalme limpio (+1,2 %) habría
leído +31 %.

Tampoco sirve comparar por md5 del PNG: Blender escribe `tEXt Date` y `tEXt RenderTime` dentro
del archivo, así que el hash difiere siempre aunque los píxeles sean idénticos.

Uso: python3 tools/verificar_empalmes.py <antes_-1> <antes> <despues> <despues_+1>
  antes_-1, antes      : los dos últimos cuadros del tramo de un contenedor
  despues, despues_+1  : los dos primeros del tramo del siguiente
Compara la diferencia del par del empalme (antes, despues) contra la media de las dos bases
locales, una de cada lado.
"""
import sys

import numpy as np
from PIL import Image


def dif(a, b):
    """Diferencia media absoluta RGB, sobre los píxeles, no sobre el archivo."""
    x = np.asarray(Image.open(a).convert("RGB"), np.int16)
    y = np.asarray(Image.open(b).convert("RGB"), np.int16)
    if x.shape != y.shape:
        sys.exit("resoluciones distintas: %s %s" % (x.shape, y.shape))
    return float(np.abs(x - y).mean())


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    a0, a1, b0, b1 = sys.argv[1:5]
    base_izq, empalme, base_der = dif(a0, a1), dif(a1, b0), dif(b0, b1)
    base = (base_izq + base_der) / 2
    print("base local antes del empalme : %7.3f" % base_izq)
    print("base local después           : %7.3f" % base_der)
    print("par del empalme              : %7.3f" % empalme)
    print("                               %+.1f %% sobre la base local (%.3f)"
          % (100 * (empalme / base - 1), base))
    # En Peumo, el empalme bueno quedó en +10 % en crudo y eso estaba dentro de la variación de la
    # serie; lo que se rechaza es un salto que se vea, no una diferencia de último bit (entre
    # contenedores distintos el núcleo de Cycles que elige la CPU del host cambia el último bit).
    if empalme > 1.35 * base:
        print("REVISAR: el par del empalme se sale de la variación de la serie")
    else:
        print("dentro de la variación de la serie")


main()
