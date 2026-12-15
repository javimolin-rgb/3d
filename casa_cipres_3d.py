"""Escena 3D de Casa Ciprés en la playa del norte (Blender 5.x, Cycles).

Uso:
  python casa_cipres_3d.py -- --vista izq --still 1 --out cuadro.png [--res 720x1280] [--samples 32]
  (vistas: izq / der = tomas fijas de dron desde el mar, a cada lado del frente;
   izq_atras / der_atras = desde el acceso mirando al mar)
  python casa_cipres_3d.py -- --vista dron --tramo s1 --out frames_cipres/s1/f_ [--cuadro 80]
  (recorrido de dron por secciones, ver SECCIONES; --cuadro N renderiza sólo ese cuadro)

La casa sale del modelo de Neorigen (assets/cipres/casa.blend, generado con
tools/extraer_cipres_stl.py a partir del STL que produce tools/obj_a_stl.py, porque Ciprés llegó
como OBJ): **misma planta que Casa Huingán** —12,18 m de ancho, plataforma de 9,24 m, terraza
hacia -Y (el mar), porch de acceso hacia +Y— pero **techo de una sola agua** que sube de 2,58 m
atrás a 5,27 m adelante (12,3°), piso terminado en z = 0,00 y terreno en z = -0,545: la casa se
posa sobre pilotes de medio metro sin aplanar la arena.

Emplazamiento: **playa del norte, seca y árida** (RECETA.md §5). Mismo mar que Huingán, clima
opuesto: arena clara y amarilla, roca desnuda, casi nada de verde —alguna mata rala y aislada—,
aire seco que deja ver lejos con nitidez (bruma corta y poco azulada, aerosoles bajos) y sol alto
que marca sombras duras y contrastadas.

HDRI: **secluded_beach**, no `flamingo_pan`. RECETA.md §5 proponía flamingo_pan por su carácter
árido, pero al medirlo (`tools/medir_sol_hdri.py`) resultó tener el sol **en el horizonte**
(SUN_ELEV = 0,3°), que da justo lo contrario de la luz dura y vertical que pide el emplazamiento;
y como el cielo físico tiene que llevar el sol al mismo lugar que el HDRI (§3), no se puede subir
por separado. secluded_beach es el de sol más alto de los cinco de costa (32,0°). La aridez la
pone la escena —arena, vegetación, bruma—, que sí es parametrizable; la altura del sol de un HDRI,
no.
"""
import math
import os
import random
import sys

import bpy  # noqa: E402  (bpy debe importarse antes que bmesh)
from mathutils import Vector, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"vista": "izq", "out": "//cuadro.png", "res": "720x1280", "samples": "32", "still": "1",
        "wb": "5700", "save": None}
for i in range(0, len(argv), 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]

random.seed(5)
ROOT = os.path.dirname(os.path.abspath(__file__))
CASA = os.path.join(ROOT, "assets", "cipres", "casa.blend")
CAMPO = os.path.join(ROOT, "assets", "campo", "pastos_botaniq.blend")
PH = os.path.join(ROOT, "assets", "playa", "ph")   # recursos de Poly Haven (tools/get_assets_playa.sh)
HDRI = os.path.join(PH, "hdri", "secluded_beach_2k.exr")   # playa de sol alto, CC0 (ver el encabezado)
HDRI_SUN_U = 0.6420          # columna del sol en el HDRI (0-1), medida con tools/medir_sol_hdri.py
SUN_ELEV = 32.0              # elevación del sol en el HDRI: el más alto de los cinco de costa
SKY_GAIN = 0.06              # brillo del cielo físico (horizonte) para empatar con el HDRI
SUN_AZ = 215.0               # sol desde adelante-izquierda (azimut desde +Y hacia +X)
AEROSOL = 0.8                # aire seco del norte: menos aerosoles que la costa central (Huingán, 2,0)
WB_TEMP = float(opts["wb"])
# Gradación de color. Revisión de Macarena sobre la segunda tanda de fotos: "puedes jugar con los
# contrastes de colores? Para q no se vean tan planas las imágenes en tonalidades???". La escena es
# de suyo monocroma —arena, duna, cerro y casa caen todos en el mismo ocre bajo un cielo lavado—,
# así que el contraste no puede venir del valor (subirlo quema la arena): viene del color. Se
# separan los dos extremos de la escala en tintes opuestos, sombras al azul del mar y luces al
# ámbar del sol, que es lo que hace la referencia que mandó (casa-cipres-1: hora azul afuera,
# interior encendido adentro). Se aplica en el compositor, antes del view transform.
SPLIT_FRIO = (0.84, 0.93, 1.13, 1.0)     # tinte de las sombras
SPLIT_CALIDO = (1.11, 1.02, 0.86, 1.0)   # tinte de las luces
SATURACION = 1.22
LUZ_INT = 1.6                # multiplicador de las luces interiores (contraste cálido/frío)
# Ajustes por toma. La vista "mar" se hace desde dentro del living y tiene un rango dinámico que
# ninguna otra tiene (interior en sombra contra mar al sol): hay que exponer para el mar, o el
# living se va al blanco anaranjado, y bajar las lámparas, que de día ahí sobran.
AJUSTE = {"mar": {"luz": 0.22, "exp": -0.38}}
AJ = AJUSTE.get(opts["vista"], {})
NUBE_R = 4000.0              # radio de la cúpula de nubes (dentro del clip_end de la cámara)
NUBE_H = 1500.0              # altura del plano de nubes que la cúpula proyecta
NUBE_COBERTURA = 0.54        # 0 = despejado, 1 = cubierto
NUBE_BRILLO = 2.2
L, D = 12.18, 9.24           # ancho y fondo total del casco (terraza + caja + porch)
HC = Vector((L / 2, 4.6))    # centro de la casa en planta
GROUND = -0.545              # terreno bajo la casa: la base de los pilotes
PISO = 0.00                  # piso terminado (en Huingán, 0,23)
CUMBRERA = 5.23              # borde alto del techo de una agua, en x = L
SEA = -5.0                   # nivel del mar (la casa está en una meseta de duna sobre la playa)
SHORE_Y = -42.0              # orilla frente a la casa: la punta de la península.
# Revisión de Macarena sobre las primeras fotos: "la casa no puede ir justo sobre arena (no se
# construye arriba de arena)" y "debe ir más atrás, tiene que tener un antejardín y desde ahí
# hacia la playa". Antes la orilla quedaba en -33 y la meseta empezaba en d = BEACH + SLOPE_W =
# 29 m, o sea a 4 m del deck: la casa se leía apoyada en el borde mismo de la duna. Con la
# orilla en -42 y la ladera algo más ancha quedan ~11 m de meseta plantada por delante del deck.
# Segunda revisión: con la orilla en -52 la playa se iba de cuadro y se perdía lo que Macarena
# más quería, *"esa sensación de primera línea al mar"*, *"la idea es que la casa esté en la playa
# mirando el mar"*, *"bajar a la playa"*. -42 es el punto medio: el antejardín completo cabe entre
# el deck y el borde de la duna, y de ahí baja directo a la playa, que vuelve a entrar en cuadro.
SHORE_K = 420.0              # la orilla se abre hacia +Y a ambos lados: y = SHORE_Y + (x - XC)² / K
XC = 6.0
FPS = 24


