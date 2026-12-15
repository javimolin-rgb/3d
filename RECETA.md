# Receta de modelos Neorigen

Guía para que cualquier sesión de Claude Code con acceso a este repositorio pueda atender
"hazme el modelo de Casa X" sin más instrucciones. La referencia de calidad es **Casa Huingán**
(`casa_huingan_3d.py`): si algo no está dicho acá, mirá cómo lo resuelve ese script.

---

## 0. Regla de oro: fotos antes de renderizar

**Nunca empezar a renderizar video apenas piden un modelo.** Primero se mandan **fotos fijas
desde varios ángulos** para afinar lo visual, y recién cuando el usuario las aprueba se lanza el
render largo.

Un modelo completo son ~17 h de CPU. Un juego de 4 fotos son ~10 minutos. Cualquier ajuste de
luz, materiales, vegetación, terreno o emplazamiento cuesta mil veces menos descubrirlo en las
fotos. Si se renderiza primero y el color del techo estaba mal, se pierde un día.

```bash
for v in izq der izq_atras der_atras; do
  /opt/bpyvenv/bin/python casa_<nombre>_3d.py -- --vista $v --still 1 \
    --out output/<nombre>_propuesta/$v.png --res 720x1280 --samples 32
done
```

Entregarlas con `SendUserFile` y **esperar respuesta**. Iterar sobre las fotos las veces que haga
falta: es barato. Solo con el visto bueno explícito se pasa al §2.

Antes de ese juego de 4, conviene un cuadro suelto a `--res 360x640 --samples 8` (~1 min) para
confirmar que la escena arma sin errores.

---

## 1. Qué se entrega

Salvo que pidan otra cosa, un modelo terminado son **cinco secciones de video vertical** que
forman una sola toma de dron continua, más la secuencia unida:

| Sección | Qué hace | Cuadros | Duración |
|---|---|---|---|
| s1 | Aproximación en espiral desde lejos | 240 | 10 s |
| s2 | Arco frontal alrededor de la casa | 192 | 8 s |
| s3 | Sube a cenital mientras el techo se corta | 240 | 10 s |
| s4 | De la cenital a la planta de arquitectura (post 2D, **no se renderiza**) | 144 | 6 s |
| s5 | Baja a la fachada de acceso y el camino | 192 | 8 s |
| **secuencia** | Las cinco unidas sin recodificar | **1008** | **42 s** |

720x1280, 24 fps, 32 samples. **Sin textos ni rótulos**: el usuario edita después.

Archivos: `output/casa_<nombre>_s1..s5.mp4` y `output/casa_<nombre>_secuencia.mp4`.
Se commitean al repo. Los PNG (`frames_<nombre>/`) van en `.gitignore` y se pierden con el
contenedor; los MP4 son el entregable duradero.

**Si la casa es de dos pisos el recorrido se alarga**, por dos cosas que pidió la revisión y que
hay que hacer de entrada:

