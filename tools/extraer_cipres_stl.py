"""Convierte el modelo de Casa Ciprés en una casa con materiales, lista para casa_cipres_3d.py.

Ciprés llegó como **OBJ** (ver `tools/obj_a_stl.py`), no como STL; el STL que lee este script lo
produce ese conversor. La planta es **la misma que Casa Huingán** —12,18 m de ancho por 9,24 m de
plataforma, frente vidriado en y = 2,08, fachada de acceso en y = 8,14, dormitorios en los dos
extremos, baños en las esquinas de atrás— así que la clasificación por zonas se hereda de
`tools/extraer_huingan_stl.py`. Lo que cambia es:

- **el techo es de una sola agua** (2,58 m atrás → 5,27 m adelante, 12,3°), no dos aguas
  asimétrico: el faldón exterior se reconoce por ser el plano más alto de esa única pendiente;
- **el piso terminado está en z = 0,00** (en Huingán, 0,23), el deck en −0,03 y el terreno en
  −0,545: los umbrales en z de la clasificación van corridos −0,23 respecto de Huingán;
- **el casco viene partido en varias piezas** (cáscara exterior, forro interior y la losa del
  deck con sus cantos) en vez de una sola, así que se juntan antes de pintar las caras.

Los vidrios del frente vienen **sin marco** y de una sola cara: se marcan como "vidrio" y
casa_cipres_3d.py les forra el canto del vano (ver revisión 1 de CLAUDE.md). Las mamparas de los
baños (x = 1,67 y x = 10,41) y la mesa de vidrio de la terraza (z = 0,41, y < 1) también son
vidrio, pero **no** son ventanas y no hay que forrarlas: de eso se encarga el filtro de la escena.

Uso: python tools/extraer_cipres_stl.py -- "stl/Modelo Casa Cipres.stl" assets/cipres/casa.blend
"""
import json
import os
import sys

import bpy  # noqa: E402  (bpy debe importarse antes que bmesh)
import bmesh

stl, out = sys.argv[-2], sys.argv[-1]
MAX_FACES = 2500
L, D = 12.18, 9.24           # ancho y fondo de la plataforma
Y_VID, Y_ACC = 2.08, 8.14    # plano del frente vidriado y de la fachada de acceso
PISO, DECK = 0.00, -0.03     # piso terminado interior y cara superior del deck
Z_TECHO = 2.30               # por encima de esto, las caras casi horizontales son techo

# Planos de vidrio medidos sobre los materiales translúcidos del OBJ (d < 1), que el STL pierde:
# los escribe tools/obj_a_stl.py en assets/cipres/materiales_cipres.json. Son la única forma fiable
# de saber qué paño es de vidrio: por espesor no se distingue de la hoja de una puerta (las
# mamparas de los baños miden 1 cm, igual que las caras de una puerta de 8 cm).
MATJSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "assets", "cipres", "materiales_cipres.json")
with open(MATJSON) as _f:
    PLANOS_VIDRIO = [(c["eje"], c["pos"]) for c in json.load(_f)["planos_vidrio"]
                     if c["area"] > 0.05]
print(f"{len(PLANOS_VIDRIO)} planos de vidrio del modelo")


def es_vidrio(x0, x1, y0, y1, z0, z1):
    """Si la pieza es un paño delgado que cae en uno de los planos de vidrio del modelo."""
    d = (x1 - x0, y1 - y0, z1 - z0)
    eje = min(range(3), key=lambda i: d[i])
    if d[eje] > 0.03:
        return False
    pos = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)[eje]
    return any(e == "xyz"[eje] and abs(p - pos) < 0.025 for e, p in PLANOS_VIDRIO)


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


