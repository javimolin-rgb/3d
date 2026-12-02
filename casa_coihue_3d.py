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
# Nota sobre el nivel especular, que costó varios cuadros de prueba: el Principled viene con
# `Specular IOR Level` en 0,5, y sobre una superficie **oscura y mate** ese lóbulo se come al
# color base. Con el sol bajo de esta escena, el revestimiento carbón (albedo 2 %) renderizaba
# en sRGB (111, 102, 88) —crema— y bajarle el albedo a la mitad no lo movía, porque lo que se
# veía no era el color sino el reflejo. Con rugosidad 0,86 y especular 0,10 cae en (42, 34, 27),
# que es el carbón medido en las fotos de Neorigen. Lo mismo valía para el suelo y los cerros:
# un trigal, un potrero y un cerro no son superficies brillantes, y mientras tuvieron el
# especular por defecto el fondo entero se veía lavado.
def mate(m, spec=0.12, rough=None):
    """Baja el lóbulo especular de un material ya armado (y opcionalmente su rugosidad)."""
    for nd in m.node_tree.nodes:
        if nd.bl_idname == "ShaderNodeBsdfPrincipled":
            nd.inputs["Specular IOR Level"].default_value = spec
            if rough is not None:
                nd.inputs["Roughness"].default_value = rough
    return m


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


