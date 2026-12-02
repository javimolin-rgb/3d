"""Convierte el modelo STL de Casa Coihue en una casa con materiales, lista para casa_coihue_3d.py.

Mismo criterio que tools/extraer_peumo_stl.py (ver ahí el detalle del recentrado y de los rayos
que deciden qué cara mira al exterior). Lo que cambia es la planta, que acá es **de un solo piso y
muy larga**: 19,81 m de frente por 13,76 de fondo, la más ancha de las nueve.

El STL vino limpio (0 restos) y casi centrado: esquina en x = 0, y = 0, z = -0,34.

El techo lleva material propio (`Co_Techo`) y no el mismo del revestimiento: en las fotos de
Neorigen las dos cosas son oscuras pero la textura corre distinto —tabla vertical en el muro,
junta alzada en el sentido de la pendiente en el techo—, y con un solo material las tablas del
muro salían acostadas.

Las zonas NO se suponen: salen de medir la lámina `assets/coihue/planta_sin_cotas.png`
(64,5 px/m, muros detectados por su relleno gris). Es la corrección que dejó pendiente Casa Boldo,
donde se supusieron tres franjas transversales y la planta real repartía los recintos a lo largo.

Planta medida (x = 0..19,81 de izquierda a derecha, y = 0 en el borde de la terraza, y = 13,76 en
el fondo del porche), en dos bandas a lo largo:
  terraza    y < 3,13  (corrida, todo el frente, bajo el alero)
  banda frente  y 3,13..8,30   dormitorio 1 x < 4,10 · living 4,10..9,50 · comedor 9,50..13,50 ·
                               cocina 13,50..15,30 · dormitorio 2 x > 15,30
  banda fondo   y 8,30..11,50  W.Cl. x < 3,10 · baño 1 3,10..5,30 · escritorio 5,30..8,00 ·
                               lavadero 8,00..13,60 · chiflonera/baño vis. 13,60..15,25
  derecha    dormitorio 3 x > 15,30 e y > 9,50 · baño 2 x > 17,40 e y 8,30..9,50
  porche     y > 11,50 y x < 15,00 (el acceso)

Uso:
  python tools/extraer_coihue_stl.py -- "stl/Casa Coihue + ventana.stl" assets/coihue/casa.blend
"""
import sys

import bpy  # noqa: E402  (bpy debe importarse antes que bmesh)
import bmesh
import numpy as np
from mathutils.bvhtree import BVHTree

stl, out = sys.argv[-2], sys.argv[-1]
MAX_FACES = 2500
HOLGURA = 2.0                     # igual que tools/medir_stl.py
PISO = None                       # se mide del propio STL (ver más abajo)
Y_VID = 3.13                      # frente vidriado: donde termina la terraza
Y_SERV = 8.30                     # tabique entre la banda del frente y la de servicio
Y_FONDO = 11.50                   # fondo del cuerpo; de ahí al 13,76 es porche
Y_D3 = 9.50                       # el dormitorio 3 arranca más adelante que la banda de servicio
X_D1 = 4.10                       # dormitorio 1 | living
X_LIV = 9.50                      # living | comedor
X_COM = 13.50                     # comedor | cocina
X_ALA = 15.30                     # cocina | dormitorio 2  (y el tabique del ala derecha)
X_B1 = 5.30                       # baño 1 | escritorio
X_ESC = 8.00                      # escritorio | lavadero
X_LAV = 13.60                     # lavadero | chiflonera
X_WCL = 3.10                      # W.Cl. | baño 1
X_B2 = 17.40                      # baño 2 (esquina derecha de la banda de servicio)
X_PORCHE = 15.00                  # el porche no llega al ala derecha
bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, rough, metal=0.0, emit=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (1.0, 0.75, 0.45, 1)
        b.inputs["Emission Strength"].default_value = emit
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