# Misma paleta que Huingán: es el mismo producto, lo que cambia es el emplazamiento.
# Los materiales con textura (madera, chapa negra, vidrio) los reemplaza casa_cipres_3d.py por nombre.
M = {
    "chapa": mat("Cp_ChapaNegra", (0.018, 0.018, 0.02), 0.45, 0.3),
    # El faldón lleva su propio material: los nervios de la chapa corren **en el sentido de la
    # pendiente** (acá, a lo largo de X), así que se repiten en Y, al revés que en los muros.
    "chapatecho": mat("Cp_ChapaTecho", (0.018, 0.018, 0.02), 0.45, 0.3),
    "madera": mat("Cp_MaderaFachada", (0.55, 0.4, 0.26), 0.6),
    "cielo": mat("Cp_MaderaCielo", (0.55, 0.4, 0.26), 0.6),
    "deck": mat("Cp_Deck", (0.4, 0.27, 0.16), 0.6),
    "decknegro": mat("Cp_DeckBorde", (0.05, 0.045, 0.04), 0.7),
    "piso": mat("Cp_PisoInterior", (0.5, 0.36, 0.23), 0.45),
    "muroint": mat("Cp_MuroInterior", (0.6, 0.46, 0.31), 0.6),
    "pilote": mat("Cp_Pilote", (0.55, 0.54, 0.52), 0.9),
    "marco": mat("Cp_MarcoNegro", (0.012, 0.012, 0.013), 0.35, 0.6),
    "vidrio": mat("Cp_Vidrio", (0.9, 0.92, 0.92), 0.02),
    "puerta": mat("Cp_PuertaMadera", (0.36, 0.23, 0.13), 0.5),
    "telaClara": mat("Cp_TelaClara", (0.62, 0.6, 0.56), 0.95, sheen=0.4),
    "telaMedia": mat("Cp_TelaGris", (0.3, 0.29, 0.28), 0.95, sheen=0.4),
    "sabanas": mat("Cp_Sabanas", (0.82, 0.8, 0.77), 0.9, sheen=0.3),
    "maderaOsc": mat("Cp_MaderaOscura", (0.14, 0.08, 0.045), 0.5),
    "maderaClara": mat("Cp_MaderaClara", (0.55, 0.4, 0.26), 0.55),
    "negro": mat("Cp_NegroMate", (0.025, 0.025, 0.027), 0.6),
    "ceramica": mat("Cp_Ceramica", (0.85, 0.85, 0.83), 0.15),
    "acero": mat("Cp_Acero", (0.6, 0.6, 0.62), 0.25, 1.0),
    "planta": mat("Cp_Planta", (0.06, 0.16, 0.05), 0.6),
    "lampara": mat("Cp_Lampara", (0.95, 0.85, 0.7), 0.4, emit=6.0),
}
ORDEN = list(M)


def plano(c, n):
    """Pendiente e intercepto (z en x = 0) del plano de una cara inclinada.

    La pendiente se redondea a **un** decimal, no a dos como en Huingán: acá el techo es de una
    sola agua y el ruido de las normales del modelo la reparte en 0,22 / 0,23 / 0,24, lo que
    partiría el faldón en tres planos y haría fallar la prueba del "plano más alto".""" 
    s = -n.x / n.z
    return round(s, 1), c.z - s * c.x


def techo_bajo(s, zi, x):
    """Altura de la cara inferior del techo (0,28 m bajo el faldón exterior) en x."""
    return zi - 0.28 + s * x