def pasto_mat(name="PastoBorde"):
    """Pasto y maleza del borde de la era: más verde que el trigo y más apagado, porque es lo
    que queda a la sombra de la casa y al borde del camino."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    oi = n.new("ShaderNodeObjectInfo")
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.055, 0.072, 0.022, 1)
    ramp.color_ramp.elements[1].color = (0.175, 0.150, 0.048, 1)
    l.new(oi.outputs["Random"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.72
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.30, 0.34, 0.10, 1)
    mix = n.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.26
    out = next(nd for nd in n if nd.bl_idname == "ShaderNodeOutputMaterial")
    l.new(b.outputs[0], mix.inputs[1])
    l.new(tr.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs["Surface"])
    return m


def rastrojo_mat(name="Rastrojo"):
    """El suelo de la malla cercana. **No es tierra arada en todas partes**, y ahí estaba uno de
    los errores que hacían que el paisaje pareciera cortarse por la mitad: en un primer intento
    las espigas llegaban hasta los 72 m y de ahí al borde de la malla fina el suelo quedaba
    pintado de tierra desnuda, o sea una franja clara de treinta metros entre el trigal y los
    potreros del fondo. Ahora las espigas llegan al borde (99 m), pero el material igual tiene
    que acompañar: bajo el trigal el suelo es cultivo, no tierra.

    La solución es atar el material al **mismo atributo** que gobierna el esparcido: donde hay
    trigo (`trigo` > 0) el suelo es el cultivo en pie visto desde arriba, y sólo donde el
    atributo es cero —la era pisada, el camino, la huella del tractor— aparece la tierra. Así el
    campo sigue siendo campo hasta donde alcanza la malla y la geometría se puede cortar a los
    72 m sin que se note, que es lo que corresponde: a esa distancia la caña ya es subpíxel.
    """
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
    l.new(surco.outputs["Fac"], mezcla.inputs[6])
    l.new(manchas.outputs["Fac"], mezcla.inputs[7])
    # ---- suelo desnudo: la era, el camino y la huella
    tierra = n.new("ShaderNodeValToRGB")
    tierra.color_ramp.elements[0].color = (0.085, 0.062, 0.038, 1)   # tierra en sombra
    tierra.color_ramp.elements[1].color = (0.30, 0.235, 0.125, 1)    # paja caída
    l.new(mezcla.outputs[2], tierra.inputs["Fac"])
    # ---- cultivo en pie: el mismo tono del trigo, para que empalme con las espigas
    cultivo = n.new("ShaderNodeValToRGB")
    cultivo.color_ramp.elements[0].color = (0.12, 0.0578, 0.0093, 1)
    cultivo.color_ramp.elements[1].color = (0.276, 0.1375, 0.0242, 1)
    l.new(mezcla.outputs[2], cultivo.inputs["Fac"])
    # ---- y el atributo decide cuál se ve dónde
    at = n.new("ShaderNodeAttribute")
    at.attribute_name = "trigo"
    paso = n.new("ShaderNodeMapRange")
    paso.inputs[1].default_value, paso.inputs[2].default_value = 0.04, 0.42
    paso.clamp = True
    l.new(at.outputs["Fac"], paso.inputs[0])
    sel = n.new("ShaderNodeMix")
    sel.data_type = "RGBA"
    l.new(paso.outputs[0], sel.inputs[0])
    l.new(tierra.outputs["Color"], sel.inputs[6])
    l.new(cultivo.outputs["Color"], sel.inputs[7])
    l.new(sel.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    # sin sheen, por lo mismo que en campo_lejos_mat: en un plano visto de canto se dispara
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    l.new(surco.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def campo_lejos_mat(name="CampoLejos"):
    """Los potreros vecinos, de 100 m a 700 m. Es el truco que hace posible la escena: ahí ya no
    hay espigas, hay un material que imita el campo visto de lejos.

    Y no es un paño liso de color trigo: el valle central es un **mosaico de potreros**, cada uno
    con su cultivo y su grado de madurez, separados por cercos. Un solo tono hasta el horizonte
    es lo que hacía que el paisaje se leyera como una alfombra y no como campo. Los paños salen
    de un ruido Voronoi —celdas, que es la forma que tienen los potreros— y cada celda saca su
    tono de una rampa que va del rastrojo cortado al trigo maduro y a un par de potreros todavía
    verdes.
    """
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    # ---- celdas: los potreros
    vor = n.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.0075          # celdas de ~130 m
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    # cada potrero elige su tono; el color del valle va de la tierra arada al trigo maduro
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    e = ramp.color_ramp.elements
    # Los colores de acá están **por debajo** del albedo físico del trigo maduro, a propósito.
    # Un plano horizontal al atardecer lo ilumina casi sólo el cielo (el sol a 9° le llega con
    # cos 81° = 0,16), así que sale lavado: medido daba (140, 133, 109) contra (122, 96, 50) del
    # trigo instanciado, y el campo lejano se leía gris al lado del cercano. El trigal de verdad
    # se ve dorado porque la caña es **vertical** y se auto-sombrea, y eso un plano no lo puede
    # reproducir. Los factores (0,80 0,55 0,31) salieron de despejar la medida.
    e[0].position, e[0].color = 0.0, (0.084, 0.044, 0.0139, 1)     # recién arado
    e[1].position, e[1].color = 0.18, (0.184, 0.0963, 0.0192, 1)    # rastrojo
    for pos, col in ((0.36, (0.264, 0.1348, 0.0248, 1)),            # trigo a medio madurar
                     (0.54, (0.150, 0.146, 0.031, 1)),              # avena todavía verdosa
                     (0.70, (0.24, 0.1199, 0.0211, 1)),
                     (0.86, (0.078, 0.098, 0.026, 1))):             # potrero verde, alfalfa
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(vor.outputs["Color"], ramp.inputs["Fac"])
    # ---- dentro de cada potrero, los surcos de la siembra
    esc = n.new("ShaderNodeMapping")
    esc.inputs["Scale"].default_value = (0.09, 2.4, 1.0)
    l.new(tc.outputs["Object"], esc.inputs["Vector"])
    raya = n.new("ShaderNodeTexNoise")
    raya.inputs["Scale"].default_value = 2.6
    raya.inputs["Detail"].default_value = 8.0
    raya.inputs["Roughness"].default_value = 0.62
    l.new(esc.outputs["Vector"], raya.inputs["Vector"])
    surcos = n.new("ShaderNodeMix")
    surcos.data_type = "RGBA"
    surcos.blend_type = "OVERLAY"
    surcos.inputs[0].default_value = 0.30
    l.new(ramp.outputs["Color"], surcos.inputs[6])
    l.new(raya.outputs["Color"], surcos.inputs[7])
    # ---- los cercos entre potreros: la línea oscura del borde de la celda
    vd = n.new("ShaderNodeTexVoronoi")
    vd.feature = "DISTANCE_TO_EDGE"
    vd.inputs["Scale"].default_value = 0.0075
    l.new(tc.outputs["Object"], vd.inputs["Vector"])
    borde = n.new("ShaderNodeMapRange")
    borde.inputs[1].default_value, borde.inputs[2].default_value = 0.0, 0.035
    borde.inputs[3].default_value, borde.inputs[4].default_value = 1.0, 0.0
    borde.clamp = True
    l.new(vd.outputs["Distance"], borde.inputs[0])
    cerco_c = n.new("ShaderNodeMix")
    cerco_c.data_type = "RGBA"
    cerco_c.inputs[7].default_value = (0.055, 0.070, 0.030, 1)    # la mata del cerco, verde oscuro
    l.new(borde.outputs[0], cerco_c.inputs[0])
    l.new(surcos.outputs[2], cerco_c.inputs[6])
    l.new(cerco_c.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    # **Sin sheen.** La idea era imitar el brillo ancho que devuelve un trigal hacia el sol,
    # pero el lóbulo de sheen crece con el ángulo rasante y este plano se ve siempre rasante
    # (es el suelo hasta el horizonte): se disparaba y terminaba mandando por encima del color
    # base. Se notó al medir: bajando el albedo a la mitad el píxel apenas se movía de (140,
    # 133, 109) a (135, 127, 103), porque lo que se veía no era el color del campo sino el
    # sheen. Y como el sheen no multiplica al color base, lo que dejaba era un velo pálido
    # parejo: exactamente el "paisaje cortado" que había que arreglar.
    b.inputs["Sheen Weight"].default_value = 0.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    l.new(raya.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def cerros_mat(name="Cerros"):
    """Las lomas del fondo, de 2 km para afuera. **Son campo, no cerro pelado**: el parcelado
    sigue subiendo por la ladera, con paños de distinto cultivo y manchones de arboleda en las
    quebradas. La versión anterior las pintaba por altura —potrero, bosque, roca, nieve— y eso
    leía como cordillera; acá lo que manda es el mismo mosaico de potreros del valle, sólo que
    más apagado por la distancia y con más arboleda.
    """
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    # celdas: los potreros de las lomas, más grandes que los del valle
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.0030          # celdas de ~330 m
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.058, 0.040, 0.013, 1)     # barbecho
    e[1].position, e[1].color = 0.22, (0.128, 0.082, 0.020, 1)    # rastrojo
    for pos, col in ((0.40, (0.165, 0.112, 0.026, 1)),            # trigo
                     (0.58, (0.098, 0.100, 0.024, 1)),            # avena verde
                     (0.74, (0.142, 0.096, 0.022, 1)),
                     (0.88, (0.050, 0.064, 0.018, 1))):           # pradera
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(vor.outputs["Color"], ramp.inputs["Fac"])
    # manchones de arboleda en las quebradas: lo que oscurece las lomas de verdad
    arb = n.new("ShaderNodeTexNoise")
    arb.inputs["Scale"].default_value = 0.012
    arb.inputs["Detail"].default_value = 7.0
    arb.inputs["Roughness"].default_value = 0.68
    l.new(tc.outputs["Object"], arb.inputs["Vector"])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.56, 0.70
    mr.clamp = True
    l.new(arb.outputs["Fac"], mr.inputs[0])
    bosque = n.new("ShaderNodeMix")
    bosque.data_type = "RGBA"
    bosque.inputs[7].default_value = (0.034, 0.044, 0.020, 1)     # arboleda cerrada
    l.new(mr.outputs[0], bosque.inputs[0])
    l.new(ramp.outputs["Color"], bosque.inputs[6])
    # los deslindes entre potreros, también acá
    vd = n.new("ShaderNodeTexVoronoi")
    vd.feature = "DISTANCE_TO_EDGE"
    vd.inputs["Scale"].default_value = 0.0030
    l.new(tc.outputs["Object"], vd.inputs["Vector"])
    borde = n.new("ShaderNodeMapRange")
    borde.inputs[1].default_value, borde.inputs[2].default_value = 0.0, 0.030
    borde.inputs[3].default_value, borde.inputs[4].default_value = 1.0, 0.0
    borde.clamp = True
    l.new(vd.outputs["Distance"], borde.inputs[0])
    cer = n.new("ShaderNodeMix")
    cer.data_type = "RGBA"
    cer.inputs[7].default_value = (0.040, 0.050, 0.020, 1)
    l.new(borde.outputs[0], cer.inputs[0])
    l.new(bosque.outputs[2], cer.inputs[6])
    l.new(cer.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.90
    return m


# Nota sobre el nivel especular, que costó varios cuadros de prueba: el Principled viene con
# `Specular IOR Level` en 0,5, y sobre una superficie **oscura y mate** ese lóbulo se come al
# color base. Con el sol bajo de esta escena, el revestimiento carbón (albedo 2 %) renderizaba
# en sRGB (111, 102, 88) —crema— y bajarle el albedo a la mitad no lo movía, porque lo que se
# veía no era el color sino el reflejo. Con rugosidad 0,86 y especular 0,10 cae en (42, 34, 27),
# que es el carbón medido en las fotos de Neorigen. Lo mismo valía para el suelo y los cerros:
# un trigal, un potrero y un cerro no son superficies brillantes, y mientras tuvieron el
# especular por defecto el fondo entero se veía lavado.
def mate(m, spec=0.12, rough=None):
    """Baja el lóbulo especular de un material ya armado (y opcionalmente su rugosidad)."""
    for nd in m.node_tree.nodes:
        if nd.bl_idname == "ShaderNodeBsdfPrincipled":
            nd.inputs["Specular IOR Level"].default_value = spec
            if rough is not None:
                nd.inputs["Roughness"].default_value = rough
    return m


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


def pasto_mat(name="PastoBorde"):
    """Pasto y maleza del borde de la era: más verde que el trigo y más apagado, porque es lo
    que queda a la sombra de la casa y al borde del camino."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    oi = n.new("ShaderNodeObjectInfo")
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.055, 0.072, 0.022, 1)
    ramp.color_ramp.elements[1].color = (0.175, 0.150, 0.048, 1)
    l.new(oi.outputs["Random"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.72
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.30, 0.34, 0.10, 1)
    mix = n.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.26
    out = next(nd for nd in n if nd.bl_idname == "ShaderNodeOutputMaterial")
    l.new(b.outputs[0], mix.inputs[1])
    l.new(tr.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs["Surface"])
    return m


def rastrojo_mat(name="Rastrojo"):
    """El suelo de la malla cercana. **No es tierra arada en todas partes**, y ahí estaba uno de
    los errores que hacían que el paisaje pareciera cortarse por la mitad: en un primer intento
    las espigas llegaban hasta los 72 m y de ahí al borde de la malla fina el suelo quedaba
    pintado de tierra desnuda, o sea una franja clara de treinta metros entre el trigal y los
    potreros del fondo. Ahora las espigas llegan al borde (99 m), pero el material igual tiene
    que acompañar: bajo el trigal el suelo es cultivo, no tierra.

    La solución es atar el material al **mismo atributo** que gobierna el esparcido: donde hay
    trigo (`trigo` > 0) el suelo es el cultivo en pie visto desde arriba, y sólo donde el
    atributo es cero —la era pisada, el camino, la huella del tractor— aparece la tierra. Así el
    campo sigue siendo campo hasta donde alcanza la malla y la geometría se puede cortar a los
    72 m sin que se note, que es lo que corresponde: a esa distancia la caña ya es subpíxel.
    """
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
    l.new(surco.outputs["Fac"], mezcla.inputs[6])
    l.new(manchas.outputs["Fac"], mezcla.inputs[7])
    # ---- suelo desnudo: la era, el camino y la huella
    tierra = n.new("ShaderNodeValToRGB")
    tierra.color_ramp.elements[0].color = (0.085, 0.062, 0.038, 1)   # tierra en sombra
    tierra.color_ramp.elements[1].color = (0.30, 0.235, 0.125, 1)    # paja caída
    l.new(mezcla.outputs[2], tierra.inputs["Fac"])
    # ---- cultivo en pie: el mismo tono del trigo, para que empalme con las espigas
    cultivo = n.new("ShaderNodeValToRGB")
    cultivo.color_ramp.elements[0].color = (0.12, 0.0578, 0.0093, 1)
    cultivo.color_ramp.elements[1].color = (0.276, 0.1375, 0.0242, 1)
    l.new(mezcla.outputs[2], cultivo.inputs["Fac"])
    # ---- y el atributo decide cuál se ve dónde
    at = n.new("ShaderNodeAttribute")
    at.attribute_name = "trigo"
    paso = n.new("ShaderNodeMapRange")
    paso.inputs[1].default_value, paso.inputs[2].default_value = 0.04, 0.42
    paso.clamp = True
    l.new(at.outputs["Fac"], paso.inputs[0])
    sel = n.new("ShaderNodeMix")
    sel.data_type = "RGBA"
    l.new(paso.outputs[0], sel.inputs[0])
    l.new(tierra.outputs["Color"], sel.inputs[6])
    l.new(cultivo.outputs["Color"], sel.inputs[7])
    l.new(sel.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    # sin sheen, por lo mismo que en campo_lejos_mat: en un plano visto de canto se dispara
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    l.new(surco.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def campo_lejos_mat(name="CampoLejos"):
    """Los potreros vecinos, de 100 m a 700 m. Es el truco que hace posible la escena: ahí ya no
    hay espigas, hay un material que imita el campo visto de lejos.

    Y no es un paño liso de color trigo: el valle central es un **mosaico de potreros**, cada uno
    con su cultivo y su grado de madurez, separados por cercos. Un solo tono hasta el horizonte
    es lo que hacía que el paisaje se leyera como una alfombra y no como campo. Los paños salen
    de un ruido Voronoi —celdas, que es la forma que tienen los potreros— y cada celda saca su
    tono de una rampa que va del rastrojo cortado al trigo maduro y a un par de potreros todavía
    verdes.
    """
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    # ---- celdas: los potreros
    vor = n.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.0075          # celdas de ~130 m
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    # cada potrero elige su tono; el color del valle va de la tierra arada al trigo maduro
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    e = ramp.color_ramp.elements
    # Los colores de acá están **por debajo** del albedo físico del trigo maduro, a propósito.
    # Un plano horizontal al atardecer lo ilumina casi sólo el cielo (el sol a 9° le llega con
    # cos 81° = 0,16), así que sale lavado: medido daba (140, 133, 109) contra (122, 96, 50) del
    # trigo instanciado, y el campo lejano se leía gris al lado del cercano. El trigal de verdad
    # se ve dorado porque la caña es **vertical** y se auto-sombrea, y eso un plano no lo puede
    # reproducir. Los factores (0,80 0,55 0,31) salieron de despejar la medida.
    e[0].position, e[0].color = 0.0, (0.084, 0.044, 0.0139, 1)     # recién arado
    e[1].position, e[1].color = 0.18, (0.184, 0.0963, 0.0192, 1)    # rastrojo
    for pos, col in ((0.36, (0.264, 0.1348, 0.0248, 1)),            # trigo a medio madurar
                     (0.54, (0.150, 0.146, 0.031, 1)),              # avena todavía verdosa
                     (0.70, (0.24, 0.1199, 0.0211, 1)),
                     (0.86, (0.078, 0.098, 0.026, 1))):             # potrero verde, alfalfa
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(vor.outputs["Color"], ramp.inputs["Fac"])
    # ---- dentro de cada potrero, los surcos de la siembra
    esc = n.new("ShaderNodeMapping")
    esc.inputs["Scale"].default_value = (0.09, 2.4, 1.0)
    l.new(tc.outputs["Object"], esc.inputs["Vector"])
    raya = n.new("ShaderNodeTexNoise")
    raya.inputs["Scale"].default_value = 2.6
    raya.inputs["Detail"].default_value = 8.0
    raya.inputs["Roughness"].default_value = 0.62
    l.new(esc.outputs["Vector"], raya.inputs["Vector"])
    surcos = n.new("ShaderNodeMix")
    surcos.data_type = "RGBA"
    surcos.blend_type = "OVERLAY"
    surcos.inputs[0].default_value = 0.30
    l.new(ramp.outputs["Color"], surcos.inputs[6])
    l.new(raya.outputs["Color"], surcos.inputs[7])
    # ---- los cercos entre potreros: la línea oscura del borde de la celda
    vd = n.new("ShaderNodeTexVoronoi")
    vd.feature = "DISTANCE_TO_EDGE"
    vd.inputs["Scale"].default_value = 0.0075
    l.new(tc.outputs["Object"], vd.inputs["Vector"])
    borde = n.new("ShaderNodeMapRange")
    borde.inputs[1].default_value, borde.inputs[2].default_value = 0.0, 0.035
    borde.inputs[3].default_value, borde.inputs[4].default_value = 1.0, 0.0
    borde.clamp = True
    l.new(vd.outputs["Distance"], borde.inputs[0])
    cerco_c = n.new("ShaderNodeMix")
    cerco_c.data_type = "RGBA"
    cerco_c.inputs[7].default_value = (0.055, 0.070, 0.030, 1)    # la mata del cerco, verde oscuro
    l.new(borde.outputs[0], cerco_c.inputs[0])
    l.new(surcos.outputs[2], cerco_c.inputs[6])
    l.new(cerco_c.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    # **Sin sheen.** La idea era imitar el brillo ancho que devuelve un trigal hacia el sol,
    # pero el lóbulo de sheen crece con el ángulo rasante y este plano se ve siempre rasante
    # (es el suelo hasta el horizonte): se disparaba y terminaba mandando por encima del color
    # base. Se notó al medir: bajando el albedo a la mitad el píxel apenas se movía de (140,
    # 133, 109) a (135, 127, 103), porque lo que se veía no era el color del campo sino el
    # sheen. Y como el sheen no multiplica al color base, lo que dejaba era un velo pálido
    # parejo: exactamente el "paisaje cortado" que había que arreglar.
    b.inputs["Sheen Weight"].default_value = 0.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    l.new(raya.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def cerros_mat(name="Cerros"):
    """Los cerros y la cordillera, de 700 m para afuera. Lo que importa acá no es el detalle
    —queda todo bajo la bruma— sino que **cambie con la altura**: potrero seco abajo, bosque
    oscuro en la ladera, roca arriba y nieve en las cumbres de la cordillera. Un cerro de un
    solo color se lee como un telón pintado."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["Position"], sep.inputs[0])
    # ruido para que la línea entre pisos no sea una curva de nivel perfecta
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.004
    nz.inputs["Detail"].default_value = 6.0
    l.new(geo.outputs["Position"], nz.inputs["Vector"])
    sube = n.new("ShaderNodeMath")
    sube.operation = "MULTIPLY_ADD"
    sube.inputs[1].default_value = 240.0
    sube.inputs[2].default_value = -60.0
    l.new(nz.outputs["Fac"], sube.inputs[0])
    alt = n.new("ShaderNodeMath")
    alt.operation = "ADD"
    l.new(sep.outputs["Z"], alt.inputs[0])
    l.new(sube.outputs[0], alt.inputs[1])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.0, 2600.0
    mr.clamp = True
    l.new(alt.outputs[0], mr.inputs[0])
    ramp = n.new("ShaderNodeValToRGB")
    er = ramp.color_ramp.elements
    er[0].position, er[0].color = 0.0, (0.180, 0.096, 0.022, 1)    # potrero seco al pie
    er[1].position, er[1].color = 1.0, (0.80, 0.82, 0.86, 1)       # nieve en la cumbre
    for pos, col in ((0.07, (0.085, 0.100, 0.048, 1)),             # bosque
                     (0.22, (0.052, 0.068, 0.038, 1)),             # bosque cerrado
                     (0.42, (0.075, 0.068, 0.062, 1)),             # roca oscura
                     (0.68, (0.135, 0.125, 0.118, 1)),             # roca y pedregal
                     (0.88, (0.42, 0.43, 0.46, 1))):               # la primera nieve, en parches
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(mr.outputs[0], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    return m


# Nota sobre el nivel especular, que costó varios cuadros de prueba: el Principled viene con
# `Specular IOR Level` en 0,5, y sobre una superficie **oscura y mate** ese lóbulo se come al
# color base. Con el sol bajo de esta escena, el revestimiento carbón (albedo 2 %) renderizaba
# en sRGB (111, 102, 88) —crema— y bajarle el albedo a la mitad no lo movía, porque lo que se
# veía no era el color sino el reflejo. Con rugosidad 0,86 y especular 0,10 cae en (42, 34, 27),
# que es el carbón medido en las fotos de Neorigen. Lo mismo valía para el suelo y los cerros:
# un trigal, un potrero y un cerro no son superficies brillantes, y mientras tuvieron el
# especular por defecto el fondo entero se veía lavado.
def mate(m, spec=0.12, rough=None):
    """Baja el lóbulo especular de un material ya armado (y opcionalmente su rugosidad)."""
    for nd in m.node_tree.nodes:
        if nd.bl_idname == "ShaderNodeBsdfPrincipled":
            nd.inputs["Specular IOR Level"].default_value = spec
            if rough is not None:
                nd.inputs["Roughness"].default_value = rough
    return m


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


def pasto_mat(name="PastoBorde"):
    """Pasto y maleza del borde de la era: más verde que el trigo y más apagado, porque es lo
    que queda a la sombra de la casa y al borde del camino."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    oi = n.new("ShaderNodeObjectInfo")
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.055, 0.072, 0.022, 1)
    ramp.color_ramp.elements[1].color = (0.175, 0.150, 0.048, 1)
    l.new(oi.outputs["Random"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.72
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.30, 0.34, 0.10, 1)
    mix = n.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.26
    out = next(nd for nd in n if nd.bl_idname == "ShaderNodeOutputMaterial")
    l.new(b.outputs[0], mix.inputs[1])
    l.new(tr.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs["Surface"])
    return m


def rastrojo_mat(name="Rastrojo"):
    """El suelo de la malla cercana. **No es tierra arada en todas partes**, y ahí estaba uno de
    los errores que hacían que el paisaje pareciera cortarse por la mitad: en un primer intento
    las espigas llegaban hasta los 72 m y de ahí al borde de la malla fina el suelo quedaba
    pintado de tierra desnuda, o sea una franja clara de treinta metros entre el trigal y los
    potreros del fondo. Ahora las espigas llegan al borde (99 m), pero el material igual tiene
    que acompañar: bajo el trigal el suelo es cultivo, no tierra.

    La solución es atar el material al **mismo atributo** que gobierna el esparcido: donde hay
    trigo (`trigo` > 0) el suelo es el cultivo en pie visto desde arriba, y sólo donde el
    atributo es cero —la era pisada, el camino, la huella del tractor— aparece la tierra. Así el
    campo sigue siendo campo hasta donde alcanza la malla y la geometría se puede cortar a los
    72 m sin que se note, que es lo que corresponde: a esa distancia la caña ya es subpíxel.
    """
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
    l.new(surco.outputs["Fac"], mezcla.inputs[6])
    l.new(manchas.outputs["Fac"], mezcla.inputs[7])
    # ---- suelo desnudo: la era, el camino y la huella
    tierra = n.new("ShaderNodeValToRGB")
    tierra.color_ramp.elements[0].color = (0.085, 0.062, 0.038, 1)   # tierra en sombra
    tierra.color_ramp.elements[1].color = (0.30, 0.235, 0.125, 1)    # paja caída
    l.new(mezcla.outputs[2], tierra.inputs["Fac"])
    # ---- cultivo en pie: el mismo tono del trigo, para que empalme con las espigas
    cultivo = n.new("ShaderNodeValToRGB")
    cultivo.color_ramp.elements[0].color = (0.12, 0.0578, 0.0093, 1)
    cultivo.color_ramp.elements[1].color = (0.276, 0.1375, 0.0242, 1)
    l.new(mezcla.outputs[2], cultivo.inputs["Fac"])
    # ---- y el atributo decide cuál se ve dónde
    at = n.new("ShaderNodeAttribute")
    at.attribute_name = "trigo"
    paso = n.new("ShaderNodeMapRange")
    paso.inputs[1].default_value, paso.inputs[2].default_value = 0.04, 0.42
    paso.clamp = True
    l.new(at.outputs["Fac"], paso.inputs[0])
    sel = n.new("ShaderNodeMix")
    sel.data_type = "RGBA"
    l.new(paso.outputs[0], sel.inputs[0])
    l.new(tierra.outputs["Color"], sel.inputs[6])
    l.new(cultivo.outputs["Color"], sel.inputs[7])
    l.new(sel.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
    # sin sheen, por lo mismo que en campo_lejos_mat: en un plano visto de canto se dispara
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    l.new(surco.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def campo_lejos_mat(name="CampoLejos"):
    """Los potreros vecinos, de 100 m a 700 m. Es el truco que hace posible la escena: ahí ya no
    hay espigas, hay un material que imita el campo visto de lejos.

    Y no es un paño liso de color trigo: el valle central es un **mosaico de potreros**, cada uno
    con su cultivo y su grado de madurez, separados por cercos. Un solo tono hasta el horizonte
    es lo que hacía que el paisaje se leyera como una alfombra y no como campo. Los paños salen
    de un ruido Voronoi —celdas, que es la forma que tienen los potreros— y cada celda saca su
    tono de una rampa que va del rastrojo cortado al trigo maduro y a un par de potreros todavía
    verdes.
    """
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    # ---- celdas: los potreros
    vor = n.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.0075          # celdas de ~130 m
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    # cada potrero elige su tono; el color del valle va de la tierra arada al trigo maduro
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    e = ramp.color_ramp.elements
    # Los colores de acá están **por debajo** del albedo físico del trigo maduro, a propósito.
    # Un plano horizontal al atardecer lo ilumina casi sólo el cielo (el sol a 9° le llega con
    # cos 81° = 0,16), así que sale lavado: medido daba (140, 133, 109) contra (122, 96, 50) del
    # trigo instanciado, y el campo lejano se leía gris al lado del cercano. El trigal de verdad
    # se ve dorado porque la caña es **vertical** y se auto-sombrea, y eso un plano no lo puede
    # reproducir. Los factores (0,80 0,55 0,31) salieron de despejar la medida.
    e[0].position, e[0].color = 0.0, (0.084, 0.044, 0.0139, 1)     # recién arado
    e[1].position, e[1].color = 0.18, (0.184, 0.0963, 0.0192, 1)    # rastrojo
    for pos, col in ((0.36, (0.264, 0.1348, 0.0248, 1)),            # trigo a medio madurar
                     (0.54, (0.150, 0.146, 0.031, 1)),              # avena todavía verdosa
                     (0.70, (0.24, 0.1199, 0.0211, 1)),
                     (0.86, (0.078, 0.098, 0.026, 1))):             # potrero verde, alfalfa
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(vor.outputs["Color"], ramp.inputs["Fac"])
    # ---- dentro de cada potrero, los surcos de la siembra
    esc = n.new("ShaderNodeMapping")
    esc.inputs["Scale"].default_value = (0.09, 2.4, 1.0)
    l.new(tc.outputs["Object"], esc.inputs["Vector"])
    raya = n.new("ShaderNodeTexNoise")
    raya.inputs["Scale"].default_value = 2.6
    raya.inputs["Detail"].default_value = 8.0
    raya.inputs["Roughness"].default_value = 0.62
    l.new(esc.outputs["Vector"], raya.inputs["Vector"])
    surcos = n.new("ShaderNodeMix")
    surcos.data_type = "RGBA"
    surcos.blend_type = "OVERLAY"
    surcos.inputs[0].default_value = 0.30
    l.new(ramp.outputs["Color"], surcos.inputs[6])
    l.new(raya.outputs["Color"], surcos.inputs[7])
    # ---- los cercos entre potreros: la línea oscura del borde de la celda
    vd = n.new("ShaderNodeTexVoronoi")
    vd.feature = "DISTANCE_TO_EDGE"
    vd.inputs["Scale"].default_value = 0.0075
    l.new(tc.outputs["Object"], vd.inputs["Vector"])
    borde = n.new("ShaderNodeMapRange")
    borde.inputs[1].default_value, borde.inputs[2].default_value = 0.0, 0.035
    borde.inputs[3].default_value, borde.inputs[4].default_value = 1.0, 0.0
    borde.clamp = True
    l.new(vd.outputs["Distance"], borde.inputs[0])
    cerco_c = n.new("ShaderNodeMix")
    cerco_c.data_type = "RGBA"
    cerco_c.inputs[7].default_value = (0.055, 0.070, 0.030, 1)    # la mata del cerco, verde oscuro
    l.new(borde.outputs[0], cerco_c.inputs[0])
    l.new(surcos.outputs[2], cerco_c.inputs[6])
    l.new(cerco_c.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    # **Sin sheen.** La idea era imitar el brillo ancho que devuelve un trigal hacia el sol,
    # pero el lóbulo de sheen crece con el ángulo rasante y este plano se ve siempre rasante
    # (es el suelo hasta el horizonte): se disparaba y terminaba mandando por encima del color
    # base. Se notó al medir: bajando el albedo a la mitad el píxel apenas se movía de (140,
    # 133, 109) a (135, 127, 103), porque lo que se veía no era el color del campo sino el
    # sheen. Y como el sheen no multiplica al color base, lo que dejaba era un velo pálido
    # parejo: exactamente el "paisaje cortado" que había que arreglar.
    b.inputs["Sheen Weight"].default_value = 0.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    l.new(raya.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def cerros_mat(name="Cerros"):
    """Los cerros y la cordillera, de 700 m para afuera. Lo que importa acá no es el detalle
    —queda todo bajo la bruma— sino que **cambie con la altura**: potrero seco abajo, bosque
    oscuro en la ladera, roca arriba y nieve en las cumbres de la cordillera. Un cerro de un
    solo color se lee como un telón pintado."""
    m, n, l = new_mat(name)
    b = n["Principled BSDF"]
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(geo.outputs["Position"], sep.inputs[0])
    # ruido para que la línea entre pisos no sea una curva de nivel perfecta
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.004
    nz.inputs["Detail"].default_value = 6.0
    l.new(geo.outputs["Position"], nz.inputs["Vector"])
    sube = n.new("ShaderNodeMath")
    sube.operation = "MULTIPLY_ADD"
    sube.inputs[1].default_value = 240.0
    sube.inputs[2].default_value = -60.0
    l.new(nz.outputs["Fac"], sube.inputs[0])
    alt = n.new("ShaderNodeMath")
    alt.operation = "ADD"
    l.new(sep.outputs["Z"], alt.inputs[0])
    l.new(sube.outputs[0], alt.inputs[1])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.0, 2600.0
    mr.clamp = True
    l.new(alt.outputs[0], mr.inputs[0])
    ramp = n.new("ShaderNodeValToRGB")
    er = ramp.color_ramp.elements
    er[0].position, er[0].color = 0.0, (0.180, 0.096, 0.022, 1)    # potrero seco al pie
    er[1].position, er[1].color = 1.0, (0.80, 0.82, 0.86, 1)       # nieve en la cumbre
    for pos, col in ((0.07, (0.085, 0.100, 0.048, 1)),             # bosque
                     (0.22, (0.052, 0.068, 0.038, 1)),             # bosque cerrado
                     (0.42, (0.075, 0.068, 0.062, 1)),             # roca oscura
                     (0.68, (0.135, 0.125, 0.118, 1)),             # roca y pedregal
                     (0.88, (0.42, 0.43, 0.46, 1))):               # la primera nieve, en parches
        ne = ramp.color_ramp.elements.new(pos)
        ne.color = col
    l.new(mr.outputs[0], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.88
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


def mata_pasto(name, mat, hojas=26, r=0.14, h=(0.10, 0.30)):
    """Mata de pasto corto y maleza del borde: hojas finas y curvas, mucho más baja que el
    trigo. Es lo que va entre la tierra pisada de la era y el trigal, y lo que hace que la casa
    se vea posada en el campo y no plantada en un redondel pelado."""
    verts, faces = [], []
    for _ in range(hojas):
        a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, r)
        x, y = rr * math.cos(a), rr * math.sin(a)
        hh = random.uniform(*h)
        la = random.uniform(0, 2 * math.pi)
        dx, dy = math.cos(la), math.sin(la)
        px, py = -dy * 0.0035, dx * 0.0035
        lean = random.uniform(0.25, 0.8) * hh
        j = len(verts)
        verts += [(x - px, y - py, 0.0), (x + px, y + py, 0.0),
                  (x + dx * lean * 0.4 + px * 0.7, y + dy * lean * 0.4 + py * 0.7, hh * 0.62),
                  (x + dx * lean * 0.4 - px * 0.7, y + dy * lean * 0.4 - py * 0.7, hh * 0.62),
                  (x + dx * lean, y + dy * lean, hh)]
        faces += [(j, j + 1, j + 2, j + 3), (j + 3, j + 2, j + 4)]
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


def _seg_d(x, y, a, b):
    """Distancia de un punto al segmento a-b, en planta."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = x - a[0], y - a[1]
    ll = vx * vx + vy * vy
    t = 0.0 if ll < 1e-9 else max(0.0, min(1.0, (wx * vx + wy * vy) / ll))
    return math.hypot(x - (a[0] + vx * t), y - (a[1] + vy * t))


# La entrada: del portón al porche, con la explanada de ripio donde se estaciona. Es lo que más
# dice que alguien vive acá —una casa sin acceso se lee como una maqueta puesta en el potrero—,
# y de paso le da al cuadro una línea que lleva el ojo hasta la puerta.
ENTRADA = [(HC.x + 4.5, D + 48.0), (HC.x + 5.5, D + 22.0), (HC.x + 9.0, D + 9.0),
           (HC.x + 7.0, D + 3.2)]
APRON = (HC.x + 1.0, D + 2.0, 9.5, 6.0)      # explanada: centro x, centro y, ancho, fondo


def entrada_d(x, y):
    """Distancia a la entrada de ripio (0 adentro): el camino del portón a la casa más la
    explanada donde se deja el auto."""
    d = min(_seg_d(x, y, a, b) for a, b in zip(ENTRADA, ENTRADA[1:])) - 1.7
    ax, ay, aw, ah = APRON
    da = math.hypot(max(0.0, abs(x - ax) - aw / 2), max(0.0, abs(y - ay) - ah / 2))
    return min(d, da)


# Huerta: cuatro hileras de frutales al oriente de la casa, sobre suelo despejado. Sin despejar
# el suelo los frutales quedaban brotando del trigal, que no es como se planta una huerta.
HUERTA = (HC.x + 38.0, HC.y + 2.0, 24.0, 32.0)


def huerta_d(x, y):
    hx, hy, hw, hh = HUERTA
    return math.hypot(max(0.0, abs(x - hx) - hw / 2), max(0.0, abs(y - hy) - hh / 2))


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


def lomaje(x, y):
    """Ondulación del valle, sin los cerros ni la cordillera. Es la parte que vale cerca."""
    h = 1.7 * noise.noise(Vector((x / 115.0, y / 115.0, 0.0)))
    h += 0.75 * noise.noise(Vector((x / 46.0, y / 46.0, 7.0)))
    h += 0.22 * noise.noise(Vector((x / 15.0, y / 15.0, 3.0)))
    return h


def relieve_lejano(x, y):
    """Lo que cierra el horizonte. Sin esto el campo se acaba en el aire a unos cientos de
    metros y el paisaje se ve cortado, que es justo lo que no puede pasar en una toma de dron
    que gira 360°.

    Es **campo**, no montaña: lomas de secano cultivadas, con los potreros subiendo por las
    laderas y cortinas de álamos en los deslindes. Hubo una versión con cordillera alta al
    fondo y estaba mal leída: ponía a la casa en un paisaje de montaña y, además, un cordón
    así deja a la casa "en medio de la nada" en vez de en un campo trabajado. Ahora el cordón
    más lejano llega a unos 200 m sobre el valle —lomas de verdad, de las que se cultivan
    hasta arriba— y lo que llena el cuadro es el parcelado.

    **El sector del sol va abierto.** Con el sol a 9° de elevación, cualquier cerro de más de
    150 m a dos kilómetros le tapa la luz: en un intento se levantó relieve justo en la
    dirección del sol y la escena entera quedó en sombra, con el trigal verde oliva en vez de
    dorado. Así que el relieve se modula por el ángulo respecto del sol: bajo hacia donde el
    sol se pone —el valle se abre al poniente, que es lo que pasa de verdad— y algo más alto
    en el lado opuesto.
    """
    dx, dy = x - HC.x, y - HC.y
    r = math.hypot(dx, dy)
    if r < 1.0:
        return 0.0
    ux, uy = math.sin(math.radians(SUN_AZ)), math.cos(math.radians(SUN_AZ))
    hacia_sol = (dx * ux + dy * uy) / r          # +1 en la dirección del sol, -1 en la opuesta
    abierto = max(0.0, min(1.0, (hacia_sol + 0.10) / 0.75))    # 1 en el sector del sol
    tapa = 1.0 - abierto
    h = 0.0
    # Ondulación del valle desde los 300 m. El valle central no es una mesa: tiene lomas suaves
    # que esconden y descubren potreros, y son ellas las que dan profundidad al parcelado.
    sube = max(0.0, min(1.0, (r - 300.0) / 600.0))
    h += sube * (16.0 + 13.0 * noise.noise(Vector((x / 430.0, y / 430.0, 11.0)))) * (0.45 + 0.55 * tapa)
    # Lomas de secano a 1-2,5 km, con el cultivo subiendo por la ladera. Son el telón de fondo
    # real de un campo chileno: nada de roca ni de nieve.
    k2 = max(0.0, min(1.0, (r - 900.0) / 1400.0))
    perfil = (1.00 * noise.noise(Vector((x / 1100.0, y / 1100.0, 23.0)))
              + 0.45 * noise.noise(Vector((x / 430.0, y / 430.0, 43.0))))
    h += k2 * (55.0 + 45.0 * perfil) * (0.30 + 0.70 * tapa)
    # Y el cordón más lejano, el que cierra el horizonte. Bajo a propósito: a 4 km, 200 m de
    # loma dan unos 3° de altura en pantalla, que es una línea de cerros de campo. Con los
    # 1500 m que tenía antes daban 20° y era una pared alpina.
    lejos = max(0.0, min(1.0, (r - 2600.0) / 2600.0))
    cordon = (1.00 * noise.noise(Vector((x / 1700.0, y / 1700.0, 31.0)))
              + 0.50 * noise.noise(Vector((x / 640.0, y / 640.0, 57.0))))
    h += (lejos ** 1.3) * (0.35 + 0.65 * tapa) * (185.0 + 130.0 * cordon)
    return h


def terrain_h(x, y):
    """Lomaje suave de secano, más el relieve que cierra el horizonte. El campo no es plano:
    tiene que haber una loma detrás que recorte el trigal contra el cielo, porque es ahí —en el
    borde de arriba— donde el sol bajo enciende las espigas y se lee la masa del trigal."""
    h = lomaje(x, y)
    # loma cercana al fondo (+Y), detrás de la casa, a media altura
    h += 7.0 * max(0.0, min(1.0, (y - HC.y - 50.0) / 110.0)) ** 1.6
    h += relieve_lejano(x, y)
    # la casa se posa en una terraza plana: el terreno se aplana bajo ella y alrededor
    k = max(0.0, min(1.0, (era_d(x, y) - ERA) / 11.0))
    return h * k


def suelo(x, y):
    """Altura del suelo **visible** en un punto, que no siempre es `terrain_h`.

    Las mallas media y lejana van hundidas unos centímetros para que en el borde gane siempre la
    fina (ver `build_landscape`). Un objeto plantado con `terrain_h` queda entonces flotando
    sobre ellas: poco, pero lo justo para que un árbol o un poste se vea apoyado **encima** del
    terreno en vez de clavado en él. Todo lo que se planta en el paisaje usa esta función.
    """
    h = terrain_h(x, y)
    if abs(x - HC.x) < FINA and abs(y - HC.y) < FINA:
        return h
    if abs(x - HC.x) < MEDIA and abs(y - HC.y) < MEDIA:
        return h - 0.15
    return h - 0.45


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
      orilla  -> el pastizal del borde: donde no hay trigo pero tampoco es tierra pisada. Es la
                 franja que en las fotos de Neorigen llega hasta el deck; sin ella la casa queda
                 parada en un redondel de tierra desnuda y se ve plantada, no posada.
    """
    tr, orl = [], []
    for v in g.data.vertices:
        x, y = v.co.x, v.co.y
        w = 1.0
        w *= max(0.0, min(1.0, (era_d(x, y) - ERA) / 3.5))          # era pisada
        w *= max(0.0, min(1.0, (camino_d(x, y)) / 1.8))             # camino de acceso
        w *= max(0.0, min(1.0, (huella_d(x, y)) / 0.9))             # rodadas del tractor
        w *= max(0.0, min(1.0, (entrada_d(x, y)) / 1.5))            # entrada y explanada
        w *= max(0.0, min(1.0, (huerta_d(x, y)) / 2.0))             # huerta
        # manchones: el trigal no es parejo, hay zonas más ralas (ruido grande y chico)
        w *= 0.55 + 0.45 * max(0.0, min(1.0, 0.5 + 1.4 * noise.noise(Vector((x / 34.0, y / 34.0, 11.0)))))
        w *= 0.75 + 0.25 * max(0.0, min(1.0, 0.5 + 1.2 * noise.noise(Vector((x / 7.0, y / 7.0, 19.0)))))
        r = math.hypot(x - HC.x, y - HC.y)
        w *= max(0.0, min(1.0, (TRIGAL - r) / 12.0))                # se acaba el campo sembrado
        w = max(0.0, min(1.0, w))
        tr.append(w)
        # el pastizal crece donde el trigo ralea pero el suelo no está pisado: el canto de la
        # era, los bordes del camino y de la huella. Cero sobre la tierra batida y cero dentro
        # del trigal.
        pisado = max(0.0, min(1.0, (era_d(x, y) - ERA + 2.2) / 2.6))
        pisado *= max(0.0, min(1.0, (camino_d(x, y) + 0.9) / 1.2))
        pisado *= max(0.0, min(1.0, (huella_d(x, y) + 0.6) / 0.8))
        pisado *= max(0.0, min(1.0, (entrada_d(x, y) + 0.3) / 1.0))   # el ripio va pelado
        cerca_casa = max(0.0, min(1.0, (52.0 - math.hypot(x - HC.x, y - HC.y)) / 14.0))
        g_huerta = 1.0 if huerta_d(x, y) > 0.5 else 1.0               # bajo los frutales sí hay pasto
        orl.append(max(0.0, min(1.0, pisado * (1.0 - w) * cerca_casa * g_huerta)))
    a = g.data.attributes.new("trigo", "FLOAT", "POINT")
    a.data.foreach_set("value", tr)
    b = g.data.attributes.new("orilla", "FLOAT", "POINT")
    b.data.foreach_set("value", orl)


FINA = 100.0        # media anchura de la malla fina (la que lleva el trigo instanciado)
MEDIA = 2000.0      # media anchura de la malla media (los potreros vecinos)


def build_landscape(M):
    """Tres mallas, cada una con el paso que le corresponde a su distancia:

      cerca   ±100 m, paso 1 m    el trigal instanciado y la era
      media   ±2 km, paso 9 m     los potreros vecinos, donde todavía se lee el parcelado
      lejos   ±7 km, paso 90 m    las lomas del fondo, que cierran el horizonte

    Las tres se hacen **con un hueco** del tamaño de la siguiente hacia adentro, y los bordes
    caen en la misma línea, así que las alturas calzan: todas muestrean `terrain_h` en los
    mismos puntos del borde. Cada una queda un pelo más abajo que la de adentro, para que si el
    borde no cierra perfecto gane siempre la más fina y no se vea una costura levantada.

    La malla de 7 km es la que arregla lo que se veía antes: con el terreno acabándose a 600 m,
    el paisaje se cortaba en el aire y el dron, al girar, mostraba el vacío detrás. Y la media
    llega a **2 km**, no a 700 m, porque lo que tiene que llenar el cuadro es el parcelado del
    valle: con la malla de potreros acabándose a 700 m, de ahí para afuera quedaba terreno de
    lomas y el campo se leía como un descampado.
    """
    cerca = grid("TerrenoCerca", HC.x - FINA, HC.x + FINA, HC.y - FINA, HC.y + FINA,
                 1.0, M["rastrojo"])
    atributos_campo(cerca)
    media = grid("TerrenoMedio", HC.x - MEDIA, HC.x + MEDIA, HC.y - MEDIA, HC.y + MEDIA, 9.0,
                 M["campolejos"],
                 skip=lambda x, y: abs(x - HC.x) < FINA and abs(y - HC.y) < FINA)
    media.location.z = -0.15
    lejos = grid("TerrenoLejos", HC.x - 7000, HC.x + 7000, HC.y - 7000, HC.y + 7000, 90.0,
                 M["cerros"],
                 skip=lambda x, y: abs(x - HC.x) < MEDIA and abs(y - HC.y) < MEDIA)
    lejos.location.z = -0.45
    return cerca, media, lejos


def build_trigal(M, cerca):
    """El trigal, en tres bandas de detalle sobre la misma malla.

    Un trigal de verdad son ~250 cañas/m2. A 62 m de radio eso serían 3.000 millones de cañas:
    no hay máquina. Lo que se hace es graduar el detalle con la distancia a la casa, que es
    donde está la cámara casi todo el recorrido:

      0-16 m   espigas sueltas, 190/m2      -> se ven caña por caña
      11-42 m  matas de 14 cañas, 11/m2      -> 154 cañas/m2: empalma con la banda de cerca
      36-99 m  matas de 34 cañas, 5/m2       -> 170 cañas/m2, ya sólo silueta
      99 m +   el material campo_lejos_mat   -> sin geometría

    Las densidades están puestas para que las tres bandas den **la misma cantidad de cañas por
    metro cuadrado** (~150-190). El primer intento les puso 190, 154 y 57: el trigal se raleaba
    con la distancia y a media altura del cuadro se veía dónde terminaba.

    La banda de lejos llega hasta el borde mismo de la malla fina (99 de 100 m). En un primer
    intento se cortaba a los 72 m, con el argumento de que a esa distancia la caña ya es
    subpíxel —y es cierto—, pero dejaba una franja de treinta metros de suelo desnudo entre el
    trigal y los potreros del fondo, y esa franja clara era justo lo que hacía ver el paisaje
    cortado. Las instancias de lejos son baratas, así que sale más a cuenta estirarlas que
    pelear con el material.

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
    pastos = guardar([mata_pasto("MataBorde%d" % k, M["pastoBorde"],
                                 h=(0.10, 0.34) if k % 2 else (0.07, 0.22)) for k in range(4)])
    matas = guardar([mata_trigo("MataTrigo%d" % k, M["trigo"] if k % 5 else M["trigoSeco"],
                                n=14, r=0.17) for k in range(5)])
    matonas = guardar([mata_trigo("MatonaTrigo%d" % k, M["trigo"], n=34, r=0.42)
                       for k in range(3)])
    tc.hide_render = tc.hide_viewport = True
    cols = {}
    for nom, objs in (("Espigas", sueltas), ("Matas", matas), ("Matonas", matonas),
                      ("Borde", pastos)):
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
              vel=5.5, attr="trigo"):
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
        na.inputs["Name"].default_value = attr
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
    banda(cols["Matonas"], 5.0, 0.38, 36.0, 99.0, 16.0, 23, esc=(1.0, 1.45), fuerza=1.25,
          vescala=0.035, vel=7.0)
    # el pastizal del borde de la era: va sobre el atributo 'orilla', no sobre 'trigo', y se
    # mueve menos con el viento porque es pasto corto y no una caña de un metro
    banda(cols["Borde"], 36.0, 0.13, 0.0, 58.0, 10.0, 31, esc=(0.8, 1.35), fuerza=0.45,
          vescala=0.10, vel=4.0, attr="orilla")
    Lk.new(join.outputs[0], go.inputs[0])
    cerca.modifiers.new("Trigal", "NODES").node_group = ng
    return ng


# ---------------------------------------------------------------- contexto de campo
def _mata_pie(verts, faces, r=0.75, n=34, h=(0.12, 0.42)):
    """Matorral al pie de un árbol, agregado a las listas que recibe.

    Es lo que hace que el árbol **toque el suelo**. Un tronco que sale de un plano liso se ve
    pegado encima del terreno aunque la altura esté exacta: falta la transición. En el campo
    siempre hay pasto alto y malezas que la máquina no corta justo contra el tronco, y esa mata
    es la que da el contacto. Va dentro de la malla del árbol, así que viaja con cada copia y
    sirve a cualquier distancia, sin un sistema de esparcido aparte.
    """
    for _ in range(n):
        a = random.uniform(0, 2 * math.pi)
        rr = r * random.uniform(0.25, 1.0) ** 0.5
        x, y = rr * math.cos(a), rr * math.sin(a)
        hh = random.uniform(*h)
        la = random.uniform(0, 2 * math.pi)
        dx, dy = math.cos(la), math.sin(la)
        w = 0.016
        lean = random.uniform(0.2, 0.7) * hh
        j = len(verts)
        verts += [(x - dy * w, y + dx * w, 0.0), (x + dy * w, y - dx * w, 0.0),
                  (x + dx * lean * 0.45, y + dy * lean * 0.45, hh * 0.65),
                  (x + dx * lean, y + dy * lean, hh)]
        faces += [(j, j + 1, j + 2), (j + 1, j + 3, j + 2)]


def _hojas(hv, hf, cx, cy, cz, tam, n=3):
    """Un manojo de hojas: n triángulos chicos cruzados en el mismo punto. Las hojas sueltas y
    grandes se leen como astillas planas; en manojos chicos se leen como follaje."""
    for k in range(n):
        a = random.uniform(0, 2 * math.pi)
        e = random.uniform(-0.5, 0.9)
        dx, dy = math.cos(a), math.sin(a)
        px, py = -dy, dx
        t = tam * random.uniform(0.7, 1.25)
        j = len(hv)
        hv += [(cx - px * t * 0.22, cy - py * t * 0.22, cz),
               (cx + px * t * 0.22, cy + py * t * 0.22, cz + t * 0.12),
               (cx + dx * t, cy + dy * t, cz + t * e)]
        hf.append((j, j + 1, j + 2))


def alamo(name, M, h=15.0, ancho=3.4):
    """Álamo: la vertical del campo chileno. Son los que marcan los deslindes y, acá, lo único
    alto en una escena toda horizontal — por contraste hacen leer lo larga que es la casa.

    Dos cosas que hubo que corregir y que son **la** diferencia entre un árbol y un montón de
    triángulos verdes:

    - **El tamaño de la hoja.** La primera versión repartía 460 triángulos de hasta 2,2 m por
      lado: a 90 m eso son astillas planas con bordes rectos, y la copa se leía como papel
      arrugado. Ahora son manojos de hojas de ~30 cm, que es lo que hace falta para que el
      borde de la copa se vea deshilachado en vez de recortado.
    - **El pie.** El tronco salía de un plano liso y el árbol parecía apoyado encima del
      terreno. Con una mata de pasto al pie, toca.
    """
    verts, faces = [], []
    th = 0.20
    for k in range(6):                       # tronco, hasta bien arriba de la copa
        z = h * k / 5.0
        r = th * (1.0 - 0.80 * k / 5.0)
        a0 = 0.16 * math.sin(k * 1.4)
        verts += [(-r + a0, 0, z), (r + a0, 0, z), (0, -r, z), (0, r, z)]
    for k in range(5):
        a = k * 4
        faces += [(a, a + 1, a + 5, a + 4), (a + 2, a + 3, a + 7, a + 6)]
    tronco = mesh_obj(name, verts, faces, M["corteza"])
    # copa: columna densa de manojos, afinada arriba, que es la forma del álamo
    hv, hf = [], []
    # 1.800 manojos: la densidad hay que medirla por **cobertura de la silueta**, no por
    # cantidad. Con 520 manojos de 30 cm sobre una columna de 3,4 x 13 m el follaje cubría
    # apenas dos veces la silueta y el álamo se veía esquelético, un palo con pelusa. Con 1.800
    # cubre unas seis veces, que es cuando la copa se lee maciza y el borde deshilachado.
    # La densidad se mide por **cobertura de la silueta**, y se mide de verdad: con 1.800
    # manojos la máscara de follaje daba 15.762 px donde la silueta de la hilera ocupa unos
    # 57.000, o sea 28 % de cobertura — se veía el cielo a través de la copa y la hilera leía
    # como un velo gris. Con 3.200 manojos algo más grandes queda sobre el 80 %, que es cuando
    # el álamo se ve macizo contra el cielo y sólo el borde queda deshilachado.
    nm = 3200
    for k in range(nm):
        t = random.uniform(0.0, 1.0) ** 0.88
        z = h * (0.11 + 0.89 * t)
        # perfil columnar: ancho parejo y punta aguda en el último quinto
        perfil = min(1.0, (t / 0.10) ** 0.6) * (1.0 - max(0.0, (t - 0.80) / 0.20) ** 1.5)
        rr = ancho * 0.5 * perfil
        a = random.uniform(0, 2 * math.pi)
        rad = rr * random.uniform(0.15, 1.0) ** 0.45
        _hojas(hv, hf, rad * math.cos(a), rad * math.sin(a), z,
               random.uniform(0.34, 0.58), n=3)
    _mata_pie(hv, hf, r=0.85, n=40)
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
            z = suelo(x, y)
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
                fila.append((x, y, suelo(x, y) + hz * alto / 1.15 - comba))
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
    o.location = (x, y, suelo(x, y) + r)
    o.rotation_euler = (0, 0, rot)
    return o


def galpon(M, x, y, rot, coll, largo=16.0, ancho=8.0, alto=3.6):
    """Galpón de campo: cobertizo de chapa a dos aguas. Va lejos, en un potrero vecino, y es lo
    que cuenta que esto es un campo que se trabaja y no un parque."""
    verts, faces = [], []
    hl, ha = largo / 2, ancho / 2
    cum = alto + 1.5
    # muros
    for sx, sy in ((-hl, -ha), (hl, -ha), (hl, ha), (-hl, ha)):
        verts.append((sx, sy, 0.0))
    for sx, sy in ((-hl, -ha), (hl, -ha), (hl, ha), (-hl, ha)):
        verts.append((sx, sy, alto))
    faces += [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    # dos aguas, con la cumbrera a lo largo
    verts += [(-hl, 0.0, cum), (hl, 0.0, cum)]
    faces += [(4, 5, 9, 8), (6, 7, 8, 9), (4, 8, 7), (5, 6, 9)]
    o = mesh_obj("Galpon", verts, faces, M["galpon"], coll)
    o.location = (x, y, suelo(x, y))
    o.rotation_euler = (0, 0, rot)
    return o


def tendido(M, pts, coll, alto=7.5, paso=42.0):
    """Tendido eléctrico de baja tensión siguiendo el camino: postes de madera y tres hebras.
    Es de las pocas verticales del campo y, sobre todo, **se va achicando hacia el horizonte**:
    es lo que da la profundidad que un trigal plano no tiene por sí solo."""
    verts, faces = [], []
    cab = []
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(d / paso))
        for k in range(n + 1):
            t = k / n
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t
            z = suelo(x, y)
            r = 0.11
            j = len(verts)
            verts += [(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z),
                      (x - r * 0.6, y - r * 0.6, z + alto), (x + r * 0.6, y - r * 0.6, z + alto),
                      (x + r * 0.6, y + r * 0.6, z + alto), (x - r * 0.6, y + r * 0.6, z + alto)]
            faces += [(j, j + 1, j + 5, j + 4), (j + 1, j + 2, j + 6, j + 5),
                      (j + 2, j + 3, j + 7, j + 6), (j + 3, j, j + 4, j + 7)]
            # cruceta
            c = len(verts)
            verts += [(x - 0.9, y - 0.06, z + alto - 0.35), (x + 0.9, y - 0.06, z + alto - 0.35),
                      (x + 0.9, y + 0.06, z + alto - 0.35), (x - 0.9, y + 0.06, z + alto - 0.35)]
            faces.append((c, c + 1, c + 2, c + 3))
            cab.append((x, y, z + alto - 0.35))
    mesh_obj("Postes", verts, faces, M["palo"], coll)
    av, af = [], []
    for p, q in zip(cab, cab[1:]):
        if math.hypot(q[0] - p[0], q[1] - p[1]) > paso * 2:
            continue
        for off in (-0.75, 0.0, 0.75):
            n = 6
            for k in range(n):               # la catenaria, en seis tramos
                t0, t1 = k / n, (k + 1) / n
                def pt(t):
                    comba = 0.55 * math.sin(math.pi * t)
                    return (p[0] + (q[0] - p[0]) * t + off * 0.0,
                            p[1] + (q[1] - p[1]) * t + off,
                            p[2] + (q[2] - p[2]) * t - comba)
                a0, b0 = pt(t0), pt(t1)
                j = len(av)
                av += [(a0[0], a0[1], a0[2] - 0.02), (a0[0], a0[1], a0[2] + 0.02),
                       (b0[0], b0[1], b0[2] + 0.02), (b0[0], b0[1], b0[2] - 0.02)]
                af.append((j, j + 1, j + 2, j + 3))
    mesh_obj("Cables", av, af, M["alambre"], coll)


def porton(M, x, y, coll, ancho=4.2, alto=1.35):
    """Portón de tranquera sobre el camino de acceso: dos pilares y cinco travesaños. Es una
    pieza chica que hace un trabajo grande — marca dónde empieza el predio, y sin ella el
    camino entra al potrero sin que nada diga que la casa tiene dueño."""
    verts, faces = [], []
    z0 = suelo(x, y)
    for sx in (-ancho / 2 - 0.12, ancho / 2 + 0.12):      # pilares
        r = 0.11
        j = len(verts)
        verts += [(x + sx - r, y - r, z0), (x + sx + r, y - r, z0),
                  (x + sx + r, y + r, z0), (x + sx - r, y + r, z0),
                  (x + sx - r, y - r, z0 + alto + 0.35), (x + sx + r, y - r, z0 + alto + 0.35),
                  (x + sx + r, y + r, z0 + alto + 0.35), (x + sx - r, y + r, z0 + alto + 0.35)]
        faces += [(j, j + 1, j + 5, j + 4), (j + 1, j + 2, j + 6, j + 5),
                  (j + 2, j + 3, j + 7, j + 6), (j + 3, j, j + 4, j + 7)]
    for k in range(5):                                     # travesaños
        z = z0 + 0.22 + k * (alto - 0.22) / 4.0
        j = len(verts)
        verts += [(x - ancho / 2, y - 0.04, z - 0.05), (x + ancho / 2, y - 0.04, z - 0.05),
                  (x + ancho / 2, y + 0.04, z - 0.05), (x - ancho / 2, y + 0.04, z - 0.05),
                  (x - ancho / 2, y - 0.04, z + 0.05), (x + ancho / 2, y - 0.04, z + 0.05),
                  (x + ancho / 2, y + 0.04, z + 0.05), (x - ancho / 2, y + 0.04, z + 0.05)]
        faces += [(j, j + 1, j + 5, j + 4), (j + 1, j + 2, j + 6, j + 5),
                  (j + 2, j + 3, j + 7, j + 6), (j + 3, j, j + 4, j + 7)]
    return mesh_obj("Porton", verts, faces, M["palo"], coll)


def estanque(M, x, y, coll, alto=3.4, r=1.05):
    """Estanque de agua sobre su torre de pino. En un campo sin red de agua es lo primero que
    se levanta, y a esta escala es una vertical chica que acompaña a la casa."""
    verts, faces = [], []
    z0 = suelo(x, y)
    for sx, sy in ((-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)):
        p = 0.075
        j = len(verts)
        verts += [(x + sx - p, y + sy - p, z0), (x + sx + p, y + sy - p, z0),
                  (x + sx + p, y + sy + p, z0), (x + sx - p, y + sy + p, z0),
                  (x + sx * 0.72 - p, y + sy * 0.72 - p, z0 + alto),
                  (x + sx * 0.72 + p, y + sy * 0.72 - p, z0 + alto),
                  (x + sx * 0.72 + p, y + sy * 0.72 + p, z0 + alto),
                  (x + sx * 0.72 - p, y + sy * 0.72 + p, z0 + alto)]
        faces += [(j, j + 1, j + 5, j + 4), (j + 1, j + 2, j + 6, j + 5),
                  (j + 2, j + 3, j + 7, j + 6), (j + 3, j, j + 4, j + 7)]
    mesh_obj("TorreEstanque", verts, faces, M["palo"], coll)
    tv, tf = [], []
    n = 16
    for k in range(n):
        a = 2 * math.pi * k / n
        tv += [(x + r * math.cos(a), y + r * math.sin(a), z0 + alto),
               (x + r * math.cos(a), y + r * math.sin(a), z0 + alto + 1.5)]
    for k in range(n):
        a, b = 2 * k, 2 * ((k + 1) % n)
        tf.append((a, b, b + 1, a + 1))
    tf.append(tuple(range(1, 2 * n, 2)))
    o = mesh_obj("Estanque", tv, tf, M["galpon"], coll, smooth=True)
    return o


def lenera(M, x, y, coll, largo=3.2, alto=1.25, fondo=1.0):
    """Leña apilada contra el muro. Detalle mínimo, pero es de las cosas que más dicen que la
    casa está habitada: nadie apila leña en una maqueta."""
    verts, faces = [], []
    z0 = suelo(x, y)
    n = int(largo / 0.22)
    for k in range(n):
        for fila in range(5):
            for f in range(3):
                rr = 0.105
                cx = x + k * 0.22 - largo / 2 + random.uniform(-0.012, 0.012)
                cy = y + f * 0.33 - fondo / 2
                cz = z0 + 0.11 + fila * 0.225 + random.uniform(-0.01, 0.01)
                if fila == 4 and random.random() < 0.35:
                    continue                      # la hilera de arriba va despareja
                j = len(verts)
                for sy in (-0.16, 0.16):
                    for a in range(6):
                        ang = 2 * math.pi * a / 6
                        verts.append((cx + rr * math.cos(ang), cy + sy, cz + rr * math.sin(ang)))
                for a in range(6):
                    b = (a + 1) % 6
                    faces.append((j + a, j + b, j + 6 + b, j + 6 + a))
    return mesh_obj("Lenera", verts, faces, M["lena"], coll)


def arbol_copa(name, M, h=9.0, r=4.0, manojos=2600):
    """Árbol de copa redonda (un espino, un peumo, el nogal del patio). Hace falta uno distinto
    del álamo: el álamo es la vertical del deslinde, pero junto a una casa lo que hay son
    árboles de sombra, y son ellos los que cuentan que alguien vive ahí.

    Mismo criterio que el álamo: manojos de hojas chicos en vez de triángulos grandes, ramas
    que se vean dentro de la copa, y una mata al pie para que el tronco no salga de un plano.
    """
    verts, faces = [], []
    th = 0.20
    for k in range(4):                       # tronco, con una leve curva
        z = h * 0.46 * k / 3.0
        rr = th * (1.0 - 0.40 * k / 3.0)
        a0 = 0.20 * math.sin(k * 1.3)
        verts += [(-rr + a0, 0, z), (rr + a0, 0, z), (0, -rr, z), (0, rr, z)]
    for k in range(3):
        a = k * 4
        faces += [(a, a + 1, a + 5, a + 4), (a + 2, a + 3, a + 7, a + 6)]
    # ramas principales: sin ellas la copa flota sobre el tronco como una bola de algodón
    ramas = []
    for k in range(6):
        a = 2 * math.pi * k / 6 + random.uniform(-0.3, 0.3)
        lr = r * random.uniform(0.55, 0.85)
        bx, by = lr * math.cos(a), lr * math.sin(a)
        bz = h * (0.62 + random.uniform(-0.06, 0.12))
        ramas.append((bx, by, bz))
        w = 0.07
        jj = len(verts)
        verts += [(-w, -w, h * 0.42), (w, w, h * 0.42),
                  (bx - w, by - w, bz), (bx + w, by + w, bz)]
        faces.append((jj, jj + 1, jj + 3, jj + 2))
    tronco = mesh_obj(name, verts, faces, M["corteza"])
    hv, hf = [], []
    for _ in range(manojos):                 # copa: elipsoide achatada, densa en el borde
        u = random.uniform(0, 2 * math.pi)
        v = math.acos(random.uniform(-1, 1))
        rr = r * random.uniform(0.35, 1.0) ** 0.35      # más masa hacia la superficie
        px = rr * math.sin(v) * math.cos(u)
        py = rr * math.sin(v) * math.sin(u)
        pz = h * 0.66 + rr * 0.62 * math.cos(v)
        _hojas(hv, hf, px, py, pz, random.uniform(0.30, 0.52), n=3)
    _mata_pie(hv, hf, r=1.15, n=46, h=(0.14, 0.50))
    copa = mesh_obj(name + "_Copa", hv, hf, M["hojaArbol"])
    return tronco, copa


def casa_vecina(M, x, y, rot, coll, largo=11.0, ancho=7.0, alto=2.9, cumbrera=1.9):
    """Casa de campo del vecino: volumen simple a dos aguas, muros claros y techo de zinc. Va
    lejos, así que no necesita más detalle que la silueta y el contraste muro/techo; lo que
    aporta es **que haya alguien más viviendo en el valle**."""
    hl, ha = largo / 2, ancho / 2
    mv, mf = [], []
    for sx, sy in ((-hl, -ha), (hl, -ha), (hl, ha), (-hl, ha)):
        mv.append((sx, sy, 0.0))
    for sx, sy in ((-hl, -ha), (hl, -ha), (hl, ha), (-hl, ha)):
        mv.append((sx, sy, alto))
    mf += [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mv += [(-hl, 0.0, alto + cumbrera), (hl, 0.0, alto + cumbrera)]
    mf += [(4, 8, 7), (5, 6, 9)]
    muros = mesh_obj("CasaVecina", mv, mf, M["muroVecino"], coll)
    al = 0.55                                 # alero
    tv, tf = [], []
    for sx in (-hl - al, hl + al):
        tv += [(sx, -ha - al, alto - 0.08), (sx, 0.0, alto + cumbrera + 0.06),
               (sx, ha + al, alto - 0.08)]
    tf += [(0, 1, 4, 3), (1, 2, 5, 4)]
    techo = mesh_obj("TechoVecino", tv, tf, M["techo"], coll)
    z = suelo(x, y)
    for o in (muros, techo):
        o.location = (x, y, z)
        o.rotation_euler = (0, 0, rot)
    return muros


def build_vecindad(M, coll, plantar_alamo, hilera):
    """El predio y la vecindad: lo que saca a la casa de "en medio de la nada".

    Una casa sola en un trigal se ve como una maqueta en una alfombra. Lo que la pone en un
    lugar no es más paisaje, es **la huella de que ahí se vive y se trabaja**: el predio tiene
    su cerco y su portón, hay una entrada de ripio que llega hasta la casa, árboles de sombra
    plantados a propósito, una huerta, el estanque de agua y la leña apilada. Y a media
    distancia, el campo del vecino con su casa y sus galpones, que es lo que convierte el
    horizonte en un valle habitado en vez de un descampado.

    Todo va **fuera de los 42 m** donde orbita el dron, salvo lo chico (estanque, leña, huerta),
    para no meterle nada al lente en el arco frontal.
    """
    # ---- árboles de sombra del patio, y la arboleda del fondo del predio
    tron, copa = arbol_copa("Arbol", M)
    for src in (tron, copa):
        for c in list(src.users_collection):
            c.objects.unlink(src)
        src.hide_render = src.hide_viewport = True
    src_coll = bpy.data.collections.new("ArbolSrc")
    bpy.context.scene.collection.children.link(src_coll)
    src_coll.objects.link(tron)
    src_coll.objects.link(copa)
    src_coll.hide_render = src_coll.hide_viewport = True

    def plantar_arbol(x, y, esc=1.0):
        z = suelo(x, y)
        sc_ = esc * random.uniform(0.85, 1.2)
        rz = random.uniform(0, 6.28)
        for src in (tron, copa):
            o = src.copy()
            o.data = src.data
            o.parent = None
            o.hide_render = o.hide_viewport = False
            coll.objects.link(o)
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, rz)
            o.scale = (sc_, sc_, sc_)

    # dos árboles grandes al costado poniente de la casa, fuera de la órbita del dron, y un
    # grupo al fondo del predio. Dan sombra a la casa y, sobre todo, escala.
    plantar_arbol(HC.x - 26.0, HC.y + 6.0, 1.15)
    plantar_arbol(HC.x - 31.0, HC.y + 14.0, 0.95)
    plantar_arbol(HC.x + 46.0, HC.y + 22.0, 1.05)
    for k in range(7):
        plantar_arbol(HC.x - 60 + random.uniform(-10, 10) + k * 4.0,
                      HC.y + 62 + random.uniform(-7, 7), random.uniform(0.75, 1.15))

    # ---- huerta: cuatro hileras de frutales al oriente de la casa, sobre el suelo que
    # `huerta_d` deja despejado de trigo. En hilera y a la misma distancia: una huerta se nota
    # porque está **plantada**, y es de las cosas que más humanizan un campo.
    hx, hy, hw, hh = HUERTA
    for f in range(4):
        for k in range(8):
            plantar_arbol(hx - hw / 2 + 3.5 + f * 5.6 + random.uniform(-0.3, 0.3),
                          hy - hh / 2 + 3.0 + k * 3.7 + random.uniform(-0.3, 0.3), 0.52)

    # ---- el cerco del predio, con el portón sobre el camino de acceso
    # El cerco va **afuera de los 42 m** donde orbita el dron y de los 27 m donde se plantan las
    # cámaras fijas: con el predio chico, el cerco del frente cruzaba entre la cámara y la casa
    # y dejaba un poste suelto en primer plano que se leía como un error.
    cerco(M, [(HC.x - 62, HC.y - 56), (HC.x + 74, HC.y - 59)], coll)
    cerco(M, [(HC.x + 74, HC.y - 59), (HC.x + 77, HC.y + 60)], coll)
    cerco(M, [(HC.x + 77, HC.y + 60), (HC.x + 9, HC.y + 61)], coll)      # deja el portón
    cerco(M, [(HC.x + 0, HC.y + 61), (HC.x - 64, HC.y + 59)], coll)
    cerco(M, [(HC.x - 64, HC.y + 59), (HC.x - 62, HC.y - 56)], coll)
    porton(M, HC.x + 4.5, HC.y + 60.6, coll)

    # ---- estanque de agua sobre su torre y la leña apilada, pegados a la casa
    estanque(M, HC.x + 23.0, HC.y + 13.5, coll)
    lenera(M, HC.x - 15.5, HC.y + 11.0, coll)

    # ---- el campo del vecino: casa, galpones, arboleda y su propia cortina de álamos
    casa_vecina(M, HC.x - 305, HC.y + 232, 0.28, coll)
    galpon(M, HC.x - 288, HC.y + 248, 0.28, coll, largo=14.0, ancho=7.5, alto=3.4)
    galpon(M, HC.x - 318, HC.y + 214, 0.28, coll, largo=9.0, ancho=6.0, alto=2.9)
    for k in range(11):
        plantar_arbol(HC.x - 332 + random.uniform(-9, 9), HC.y + 254 + random.uniform(-11, 11),
                      random.uniform(0.9, 1.5))
    hilera(HC.x - 352, HC.y + 196, HC.x - 268, HC.y + 194, paso=6.0, salta=0.1)

    # ---- y un segundo predio, más lejos y al otro lado, para que no sea un único vecino
    casa_vecina(M, HC.x + 392, HC.y - 128, -0.5, coll, largo=9.0, ancho=6.5, alto=2.7)
    galpon(M, HC.x + 410, HC.y - 112, -0.5, coll, largo=16.0, ancho=8.0, alto=3.8)
    for k in range(8):
        plantar_arbol(HC.x + 374 + random.uniform(-10, 10), HC.y - 146 + random.uniform(-10, 10),
                      random.uniform(0.9, 1.4))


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
        les sortea la escala por separado la copa queda flotando sobre el tronco. La escala va
        en los tres ejes y no sólo en Z: estirando sólo la altura, la hilera queda de árboles
        del mismo ancho y se nota que son el mismo objeto."""
        z = suelo(x, y)
        sc_ = random.uniform(0.78, 1.24)
        anc = sc_ * random.uniform(0.86, 1.14)
        rz = random.uniform(0, 6.28)
        for src in (tron, copa):
            o = src.copy()
            o.data = src.data
            o.parent = None
            o.hide_render = o.hide_viewport = False
            coll.objects.link(o)
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, rz)
            o.scale = (anc, anc, sc_)
    # ---- hileras de álamos en los deslindes. Es **la** firma del valle central chileno: el
    # parcelado se lee por las cortinas de álamos, no por los cercos, y son lo único vertical en
    # un paisaje todo horizontal, así que dan la escala y la profundidad. Van en hileras
    # paralelas que se pierden hacia el fondo; sin ellas el campo se ve como una alfombra.
    def hilera(x0, y0, x1, y1, paso=5.6, jitter=1.3, salta=0.0):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / paso))
        for k in range(n + 1):
            t = k / n
            if salta and random.random() < salta:
                continue                      # claros: ninguna cortina está completa
            plantar(x0 + (x1 - x0) * t + random.uniform(-jitter, jitter),
                    y0 + (y1 - y0) * t + random.uniform(-jitter, jitter))
    hilera(HC.x - 88, HC.y - 62, HC.x - 92, HC.y + 60)          # deslinde de poniente
    hilera(HC.x + 104, HC.y - 70, HC.x + 100, HC.y + 66)        # deslinde de oriente
    hilera(HC.x - 150, HC.y + 150, HC.x + 190, HC.y + 142, salta=0.12)   # cortina del fondo
    hilera(HC.x - 260, HC.y - 120, HC.x - 250, HC.y + 210, paso=6.5, salta=0.15)
    hilera(HC.x + 250, HC.y - 180, HC.x + 262, HC.y + 190, paso=6.5, salta=0.15)
    hilera(HC.x - 330, HC.y + 300, HC.x + 300, HC.y + 318, paso=7.5, salta=0.2)
    hilera(HC.x - 120, HC.y - 250, HC.x + 320, HC.y - 262, paso=7.0, salta=0.2)
    hilera(HC.x - 470, HC.y - 300, HC.x - 455, HC.y + 420, paso=8.5, salta=0.25)
    hilera(HC.x + 430, HC.y - 260, HC.x + 448, HC.y + 400, paso=8.5, salta=0.25)
    hilera(HC.x - 560, HC.y + 520, HC.x + 520, HC.y + 548, paso=9.0, salta=0.3)
    for k in range(9):                        # grupo suelto sobre la loma del fondo
        plantar(HC.x + random.uniform(-40, 70), HC.y + 96 + random.uniform(-14, 22))
    build_vecindad(M, coll, plantar, hilera)
    # ---- el tendido eléctrico sigue el camino de acceso y se va al horizonte
    tendido(M, [(HC.x + 4.5, HC.y + 16), (HC.x + 7.0, HC.y + 150), (HC.x + 26.0, HC.y + 430),
                (HC.x + 40.0, HC.y + 900)], coll)
    # ---- galpones de los vecinos, en potreros de más allá
    galpon(M, HC.x - 268, HC.y + 168, 0.22, coll)
    galpon(M, HC.x + 196, HC.y + 352, -0.35, coll, largo=22.0, ancho=10.0, alto=4.2)
    galpon(M, HC.x - 430, HC.y - 196, 1.15, coll, largo=12.0, ancho=7.0, alto=3.2)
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
    base = N.mix(f, c1, c2)
    # Variación **por árbol**, no sólo dentro de la copa. Todos los álamos de una hilera son
    # copias de la misma malla, así que sin esto se ven como una fila de clones recortados, que
    # es de las cosas que más delatan un render. `Object Info > Random` da un número distinto
    # por objeto: uno queda más amarillento (el que ya está virando), otro más oscuro.
    oi = n.new("ShaderNodeObjectInfo")
    seco = N.mix(oi.outputs["Random"], base,
                 (min(1.0, c2[0] * 1.7), min(1.0, c2[1] * 1.35), min(1.0, c2[2] * 1.1)))
    l.new(seco, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    tr = n.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (c1[0] * 1.25, c1[1] * 1.45, c1[2] * 1.0, 1)
    mixs = n.new("ShaderNodeMixShader")
    mixs.inputs[0].default_value = translucent
    out = n["Material Output"]
    l.new(b.outputs[0], mixs.inputs[1])
    l.new(tr.outputs[0], mixs.inputs[2])
    l.new(mixs.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- materiales de la escena
# ------------------------------------------------- paleta oficial de la casa
# Muestreada de las fotos del propio Neorigen (neorigen.cl/modelo-coihue y la portada), no
# inventada. Lo que muestran las fotos, y que la primera versión de esta escena tenía mal:
#
#   - El revestimiento oscuro es **tabla vertical de madera teñida**, casi negra pero no negra
#     ni azulada: medida en sRGB (40, 34, 34), o sea gris carbón apenas cálido. Antes iba con
#     el shader de chapa nervada, que le dejaba las tablas acostadas en los muros largos.
#   - La cara vidriada, el frontón y los cielos van en **madera clara rubia**, no en el café
#     rojizo que tenía: en las fotos de atardecer da sRGB (158, 99, 55) y (167, 93, 39), que es
#     madera pálida bajo luz naranja; su albedo real es claro y poco saturado.
#   - El deck es **madera miel**, un punto más cálido y oscuro que el revestimiento claro.
#   - El interior está **forrado en la misma madera clara** (foto del escritorio: sRGB
#     (149, 113, 86) con luz suave). Antes el muro interior era un beige rosado, y como se ve a
#     través de todo el ventanal, era lo que más desentonaba.
#   - El perfil de ventanas y los remates son negro mate.
#
# Los valores de acá son **albedos lineales** (lo que pide Blender), no los sRGB medidos: los
# sRGB de arriba son el color *ya iluminado* por un sol de atardecer.
CARBON = (0.021, 0.0175, 0.017)      # tabla vertical teñida, el oscuro de la casa
CARBON2 = (0.013, 0.011, 0.0105)     # la veta más oscura de esa misma tabla
# Ojo con subir demasiado el albedo de la madera clara: con (0,52 0,35 0,17) la fachada se
# iba a crema desaturado, porque AgX desatura los claros y una superficie clara bajo sol de
# atardecer cae justo en esa zona. Medida sobre la foto de Neorigen, la tabla iluminada da
# sRGB (158, 99, 55) y su p75 (199, 134, 84). Con (0,355 0,224 0,100) el render daba
# (200, 169, 134): el rojo calzaba pero el verde y el azul se iban, o sea salía pálida y
# desaturada. Los factores de abajo salen de despejar esa medida contra la foto.
RUBIA = (0.284, 0.134, 0.040)        # madera clara: fachada vidriada, frontón, cielos
RUBIA2 = (0.225, 0.100, 0.028)       # su veta
MIEL = (0.245, 0.120, 0.036)         # deck y piso interior
MIEL2 = (0.190, 0.088, 0.026)
NEGRO = (0.012, 0.012, 0.013)        # perfilería y remates


def materials():
    M = {}
    # techo: junta alzada en el sentido de la pendiente (la cumbrera corre en Y, así que las
    # juntas corren en X). Es el único sitio donde va el nervado metálico.
    M["techo"] = ribbed_metal("Techo", pitch=0.36, rib=0.035, flank=0.018, axis="X")
    for nd in M["techo"].node_tree.nodes:
        if nd.bl_idname == "ShaderNodeBsdfPrincipled":
            nd.inputs["Base Color"].default_value = (*CARBON, 1)
    # Especular bajo también acá: con 0,30 el techo medía (18, 35, 49), o sea **azul**, porque
    # lo que se veía era el cielo reflejado y no la chapa. Un techo pintado oscuro refleja poco.
    mate(M["techo"], spec=0.10, rough=0.72)
    # muros: tabla vertical teñida, no chapa. En las fotos la tabla se lee de cerca y es lo que
    # le saca el aire de contenedor metálico.
    M["chapa"] = mate(boards_mat("ChapaNegra", CARBON, CARBON2, "Z", 13.0, bump=0.42),
                      spec=0.10, rough=0.86)      # tabla teñida: mate de verdad
    M["fachada"] = mate(boards_mat("MaderaFachada", RUBIA, RUBIA2, "Z", 12.0, bump=0.26),
                        spec=0.22, rough=0.66)
    M["cielo"] = mate(boards_mat("MaderaCielo", RUBIA, RUBIA2, "X", 10.0, bump=0.16),
                      spec=0.22, rough=0.64)
    M["deck"] = mate(boards_mat("Deck", MIEL, MIEL2, "Y", 7.0, bump=0.32), spec=0.25, rough=0.62)
    M["piso"] = mate(boards_mat("PisoInterior", MIEL, MIEL2, "Y", 8.0, bump=0.12),
                     spec=0.35, rough=0.42)     # el piso sí es lo más brillante de la casa
    # el interior forrado en la misma madera clara: es lo que se ve por el ventanal corrido
    M["muroint"] = mate(boards_mat("MuroInterior", RUBIA, RUBIA2, "Z", 11.0, bump=0.10),
                        spec=0.18, rough=0.70)
    M["vidrio"] = glass_mat()
    M["hormigon"] = mate(principled("Hormigon", (0.30, 0.295, 0.282), 0.85), spec=0.12)
    M["negro"] = mate(principled("NegroMate", NEGRO, 0.45), spec=0.16, rough=0.55)
    M["trigo"] = mate(trigo_mat("Trigo"), spec=0.20)
    M["trigoSeco"] = mate(trigo_mat("TrigoSeco", seco=0.55), spec=0.20)
    M["rastrojo"] = mate(rastrojo_mat(), spec=0.07)
    M["pastoBorde"] = mate(pasto_mat(), spec=0.18)
    M["campolejos"] = mate(campo_lejos_mat(), spec=0.07)
    M["cerros"] = mate(cerros_mat(), spec=0.06)
    M["corteza"] = mate(bark_mat("CortezaAlamo", (0.17, 0.145, 0.115), (0.085, 0.072, 0.058)),
                        spec=0.10)
    # Follaje: más oscuro y menos saturado de lo que uno pondría a ojo. Un árbol contra un
    # cielo de atardecer es casi una silueta, y el verde brillante es lo que lo delata como
    # pegado. La translucidez le devuelve vida —la hoja del álamo es fina y con el sol por
    # detrás el borde de la copa se enciende. Ojo al medirla: una caja de píxeles sobre la
    # hilera cae casi toda en el **cielo que se ve entre los árboles**, y da a entender que la
    # copa es más clara que el fondo cuando no lo es. Medido con máscara sobre los píxeles de
    # follaje de verdad, la copa da (80, 75, 55) contra un cielo de (129, 125, 107): está donde
    # corresponde. Lo que hacía ver la hilera como un velo no era la translucidez sino la
    # **cobertura** de la copa (ver `alamo`).
    M["hojaAlamo"] = mate(foliage_mat("HojaAlamo", (0.055, 0.072, 0.020), (0.115, 0.138, 0.038),
                                      translucent=0.24), spec=0.12)
    M["palo"] = mate(principled("Palo", (0.17, 0.13, 0.09), 0.85), spec=0.10)
    M["lena"] = mate(principled("Lena", (0.145, 0.105, 0.062), 0.88), spec=0.09)
    M["muroVecino"] = mate(principled("MuroVecino", (0.215, 0.195, 0.165), 0.82), spec=0.10)
    M["hojaArbol"] = mate(foliage_mat("HojaArbol", (0.040, 0.056, 0.016), (0.098, 0.118, 0.032),
                                      translucent=0.24), spec=0.12)
    M["alambre"] = principled("Alambre", (0.26, 0.25, 0.23), 0.45, metal=0.8)
    M["paja"] = mate(principled("Paja", (0.52, 0.41, 0.175), 0.88), spec=0.12)
    M["galpon"] = mate(principled("GalponChapa", (0.115, 0.105, 0.095), 0.62, metal=0.5),
                       spec=0.30)
    return M


def load_house(M):
    """Casa del STL con los materiales de la escena (por nombre de material del .blend)."""
    with bpy.data.libraries.load(CASA) as (a, b):
        b.objects = a.objects
    swap = {"Co_ChapaNegra": M["chapa"], "Co_Techo": M["techo"], "Co_MaderaFachada": M["fachada"],
            "Co_MaderaCielo": M["cielo"], "Co_Deck": M["deck"], "Co_PisoInterior": M["piso"],
            "Co_MuroInterior": M["muroint"], "Co_Vidrio": M["vidrio"], "Co_Pilote": M["hormigon"],
            # el mobiliario que se ve por el ventanal: en las fotos es madera clara y textil
            # crudo, no el café oscuro que traía el extractor por defecto
            "Co_MaderaClara": M["fachada"], "Co_MarcoNegro": M["negro"],
            "Co_NegroMate": M["negro"], "Co_DeckBorde": M["negro"]}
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
    for x, y, z, p in ((3.0, 5.5, 2.2, 190), (7.0, 5.6, 2.3, 230), (11.5, 5.6, 2.3, 210),
                       (14.6, 5.4, 2.2, 160), (17.4, 5.6, 2.1, 155), (17.4, 11.0, 2.1, 120),
                       (6.6, 10.2, 2.2, 120), (11.0, 10.2, 2.2, 120), (1.9, 6.2, 2.1, 120)):
        bpy.ops.object.light_add(type="AREA", location=(x, y, z))
        lt = bpy.context.object
        lt.data.energy, lt.data.size = p, 1.2
        lt.data.color = (1.0, 0.70, 0.40)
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
    sc.view_settings.exposure = -0.05    # el trigal a contraluz es oscuro de base, pero con
                                         # exposición en + la madera clara de la casa se iba
                                         # a crema: AgX desatura los claros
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

    # bruma = 0,32 · (1 − e^(−(z − 60) / 900)), sobre todo lo que no es cielo (z < 10 km: para el
    # cielo no hay superficie, su profundidad es enorme). En campo abierto entra más tarde que en
    # el bosque de Peumo —se ve mucho más lejos— pero tiene que llegar mucho más hondo, porque
    # acá el paisaje llega a siete kilómetros y es la bruma la que lo ordena en planos.
    # Las dos constantes se bajaron (iban 0,46 con escala 520, más 0,26 con escala 1600): sumadas
    # daban 0,72 a siete kilómetros y la cordillera desaparecía en una banda blanca.
    sc.view_layers[0].use_pass_z = True
    zrel = mnode("SUBTRACT", 60.0)
    pos = mnode("MAXIMUM", 0.0)
    sc_ = mnode("DIVIDE", -900.0)
    ex = mnode("EXPONENT", 0.0)
    one = mnode("SUBTRACT", 1.0)
    sky = mnode("LESS_THAN", 1.0e7)
    mul = mnode("MULTIPLY", 1.0)
    amt = mnode("MULTIPLY", 0.32)
    one.inputs[0].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    # Bruma cálida de atardecer de campo, no la azul de la nieve ni la del mar. Y más oscura
    # que la primera versión: con (0,74 0,665 0,55) los cerros del fondo se iban a blanco y el
    # horizonte quedaba en una banda lavada, que es lo que hacía que el paisaje pareciera
    # cortado. La bruma tiene que **ordenar** los planos, no borrarlos.
    mix.inputs[7].default_value = (0.56, 0.495, 0.425, 1)
    nt.links.new(rl.outputs["Depth"], zrel.inputs[0])
    nt.links.new(zrel.outputs[0], pos.inputs[0])
    nt.links.new(pos.outputs[0], sc_.inputs[0])
    nt.links.new(sc_.outputs[0], ex.inputs[0])
    nt.links.new(ex.outputs[0], one.inputs[1])
    nt.links.new(rl.outputs["Depth"], sky.inputs[0])
    nt.links.new(one.outputs[0], mul.inputs[0])
    nt.links.new(sky.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], amt.inputs[0])
    # + una bruma de lejanía que funde la cordillera con el cielo: 0,14 · (1 − e^(−z / 3500)).
    # Con 0,42 el trigal del fondo se iba a blanco y el horizonte quedaba en una banda lavada: en
    # campo abierto la bruma tiene que ordenar los planos, no borrarlos.
    far_s = mnode("DIVIDE", -3500.0)
    far_e = mnode("EXPONENT", 0.0)
    far_1 = mnode("SUBTRACT", 1.0)
    far_1.inputs[0].default_value = 1.0
    far_a = mnode("MULTIPLY", 0.14)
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
    cam.data.clip_end = 20000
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
    capped = {"ChapaNegra", "Techo", "MaderaFachada", "MaderaCielo", "MuroInterior",
              "NegroMate", "Co_PuertaMadera"}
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
    capped = {"ChapaNegra", "Techo", "MaderaFachada", "MaderaCielo", "MuroInterior",
              "NegroMate", "Co_PuertaMadera"}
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
    cerca, media, lejos = build_landscape(M)
    build_trigal(M, cerca)
    build_context(M)
    build_world()
    setup_render()
    if opts.get("auditar") and casa:
        auditar_vanos(casa)
    sc = bpy.context.scene
    if opts["vista"] == "dron":
        cam = link(bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara")))
        cam.data.clip_end = 20000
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
