"""Escena 3D de Casa Coihue en un trigal + vuelo de dron (Blender 5.x, Cycles).

Uso:
  python casa_coihue_3d.py -- --vista izq --still 1 --out cuadro.png [--res 720x1280] [--samples 32]
  python casa_coihue_3d.py -- --vista dron --tramo s1 --out frames_coihue/s1/f_ --res 720x1280
  (vistas: izq / der = tomas de dron desde el frente vidriado; izq_atras / der_atras = las
  opuestas, desde la fachada de acceso. --trigo gradúa la densidad del trigal, --viento la fuerza
  de la racha, --hdri cambia el cielo. --dof 0 apaga el desenfoque. El recorrido de dron por
  secciones se arma después de que el usuario apruebe estas fotos: RECETA.md §0.)

La casa sale del modelo STL de Neorigen (assets/coihue/casa.blend, generado con
tools/extraer_coihue_stl.py): 19,81 m de ancho por 13,76 de fondo, **la más ancha de las nueve**
y de un solo piso. Terraza corrida hacia -Y bajo el alero, porche de acceso hacia +Y.

Cotas que el STL no dice, medidas al convertirlo (x = 0..19,81 a lo ancho, y = 0 en el borde de
la terraza, z = 0 en el terreno): piso terminado en z = 0,55 (169 m2 de losa), frente vidriado en
y = 3,13, fondo del cuerpo en y = 11,50 y porche de ahí a 13,76. El techo es a dos aguas
**asimétrico y con la cumbrera corriendo en Y** —o sea cae a lo ancho, no a lo largo—: cumbrera
en x = 7,03 a z = 5,07, faldón corto de 16,2° (el que ENGANCHES.md anota como "16°") y faldón
largo de 9,6°. Que la cumbrera corra en Y importa para el extractor: agrupar los faldones por su
plano en Y manda todo el techo a un solo grupo y lo pinta de cielo raso.

El enganche (ENGANCHES.md) es **la horizontal**: con 19,81 m de frente y 5,15 de alto la casa
acompaña la línea del trigal en vez de interrumpirla, y se lee como una franja más del paisaje.
Por eso, siguiendo ENGANCHES.md §"Cómo se usan", el arco frontal va más abierto y más bajo que en
las otras casas: la casa tiene que **cruzar la pantalla a lo ancho**, no quedar centrada y chica.

Paisaje: trigal maduro de secano al atardecer. Lo que pide el usuario es "que se note el trigo",
así que el trigo es la masa principal y no el fondo (RECETA.md §5):
  - espigas modeladas (caña, hojas, espiga con granos y **barbas**), no pasto teñido de amarillo;
  - tres bandas de detalle, porque un trigal de verdad son ~250 cañas/m2 y a 120 m de radio eso
    es inviable: espigas sueltas cerca, matas de 14 cañas a media distancia y el campo rayado por
    el material más allá;
  - **viento**: un trigal quieto se ve muerto. Las rachas cruzan el campo con un ruido 4D que se
    desplaza, y cada caña se inclina sobre su base (no se deforma: a esta cantidad de instancias
    deformar por vértice no se paga, y la inclinación rígida ya lee como viento);
  - sol bajo (9,1°) y el trigo **a contraluz**, que es lo que hace brillar las barbas.
"""
import math
import os
import random
import sys

import bpy  # noqa: E402  (bpy debe importarse antes que bmesh)
import bmesh
from mathutils import Vector, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"vista": "izq", "out": "//cuadro.png", "res": "720x1280", "samples": "32", "still": "1",
        "wb": "6500", "save": None, "dof": "1", "tramo": "s1",
        "trigo": "1.0", "viento": "1.0", "hdri": "lonely_road_afternoon",
        # --sin_casa 1 arma el paisaje sin cargar el STL: sirve para iterar el trigal, que es lo
        # que más se ajusta, sin pagar 1,77 M de triángulos en cada prueba.
        "sin_casa": "0", "auditar": None}
for i in range(0, len(argv), 2):
    opts[argv[i].lstrip("-")] = argv[i + 1]

random.seed(11)
ROOT = os.path.dirname(os.path.abspath(__file__))
CASA = os.path.join(ROOT, "assets", "coihue", "casa.blend")
CAMPO = os.path.join(ROOT, "assets", "campo", "pastos_botaniq.blend")
HDRI = os.path.join(ROOT, "assets", "hdri", "campo", opts["hdri"] + "_2k.exr")  # CC0 Poly Haven
# Medidos con tools/medir_sol_hdri.py sobre los cinco candidatos de campo que baja
# tools/get_assets_hdri.sh campo:
#   lonely_road_afternoon  U=0.6001  elev  9.1   camino rural, granja, sol fuerte  <- elegido
#   rolling_hills          U=0.6001  elev  9.1   pasto seco de loma
#   mealie_road            U=0.1544  elev  7.0   maizal, el sol más fuerte de los cinco
#   spaichingen_hill       U=0.6001  elev 12.9   campo con árbol, algo más alto
#   bloem_field_sunrise    U=0.6003  elev  1.1   el sol en el horizonte: deja la casa en silueta
# Se eligió lonely_road_afternoon: a 9,1° el sol pasa **por entre** las espigas en vez de caer
# sobre ellas, que es lo que enciende las barbas, y su carácter (camino de tierra, campo de
# cultivo) es el del emplazamiento. A 1,1° la casa queda en silueta y no se lee la arquitectura.
SOLES = {"lonely_road_afternoon": (0.6001, 9.1), "rolling_hills": (0.6001, 9.1),
         "mealie_road": (0.1544, 7.0), "spaichingen_hill": (0.6001, 12.9),
         "bloem_field_sunrise": (0.6003, 1.1)}
HDRI_SUN_U, SUN_ELEV = SOLES.get(opts["hdri"], (0.6001, 9.1))
SKY_GAIN = 0.06              # brillo del cielo físico (horizonte) para empatar con el HDRI
AMBIENTE = 1.00              # cuánto del cielo ilumina (lo que ve la cámara no cambia)
# El azimut se mide desde +Y hacia +X. El frente vidriado mira a -Y. Acá, al revés que en Peumo,
# el sol va **detrás del trigo que mira la cámara**: las tomas principales se plantan frente al
# ventanal (-Y) y el sol a 35° las deja con el trigal a contraluz entre la cámara y la casa, que
# es el efecto que pide el enganche. La casa igual recibe luz de refilón en su cara larga.
SUN_AZ = 35.0
WB_TEMP = float(opts["wb"])
# ---- cotas de la casa (las escribe tools/extraer_coihue_stl.py al convertir el STL)
L, D = 19.81, 13.76          # ancho y fondo del casco (terraza + caja + porche)
HC = Vector((L / 2, D / 2))  # centro de la casa en planta
GROUND = 0.0                 # terreno bajo la casa
PISO = 0.34                  # piso terminado sobre el terreno
ALTO = 5.15                  # alto total de la casa
Y_VID = 3.13                 # frente vidriado (termina la terraza)
Y_FONDO = 11.50              # fondo del cuerpo; de ahí al 13,76 es porche
# El trigal es el tema, así que la era alrededor de la casa es chica: lo justo para que el dron
# no entre rozando espigas y para que se lea que la casa está *dentro* del campo, no al lado.
ERA = 9.0                    # radio de la era (suelo pisado) alrededor de la casa
TRIGAL = 170.0               # radio del trigal sembrado
DENS = float(opts["trigo"])  # multiplicador de densidad del trigal
VIENTO_F = float(opts["viento"])
VIENTO = Vector((0.80, 0.60, 0.0)).normalized()   # de dónde corre la racha, en planta
VIDEO_N = 1008               # cuadros del video completo (las cinco partes, s4 incluida)
VIDEO_G0 = {"s1": 0, "s2": 240, "s3": 432, "s5": 816}   # dónde empieza cada parte
FPS = 24

# ---------------------------------------------------------------- utilidades
def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_obj(name, verts, faces, mat=None, coll=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        for pol in me.polygons:
            pol.use_smooth = True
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


# ------------------------------------------------------- materiales del trigal y del campo
def trigo_mat(name="Trigo", seco=0.0):
    """Caña y espiga de trigo maduro. Dos cosas lo hacen leer como trigo y no como pasto amarillo:

    - **translucidez**: la paja seca es finísima y a contraluz se enciende. Sin eso, con el sol
      detrás, el trigal sale como una masa negra. Es el equivalente al subsurface de la nieve.
    - **variación por instancia**: el color sale de Object Info > Random, así que cada caña tiene
      su tono. Un trigal de un solo amarillo se ve de alfombra.
    """
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    oi = n.new("ShaderNodeObjectInfo")
    # rampa de color: verde todavía en la base, dorado, y algunas cañas ya pasadas a pajizo
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.30, 0.205, 0.045, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.58, 0.395, 0.095, 1)
    e = ramp.color_ramp.elements.new(0.45)
    e.color = (0.46, 0.305, 0.070, 1)
    e2 = ramp.color_ramp.elements.new(0.80)
    e2.color = (0.54, 0.375, 0.105, 1)
    l.new(oi.outputs["Random"], ramp.inputs["Fac"])
    # la base de la caña queda más verde que la espiga: gradiente por altura del propio objeto
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    alt = n.new("ShaderNodeMapRange")
    alt.inputs[1].default_value, alt.inputs[2].default_value = 0.0, 0.85
    alt.clamp = True
    l.new(sep.outputs["Z"], alt.inputs[0])
    verde = n.new("ShaderNodeMix")
    verde.data_type = "RGBA"
    verde.inputs[6].default_value = (0.22, 0.21, 0.055, 1)      # pie de la caña, aún con clorofila
    l.new(alt.outputs[0], verde.inputs[0])
    l.new(ramp.outputs["Color"], verde.inputs[7])
    mezcla = verde.outputs[2]
    if seco:
        sq = n.new("ShaderNodeMix")
        sq.data_type = "RGBA"
        sq.inputs[0].default_value = seco
        sq.inputs[7].default_value = (0.63, 0.47, 0.17, 1)
        l.new(mezcla, sq.inputs[6])
        mezcla = sq.outputs[2]
    l.new(mezcla, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    # Translucidez: es lo que enciende el trigal a contraluz. La hoja de trigo es casi un papel.
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.80, 0.50, 0.13, 1)   # la paja a contraluz tira a miel
    mix = n.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.30
    out = next(nd for nd in n if nd.bl_idname == "ShaderNodeOutputMaterial")
    l.new(b.outputs[0], mix.inputs[1])
    l.new(tr.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs["Surface"])
    return m