def casco_cara(c, n, techo):
    """Material de una cara del casco según su centro c y su normal n (en m).

    Las normales del modelo no son confiables para distinguir dentro de fuera, así que el faldón
    exterior del techo se reconoce por ser **el plano más alto** de su pendiente, igual que en
    Huingán; acá la pendiente es una sola."""
    afuera_x = c.x < 0.06 or c.x > L - 0.06
    if c.z > Z_TECHO and abs(n.z) > 0.5:                   # el agua del techo
        s, zi = plano(c, n)
        if abs(s) < 0.1:
            return "cielo"                                 # planos horizontales altos: cielos, no techo
        return "chapatecho" if zi > techo.get(s, 99) - 0.05 else "cielo"
    if abs(n.x) > 0.9 and afuera_x:
        return "chapa"                                     # costados
    cielo = min((techo_bajo(s, zi, c.x) for s, zi in techo.items()), default=99.0)
    marco = c.x < 0.3 or c.x > L - 0.3 or c.z > cielo - 0.02
    if abs(n.y) > 0.9 and c.z > PISO - 0.02 and (c.y < Y_VID - 0.05 or c.y > Y_ACC + 0.1) and marco:
        return "chapa"                                     # canto del marco negro
    if abs(n.y) > 0.9 and (c.y < 0.06 or c.y > D - 0.06):
        return "decknegro"                                 # canto del deck
    if c.z < PISO - 0.03 and abs(n.z) < 0.5:
        return "pilote" if 0.05 < c.y < D - 0.05 and 0.05 < c.x < L - 0.05 else "decknegro"
    if abs(n.z) > 0.9 and c.z < PISO + 0.17:
        if n.z < 0:
            return "decknegro"
        if c.y < 1.0 or c.y > Y_ACC + 0.07:
            return "deck"                                  # terraza y porch de acceso
        return "piso" if Y_VID + 0.05 < c.y < Y_ACC - 0.05 else "deck"
    if abs(n.z) > 0.9:
        return "cielo"
    adentro = Y_VID + 0.15 < c.y < Y_ACC - 0.05 and 0.25 < c.x < L - 0.25
    if adentro:
        return "muroint"
    return "madera"                                        # testeros, tabiques del frente y porch