# Paleta Neorigen, igual que Peumo (casa_coihue_3d.py reemplaza por nombre los que llevan textura).
M = {
    "chapa": mat("Co_ChapaNegra", (0.018, 0.018, 0.02), 0.45, 0.3),
    "techo": mat("Co_Techo", (0.020, 0.018, 0.017), 0.40, 0.4),
    "madera": mat("Co_MaderaFachada", (0.55, 0.4, 0.26), 0.6),
    "cielo": mat("Co_MaderaCielo", (0.55, 0.4, 0.26), 0.6),
    "deck": mat("Co_Deck", (0.4, 0.27, 0.16), 0.6),
    "decknegro": mat("Co_DeckBorde", (0.05, 0.045, 0.04), 0.7),
    "piso": mat("Co_PisoInterior", (0.5, 0.36, 0.23), 0.45),
    "muroint": mat("Co_MuroInterior", (0.6, 0.46, 0.31), 0.6),
    "pilote": mat("Co_Pilote", (0.55, 0.54, 0.52), 0.9),
    "marco": mat("Co_MarcoNegro", (0.012, 0.012, 0.013), 0.35, 0.6),
    "vidrio": mat("Co_Vidrio", (0.9, 0.92, 0.92), 0.02),
    "puerta": mat("Co_PuertaMadera", (0.36, 0.23, 0.13), 0.5),
    "telaClara": mat("Co_TelaClara", (0.62, 0.6, 0.56), 0.95, sheen=0.4),
    "telaMedia": mat("Co_TelaGris", (0.3, 0.29, 0.28), 0.95, sheen=0.4),
    "sabanas": mat("Co_Sabanas", (0.82, 0.8, 0.77), 0.9, sheen=0.3),
    "maderaOsc": mat("Co_MaderaOscura", (0.14, 0.08, 0.045), 0.5),
    "maderaClara": mat("Co_MaderaClara", (0.55, 0.4, 0.26), 0.55),
    "negro": mat("Co_NegroMate", (0.025, 0.025, 0.027), 0.6),
    "ceramica": mat("Co_Ceramica", (0.85, 0.85, 0.83), 0.15),
    "acero": mat("Co_Acero", (0.6, 0.6, 0.62), 0.25, 1.0),
    "planta": mat("Co_Planta", (0.06, 0.16, 0.05), 0.6),
    "lampara": mat("Co_Lampara", (0.95, 0.85, 0.7), 0.4, emit=6.0),
}
ORDEN = list(M)


def plano(c, n):
    """Pendiente e intercepto (z en x = 0) del plano de una cara inclinada."""
    s = -n.x / n.z
    return round(s, 2), c.z - s * c.x


def plano_y(c, n):
    """Igual, pero para un techo cuya cumbrera corre en el eje X (faldones hacia +-Y)."""
    s = -n.y / n.z
    return round(s, 2), c.z - s * c.y


def afuera(bvh, c, n):
    """(exterior, hacia_afuera) de una cara: el lado por el que el rayo escapa del casco es el
    de afuera. Las normales del STL no son confiables, así que manda la dirección que vuelve."""
    esc = []
    for d in (n, -n):
        hit = bvh.ray_cast(c + d * 0.02, d, 60.0)[0]
        esc.append(hit is None)
    if esc[0] and not esc[1]:
        return True, n
    if esc[1] and not esc[0]:
        return True, -n
    return False, n          # encerrada (adentro) o suelta: se trata como interior


def casco_cara(c, n, bvh, techo, piso):
    """Material de una cara del casco, por su posición y por hacia dónde da."""
    ext, o = afuera(bvh, c, n)
    inclinada = 0.08 < abs(n.z) < 0.995 and c.z > piso + 1.4
    if inclinada:
        # Faldones del techo. A diferencia de Peumo no se decide por el plano del faldón: acá la
        # cumbrera corre en el eje **Y** (el techo cae a lo ancho, en X), y agrupar por el plano
        # en Y mandaba todo el techo a un mismo grupo y lo pintaba de cielo raso. El test de
        # rayos ya sabe qué cara mira al exterior, así que basta con eso: la que escapa hacia
        # arriba es la chapa, la de abajo es el cielo interior.
        return "techo" if ext and o.z > 0 else "cielo"
    if abs(n.z) > 0.9:                                       # caras horizontales
        if c.z < piso + 0.15:
            if o.z < 0:
                return "decknegro"                           # sotabanco del piso y del deck
            return "deck" if ext else "piso"                 # deck a cielo abierto / piso interior
        return "chapa" if ext and o.z > 0 else "cielo"
    if c.z < piso - 0.08:                                    # bajo el piso
        return "pilote" if ext else "decknegro"
    if not ext:
        return "muroint"
    if abs(o.y) > 0.7 and (c.y < Y_VID + 0.12 or c.y > Y_FONDO - 0.12):
        return "madera"                                      # testero de la terraza y del porche
    return "chapa"                                           # el resto de la envolvente