def rastrojo_mat(name="Rastrojo"):
    """Suelo del trigal: tierra entre las cañas, con la paja caída. Casi no se ve (el trigo la
    tapa), pero es lo que se lee en los claros y en las huellas, así que va rayada en el sentido
    de la siembra, no como una mancha pareja."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    # surcos: ruido muy estirado en X, que es el sentido en que se sembró
    esc = n.new("ShaderNodeMapping")
    esc.inputs["Scale"].default_value = (0.05, 1.6, 1.0)
    l.new(tc.outputs["Object"], esc.inputs["Vector"])
    surco = n.new("ShaderNodeTexNoise")
    surco.inputs["Scale"].default_value = 3.2
    surco.inputs["Detail"].default_value = 4.0
    l.new(esc.outputs["Vector"], surco.inputs["Vector"])
    manchas = n.new("ShaderNodeTexNoise")
    manchas.inputs["Scale"].default_value = 0.09
    manchas.inputs["Detail"].default_value = 6.0
    l.new(tc.outputs["Object"], manchas.inputs["Vector"])
    mezcla = n.new("ShaderNodeMix")
    mezcla.data_type = "RGBA"
    mezcla.inputs[0].default_value = 0.45
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.085, 0.062, 0.038, 1)   # tierra en sombra
    ramp.color_ramp.elements[1].color = (0.30, 0.235, 0.125, 1)    # paja caída
    l.new(surco.outputs["Fac"], mezcla.inputs[6])
    l.new(manchas.outputs["Fac"], mezcla.inputs[7])
    l.new(mezcla.outputs[2], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    l.new(surco.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def campo_lejos_mat(name="CampoLejos"):
    """El trigal más allá de donde llegan las instancias. Es el truco que hace posible la escena:
    de 60 m para afuera no hay espigas, hay un material que imita el trigal visto de lejos —rayas
    de siembra, manchones de madurez y un brillo suave a contraluz—. Con la bruma encima, el
    empalme con las instancias no se ve."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    esc = n.new("ShaderNodeMapping")
    esc.inputs["Scale"].default_value = (0.09, 2.4, 1.0)
    l.new(tc.outputs["Object"], esc.inputs["Vector"])
    raya = n.new("ShaderNodeTexNoise")
    raya.inputs["Scale"].default_value = 2.6
    raya.inputs["Detail"].default_value = 8.0
    raya.inputs["Roughness"].default_value = 0.62
    l.new(esc.outputs["Vector"], raya.inputs["Vector"])
    paños = n.new("ShaderNodeTexNoise")        # paños de distinto grado de madurez
    paños.inputs["Scale"].default_value = 0.035
    paños.inputs["Detail"].default_value = 4.0
    l.new(tc.outputs["Object"], paños.inputs["Vector"])
    mez = n.new("ShaderNodeMix")
    mez.data_type = "RGBA"
    mez.inputs[0].default_value = 0.55
    l.new(raya.outputs["Fac"], mez.inputs[6])
    l.new(paños.outputs["Fac"], mez.inputs[7])
    ramp = n.new("ShaderNodeValToRGB")
    # Medido sobre un cuadro de prueba, con los valores de antes el campo lejano daba
    # (176, 167, 146) contra (142, 109, 53) del trigo de cerca: más claro y más gris que el
    # trigal que tenía que continuar, así que el campo se partía en dos a los 62 m. Bajado y
    # saturado para que empalme.
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.085, 0.052, 0.011, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.245, 0.158, 0.034, 1)
    l.new(mez.outputs[2], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    # El trigal de lejos no es mate: devuelve un brillo ancho hacia el sol, que es lo que lo
    # distingue de un potrero. Se imita con sheen, que es barato y no agrega varianza. Pero el
    # sheen crece con el ángulo rasante, y este plano se ve **siempre** rasante (es el suelo
    # hasta el horizonte): con 0,55 dejaba una banda blanca quemada sobre el trigal. 0,18 da el
    # brillo sin la banda.
    b.inputs["Sheen Weight"].default_value = 0.10
    b.inputs["Sheen Roughness"].default_value = 0.55
    b.inputs["Sheen Tint"].default_value = (1.0, 0.80, 0.46, 1)
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    l.new(raya.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def tierra_mat(name="Tierra"):
    """Era y camino: tierra pisada, el único suelo desnudo de la escena."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.1
    nz.inputs["Detail"].default_value = 8.0
    l.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.105, 0.080, 0.055, 1)
    ramp.color_ramp.elements[1].color = (0.235, 0.185, 0.130, 1)
    l.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    l.new(nz.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# ------------------------------------------------------------------ el trigo
def caña_trigo(verts, faces, x, y, h, lean, la, esc=1.0, barbas=5):
    """Una caña de trigo con su espiga, agregada a las listas que recibe.

    Todo es de tiras planas de dos caras: a esta cantidad de instancias cualquier volumen se
    paga carísimo y a contraluz no se nota, porque lo que se ve es el borde encendido.
    Sale en ~34 triángulos: caña 8, espiga 20, barbas 6.
    """
    dx, dy = math.cos(la), math.sin(la)          # hacia dónde se inclina
    px, py = -dy, dx                             # perpendicular, para darle ancho
    w = 0.0032 * esc
    hc = h * 0.78                                # la caña hasta el cuello; arriba va la espiga
    i = len(verts)
    # ---- caña: tres tramos, cada vez más inclinada (la espiga pesa y la dobla)
    niv = [(0.0, 0.0, 1.0), (0.45, 0.10, 0.85), (0.80, 0.42, 0.65), (1.0, 1.0, 0.5)]
    for k, (t, c, aw) in enumerate(niv):
        z = hc * t
        ox, oy = dx * lean * c, dy * lean * c
        verts += [(x + ox - px * w * aw, y + oy - py * w * aw, z),
                  (x + ox + px * w * aw, y + oy + py * w * aw, z)]
    for k in range(3):
        a = i + k * 2
        faces.append((a, a + 1, a + 3, a + 2))
    # ---- espiga: granos pareados a lo largo del eje, alternando lado
    bx, by = x + dx * lean, y + dy * lean
    bz = hc
    le = h * 0.22                                 # largo de la espiga
    ex, ey = dx * lean * 0.55, dy * lean * 0.55   # sigue curvándose
    ng = 10
    for k in range(ng):
        t0, t1 = k / ng, (k + 1) / ng
        z0, z1 = bz + le * t0, bz + le * t1
        cx0, cy0 = bx + ex * t0 * t0, by + ey * t0 * t0
        cx1, cy1 = bx + ex * t1 * t1, by + ey * t1 * t1
        gw = 0.011 * esc * (1.0 - 0.45 * t0)      # la espiga se afina hacia la punta
        s = 1 if k % 2 == 0 else -1
        j = len(verts)
        verts += [(cx0 - px * gw * 0.35, cy0 - py * gw * 0.35, z0),
                  (cx0 + px * gw, cy0 + py * gw, z0 + le * 0.02),
                  (cx1 + px * gw * s * 0.6, cy1 + py * gw * s * 0.6, z1),
                  (cx1 - px * gw * 0.5, cy1 - py * gw * 0.5, z1)]
        faces.append((j, j + 1, j + 2, j + 3))
    # ---- barbas: son lo que hace que el trigo se lea como trigo a contraluz
    tx, ty, tz = bx + ex, by + ey, bz + le
    for k in range(barbas):
        a0 = k / max(1, barbas - 1) - 0.5
        lb = h * 0.16 * random.uniform(0.7, 1.15)
        j = len(verts)
        verts += [(tx - px * 0.002, ty - py * 0.002, tz - le * 0.12),
                  (tx + px * 0.002, ty + py * 0.002, tz - le * 0.12),
                  (tx + dx * lb * 0.35 + px * a0 * lb * 0.5,
                   ty + dy * lb * 0.35 + py * a0 * lb * 0.5, tz + lb)]
        faces.append((j, j + 1, j + 2))
    # ---- una hoja: angosta y arqueada, no una lámina. Con una hoja larga y plana (medio metro
    # de ancho tendido) el trigal de cerca se llena de hojuelas y deja de leer como trigo; la
    # hoja de trigo real es una cinta de un par de centímetros que sale del nudo y se arquea.
    if esc > 0.85:
        hl = h * 0.30
        ha = la + random.uniform(-1.5, 1.5)
        hdx, hdy = math.cos(ha), math.sin(ha)
        hw = 0.009 * esc
        z0 = h * 0.14
        j = len(verts)
        verts += [(x - px * hw * 0.5, y - py * hw * 0.5, z0),
                  (x + px * hw * 0.5, y + py * hw * 0.5, z0),
                  (x + hdx * hl * 0.45 + px * hw, y + hdy * hl * 0.45 + py * hw, z0 + hl * 0.62),
                  (x + hdx * hl * 0.45 - px * hw, y + hdy * hl * 0.45 - py * hw, z0 + hl * 0.62)]
        faces.append((j, j + 1, j + 2, j + 3))
        j2 = len(verts)                       # la punta, que cae
        verts += [(x + hdx * hl * 0.45 + px * hw * 0.6, y + hdy * hl * 0.45 + py * hw * 0.6,
                   z0 + hl * 0.62),
                  (x + hdx * hl * 0.45 - px * hw * 0.6, y + hdy * hl * 0.45 - py * hw * 0.6,
                   z0 + hl * 0.62),
                  (x + hdx * hl, y + hdy * hl, z0 + hl * 0.40)]
        faces.append((j2, j2 + 1, j2 + 2))


def espiga_suelta(name, mat, h=(0.80, 1.12), esc=1.0):
    """Una sola caña, para el trigal de primer plano."""
    verts, faces = [], []
    hh = random.uniform(*h)
    caña_trigo(verts, faces, 0.0, 0.0, hh, random.uniform(0.04, 0.16) * hh,
               random.uniform(0, 2 * math.pi), esc)
    o = mesh_obj(name, verts, faces, mat)
    o.hide_render = o.hide_viewport = True
    return o


def mata_trigo(name, mat, n=14, r=0.17, h=(0.78, 1.12)):
    """Un puñado de cañas juntas, como una instancia sola. Es lo que hace rendible la banda
    media: una mata de 14 cañas cuesta un punto de esparcido en vez de catorce."""
    verts, faces = [], []
    for _ in range(n):
        a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, r)
        hh = random.uniform(*h)
        caña_trigo(verts, faces, rr * math.cos(a), rr * math.sin(a), hh,
                   random.uniform(0.04, 0.18) * hh, random.uniform(0, 2 * math.pi),
                   random.uniform(0.85, 1.1))
    o = mesh_obj(name, verts, faces, mat)
    o.hide_render = o.hide_viewport = True
    return o


def viento_nodes(N, Lk, pos_sock, fuerza, escala, vel, semilla):
    """Devuelve un socket con el ángulo de inclinación de la racha en ese punto.

    La racha es un ruido 4D que además **se desplaza** en el sentido del viento: la cuarta
    dimensión avanza con el tiempo (las espigas vibran en el sitio) y la posición de muestreo se
    corre (la racha cruza el campo). Las dos cosas juntas son lo que se ve en un trigal: ondas
    que viajan, no un temblor parejo.
    """
    # desplazamiento = VIENTO * velocidad * tiempo, con el tiempo tomado de la escena
    t = N.new("GeometryNodeInputSceneTime")
    seg = N.new("ShaderNodeMath")
    seg.operation = "DIVIDE"
    seg.inputs[1].default_value = float(FPS)
    Lk.new(t.outputs["Frame"], seg.inputs[0])
    corr = N.new("ShaderNodeVectorMath")
    corr.operation = "SCALE"
    corr.inputs[0].default_value = (-VIENTO.x * vel, -VIENTO.y * vel, 0.0)
    Lk.new(seg.outputs[0], corr.inputs["Scale"])
    desp = N.new("ShaderNodeVectorMath")
    desp.operation = "ADD"
    Lk.new(pos_sock, desp.inputs[0])
    Lk.new(corr.outputs["Vector"], desp.inputs[1])
    nz = N.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = escala
    nz.inputs["Detail"].default_value = 3.0
    nz.inputs["Roughness"].default_value = 0.55
    Lk.new(desp.outputs["Vector"], nz.inputs["Vector"])
    w4 = N.new("ShaderNodeMath")          # vibración en el sitio, más rápida que la racha
    w4.operation = "MULTIPLY"
    w4.inputs[1].default_value = 0.55
    Lk.new(seg.outputs[0], w4.inputs[0])
    sem = N.new("ShaderNodeMath")
    sem.operation = "ADD"
    sem.inputs[1].default_value = float(semilla)
    Lk.new(w4.outputs[0], sem.inputs[0])
    Lk.new(sem.outputs[0], nz.inputs["W"])
    # el ruido va 0..1; se centra en 0 y se escala al ángulo máximo
    ang = N.new("ShaderNodeMapRange")
    ang.inputs[1].default_value, ang.inputs[2].default_value = 0.25, 0.75
    ang.inputs[3].default_value = -0.10 * fuerza
    ang.inputs[4].default_value = 0.30 * fuerza      # asimétrico: el viento sopla hacia un lado
    Lk.new(nz.outputs["Fac"], ang.inputs[0])
    return ang.outputs[0]


# ---------------------------------------------------------------- terreno
def camino_d(x, y):
    """Distancia al camino de tierra, que entra por el fondo (+Y) hasta el porche y sigue de
    largo hacia el poniente: es por donde se llega, y de paso le da una línea al campo."""
    if y > D:
        return abs(x - (HC.x + 1.5)) - 1.6
    return 99.0


def huella_d(x, y):
    """Huella de tractor que cruza el trigal: dos rodadas que se pierden en el campo. Es lo que
    da escala al trigal y lo que cuenta que es un cultivo y no un pastizal."""
    # recta que pasa al poniente de la casa, en diagonal
    t = (x - (HC.x - 26.0)) * 0.78 + (y - (HC.y - 6.0)) * 0.62
    px = (HC.x - 26.0) + 0.78 * t
    py = (HC.y - 6.0) + 0.62 * t
    d = math.hypot(x - px, y - py)
    serp = 1.4 * noise.noise(Vector((t / 26.0, 0.0, 3.0)))
    return abs(d + serp) - 1.5


def era_d(x, y):
    """Era alrededor de la casa: suelo pisado, sin trigo. Sigue la forma larga de la casa."""
    dx = (x - HC.x) / 1.35          # estirada a lo ancho, como la casa
    dy = (y - HC.y) / 1.0
    return math.hypot(dx, dy)


def terrain_h(x, y):
    """Lomaje suave de secano. El campo no es plano: tiene que haber una loma detrás que recorte
    el trigal contra el cielo, porque es ahí —en el borde de arriba— donde el sol bajo enciende
    las espigas y se lee la masa del trigal."""
    h = 0.0
    h += 1.7 * noise.noise(Vector((x / 115.0, y / 115.0, 0.0)))
    h += 0.75 * noise.noise(Vector((x / 46.0, y / 46.0, 7.0)))
    h += 0.22 * noise.noise(Vector((x / 15.0, y / 15.0, 3.0)))
    # loma al fondo (+Y), detrás de la casa: sube para cerrar el horizonte a media altura
    r = math.hypot((x - HC.x) / 1.5, y - HC.y)
    h += 7.0 * max(0.0, min(1.0, (y - HC.y - 50.0) / 110.0)) ** 1.6
    # la casa se posa en una terraza plana: el terreno se aplana bajo ella y alrededor
    k = max(0.0, min(1.0, (era_d(x, y) - ERA) / 11.0))
    h0 = 0.0
    return h0 * (1 - k) + h * k


def grid(name, x0, x1, y0, y1, step, mat, coll=None, skip=None):
    """Malla de terreno con las alturas del lomaje.

    `skip(x, y)` recibe el centro de cada cuadro y devuelve True para no crearlo: así la malla
    gruesa del fondo se hace con un hueco donde va la fina, en vez de quedar una debajo de la
    otra. Es necesario: las dos muestrean el mismo `terrain_h`, pero con paso de 10 m la gruesa
    corta las curvas por la cuerda y **asoma por encima** de la fina en cuanto el terreno se
    comba, tapando el trigal. Hundirla no alcanza —habría que hundirla más que el error de la
    cuerda, y entonces se ve el escalón en el borde—; lo que corresponde es no dibujarla ahí.
    """
    nx = int((x1 - x0) / step) + 1
    ny = int((y1 - y0) / step) + 1
    verts, faces = [], []
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + i * step, y0 + j * step
            verts.append((x, y, terrain_h(x, y)))
    for j in range(ny - 1):
        for i in range(nx - 1):
            if skip and skip(x0 + (i + 0.5) * step, y0 + (j + 0.5) * step):
                continue
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    o = mesh_obj(name, verts, faces, mat, coll, smooth=True)
    if skip:                      # los vértices del hueco quedan sueltos: fuera
        bm = bmesh.new()
        bm.from_mesh(o.data)
        sueltos = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=sueltos, context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
    return o


def atributos_campo(g):
    """Atributos por vértice que gobiernan el trigal (RECETA.md §3: la vegetación respeta el
    lugar porque la densidad sale de un atributo, no de un esparcido parejo).

      trigo   -> dónde hay trigo: 0 en la era, en el camino y en la huella del tractor
    """
    tr = []
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y
        w = 1.0
        w *= max(0.0, min(1.0, (era_d(x, y) - ERA) / 3.5))          # era pisada
        w *= max(0.0, min(1.0, (camino_d(x, y)) / 1.8))             # camino de acceso
        w *= max(0.0, min(1.0, (huella_d(x, y)) / 0.9))             # rodadas del tractor
        # manchones: el trigal no es parejo, hay zonas más ralas (ruido grande y chico)
        w *= 0.55 + 0.45 * max(0.0, min(1.0, 0.5 + 1.4 * noise.noise(Vector((x / 34.0, y / 34.0, 11.0)))))
        w *= 0.75 + 0.25 * max(0.0, min(1.0, 0.5 + 1.2 * noise.noise(Vector((x / 7.0, y / 7.0, 19.0)))))
        r = math.hypot(x - HC.x, y - HC.y)
        w *= max(0.0, min(1.0, (TRIGAL - r) / 12.0))                # se acaba el campo sembrado
        tr.append(max(0.0, min(1.0, w)))
    a = g.data.attributes.new("trigo", "FLOAT", "POINT")
    a.data.foreach_set("value", tr)


FINA = 100.0        # media anchura de la malla fina (la que lleva el trigo instanciado)


def build_landscape(M):
    """Dos mallas: la cercana, fina (1 m), donde van las espigas de verdad; y la lejana, gruesa
    (10 m), que lleva el material de trigal visto de lejos y el lomaje que cierra el horizonte.

    La gruesa se hace **con un hueco** justo del tamaño de la fina, y los dos bordes caen en la
    misma línea (FINA es múltiplo del paso de 10 m), así que las alturas calzan: las dos
    muestrean `terrain_h` en los mismos puntos del borde. Queda hundida 15 cm para que, si el
    borde no cierra perfecto, gane la fina y no se vea una costura levantada.
    """
    cerca = grid("TerrenoCerca", HC.x - FINA, HC.x + FINA, HC.y - FINA, HC.y + FINA,
                 1.0, M["rastrojo"])
    atributos_campo(cerca)
    lejos = grid("TerrenoLejos", HC.x - 600, HC.x + 600, HC.y - 600, HC.y + 600, 10.0,
                 M["campolejos"],
                 skip=lambda x, y: abs(x - HC.x) < FINA and abs(y - HC.y) < FINA)
    lejos.location.z = -0.15
    return cerca, lejos


def build_trigal(M, cerca):
    """El trigal, en tres bandas de detalle sobre la misma malla.

    Un trigal de verdad son ~250 cañas/m2. A 62 m de radio eso serían 3.000 millones de cañas:
    no hay máquina. Lo que se hace es graduar el detalle con la distancia a la casa, que es
    donde está la cámara casi todo el recorrido:

      0-16 m   espigas sueltas, 190/m2      -> se ven caña por caña
      11-42 m  matas de 14 cañas, 11/m2      -> 154 cañas/m2: empalma con la banda de cerca
      36-72 m  matas de 34 cañas, 5/m2       -> 170 cañas/m2, ya sólo silueta
      72 m +   el material campo_lejos_mat   -> sin geometría

    Las densidades están puestas para que las tres bandas den **la misma cantidad de cañas por
    metro cuadrado** (~150-190). El primer intento les puso 190, 154 y 57: el trigal se raleaba
    con la distancia y a media altura del cuadro se veía dónde terminaba.

    Y la geometría se corta a los 72 m a propósito. A 100 m, con lente de 30 mm sobre 720 px de
    ancho, una caña mide 0,09 m por píxel: ya es subpíxel, así que instanciarla no agrega nada
    y sí agrega ruido. Lo que tiene que estar bien de ahí para afuera es el **color** del
    material, no la geometría.

    Las bandas se solapan a propósito: si el corte fuera neto se vería el anillo.
    """
    tc = bpy.data.collections.new("Trigo")
    bpy.context.scene.collection.children.link(tc)

    def guardar(objs):
        for o in objs:
            for c in o.users_collection:
                c.objects.unlink(o)
            tc.objects.link(o)
            o.hide_render = o.hide_viewport = False
        return objs

    sueltas = guardar([espiga_suelta("Espiga%d" % k, M["trigo"] if k % 4 else M["trigoSeco"])
                       for k in range(6)])
    matas = guardar([mata_trigo("MataTrigo%d" % k, M["trigo"] if k % 5 else M["trigoSeco"],
                                n=14, r=0.17) for k in range(5)])
    matonas = guardar([mata_trigo("MatonaTrigo%d" % k, M["trigo"], n=34, r=0.42)
                       for k in range(3)])
    tc.hide_render = tc.hide_viewport = True
    cols = {}
    for nom, objs in (("Espigas", sueltas), ("Matas", matas), ("Matonas", matonas)):
        c = bpy.data.collections.new(nom)
        tc.children.link(c)
        for o in objs:
            tc.objects.unlink(o)
            c.objects.link(o)
        c.hide_render = c.hide_viewport = True
        cols[nom] = c

    ng = bpy.data.node_groups.new("Trigal", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    join = N.new("GeometryNodeJoinGeometry")
    Lk.new(gi.outputs[0], join.inputs[0])

    def banda(coll, dens, dmin, r0, r1, borde, seed, esc=(0.85, 1.2), fuerza=1.0, vescala=0.055,
              vel=5.5):
        """Una banda: densidad = atributo 'trigo' x ventana radial, e inclinación por el viento.

        Ojo con el reparto POISSON, que tiene dos entradas y hacen cosas distintas: `Density Max`
        es la densidad tope (en puntos/m2) y `Density Factor` es un campo **de 0 a 1** que la
        modula. Mandarle a los dos la densidad ya multiplicada no reparte nada: el factor se
        satura en 1 y se pierden las exclusiones de la era y de los caminos. Y `Distance Min`
        **no puede quedar en 0**: con 0 el descarte de Poisson no deja ningún punto.
        """
        d = N.new("GeometryNodeDistributePointsOnFaces")
        d.distribute_method = "POISSON"
        d.inputs["Distance Min"].default_value = dmin
        d.inputs["Density Max"].default_value = dens * DENS
        d.inputs["Seed"].default_value = seed
        na = N.new("GeometryNodeInputNamedAttribute")
        na.data_type = "FLOAT"
        na.inputs["Name"].default_value = "trigo"
        # ventana radial: entra en r0 y sale en r1, con 'borde' metros de transición
        pos = N.new("GeometryNodeInputPosition")
        sepc = N.new("ShaderNodeSeparateXYZ")
        Lk.new(pos.outputs[0], sepc.inputs[0])
        cx = N.new("ShaderNodeMath")
        cx.operation = "SUBTRACT"
        cx.inputs[1].default_value = HC.x
        Lk.new(sepc.outputs["X"], cx.inputs[0])
        cy = N.new("ShaderNodeMath")
        cy.operation = "SUBTRACT"
        cy.inputs[1].default_value = HC.y
        Lk.new(sepc.outputs["Y"], cy.inputs[0])
        vv = N.new("ShaderNodeCombineXYZ")
        Lk.new(cx.outputs[0], vv.inputs[0])
        Lk.new(cy.outputs[0], vv.inputs[1])
        rad = N.new("ShaderNodeVectorMath")
        rad.operation = "LENGTH"
        Lk.new(vv.outputs[0], rad.inputs[0])
        sube = N.new("ShaderNodeMapRange")
        sube.inputs[1].default_value, sube.inputs[2].default_value = r0, r0 + borde
        sube.inputs[3].default_value, sube.inputs[4].default_value = 1.0, 1.0
        if r0 > 0.01:
            sube.inputs[3].default_value = 0.0
        sube.clamp = True
        Lk.new(rad.outputs["Value"], sube.inputs[0])
        baja = N.new("ShaderNodeMapRange")
        baja.inputs[1].default_value, baja.inputs[2].default_value = r1 - borde, r1
        baja.inputs[3].default_value, baja.inputs[4].default_value = 1.0, 0.0
        baja.clamp = True
        Lk.new(rad.outputs["Value"], baja.inputs[0])
        m1 = N.new("ShaderNodeMath")
        m1.operation = "MULTIPLY"
        Lk.new(sube.outputs[0], m1.inputs[0])
        Lk.new(baja.outputs[0], m1.inputs[1])
        m2 = N.new("ShaderNodeMath")
        m2.operation = "MULTIPLY"
        Lk.new(na.outputs["Attribute"], m2.inputs[0])
        Lk.new(m1.outputs[0], m2.inputs[1])
        Lk.new(gi.outputs[0], d.inputs["Mesh"])
        Lk.new(m2.outputs[0], d.inputs["Density Factor"])   # 0..1, no la densidad en puntos/m2
        inst = N.new("GeometryNodeInstanceOnPoints")
        ci = N.new("GeometryNodeCollectionInfo")
        ci.inputs["Collection"].default_value = coll
        ci.inputs["Separate Children"].default_value = True
        ci.inputs["Reset Children"].default_value = True
        inst.inputs["Pick Instance"].default_value = True
        rrot = N.new("FunctionNodeRandomValue")
        rrot.data_type = "FLOAT_VECTOR"
        rrot.inputs["Min"].default_value = (0.0, 0.0, 0.0)
        rrot.inputs["Max"].default_value = (0.0, 0.0, 6.283)
        rsc = N.new("FunctionNodeRandomValue")
        rsc.data_type = "FLOAT"
        for sk in rsc.inputs:
            if sk.type == "VALUE" and sk.name in ("Min", "Max"):
                sk.default_value = esc[0] if sk.name == "Min" else esc[1]
        Lk.new(d.outputs["Points"], inst.inputs["Points"])
        Lk.new(ci.outputs[0], inst.inputs["Instance"])
        Lk.new(rrot.outputs[0], inst.inputs["Rotation"])
        Lk.new(next(o for o in rsc.outputs if o.type == "VALUE"), inst.inputs["Scale"])
        # ---- viento: se inclina la instancia entera sobre su base
        ang = viento_nodes(N, Lk, pos.outputs[0], fuerza * VIENTO_F, vescala, vel, seed * 3.7)
        # Eje de giro perpendicular al viento, para que la caña se tumbe en el sentido correcto.
        #
        # Ojo con el pivote: con `Local Space` apagado —que es lo que hay que usar para que el
        # eje sea un eje **del mundo** y todas las cañas se tumben para el mismo lado— el punto
        # de pivote también se lee en coordenadas del mundo. Dejarlo en (0,0,0) hace girar cada
        # espiga alrededor del origen de la escena en vez de sobre su propia base: las de cerca
        # casi no se movían y las de lejos salían disparadas o se hundían bajo el suelo, y el
        # trigal desaparecía a partir de unos veinte metros. El pivote tiene que ser la posición
        # de la propia caña.
        rot = N.new("GeometryNodeRotateInstances")
        eje = N.new("ShaderNodeCombineXYZ")
        eje.inputs[0].default_value = -VIENTO.y
        eje.inputs[1].default_value = VIENTO.x
        eje.inputs[2].default_value = 0.0
        ax = N.new("FunctionNodeAxisAngleToRotation")
        Lk.new(eje.outputs[0], ax.inputs["Axis"])
        Lk.new(ang, ax.inputs["Angle"])
        Lk.new(inst.outputs[0], rot.inputs["Instances"])
        Lk.new(ax.outputs[0], rot.inputs["Rotation"])
        Lk.new(pos.outputs[0], rot.inputs["Pivot Point"])   # la base de cada caña, en el mundo
        rot.inputs["Local Space"].default_value = False
        Lk.new(rot.outputs[0], join.inputs[0])

    # cerca: caña por caña. Es lo único que la cámara ve de cerca, así que acá va la densidad.
    # 190 cañas/m2 con 6 cm de separación mínima es un trigal de verdad (los de secano andan
    # entre 150 y 300); más apretado no se nota y cuesta el doble.
    banda(cols["Espigas"], 190.0, 0.060, 0.0, 16.0, 5.0, 3, esc=(0.85, 1.18), fuerza=1.0,
          vescala=0.075, vel=5.0)
    # media: matas de 14. Densidad baja de puntos, densidad alta de cañas: 11 matas/m2 son 154
    # cañas/m2, que empalma con la banda de cerca sin que se note el cambio.
    banda(cols["Matas"], 11.0, 0.26, 11.0, 42.0, 7.0, 11, esc=(0.9, 1.25), fuerza=1.0,
          vescala=0.05, vel=6.0)
    # lejos: ya es silueta; matas grandes y ralas, y el viento un poco más amplio porque a esa
    # distancia lo que se ve es la onda de la racha, no la caña.
    banda(cols["Matonas"], 5.0, 0.38, 36.0, 72.0, 14.0, 23, esc=(1.0, 1.45), fuerza=1.25,
          vescala=0.035, vel=7.0)
    Lk.new(join.outputs[0], go.inputs[0])
    cerca.modifiers.new("Trigal", "NODES").node_group = ng
    return ng


# ---------------------------------------------------------------- contexto de campo
def alamo(name, M, h=16.0, ancho=2.6):
    """Álamo: la vertical del campo chileno. Son los que marcan los deslindes y, acá, lo único
    alto en una escena toda horizontal — por contraste hacen leer lo larga que es la casa."""
    verts, faces = [], []
    th = 0.16
    for k in range(5):                       # tronco
        z = h * k / 4.0
        r = th * (1.0 - 0.75 * k / 4.0)
        a0 = 0.18 * math.sin(k * 1.7)
        verts += [(-r + a0, 0, z), (r + a0, 0, z), (0, -r, z), (0, r, z)]
    for k in range(4):
        a = k * 4
        faces += [(a, a + 1, a + 5, a + 4), (a + 2, a + 3, a + 7, a + 6)]
    tronco = mesh_obj(name, verts, faces, M["corteza"])
    # copa: columna de hojas, que es la forma del álamo (angosta y alta)
    hv, hf = [], []
    for k in range(190):
        t = random.uniform(0.18, 1.0)
        z = h * (0.20 + 0.80 * t)
        rr = ancho * 0.5 * math.sin(math.pi * min(1.0, t * 1.05)) ** 0.55
        a = random.uniform(0, 2 * math.pi)
        px, py = rr * math.cos(a) * random.uniform(0.3, 1.0), rr * math.sin(a) * random.uniform(0.3, 1.0)
        s = random.uniform(0.45, 1.0) * ancho * 0.50
        j = len(hv)
        hv += [(px, py, z), (px + s * 0.6, py + s * 0.2, z + s * 0.5),
               (px - s * 0.2, py + s * 0.6, z + s * 0.75)]
        hf.append((j, j + 1, j + 2))
    copa = mesh_obj(name + "_Copa", hv, hf, M["hojaAlamo"])
    copa.parent = tronco
    return tronco, copa


def cerco(M, pts, coll, alto=1.15):
    """Cerco de palo: postes y tres hebras de alambre. Es lo que divide los potreros y lo que
    le da una línea de fuga al campo."""
    verts, faces = [], []
    total = 0.0
    tramos = []
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        tramos.append((a, b, d))
        total += d
    paso = 2.6
    for a, b, d in tramos:
        n = max(1, int(d / paso))
        for k in range(n):
            t = k / n
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t
            z = terrain_h(x, y)
            r = 0.055
            j = len(verts)
            verts += [(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z),
                      (x - r, y - r, z + alto), (x + r, y - r, z + alto),
                      (x + r, y + r, z + alto), (x - r, y + r, z + alto)]
            faces += [(j, j + 1, j + 5, j + 4), (j + 1, j + 2, j + 6, j + 5),
                      (j + 2, j + 3, j + 7, j + 6), (j + 3, j, j + 4, j + 7)]
    postes = mesh_obj("Cerco", verts, faces, M["palo"], coll)
    av, af = [], []
    for a, b, d in tramos:
        for hz in (0.42, 0.72, 1.02):
            n = max(2, int(d / 1.3))
            fila = []
            for k in range(n + 1):
                t = k / n
                x = a[0] + (b[0] - a[0]) * t
                y = a[1] + (b[1] - a[1]) * t
                comba = 0.035 * math.sin(math.pi * ((k % 2) * 0.5 + 0.25))
                fila.append((x, y, terrain_h(x, y) + hz * alto / 1.15 - comba))
            for k in range(n):
                j = len(av)
                p, q = fila[k], fila[k + 1]
                av += [(p[0], p[1], p[2] - 0.006), (p[0], p[1], p[2] + 0.006),
                       (q[0], q[1], q[2] + 0.006), (q[0], q[1], q[2] - 0.006)]
                af.append((j, j + 1, j + 2, j + 3))
    mesh_obj("Alambre", av, af, M["alambre"], coll)
    return postes


def fardo(M, x, y, rot, coll, r=0.62, w=1.25):
    """Fardo cilíndrico de paja. Después de la cosecha quedan tirados en el campo; acá van en la
    era y en el borde de la huella, y de paso dan escala."""
    verts, faces = [], []
    n = 14
    for k in range(n):
        a = 2 * math.pi * k / n
        cz, cy = r * math.cos(a), r * math.sin(a)
        verts += [(-w / 2, cy, cz), (w / 2, cy, cz)]
    for k in range(n):
        a, b = 2 * k, 2 * ((k + 1) % n)
        faces.append((a, b, b + 1, a + 1))
    faces.append(tuple(range(0, 2 * n, 2)))
    faces.append(tuple(range(1, 2 * n, 2))[::-1])
    o = mesh_obj("Fardo", verts, faces, M["paja"], coll, smooth=True)
    o.location = (x, y, terrain_h(x, y) + r)
    o.rotation_euler = (0, 0, rot)
    return o


def build_context(M):
    """Lo que hay alrededor: cercos de deslinde, hileras de álamos, fardos y un galpón lejos.
    Sin esto la casa flota en una alfombra dorada (RECETA.md §3, 'contexto lejano')."""
    coll = bpy.data.collections.new("Contexto")
    bpy.context.scene.collection.children.link(coll)
    # cercos de deslinde, lejos: encuadran el potrero sin meterse en el encuadre cercano
    cerco(M, [(HC.x - 95, HC.y - 70), (HC.x + 95, HC.y - 74)], coll)
    cerco(M, [(HC.x + 95, HC.y - 74), (HC.x + 99, HC.y + 60)], coll)
    cerco(M, [(HC.x - 92, HC.y + 52), (HC.x - 95, HC.y - 70)], coll)
    # hilera de álamos en el deslinde de poniente y un grupo al fondo
    tron, copa = alamo("Alamo", M)
    copa.parent = None                       # la copia se planta sola, no colgando del tronco
    for src in (tron, copa):
        for c in list(src.users_collection):
            c.objects.unlink(src)
        src.hide_render = src.hide_viewport = True
    plantilla = bpy.data.collections.new("AlamoSrc")
    bpy.context.scene.collection.children.link(plantilla)
    plantilla.objects.link(tron)
    plantilla.objects.link(copa)
    plantilla.hide_render = plantilla.hide_viewport = True

    def plantar(x, y):
        """Un álamo: tronco y copa en el mismo sitio, con la misma escala y el mismo giro. Si se
        les sortea la escala por separado la copa queda flotando sobre el tronco."""
        z = terrain_h(x, y)
        sc_ = random.uniform(0.82, 1.22)
        rz = random.uniform(0, 6.28)
        for src in (tron, copa):
            o = src.copy()
            o.data = src.data
            o.parent = None
            o.hide_render = o.hide_viewport = False
            coll.objects.link(o)
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, rz)
            o.scale = (1, 1, sc_)
    for k in range(22):                       # hilera de poniente
        plantar(HC.x - 88 + random.uniform(-1.4, 1.4),
                HC.y - 62 + k * 5.6 + random.uniform(-1.0, 1.0))
    for k in range(9):                        # grupo al fondo, sobre la loma
        plantar(HC.x + random.uniform(-40, 70), HC.y + 96 + random.uniform(-14, 22))
    # fardos: dos en la era y tres sueltos en el campo cosechado del poniente
    for x, y in ((HC.x - 12.5, HC.y + 3.0), (HC.x - 13.6, HC.y + 4.4)):
        fardo(M, x, y, random.uniform(0, 3.14), coll)
    for k in range(3):
        fardo(M, HC.x - 34 - k * 7.5, HC.y - 17 + k * 4.0, random.uniform(0, 3.14), coll)
    return coll


def bark_mat(name="Corteza", c1=(0.085, 0.065, 0.052), c2=(0.028, 0.024, 0.022)):
    """Corteza del álamo: gris clara y vertical, no la corteza oscura de conífera."""
    m, n, l = new_mat(name)
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (7.0, 7.0, 0.55)    # estirado en Z: vetas verticales
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    f = N.noise(mp.outputs["Vector"], 9.0, detail=6, rough=0.75)
    l.new(N.mix(f, c1, c2), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.6
    l.new(f, bp.inputs["Height"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def foliage_mat(name, c1, c2, translucent=0.3):
    """Follaje del álamo: translúcido, para que la hoja se encienda con el sol bajo por detrás.
    En un álamo eso importa más que en una conífera: la hoja es fina y a contraluz brilla."""
    m, n, l = new_mat(name)
    N = Nodos(n, l)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    f = N.noise(tc.outputs["Object"], 11.0, detail=5, rough=0.6)
    l.new(N.mix(f, c1, c2), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (c1[0] * 1.5, c1[1] * 1.9, c1[2] * 1.3, 1)
    mixs = n.new("ShaderNodeMixShader")
    mixs.inputs[0].default_value = translucent
    out = n["Material Output"]
    l.new(b.outputs[0], mixs.inputs[1])
    l.new(tr.outputs[0], mixs.inputs[2])
    l.new(mixs.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- materiales de la escena
def materials():
    M = {}
    M["chapa"] = ribbed_metal("ChapaNegra", pitch=0.33, rib=0.04, flank=0.02, axis="X")
    M["fachada"] = boards_mat("MaderaFachada", (0.30, 0.185, 0.095), (0.20, 0.12, 0.062),
                              "Z", 11.0, rough=0.62, bump=0.30)
    M["cielo"] = boards_mat("MaderaCielo", (0.42, 0.29, 0.165), (0.33, 0.22, 0.125),
                            "X", 9.0, rough=0.55, bump=0.18)
    M["deck"] = boards_mat("Deck", (0.33, 0.225, 0.125), (0.26, 0.17, 0.095),
                           "Y", 7.0, rough=0.62, bump=0.35)
    M["piso"] = boards_mat("PisoInterior", (0.40, 0.27, 0.155), (0.33, 0.215, 0.12),
                           "Y", 8.0, rough=0.42, bump=0.12)
    M["muroint"] = principled("MuroInterior", (0.52, 0.42, 0.30), 0.66)
    M["vidrio"] = glass_mat()
    M["hormigon"] = principled("Hormigon", (0.33, 0.32, 0.30), 0.85)
    M["trigo"] = trigo_mat("Trigo")
    M["trigoSeco"] = trigo_mat("TrigoSeco", seco=0.55)
    M["rastrojo"] = rastrojo_mat()
    M["campolejos"] = campo_lejos_mat()
    M["tierra"] = tierra_mat()
    M["corteza"] = bark_mat("CortezaAlamo", (0.17, 0.145, 0.115), (0.085, 0.072, 0.058))
    M["hojaAlamo"] = foliage_mat("HojaAlamo", (0.12, 0.17, 0.045), (0.21, 0.26, 0.075),
                                 translucent=0.45)
    M["palo"] = principled("Palo", (0.17, 0.13, 0.09), 0.85)
    M["alambre"] = principled("Alambre", (0.26, 0.25, 0.23), 0.45, metal=0.8)
    M["paja"] = principled("Paja", (0.52, 0.41, 0.175), 0.88)
    return M


def load_house(M):
    """Casa del STL con los materiales de la escena (por nombre de material del .blend)."""
    with bpy.data.libraries.load(CASA) as (a, b):
        b.objects = a.objects
    swap = {"Co_ChapaNegra": M["chapa"], "Co_MaderaFachada": M["fachada"],
            "Co_MaderaCielo": M["cielo"], "Co_Deck": M["deck"], "Co_PisoInterior": M["piso"],
            "Co_MuroInterior": M["muroint"], "Co_Vidrio": M["vidrio"], "Co_Pilote": M["hormigon"]}
    coll = bpy.data.collections.new("Casa")
    bpy.context.scene.collection.children.link(coll)
    for o in b.objects:
        coll.objects.link(o)
        for sl in o.material_slots:
            if sl.material and sl.material.name in swap:
                sl.material = swap[sl.material.name]
    # Luces interiores tibias. Con el sol a 9° la casa queda bastante a contraluz en varias
    # poses, así que el interior encendido es lo que la salva de leerse como una silueta negra:
    # es la casa habitada al atardecer, que además es la postal que vende el emplazamiento.
    # Son muchas y repartidas porque la casa mide 19,8 m de largo y una sola no la cubre.
    for x, y, z, p in ((3.0, 5.5, 2.2, 110), (7.0, 5.6, 2.3, 130), (11.5, 5.6, 2.3, 120),
                       (14.6, 5.4, 2.2, 90), (17.4, 5.6, 2.1, 90), (17.4, 11.0, 2.1, 70),
                       (6.6, 10.2, 2.2, 70), (11.0, 10.2, 2.2, 70), (1.9, 6.2, 2.1, 70)):
        bpy.ops.object.light_add(type="AREA", location=(x, y, z))
        lt = bpy.context.object
        lt.data.energy, lt.data.size = p, 1.2
        lt.data.color = (1.0, 0.72, 0.44)
    return coll


# ------------------------------------------- revisión 1 de CLAUDE.md: vanos que parecen agujeros
def _componentes(ob, tol=1e-4):
    """Componentes conexas de una malla, por vértices soldados."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=tol)
    bm.verts.ensure_lookup_table()
    visto = set()
    comps = []
    for v in bm.verts:
        if v.index in visto:
            continue
        pila, grupo = [v], []
        visto.add(v.index)
        while pila:
            u = pila.pop()
            grupo.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in visto:
                    visto.add(w.index)
                    pila.append(w)
        comps.append([tuple(u.co) for u in grupo])
    bm.free()
    return comps


def _comps_idx(ob, tol=1e-4):
    """Componentes conexas como listas de índices de vértice (para poder moverlas)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    pad = {}
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        pad.setdefault(a, []).append(b)
        pad.setdefault(b, []).append(a)
    visto, comps = set(), []
    for v in bm.verts:
        if v.index in visto:
            continue
        pila, grupo = [v.index], []
        visto.add(v.index)
        while pila:
            u = pila.pop()
            grupo.append(u)
            for w in pad.get(u, ()):
                if w not in visto:
                    visto.add(w)
                    pila.append(w)
        comps.append(grupo)
    bm.free()
    return comps


def cerrar_puertas(casa):
    """Cierra sobre su bisagra las hojas de puerta que el STL trae **abiertas 90° hacia adentro**
    (CLAUDE.md, revisión 1).

    SketchUp exporta las hojas abiertas: la hoja está entera, con su manilla, pero de canto a la
    cámara no se ve y el vano se lee como un agujero negro. En Coihue la auditoría encontró
    varias, entre ellas la del frente, que queda parada en medio de la terraza.

    Cómo se decide si una hoja está abierta, sin suponerlo: una hoja **cerrada** es coplanar con
    el muro que rellena, así que el casco tiene caras de muro en su mismo plano, a los lados del
    vano. Para cada hoja se prueban las cuatro posiciones posibles (girarla 90° en los dos
    sentidos sobre cada uno de sus dos cantos verticales) y se elige la que cae en un plano
    donde el casco sí tiene muro. Si ninguna califica, la hoja se deja como está y se informa:
    más vale una puerta abierta que una puerta metida dentro de un muro.
    """
    puerta = next((o for o in casa.objects if o.name.endswith("_puerta")), None)
    casco = next((o for o in casa.objects if "Casco" in o.name), None)
    if not puerta or not casco:
        return 0
    # Planos verticales donde puede cerrar una hoja: (eje, coordenada), con su extensión.
    # No basta con el casco: la puerta del frente cierra contra la **fachada vidriada**, donde el
    # casco no tiene muro, y por eso en el primer intento quedaba abierta parada en la terraza.
    # Se suman los marcos, que es lo que de verdad rodea cada vano.
    muros = {0: [], 1: []}
    marco = next((o for o in casa.objects if o.name.endswith("_marco")), None)
    for ob in (casco, marco):
        if not ob:
            continue
        for f in ob.data.polygons:
            n = f.normal
            if abs(n.z) > 0.3:
                continue
            eje = 0 if abs(n.x) > abs(n.y) else 1
            if abs((n.x, n.y)[eje]) < 0.9:
                continue
            c = f.center
            muros[eje].append((c[eje], c[1 - eje], c.z))

    def jambas(eje, coord, a0, a1, z0, z1, tol=0.09):
        """Mide el vano del plano (eje = coord) entre a0 y a1: devuelve la holgura total hasta
        la jamba de cada lado, o None si no hay jamba a los dos lados.

        Se exige muro **a los dos lados**, que es lo que distingue una jamba de cualquier pedazo
        de geometría que pase por ese plano. El primer intento sólo pedía "algo en el plano, a
        menos de 2,2 m", y con eso la hoja del frente se daba por cerrada: hay un montante de la
        fachada justo en su plano, así que el test decía que ya estaba en su sitio y la dejaba
        parada en la terraza.

        Y devuelve la holgura en vez de un sí/no porque una hoja abierta suele tener **dos**
        posiciones de cierre posibles (una por cada canto) y las dos con muro alrededor: la
        buena es la que calza justa en su vano. La del frente, eligiendo la primera que pasara,
        se cerraba contra el borde de la terraza en vez de contra la fachada.
        """
        izq = der = None
        for cc, oo, zz in muros[eje]:
            if abs(cc - coord) > tol or not (z0 - 0.15 < zz < z1 + 0.15):
                continue
            if a0 - 1.6 < oo < a0 - 0.02:
                izq = min(a0 - oo, izq if izq is not None else 9e9)
            elif a1 + 0.02 < oo < a1 + 1.6:
                der = min(oo - a1, der if der is not None else 9e9)
        if izq is None or der is None:
            return None
        return izq + der

    me = puerta.data
    co = [list(v.co) for v in me.vertices]
    cerradas, dudosas = 0, 0
    for grupo in _comps_idx(puerta):
        pts = [co[i] for i in grupo]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        zs = [p[2] for p in pts]
        dx, dy = max(xs) - min(xs), max(ys) - min(ys)
        if max(zs) - min(zs) < 1.5 or min(dx, dy) > 0.25:
            continue                                  # no es una hoja de puerta
        eje = 0 if dx < dy else 1                     # eje delgado de la hoja
        ancho = max(dx, dy)
        if not (0.5 < ancho < 1.3):
            continue
        cen = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        z0, z1 = min(zs), max(zs)
        a0, a1 = (min(ys), max(ys)) if eje == 0 else (min(xs), max(xs))
        if jambas(eje, cen[eje], a0, a1, z0, z1) is not None:
            continue                                  # ya está en el plano del vano: cerrada
        # candidatas: girar 90° sobre cada canto vertical, en los dos sentidos; gana la que
        # deje la hoja más justa dentro de su vano
        mejor, mejor_h = None, 9e9
        for b in (a0, a1):
            for sg in (1, -1):
                # al girar 90°, la hoja pasa a ocupar el plano (1-eje) = b, extendida en 'eje'
                c0 = min(cen[eje], cen[eje] + sg * ancho)
                c1 = max(cen[eje], cen[eje] + sg * ancho)
                h = jambas(1 - eje, b, c0, c1, z0, z1)
                if h is not None and h < mejor_h:
                    mejor, mejor_h = (b, sg), h
        if not mejor:
            dudosas += 1
            continue
        b, sg = mejor
        pivote = (cen[eje], b) if eje == 0 else (b, cen[1 - eje])
        for i in grupo:                               # giro de 90° alrededor del canto
            x, y, z = co[i]
            if eje == 0:          # hoja delgada en X, abierta a lo largo de Y -> pasa a Y = b
                du, dv = x - pivote[0], y - pivote[1]
                co[i] = [pivote[0] + sg * dv, pivote[1] - sg * du, z]
            else:
                du, dv = x - pivote[0], y - pivote[1]
                co[i] = [pivote[0] - sg * dv, pivote[1] + sg * du, z]
        cerradas += 1
    if cerradas:
        for i, v in enumerate(me.vertices):
            v.co = co[i]
        me.update()
    print("puertas: %d hojas cerradas sobre su bisagra, %d dudosas (se dejaron como estaban)"
          % (cerradas, dudosas))
    return cerradas


def auditar_vanos(casa):
    """No modela nada: **informa**. Antes de dar por buena una casa hay que saber qué hay
    realmente en cada vano, porque un vano negro en el render no quiere decir que esté vacío
    (CLAUDE.md, revisión 1). Lista las piezas por material y las componentes de vidrio con su
    tamaño, para decidir con datos y no poniendo vidrios nuevos sobre los que ya están.
    """
    print("--- auditoría de vanos (CLAUDE.md revisión 1) ---")
    for o in sorted(casa.objects, key=lambda o: o.name):
        if o.type != "MESH":
            continue
        mats = ",".join(sl.material.name for sl in o.material_slots if sl.material)
        print("  %-26s %7d caras   %s" % (o.name, len(o.data.polygons), mats))
    vid = next((o for o in casa.objects if "vidrio" in o.name.lower()), None)
    if not vid:
        print("  (sin objeto de vidrio)")
        return
    comps = _componentes(vid)
    print("  vidrio: %d componentes conexas" % len(comps))
    for k, g in enumerate(sorted(comps, key=len, reverse=True)[:14]):
        xs = [p[0] for p in g]
        ys = [p[1] for p in g]
        zs = [p[2] for p in g]
        print("    %2d  %3d vert  x %5.2f..%5.2f  y %5.2f..%5.2f  z %5.2f..%5.2f"
              % (k, len(g), min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))


# ---------------------------------------------------------------- mundo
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
    sky.aerosol_density = 3.4       # aire de campo al atardecer: más denso, y es lo
                                    # que tiñe de naranja la franja baja del cielo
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
    # Perilla para bajar sólo la rama que ilumina —la que toman los rayos que no son de cámara ni
    # de reflejo—, sin tocar el fondo que se ve. Con horn-koppe va en 1 y no hace nada; queda a
    # mano por si otra casa de la familia nieve necesita apagar el ambiente.
    amb = n.new("ShaderNodeMix")
    amb.data_type = "RGBA"
    amb.blend_type = "MULTIPLY"
    amb.inputs[0].default_value = 1.0
    amb.inputs[7].default_value = (AMBIENTE, AMBIENTE, AMBIENTE, 1)
    l.new(env.outputs["Color"], amb.inputs[6])
    lp = n.new("ShaderNodeLightPath")
    pick = n.new("ShaderNodeMix")
    pick.data_type = "RGBA"
    seen = n.new("ShaderNodeMath")          # cámara o reflejos (mar, vidrios) ven el cielo limpio
    seen.operation = "MAXIMUM"
    l.new(lp.outputs["Is Camera Ray"], seen.inputs[0])
    l.new(lp.outputs["Is Glossy Ray"], seen.inputs[1])
    l.new(seen.outputs[0], pick.inputs[0])
    l.new(amb.outputs[2], pick.inputs[6])
    l.new(cam_sky.outputs[2], pick.inputs[7])
    l.new(pick.outputs[2], bg.inputs[0])
    # Sin lámpara de sol aparte: lonely_road_afternoon trae un sol propio muy fuerte (pico
    # 144722). Agregarle una lámpara duplicaría las sombras de cada caña, que acá son millones.
    # Bruma: el campo abierto al atardecer tiene mucha, y es lo que separa los planos del trigal
    # —sin ella las tres bandas de detalle se leen como una sola alfombra plana— y lo que esconde
    # el empalme entre las espigas de verdad y el material del campo lejano.
    w.mist_settings.start = 45
    w.mist_settings.depth = 900
    w.mist_settings.falloff = "LINEAR"




def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = int(opts["samples"])
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.06
    cy.max_bounces = 6
    cy.diffuse_bounces = 2        # campo, no nieve: se vuelve a los 2 rebotes de RECETA.md §3
                                  # (los 3 de Peumo eran por el albedo altísimo de la nieve)
    cy.glossy_bounces = 2
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 10
    cy.use_fast_gi = True            # con millones de espigas, los rebotes profundos salen por
                                     # oclusión y el trigal no se oscurece
    cy.ao_bounces_render = 2
    cy.sample_clamp_indirect = 3.0   # sin esto, el cielo visto entre espigas deja luciérnagas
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
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.10     # al revés que en la nieve: el trigal a contraluz es
                                         # oscuro de base y AgX lo apaga más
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

    # bruma = 0,46 · (1 − e^(−(z − 45) / 520)), sobre todo lo que no es cielo (z < 10 km: para el
    # cielo no hay superficie, su profundidad es enorme). En campo abierto entra más tarde que en
    # el bosque de Peumo —se ve mucho más lejos— pero tiene que llegar más hondo, porque acá hay
    # 600 m de trigal a la vista y es la bruma la que los ordena en planos.
    sc.view_layers[0].use_pass_z = True
    zrel = mnode("SUBTRACT", 45.0)
    pos = mnode("MAXIMUM", 0.0)
    sc_ = mnode("DIVIDE", -520.0)
    ex = mnode("EXPONENT", 0.0)
    one = mnode("SUBTRACT", 1.0)
    sky = mnode("LESS_THAN", 1.0e7)
    mul = mnode("MULTIPLY", 1.0)
    amt = mnode("MULTIPLY", 0.46)
    one.inputs[0].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[7].default_value = (0.74, 0.665, 0.55, 1)  # bruma cálida de atardecer de campo,
                                                          # no la azul de la nieve ni la del mar
    nt.links.new(rl.outputs["Depth"], zrel.inputs[0])
    nt.links.new(zrel.outputs[0], pos.inputs[0])
    nt.links.new(pos.outputs[0], sc_.inputs[0])
    nt.links.new(sc_.outputs[0], ex.inputs[0])
    nt.links.new(ex.outputs[0], one.inputs[1])
    nt.links.new(rl.outputs["Depth"], sky.inputs[0])
    nt.links.new(one.outputs[0], mul.inputs[0])
    nt.links.new(sky.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], amt.inputs[0])
    # + una bruma de lejanía que funde la loma del fondo con el cielo: 0,26 · (1 − e^(−z / 1600)).
    # Con 0,42 el trigal del fondo se iba a blanco y el horizonte quedaba en una banda lavada: en
    # campo abierto la bruma tiene que ordenar los planos, no borrarlos.
    far_s = mnode("DIVIDE", -1600.0)
    far_e = mnode("EXPONENT", 0.0)
    far_1 = mnode("SUBTRACT", 1.0)
    far_1.inputs[0].default_value = 1.0
    far_a = mnode("MULTIPLY", 0.26)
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
    # la cantidad de bruma se difumina antes de aplicarla: en el borde entre una espiga y el
    # cielo la profundidad salta de treinta metros a infinito de un píxel al siguiente, y la bruma
    # saltaba con ella. En un trigal eso es cada píxel del horizonte, así que importa más que en
    # el bosque: sin el desenfoque el borde del trigal queda con un moteado sucio.
    suave = nt.nodes.new("CompositorNodeBlur")
    suave.inputs["Size"].default_value = (3.0, 3.0)
    nt.links.new(tot.outputs[0], suave.inputs[0])
    nt.links.new(suave.outputs[0], mix.inputs[0])
    nt.links.new(rl.outputs["Image"], mix.inputs[6])
    nt.links.new(mix.outputs[2], go.inputs[0])


# tomas fijas de dron. El enganche de Coihue es **la horizontal**, así que las cámaras van bajas
# y abiertas: bajas para que el trigal entre en primer plano y tape el pie de la casa (es lo que
# cuenta que la casa está dentro del campo), y abiertas para que los 19,8 m crucen la pantalla.
# Encuadres a propósito holgados, para poder reencuadrar en la edición.
VISTAS = {
    "izq": ((-8.5, -27.0, 3.0), (9.9, 4.2, 2.1), 30),
    "der": ((28.0, -24.0, 2.8), (9.9, 4.2, 2.1), 30),
    # opuestas: desde la fachada de acceso, con el camino y la loma del fondo
    "izq_atras": ((30.0, 33.0, 6.4), (9.9, 9.0, 2.0), 30),
    "der_atras": ((-10.0, 31.0, 6.0), (9.9, 9.0, 2.0), 30),
    # alta y contra el sol, para **revisar la sombra del corte** (CLAUDE.md revisión 2). Tiene
    # que ver a la vez la casa y el suelo donde cae su sombra; desde una cámara baja el techo se
    # ve de canto y el trigo tapa el suelo, así que la foto no sirve para decidir nada.
    "corte_alto": ((-24.0, -36.0, 23.0), (9.9, 6.9, 1.0), 30),
    # una al ras del trigal, para juzgar el trigo: es la que decide si "se nota el trigo".
    # Va justo **por encima** de las espigas (1,55 m contra los 0,8-1,1 m de la caña): a la
    # altura de la espiga la cámara queda enterrada en el trigo y el cuadro es una mancha.
    "trigo": ((2.0, -19.0, 1.55), (12.5, 3.2, 1.5), 35),
}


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


# ---------------------------------------------------------------- recorrido de dron (secciones)
# Igual que en Huingán, Peumo y Boldo: cinco secciones que se renderizan por separado
# (--vista dron --tramo sN) y se unen como una sola toma (la última pose de una es la primera de
# la siguiente). Coihue es de **un solo piso**, así que el barrido del corte de s3 no lleva las
# pausas por piso de RECETA.md §1 (esas son para casas de más de un piso): el corte baja de una
# vez, y el piso único queda abierto y limpio desde que el techo sale entero hasta el cenital.
SECCIONES = {"s1": 240, "s2": 192, "s3": 240, "s5": 192}
INICIO = {"s2": 0, "s3": 192, "s5": 432}   # cuadro de inicio de cada sección en la ruta continua
# La caja de encuadre toma la casa entera más la terraza y el porche. z hasta 5,6: la casa mide
# 5,15 y el alero vuela, pero no hay segundo piso que encuadrar, así que es mucho más baja que
# en Peumo (6,6) y eso deja a la cámara bastante más cerca.
CASA_BOX = (0.0, L, -1.0, D + 1.0, GROUND, 5.6)
CASA_C = Vector((L / 2, D / 2, 1.9))       # punto al que mira el dron
# 0.86 dejaba la casa cruzando la pantalla de borde a borde en el arco frontal y sin aire para
# reencuadrar. Con 19,8 m de frente en formato vertical, 0.80 es lo que deja la horizontal
# entera con un margen de respiro arriba y abajo.
FIT = 0.80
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




# La aproximación entra más baja y más lateral que en las otras casas. En el bosque de Peumo el
# dron tenía que venir por arriba porque los árboles tapaban; acá no hay nada que tape y lo que
# conviene es lo contrario: entrar casi a ras del trigal, con las espigas pasando por delante del
# lente y el sol bajo de frente, y recién después subir. Es la entrada que cuenta el trigo.
S1_AZ = (-128.0, -46.0)      # azimut (0 = de frente, la cámara hacia -Y; negativo = lado izquierdo)
S1_EL = (26.0, 9.0)          # elevación (°): baja desde el principio y termina casi a ras
S1_D0 = 135.0                # distancia inicial (m)


def pose_s1(f, n):
    """Aproximación en espiral: el giro avanza parejo y la distancia cae en escala logarítmica con
    salida suave (el dron frena al llegar). El punto de mira pasa del campo a la casa."""
    u = f / (n - 1)
    ua = u * u * (3 - 2 * u)
    az = math.radians(S1_AZ[0] + (S1_AZ[1] - S1_AZ[0]) * ua)
    el = math.radians(S1_EL[0] + (S1_EL[1] - S1_EL[0]) * ua)
    direc = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    ud = 1 - (1 - u) ** 2.2                          # rápido al comienzo, frena al final
    tgt = Vector((L / 2, -9.0, 1.4)).lerp(CASA_C, smootherstep(min(1.0, u * 2.1)))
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
# Coihue es de un solo piso: el corte baja en un solo tramo, de sobre la cumbrera (CUT_TOP) a la
# altura de los muebles (CUT_LOW). No hay escalón intermedio como en Peumo o Boldo porque no hay
# un segundo piso que mostrar aparte.
CUT_TOP, CUT_LOW = 5.9, 1.95
# claves: (cuadro global, azimut°, elevación°, distancia, altura de corte, parar)
#   distancia: número (m) o ("fit", factor): la del encuadre adaptable en esa dirección
#   parar=True: la cámara llega quieta a esa clave (fin de s3, antes del paso a la planta)
# El arco de s2 va **bajo**: 11° y 14° de elevación, contra los 13-16 de Peumo pero con la casa
# mucho más ancha, así que la horizontal cruza la pantalla entera. Es lo que pide ENGANCHES.md
# para las casas horizontales: arco abierto y bajo, no centrada y chica.
RUTA = [
    (0, S1_AZ[1], S1_EL[1], ("fit", 1.0), CUT_TOP, True),     # = último cuadro de s1
    (90, 0.0, 11.0, ("frente", 1.0), CUT_TOP, False),         # de frente al vidriado corrido
    (192, 58.0, 14.0, ("frente", 1.0), CUT_TOP, False),       # fin s2: costado corto de la casa
    (262, 74.0, 38.0, ("fit", 1.05), CUT_TOP, False),
    (352, 84.0, 74.0, ("fit", 1.0), CUT_TOP, False),
    (432, 90.0, 89.5, ("fit", 1.0), CUT_LOW, True),           # fin s3: cenital, casa a lo largo
    (500, 124.0, 48.0, ("fit", 1.15), CUT_TOP, False),
    (624, 170.0, 12.0, ("fit", 1.0), CUT_TOP, True),          # fin s5: fachada de acceso y camino
]
# El corte: se mantiene arriba todo s2, baja durante s3 y satura en CUT_LOW antes del cenital,
# así el piso queda abierto y limpio un rato largo (1,6 s) y s4 abre reteniendo ese cuadro. Es
# exactamente el mecanismo con el que Casa Boldo cumple la regla de la pausa sin pausa explícita
# (RECETA.md §1), y acá alcanza de sobra porque hay un solo piso que mostrar.
CUT_KEYS = [(0, CUT_TOP), (240, CUT_TOP), (330, CUT_TOP * 0.55 + CUT_LOW * 0.45),
            (392, CUT_LOW), (432, CUT_LOW), (470, CUT_LOW), (545, CUT_TOP), (624, CUT_TOP)]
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
    frente = max(fit_distance(_dir(a, 15.0), CASA_C, lens, w / h) for a in range(-45, 75, 5))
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




# ------------------------------------------------- revisión 2 de CLAUDE.md: el corte y la sombra
def section_groups():
    """Grupos de shader de corte: lo que queda sobre el plano se vuelve transparente **sólo para
    los rayos de cámara**; en muros y techo ('relleno') las caras interiores cortadas se ven
    oscuras.

    La diferencia con Lingue, Huingán, Peumo y Boldo —y el motivo de que esta función exista— es
    el `Is Camera Ray` (RECETA.md §3, CLAUDE.md revisión 2). Sin él, el corte apaga la geometría
    **también para el sol**: el techo y los muros dejan de proyectar, la casa pierde su sombra en
    el suelo y, como los vidrios sí siguen proyectando, quedan los marcos de las ventanas
    volando sobre el trigal, despegados de la casa y subiendo a medida que el corte sube. Sobre
    un trigal dorado, con el sol a 9° y las sombras larguísimas, eso se ve de inmediato.

    El corte es un recurso de presentación, no un agujero en la casa: la cámara ve el interior y
    la luz sigue viendo la casa entera.

    RECETA.md dice que esto está resuelto en `casa_roble_3d.py`, pero ese archivo no existe en el
    repositorio (tampoco en el historial de git), así que acá está escrito de nuevo desde la
    receta. Es la primera casa del repo que lo tiene.
    """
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
        # ---- acá está el arreglo: el corte sólo corre para los rayos de cámara
        lp = n.new("ShaderNodeLightPath")
        solo_cam = n.new("ShaderNodeMath")
        solo_cam.operation = "MULTIPLY"
        l.new(gt.outputs[0], solo_cam.inputs[0])
        l.new(lp.outputs["Is Camera Ray"], solo_cam.inputs[1])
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
        l.new(solo_cam.outputs[0], mx.inputs[0])
        l.new(shader, mx.inputs[1])
        l.new(tr.outputs[0], mx.inputs[2])
        l.new(mx.outputs[0], go.inputs[0])
        groups[cap] = ng
    return groups


def apply_section(frames, g0):
    """Corte animado de la casa: el shader va en sus materiales, no en el paisaje.

    Peumo y Boldo, además del shader, borraban con nodos de geometría las caras enteras sobre el
    corte, para no apilar transparencias. Acá **no se hace**, y es a propósito: borrar la cara la
    borra para todos los rayos, incluido el del sol, que es justamente el defecto que esta casa
    viene a arreglar. Un `Delete Geometry` no se puede condicionar al tipo de rayo —los nodos de
    geometría se evalúan una vez, antes de trazar—, así que el corte tiene que ser sólo de
    shader. Lo que eso cuesta son rebotes de transparencia, y por eso van en 16 en vez de 10.
    """
    house = list(bpy.data.collections["Casa"].objects)
    groups = section_groups()
    capped = {"ChapaNegra", "MaderaFachada", "MaderaCielo", "MuroInterior",
              "Co_MarcoNegro", "Co_PuertaMadera"}
    mats = {sl.material for o in house for sl in o.material_slots if sl.material}
    for m in mats:
        out = next(nd for nd in m.node_tree.nodes
                   if nd.bl_idname == "ShaderNodeOutputMaterial" and nd.is_active_output)
        if not out.inputs["Surface"].links:
            continue
        lk = out.inputs["Surface"].links[0]
        src = lk.from_socket
        m.node_tree.links.remove(lk)
        g = m.node_tree.nodes.new("ShaderNodeGroup")
        g.node_tree = groups[m.name in capped]
        m.node_tree.links.new(src, g.inputs[0])
        m.node_tree.links.new(g.outputs[0], out.inputs["Surface"])
    socks = [g.nodes["AlturaCorte"].outputs[0] for g in groups.values()]
    for f in range(frames):
        for sk in socks:
            sk.default_value = cut_z(g0 + f)
            sk.keyframe_insert("default_value", frame=f + 1)
    for o in house:   # con el techo abierto entra el atardecer: luces interiores más suaves
        if o.type == "LIGHT":
            o.visible_camera = False
            o.data.energy *= 0.45
    bpy.context.scene.cycles.transparent_max_bounces = 16


def revisar_sombra_corte(z=None):
    """Cómo se revisa el arreglo de arriba, antes del render largo (RECETA.md §3): un cuadro con
    el **techo a medio abrir** —ni cerrado ni abierto del todo, que ahí no se nota— y mirar el
    suelo alrededor de la casa. Tiene que estar la sombra de la casa completa y nada más; si se
    ven rectángulos sueltos sobre el trigal, son los vidrios.

    Se usa con `--vista corte_test`, que pone el corte a media altura en una toma fija.
    """
    groups = section_groups()
    zz = (CUT_TOP + CUT_LOW) / 2 if z is None else z
    house = list(bpy.data.collections["Casa"].objects)
    capped = {"ChapaNegra", "MaderaFachada", "MaderaCielo", "MuroInterior",
              "Co_MarcoNegro", "Co_PuertaMadera"}
    mats = {sl.material for o in house for sl in o.material_slots if sl.material}
    for m in mats:
        out = next(nd for nd in m.node_tree.nodes
                   if nd.bl_idname == "ShaderNodeOutputMaterial" and nd.is_active_output)
        if not out.inputs["Surface"].links:
            continue
        lk = out.inputs["Surface"].links[0]
        src = lk.from_socket
        m.node_tree.links.remove(lk)
        g = m.node_tree.nodes.new("ShaderNodeGroup")
        g.node_tree = groups[m.name in capped]
        m.node_tree.links.new(src, g.inputs[0])
        m.node_tree.links.new(g.outputs[0], out.inputs["Surface"])
    for g in groups.values():
        g.nodes["AlturaCorte"].outputs[0].default_value = zz
    bpy.context.scene.cycles.transparent_max_bounces = 16
    print("corte de prueba a z = %.2f m (techo a medio abrir)" % zz)


POSES = {"s1": pose_s1}
SETUP = {"s1": s1_setup}
for _t in ("s2", "s3", "s5"):
    POSES[_t] = (lambda t: lambda f, n: ruta_pose(INICIO[t] + f))(_t)
    SETUP[_t] = ruta_setup


def build_drone(cam):
    """Anima la cámara cuadro a cuadro según la sección pedida."""
    sc = bpy.context.scene
    tramo = opts["tramo"]
    n = SECCIONES[tramo]
    sc.frame_start, sc.frame_end = 1, n
    # --desde/--hasta recortan sólo lo que se renderiza, no el recorrido: las poses se calculan
    # igual para los n cuadros de la sección, así que repartir una sección entre dos contenedores
    # da exactamente los mismos cuadros que hacerla de corrido. El viento también: depende del
    # número de cuadro de la escena, no de cuántos se rendericen.
    if opts.get("desde"):
        sc.frame_start = max(1, int(opts["desde"]))
    if opts.get("hasta"):
        sc.frame_end = min(n, int(opts["hasta"]))
    sc.frame_step = int(opts.get("step", "1"))   # >1 para previsualizaciones rápidas
    w, h = (int(v) for v in opts["res"].split("x"))
    lens = 30.0
    cam.data.lens = lens
    SETUP[tramo](w, h, lens)
    for f in range(n):
        pose = POSES[tramo](f, n)
        direc, tgt = pose[0], pose[1]
        dist = pose[2] if len(pose) > 2 else fit_distance(direc, tgt, lens, w / h)
        cam.location = tgt + direc * dist
        cam.rotation_euler = (-direc).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert("location", frame=f + 1)
        cam.keyframe_insert("rotation_euler", frame=f + 1)
    if tramo in ("s3", "s5"):
        apply_section(n, INICIO[tramo])
    if tramo == "s3":   # dónde cae la casa en la cenital: para calzar la planta (plano_coihue.py)
        import json
        from bpy_extras.object_utils import world_to_camera_view
        direc, tgt, dist = ruta_pose(INICIO["s3"] + n - 1)
        cam.location = tgt + direc * dist
        cam.rotation_euler = (-direc).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        pts = {}
        for k, (x, y) in {"o": (0.0, 0.0), "x": (L, 0.0), "y": (0.0, D)}.items():
            v = world_to_camera_view(sc, cam, Vector((x, y, PISO)))
            pts[k] = [v.x * w, (1 - v.y) * h]
        out_dir = os.path.dirname(opts["out"])
        os.makedirs(out_dir, exist_ok=True)
        json.dump({"pts": pts, "res": [w, h]}, open(os.path.join(out_dir, "plano.json"), "w"))
    sc.render.use_overwrite = False      # reanudable: no vuelve a renderizar cuadros guardados
    sc.render.use_placeholder = True
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.35


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = materials()
    casa = None if opts["sin_casa"] == "1" else load_house(M)
    if casa:
        cerrar_puertas(casa)            # CLAUDE.md revisión 1: las hojas vienen abiertas 90°
    cerca, lejos = build_landscape(M)
    build_trigal(M, cerca)
    build_context(M)
    build_world()
    setup_render()
    if opts.get("auditar") and casa:
        auditar_vanos(casa)
    sc = bpy.context.scene
    if opts["vista"] == "dron":
        cam = link(bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara")))
        cam.data.clip_end = 5000
        sc.camera = cam
        build_drone(cam)
    else:
        if opts["vista"] == "corte_test":
            opts["vista"] = "corte_alto"    # toma alta con el techo a medio abrir
            cam = build_camera()
            if casa:
                revisar_sombra_corte()
        elif opts["vista"] == "corte_sin":
            opts["vista"] = "corte_alto"    # la misma toma **sin** corte, para comparar sombras
            cam = build_camera()
        else:
            cam = build_camera()
        loc, tgt, _ = VISTAS[opts["vista"]]
        if opts.get("dof", "1") != "0":
            cam.data.dof.use_dof = True
            cam.data.dof.focus_distance = (Vector(tgt) - Vector(loc)).length
            cam.data.dof.aperture_fstop = 4.0
    if opts["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=opts["save"])
    sc.render.filepath = opts["out"]
    if opts["vista"] == "dron" and not opts.get("cuadro"):
        bpy.ops.render.render(animation=True)
    else:
        sc.frame_set(int(opts.get("cuadro") or opts["still"]))
        bpy.ops.render.render(write_still=True)


main()