def clasificar(x0, x1, y0, y1, z0, z1, nf):
    """Material de una pieza suelta por su caja y su densidad. Zonas de la planta (iguales a las
    de Huingán, con los umbrales en z corridos −0,23 porque acá el piso está en 0,00)."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    ext = sorted((dx, dy, dz))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if es_vidrio(x0, x1, y0, y1, z0, z1):
        return "vidrio"                                    # frente, ventanas de testero, mamparas, mesa
    if z0 < -0.30 and dx < 0.4 and dy < 0.4:
        return "pilote"
    fachada = (Y_VID - 0.1 < y0 and y1 < Y_VID + 0.3) or (Y_ACC - 0.25 < y0 and y1 < Y_ACC + 0.1) \
        or x1 < 0.4 or x0 > L - 0.4
    if fachada and ext[0] < 0.25 and z1 > 0.3:
        if ext[1] > 0.55 and dz > 1.9 and ext[0] < 0.09 and nf <= 240:
            return "puerta" if not (y1 < Y_VID + 0.3) else "marco"
        return "marco"
    if dz > 1.9 and ext[0] < 0.09 and 0.45 < ext[1] < 1.1:
        return "puerta"                                    # puertas interiores
    if ext[2] > 0.4 and ext[1] < 0.06:
        return "negro" if z1 < 1.3 else "marco"            # patas, perfiles, barandas
    if z0 < DECK and (y1 < 0.1 or y0 > D - 0.1):
        return "deck"                                      # escaleras de la terraza y del porch
    if cy < 1.95:                                          # terraza frente al mar
        if nf > 2500:
            return "telaClara"
        if 10.1 < cx < 10.45 and z0 > 0.4 and nf < 400:
            return "planta"
        return "negro"
    if y0 > 6.4 and (x1 < 1.75 or x0 > 10.4):
        return "ceramica"                                  # baños
    if y0 > 6.1 and 1.7 < x0 and x1 < 4.6:
        return "ceramica" if nf > 300 else "maderaClara"   # lavadero
    if y0 > 6.5 and 4.5 < x0 and x1 < 9.6:
        if dz < 0.07 and 0.55 < z0 < 0.8:
            return "ceramica"                              # cubierta de la cocina
        return "acero" if ext[2] < 0.4 and nf > 200 else "maderaOsc"
    if (x1 < 3.4 or x0 > 8.8) and Y_VID < y0 and y1 < 5.6:  # dormitorios
        if nf > 2500 or (dx > 1.2 and dy > 1.2 and z1 < 0.7):
            return "sabanas" if z1 > 0.4 else "maderaOsc"
        if z0 > 1.0 and ext[2] < 0.5:
            return "lampara"
        return "maderaOsc" if z1 < 0.7 else "maderaClara"
    if y0 > 5.1 and y1 < 6.8 and 4.6 < x0 and x1 < 8.8:    # comedor e isla
        if z0 > 1.2 and ext[2] < 0.6:
            return "lampara"
        return "telaMedia" if nf > 2000 else "maderaClara"
    if 3.3 < x0 and x1 < 8.9 and Y_VID < y0 and y1 < 5.3:  # estar
        if z0 > 1.2 and ext[2] < 0.6:
            return "lampara"
        if nf > 2000:
            return "telaClara" if dx > 0.9 or dy > 0.9 else "telaMedia"
        return "maderaOsc"
    if z0 > Z_TECHO:                                       # colgado del cielo
        colgante = 5.8 < cx < 7.2 and 5.4 < cy < 6.6 and ext[2] < 0.5
        return "lampara" if colgante else "maderaClara"    # las tres lámparas del comedor
    return "maderaClara"


bpy.ops.wm.stl_import(filepath=stl, global_scale=0.001)
src = bpy.context.selected_objects[0]
bpy.ops.object.transform_apply(scale=True)
bpy.context.view_layer.objects.active = src
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.separate(type="LOOSE")
bpy.ops.object.mode_set(mode="OBJECT")

obs = list(bpy.context.scene.objects)
# El casco viene en varias piezas: la cáscara exterior con el techo, el forro interior y la losa
# del deck con sus cantos. Son las que cruzan la planta entera.
piezas_casco = [o for o in obs if o.dimensions.x > 11.0 or o.dimensions.y > 8.0]
bpy.ops.object.select_all(action="DESELECT")
for o in piezas_casco:
    o.select_set(True)
bpy.context.view_layer.objects.active = piezas_casco[0]
bpy.ops.object.join()
casco = bpy.context.object
casco.name = "Cipres_Casco"
print("casco:", len(piezas_casco), "piezas,", len(casco.data.polygons), "caras")
for k in ORDEN:
    casco.data.materials.append(M[k])
bm = bmesh.new()
bm.from_mesh(casco.data)
techo = {}
for f in bm.faces:
    c = f.calc_center_median()
    if c.z > Z_TECHO and abs(f.normal.z) > 0.5 and f.calc_area() > 0.05:
        s, zi = plano(c, f.normal)
        if abs(s) >= 0.1:
            techo[s] = max(techo.get(s, -99), zi)
print("faldones del techo (pendiente -> intercepto):", {k: round(v, 3) for k, v in techo.items()})
for f in bm.faces:
    f.material_index = ORDEN.index(casco_cara(f.calc_center_median(), f.normal, techo))
bm.to_mesh(casco.data)
bm.free()

groups = {k: [] for k in M}
for ob in list(bpy.context.scene.objects):   # tras el join, las piezas unidas ya no existen
    if ob is casco or ob.type != "MESH":
        continue
    vs = ob.data.vertices
    xs = [v.co.x for v in vs]
    ys = [v.co.y for v in vs]
    zs = [v.co.z for v in vs]
    nf = len(ob.data.polygons)
    k = clasificar(min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), nf)
    if nf > MAX_FACES:
        d = ob.modifiers.new("dec", "DECIMATE")
        d.ratio = max(0.08, MAX_FACES / nf)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="dec")
    groups[k].append(ob)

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
    j.name = "Cipres_" + k
    j.data.materials.clear()
    j.data.materials.append(M[k])
    if k in ("telaClara", "telaMedia", "sabanas", "ceramica", "lampara", "planta"):
        bpy.ops.object.shade_smooth()
    keep.append(j)
    print(j.name, len(lst), "piezas", len(j.data.polygons), "caras")
bpy.data.libraries.write(out, set(keep), compress=True)
print("TOTAL", sum(len(j.data.polygons) for j in keep))
