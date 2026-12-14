"""Convierte un OBJ de SketchUp (via ImageToStl) en el STL binario que espera el resto del flujo.

Casa Ciprés no llegó como STL sino como **OBJ + MTL + 310 texturas** (`ImageToStl.com_Modelo+
Casa++Cipres.zip` del Drive). El OBJ trae la misma geometría que un STL pero además:

- viene partido en **982.332 objetos** de una cara cada uno (`o obj1`, `o obj2`, ...), que ningún
  importador digiere: hay que fundirlos en una sola malla;
- trae **materiales**, y entre ellos los que tienen `d < 1` son los **vidrios**. Eso es información
  que el STL pierde y que la revisión 1 de `CLAUDE.md` (puertas y ventanas que "no aparecen")
  necesita, así que se guarda aparte en un JSON con los tramos de caras de cada material.

Produce:
  <salida>.stl   STL binario en mm, una sola malla, triángulos en el mismo orden que el OBJ
  <salida>.json  {"materiales": {nombre: {d, Kd, textura}}, "tramos": [[material, inicio, n], ...]}

Uso: python3 tools/obj_a_stl.py "<entrada>.obj" assets/cipres/modelo_cipres.stl
"""
import json
import struct
import sys

import numpy as np


def leer_mtl(ruta):
    mats, cur = {}, None
    try:
        f = open(ruta, encoding="utf-8", errors="replace")
    except OSError:
        return mats
    with f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "newmtl":
                cur = p[1]
                mats[cur] = {"d": 1.0, "Kd": [1.0, 1.0, 1.0], "textura": None}
            elif cur is None:
                continue
            elif p[0] == "d":
                mats[cur]["d"] = float(p[1])
            elif p[0] == "Kd":
                mats[cur]["Kd"] = [round(float(x), 4) for x in p[1:4]]
            elif p[0] == "map_Kd":
                mats[cur]["textura"] = p[-1]
    return mats


def leer_obj(ruta):
    """Vértices (N,3) en mm, caras (M,3) base 0, y tramos [(material, inicio, n)]."""
    vs, fs, tramos = [], [], []
    mtl, cur = None, None
    with open(ruta, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line[:2] == "v ":
                vs.append(line.split()[1:4])
            elif line[:2] == "f ":
                p = line.split()
                fs.append([p[1].partition("/")[0], p[2].partition("/")[0],
                           p[3].partition("/")[0]])
            elif line[:7] == "usemtl ":
                m = line.split()[1]
                if cur != m:
                    tramos.append([m, len(fs), 0])
                    cur = m
            elif line[:7] == "mtllib ":
                mtl = line[7:].strip()
    v = np.array(vs, dtype=np.float64)
    t = np.array(fs, dtype=np.int64) - 1
    for i, tr in enumerate(tramos):
        fin = tramos[i + 1][1] if i + 1 < len(tramos) else len(fs)
        tr[2] = fin - tr[1]
    return v, t, [tr for tr in tramos if tr[2]], mtl


def escribir_stl(ruta, tri):
    """STL binario con normales calculadas. tri: (M,3,3) en mm."""
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    rec = np.zeros((len(tri), 50), dtype=np.uint8)
    rec[:, :48] = np.concatenate([n[:, None, :], tri], axis=1) \
        .astype(np.float32).reshape(-1, 12).view(np.uint8)
    with open(ruta, "wb") as f:
        f.write(b"Neorigen OBJ->STL".ljust(80, b"\0"))
        f.write(struct.pack("<I", len(tri)))
        f.write(rec.tobytes())


if __name__ == "__main__":
    ent, sal = sys.argv[-2], sys.argv[-1]
    v, t, tramos, mtl = leer_obj(ent)
    base = ent.rsplit("/", 1)[0] if "/" in ent else "."
    mats = leer_mtl(f"{base}/{mtl}") if mtl else {}
    escribir_stl(sal, v[t])
    usados = {tr[0] for tr in tramos}
    # Cajas (en metros) de cada material translúcido: es lo que el extractor necesita para saber
    # qué paños son de vidrio sin tener que adivinarlo por el espesor.
    vidrio = sorted(k for k in usados if mats.get(k, {}).get("d", 1.0) < 1.0)
    ids = [i for tr in tramos if tr[0] in set(vidrio) for i in range(tr[1], tr[1] + tr[2])]
    cajas = []
    if ids:
        tri = v[t[ids]] / 1000.0
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        ln = np.linalg.norm(nrm, axis=1)
        area = ln / 2.0
        eje = np.abs(nrm).argmax(1)
        ctr = tri.mean(1)
        plano = np.round(ctr[np.arange(len(tri)), eje] * 100).astype(int)   # a 1 cm
        for (e, q) in sorted(set(zip(eje.tolist(), plano.tolist()))):
            m = (eje == e) & (plano == q)
            # sólo planos de verdad: la normal de la cara tiene que mirar casi de frente al eje
            if (np.abs(nrm[m, e]) / np.maximum(ln[m], 1e-12)).mean() < 0.9:
                continue
            pts = tri[m].reshape(-1, 3)
            cajas.append({"eje": "xyz"[e], "pos": round(float(ctr[m][:, e].mean()), 4),
                          "area": round(float(area[m].sum()), 3), "caras": int(m.sum()),
                          "lo": [round(float(x), 3) for x in pts.min(0)],
                          "hi": [round(float(x), 3) for x in pts.max(0)]})
    with open(sal.rsplit(".", 1)[0] + ".json", "w") as f:
        json.dump({"materiales": {k: m for k, m in mats.items() if k in usados},
                   "planos_vidrio": cajas, "tramos": tramos}, f)
    cv = sum(tr[2] for tr in tramos if tr[0] in set(vidrio))
    print(f"{len(v)} vertices, {len(t)} triangulos, {len(usados)} materiales en uso")
    print(f"{len(vidrio)} materiales translucidos (d<1) -> {cv} triangulos de vidrio "
          f"en {len(cajas)} planos")
    print("bbox mm", v.min(0).round(1), v.max(0).round(1), "span", (v.max(0) - v.min(0)).round(1))