# ---------------------------------------------------------------- utilidades
def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_obj(name, verts, faces, mat=None, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = link(bpy.data.objects.new(name, me), coll)
    if mat:
        me.materials.append(mat)
    return o


def box(name, x0, x1, y0, y1, z0, z1, mat=None, coll=None):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh_obj(name, v, f, mat, coll)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def principled(name, color, rough=0.5, metal=0.0):
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


class Nodos:
    """Atajos para armar árboles de nodos de shader con matemática."""

    def __init__(self, n, l):
        self.n, self.l = n, l

    def math(self, op, a, b=None, c=None):
        nd = self.n.new("ShaderNodeMath")
        nd.operation = op
        for k, v in ((0, a), (1, b), (2, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = v
            else:
                self.l.new(v, nd.inputs[k])
        return nd.outputs[0]

    def mix(self, fac, a, b):
        mx = self.n.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        for sk, v in ((mx.inputs[0], fac), (mx.inputs[6], a), (mx.inputs[7], b)):
            if isinstance(v, (int, float)):
                sk.default_value = v
            elif isinstance(v, tuple):
                sk.default_value = (*v, 1) if len(v) == 3 else v
            else:
                self.l.new(v, sk)
        return mx.outputs[2]

    def noise(self, vec, scale, detail=4, rough=0.5, dist=0.0):
        nz = self.n.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rough
        nz.inputs["Distortion"].default_value = dist
        self.l.new(vec, nz.inputs["Vector"])
        return nz.outputs["Fac"]

    def smooth(self, x, a, b):
        """0 en x <= a, 1 en x >= b (rampa suave)."""
        mr = self.n.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs[1].default_value, mr.inputs[2].default_value = a, b
        self.l.new(x, mr.inputs[0])
        return mr.outputs[0]


def shore_y(x):
    """Línea de la orilla (y) en función de x: la casa está en una punta (península suave) con
    el mar al frente y, más lejos, a ambos costados; así el mar se ve de fondo en las tomas."""
    return SHORE_Y + (x - XC) ** 2 / SHORE_K + 2.0 * math.sin(x / 17.0 + 1.3)


def shore_d(x, y):
    """Distancia aproximada (m) a la orilla, positiva tierra adentro."""
    slope = 2 * (x - XC) / SHORE_K
    return (y - shore_y(x)) / math.sqrt(1 + slope * slope)


def shore_d_nodes(N, sep):
    """Mismo shore_d(x, y) en nodos."""
    dx = N.math("SUBTRACT", sep.outputs["X"], XC)
    s2 = N.math("SINE", N.math("ADD", N.math("DIVIDE", sep.outputs["X"], 17.0), 1.3))
    ys = N.math("ADD", N.math("ADD", N.math("DIVIDE", N.math("MULTIPLY", dx, dx), SHORE_K),
                                  N.math("MULTIPLY", s2, 2.0)), SHORE_Y)
    slope = N.math("MULTIPLY", dx, 2.0 / SHORE_K)
    norm = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", slope, slope), 1.0))
    return N.math("DIVIDE", N.math("SUBTRACT", sep.outputs["Y"], ys), norm)


# ---------------------------------------------------------------- materiales
def boards_mat(name, c1, c2, axis, scale, rough=0.6, bump=0.25, distort=2.0):
    """Tablas (revestimiento o deck): bandas + veta con ruido."""
    m, n, l = new_mat(name)
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = axis
    wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = scale
    mapg = n.new("ShaderNodeMapping")
    mapg.inputs["Scale"].default_value = {"X": (1, 14, 14), "Y": (14, 1, 14), "Z": (14, 14, 1)}[axis]
    l.new(tc.outputs["Object"], wave.inputs["Vector"])
    l.new(tc.outputs["Object"], mapg.inputs["Vector"])
    grain = N.noise(mapg.outputs["Vector"], 3.0, 8, 0.5, distort)
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    l.new(grain, ramp.inputs["Fac"])
    seam = N.math("GREATER_THAN", wave.outputs["Fac"], 0.96)
    col = N.mix(seam, ramp.outputs["Color"], (0.2, 0.17, 0.14))
    l.new(col, b.inputs["Base Color"])
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    l.new(seam, bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    return m


def ribbed_metal(name, pitch=0.30, rib=0.035, flank=0.018, axis="X"):
    """Chapa negra con nervios trapezoidales cada 30 cm (como Casa Lingue)."""
    m, n, l = new_mat(name)
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1)
    b.inputs["Metallic"].default_value = 0.55
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    u = N.math("FRACT", N.math("DIVIDE", sep.outputs[axis], pitch))
    d = N.math("MULTIPLY", N.math("ABSOLUTE", N.math("SUBTRACT", u, 0.5)), pitch)
    d = N.math("MULTIPLY", N.math("SUBTRACT", d, pitch / 2), -1.0)
    top = N.math("SUBTRACT", 1.0, N.math("DIVIDE", N.math("MAXIMUM", N.math("SUBTRACT", d, rib / 2), 0.0), flank))
    top = N.math("MAXIMUM", top, 0.0)
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 1.0
    bmp.inputs["Distance"].default_value = 0.02
    l.new(top, bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    dust = N.noise(tc.outputs["Object"], 1.5)
    l.new(N.math("ADD", 0.34, N.math("MULTIPLY", dust, 0.1)), b.inputs["Roughness"])
    return m


def glass_mat():
    m, n, l = new_mat("Vidrio")
    n.remove(n["Principled BSDF"])
    out = n["Material Output"]
    fr = n.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.45
    att = n.new("ShaderNodeMath")
    att.operation = "MULTIPLY"
    att.inputs[1].default_value = 0.5
    l.new(fr.outputs["Fac"], att.inputs[0])
    tr = n.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.86, 0.9, 0.9, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.02
    mix = n.new("ShaderNodeMixShader")
    l.new(att.outputs[0], mix.inputs["Fac"])
    l.new(tr.outputs[0], mix.inputs[1])
    l.new(gl.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs["Surface"])
    return m


def sand_mat():
    """Arena: tono claro con manchones, ondas de viento (ripples) en la arena seca, arena húmeda
    más oscura y brillante junto a la orilla, y restos de algas en la línea de marea."""
    m, n, l = new_mat("Arena")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    d = shore_d_nodes(N, sep)
    big = N.noise(tc.outputs["Object"], 0.08, 3)
    mid = N.noise(tc.outputs["Object"], 0.7, 6)
    # arena del norte: más clara y más amarilla que la de la costa central
    dry = N.mix(N.math("MULTIPLY_ADD", big, 1.6, -0.3), (0.50, 0.42, 0.25), (0.64, 0.55, 0.33))
    dry = N.mix(N.math("MULTIPLY", mid, 0.35), dry, (0.40, 0.33, 0.21))
    wet = (0.30, 0.26, 0.18)
    wet_f = N.math("SUBTRACT", 1.0, N.smooth(d, 2.5, 6.5))
    col = N.mix(wet_f, dry, wet)
    # línea de marea: restos oscuros discontinuos
    tide = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", d, 7.5)), 0.0, 0.6)),
                  N.smooth(N.noise(tc.outputs["Object"], 1.3, 3), 0.55, 0.62))
    col = N.mix(N.math("MULTIPLY", tide, 0.7), col, (0.12, 0.1, 0.07))
    depth = N.math("MULTIPLY", d, -1.0)
    col = N.mix(N.smooth(depth, 0.0, 4.0), col, (0.13, 0.2, 0.17))
    col = N.mix(N.smooth(depth, 3.0, 28.0), col, (0.012, 0.055, 0.065))
    at = n.new("ShaderNodeAttribute")
    at.attribute_name = "veg"
    soil = N.mix(N.smooth(N.noise(tc.outputs["Object"], 2.0, 5), 0.35, 0.6), (0.30, 0.25, 0.16), (0.22, 0.20, 0.12))
    # el atributo veg pinta de tierra el suelo plantado. Sube de 0,75 a 0,95 por la revisión:
    # donde hay jardín el suelo tiene que leerse como tierra firme, no como arena de playa.
    col = N.mix(N.math("MULTIPLY", at.outputs["Fac"], 0.95), col, soil)
    # Patio: conchuela y gravilla de playa. Va **después** del tono de tierra y **antes** del
    # sendero, porque el sendero cruza el patio y se ve encima. Es la mitad de lo que marca el
    # perímetro del sitio (la otra mitad es el seto): sin cambio de suelo, el borde del patio sólo
    # existe en la vegetación y a la altura del dron no se lee.
    # La primera versión era una losa de piedra con junta, y el cliente la leyó por lo que era:
    # "que el gris del piso donde está la casa se vea menos cemento de ciudad y más playa". Lo que
    # distingue el patio de la duna pasa a ser el **grano** —piedrecilla gruesa y lavada contra
    # arena fina, más su relieve— y no un cambio a gris: el tono se queda en la familia de la
    # arena, apenas más claro y más seco. Nada de juntas: la junta es lo que dibuja un pavimento.
    pt = n.new("ShaderNodeAttribute")
    pt.attribute_name = "patio"
    piedra = n.new("ShaderNodeTexVoronoi")
    piedra.feature = "F1"
    piedra.inputs["Scale"].default_value = 24.0        # piedrecillas de ~4 cm
    piedra.inputs["Randomness"].default_value = 1.0
    l.new(tc.outputs["Object"], piedra.inputs["Vector"])
    sepv = n.new("ShaderNodeSeparateColor")            # un valor al azar por piedra
    l.new(piedra.outputs["Color"], sepv.inputs[0])
    rnd = sepv.outputs["Red"]
    # El grueso es arena tostada, de la misma familia que la duna; la conchuela clara va en
    # minoría (si pesa más, el conjunto se lee como hormigón lavado, que es de donde se venía).
    pav = N.mix(N.smooth(rnd, 0.58, 0.90), (0.46, 0.375, 0.225), (0.68, 0.620, 0.480))  # conchuela
    pav = N.mix(N.smooth(rnd, 0.93, 0.985), pav, (0.24, 0.200, 0.145))                  # canto oscuro
    # grano fino entre las piedras, para que el conjunto no quede de plástico
    pav = N.mix(N.math("MULTIPLY", N.noise(tc.outputs["Object"], 40.0, 3), 0.30), pav, (0.50, 0.42, 0.27))
    col = N.mix(pt.outputs["Fac"], col, pav)
    # sendero: arena pisada, algo más oscura y con huellas
    cm = n.new("ShaderNodeAttribute")
    cm.attribute_name = "camino"
    steps = N.smooth(N.noise(tc.outputs["Object"], 5.0, 3), 0.5, 0.7)
    col = N.mix(N.math("MULTIPLY", cm.outputs["Fac"], N.math("ADD", 0.6, N.math("MULTIPLY", steps, 0.3))), col,
                (0.33, 0.28, 0.18))
    l.new(col, b.inputs["Base Color"])
    rug = N.math("ADD", 0.9, N.math("MULTIPLY", wet_f, -0.6))
    l.new(N.math("ADD", rug, N.math("MULTIPLY", pt.outputs["Fac"], 0.05)), b.inputs["Roughness"])
    # ondas de viento: bandas distorsionadas sólo en arena seca
    wave = n.new("ShaderNodeTexWave")
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 3.0
    wave.inputs["Detail Scale"].default_value = 0.6
    mpw = n.new("ShaderNodeMapping")
    mpw.inputs["Scale"].default_value = (0.25, 1.0, 1.0)
    l.new(tc.outputs["Object"], mpw.inputs["Vector"])
    l.new(mpw.outputs["Vector"], wave.inputs["Vector"])
    grain = N.noise(tc.outputs["Object"], 60.0, 2)
    # ...y sólo donde no hay jardín: la arena voladora hace ondas, el suelo plantado no. Sin esto
    # el terreno del antejardín seguía leyéndose como playa pegada a la casa (revisión de Macarena).
    sinveg = N.math("MULTIPLY",
                    N.math("SUBTRACT", 1.0, N.math("MULTIPLY", at.outputs["Fac"], 0.92)),
                    N.math("SUBTRACT", 1.0, pt.outputs["Fac"]))
    h = N.math("ADD", N.math("MULTIPLY", N.math("MULTIPLY", wave.outputs["Fac"], sinveg),
                             N.math("MULTIPLY", N.smooth(d, 6, 10), 0.6)),
               N.math("MULTIPLY", grain, 0.25))
    # ...y el patio lleva el suyo: el canto rodado de la gravilla. Sin esto quedaba liso, que es
    # media razón de que se leyera como una losa de hormigón.
    h = N.math("ADD", h, N.math("MULTIPLY", pt.outputs["Fac"],
                                N.math("MULTIPLY", N.smooth(piedra.outputs["Distance"], 0.0, 0.33), 1.5)))
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.35
    bmp.inputs["Distance"].default_value = 0.03
    l.new(h, bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


def water_mat():
    """Mar: transparente en la orilla (se ve la arena), turquesa y luego azul profundo; olas por
    bump; espuma en la orilla y en dos líneas de rompiente."""
    m, n, l = new_mat("Mar")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    out = n["Material Output"]
    tc = n.new("ShaderNodeNewGeometry")   # posición de mundo: sirve igual para el oleaje y el plano lejano
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Position"], sep.inputs[0])
    d = N.math("MULTIPLY", shore_d_nodes(N, sep), -1.0)  # distancia mar adentro (m)
    # superficie: transparente (deja pasar el sol, así el fondo de arena se ilumina sin cáusticas)
    # + reflejo del cielo según Fresnel; el color del agua lo da el fondo (sand_mat)
    n.remove(b)
    tr = n.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.86, 0.92, 0.9, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.04
    fr = n.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.333
    wat = n.new("ShaderNodeMixShader")
    # el reflejo sólo por arriba y nunca para las sombras: visto desde el fondo, el Fresnel daría
    # reflexión total y la arena sumergida quedaría a oscuras
    geo = n.new("ShaderNodeNewGeometry")
    lpw = n.new("ShaderNodeLightPath")
    fac = N.math("MULTIPLY", fr.outputs["Fac"], N.math("SUBTRACT", 1.0, geo.outputs["Backfacing"]))
    fac = N.math("MULTIPLY", fac, N.math("SUBTRACT", 1.0, lpw.outputs["Is Shadow Ray"]))
    l.new(fac, wat.inputs["Fac"])
    l.new(tr.outputs[0], wat.inputs[1])
    l.new(gl.outputs[0], wat.inputs[2])
    # olas en tres escalas: marejada larga paralela a la orilla, olas medianas y rizos finos
    def bump_layer(scale, stretch, strength, dist, normal=None, detail=6):
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        l.new(tc.outputs["Position"], mp.inputs["Vector"])
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        bp.inputs["Distance"].default_value = dist
        l.new(N.noise(mp.outputs["Vector"], scale, detail, 0.55, 0.3), bp.inputs["Height"])
        if normal is not None:
            l.new(normal, bp.inputs["Normal"])
        return bp.outputs["Normal"]

    nrm = bump_layer(0.05, (0.2, 1.0, 1.0), 0.25, 1.2)          # marejada (lejos, donde no hay oleaje)
    nrm = bump_layer(0.35, (0.5, 1.0, 1.0), 0.3, 0.35, nrm)     # olas
    nrm = bump_layer(3.0, (1.0, 1.0, 1.0), 0.15, 0.04, nrm, 4)  # rizos
    l.new(nrm, gl.inputs["Normal"])
    # espuma: rompiente junto a la orilla (agua blanca con encaje), dos líneas de ola rompiendo
    # más afuera, cortadas y desflecadas, y restos de espuma en encaje sobre el agua baja
    mf = n.new("ShaderNodeMapping")
    mf.inputs["Scale"].default_value = (0.08, 1.0, 1.0)
    l.new(tc.outputs["Position"], mf.inputs["Vector"])
    brk = N.noise(mf.outputs["Vector"], 1.0, 6, 0.65, 0.6)
    grain = N.noise(tc.outputs["Position"], 6.0, 6, 0.7)
    # profundidad del agua bajo cada punto de la superficie (con la ola): el fondo baja ~4,5 cm
    # por metro mar adentro, y la superficie sube y baja con el oleaje
    zrel = N.math("SUBTRACT", sep.outputs["Z"], SEA)
    depth = N.math("ADD", zrel, N.math("MULTIPLY", d, FORE))
    ms = n.new("ShaderNodeMapping")
    ms.inputs["Scale"].default_value = (0.15, 1.0, 1.0)
    l.new(tc.outputs["Position"], ms.inputs["Vector"])
    streak = N.smooth(N.noise(ms.outputs["Vector"], 2.5, 10, 0.7, 0.5), 0.5, 0.7)    # vetas de espuma
    # 1) línea fina donde el agua toca la arena
    edge = N.math("SUBTRACT", 1.0, N.smooth(depth, 0.01, 0.07))
    edge = N.math("MULTIPLY", edge, N.smooth(N.math("ADD", brk, N.math("MULTIPLY", grain, 0.5)), 0.4, 0.6))
    # 2) agua blanca donde la ola rompe: cresta (sobre el nivel medio) en agua baja
    brkz = N.math("MULTIPLY", N.smooth(zrel, 0.05, 0.3), N.math("SUBTRACT", 1.0, N.smooth(depth, 0.5, 1.3)))
    brkz = N.math("MULTIPLY", brkz, N.smooth(N.math("ADD", streak, N.math("MULTIPLY", grain, 0.4)), 0.35, 0.6))
    # 3) espuma que queda en vetas sobre el agua muy baja, detrás de la ola
    swash = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(depth, 0.05, 0.35)), N.math("MULTIPLY", streak, 0.4))
    surf = N.math("MAXIMUM", N.math("MAXIMUM", edge, brkz), swash)
    caps = n.new("ShaderNodeAttribute")
    caps.attribute_name = "espuma"
    whitecap = N.math("MULTIPLY", N.smooth(caps.outputs["Fac"], 0.55, 0.95), N.smooth(grain, 0.4, 0.65))
    foam = N.math("MAXIMUM", surf, N.math("MULTIPLY", whitecap, 0.6))
    foam = N.math("MINIMUM", foam, 1.0)
    fb = n.new("ShaderNodeBsdfPrincipled")
    fb.inputs["Base Color"].default_value = (0.85, 0.87, 0.86, 1)
    fb.inputs["Roughness"].default_value = 0.8
    mx = n.new("ShaderNodeMixShader")
    l.new(foam, mx.inputs["Fac"])
    l.new(wat.outputs[0], mx.inputs[1])
    l.new(fb.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], out.inputs["Surface"])
    return m


def hills_mat():
    """Paisaje lejano en un solo material (sin corte entre duna y cerro): arena y matorral olivo
    abajo, que con la altura se cubre de bosque de pinos y quebradas oscuras, con claros de
    pasto seco. Los mismos tonos que la vegetación cercana."""
    m, n, l = new_mat("Cerros")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    f = N.noise(tc.outputs["Object"], 0.012, 6, 0.6)
    g = N.noise(tc.outputs["Object"], 0.15, 4)
    h = N.noise(tc.outputs["Object"], 0.05, 5, 0.6)
    scrub = N.mix(N.smooth(h, 0.35, 0.55), (0.44, 0.38, 0.26), (0.26, 0.23, 0.14))
    forest = N.mix(N.smooth(f, 0.32, 0.48), (0.32, 0.28, 0.18), (0.13, 0.13, 0.075))
    up = N.math("MULTIPLY", N.smooth(sep.outputs["Z"], 2.0, 35.0), N.smooth(f, 0.25, 0.4))
    col = N.mix(up, scrub, forest)
    col = N.mix(N.math("MULTIPLY", g, 0.35), col, (0.03, 0.04, 0.022))
    l.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.8
    bmp.inputs["Distance"].default_value = 2.0
    l.new(g, bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


def scrub_mat():
    """Duna lejana cubierta de pastos y matorral (vista a distancia, sin instancias)."""
    m, n, l = new_mat("Matorral")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    f = N.noise(tc.outputs["Object"], 0.08, 6, 0.65)
    g = N.noise(tc.outputs["Object"], 0.9, 4)
    col = N.mix(N.smooth(f, 0.28, 0.45), (0.42, 0.36, 0.23), (0.20, 0.19, 0.11))
    col = N.mix(N.math("MULTIPLY", g, 0.5), col, (0.16, 0.15, 0.09))
    l.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.6
    l.new(g, bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


def dune_grass_mat():
    """Pasto de duna: dorado-pajizo con algo de verde grisáceo (cada mata con su tono)."""
    m, n, l = new_mat("PastoDuna")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    info = n.new("ShaderNodeObjectInfo")
    tc = n.new("ShaderNodeTexCoord")
    v = N.math("ADD", N.math("MULTIPLY", info.outputs["Random"], 0.7), N.math("MULTIPLY", N.noise(tc.outputs["Object"], 3), 0.3))
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (0.22, 0.24, 0.12, 1), (0.5, 0.42, 0.25, 1)
    e.new(0.45).color = (0.38, 0.35, 0.19, 1)
    l.new(v, ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    b.inputs["Subsurface Weight"].default_value = 0.1
    l.new(ramp.outputs["Color"], b.inputs["Subsurface Radius"])
    return m


def concrete_mat():
    m, n, l = new_mat("Hormigon")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    l.new(N.mix(N.noise(tc.outputs["Object"], 6.0, 5), (0.5, 0.49, 0.46), (0.66, 0.65, 0.62)), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    return m


def materials():
    M = {
        "chapa": ribbed_metal("ChapaNegra"),
        "chapaTecho": ribbed_metal("ChapaTecho", 0.33, 0.03, 0.02, "Y"),
        # Madera **blanqueada por el sol**, más clara y más gris que la de Huingán: es lo que le
        # pasa a la madera a la intemperie en el norte, y de paso levanta la fachada de acceso, que
        # queda a contraluz todo el día porque el sol viene del mar.
        "fachada": boards_mat("MaderaFachada", (0.52, 0.38, 0.24), (0.74, 0.57, 0.38), "X", 7.0, 0.7, 0.3),
        "cielo": boards_mat("MaderaCielo", (0.57, 0.43, 0.28), (0.78, 0.61, 0.42), "X", 7.0, 0.65, 0.22),
        "deck": boards_mat("Deck", (0.40, 0.30, 0.19), (0.62, 0.48, 0.33), "Y", 7.5, 0.65, 0.4),
        "piso": boards_mat("PisoInterior", (0.5, 0.37, 0.24), (0.66, 0.5, 0.33), "Y", 5.0, 0.4, 0.1),
        "muroint": boards_mat("MuroInterior", (0.62, 0.5, 0.36), (0.78, 0.65, 0.48), "X", 6.0, 0.6, 0.1),
        "vidrio": glass_mat(),
        "hormigon": concrete_mat(),
        "arena": sand_mat(),
        "mar": water_mat(),
        "cerros": hills_mat(),
        "pastoDuna": dune_grass_mat(),
        "matorral": scrub_mat(),
        "roca": principled("Roca", (0.2, 0.19, 0.17), 0.85),
        "pasarela": boards_mat("Pasarela", (0.38, 0.32, 0.25), (0.55, 0.48, 0.38), "X", 4.0, 0.75, 0.4),
        "forro": principled("ForroVano", (0.035, 0.032, 0.03), 0.45),   # canto del vano (revisión 1)
        # madera del cerco perimetral: gastada y oscura, para que dibuje el borde sin robarle
        # protagonismo a la casa (con el tono de la pasarela, las tablillas quedaban casi blancas)
        "cerco": principled("Cerco", (0.165, 0.140, 0.110), 0.82),
    }
    return M


# ---------------------------------------------------------------- casa
def load_house(M):
    """Casa del STL con los materiales de la escena (por nombre de material del .blend)."""
    with bpy.data.libraries.load(CASA) as (a, b):
        b.objects = a.objects
    swap = {"Cp_ChapaNegra": M["chapa"], "Cp_ChapaTecho": M["chapaTecho"],
            "Cp_MaderaFachada": M["fachada"], "Cp_MaderaCielo": M["cielo"],
            "Cp_Deck": M["deck"], "Cp_PisoInterior": M["piso"], "Cp_MuroInterior": M["muroint"],
            "Cp_Vidrio": M["vidrio"], "Cp_Pilote": M["hormigon"]}
    coll = bpy.data.collections.new("Casa")
    bpy.context.scene.collection.children.link(coll)
    for o in b.objects:
        coll.objects.link(o)
        for sl in o.material_slots:
            if sl.material and sl.material.name in swap:
                sl.material = swap[sl.material.name]
    # luces interiores tibias (en el día apenas se notan, pero dan vida al interior)
    for x, y, z, p in ((6.1, 4.0, 2.2, 160), (2.0, 4.2, 2.0, 70), (10.2, 4.2, 2.0, 70), (6.5, 7.0, 2.1, 80)):
        bpy.ops.object.light_add(type="AREA", location=(x, y, z))
        lt = bpy.context.object
        lt.data.energy, lt.data.size = p * LUZ_INT * AJ.get("luz", 1.0), 1.0
        lt.data.color = (1.0, 0.78, 0.55)
        lt.visible_camera = False   # si no, los paños de área salen flotando sobre el mar
    return coll


def islas(me):
    """Componentes conexas de una malla, como listas de índices de cara."""
    vecinos = {}
    for pol in me.polygons:
        for vi in pol.vertices:
            vecinos.setdefault(vi, []).append(pol.index)
    visto, grupos = set(), []
    for pol in me.polygons:
        if pol.index in visto:
            continue
        pila, g = [pol.index], []
        visto.add(pol.index)
        while pila:
            f = pila.pop()
            g.append(f)
            for vi in me.polygons[f].vertices:
                for nb in vecinos[vi]:
                    if nb not in visto:
                        visto.add(nb)
                        pila.append(nb)
        grupos.append(g)
    return grupos


def forrar_vanos_ventanas(M, coll):
    """Revisión 1 de CLAUDE.md: los paños de vidrio del modelo vienen **sin marco** y de una sola
    cara, así que desde fuera cada ventana se lee como un agujero negro con un canto pálido de muro
    alrededor, y la casa se ve de maqueta. Acá se le forra el canto del vano con un material oscuro.

    Qué paño es ventana y cuál no se decide **tirando rayos contra el modelo**, no por su posición:

    1. se agrupa el vidrio en componentes conexas (`islas`);
    2. se queda con las que tienen **aire libre** de un lado (un rayo de 25 m que no choca con nada):
       eso descarta las mamparas de los baños, que tienen muro a los dos lados;
    3. de ésas, con las que además tienen **muro alrededor del hueco** (rayos desde los bordes del
       paño hacia dentro del muro): eso descarta la mesa de vidrio de la terraza, que tiene aire
       libre arriba pero nada alrededor;
    4. y forra **sólo los paños rectangulares**: los triangulares de un testero, armados sobre su
       rectángulo envolvente, dibujarían una tira oscura sobre el faldón del techo.

    No hace falta `cerrar_puerta_acceso()`: en este modelo las hojas de puerta vienen **cerradas**,
    en el plano de su muro (se verifica con `--vista puertas`, que las lista). El aviso de CLAUDE.md
    sobre hojas abiertas 90° hacia adentro vale para otros STL de SketchUp, no para éste.
    """
    gl = bpy.data.objects.get("Cipres_vidrio")
    if gl is None:
        return 0
    me = gl.data
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene

    def libre(orig, d, dist=25.0):
        hit, *_ = sc.ray_cast(dg, orig + d * 0.02, d, distance=dist)
        return not hit

    nuevos, saltados = [], 0
    for g in islas(me):
        vs = {vi for f in g for vi in me.polygons[f].vertices}
        co = [me.vertices[vi].co for vi in vs]
        lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
        hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
        d = hi - lo
        eje = min(range(3), key=lambda i: d[i])          # el espesor del paño
        otros = [i for i in range(3) if i != eje]
        area = d[otros[0]] * d[otros[1]]
        if d[eje] > 0.05 or area < 0.35:
            saltados += 1
            continue
        # sólo paños rectangulares: su área tiene que llenar su rectángulo envolvente
        real = sum(me.polygons[f].area for f in g)
        if real < area * 0.88:
            saltados += 1
            continue
        c = (lo + hi) / 2
        n = Vector((0, 0, 0))
        n[eje] = 1.0
        afuera = [v for v in (n, -n) if libre(c, v)]
        if not afuera:                                   # muro a los dos lados: mampara interior
            saltados += 1
            continue
        hacia = -afuera[0]                               # hacia dentro del muro
        # muro alrededor del hueco: rayos desde fuera del borde del paño hacia dentro
        bordes = 0
        for i in otros:
            for signo in (-1, 1):
                o = c.copy()
                o[i] = (hi[i] if signo > 0 else lo[i]) + signo * 0.06
                o -= hacia * 0.10
                if not libre(o, hacia, 0.6):
                    bordes += 1
        if bordes < 3:                                   # mesa de vidrio, baranda, panel suelto
            saltados += 1
            continue
        # forro: cuatro tiras delgadas en el canto del vano, hacia dentro del muro
        t = 0.055                                        # ancho visible del forro
        prof = 0.16                                      # fondo del vano que se forra
        a, b = (c + hacia * 0.004), (c + hacia * prof)
        for i in otros:
            for signo in (-1, 1):
                p0, p1 = lo.copy(), hi.copy()
                if signo > 0:
                    p0[i] = hi[i] - t
                else:
                    p1[i] = lo[i] + t
                p0[eje], p1[eje] = min(a[eje], b[eje]), max(a[eje], b[eje])
                nuevos.append((p0, p1))
    for k, (p0, p1) in enumerate(nuevos):
        box(f"Forro{k}", p0.x, p1.x, p0.y, p1.y, p0.z, p1.z, M["forro"], coll)
    if nuevos:
        bpy.ops.object.select_all(action="DESELECT")
        for o in coll.objects:
            if o.name.startswith("Forro"):
                o.select_set(True)
                bpy.context.view_layer.objects.active = o
        bpy.ops.object.join()
        bpy.context.object.name = "Cipres_ForroVanos"
    print(f"forro de vanos: {len(nuevos) // 4} ventanas forradas, {saltados} paños descartados")
    return len(nuevos) // 4


def build_boardwalk(M):
    """Pasarela de tablas desde la escalera de la terraza hasta la arena (sobre la duna)."""
    coll = bpy.data.collections.new("Pasarela")
    bpy.context.scene.collection.children.link(coll)
    x0, x1 = 0.2, 1.6
    y = -0.8
    i = 0
    while y > -13.0:
        z = terrain_base(1.0, y) + 0.12
        box(f"Tabla{i}", x0, x1, y - 0.14, y, z, z + 0.035, M["pasarela"], coll)
        if i % 8 == 0:
            for xp in (x0 + 0.05, x1 - 0.12):
                box(f"Poste{i}", xp, xp + 0.07, y - 0.12, y - 0.05, z - 0.5, z, M["pasarela"], coll)
        y -= 0.165
        i += 1
    return coll


# ---------------------------------------------------------------- terreno
def house_dist(x, y):
    """Distancia (m) al rectángulo de la casa (con un margen de 0,5 m)."""
    dx = max(-0.5 - x, 0, x - (L + 0.5))
    dy = max(-1.3 - y, 0, y - (D + 1.3))
    return math.hypot(dx, dy)


FORE = 0.08     # pendiente de la orilla (bajo el agua y donde rompe la ola)
BEACH = 13.0     # ancho de la playa (m)
SLOPE_W = 18.0   # ancho de la ladera de la duna que sube desde la playa hasta la meseta
# El sitio, medido como distancia al rectángulo de la casa (house_dist), que da un rectángulo de
# esquinas redondeadas: justo la forma de un patio. Revisión: "que el perímetro tipo patio quede
# más marcado como en las imágenes" (la referencia es una casa de la costa central con el sitio
# dibujado por un seto corrido y el suelo pavimentado por dentro).
# Lo que marca el perímetro no es el pavimento sino **cómo se distribuyen las plantas**: en el
# sitio van en anillos concéntricos con la casa y graduados en altura (rastreras contra el patio,
# arbustos medianos después, el seto alto en el borde), continuos y parejos; afuera, la duna va
# rala y en manchones sueltos. Visto desde el dron esa diferencia de **patrón** —ordenado y
# graduado contra disperso— es lo que dice dónde termina el sitio, mucho más que el cambio de
# suelo. Los anillos se miden con house_dist, que da un rectángulo de esquinas redondeadas.
PATIO = 2.2            # patio de grava contra la casa; angosto a propósito, no es el tema
J1 = 5.4               # anillo 1: cubresuelos y suculentas, bajo, continuo
J2 = 7.4               # anillo 2: arbustos medianos
SETO_1 = 9.4           # anillo 3: el seto alto que cierra el perímetro
CERCO = 9.8            # el cerco de madera, justo por fuera del seto


def terrain_base(x, y):
    """Perfil sin ondulaciones: fondo marino < playa < ladera de duna < meseta de la casa."""
    d = shore_d(x, y)
    if d < 0:
        return SEA + max(d * FORE, -6.0)
    if d < 6.0:
        return SEA + d * FORE                      # orilla: pendiente fuerte, donde llega la ola
    if d < BEACH:
        return SEA + 6.0 * FORE + (d - 6.0) * 0.03
    t = min(1.0, (d - BEACH) / SLOPE_W)
    t = t * t * (3 - 2 * t)
    top = SEA + 6.0 * FORE + (BEACH - 6.0) * 0.03
    return top + t * (GROUND - top)


def path_x(y):
    """Eje del sendero (x) que baja serpenteando desde la escalera de la terraza a la playa."""
    return 1.0 + 3.0 * math.sin(y / 9.0) - 0.04 * min(0.0, y) * math.sin(y / 23.0)


def path_dist(x, y):
    """Distancia (m) al eje del sendero; lejos en la meseta detrás de la escalera."""
    if y > -0.6:
        return math.hypot(x - path_x(-0.6), y + 0.6)
    return abs(x - path_x(y))


def terrain_h(x, y):
    h = terrain_base(x, y)
    d = shore_d(x, y)
    pd = path_dist(x, y)
    # dunas suaves en la meseta y en la ladera; se aplanan junto a la casa
    amp = min(1.0, max(0.0, (d - BEACH - 3) / 12.0)) * (0.9 + min(1.0, max(0.0, (d - 60) / 60.0)) * 1.8)
    # El patio va plano, pero el borde de lo aplanado serpentea con el mismo ruido que el jardín:
    # si no, la duna se levanta siguiendo un rectángulo redondeado alrededor de la casa y el
    # escalón se ve desde el aire.
    hpl = house_dist(x, y) + 1.6 * noise.noise(Vector((x / 6.0, y / 6.0, 8.3)))
    flat = min(1.0, max(0.0, (hpl - PATIO) / 6.0))
    dn = noise.noise(Vector((x / 16.0, y / 12.0, 0.3))) + 0.4 * noise.noise(Vector((x / 5.0, y / 4.0, 1.7)))
    flat = min(flat, 0.3 + 0.7 * min(1.0, max(0.0, (pd - 1.0) / 4.0)))   # el sendero corta la duna
    if 8 < y < 140:
        flat = min(flat, 0.2 + 0.8 * min(1.0, max(0.0, (road_dist(x, y) - 2.5) / 6.0)))   # y el camino
    h += amp * flat * (0.4 + 0.7 * dn)
    if d > BEACH:                                           # huella levemente hundida
        h -= 0.07 * max(0.0, 1.0 - pd / 1.1)
    # cerros costeros al fondo, tierra adentro
    if y > 280:
        r = min(1.0, (y - 280) / 300.0)
        hn = 0.5 + 0.5 * noise.noise(Vector((x / 180.0, y / 140.0, 3.1)))
        h += r * r * (30 + 90 * hn) * min(1.0, max(0.0, (d - 40.0) / 160.0))   # sin cerros pegados al mar
    return h + 0.02 * noise.noise(Vector((x * 1.3, y * 1.3, 9.0)))


def grid(name, x0, x1, y0, y1, step, mat, coll=None, skip=None, sink=None):
    """Malla de terreno. skip(x, y): se omite el cuadro si sus cuatro esquinas caen dentro (así
    traslapa con la malla vecina en vez de dejar una rendija); sink(x, y): esas esquinas se hunden
    0,5 m para quedar bajo la malla fina."""
    nx, ny = int(round((x1 - x0) / step)) + 1, int(round((y1 - y0) / step)) + 1
    verts = []
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + i * step, y0 + j * step
            verts.append((x, y, terrain_h(x, y) - (0.5 if sink and sink(x, y) else 0.0)))
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            if skip and all(skip(x0 + (i + a) * step, y0 + (j + b) * step) for a in (0, 1) for b in (0, 1)):
                continue
            faces.append((j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i))
    o = mesh_obj(name, verts, faces, mat, coll)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


OCEAN_X, OCEAN_Y, OCEAN_TILE, OCEAN_REP = -330.0, -620.0, 150.0, 5   # oleaje real: 750 x 750 m


def fade_ocean_edges(o, width=120.0):
    """Las olas se aplanan hacia el borde de la malla (nodos de geometría después del Ocean),
    para que empalme sin costura con el plano del mar lejano."""
    half = OCEAN_TILE / 2
    lo, hi = -half, -half + OCEAN_TILE * OCEAN_REP          # extensión local de la malla
    ng = bpy.data.node_groups.new("BordeOleaje", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(pos.outputs[0], sep.inputs[0])

    def mth(op, a, b=None):
        nd = N.new("ShaderNodeMath")
        nd.operation = op
        for k, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = v
            else:
                Lk.new(v, nd.inputs[k])
        return nd.outputs[0]

    def ramp(v):   # 0 en el borde, 1 a `width` metros hacia adentro
        e = mth("MINIMUM", mth("SUBTRACT", v, lo), mth("SUBTRACT", hi, v))
        mr = N.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs[1].default_value, mr.inputs[2].default_value = 0.0, width
        Lk.new(e, mr.inputs[0])
        return mr.outputs[0]

    f = mth("MULTIPLY", ramp(sep.outputs["X"]), ramp(sep.outputs["Y"]))
    cmb = N.new("ShaderNodeCombineXYZ")
    Lk.new(sep.outputs["X"], cmb.inputs[0])
    Lk.new(sep.outputs["Y"], cmb.inputs[1])
    Lk.new(mth("MULTIPLY", sep.outputs["Z"], f), cmb.inputs[2])
    sp = N.new("GeometryNodeSetPosition")
    Lk.new(gi.outputs[0], sp.inputs["Geometry"])
    Lk.new(cmb.outputs[0], sp.inputs["Position"])
    Lk.new(sp.outputs[0], go.inputs[0])
    md = o.modifiers.new("BordeOleaje", "NODES")
    md.node_group = ng


def build_ocean(M, coll):
    """Mar: frente a la playa, una malla con oleaje real (modificador Ocean: espectro de olas,
    crestas con espuma en el atributo 'espuma'); el oleaje corta la arena de forma irregular como
    una orilla de verdad. Alrededor, hasta el horizonte, un plano con olas de bump."""
    bpy.ops.mesh.primitive_plane_add(size=2)
    o = bpy.context.object
    o.name = "MarOleaje"
    for c in o.users_collection:
        c.objects.unlink(o)
    coll.objects.link(o)
    md = o.modifiers.new("Oleaje", "OCEAN")
    md.geometry_mode = "GENERATE"
    md.spatial_size = int(OCEAN_TILE)
    md.repeat_x = md.repeat_y = OCEAN_REP
    md.resolution = md.viewport_resolution = 18
    md.wave_scale = 0.55          # olas de ~1 m
    md.wind_velocity = 9.0
    md.choppiness = 1.0
    md.wave_alignment = 0.55
    md.wave_direction = math.radians(90.0)   # avanzan hacia la costa (+Y)
    md.damping = 0.3
    md.use_normals = True
    md.use_foam = True
    md.foam_coverage = 0.12
    md.foam_layer_name = "espuma"
    md.time = float(opts.get("t_mar", "3.0"))
    # el modificador genera la malla desde (-tile/2, -tile/2) hacia +X/+Y
    o.location = (OCEAN_X + OCEAN_TILE / 2, OCEAN_Y + OCEAN_TILE / 2, SEA)
    o.data.materials.append(M["mar"])
    fade_ocean_edges(o)
    x0, y0 = OCEAN_X, OCEAN_Y
    x1, y1 = x0 + OCEAN_TILE * OCEAN_REP, y0 + OCEAN_TILE * OCEAN_REP
    R = 400000   # hasta más allá del horizonte (si no, queda una línea del cielo bajo el horizonte)
    verts = [(-R, -R, SEA), (R, -R, SEA), (R, R, SEA), (-R, R, SEA),
             (x0, y0, SEA), (x1, y0, SEA), (x1, y1, SEA), (x0, y1, SEA)]
    faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]   # marco alrededor del oleaje
    mar = mesh_obj("Mar", verts, faces, M["mar"], coll)
    for poly in mar.data.polygons:
        if poly.normal.z < 0:   # normal hacia arriba: si no, el Fresnel ve el agua desde abajo
            mar.data.flip_normals()
            break
    return o



def build_landscape(M):
    coll = bpy.data.collections.new("Paisaje")
    bpy.context.scene.collection.children.link(coll)
    near = (-160, 110, -70, 90)
    sand = grid("Playa", *near, 0.6, M["arena"], coll)
    # lejos: playa y dunas hacia los costados + cerros (sin el hueco del terreno cercano)
    inside = lambda x, y: near[0] < x < near[1] and near[2] < y < near[3]  # noqa: E731
    far = grid("Lejos", -2100, 2100, -600, 2700, 15.0, M["arena"], coll, skip=inside, sink=inside)
    far.data.materials.append(M["cerros"])
    for p in far.data.polygons:
        if shore_d(p.center.x, p.center.y) > BEACH + 4:
            p.material_index = 1
    fondo = principled("FondoMar", (0.008, 0.04, 0.05), 0.9)
    mesh_obj("FondoMar", [(-40000, -40000, SEA - 6.5), (40000, -40000, SEA - 6.5), (40000, 40000, SEA - 6.5), (-40000, 40000, SEA - 6.5)],
             [(0, 1, 2, 3)], fondo, coll)
    build_ocean(M, coll)
    return sand


# ---------------------------------------------------------------- vegetación
def load_ph(lib, ident, lod="LOD1", tag=None):
    """Variantes de un modelo de Poly Haven (una por letra), en el nivel de detalle pedido, como
    colección para instanciar al azar. Se dejan en el origen."""
    path = os.path.join(PH, ident, ident + ".blend")
    with bpy.data.libraries.load(path) as (a, b):
        names = [n for n in a.objects if n.endswith("_" + lod)] or [n for n in a.objects if "LOD" not in n]
        if tag:
            names = [n for n in names if tag in n]
        b.objects = names
    coll = bpy.data.collections.new("PH_" + ident)
    lib.children.link(coll)
    for o in b.objects:
        coll.objects.link(o)
        o.location = (0, 0, 0)
        o.rotation_euler = (0, 0, 0)
        o.parent = None
    return coll


def load_assets(M):
    """Pastos Botaniq (tonos dorados de duna) y vegetación costera de Poly Haven: arbustos de
    matorral, suculentas rastreras (como la doca), pastos y flores silvestres, rocas y troncos."""
    lib = bpy.data.collections.new("Biblioteca")
    bpy.context.scene.collection.children.link(lib)
    with bpy.data.libraries.load(CAMPO) as (a, b):
        b.objects = [n for n in a.objects if n.startswith("Grass")]
    bq = {}
    for o in b.objects:
        lib.objects.link(o)
        for sl in o.material_slots:
            sl.material = M["pastoDuna"]
        for md in o.modifiers:
            if md.type == "SUBSURF":
                md.levels = md.render_levels = min(md.render_levels, 1)
        bq[o.name.split("_spring")[0]] = o
    ph = {
        "searsia": load_ph(lib, "searsia_lucida"),
        "didelta": load_ph(lib, "didelta_spinosa"),
        "othonna": load_ph(lib, "othonna_cerarioides", "LOD2"),
        "rooibos": load_ph(lib, "wild_rooibos_bush", "LOD1"),
        "doca": load_ph(lib, "crystalline_iceplant", "LOD1"),
        "cheiri": load_ph(lib, "cheiridopsis_succulent", "LOD2"),
        "flor": load_ph(lib, "flower_heliophila", "LOD2"),
        "roca": load_ph(lib, "namaqualand_boulder_02", "LOD2"),
    }
    lib.hide_render = lib.hide_viewport = True
    return bq, ph


def place_props(coll_lib):
    """Rocas de costa en la punta de la playa y troncos de deriva en la arena (ubicados a mano)."""
    coll = bpy.data.collections.new("Rocas")
    bpy.context.scene.collection.children.link(coll)
    rk = load_ph(coll_lib, "coast_rocks_01", "LOD2")
    src = rk.objects[0]
    for x, rot, sc in ((-150.0, 0.5, 1.0), (175.0, 2.3, 0.8)):
        o = src.copy()
        coll.objects.link(o)
        y = shore_y(x) - 6.0
        o.location = (x, y, SEA - 1.2)
        o.rotation_euler = (0, 0, rot)
        o.scale = (sc, sc, sc * 1.4)
    tr = load_ph(coll_lib, "dead_tree_trunk")
    br = load_ph(coll_lib, "dry_branches_medium_01")
    for k, (x, off, rot) in enumerate(((-24.0, 9.0, 0.4), (31.0, 7.5, 2.0), (-6.0, 11.0, 1.2))):
        y = shore_y(x) + off
        src = tr.objects[0] if k < 2 else br.objects[0]
        o = src.copy()
        coll.objects.link(o)
        o.location = (x, y, terrain_h(x, y) + 0.05)
        o.rotation_euler = (0, 0, rot)


def build_vegetation(sand, bq, ph):
    """Pastos de duna y arbustos con nodos de geometría sobre el terreno cercano, según un
    atributo 'veg' (0 en la playa, la pasarela y bajo la casa; 1 en la duna)."""
    me = sand.data
    veg, cam, pat, duna, j1, j2, j2m, seto, setob = ([] for _ in range(9))
    for v in me.vertices:
        x, y = v.co.x, v.co.y
        d = shore_d(x, y)
        hd, pd = house_dist(x, y), path_dist(x, y)
        w = min(1.0, max(0.0, (d - BEACH - 1.5) / 5.0))
        libre = min(1.0, max(0.0, (hd - 0.1) / 0.5)) * min(1.0, max(0.0, (pd - 0.9) / 1.3))
        if 8 < y < 95:
            libre *= min(1.0, max(0.0, (road_dist(x, y) - 1.6) / 1.5))
        w *= libre
        cam.append(min(1.0, max(0.0, 1.4 - pd / 0.9)) if d > BEACH - 3 else 0.0)
        # duna abierta: rala y en manchones sueltos, que es el patrón contra el que se recorta el
        # sitio. Si afuera hay la misma masa que adentro, el perímetro no existe.
        w *= 0.42 * min(1.0, max(0.0, 0.55 + 1.3 * noise.noise(Vector((x / 7.0, y / 7.0, 2.2)))
                                 + 0.4 * noise.noise(Vector((x / 2.5, y / 2.5, 4.1)))))
        # ---- el sitio: patio y tres anillos de plantación ----------------------------
        # Dentro del sitio la plantación es **continua**, sin el ruido de manchones de la duna, y
        # eso es lo que la lee como plantada y no como crecida.
        # Pero la *forma* no puede ser el rectángulo concéntrico pelado: con los tres anillos y el
        # cerco calcados del contorno de la casa, el sitio se leía como una estampa geométrica
        # pegada sobre la duna ("que se vea más integrado al entorno y no tan cuadrado todo"). Así
        # que a la distancia al sitio se le suman dos cosas antes de cortar los anillos:
        #   - una **modulación angular** suave, que ensancha el jardín hacia el mar (donde está la
        #     terraza y donde uno se sienta) y lo achica hacia atrás, en vez de dejarlo parejo;
        #   - **ruido de dos octavas y amplitud grande** (±1,9 m contra los ±0,45 de antes), que
        #     hace que cada borde serpentee en vez de seguir la línea de la casa.
        # El perímetro se sigue leyendo —lo que lo marca es el contraste de densidad, no el filo—
        # pero ya no se reconoce el rectángulo.
        hp = sitio_hp(x, y)   # mismo contorno que traza el cerco
        meseta = min(1.0, max(0.0, (d - BEACH - SLOPE_W * 0.5) / 5.0))   # el sitio no baja a la playa
        # El patio sigue la misma forma modulada, con el borde bastante difuso: es grava que se
        # va perdiendo en la arena, no una losa con junta de dilatación.
        pa = min(1.0, max(0.0, (PATIO - hp) / 1.3))
        pat.append(pa)

        def anillo(a, b, borde=1.6):
            """Peso de un anillo, con transiciones largas para que las especies se mezclen."""
            return (min(1.0, max(0.0, (hp - a) / borde)) * min(1.0, max(0.0, (b - hp) / borde))
                    * libre * meseta)

        # Los anillos se **traslapan**: cada uno empieza antes de que termine el anterior y las
        # rampas son de 1,6 m, así que en la franja común conviven las dos tallas. Antes eran
        # bandas limpias de 2 m y se veían como tres aros pintados alrededor de la casa.
        # El anillo bajo arranca casi pegado a la casa y se mete por encima de la grava: en las
        # referencias el cubresuelos llega hasta el borde del deck, y dejar una explanada pelada
        # alrededor es lo que hacía ver la casa posada encima del terreno en vez de metida en él.
        g1 = anillo(0.9, J1 + 1.4)
        g2 = anillo(J1 - 2.2, J2 + 1.6)
        g3 = anillo(J2 - 2.4, SETO_1 + 1.2)
        # ---- la frondosidad baja hacia el mar ----------------------------------------
        # *"Los árboles que hay en una playa o son palmeras o crecen hacia atrás de la playa"*,
        # *"dejar como máximo arbustos chicos hacia la playa"*, y después: *"que las plantas que
        # dan hacia el mar sean menos frondosas que las que están hacia el otro lado"*.
        # `mar` es un degradado continuo de todo el sitio, 1 en el extremo que mira al agua y 0 en
        # el que mira al cerro; no un corte en la línea de fachada, que dejaba las dos mitades
        # distintas de golpe. Con él se reparten **las mismas franjas** entre dos juegos de
        # especies: las frondosas de hoja ancha (searsia, didelta, othonna) pesan hacia atrás y
        # las ralas y finas (rooibos, pastos, cheiridopsis) hacia el mar.
        mar = min(1.0, max(0.0, (HC.y + 6.0 - y) / 16.0))
        j1.append(g1)
        j2.append(g2 * (1.0 - mar))          # matas de hoja ancha: hacia el cerro
        j2m.append(g2 * mar)                 # pasto y suculenta: hacia el agua
        seto.append(g3 * (1.0 - mar))
        setob.append(g3 * mar)
        # La duna no se corta en el borde del sitio: entra un poco (al 35 %) entre lo plantado, y
        # eso es lo que cose las dos vegetaciones en vez de dejar un corte limpio.
        dentro = max(g1, g2, g3)
        # la duna también se ralea hacia el agua, por la misma razón
        duna.append(max(0.0, min(1.0, w * (0.35 + 0.65 * (1.0 - dentro))
                                 * (1.0 - 0.40 * mar) * (1.0 - pa))))
        veg.append(max(0.0, min(1.0, max(w, g1, g2, g3) * (1.0 - pa))))
    for nombre, datos in (("veg", veg), ("camino", cam), ("patio", pat), ("duna", duna),
                          ("j1", j1), ("j2", j2), ("j2m", j2m), ("seto", seto), ("setob", setob)):
        at = me.attributes.new(nombre, "FLOAT", "POINT")
        at.data.foreach_set("value", datos)
    ng = bpy.data.node_groups.new("Duna", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    join = N.new("GeometryNodeJoinGeometry")
    Lk.new(gi.outputs[0], join.inputs[0])

    def scatter(obj, dens, smin, smax, seed, lo=0.4, hi=0.65, nscale=0.15, tilt=0.12, attr="veg"):
        d = N.new("GeometryNodeDistributePointsOnFaces")
        d.inputs["Seed"].default_value = seed
        z = N.new("ShaderNodeTexNoise")
        z.noise_dimensions = "4D"
        z.inputs["W"].default_value = seed * 7.3
        z.inputs["Scale"].default_value = nscale
        r = N.new("ShaderNodeMapRange")
        r.inputs[1].default_value, r.inputs[2].default_value = lo, hi
        r.inputs[3].default_value, r.inputs[4].default_value = 0.0, dens
        Lk.new(z.outputs["Fac"], r.inputs[0])
        na = N.new("GeometryNodeInputNamedAttribute")
        na.data_type = "FLOAT"
        na.inputs["Name"].default_value = attr
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        Lk.new(r.outputs[0], mul.inputs[0])
        Lk.new(na.outputs["Attribute"], mul.inputs[1])
        Lk.new(mul.outputs[0], d.inputs["Density"])
        ins = N.new("GeometryNodeInstanceOnPoints")
        if isinstance(obj, bpy.types.Collection):   # una variante al azar de la colección
            oi = N.new("GeometryNodeCollectionInfo")
            oi.inputs["Collection"].default_value = obj
            oi.inputs["Separate Children"].default_value = True
            oi.inputs["Reset Children"].default_value = True
            ins.inputs["Pick Instance"].default_value = True
            ri = N.new("FunctionNodeRandomValue")
            ri.data_type = "INT"
            for sk in ri.inputs:
                if sk.type == "INT" and sk.name in ("Min", "Max"):
                    sk.default_value = 0 if sk.name == "Min" else len(obj.objects) - 1
            ri.inputs["Seed"].default_value = seed + 2
            Lk.new(next(o for o in ri.outputs if o.type == "INT"), ins.inputs["Instance Index"])
        else:
            oi = N.new("GeometryNodeObjectInfo")
            oi.inputs[0].default_value = obj
        rr = N.new("FunctionNodeRandomValue")
        rr.data_type = "FLOAT_VECTOR"
        rr.inputs["Max"].default_value = (tilt, tilt, 6.28)
        rr.inputs["Seed"].default_value = seed
        rs = N.new("FunctionNodeRandomValue")
        rs.data_type = "FLOAT"
        for sk in rs.inputs:
            if sk.type == "VALUE" and sk.name in ("Min", "Max"):
                sk.default_value = smin if sk.name == "Min" else smax
        rs.inputs["Seed"].default_value = seed + 1
        Lk.new(gi.outputs[0], d.inputs["Mesh"])
        Lk.new(d.outputs["Points"], ins.inputs["Points"])
        Lk.new(oi.outputs[0], ins.inputs["Instance"])
        Lk.new(rr.outputs[0], ins.inputs["Rotation"])
        Lk.new(next(o for o in rs.outputs if o.type == "VALUE"), ins.inputs["Scale"])
        Lk.new(ins.outputs[0], join.inputs[0])

    # Alturas nativas de los modelos de Poly Haven, medidas (alto en metros, min..max de las
    # variantes): searsia 0,74..2,34 | didelta 0,94..2,07 | othonna 0,46..1,97 | rooibos
    # 0,31..0,53 | doca 0,02..0,08 | cheiridopsis 0,17..0,27 | flor 0,27..0,40 | roca 0,88.
    # Las escalas de acá abajo están puestas contra esos números, no a ojo: la versión anterior
    # llevaba searsia a 1,5 y didelta a 1,9, o sea matas de 3,5 y 3,9 m, y eso es lo que Macarena
    # vio como "árboles" (*"se puede bajar un poco los árboles, para que se vea una vegetación más
    # real con el entorno"*, *"la vegetación en una playa es más vegetación baja"*).

    # --- la duna, fuera del sitio: rala, en manchones, de talla chica -------------------------
    scatter(bq["Grass_Tall_A"], 0.55, 0.7, 1.2, 21, 0.50, 0.64, 0.15, 0.12, "duna")
    scatter(bq["Grass_Karl-foerster_B"], 0.16, 0.5, 0.8, 24, 0.52, 0.66, 0.25, 0.12, "duna")
    scatter(ph["flor"], 0.03, 0.7, 1.1, 27, 0.60, 0.70, 0.20, 0.12, "duna")
    scatter(ph["searsia"], 0.05, 0.35, 0.60, 31, 0.50, 0.66, 0.06, 0.06, "duna")   # 0,3..1,4 m
    scatter(ph["didelta"], 0.09, 0.30, 0.50, 32, 0.44, 0.62, 0.05, 0.05, "duna")   # 0,3..1,0 m
    scatter(ph["othonna"], 0.10, 0.35, 0.60, 34, 0.46, 0.64, 0.10, 0.06, "duna")
    scatter(ph["rooibos"], 0.05, 1.0, 1.6, 35, 0.52, 0.68, 0.10, 0.06, "duna")     # 0,3..0,85 m
    scatter(ph["doca"], 0.40, 1.4, 2.6, 36, 0.52, 0.62, 0.10, 0.02, "duna")
    scatter(ph["cheiri"], 0.25, 0.9, 1.5, 37, 0.44, 0.64, 0.15, 0.03, "duna")
    scatter(ph["roca"], 0.030, 0.3, 1.1, 40, 0.38, 0.60, 0.05, 0.40, "duna")

    # --- el sitio: anillos graduados, y la frondosidad baja hacia el mar ---------------------
    # Umbrales de ruido casi en cero para que cada anillo sea un manto parejo. El mismo anillo se
    # planta con dos juegos de especies según el degradado `mar`: hacia el cerro las de hoja
    # ancha (searsia, didelta, othonna), hacia el agua las ralas y finas (rooibos, pastos,
    # cheiridopsis), más chicas y más separadas. Así la vegetación se va abriendo hacia la playa
    # en vez de cortarse en una línea.
    # Anillo 1 — rastreras contra el patio, iguales en todo el sitio (no son frondosas)
    scatter(ph["doca"], 7.0, 1.5, 2.4, 61, 0.02, 0.18, 0.5, 0.02, "j1")
    scatter(ph["cheiri"], 2.8, 1.4, 2.1, 62, 0.02, 0.20, 0.6, 0.03, "j1")
    scatter(ph["flor"], 0.80, 0.6, 1.0, 63, 0.10, 0.34, 0.7, 0.10, "j1")
    scatter(bq["Grass_Karl-foerster_B"], 1.60, 0.45, 0.70, 67, 0.04, 0.26, 0.7, 0.10, "j1")
    # Anillo 2 hacia el cerro — matas de hoja ancha, 0,4..1,0 m
    scatter(ph["didelta"], 1.90, 0.32, 0.50, 64, 0.02, 0.20, 0.5, 0.05, "j2")
    scatter(ph["othonna"], 1.75, 0.35, 0.55, 65, 0.02, 0.22, 0.5, 0.06, "j2")
    scatter(bq["Grass_Karl-foerster_B"], 2.30, 0.55, 0.85, 66, 0.04, 0.24, 0.6, 0.10, "j2")
    # Anillo 2 hacia el mar — lo mismo pero rala y fina: pasto, suculenta y una mata ocasional
    scatter(bq["Grass_Karl-foerster_B"], 3.40, 0.45, 0.70, 71, 0.04, 0.24, 0.6, 0.10, "j2m")
    scatter(ph["cheiri"], 1.30, 1.4, 2.0, 72, 0.04, 0.26, 0.6, 0.03, "j2m")
    scatter(ph["doca"], 2.00, 1.3, 2.1, 73, 0.06, 0.28, 0.5, 0.02, "j2m")
    scatter(ph["othonna"], 0.45, 0.26, 0.40, 74, 0.10, 0.34, 0.5, 0.06, "j2m")
    # Anillo 3 hacia el cerro — lo más alto del sitio, ~1,2..1,7 m
    scatter(ph["searsia"], 1.50, 0.50, 0.75, 51, 0.02, 0.18, 0.4, 0.04, "seto")
    scatter(ph["rooibos"], 1.25, 1.8, 2.8, 52, 0.02, 0.20, 0.4, 0.04, "seto")
    scatter(bq["Grass_Tall_A"], 3.10, 1.0, 1.5, 53, 0.02, 0.22, 0.5, 0.08, "seto")
    # Anillo 3 hacia el mar — arbustos chicos y ralos, ~0,3..0,7 m: la playa y el mar se ven por
    # encima desde el deck y desde el dron
    scatter(ph["rooibos"], 1.50, 0.9, 1.4, 55, 0.06, 0.26, 0.4, 0.04, "setob")
    scatter(ph["cheiri"], 0.80, 1.3, 1.9, 56, 0.06, 0.28, 0.5, 0.03, "setob")
    scatter(bq["Grass_Karl-foerster_B"], 3.20, 0.40, 0.62, 57, 0.08, 0.30, 0.6, 0.10, "setob")
    Lk.new(join.outputs[0], go.inputs[0])
    md = sand.modifiers.new("Duna", "NODES")
    md.node_group = ng



# ------------------------------------------- fundaciones y borde del antejardín (revisión Macarena)
def build_fundaciones(M, coll):
    """Dados de hormigón bajo cada pilote y sobrecimiento de piedra en el borde del antejardín.

    Macarena, sobre las primeras fotos: "no se construye arriba de arena". Los pilotes del STL
    bajan hasta GROUND y ahí terminan, así que desde el dron se leen clavados en la arena, sin
    fundación. Lo que corresponde es que cada pilote apoye en un dado que asoma del terreno —eso
    es lo que se ve en una casa de playa real— y que el jardín tenga su borde construido justo
    donde el terreno empieza a caer hacia la duna, que es además lo que separa el antejardín de la
    playa. El dado mide 0,50 x 0,50 y sobresale 0,14 m: a la altura de dron se lee como apoyo, no
    como zócalo corrido, que taparía el aire bajo la casa.
    """
    po = bpy.data.objects.get("Cipres_pilote")
    dados = []
    if po:
        me = po.data
        for g in islas(me):
            vs = [me.vertices[i].co for f in g for i in me.polygons[f].vertices]
            x0, x1 = min(v.x for v in vs), max(v.x for v in vs)
            y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
            if max(x1 - x0, y1 - y0) > 0.6:       # no es un pilote suelto
                continue
            dados.append(((x0 + x1) / 2, (y0 + y1) / 2))
    for i, (cx, cy) in enumerate(dados):
        box("Dado_%03d" % i, cx - 0.25, cx + 0.25, cy - 0.25, cy + 0.25,
            GROUND - 0.30, GROUND + 0.19, M["hormigon"], coll)
    # No va sobrecimiento ni muro de borde en el jardín: se probó una cinta de piedra siguiendo la
    # curva de la orilla a 34 m y en los encuadres de aprobación cae justo en el borde inferior del
    # cuadro, donde se lee como escombro y no como borde construido. El antejardín se separa de la
    # playa por el cambio de suelo (plantado contra arena) y por el sendero, que es como se lee en
    # las referencias que mandó Macarena.
    print("fundaciones: %d dados" % len(dados))
    build_cerco(M, coll)


def sitio_hp(x, y):
    """La misma distancia modulada al sitio que usa build_vegetation, para que el cerco y el
    jardín compartan exactamente el mismo contorno."""
    ang = math.atan2(y - HC.y, x - HC.x)
    # Amplitudes chicas a propósito: con 0,30/0,17/0,10 el sitio quedaba tan lobulado que el patio
    # se estiraba a 6 m por un lado y a 2 por el otro, y la casa se veía flotando en una explanada.
    lob = (1.0 + 0.17 * math.sin(ang * 1.0 + 4.3) + 0.11 * math.sin(ang * 3.0 - 1.1)
           + 0.07 * math.sin(ang * 5.0 + 2.6))
    return (house_dist(x, y) / lob
            + 1.25 * noise.noise(Vector((x / 7.0, y / 7.0, 8.3)))
            + 0.65 * noise.noise(Vector((x / 2.6, y / 2.6, 3.9))))


def build_cerco(M, coll):
    """Cerco de tablillas de madera por fuera del seto, en los tres lados que miran al mar.

    El seto da la masa y el cerco da la línea. Es el cerco de tablillas verticales separadas de la
    referencia, y funciona donde no funcionaba un sobrecimiento de piedra: una tablilla es un
    elemento delgado y repetido, se lee como borde aunque el encuadre la corte.

    **No va en rectángulo.** La primera versión seguía las cuatro caras del rectángulo de la casa
    y era lo más cuadrado de la escena. Ahora recorre la misma curva modulada que el jardín
    (`sitio_hp`), buscándola por bisección a lo largo de cada rayo que sale del centro de la casa:
    serpentea con el borde plantado, las tablillas se inclinan con el terreno y el conjunto se lee
    como un cerco de playa puesto a mano. Va sólo en los lados que miran al mar; atrás queda
    abierto, que es por donde entra el camino, y se abre donde cruza el sendero a la playa.
    """
    pts = []
    pasos = 520
    for k in range(pasos):
        ang = -math.pi + 2 * math.pi * k / pasos
        ca, sa = math.cos(ang), math.sin(ang)
        lo, hi = 1.0, 40.0                            # bisección sobre el radio desde el centro
        for _ in range(26):
            mid = (lo + hi) / 2
            if sitio_hp(HC.x + ca * mid, HC.y + sa * mid) < CERCO:
                lo = mid
            else:
                hi = mid
        px, py = HC.x + ca * lo, HC.y + sa * lo
        if py > HC.y + 6.0:                           # atrás no hay cerco: entra el camino
            continue
        if path_dist(px, py) < 1.7:                   # ni donde cruza el sendero
            continue
        pts.append((px, py, ang))
    # tablillas a paso constante sobre la curva, no a paso de ángulo
    verts, faces, puestas, ult = [], [], 0, None
    for (px, py, ang) in pts:
        if ult is not None and math.hypot(px - ult[0], py - ult[1]) < 0.25:
            continue
        ult = (px, py)
        h = 0.84 + 0.10 * noise.noise(Vector((px * 1.7, py * 1.7, 3.3)))
        z = terrain_h(px, py) - 0.25
        # la tablilla se orienta perpendicular al radio y se inclina un poco al azar
        nx, ny = math.cos(ang), math.sin(ang)
        tx, ty = -ny, nx                              # tangente a la curva
        incl = 0.09 * noise.noise(Vector((px * 2.3, py * 2.3, 7.1)))
        a, b = 0.048, 0.016                           # media anchura y medio espesor
        base = len(verts)
        for dz, lean in ((0.0, 0.0), (h, incl)):
            for (u, v) in ((-a, -b), (a, -b), (a, b), (-a, b)):
                verts.append((px + tx * u + nx * (v + lean), py + ty * u + ny * (v + lean), z + dz))
        faces += [(base, base + 1, base + 5, base + 4), (base + 1, base + 2, base + 6, base + 5),
                  (base + 2, base + 3, base + 7, base + 6), (base + 3, base, base + 4, base + 7),
                  (base + 4, base + 5, base + 6, base + 7)]
        puestas += 1
    if faces:
        mesh_obj("Cipres_Cerco", verts, faces, M["cerco"], coll)
    print("cerco: %d tablillas" % puestas)


# ---------------------------------------------------------------- contexto: camino, vecinos, árboles
# camino de tierra que llega por detrás de la casa (porch de acceso) y sube hacia los cerros
ROAD = [(8.7, 10.5), (12.0, 30.0), (18.0, 60.0), (8.0, 100.0), (-25.0, 150.0), (-70.0, 210.0),
        (-110.0, 290.0), (-150.0, 380.0), (-210.0, 480.0), (-260.0, 620.0), (-300.0, 800.0)]


def road_points(step=1.5):
    """Puntos del eje del camino (Catmull-Rom por los nodos de ROAD)."""
    pts = []
    P = [ROAD[0]] + ROAD + [ROAD[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (Vector(P[i - 1]), Vector(P[i]), Vector(P[i + 1]), Vector(P[i + 2]))
        n = max(2, int((p2 - p1).length / step))
        for k in range(n):
            t = k / n
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    pts.append(Vector(ROAD[-1]))
    return pts


_ROAD_PTS = None


def road_dist(x, y):
    """Distancia (m) al eje del camino (sólo se usa cerca de la casa)."""
    global _ROAD_PTS
    if _ROAD_PTS is None:
        _ROAD_PTS = road_points(1.0)
    if y < 8 or y > 140:
        return 99.0
    return min(math.hypot(x - p.x, y - p.y) for p in _ROAD_PTS if abs(p.y - y) < 6)


def road_mat():
    """Huella de tierra: dos surcos de ruedas más oscuros y pasto en el centro y los bordes."""
    m, n, l = new_mat("Camino")
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    uv = n.new("ShaderNodeUVMap")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(uv.outputs["UV"], sep.inputs[0])
    tc = n.new("ShaderNodeTexCoord")
    v = sep.outputs["Y"]
    rut = N.math("MAXIMUM", N.math("SUBTRACT", 1.0, N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", v, 0.27)), 0.0, 0.12)),
                 N.math("SUBTRACT", 1.0, N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", v, 0.73)), 0.0, 0.12)))
    mid = N.math("SUBTRACT", 1.0, N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", v, 0.5)), 0.04, 0.12))
    edge = N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", v, 0.5)), 0.38, 0.5)
    nz = N.noise(tc.outputs["Object"], 1.2, 5)
    col = N.mix(N.math("MULTIPLY", rut, 0.7), (0.4, 0.33, 0.24), (0.27, 0.22, 0.15))
    grass = N.math("MULTIPLY", N.math("MAXIMUM", mid, edge), N.smooth(nz, 0.35, 0.6))
    col = N.mix(grass, col, (0.16, 0.16, 0.08))
    l.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    # el borde se funde con el terreno
    tr = n.new("ShaderNodeBsdfTransparent")
    mx = n.new("ShaderNodeMixShader")
    l.new(N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", v, 0.5)), 0.42, 0.5), mx.inputs["Fac"])
    l.new(b.outputs[0], mx.inputs[1])
    l.new(tr.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], n["Material Output"].inputs["Surface"])
    return m


def build_road(coll):
    pts = road_points(1.5)
    verts, faces, uvs = [], [], []
    half = 1.8
    for i, p in enumerate(pts):
        q = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        nrm = Vector((-q.y, q.x)).normalized()
        lift = 0.04 if p.y < 85 else 0.35        # sobre el terreno lejano (malla gruesa) va más alto
        for sgn in (-1, 1):
            a = p + nrm * half * sgn
            verts.append((a.x, a.y, terrain_h(a.x, a.y) + lift))
    for i in range(len(pts) - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    o = mesh_obj("Camino", verts, faces, road_mat(), coll)
    uvl = o.data.uv_layers.new(name="UVMap")
    for poly in o.data.polygons:
        for li in poly.loop_indices:
            vi = o.data.loops[li].vertex_index
            uvl.data[li].uv = ((vi // 2) * 1.5 / 4.0, float(vi % 2))
    return o


VECINOS = [  # x, y, giro (°), ancho, fondo, alto de muro, muro, techo
    (55.0, 165.0, 20, 11, 7, 2.7, "blanco", "gris"), (-88.0, 245.0, -15, 9, 6, 2.6, "madera", "gris"),
    (-120.0, 262.0, 5, 12, 7, 2.8, "blanco", "teja"), (95.0, 330.0, 35, 10, 7, 2.6, "negro", "gris"),
    (-185.0, 420.0, -25, 9, 6, 2.6, "madera", "teja"), (170.0, 470.0, 10, 13, 8, 3.0, "blanco", "gris"),
    (-265.0, 530.0, 0, 10, 7, 2.7, "blanco", "teja"), (265.0, 395.0, -40, 9, 6, 2.6, "madera", "gris"),
    (-35.0, 590.0, 15, 11, 7, 2.7, "negro", "gris"), (-330.0, 650.0, 30, 10, 6, 2.6, "blanco", "teja"),
    (330.0, 560.0, -10, 12, 7, 2.8, "blanco", "gris"),
]


def build_neighbors(coll):
    """Casas vecinas lejanas (volúmenes simples a dos aguas): dan contexto sin quitar calma."""
    mats = {"blanco": principled("VecMuroBlanco", (0.62, 0.6, 0.56), 0.8),
            "madera": principled("VecMuroMadera", (0.32, 0.22, 0.14), 0.7),
            "negro": principled("VecMuroNegro", (0.03, 0.03, 0.03), 0.6),
            "gris": principled("VecTechoGris", (0.08, 0.08, 0.085), 0.5),
            "teja": principled("VecTechoTeja", (0.22, 0.09, 0.05), 0.7),
            "vidrio": principled("VecVentana", (0.02, 0.025, 0.03), 0.1)}
    for k, (x, y, rot, w, d, h, wall, roof) in enumerate(VECINOS):
        z = min(terrain_h(x + dx, y + dy) for dx in (-w / 2, w / 2) for dy in (-d / 2, d / 2)) - 0.3
        r = h + w * 0.28
        verts = [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0),
                 (-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, d / 2, h), (-w / 2, d / 2, h),
                 (0, -d / 2, r), (0, d / 2, r)]
        faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 8), (6, 7, 9)]
        o = mesh_obj(f"Vecino{k}", verts, faces, mats[wall], coll)
        roof_v = [(-w / 2 - 0.4, -d / 2 - 0.4, h - 0.2), (0, -d / 2 - 0.4, r), (0, d / 2 + 0.4, r),
                  (-w / 2 - 0.4, d / 2 + 0.4, h - 0.2), (w / 2 + 0.4, -d / 2 - 0.4, h - 0.2), (w / 2 + 0.4, d / 2 + 0.4, h - 0.2)]
        t = mesh_obj(f"VecinoTecho{k}", roof_v, [(0, 1, 2, 3), (1, 4, 5, 2)], mats[roof], coll)
        sol = t.modifiers.new("e", "SOLIDIFY")
        sol.thickness = 0.15
        win = mesh_obj(f"VecinoVentana{k}", [(-w * 0.3, -d / 2 - 0.02, 0.9), (w * 0.3, -d / 2 - 0.02, 0.9),
                                             (w * 0.3, -d / 2 - 0.02, h - 0.4), (-w * 0.3, -d / 2 - 0.02, h - 0.4)],
                       [(0, 1, 2, 3)], mats["vidrio"], coll)
        for ob in (o, t, win):
            ob.location = (x, y, z)
            ob.rotation_euler = (0, 0, math.radians(rot))


def foliage_mat(name, c1, c2):
    m, n, l = new_mat(name)
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    info = n.new("ShaderNodeObjectInfo")
    tc = n.new("ShaderNodeTexCoord")
    v = N.math("ADD", N.math("MULTIPLY", info.outputs["Random"], 0.6), N.math("MULTIPLY", N.noise(tc.outputs["Object"], 3.0, 4), 0.4))
    l.new(N.mix(v, c1, c2), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    bmp = n.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.8
    l.new(N.noise(tc.outputs["Object"], 4.0, 4), bmp.inputs["Height"])
    l.new(bmp.outputs["Normal"], b.inputs["Normal"])
    return m


def make_trees(lib):
    """Pinos y cipreses macrocarpa simples (sólo se ven a lo lejos): tronco + copas irregulares."""
    bark = principled("Corteza", (0.08, 0.06, 0.045), 0.9)
    pino = foliage_mat("CopaPino", (0.035, 0.042, 0.022), (0.075, 0.08, 0.042))
    cipres = foliage_mat("CopaCipres", (0.042, 0.048, 0.025), (0.088, 0.09, 0.048))
    out = []
    rnd = random.Random(3)
    for k in range(4):
        parts = []
        h = rnd.uniform(9, 15)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.22, depth=h, location=(0, 0, h / 2))
        parts.append(bpy.context.object)
        parts[-1].data.materials.append(bark)
        cyp = k >= 2
        for j in range(5 if cyp else 4):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
            c = bpy.context.object
            if cyp:   # macrocarpa: copa ancha y aplanada, en capas
                c.location = (rnd.uniform(-1.5, 1.5), rnd.uniform(-1.5, 1.5), h * rnd.uniform(0.55, 0.95))
                c.scale = (rnd.uniform(2.5, 3.5), rnd.uniform(2.5, 3.5), rnd.uniform(1.3, 1.9))
            else:     # pino: copa alta y redondeada
                c.location = (rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), h * (0.72 + 0.08 * j))
                c.scale = (rnd.uniform(1.8, 2.6), rnd.uniform(1.8, 2.6), rnd.uniform(0.9, 1.3))
            dsp = c.modifiers.new("d", "DISPLACE")
            tex = bpy.data.textures.new(f"copa{k}{j}", "CLOUDS")
            tex.noise_scale = 0.6
            dsp.texture, dsp.strength = tex, 0.6
            c.data.materials.append(cipres if cyp else pino)
            parts.append(c)
        bpy.ops.object.select_all(action="DESELECT")
        for o in parts:
            o.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        t = bpy.context.object
        t.name = f"Arbol{k}"
        for c in t.users_collection:
            c.objects.unlink(t)
        lib.objects.link(t)
        out.append(t)
    return out


def build_far_trees(far, trees):
    """Arboledas en el paisaje lejano: en manchones, más en los cerros y junto a las casas
    vecinas; nunca en la playa ni cerca de la casa (atributo 'bosque')."""
    me = far.data
    w = []
    for v in me.vertices:
        x, y = v.co.x, v.co.y
        d = shore_d(x, y)
        a = min(1.0, max(0.0, (d - BEACH - 25) / 40.0)) * min(1.0, max(0.0, (math.hypot(x - 6, y - 4) - 110) / 80.0))
        clump = 0.5 + 0.5 * noise.noise(Vector((x / 140.0, y / 140.0, 7.7)))
        near_house = max((max(0.0, 1.0 - math.hypot(x - vx, y - vy) / 45.0) for vx, vy, *_ in VECINOS), default=0)
        hill = min(1.0, max(0.0, (y - 250) / 250.0))
        # En la playa del norte el cerro es roca y matorral pelado: el arbolado se concentra
        # donde hay riego —las casas vecinas— y queda alguna mancha suelta en las quebradas.
        w.append(a * min(1.0, max(0.0, (clump - 0.72) * 1.6 + 1.0 * near_house)))
    at = me.attributes.new("bosque", "FLOAT", "POINT")
    at.data.foreach_set("value", w)
    lib_c = bpy.data.collections.new("Arboles")
    bpy.data.collections["Biblioteca"].children.link(lib_c)
    for t in trees:
        for c in t.users_collection:
            c.objects.unlink(t)
        lib_c.objects.link(t)
    ng = bpy.data.node_groups.new("Arboleda", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "POISSON"
    dist.inputs["Distance Min"].default_value = 5.0
    dist.inputs["Density Max"].default_value = 0.0018   # una fracción de Huingán: cerro pelado
    na = N.new("GeometryNodeInputNamedAttribute")
    na.data_type = "FLOAT"
    na.inputs["Name"].default_value = "bosque"
    Lk.new(na.outputs["Attribute"], dist.inputs["Density Factor"])
    Lk.new(gi.outputs[0], dist.inputs["Mesh"])
    ins = N.new("GeometryNodeInstanceOnPoints")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = lib_c
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ins.inputs["Pick Instance"].default_value = True
    ri = N.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    for sk in ri.inputs:
        if sk.type == "INT" and sk.name in ("Min", "Max"):
            sk.default_value = 0 if sk.name == "Min" else len(trees) - 1
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Max"].default_value = (0.05, 0.05, 6.28)
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    for sk in rs.inputs:
        if sk.type == "VALUE" and sk.name in ("Min", "Max"):
            sk.default_value = 0.7 if sk.name == "Min" else 1.3
    Lk.new(dist.outputs["Points"], ins.inputs["Points"])
    Lk.new(ci.outputs[0], ins.inputs["Instance"])
    Lk.new(next(o for o in ri.outputs if o.type == "INT"), ins.inputs["Instance Index"])
    Lk.new(rr.outputs[0], ins.inputs["Rotation"])
    Lk.new(next(o for o in rs.outputs if o.type == "VALUE"), ins.inputs["Scale"])
    join = N.new("GeometryNodeJoinGeometry")
    Lk.new(gi.outputs[0], join.inputs[0])
    Lk.new(ins.outputs[0], join.inputs[0])
    Lk.new(join.outputs[0], go.inputs[0])
    md = far.modifiers.new("Arboleda", "NODES")
    md.node_group = ng


def build_context(M):
    coll = bpy.data.collections.new("Contexto")
    bpy.context.scene.collection.children.link(coll)
    build_road(coll)
    build_neighbors(coll)
    build_far_trees(bpy.data.objects["Lejos"], make_trees(bpy.data.collections["Biblioteca"]))


# ---------------------------------------------------------------- cielo, render y cámara
def build_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Cielo")
    sc.world = w
    n, l = w.node_tree.nodes, w.node_tree.links
    bg = n["Background"]
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    b = (HDRI_SUN_U - 0.5) * 2 * math.pi
    az0 = math.degrees(math.atan2(math.cos(b), -math.sin(b)))
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(SUN_AZ - az0))
    env = n.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(HDRI, check_existing=True)
    l.new(tc.outputs["Generated"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], env.inputs["Vector"])
    # la cámara ve el cielo del HDRI sólo en lo alto (nubes); cerca del horizonte, donde el HDRI
    # trae su propio paisaje (árboles, una pérgola), ve un cielo físico con el sol en el mismo lugar
    sky = n.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(SUN_ELEV)
    sky.sun_rotation = math.radians(90.0 - SUN_AZ)
    sky.aerosol_density = AEROSOL
    # bajo el horizonte el cielo físico es "suelo" oscuro: los reflejos rasantes del mar lo verían
    # como una línea oscura en el horizonte. Se usa el cielo en espejo (z -> |z|).
    sxyz = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sxyz.inputs[0])
    az_ = n.new("ShaderNodeMath")
    az_.operation = "ABSOLUTE"
    l.new(sxyz.outputs["Z"], az_.inputs[0])
    cxyz = n.new("ShaderNodeCombineXYZ")
    l.new(sxyz.outputs["X"], cxyz.inputs[0])
    l.new(sxyz.outputs["Y"], cxyz.inputs[1])
    l.new(az_.outputs[0], cxyz.inputs[2])
    l.new(cxyz.outputs[0], sky.inputs["Vector"])
    gain = n.new("ShaderNodeMix")
    gain.data_type = "RGBA"
    gain.blend_type = "MULTIPLY"
    gain.inputs[0].default_value = 1.0
    gain.inputs[7].default_value = (SKY_GAIN, SKY_GAIN, SKY_GAIN, 1)
    l.new(sky.outputs["Color"], gain.inputs[6])
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sep.inputs[0])
    hi = n.new("ShaderNodeMapRange")
    hi.interpolation_type = "SMOOTHSTEP"
    hi.inputs[1].default_value, hi.inputs[2].default_value = 0.3, 0.6   # seno de la elevación
    l.new(sep.outputs["Z"], hi.inputs[0])
    cam_sky = n.new("ShaderNodeMix")
    cam_sky.data_type = "RGBA"
    l.new(hi.outputs[0], cam_sky.inputs[0])
    l.new(gain.outputs[2], cam_sky.inputs[6])
    l.new(env.outputs["Color"], cam_sky.inputs[7])
    lp = n.new("ShaderNodeLightPath")
    pick = n.new("ShaderNodeMix")
    pick.data_type = "RGBA"
    seen = n.new("ShaderNodeMath")          # cámara o reflejos (mar, vidrios) ven el cielo limpio
    seen.operation = "MAXIMUM"
    l.new(lp.outputs["Is Camera Ray"], seen.inputs[0])
    l.new(lp.outputs["Is Glossy Ray"], seen.inputs[1])
    l.new(seen.outputs[0], pick.inputs[0])
    l.new(env.outputs["Color"], pick.inputs[6])
    l.new(cam_sky.outputs[2], pick.inputs[7])
    l.new(pick.outputs[2], bg.inputs[0])
    w.mist_settings.start = 60
    w.mist_settings.depth = 2600
    w.mist_settings.falloff = "LINEAR"


def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = int(opts["samples"])
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.max_bounces = 6
    # Un rebote difuso más que en Huingán (2): la arena clara del norte tiene albedo alto y es
    # la que llena de luz la cara en sombra —la fachada de acceso queda a contraluz—. Es la misma
    # excepción que RECETA.md §5 hace para la nieve, por la misma razón.
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 2
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 12
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.use_denoising = True
    w, h = (int(v) for v in opts["res"].split("x"))
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.use_white_balance = True
    sc.view_settings.white_balance_temperature = WB_TEMP
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - High Contrast"
    sc.view_settings.exposure = -0.45 + AJ.get("exp", 0.0)   # sol alto sobre arena clara: se quema fácil
    sc.view_layers[0].use_pass_mist = True
    # bruma atmosférica azulada en compositor (sólo sobre el terreno lejano)
    nt = bpy.data.node_groups.new("Bruma", "CompositorNodeTree")
    nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = nt
    rl = nt.nodes.new("CompositorNodeRLayers")
    go = nt.nodes.new("NodeGroupOutput")

    def mnode(op, b):
        nd = nt.nodes.new("ShaderNodeMath")
        nd.operation = op
        nd.inputs[1].default_value = b
        return nd

    # bruma = 0,34 · (1 − e^(−(z − 60) / 2200)), sobre todo lo que no es cielo (z < 10 km de cámara
    # para el cielo no hay superficie: su profundidad es enorme). Crece sin corte hasta el horizonte.
    # Mucho más floja y de escala más larga que en Huingán (0,62 con 900 m): en el norte seco el
    # cerro de enfrente se ve nítido, y una bruma de costa central lo lavaría.
    sc.view_layers[0].use_pass_z = True
    zrel = mnode("SUBTRACT", 60.0)
    pos = mnode("MAXIMUM", 0.0)
    sc_ = mnode("DIVIDE", -2200.0)
    ex = mnode("EXPONENT", 0.0)
    one = mnode("SUBTRACT", 1.0)
    sky = mnode("LESS_THAN", 1.0e7)
    mul = mnode("MULTIPLY", 1.0)
    amt = mnode("MULTIPLY", 0.34)
    one.inputs[0].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[7].default_value = (0.74, 0.74, 0.73, 1)   # bruma casi neutra, no azulada
    nt.links.new(rl.outputs["Depth"], zrel.inputs[0])
    nt.links.new(zrel.outputs[0], pos.inputs[0])
    nt.links.new(pos.outputs[0], sc_.inputs[0])
    nt.links.new(sc_.outputs[0], ex.inputs[0])
    nt.links.new(ex.outputs[0], one.inputs[1])
    nt.links.new(rl.outputs["Depth"], sky.inputs[0])
    nt.links.new(one.outputs[0], mul.inputs[0])
    nt.links.new(sky.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], amt.inputs[0])
    # + una bruma de lejanía que funde el mar con el cielo en el horizonte: 0,22 · (1 − e^(−z / 11000))
    far_s = mnode("DIVIDE", -11000.0)
    far_e = mnode("EXPONENT", 0.0)
    far_1 = mnode("SUBTRACT", 1.0)
    far_1.inputs[0].default_value = 1.0
    far_a = mnode("MULTIPLY", 0.22)
    far_m = mnode("MULTIPLY", 1.0)
    tot = mnode("ADD", 0.0)
    nt.links.new(pos.outputs[0], far_s.inputs[0])
    nt.links.new(far_s.outputs[0], far_e.inputs[0])
    nt.links.new(far_e.outputs[0], far_1.inputs[1])
    nt.links.new(far_1.outputs[0], far_a.inputs[0])
    nt.links.new(far_a.outputs[0], far_m.inputs[0])
    nt.links.new(sky.outputs[0], far_m.inputs[1])
    nt.links.new(amt.outputs[0], tot.inputs[0])
    nt.links.new(far_m.outputs[0], tot.inputs[1])
    nt.links.new(tot.outputs[0], mix.inputs[0])
    nt.links.new(rl.outputs["Image"], mix.inputs[6])
    # separación de tintes por luminancia: sombras al azul, luces al ámbar (ver SPLIT_FRIO)
    bw = nt.nodes.new("CompositorNodeRGBToBW")
    nt.links.new(mix.outputs[2], bw.inputs[0])
    luma = mnode("MINIMUM", 1.0)
    nt.links.new(bw.outputs[0], luma.inputs[0])
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs[6].default_value = SPLIT_FRIO
    tint.inputs[7].default_value = SPLIT_CALIDO
    nt.links.new(luma.outputs[0], tint.inputs[0])
    grad = nt.nodes.new("ShaderNodeMix")
    grad.data_type = "RGBA"
    grad.blend_type = "MULTIPLY"
    grad.inputs[0].default_value = 1.0
    nt.links.new(mix.outputs[2], grad.inputs[6])
    nt.links.new(tint.outputs[2], grad.inputs[7])
    hs = nt.nodes.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = SATURACION
    nt.links.new(grad.outputs[2], hs.inputs["Image"])
    nt.links.new(hs.outputs[0], go.inputs[0])


# tomas fijas de dron desde el mar, a cada lado del frente (más abiertas que en Lingue, para
# poder reencuadrar y desenfocar en la edición)
VISTAS = {
    # Encuadres rehechos en la tercera revisión de Macarena ("y en el render darán la sensación de
    # mirar a la playa?", con la referencia casa-cipres-2: casa baja sobre la duna, mar en cuadro).
    # Las dos primeras estaban a 9,5 m de altura y miraban del mar hacia el cerro, así que la casa
    # se recortaba contra el cerro y del mar quedaba una franja pálida en el borde: son las que ella
    # vio. Ahora van bajas (3,2 m, a la altura de quien camina por la duna) y abiertas hacia el
    # oeste y el este, que es por donde la costa se curva y vuelve a aparecer el agua.
    "izq": ((23.5, -18.0, 2.9), (5.0, 1.5, 2.2), 30),
    "der": ((-13.5, -13.0, 2.9), (6.5, 2.0, 2.2), 30),
    # opuestas: desde atrás (acceso y camino), mirando hacia el mar
    "izq_atras": ((22.0, 30.0, 9.5), (6.1, 7.0, 1.4), 30),
    "der_atras": ((-10.0, 30.0, 9.5), (6.1, 7.0, 1.4), 30),
    # la respuesta literal a "¿darán la sensación de mirar a la playa?": desde el living, el
    # ventanal del mar enmarcando el antejardín, la duna, la playa y el agua
    "mar": ((6.1, 5.9, 1.62), (6.1, -40.0, 1.25), 22),
    # cerca del frente vidriado: con ésta se revisa el forro de los vanos (revisión 1) y los
    # materiales del casco, que a 35 m no se leen
    "detalle": ((17.0, -11.0, 3.4), (7.5, 2.6, 2.1), 35),
}


def build_nubes():
    """Cúmulos altos, por la segunda revisión de Macarena ("que no se vean tan planas las imágenes
    en tonalidades"). Con el cielo liso, dos tercios de cada toma vertical son un degradado sin un
    solo acento y el azul que trae el grading no tiene contra qué leerse.

    No es volumen —costaría carísimo y siempre se las ve de lejos—: es la proyección de un plano de
    nubes a NUBE_H metros sobre una cúpula de radio NUBE_R, con la perspectiva resuelta en nodos
    (x' = x·h/z), así que se achatan y se apiñan hacia el horizonte como las de verdad en vez de
    repetirse del mismo tamaño por todo el cielo. Sólo las ven la cámara y los reflejos: no dan
    sombra ni aportan luz de rebote, así que el sol del HDRI y toda la iluminación quedan igual.
    """
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=NUBE_R,
                                         location=(XC, 0.0, 0.0))
    o = bpy.context.object
    o.name = "Nubes"
    m, n, l = new_mat("Nubes")
    N = Nodos(n, l)
    n.remove(n["Principled BSDF"])
    geo = n.new("ShaderNodeNewGeometry")
    rel = n.new("ShaderNodeVectorMath")      # posición respecto del centro de la cúpula
    rel.operation = "SUBTRACT"
    rel.inputs[1].default_value = (XC, 0.0, 0.0)
    l.new(geo.outputs["Position"], rel.inputs[0])
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(rel.outputs["Vector"], sep.inputs[0])
    # factor de proyección h/z, con el denominador acotado para que el horizonte no se vaya a
    # infinito (si no, el ruido se estira hasta hacer bandas de kilómetros)
    t = N.math("DIVIDE", NUBE_H, N.math("MAXIMUM", sep.outputs["Z"], NUBE_R * 0.05))
    uv = n.new("ShaderNodeVectorMath")
    uv.operation = "SCALE"
    l.new(rel.outputs["Vector"], uv.inputs[0])
    l.new(t, uv.inputs["Scale"])
    esc = n.new("ShaderNodeVectorMath")      # a unidades de ruido: una nube cada ~1,3 km
    esc.operation = "SCALE"
    esc.inputs["Scale"].default_value = 1.0 / 2600.0
    l.new(uv.outputs["Vector"], esc.inputs[0])
    cum = N.noise(esc.outputs["Vector"], 1.0, 8, 0.58, 0.2)      # cúmulos
    fleco = N.noise(esc.outputs["Vector"], 6.0, 6, 0.70)         # borde deshilachado
    dens = N.math("ADD", cum, N.math("MULTIPLY", N.math("SUBTRACT", fleco, 0.5), 0.22))
    masa = N.smooth(dens, 0.62 - 0.22 * NUBE_COBERTURA, 0.70 - 0.22 * NUBE_COBERTURA)
    # nada de nubes bajo el horizonte, y entrada suave justo encima
    alto = N.smooth(N.math("DIVIDE", sep.outputs["Z"], NUBE_R), 0.012, 0.085)
    fac = N.math("MULTIPLY", masa, alto)
    tr = n.new("ShaderNodeBsdfTransparent")
    em = n.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = NUBE_BRILLO
    # el vientre de la nube, más denso, tira a gris azulado; el borde al blanco del sol
    l.new(N.mix(N.smooth(cum, 0.62, 0.92), (1.0, 0.985, 0.95), (0.60, 0.65, 0.76)),
          em.inputs["Color"])
    mixs = n.new("ShaderNodeMixShader")
    l.new(fac, mixs.inputs["Fac"])
    l.new(tr.outputs[0], mixs.inputs[1])
    l.new(em.outputs[0], mixs.inputs[2])
    l.new(mixs.outputs[0], n["Material Output"].inputs["Surface"])
    o.data.materials.append(m)
    o.visible_shadow = o.visible_diffuse = o.visible_transmission = False
    o.visible_volume_scatter = False
    return o


def build_camera():
    sc = bpy.context.scene
    cam = link(bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara")))
    sc.camera = cam
    loc, tgt, lens = VISTAS[opts["vista"]]
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_end = 5000
    return cam


# ---------------------------------------------------------------- recorrido de dron (por secciones)
# El reel se divide en secciones que se renderizan por separado (--vista dron --tramo sN) y se unen
# en la edición como una sola toma de dron (la última pose de una es la primera de la siguiente),
# con la misma lógica del reel de Casa Lingue:
#   s1  aproximación: parte lejos y alto sobre la playa y se acerca en espiral, desacelerando,
#       hasta la diagonal frontal izquierda                                                10 s
#   s2  vuelo lento rodeando el frente hacia el costado, a distancia casi constante
#   s3  sube a la vista aérea y el techo se corta: recintos hasta la cenital
#   s4  paso a la planta y la lámina (post 2D, como tools/video_corte.py en Lingue)
#   s5  baja en espiral hacia la fachada de acceso y el camino
#   s6  sube, cruza al frente con luz de atardecer y se aleja (toma final)
# Un dron no hace zoom: la distancia cambia de forma continua y suave (nunca "respira" con el giro);
# el encuadre adaptable sólo fija la distancia final para que la casa quepa en pantalla.
SECCIONES = {"s1": 240, "s2": 192, "s3": 240, "s5": 192}
INICIO = {"s2": 0, "s3": 192, "s5": 432}      # cuadro de inicio de cada sección en la ruta continua s2..s5
CASA_BOX = (0.0, L, -0.75, D + 0.75, GROUND, CUMBRERA)   # caja de la casa (con escaleras) para encuadrar
CASA_C = Vector((L / 2, D / 2, 1.6))                 # punto al que mira el dron
FIT = 0.74                                           # ancho de pantalla que ocupa la casa


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def fit_distance(direc, target, lens, aspect, fit=FIT):
    """Distancia a la que la caja de la casa ocupa `fit` del ancho de pantalla, mirando a `target`
    desde la dirección `direc` (vector unitario desde el objetivo hacia la cámara). De frente la
    casa muestra todo su largo y la cámara queda más lejos; en diagonal, más cerca."""
    fwd = -direc
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd)
    half_w = (36.0 * aspect / 2) / lens          # sensor ajustado al alto (vertical): tan(fov_h/2)
    half_h = (36.0 / 2) / lens
    x0, x1, y0, y1, z0, z1 = CASA_BOX
    corners = [Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    lo, hi = 5.0, 200.0
    for _ in range(40):
        dist = (lo + hi) / 2
        cam = target + direc * dist
        ok = True
        for c in corners:
            v = c - cam
            depth = v.dot(fwd)
            if depth <= 0.1 or abs(v.dot(right) / depth) > half_w * fit or abs(v.dot(up) / depth) > half_h * 0.9:
                ok = False
                break
        lo, hi = (dist, hi) if not ok else (lo, dist)
    return hi


def smootherstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * t * (t * (t * 6 - 15) + 10)


S1_AZ = (-118.0, -42.0)      # azimut (0 = de frente, la cámara hacia -Y; negativo = lado izquierdo)
S1_EL = (24.0, 17.0)         # elevación (°)
S1_D0 = 165.0                # distancia inicial (m)


def pose_s1(f, n):
    """Aproximación en espiral: el giro avanza parejo y la distancia cae en escala logarítmica con
    salida suave (el dron frena al llegar). El punto de mira pasa de la playa a la casa."""
    u = f / (n - 1)
    ua = u * u * (3 - 2 * u)
    az = math.radians(S1_AZ[0] + (S1_AZ[1] - S1_AZ[0]) * ua)
    el = math.radians(S1_EL[0] + (S1_EL[1] - S1_EL[0]) * ua)
    direc = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    ud = 1 - (1 - u) ** 2.2                          # rápido al comienzo, frena al final
    tgt = Vector((L / 2, -14.0, -2.0)).lerp(CASA_C, smootherstep(min(1.0, u * 1.25)))
    d_end = S1_END_D[0]
    dist = S1_D0 * (d_end / S1_D0) ** ud
    return direc, tgt, dist


S1_END_D = [None]


def s1_setup(w, h, lens):
    """Distancia final de s1: la que deja la casa en el encuadre adaptable en la diagonal final."""
    az, el = math.radians(S1_AZ[1]), math.radians(S1_EL[1])
    direc = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    S1_END_D[0] = fit_distance(direc, CASA_C, lens, w / h)


# ------------------------------------------- ruta continua s2 -> s3 -> s5 (spline por claves)
CUT_TOP, CUT_LOW = 5.45, 1.6   # sobre el techo (casa entera: la cumbrera llega a 5,23) / a media altura
# claves: (cuadro global, azimut°, elevación°, distancia, altura de corte, parar)
#   distancia: número (m) o ("fit", factor): la del encuadre adaptable en esa dirección
#   parar=True: la cámara llega quieta a esa clave (fin de s3, antes del paso a la planta)
RUTA = [
    (0, S1_AZ[1], S1_EL[1], ("fit", 1.0), CUT_TOP, True),     # = último cuadro de s1
    (90, 5.0, 16.0, ("frente", 1.0), CUT_TOP, False),
    (192, 68.0, 15.0, ("frente", 1.0), CUT_TOP, False),       # fin s2: costado derecho, sobre los pilotes
    (262, 80.0, 42.0, ("fit", 1.05), CUT_TOP, False),
    (352, 88.0, 78.0, ("fit", 1.0), CUT_LOW, False),
    (432, 90.0, 89.5, ("fit", 1.0), CUT_LOW, True),           # fin s3: cenital, casa a lo largo de la pantalla
    (500, 118.0, 55.0, ("fit", 1.15), CUT_TOP, False),
    (624, 152.0, 16.0, ("fit", 1.0), CUT_TOP, True),          # fin s5: fachada de acceso y el camino
]
CUT_KEYS = [(0, CUT_TOP), (250, CUT_TOP), (370, CUT_LOW), (432, CUT_LOW), (460, CUT_LOW), (540, CUT_TOP), (624, CUT_TOP)]


def _dir(az, el):
    az, el = math.radians(az), math.radians(el)
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def _hermite_channel(keys, f):
    """Interpolación cúbica de Hermite con tangentes de Catmull-Rom (0 en claves 'parar' y extremos)."""
    ts = [k[0] for k in keys]
    if f <= ts[0]:
        return keys[0][1]
    if f >= ts[-1]:
        return keys[-1][1]
    i = max(j for j in range(len(ts) - 1) if ts[j] <= f)

    def tan(j):
        if j == 0 or j == len(keys) - 1 or keys[j][2]:
            return 0.0
        return (keys[j + 1][1] - keys[j - 1][1]) / (ts[j + 1] - ts[j - 1])

    h = ts[i + 1] - ts[i]
    t = (f - ts[i]) / h
    p0, p1, m0, m1 = keys[i][1], keys[i + 1][1], tan(i) * h, tan(i + 1) * h
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * p1 + (t3 - t2) * m1


_RUTA_D = {}


def ruta_setup(w, h, lens):
    """Resuelve las distancias de la ruta: 'fit' en la dirección de la clave; 'frente' = el mayor
    encuadre del arco frontal (así el dron no se acerca y aleja mientras rodea la casa)."""
    s1_setup(w, h, lens)
    frente = max(fit_distance(_dir(a, 16.0), CASA_C, lens, w / h) for a in range(-45, 75, 5))
    for k in RUTA:
        kind, fac = k[3]
        d = frente if kind == "frente" else fit_distance(_dir(k[1], k[2]), CASA_C, lens, w / h)
        _RUTA_D[k[0]] = d * fac
    _RUTA_D[0] = S1_END_D[0]


def ruta_pose(g):
    """Pose en el cuadro global g de la ruta continua s2..s5 (distancia en escala logarítmica)."""
    az = _hermite_channel([(k[0], k[1], k[5]) for k in RUTA], g)
    el = _hermite_channel([(k[0], k[2], k[5]) for k in RUTA], g)
    ld = _hermite_channel([(k[0], math.log(_RUTA_D[k[0]]), k[5]) for k in RUTA], g)
    return _dir(az, min(el, 89.5)), CASA_C, math.exp(ld)


def cut_z(g):
    return _hermite_channel([(k[0], k[1], True) for k in CUT_KEYS], g)


def section_groups():
    """Grupos de shader de corte: lo que queda sobre el plano se vuelve transparente **sólo para los
    rayos de cámara**; en muros y techo ('relleno') las caras interiores cortadas se ven oscuras.

    Revisión 2 de CLAUDE.md / RECETA.md §3: si la transparencia vale para todos los rayos, el sol
    deja de ver el techo y los muros, la casa pierde su sombra en el suelo y —como los vidrios sí
    siguen proyectando— quedan los marcos de las ventanas volando sobre la arena, cada vez más
    arriba a medida que el corte sube. El corte es un recurso de presentación, no un agujero en la
    casa: para la luz la casa sigue entera, y el interior se ilumina por sus ventanas, como en la
    realidad. Lingue, Huingán, Peumo y Boldo todavía tienen la versión vieja."""
    groups = {}
    for cap in (False, True):
        ng = bpy.data.node_groups.new("Corte" + ("Relleno" if cap else ""), "ShaderNodeTree")
        ng.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
        ng.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
        n, l = ng.nodes, ng.links
        gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
        geo = n.new("ShaderNodeNewGeometry")
        sep = n.new("ShaderNodeSeparateXYZ")
        l.new(geo.outputs["Position"], sep.inputs[0])
        val = n.new("ShaderNodeValue")
        val.name = "AlturaCorte"
        gt = n.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        l.new(sep.outputs["Z"], gt.inputs[0])
        l.new(val.outputs[0], gt.inputs[1])
        # el corte vale sólo para la cámara: para el sol y los rebotes la casa sigue entera
        lp = n.new("ShaderNodeLightPath")
        solocam = n.new("ShaderNodeMath")
        solocam.operation = "MULTIPLY"
        l.new(gt.outputs[0], solocam.inputs[0])
        l.new(lp.outputs["Is Camera Ray"], solocam.inputs[1])
        shader = gi.outputs[0]
        if cap:
            em = n.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (0.03, 0.03, 0.03, 1)
            mc = n.new("ShaderNodeMixShader")
            l.new(geo.outputs["Backfacing"], mc.inputs[0])
            l.new(gi.outputs[0], mc.inputs[1])
            l.new(em.outputs[0], mc.inputs[2])
            shader = mc.outputs[0]
        tr = n.new("ShaderNodeBsdfTransparent")
        mx = n.new("ShaderNodeMixShader")
        l.new(solocam.outputs[0], mx.inputs[0])
        l.new(shader, mx.inputs[1])
        l.new(tr.outputs[0], mx.inputs[2])
        l.new(mx.outputs[0], go.inputs[0])
        groups[cap] = ng
    return groups


# Piezas a las que sí se les puede podar la geometría sobre el corte: mobiliario y terminaciones
# de interior, que no proyectan sombra visible fuera de la casa. El casco, los vidrios, los marcos,
# las puertas, los pilotes y el deck conservan su geometría para la luz (revisión 2).
PODABLES = ("telaClara", "telaMedia", "sabanas", "maderaOsc", "maderaClara", "negro", "ceramica",
            "acero", "planta", "lampara")


def apply_section(frames, g0):
    """Corte animado de la casa: shader en sus materiales (no en el paisaje) y, en el mobiliario de
    interior, se borran además con nodos de geometría las caras enteras sobre el corte, para no
    apilar transparencias donde no hace falta."""
    house = list(bpy.data.collections["Casa"].objects)
    groups = section_groups()
    capped = {"ChapaNegra", "ChapaTecho", "MaderaFachada", "MaderaCielo", "MuroInterior",
              "Cp_MarcoNegro", "Cp_PuertaMadera"}
    mats = {sl.material for o in house for sl in o.material_slots if sl.material}
    for m in mats:
        out = next(nd for nd in m.node_tree.nodes if nd.bl_idname == "ShaderNodeOutputMaterial" and nd.is_active_output)
        if not out.inputs["Surface"].links:
            continue
        lk = out.inputs["Surface"].links[0]
        src = lk.from_socket
        m.node_tree.links.remove(lk)
        g = m.node_tree.nodes.new("ShaderNodeGroup")
        g.node_tree = groups[m.name in capped]
        m.node_tree.links.new(src, g.inputs[0])
        m.node_tree.links.new(g.outputs[0], out.inputs["Surface"])
    ng = bpy.data.node_groups.new("CorteGeo", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(pos.outputs[0], sep.inputs[0])
    cmp_ = N.new("FunctionNodeCompare")
    cmp_.data_type = "FLOAT"
    cmp_.operation = "GREATER_THAN"
    zval = N.new("ShaderNodeValue")
    Lk.new(sep.outputs["Z"], cmp_.inputs["A"])
    Lk.new(zval.outputs[0], cmp_.inputs["B"])
    ev = N.new("GeometryNodeFieldOnDomain")
    ev.domain = "FACE"
    ev.data_type = "BOOLEAN"
    Lk.new(cmp_.outputs[0], ev.inputs[0])
    dl = N.new("GeometryNodeDeleteGeometry")
    dl.domain = "FACE"
    Lk.new(gi.outputs[0], dl.inputs["Geometry"])
    Lk.new(ev.outputs[0], dl.inputs["Selection"])
    Lk.new(dl.outputs[0], go.inputs[0])
    for o in house:
        if o.type == "MESH" and o.name.removeprefix("Cipres_") in PODABLES:
            o.modifiers.new("Corte", "NODES").node_group = ng
    socks = [zval.outputs[0]] + [g.nodes["AlturaCorte"].outputs[0] for g in groups.values()]
    for f in range(frames):
        for sk in socks:
            sk.default_value = cut_z(g0 + f)
            sk.keyframe_insert("default_value", frame=f + 1)
    for o in house:   # con el techo abierto entra el día: luces interiores suaves
        if o.type == "LIGHT":
            o.visible_camera = False
            o.data.energy *= 0.3
    bpy.context.scene.cycles.transparent_max_bounces = 24



POSES = {"s1": pose_s1}
SETUP = {"s1": s1_setup}
for _t in ("s2", "s3", "s5"):
    POSES[_t] = (lambda t: lambda f, n: ruta_pose(INICIO[t] + f))(_t)
    SETUP[_t] = ruta_setup


def build_drone(cam):
    """Anima la cámara cuadro a cuadro según la sección pedida y el oleaje en el tiempo."""
    sc = bpy.context.scene
    tramo = opts["tramo"]
    n = SECCIONES[tramo]
    sc.frame_start, sc.frame_end = 1, n
    sc.frame_step = int(opts.get("step", "1"))   # >1 para previsualizaciones rápidas
    w, h = (int(v) for v in opts["res"].split("x"))
    lens = 30.0
    cam.data.lens = lens
    if tramo in SETUP:
        SETUP[tramo](w, h, lens)
    for f in range(n):
        pose = POSES[tramo](f, n)
        direc, tgt = pose[0], pose[1]
        dist = pose[2] if len(pose) > 2 else fit_distance(direc, tgt, lens, w / h)
        cam.location = tgt + direc * dist
        cam.rotation_euler = (-direc).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f + 1)
        cam.keyframe_insert("rotation_euler", frame=f + 1)
    # oleaje: el tiempo del océano avanza con el video (cada sección sigue donde quedó la anterior)
    md = bpy.data.objects["MarOleaje"].modifiers["Oleaje"]
    t0 = float(opts.get("t_mar", "3.0")) + sum(SECCIONES[k] for k in sorted(SECCIONES) if k < tramo) / FPS
    for f, t in ((1, t0), (n, t0 + (n - 1) / FPS)):
        md.time = t
        md.keyframe_insert("time", frame=f)
    for fc in list(cam.animation_data.action.fcurves if hasattr(cam.animation_data.action, "fcurves") else []):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    act = bpy.data.objects["MarOleaje"].animation_data.action
    for fc in getattr(act, "fcurves", []):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    if tramo in ("s3", "s5"):
        apply_section(n, INICIO[tramo])
    if tramo == "s3":   # dónde cae la casa en la cenital final: para calzar la planta (tools/plano_cipres.py)
        import json
        from bpy_extras.object_utils import world_to_camera_view
        direc, tgt, dist = ruta_pose(INICIO["s3"] + n - 1)
        cam.location = tgt + direc * dist
        cam.rotation_euler = (-direc).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        pts = {}
        for k, (x, y) in {"o": (0.0, 0.0), "x": (L, 0.0), "y": (0.0, D)}.items():
            v = world_to_camera_view(sc, cam, Vector((x, y, 0.3)))
            pts[k] = [v.x * w, (1 - v.y) * h]
        out_dir = os.path.dirname(opts["out"])
        os.makedirs(out_dir, exist_ok=True)
        json.dump({"pts": pts, "res": [w, h]}, open(os.path.join(out_dir, "plano.json"), "w"))
    sc.render.use_overwrite = False      # reanudable: no vuelve a renderizar cuadros guardados
    sc.render.use_placeholder = True
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.35



def revisar_puertas():
    """Lista las hojas de puerta y los paños de vidrio del modelo, para la revisión 1 de CLAUDE.md:
    una hoja fuera del plano de su muro está abierta y hay que cerrarla sobre su bisagra; un paño
    sin marco alrededor se lee como agujero y hay que forrarle el vano."""
    muros_y = [2.08, 2.22, 5.72, 6.38, 7.40, 7.95, 8.14]
    muros_x = [-0.05, 0.20, 2.25, 3.22, 8.85, 9.85, 11.90, 12.15]
    print("hoja de puerta                                  en plano de muro")
    for o in bpy.data.collections["Casa"].objects:
        if o.type != "MESH" or not o.name.endswith(("puerta", "ForroVanos")):
            continue
        for g in islas(o.data):
            vs = {vi for f in g for vi in o.data.polygons[f].vertices}
            co = [o.data.vertices[vi].co for vi in vs]
            lo = [min(c[i] for c in co) for i in range(3)]
            hi = [max(c[i] for c in co) for i in range(3)]
            d = [hi[i] - lo[i] for i in range(3)]
            if d[2] < 1.8 or min(d[0], d[1]) > 0.12:
                continue
            eje = 0 if d[0] < d[1] else 1
            c = (lo[eje] + hi[eje]) / 2
            muros = muros_x if eje == 0 else muros_y
            cerca = min(muros, key=lambda m: abs(m - c))
            est = "sí" if abs(cerca - c) < 0.12 else f"NO (a {abs(cerca - c):.2f} m de {cerca})"
            print(f"  {'xy'[eje]}={c:6.2f}  {d[0]:.2f} x {d[1]:.2f} x {d[2]:.2f}   {est}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = materials()
    coll = load_house(M)
    forrar_vanos_ventanas(M, coll)
    sand = build_landscape(M)
    bq, ph = load_assets(M)
    build_vegetation(sand, bq, ph)
    build_fundaciones(M, bpy.data.collections["Paisaje"])
    place_props(bpy.data.collections["Biblioteca"])
    build_context(M)
    build_nubes()
    build_world()
    setup_render()
    sc = bpy.context.scene
    if opts["vista"] == "puertas":   # diagnóstico de la revisión 1: no renderiza
        revisar_puertas()
        return
    if opts["vista"] == "dron":
        cam = link(bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara")))
        cam.data.clip_end = 5000
        sc.camera = cam
        build_drone(cam)
    else:
        build_camera()
    if opts["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=opts["save"])
    sc.render.filepath = opts["out"]
    if opts["vista"] == "dron" and not opts.get("cuadro"):
        bpy.ops.render.render(animation=True)
    else:
        sc.frame_set(int(opts.get("cuadro") or opts["still"]))
        bpy.ops.render.render(write_still=True)


main()