- **El barrido de s3 pausa en cada piso, uno por uno.** El corte pasa por cada nivel en un
  suspiro —es el único momento en que ese piso se ve en 3D—, así que en **todos** los pisos va una
  pausa de tres segundos para poder rotularlos con flechas en edición: en una casa de dos pisos son
  **dos pausas**, primero arriba y después abajo, no sólo la de arriba. La regla vale para
  cualquier casa de más de un piso.

  Lo que se detiene es **el corte, no la cámara**: el dron tiene que seguir volando. Congelar un
  cuadro y repetirlo se probó en Boldo y el usuario lo rechazó al toque ("necesito que el dron se
  siga moviendo, no que se quede pegado"). En cada pausa el corte se queda quieto a la altura donde
  ese piso se ve entero y la cámara sigue su recorrido más lenta (en Boldo a 0,40 de su velocidad,
  con 18 cuadros de frenada y de aceleración: sube de 63° a 76° de elevación, se nota de sobra que
  vuela). Al terminar la pausa el corte retoma desde donde quedó, tantos cuadros de ruta más atrás
  como avanzó la cámara mientras tanto; con dos pausas ese desfase **se acumula**, así que el corte
  del tramo final va corrido por la suma de las dos.

  La sección se alarga lo que duren las pausas (3 s cada una) recorriendo **la misma ruta**, con la
  velocidad de crucero del tramo posterior a la última pausa despejada por **bisección** para que
  el recorrido cierre justo en el cenital: así el último cuadro no cambia y la sección 4, que se
  arma sobre él, queda igual (`plano.json` tiene que coincidir a 0,01 px con el de la sección sin
  pausas). Y si los cuadros anteriores a la primera pausa se dejan a velocidad 1, son idénticos a
  los de la sección sin pausas y se reaprovechan con enlaces duros (`use_overwrite = False` los
  salta): sólo hay que renderizar de la primera pausa en adelante.

  Dónde parar cada pausa: en la altura de corte en que ese piso se ve limpio —el techo o la losa de
  arriba ya salió entera y el piso de abajo todavía no asoma—. Se saca listando `cut_z` cuadro a
  cuadro y mirando los cuadros candidatos. En Boldo el segundo piso quedaba limpio en z = 4,1 m
  (cuadro 121 de s3) y la ventana era de apenas siete cuadros de ruta: por eso no sirve frenar la
  cámara junto con el corte, tendría que ir a un décimo de su velocidad y a ojo es lo mismo que
  estar detenida.

  **Ojo: la pausa del piso de abajo puede salir sola.** El corte satura en `CUT_LOW` antes de que
  termine el recorrido, y ahí se queda quieto hasta el cenital; la sección 4 abre reteniendo ese
  mismo cuadro otro segundo (`HOLD0`) antes de que entre la planta. En Casa Boldo eso da 1,58 s
  (cuadros 275–312 de `s3p`) más 1 s de `HOLD0` = **2,6 s con el primer piso abierto y limpio**,
  contra los 3,04 s de la pausa explícita del segundo (cuadros 121–193). Por eso Boldo cumple la
  regla con una sola pausa programada. Antes de agregar una segunda pausa hay que **medirlo**:
  listar `cut_z` cuadro a cuadro, ver cuántos cuadros se queda en `CUT_LOW` y sumarle `HOLD0`. Si
  no llega a ~3 s —porque el corte satura muy tarde—, ahí sí se agrega la pausa explícita del piso
  de abajo, con el mismo mecanismo.

- s4 muestra **las dos plantas** lado a lado, no sólo la baja, como la lámina con la que cierra
  Casa Lingue.

---

## 2. Flujo

1. **Modelo** → el usuario entrega un STL (exportado de SketchUp, en mm), en `stl/`. Si en vez de
   STL llega un **OBJ** (le pasó a Ciprés: `tools/obj_a_stl.py` lo convierte y, de paso, guarda los
   planos de los materiales translúcidos, que son los vidrios, en
   `assets/<nombre>/materiales_<nombre>.json`).
   `tools/extraer_<nombre>_stl.py` lo convierte en `assets/<nombre>/casa.blend` con materiales:
   el casco es una sola pieza y sus caras se pintan según normal y posición; el resto se separa
   en piezas y se clasifica por forma y zona de la planta. Las piezas densas se simplifican con
   Decimate (`MAX_FACES = 2500`). El `.blend` sí va al repo.

   ⚠️ **Los STL de SketchUp traen basura.** Antes de usar las medidas hay que limpiarlos, porque
   dos cosas rompen el encuadre adaptable:
   - **Restos sueltos** — esquirlas de geometría a decenas de metros de la casa, que inflan la
     caja envolvente. En Roble la caja bruta dice 31 × 39 m cuando la casa mide 8,8 × 16,8.
     Se detectan descartando los triángulos fuera del percentil 0,5–99,5 de los centroides.
   - **Origen desplazado** — el modelo no viene centrado (Roble arranca en x = −31,5, y = +21,4).
     Hay que recentrarlo antes de calcular `CASA_BOX`.

   `tools/medir_stl.py` reporta dimensiones reales, origen y cuántos restos tiene cada archivo.
   **Correrlo siempre antes de escribir el extractor.**
2. **Escena** → `casa_<nombre>_3d.py`, copiado del script del emplazamiento que corresponda
   (ver §5) y ajustado al terreno real.
3. **Fotos de aprobación** → el paso del §0. Cuatro ángulos, entregados y aprobados por el
   usuario. **No se sigue al 4 sin ese visto bueno.** Las fotos finales quedan en
   `output/<nombre>_propuesta/`.
4. **Secciones** → `PY=/opt/bpyvenv/bin/python setsid nohup tools/render_<nombre>.sh s1 &`
   (copiar `tools/render_huingan.sh`). Orden: s1 → s2 → s3 → s4 → s5.
5. **s4** → `tools/plano_<nombre>.py`, post 2D sobre el último cuadro de s3. La lámina de
   planta sin cotas la publica el propio sitio: `python3 tools/get_planos_web.py` la baja a
   `assets/<nombre>/planta_sin_cotas.png` (están las nueve menos Ciprés). Huingán y Peumo usan el
   PDF del Drive, que es lo que tienen calibrado; las demás son PNG y el `plano_<nombre>.py` las
   abre directo, sin `pdftoppm`.
6. **MP4 por sección** → `LOOK=dia tools/armar_video.sh frames_<nombre>/<sec> output/casa_<nombre>_<sec>.mp4 24`
7. **Secuencia** → concatenar sin recodificar (todas salen h264 720x1280 yuv420p 24fps):
   ```bash
   for f in s1 s2 s3 s4 s5; do echo "file '$PWD/output/casa_<nombre>_$f.mp4'"; done > /tmp/c.txt
   ffmpeg -v error -y -f concat -safe 0 -i /tmp/c.txt -c copy output/casa_<nombre>_secuencia.mp4
   ```
   Verificar 1008 cuadros y 42 s con `ffprobe`. **Nunca recodificar**: perdería calidad sin motivo.

---

## 3. Receta de realismo

Lo que hace que Huingán no se vea CG. Respetar esto es más importante que subir samples.

### Luz: HDRI real + cielo físico mezclados

Un HDRI solo no alcanza, porque cerca del horizonte trae su propio paisaje (árboles, pérgolas)
que delata el truco. La solución de `build_world()`:

- El HDRI se rota para que **su** sol caiga en el azimut que queremos (`HDRI_SUN_U` es la columna
  del sol en la imagen, 0-1; de ahí sale la rotación hacia `SUN_AZ`).
- Un `ShaderNodeTexSky` (`MULTIPLE_SCATTERING`, `sun_disc = False`) con **el sol en el mismo
  lugar** (`SUN_ELEV`, `SUN_AZ`) cubre la franja baja; el HDRI queda solo arriba, para las nubes.
  La mezcla es un `MapRange` suave sobre el seno de la elevación (0.3 → 0.6).
- El cielo físico se evalúa **en espejo** (`z → |z|`): bajo el horizonte sería suelo oscuro, y los
  reflejos rasantes del agua lo dibujarían como una línea negra en el horizonte.
- Un `LightPath` hace que **cámara y reflejos** (`Is Camera Ray`, `Is Glossy Ray`) vean el HDRI
  limpio, mientras la iluminación difusa usa la mezcla. `SKY_GAIN` empata los brillos.

### Perspectiva aérea

Sin bruma por distancia todo se ve de cartón. `use_pass_mist = True`, `mist_settings` con
`start 60`, `depth 1400`, `falloff LINEAR`, y en el compositor una bruma azulada aplicada
**solo sobre el terreno lejano**. Es lo que separa los planos y da escala.

### Vegetación que respeta el lugar

El error típico es esparcir plantas uniformes. Acá `build_vegetation()` calcula en Python un
atributo `veg` por vértice del terreno, y los nodos de geometría lo usan como densidad:

- 0 en la playa, la pasarela, bajo la casa, sobre el sendero y sobre el camino de tierra
  (transiciones suaves, no bordes duros);
- modulado por dos octavas de ruido (escalas 7.0 y 2.5) para que haya claros y matas;
- cada instancia toma una **variante al azar** de una colección (`Pick Instance`), con rotación,
  inclinación y escala aleatorias.

Resultado: los senderos se leen porque la vegetación los deja libres, no porque estén dibujados.

### Contexto lejano

Casas vecinas, camino de tierra, arboledas y cerros con bosque. Sin eso la casa flota. Todo
pasado por la misma bruma.

### Materiales procedurales

Nada de texturas planas: `boards_mat` (tablas con veta y bump), `ribbed_metal` (techo nervado por
geometría), `glass_mat`, `sand_mat`, `water_mat` (modificador Ocean, oleaje en tres escalas,
espuma según profundidad). Vegetación y rocas de **Poly Haven (CC0)** y Botaniq.

### Render

```python
cy.samples = 32;  cy.use_adaptive_sampling = True;  cy.adaptive_threshold = 0.03
cy.max_bounces = 6;  cy.diffuse_bounces = 2;  cy.glossy_bounces = 2
cy.transmission_bounces = 4;  cy.transparent_max_bounces = 12
cy.caustics_reflective = cy.caustics_refractive = False;  cy.blur_glossy = 1.0
cy.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.use_motion_blur = True;  sc.render.motion_blur_shutter = 0.35
sc.render.use_overwrite = False;  sc.render.use_placeholder = True   # reanudable
sc.render.use_persistent_data = True
```

Los rebotes bajos y las cáusticas apagadas son deliberados: a 32 samples dan una imagen **más
limpia** que subirlos. El motion blur es lo que hace leer el movimiento como cámara real.

### El corte es sólo para la cámara

El corte de s3 **no puede apagar la geometría para la luz**, sólo para la cámara. Si el shader de
corte vuelve transparente todo lo que queda sobre el plano sin más, el sol deja de ver el techo y
los muros: la casa pierde su sombra en el suelo y, como los vidrios **sí** siguen proyectando,
quedan los marcos de las ventanas **volando sobre el terreno**, despegados de la casa y subiendo
con el corte. Es de maqueta y salta a la vista en la nieve o en la arena.

```python
lp = n.new("ShaderNodeLightPath")
l.new(lp.outputs["Is Camera Ray"], solocam.inputs[1])   # mezcla: corte si es cámara, casa si no
```

Así la cámara ve el interior y la luz sigue viendo la casa entera, que es lo que corresponde: el
corte es un recurso de presentación, no un agujero en la casa.

**Cómo revisarlo, antes del render largo:** un cuadro de prueba con el **techo a medio abrir**
—no cerrado ni abierto del todo, que ahí no se nota— y mirar el **suelo alrededor de la casa**:
tiene que estar la sombra de la casa completa y nada más. Si se ven rectángulos sueltos sobre el
suelo, son los vidrios.

Está resuelto en **`casa_cipres_3d.py`** (`section_groups()`, con `PODABLES`: la poda por nodos de
geometría se limita al mobiliario de interior, que no proyecta sombra visible afuera); Lingue,
Huingán, Peumo y Boldo todavía tienen la versión vieja, así que al derivar una casa nueva de ellas
hay que llevarse el arreglo. Verificado en Ciprés con el cuadro de techo a medio abrir: una sola
sombra de casa completa en la arena, sin rectángulos sueltos.

**Y si se rehace s3, hay que regenerar s4.** La sección 4 no es render: es post 2D construido
sobre el **último cuadro de s3** (`tools/plano_<casa>.py`). Si s3 se vuelve a renderizar y s4 no
se regenera, la lámina queda armada sobre el cenital viejo y el defecto reaparece justo en los
dos tramos donde s4 muestra la foto aérea —al entrar y al volver de la lámina azul—, con un
quiebre visible contra s3 y s5. Regenerarla no cuesta render, son un par de minutos de post.

---

## 4. Recorrido de dron

Debe verse como **una sola toma**, con acercamientos y alejamientos que nunca corten la casa ni
la dejen chica. Cómo está resuelto:

- **`fit_distance(direc, target, lens, aspect, fit)`** — búsqueda binaria sobre las 8 esquinas de
  la caja de la casa; devuelve la distancia a la que ocupa `FIT = 0.74` del ancho de pantalla.
  De frente la casa muestra todo su largo y la cámara retrocede; en diagonal se acorta y se acerca.
- **Modo `"frente"`** — en el arco frontal no se usa `fit` cuadro a cuadro (el dron "respiraría"
  mientras rodea): se toma el **máximo** encuadre de todo el arco y se mantiene fijo.
- **`RUTA`** — claves `(cuadro global, azimut, elevación, distancia, altura de corte, parar)`
  interpoladas con **Hermite y tangentes Catmull-Rom**. `parar=True` pone tangente 0: el dron
  **llega detenido** a la cenital y al final, en vez de frenar de golpe.
- **Distancia en escala logarítmica** — un acercamiento lineal en metros se ve acelerado; en log
  se ve parejo.
- **Continuidad** — el cuadro 0 de la ruta es idéntico al último de s1, y s2/s3/s5 son tramos de
  la misma ruta (`INICIO` marca dónde corta cada archivo). Se renderiza por tramos solo para poder
  reanudar. El tiempo del oleaje también avanza entre secciones, así el mar no salta.
- Lente 30 mm, encuadres **a propósito abiertos** para poder reencuadrar y desenfocar en edición.

### Velocidad y edición

Acelerar en edición es exacto (se tiran cuadros); **ralentizar** por debajo de lo rendereado
obliga a interpolar y se ve mal. Si el usuario quiere margen para ir más lento, hay que
**renderizar más cuadros sobre la misma ruta, en todas las secciones** — si se alarga una sola,
el empalme cambia de velocidad de golpe. El motion blur queda horneado para la velocidad
rendereada: acelerar más de 2x deja la imagen algo nítida de más.

---

## 5. Emplazamientos

Cada casa tiene un emplazamiento fijo, que define HDRI, balance de blancos, exposición,
vegetación, terreno y contexto. **Partir copiando el script de la familia que corresponda** y
cambiar solo lo que el lugar pide; la receta del §3 no se toca.

En **orden de trabajo** (el acordado con el usuario; `PENDIENTES.md` dice qué falta para cada una):

| # | Casa | Emplazamiento | Familia | Script base | Estado |
|---|---|---|---|---|---|
| 1 | **Lingue** | Campo | Campo | `casa_lingue_3d.py` | ✅ hecho |
| 2 | **Huingán** | Playa | Playa | `casa_huingan_3d.py` | ✅ hecho |
| 3 | **Peumo** | Nieve en el bosque | Nieve | `casa_lingue_3d.py` | ✅ hecho |
| 4 | **Boldo** | Lago | Lago | `casa_huingan_3d.py` | ✅ hecho |
| 5 | **Mañío** | Playa urbanizada | Playa | `casa_huingan_3d.py` | pendiente |
| 6 | **Roble** | Nieve tipo centro de ski | Nieve | hereda de Peumo | pendiente |
| 7 | **Maitén** | Mar roca | Costa rocosa | `casa_huingan_3d.py` | pendiente |
| 8 | **Coihue** | Campo, *que se note el trigo* | Campo | `casa_lingue_3d.py` | pendiente |
| 9 | **Ciprés** | Playa del norte, con antejardín | Playa | `casa_huingan_3d.py` ⚠️ | escena ✅, falta planta s4 |

> ⚠️ **Ciprés**: el primer intento del proyecto fue una escena de **campo al atardecer**, que no
> corresponde a su emplazamiento. Está archivado en `archivo/cipres_v1/` (ver el README de esa
> carpeta): sirve de referencia visual del volumen de la casa y del grado cálido, pero **no se
> parte de ahí**. Ciprés se rehace desde Huingán como cualquier otra casa de playa.

**Qué falta conseguir para cada casa antes de empezar: `PENDIENTES.md`.**

### HDRI disponibles

Todos CC0. Ninguno va al repo (pesan ~20 MB cada uno); se bajan con su script.

- **Costa** — `tools/get_assets_playa.sh` → `assets/playa/ph/hdri/`: `sundowner_overlook`
  (tarde de costa, el de Huingán), `secluded_beach`, `cape_hill`, `white_cliff_top`,
  `flamingo_pan` (seco, árido).
- **Nieve y lago** — `tools/get_assets_hdri.sh [nieve] [lago]` → `assets/hdri/<familia>/`.
- **Día de campo** — `assets/cielo/DaySkyHDRI065A_2K_HDR.exr` (ambientCG), el de Lingue.

Cada HDRI necesita dos números para que el cielo físico calce con su sol (§3): **`HDRI_SUN_U`**
(columna del sol, 0-1) y **`SUN_ELEV`** (elevación en grados). Se miden solos:

```bash
/opt/bpyvenv/bin/python tools/medir_sol_hdri.py assets/hdri/nieve/*.exr
```

Avisa además cuándo el cielo es **nublado** (sin sol direccional): ahí no hay que buscarle
posición al sol, la luz es difusa. Los valores ya medidos de cada familia están en
`PENDIENTES.md`.

### Qué cambia en cada familia

**Campo** — base ya resuelta en Lingue: potreros, álamos, cerros. WB 6500, exposición 0.0.
*Coihue* pide que **el trigo sea protagonista**: campo dorado maduro como masa principal, no como
fondo. Esparcirlo con la misma lógica de atributo del §3 (que respete camino y entorno de la
casa), con variación de altura y de tono, y **animarlo con viento** — un trigal quieto se ve
muerto. Las espigas en contraluz con el sol bajo son lo que da el efecto.

**Playa** — base resuelta en Huingán: duna, matorral costero, pasarela, mar con oleaje y espuma.
- *Mañío* (**urbanizada**): el mar y la arena se reutilizan tal cual; lo que cambia es el
  contexto y la vegetación. Más casas vecinas y más cerca, costanera o calle pavimentada en vez
  de camino de tierra, postes y muros de contención, vegetación **domesticada** (césped, palmeras
  o especies ornamentales) en vez de matorral silvestre. La duna deja de ser salvaje.
- *Ciprés* (**norte, seco**): resuelto en `casa_cipres_3d.py`. Mismo mar, clima opuesto. Lo que
  se cambió sobre Huingán, todo parametrización:
  - **HDRI `secluded_beach`, no `flamingo_pan`.** Flamingo pan es el más árido de los cinco, pero
    al medirlo tiene el sol **en el horizonte** (0,3°), lo contrario de la luz dura y vertical que
    pide el lugar; y el cielo físico tiene que llevar el sol al mismo sitio que el HDRI (§3), así
    que no se puede subir por separado. secluded_beach es el de sol más alto (32,0°). **Medir el
    HDRI antes de elegirlo**: el carácter de la imagen no dice dónde está su sol.
  - `aerosol_density` **0,8** (Huingán, 2,0) y bruma **0,34 con escala 2200 m**, casi neutra
    (Huingán, 0,62 con 900 m y azulada): el aire seco deja ver el cerro de enfrente nítido.
  - Arena más clara y amarilla.
  - **Antejardín, no arena desnuda** (revisión de Macarena sobre las primeras fotos, 2026-12-14):
    *"la casa no puede ir justo sobre arena (no se construye arriba de arena)"*, *"debe ir más
    atrás, tiene que tener un antejardín y desde ahí hacia la playa"*, *"en la playa pero no en
    arena desértica"*. Corrige la primera versión de esta misma receta, que pedía "casi nada de
    verde, arena y roca desnudas". Son cinco cambios y conviene llevárselos entero a cualquier
    casa de playa que se emplace en una meseta de duna:
    1. `SHORE_Y` de −33 a **−52** y `SLOPE_W` de 16 a **20**. Antes la meseta empezaba en
       `d = BEACH + SLOPE_W` = 29 m y la casa estaba a 4 m del borde: se leía apoyada en el filo
       de la duna. Ahora quedan ~19 m de meseta plantada por delante del deck.
    2. Peso `veg` propio para el jardín, aparte del de la duna, y se toma el mayor de los dos: en
       el antejardín la vegetación es **continua** (es jardín) y recién se abre en matas hacia la
       duna y la playa. Densidades ~4x las de la primera versión, con umbrales de ruido más bajos.
    3. El anillo pelado alrededor de la casa baja de 1,7 m a **0,6 m**: el jardín llega al deck.
    4. En `sand_mat`, el tono de tierra que pinta el atributo `veg` sube de 0,75 a **0,95**, y las
       **ondas de viento se apagan donde hay jardín** (`1 − 0,92·veg` sobre el `TexWave`). Esto
       último es lo que más mueve la lectura: con las ondas puestas, el suelo junto a la casa
       seguía siendo playa aunque tuviera plantas encima.
    5. **Dados de hormigón** bajo cada pilote (`build_fundaciones()`, 55 dados de 0,50 × 0,50 que
       asoman 0,19 m), que es la respuesta literal a "no se construye arriba de arena": los
       pilotes del STL terminan en `GROUND` y se leían clavados en la arena.
    Lo que **no** funcionó: un sobrecimiento de piedra en el borde del jardín, siguiendo la curva
    de la orilla a 34 m. Como cajas sueltas cada 0,9 m se lee como escombro, y como cinta continua
    cae justo en el borde inferior del cuadro en los encuadres `izq` y `der` y tampoco se entiende.
  - **El perímetro del sitio se marca con el patrón de plantación, no con el pavimento** (segunda
    vuelta de la misma revisión: *"que el perímetro tipo patio quede más marcado como en las
    imágenes"*, y después *"más que pavimento es la distribución de las plantas en torno a la casa
    vs al resto del paisaje"*). El antejardín parejo de la primera corrección resolvía "no en la
    arena" pero no dibujaba un sitio: era una mancha de matorral sin borde. Lo que lo dibuja:
    1. **Tres anillos concéntricos con la casa, graduados en altura**, medidos con `house_dist`
       —que da un rectángulo de esquinas redondeadas, justo la forma de un patio—: patio de grava
       hasta 2,7 m, cubresuelos y suculentas hasta 5,4, arbustos medianos hasta 7,4 y el seto alto
       hasta 9,4. Cada especie vive en **un solo** anillo, así la altura crece hacia afuera.
    2. **Dentro del sitio la plantación es continua** (umbrales de ruido en 0,02–0,22, o sea manto
       parejo) y **afuera la duna va rala y en manchones** (×0,42, umbrales 0,44–0,70). Ese
       contraste de *patrón* —ordenado y graduado contra disperso— es lo que dice dónde termina el
       sitio. Es más fuerte que cualquier cambio de suelo: con la duna igual de poblada que el
       jardín, el borde no existe por más seto que se ponga.
    3. El ruido que rompe el filo de los anillos va con amplitud chica (0,45 m) y las rampas de
       borde en 0,45 m. Con bordes difusos el jardín vuelve a parecer duna.
    4. **Cerco de tablillas** (`build_cerco()`) por fuera del seto, en los tres lados que miran al
       mar; atrás queda abierto, que es por donde entra el camino. Es el cerco de la referencia, y
       funciona donde el sobrecimiento no funcionaba: una tablilla es un elemento delgado y
       repetido, se lee como borde aunque el encuadre la corte. Material propio y oscuro —con el
       tono de la pasarela las tablillas salían casi blancas y le robaban la vista a la casa.
    El patio pavimentado ayuda pero es secundario: va angosto y en grava cálida, no en losa gris.
  - **Vegetación baja hacia el mar, alta sólo hacia atrás** (tercera vuelta de la revisión:
    *"se puede bajar un poco los árboles, para que se vea una vegetación más real con el
    entorno"*, *"la vegetación en una playa es más vegetación baja... los árboles que hay en una
    playa o son palmeras o crecen hacia atrás de la playa"*, *"dejar como máximo arbustos chicos
    y que se alcanzara a ver la playa adelante"*, *"lo primordial es esa sensación de primera
    línea al mar"*). Tres cosas, y las tres se repiten en cualquier casa de playa:
    1. **Escalar las plantas contra su alto medido, no a ojo.** Las alturas nativas de los
       modelos de Poly Haven de este juego son: searsia 0,74–2,34 m, didelta 0,94–2,07, othonna
       0,46–1,97, rooibos 0,31–0,53, doca 0,02–0,08, cheiridopsis 0,17–0,27, flor 0,27–0,40, roca
       0,88. Están anotadas en el script. La versión anterior llevaba searsia a 1,5 y didelta a
       1,9 —matas de 3,5 y 3,9 m— y el cliente las leyó como árboles. Hoy el techo del jardín
       está en ~1,7 m.
    2. **El anillo de borde se parte en dos según hacia dónde mira**: `seto` (alto) hacia atrás y
       a los costados, `setob` (arbustos chicos, 0,4–0,8 m) hacia el mar, con
       `frente = clamp((-1.3 - y) / 5)` repartiendo el mismo peso entre los dos. El perímetro
       sigue dibujado en planta, pero no tapa la vista desde el deck ni desde el dron.
    3. **La orilla vuelve del -52 al -42** y la ladera de 20 a 18 m. -52 resolvía "no en la
       arena" pero sacaba la playa de cuadro, que era justo lo que más le gustaba de la primera
       versión. -42 deja los ~11 m de meseta que necesita el antejardín completo y la playa
       vuelve a entrar. La lección: **el antejardín se mide por lo que cabe entre el deck y el
       borde de la duna, no alejando la orilla hasta que entre**.
  - **Que no se vea cuadrado** (cuarta vuelta: *"que se vea más integrado al entorno y no tan
    cuadrado todo"*). El problema de fondo: patio, anillos y cerco se medían todos con
    `house_dist` crudo, o sea eran rectángulos redondeados concéntricos con la casa, y desde el
    aire el sitio se leía como una estampa geométrica pegada sobre la duna. Lo que lo arregla,
    todo junto en `sitio_hp()`:
    1. **Modulación angular** del radio: `lob = 1 + 0,17·sin(θ) + 0,11·sin(3θ) + 0,07·sin(5θ)`,
       y se divide `house_dist` por ella. Ensancha el sitio por unos lados y lo achica por
       otros. Con amplitudes más grandes (se probó 0,30/0,17/0,10) el patio se estira a 6 m por
       un lado y a 2 por el otro, y la casa queda flotando en una explanada: hay que quedarse
       corto.
    2. **Ruido de dos octavas y amplitud grande** sobre la distancia (±1,9 m contra los ±0,45 de
       antes): cada borde serpentea en vez de seguir la línea de la casa.
    3. **Anillos traslapados**, con rampas de 1,6 m y cada uno empezando antes de que termine el
       anterior: en la franja común conviven las dos tallas. Antes eran bandas limpias de 2 m y
       se veían como tres aros pintados alrededor de la casa.
    4. **La duna entra al sitio** al 35 % entre lo plantado (`w * (0,35 + 0,65·(1 − dentro))`).
       Eso es lo que cose las dos vegetaciones; sin ello hay una línea divisoria por más que el
       contorno serpentee.
    5. **El cubresuelos llega al deck** (el anillo bajo arranca en 0,9 m y se mete por encima de
       la grava). La explanada pelada alrededor es lo que hace ver la casa posada encima del
       terreno en vez de metida en él.
    6. **El cerco sigue la misma curva**, buscada por bisección sobre el radio desde el centro de
       la casa (`sitio_hp` es compartida), con las tablillas perpendiculares a la tangente y algo
       inclinadas al azar. En rectángulo era el elemento más cuadrado de la escena.
    7. **El borde de lo aplanado también serpentea** en `terrain_h`, si no la duna se levanta
       siguiendo un rectángulo redondeado y el escalón se ve desde el aire.
  - **La frondosidad baja hacia el mar, en degradado** (quinta vuelta: *"que las plantas que dan
    hacia el mar sean menos frondosas que las que están hacia el otro lado"*). El reparto por
    orientación ya existía pero era un **corte** en la línea de fachada y sólo afectaba al anillo
    exterior. Ahora es `mar = clamp((HC.y + 6 − y) / 16)`, un degradado continuo de todo el
    sitio: 1 en el extremo que mira al agua, 0 en el que mira al cerro. Con él **la misma franja
    se planta con dos juegos de especies**, y el peso se reparte entre los dos:
      - hacia el cerro, las de **hoja ancha**: searsia, didelta, othonna;
      - hacia el agua, las **ralas y finas**: rooibos, pastos y cheiridopsis, más chicas y más
        separadas (el anillo 2 pasa de atributo `j2` a `j2m`, el 3 de `seto` a `setob`).
    La duna de afuera también se ralea un 40 % hacia el agua, por lo mismo.
    Ojo con la cheiridopsis: en masa se lee como manchones pálidos, casi repollos, y el lado del
    mar se va a gris. El relleno de ese lado tiene que ser **pasto**, que es dorado y responde a
    la luz; la suculenta va de acento.
  - **El color y el encuadre** (sexta vuelta, y la primera que no es de paisajismo: *"puedes jugar
    con los contrastes de colores? Para q no se vean tan planas las imágenes en tonalidades???"* y
    *"y en el render darán la sensación de mirar a la playa? Como te comentaba que es la idea?"*,
    con la referencia `casa-cipres-2`: casa baja sobre una duna verde, mar en cuadro). Son dos
    problemas distintos y los dos vienen de la misma causa, que es propia de este emplazamiento.

    *El color.* Una duna del norte es monocroma por definición: arena, matorral seco, cerro pelado
    y casa de madera caen todos en el mismo ocre, y encima un cielo despejado que al mediodía es un
    degradado liso. No hay nada que corregir en la escena —está bien resuelta—, pero la foto sale
    plana. El contraste no puede venir del **valor** (subirlo quema la arena, que ya obliga a
    `exposure = −0,45`), así que viene del **color** y del **cielo**:
      1. **Separación de tintes por luminancia** en el compositor, antes del view transform:
         `luma → mix(SPLIT_FRIO, SPLIT_CALIDO) → MULTIPLY` sobre la imagen, con las sombras al azul
         del mar (0,84 0,93 1,13) y las luces al ámbar del sol (1,11 1,02 0,86), más `HueSat` a
         1,22. Es lo que hace la otra referencia que mandó (`casa-cipres-1`: hora azul afuera,
         interior encendido adentro).
      2. **Look `AgX - High Contrast`** en vez de *Medium High*.
      3. **`build_nubes()`**: cúmulos sobre una cúpula de radio 4 km. No es volumen —costaría
         carísimo y siempre se las ve de lejos—: es la proyección de un plano de nubes a 1.500 m
         sobre la cúpula, con la perspectiva resuelta en nodos (`x' = x·h/z`), así que se achatan y
         se apiñan hacia el horizonte en vez de repetirse del mismo tamaño por todo el cielo. Sólo
         la ven la cámara y los reflejos (`visible_shadow`, `visible_diffuse`,
         `visible_transmission` y `visible_volume_scatter` en falso), de modo que el sol del HDRI y
         toda la iluminación quedan exactamente igual. Cuesta ~5 % del cuadro. Es lo que más cambió
         la lectura: en formato vertical **dos tercios de la toma son cielo**, y un degradado liso
         ahí es, literalmente, la mitad del problema.
      4. **Luces interiores ×1,6 y visibles sólo por su luz** (`visible_camera = False`: si no, los
         paños de área salen flotando sobre el mar, y se veían). El interior ámbar contra el azul
         de afuera es el contraste que pide la referencia.
    - **Los paños de área hay que apagarlos para la cámara siempre**, no sólo en el corte de s3,
      que era donde estaba hecho.

    *El encuadre.* Aquí hay una restricción geométrica que conviene saber antes de perder tomas:
    **la fachada vidriada mira al mar y el cerro está enfrente**, así que no existe un ángulo que
    muestre la fachada y el mar a la vez. Mirando a la casa desde el mar, el fondo es el cerro; el
    mar sólo aparece mirando hacia él, y entonces lo que se ve de la casa es el testero ciego y a
    contraluz. Las dos tomas que Macarena vio estaban a 9,5 m de altura y miraban del mar al cerro:
    la casa se recortaba contra el cerro y del mar quedaba una franja pálida en el borde. Lo que
    funciona:
      - **`izq` y `der` bajas** (2,7–2,9 m, a la altura de quien camina por la duna) y abiertas
        hacia el este y el oeste, que es por donde la costa se curva (`shore_y` es una parábola) y
        el agua vuelve a aparecer al fondo. Bajarlas también saca el tercio de arena vacía que
        pesaba en el primer plano.
      - **`mar`**, nueva y la que responde la pregunta de frente: desde el living, el ventanal
        entero enmarcando el antejardín, la duna, la playa y el agua. Es la única toma que dice
        "desde aquí se mira el mar" sin pelear con la geometría. Tiene un rango dinámico que
        ninguna otra tiene, así que lleva su propia exposición y sus propias lámparas
        (`AJUSTE["mar"]`): expuesta para el mar, o el living se va al blanco anaranjado.
      - Las de atrás (`izq_atras`, `der_atras`) ya tenían el mar llenando y se quedan: con el
        interior encendido, la casa a contraluz pasa de leerse muerta a leerse habitada.
  - **El patio es gravilla de playa, no pavimento** (séptima vuelta: *"que el color gris del piso
    donde está la casa se vea menos cemento de ciudad y más playa"*). Iba con **losa y junta**, que
    es, literalmente, el dibujo de un pavimento urbano, y en un gris cálido tan desaturado que al
    lado de la arena leía frío. Ahora es conchuela y canto rodado: un Voronoi de escala 24
    (piedrecillas de ~4 cm) cuyo color de celda da un valor al azar por piedra, la mayoría arena
    tostada de la misma familia que la duna, la **conchuela clara en minoría** (si pesa más, el
    conjunto se lee como hormigón lavado, que es de donde se venía) y un 7 % de canto oscuro, más
    grano fino entre medio. Sin junta: la junta es lo que dibuja un pavimento.
    Las otras dos mitades del problema no eran el color:
      - el patio estaba **liso**, porque `sinveg` lo excluía de las ondas y del grano; ahora lleva
        su propio relieve, el canto rodado de la gravilla (`piedra.Distance`);
      - y estaba **pulido** (`roughness − 0,22`, que le daba brillo de hormigón afinado); la grava
        va mate, `+ 0,05`.
    El perímetro del sitio se sigue marcando —era lo que pedía la segunda vuelta— pero ahora por
    el **grano**: piedrecilla gruesa y lavada contra arena fina ondulada, no por un cambio a gris.
  - Roca suelta: en la primera versión iba a diez veces la de Huingán; con el jardín puesto vuelve
    a quedar por debajo de ella (0,030), porque ya no es el elemento que puebla el suelo.
  - Cerro lejano **sin bosque** salvo junto a las casas vecinas, que es donde hay riego.
  - Madera **blanqueada por el sol** (más clara y gris) y `diffuse_bounces` **3**: la fachada de
    acceso queda a contraluz todo el día —el sol viene del mar— y lo que la llena es el rebote de
    la arena clara. Es la misma excepción que la nieve, por la misma razón de albedo alto.

**Costa rocosa** (*Maitén*, "mar roca") — lo más cercano a Huingán: se hereda el océano completo
(oleaje en tres escalas, espuma por profundidad). Lo que cambia es la orilla: en vez de la
parábola suave de arena, una costa de **roca**. La firma visual es el **oleaje reventando contra
la piedra**: concentrar la espuma donde el agua golpea la roca y agregar salpicadura. Paleta más
oscura y fría que Huingán, roca húmeda con brillo especular en la zona de rompiente.
`cape_hill` y `white_cliff_top` calzan con ese carácter.

**Lago** (*Boldo*) — resuelto en `casa_boldo_3d.py`; lo que se aprendió, por si sirve para otra
escena de agua quieta:
- Se hereda el material de agua pero **no el oleaje de mar**: Ocean con escala 0,045, viento 3,2,
  *choppiness* **0** y sin espuma, más tres bumps mínimos en el shader. De la espuma queda sólo la
  línea mojada donde el agua toca la piedra. En el mar manda la espuma; en el lago, **los reflejos**.
- **Un lago tiene que cerrarse.** Si se deja el plano de agua al horizonte del mar de Huingán, se
  lee como mar. Acá el agua es una elipse (`lake_d`, 1400 × 860 m) con cerros alrededor por los
  cuatro lados, y la malla del terreno llega más allá del agua en todas direcciones.
- La **ribera opuesta** no es fondo, es tema: se refleja, así que es media imagen. Cerros que
  arrancan en el agua, bosque cerrado, y cordillera detrás.
- **Los árboles de relleno no sirven.** Las copas de esferas desplazadas que bastaban de fondo en
  Huingán acá se ven dos veces (la real y la del reflejo) y cantan. Hay que usar modelos de verdad,
  como en Peumo: `tools/get_assets_lago.sh` baja fir, pine, island_tree y tree_small de Poly Haven
  (1,3 GB), en dos bandas de detalle, más sotobosque. Fue el cambio que más movió la aguja.
- **Recalibrar la bruma.** La de Huingán (0,62 con escala 900 m) está hecha para fundir el mar con
  el cielo, y a 860 m dejaba la ribera de enfrente lavada. Quedó en 0,40 con escala 1900 m.
- **Mar adentro, agua opaca.** Es lo que se ve en un lago de verdad (el fondo se pierde a los
  pocos metros) y además arregla una banda de sal y pimienta que salía a media distancia: el agua
  de Huingán es un Mix Shader entre transparente (fondo casi negro) y reflejo (cielo claro), y la
  elección de rama se resuelve por rayo, así que con esa diferencia de brillo la varianza no la
  tapan ni 32 muestras ni el denoiser (recién se limpiaba a 128). Donde el agua pasa de 5 m de
  hondo va **un solo Principled oscuro**: una rama, sin varianza. Costó cuatro intentos
  equivocados —rugosidad, bump del lecho, normales del Ocean, rebotes de transparencia—, y lo que
  lo encontró fue apagar el objeto del agua y ver que la banda desaparecía.
- **Apagar los rizos del agua con la distancia** (`ShaderNodeCameraData` → *View Z Depth*): a más
  de 200 m el bump de los rizos se convierte en lija de píxel y el agua pierde el espejo.
- Un **muelle** que entre al agua: es lo único vertical cerca de la cámara que el reflejo duplica,
  y de paso cuenta la casa (todo apunta al agua).

**Nieve** (*Peumo* y *Roble*) — familia nueva, sin base hecha. Tres cosas que deciden si la nieve
se ve real o de plástico:
1. **Subsurface scattering en el material de nieve.** Es lo más importante. Sin translucidez la
   nieve se lee como yeso blanco. Con SSS leve aparece el brillo interno que la delata como nieve.
2. **Sombras azules.** La nieve en sombra está iluminada solo por el cielo, así que vira a azul.
   Sale gratis si el cielo físico y el HDRI están bien calzados (§3), pero hay que verificarlo en
   las fotos de aprobación: si las sombras salen grises, algo está mal.
3. **Rebotes.** La nieve tiene albedo altísimo y rebota muchísima luz. Acá conviene subir
   `diffuse_bounces` de 2 a 3; es la única excepción a los ajustes del §3.
   Además, cuidado con la exposición: una escena casi toda blanca se quema fácil con AgX.
- *Peumo* (**bosque nevado**): nieve cargada sobre las ramas, no solo en el suelo. Bosque cerrado
  y oscuro que contrasta con el blanco, bruma entre los troncos, luz difusa de día nublado.
- *Roble* (**centro de ski**): lo opuesto — ladera abierta, amplia y luminosa, huellas y marcas
  en la nieve, y contexto de montaña a lo lejos (pistas, andariveles). Más cielo en cuadro.

### Marca

Azul Origen `#011E2F`, Niebla `#F1F4F3`, Verde Pino `#3C4A3E`, Madera `#A9764A` (sin negro ni
blanco puros). Fuentes Fraunces / Work Sans / IBM Plex Mono en `assets/fuentes/`, logo en
`assets/marca/`. Texto mínimo 22 px a 720x1280.

Marca Neorigen para cualquier gráfica: Azul Origen `#011E2F`, Niebla `#F1F4F3`, Verde Pino
`#3C4A3E`, Madera `#A9764A` (sin negro ni blanco puros). Fuentes Fraunces / Work Sans /
IBM Plex Mono en `assets/fuentes/`, logo en `assets/marca/`. Texto mínimo 22 px a 720x1280.

---

## 6. Operación de renders largos

Un modelo completo son **~17 h de CPU** en 4 núcleos (~100 s por cuadro). Leer también
"Renders de video (largos)" y "Entorno en un contenedor nuevo" en `CLAUDE.md`. Lo esencial:

- **Mantener un proceso vivo en segundo plano** mientras dure el render (`run_in_background`,
  `timeout` 7200000, un `while` que espera mientras viva Blender). Sin eso el contenedor se
  suspende y el render se corta. Tiene **tope duro de 2 h**: re-armarlo preventivamente pasados
  ~90 min, lanzando uno nuevo (el viejo muere solo).
- Lanzar Blender **separado de la sesión**: `setsid nohup ... &`.
- Programar además un `send_later` de respaldo. Cada despertar: revisar, relanzar si hace falta,
  re-armar el guardián y volver a programar.
- **Es reanudable.** Si se corta: borrar los marcadores vacíos
  (`find frames_<nombre>/<sec> -name "f_*.png" -size -10k -delete`) y relanzar el mismo comando.
  Sigue desde el último cuadro. Los cuadros en disco sobreviven al reinicio del contenedor.
- Para saber si Blender vive, **no** usar `pgrep -f` con el texto del comando de espera (se
  encuentra a sí mismo): `ps aux | grep "vista dron" | grep -v grep`, y mirar `uptime`
  (0 min = el contenedor se reinició, hay que relanzar).
- Avance legible en `PROGRESO_RENDER.txt` (ruta fija, se reescribe cada 60 s) y miniatura del
  último cuadro en `PROGRESO_ultimo_cuadro.jpg`. Son mejores para que el usuario mire el avance
  que la salida de un proceso en segundo plano, que muere cada 2 h.

---

## 7. Checklist antes de dar un modelo por terminado

- [ ] Fotos de varios ángulos entregadas y **aprobadas por el usuario antes** de renderizar video.
- [ ] Cuadro de prueba revisado antes de cada sección larga.
- [ ] Las 5 secciones completas, cada una con su MP4.
- [ ] Secuencia concatenada **sin recodificar**: 1008 cuadros, 42 s.
- [ ] Empalmes invisibles salvo el de s4, que es intencional.
- [ ] Ninguna puerta ni ventana leída como agujero: hojas cerradas sobre su bisagra, vidrios
      sin duplicar y cantos de vano forrados (CLAUDE.md, revisión 1).
- [ ] Suelo alrededor de la casa limpio en un cuadro con el techo a medio abrir: la sombra de
      la casa completa y ningún marco de ventana volando (§3, el corte es sólo para la cámara).
- [ ] s4 regenerada sobre el último cuadro de s3 **de este render**, no de uno anterior.
- [ ] Sin textos ni rótulos.
- [ ] MP4 commiteados y empujados; los PNG y los `.zip` de entrega **no** van al repo.
- [ ] Si el usuario pidió un ZIP: `zip -j output/casa_<nombre>_videos.zip output/casa_<nombre>_*.mp4`
      y entregarlo con `SendUserFile` junto a la secuencia suelta.