def clasificar(x0, x1, y0, y1, z0, z1, nf, area, piso):
    """Material de una pieza suelta, por forma y por recinto (planta medida de la lámina)."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    ext = sorted((dx, dy, dz))
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    if ext[0] < 0.012 and area > 0.25:
        return "vidrio"                                       # paños de cristal
    if dz > 1.8 and ext[0] < 0.09 and 0.5 < ext[1] < 1.2:
        return "puerta"
    fachada = y1 < Y_VID + 0.25 or y0 > Y_FONDO - 0.25 or x1 < 0.9 or x0 > 18.9
    if fachada and ext[0] < 0.2 and z1 > piso + 0.4:
        return "marco"                                        # perfilería de ventanas
    if ext[2] > 0.4 and ext[1] < 0.08:
        return "negro" if z1 < piso + 1.2 else "marco"        # patas, barandas, perfiles
    if z0 < piso - 0.2 and (y1 < Y_VID or y0 > Y_FONDO):
        return "deck"                                         # escaleras de terraza y porche
    if cy < Y_VID:                                            # ---- terraza corrida
        if nf > 2000:
            return "telaClara"
        return "planta" if dz > 0.5 and ext[0] < 0.6 and z0 > piso else "negro"
    if cy > Y_FONDO and cx < X_PORCHE:                        # ---- porche de acceso
        return "deck" if dz < 0.3 else "negro"
    # ------------------------------------------------- ala derecha: dormitorios 2 y 3, baños
    if cx > X_ALA:
        if cy > Y_D3 or (cy > Y_SERV and cx < X_B2):          # dormitorio 3
            if nf > 2500 or (dx > 1.0 and dy > 1.0 and z1 < piso + 0.9):
                return "sabanas" if z1 > piso + 0.5 else "maderaOsc"
            if z0 > piso + 1.5 and ext[2] < 0.6:
                return "lampara"
            return "maderaOsc" if z1 < piso + 0.9 else "maderaClara"
        if cy > Y_SERV:                                       # baño 2
            return "ceramica" if nf > 300 else "maderaClara"
        if nf > 2500 or (dx > 1.0 and dy > 1.0 and z1 < piso + 0.9):   # dormitorio 2
            return "sabanas" if z1 > piso + 0.5 else "maderaOsc"
        if z0 > piso + 1.5 and ext[2] < 0.6:
            return "lampara"
        return "maderaOsc" if z1 < piso + 0.9 else "maderaClara"
    # ------------------------------------------------- banda de servicio, al fondo
    if cy > Y_SERV:
        if cx > X_LAV:
            return "ceramica" if nf > 300 else "maderaClara"  # chiflonera y baño de visitas
        if cx > X_ESC:                                        # lavadero
            if dz < 0.09 and piso + 0.7 < z0 < piso + 1.15:
                return "ceramica"                             # cubiertas
            return "acero" if ext[2] < 0.45 and nf > 200 else "maderaOsc"
        if cx > X_B1:                                         # escritorio
            return "maderaOsc" if z1 < piso + 0.9 else "maderaClara"
        if cx > X_WCL:                                        # baño 1
            return "ceramica" if nf > 300 else "maderaClara"
        return "maderaClara"                                  # W.Cl. y closets
    # ------------------------------------------------- banda del frente
    if cx < X_D1:                                             # dormitorio 1
        if nf > 2500 or (dx > 1.0 and dy > 1.0 and z1 < piso + 0.9):
            return "sabanas" if z1 > piso + 0.5 else "maderaOsc"
        if z0 > piso + 1.5 and ext[2] < 0.6:
            return "lampara"
        return "maderaOsc" if z1 < piso + 0.9 else "maderaClara"
    if cx > X_COM:                                            # cocina
        if dz < 0.09 and piso + 0.7 < z0 < piso + 1.15:
            return "ceramica"                                 # cubiertas
        return "acero" if ext[2] < 0.45 and nf > 200 else "maderaOsc"
    if z0 > piso + 1.6 and ext[2] < 0.6:
        return "lampara"                                      # colgantes del living y el comedor
    if nf > 1800:
        return "telaClara" if dx > 0.9 or dy > 0.9 else "telaMedia"
    return "maderaOsc"                                        # ---- living y comedor


# ------------------------------------------------------------------ importar, limpiar, recentrar
bpy.ops.wm.stl_import(filepath=stl, global_scale=0.001)
src = bpy.context.selected_objects[0]
bpy.ops.object.transform_apply(scale=True)
me = src.data
co = np.empty(len(me.vertices) * 3)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
idx = np.empty(len(me.polygons) * 3, dtype=np.int32)
me.polygons.foreach_get("vertices", idx)
ctr = co[idx.reshape(-1, 3)].mean(1)
lo, hi = np.percentile(ctr, 0.5, axis=0), np.percentile(ctr, 99.5, axis=0)
dentro = np.all((ctr >= lo - HOLGURA) & (ctr <= hi + HOLGURA), axis=1)
vv = co[idx.reshape(-1, 3)][dentro].reshape(-1, 3)
mn, mx = vv.min(0), vv.max(0)
L, D_CASA, H = mx - mn
print("CASA  %.2f x %.2f x %.2f m   esquina del STL (%.2f, %.2f, %.2f)  restos: %d tri"
      % (L, D_CASA, H, *mn, (~dentro).sum()))
src.location = (-mn[0], -mn[1], -mn[2])
bpy.ops.object.transform_apply(location=True)

bpy.context.view_layer.objects.active = src
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.separate(type="LOOSE")
bpy.ops.object.mode_set(mode="OBJECT")
obs = list(bpy.context.scene.objects)
print("piezas sueltas:", len(obs))

# ------------------------------------------------------------------ casco
casco = max(obs, key=lambda o: o.dimensions.x * o.dimensions.y * o.dimensions.z)
casco.name = "Coihue_Casco"
for k in ORDEN:
    casco.data.materials.append(M[k])
bm = bmesh.new()
bm.from_mesh(casco.data)

# piso terminado: la cota horizontal con más superficie en la mitad baja del casco
areas = {}
for f in bm.faces:
    if abs(f.normal.z) > 0.9:
        c = f.calc_center_median()
        if c.z < H * 0.5:
            areas[round(c.z, 2)] = areas.get(round(c.z, 2), 0.0) + f.calc_area()
PISO = max(areas, key=areas.get) if areas else 0.0
print("PISO terminado en z = %.2f  (%.0f m2 de losa)" % (PISO, areas.get(PISO, 0)))

# Faldones: se prueban los dos ejes y gana el que dé pendiente real, así el script sirve igual
# para una cumbrera que corra en X o en Y (la de Coihue corre en Y: el techo cae a lo ancho).
techo = {}
for eje, fn in (("X", plano), ("Y", plano_y)):
    acc = {}
    for f in bm.faces:
        c = f.calc_center_median()
        if 0.08 < abs(f.normal.z) < 0.995 and c.z > PISO + 1.4 and f.calc_area() > 0.05:
            s, zi = fn(c, f.normal)
            acc.setdefault(s, []).append(zi)
    pend = [s for s in acc if abs(s) > 0.02]
    print("faldones en %s: %s" % (eje, sorted((s, round(max(v), 2)) for s, v in acc.items())[:6]))
    if pend:
        techo = {s: max(v) for s, v in acc.items()}
        faldones = sorted(techo.items(), key=lambda kv: -kv[1])
        if len(faldones) >= 2:
            (s1, z1), (s2, z2) = faldones[0], faldones[1]
            if s1 != s2:
                cc = (z2 - z1) / (s1 - s2)
                print("CUMBRERA en %s = %.2f, z = %.2f   (faldones %.1f° y %.1f°)"
                      % (eje, cc, z1 + s1 * cc, abs(np.degrees(np.arctan(s1))),
                         abs(np.degrees(np.arctan(s2)))))
        else:
            print("  una sola agua: %.1f°" % abs(np.degrees(np.arctan(pend[0]))))
bvh = BVHTree.FromBMesh(bm)
for f in bm.faces:
    f.material_index = ORDEN.index(casco_cara(f.calc_center_median(), f.normal, bvh, techo, PISO))
bm.to_mesh(casco.data)
bm.free()
print("casco: %d caras  dim %.2f %.2f %.2f" % (len(casco.data.polygons), *casco.dimensions))

# ------------------------------------------------------------------ piezas sueltas
groups = {k: [] for k in M}
fuera = 0
for ob in obs:
    if ob is casco:
        continue
    vs = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", vs)
    vs = vs.reshape(-1, 3)
    p0, p1 = vs.min(0), vs.max(0)
    cx, cy = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    if not (-1.5 < cx < L + 1.5 and -1.5 < cy < D_CASA + 1.5):
        bpy.data.objects.remove(ob, do_unlink=True)        # restos lejos de la casa
        fuera += 1
        continue
    nf = len(ob.data.polygons)
    area = sum(p.area for p in ob.data.polygons) / 2       # una cara del paño
    k = clasificar(p0[0], p1[0], p0[1], p1[1], p0[2], p1[2], nf, area, PISO)
    if nf > MAX_FACES:
        d = ob.modifiers.new("dec", "DECIMATE")
        d.ratio = max(0.04, MAX_FACES / nf)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="dec")
    groups[k].append(ob)
print("restos descartados:", fuera)

keep = [casco]
for k, lst in groups.items():
    if not lst:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    for o in lst:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lst[0]
    bpy.ops.object.join()
    j = bpy.context.object
    j.name = "Coihue_" + k
    j.data.materials.clear()
    j.data.materials.append(M[k])
    if k in ("telaClara", "telaMedia", "sabanas", "ceramica", "lampara", "planta", "acero"):
        bpy.ops.object.shade_smooth()
    keep.append(j)
    print("  %-18s %4d piezas  %7d caras" % (j.name, len(lst), len(j.data.polygons)))
bpy.data.libraries.write(out, set(keep), compress=True)
print("TOTAL %d caras -> %s" % (sum(len(j.data.polygons) for j in keep), out))
