# Renders 3D Neorigen

Escenas de Blender (Cycles) generadas por script: `casa_lingue_3d.py`, `casa_huingan_3d.py`,
`casa_peumo_3d.py`, `casa_boldo_3d.py` y `casa_cipres_3d.py`.

## Si piden "hacer el modelo de Casa X"

**Leer `RECETA.md` antes de empezar.** Tiene el flujo completo (STL → escena → 5 secciones de
dron → secuencia de 42 s), la receta de realismo que se afinó en Casa Huingán, cómo funciona el
recorrido de dron y el emplazamiento de cada casa con lo que hay que cambiar en cada una.

Emplazamiento de cada casa, en orden de trabajo (detalle en `RECETA.md` §5):

1. Lingue — campo ✅
2. Huingán — playa ✅
3. Peumo — nieve en el bosque ✅
4. Boldo — lago ✅
5. Mañío — playa urbanizada
6. Roble — nieve tipo centro de ski
7. Maitén — mar roca
8. Coihue — campo, que se note el trigo
9. Ciprés — playa del norte, **con antejardín** ✅

⚠️ El primer Ciprés (campo al atardecer) **no** corresponde a su emplazamiento y está archivado
en `archivo/cipres_v1/`: no partir de ahí, Ciprés se rehace desde Huingán.

**`PENDIENTES.md`** dice qué falta para cada casa antes de poder empezar, con las medidas reales
de cada STL. Los STL están en `stl/` (ya están los nueve) y los HDRI de todas las familias
ya se bajan con `tools/get_assets_hdri.sh`.

**Si el modelo llega como OBJ y no como STL** (le pasó a Ciprés: el Drive tiene
`ImageToStl.com_Modelo+Casa++Cipres.zip`, un OBJ de 439 MB partido en 982.332 objetos de una cara),
pasarlo por **`tools/obj_a_stl.py`**: funde la malla y escribe el STL binario que espera el resto
del flujo. Y aprovechar lo que el OBJ trae de más: los materiales con `d < 1` **son los vidrios**,
y el conversor guarda sus planos en `assets/<casa>/materiales_<casa>.json`. Sin eso, el vidrio hay
que adivinarlo por el espesor y sale mal (las mamparas de baño miden 1 cm, igual que las caras de
una hoja de puerta: se clasifican como madera).

**Las plantas sin cotas de la sección 4 no hay que pedirlas**: el sitio las publica y
`tools/get_planos_web.py` las baja a `assets/<casa>/planta_sin_cotas.png`. Están **las nueve**:
la de Ciprés era la que faltaba y apareció publicada el 17-12-2026, así que ya no se le pide al
cliente. Huingán y Peumo conservan su PDF del Drive, que es el que está
calibrado en sus `tools/plano_*.py`. Ojo: las nuevas son **PNG**, así que el `plano_<casa>.py` de
cada casa abre la imagen directo en vez de pasarla por `pdftoppm`.

Los STL de SketchUp traen **restos sueltos y el origen desplazado**, que rompen el encuadre
adaptable: correr `python3 tools/medir_stl.py stl/*.stl` antes de escribir cualquier extractor.

**`ENGANCHES.md`** tiene el gancho narrativo de cada casa (qué la hace distinta: la mariposa de
Huingán, el testero vidriado de Peumo, la pendiente de Roble). El enganche decide qué mira el
dron, así que conviene leerlo antes de ajustar el recorrido.

**Nunca renderizar video de entrada.** Primero mandar fotos fijas desde varios ángulos (~10 min)
y esperar el visto bueno del usuario; recién ahí lanzar el render largo (~17 h). Los ajustes de
luz, materiales o vegetación se hacen sobre las fotos, no sobre el video.

Si la casa pedida no está en esa tabla y no dicen dónde va, **preguntar el emplazamiento antes de
renderizar**: es lo único que no se deduce del STL y equivocarse cuesta horas.

**Si la casa tiene más de un piso, el barrido del corte de s3 pausa tres segundos en cada piso**,
uno por uno (en una de dos pisos: arriba y después abajo), para que el usuario pueda rotular cada
nivel con flechas en edición. Lo que se detiene es el corte, **no la cámara**: el dron tiene que
seguir volando. El detalle de cómo se hace —las dos líneas de tiempo, el desfase acumulado y la
bisección que cierra el recorrido en el cenital— está en `RECETA.md` §1. Y s4 muestra las dos
plantas lado a lado, no sólo la baja.

## Dos revisiones obligatorias en toda casa

Las dos han aparecido en varios modelos, las dos se ven recién en el render y las dos cuestan
horas de rehacer. Revisarlas **antes** de lanzar cualquier render largo.

**1. Puertas y ventanas que "no aparecen".** Un vano que se ve negro en el render **no** quiere
decir que esté vacío. Los STL de SketchUp traen las hojas de puerta *abiertas 90° hacia adentro*
—la hoja está entera, con bisagras y manillas, pero de canto a la cámara no se ve— y vidrios
**sin marco** con el interior a oscuras detrás. Las dos cosas se leen como agujeros y el cliente
las marca. Antes de modelar lo que "falta", **tirar rayos contra el modelo** y listar las piezas
por material y por componente conexa (`bpy.context.scene.ray_cast`, y las cajas por objeto):
poner un vidrio nuevo donde ya hay uno deja los dos paños anidados y Cycles atraviesa cuatro
caras en vez de una. Lo que sí corresponde es cerrar la hoja del propio modelo sobre su bisagra
(`cerrar_puerta_acceso()`) y forrar por dentro el canto del vano (`forrar_vanos_ventanas()`), que
si no cada ventana queda con un marco pálido alrededor y la casa se ve de maqueta. Para decidir
qué paño es ventana: agrupar el vidrio en componentes conexas, quedarse con las que tienen aire
libre de un lado (un rayo de 25 m que no choca con nada) y de ésas con las que además tienen muro
alrededor del hueco —ese segundo filtro es el que descarta la mesa de vidrio de la terraza—, y
forrar **sólo los paños rectangulares**, que los triángulos del frontón armados sobre su
rectángulo envolvente dibujan una tira negra sobre el faldón del techo.

**2. El corte del plano no puede comerse las sombras.** El corte de s3 tiene que valer **sólo
para los rayos de cámara** (`Light Path > Is Camera Ray`). Si no, lo que queda sobre el plano
deja de existir también para el sol: el techo no proyecta sombra, pero los vidrios sí, y quedan
**los marcos de las ventanas volando sobre el suelo**, despegados de la casa y cada vez más
arriba a medida que el corte sube. El corte es un recurso de presentación, no un agujero en la
casa. Cómo revisarlo está en `RECETA.md` §3; hoy lo tiene resuelto **`casa_cipres_3d.py`**
(`section_groups()` y la lista `PODABLES`), así que al partir una casa nueva desde Lingue,
Huingán, Peumo o Boldo hay que llevarse el arreglo desde ahí.

## Renders de video (largos)

- Siempre que se renderice un video, dejar un proceso activo en segundo plano mientras dure
  el render (p. ej. un bucle `while` que espera los cuadros, con `run_in_background` y el
  timeout máximo, re-armándolo cuando expire). Si la sesión queda inactiva, el contenedor
  se suspende o reinicia y el render se corta.
- Lanzar Blender separado de la sesión (`setsid nohup ... &`) y programar además una
  revisión con `send_later` como respaldo.
- El render es reanudable (`use_overwrite = False`): si se corta, borrar los cuadros
  marcadores vacíos (< 10 KB) y relanzar el mismo comando; sigue desde el último cuadro.
- Para saber si Blender sigue vivo no usar `pgrep -f` con el mismo texto del comando de espera
  (se encuentra a sí mismo); usar `ps aux | grep "<patrón>" | grep -v grep` y mirar `uptime`
  (0 min = el contenedor se reinició y hay que relanzar).
- Para acortar un render largo se puede **repartir una sección entre varios contenedores**:
  `--desde N --hasta M` recorta sólo lo que se renderiza (las poses y la nieve acumulada se
  calculan igual para toda la sección, así que los cuadros salen idénticos). Cada contenedor arma
  su tramo con `tools/armar_video.sh` y después se pegan sin recodificar con el demuxer `concat`
  de ffmpeg: el look de `armar_video.sh` no depende del tiempo (la viñeta va con
  `lt(t,1000)`), así que los pedazos quedan con la misma corrección de color.
  Para repartir bien hay que medir el costo cuadro a cuadro en `render.log`, no suponerlo: en la
  sección del corte no crece parejo, hace una loma (en Peumo, 3,3 min/cuadro con el techo cerrado,
  6,5 min con el techo a medio abrir —el interior se ilumina sólo de rebote por una abertura
  parcial— y 3,3 otra vez cuando queda abierto del todo). Partir por la mitad en cantidad de
  cuadros le deja toda la meseta cara a un contenedor.
  Para verificar un empalme, medir sobre los **PNG crudos**, no sobre los MP4: H.264 predice entre
  cuadros vecinos y achica la diferencia entre los pares que están dentro de un mismo archivo
  (x0,82 de media, más cuanto menor la diferencia real), mientras que el par del empalme cruza dos
  codificaciones y no recibe ese descuento. Medido así, el empalme de Peumo leía un +30 % contra
  sus vecinos y en crudo era un +10 %, dentro de la variación de la serie.
  Y para comparar un mismo cuadro rendido en dos contenedores **no sirve el md5 del PNG**: Blender
  escribe `tEXt Date` y `tEXt RenderTime` adentro, así que el hash difiere siempre aunque los
  píxeles sean idénticos. Comparar el volcado crudo:
  `ffmpeg -i f.png -f rawvideo -pix_fmt rgb24 f.raw && md5sum f.raw`. Ojo que entre contenedores
  distintos ni el crudo coincide exacto (el núcleo de Cycles que elige la CPU del host cambia el
  último bit); lo que importa es la magnitud, y en Peumo quedó por debajo del ruido de
  codificación de un cuadro contra su propia versión en el MP4 (1,72 contra 1,95 de media).
  Y la vara tiene que ser **local**: la diferencia entre cuadros vecinos no es constante a lo largo
  de una toma (cambia con la velocidad de la cámara), así que el empalme se compara contra sus
  vecinos inmediatos y no contra una base medida en otra parte del clip. En s5 de Peumo la base era
  5,9 al principio y 7,8 junto al empalme: con la base vieja, un empalme limpio (+1,2 %) habría
  leído +31 %.
- Armar el MP4 con `tools/armar_video.sh` (`LOOK=dia` para Casa Lingue).
- Video de recintos de Lingue: `casa_lingue_3d.py -- --vista corte --res 720x1280 --samples 20
  --frames 1-264`, luego `tools/video_corte.py frames_recintos frames_recintos_post` y
  `VIGNETA_HASTA=11 LOOK=dia tools/armar_video.sh frames_recintos_post output/casa_lingue_recintos.mp4 24`.
  Versión sin rótulos ni textos (para editar el reel): `tools/video_corte.py frames_recintos
  frames_recintos_limpio --sin-textos` y armar `output/casa_lingue_recintos_limpio.mp4` igual.
- Reel continuo de Lingue (una sola toma de dron, sin textos): conectores con
  `PY=<python con bpy> setsid nohup tools/render_reel.sh c1 c3 c4 &` (casa_lingue_3d.py --vista reel;
  avance legible en PROGRESO_RENDER.txt con `setsid nohup tools/progreso_render.sh &`), plano azul con
  `tools/video_corte.py frames_recintos frames_reel/plano --sin-textos --papel azul --hold 48
  --vuelta frames_reel/c3/f_0001.png`, luego `tools/reel_continuo.py frames_reel/continuo` y
  `VIGNETA_EXPR='<la que imprime>' LOOK=dia tools/armar_video.sh frames_reel/continuo
  output/casa_lingue_reel_continuo.mp4 24`.
- Marca Neorigen en gráficas: Azul Origen #011E2F, Niebla #F1F4F3, Verde Pino #3C4A3E, Madera #A9764A
  (sin negro ni blanco puros); Fraunces / Work Sans / IBM Plex Mono desde `assets/fuentes/`
  (instancias con `tools/instanciar_fuentes.py`), logo en `assets/marca/`. Texto mínimo 22 px a 720x1280.
- Casa Peumo (nieve en el bosque): `casa_peumo_3d.py` (casa desde el STL con `tools/extraer_peumo_stl.py`;
  recursos de Poly Haven con `tools/get_assets_nieve.sh`, 1,3 GB). Mismas cinco secciones que Huingán:
  `setsid nohup tools/render_peumo.sh s1 [s2 ...] &`, o Blender directo con `--desde/--hasta` para
  repartir una sección entre contenedores. s4 = `tools/plano_peumo.py`, con las constantes de la
  lámina calibradas por `tools/calibrar_planta.py`. La nieve cayendo va **sólo en s5** y en diagonal;
  `--techo` gradúa cuánta nieve queda en el techo (0,28 es la elegida).
- Casa Boldo (lago): `casa_boldo_3d.py` (casa desde el STL con `tools/extraer_boldo_stl.py`;
  árboles y sotobosque de Poly Haven con `tools/get_assets_lago.sh`, 1,3 GB, y el matorral y las
  rocas con `tools/get_assets_playa.sh`). Fotos de aprobación con `tools/fotos_boldo.sh`
  (`output/boldo_propuesta/`), secciones con `setsid nohup tools/render_boldo.sh s1 [s2 ...] &`.
  El agua va casi espejo y la ribera de enfrente es tema, no fondo: se refleja.
  **Completa**: las cinco secciones, `output/casa_boldo_secuencia.mp4`, 1214 cuadros, 50 s. Dura
  más que los 42 s de la receta porque es de dos pisos y los dos se muestran:
  - **Pausa en el segundo piso, dentro de s3.** La regla general (`RECETA.md` §1) es que el barrido
    pause en cada piso. Boldo la cumple con **una sola pausa programada**: la del primer piso sale
    sola, porque el corte satura en `CUT_LOW` en el cuadro 275 de 312 y se queda ahí 1,58 s, más
    1 s de `HOLD0` al principio de s4 = 2,6 s con el primer piso abierto y limpio, contra los
    3,04 s de la pausa explícita del segundo.
    El barrido del corte pasa por el 2do piso en un
    suspiro; la revisión pidió quedarse ahí para poder rotularlo con flechas en edición, **con el
    dron andando, no congelado**. Así que lo que se detiene es el corte, no la cámara: desde el
    cuadro 121 de s3 (`PAUSA_DESDE`, corte en z = 4,1 m —el techo ya salió entero y las camas de
    arriba se ven— ) el corte se queda quieto 72 cuadros (`PAUSA_N`, 3 s) mientras la cámara sigue
    su recorrido, y después el corte retoma desde donde quedó, tantos cuadros de ruta más atrás como
    avanzó la cámara mientras tanto. La sección pasa a durar 312 cuadros recorriendo **la misma
    ruta**: la cámara va a `PAUSA_V` = 0,40 de su velocidad durante la pausa (sube de 63° a 76° de
    elevación: se nota de sobra que vuela) y a ~0,8 en el resto, con 18 cuadros de frenada y de
    aceleración. La velocidad de crucero del tramo final se despeja por **bisección** para que el
    recorrido cierre justo en el cenital: el último cuadro es el mismo que el de s3 y la sección 4,
    que se arma sobre él, no cambia (`plano.json` coincide a 0,01 px). Los cuadros hasta el 121
    quedan a velocidad 1 y con el mismo corte, o sea **idénticos a los de s3**: se reaprovechan tal
    cual (`use_overwrite = False` los salta) y sólo se renderizan los 191 de ahí en adelante.
    Es la sección `s3p`: `setsid nohup tools/render_boldo.sh s3p &`, después de poblar
    `frames_boldo/s3p/` con enlaces duros a los 121 primeros cuadros de `frames_boldo/s3/`.
    No sirve congelar un cuadro —se probó y el usuario lo rechazó: el dron se queda pegado— ni
    frenar la cámara junto con el corte, porque para estirar a 3 s la ventana en que el 2do piso se
    ve limpio (corte entre 4,3 y 3,9 m, siete cuadros de ruta) la cámara tendría que ir a un décimo
    de su velocidad, que a ojo es lo mismo que estar detenida.
  - **s4 muestra las dos plantas, sin girarlas.** Es la lámina con la que cierra Casa Lingue: 1er
    piso a la izquierda, 2do entrando por la derecha, bloque de título y logo, en Azul Origen con
    líneas Niebla. La planta aparece primero calzada sobre la casa de la cenital y el paso a la
    lámina **pasa por el azul limpio**, sin fundido cruzado: calzada está apaisada y en la lámina va
    vertical, y un cruce deja los dos dibujos del mismo piso superpuestos en distinta orientación.
    Lado a lado cada piso queda a 39 px/m y no lleva cápsulas de rótulo: a 22 px —el mínimo de
    marca— un "Dormitorio 1" mide cuatro metros de planta. Los nombres impresos del dibujo quedan
    de letra chica, y los recintos de arriba se señalan en la pausa del barrido 3D.
  s4 = `tools/plano_boldo.py`, con la lámina en PNG (`assets/boldo/planta_sin_cotas.png`, bajada
  del sitio): abre la imagen directo en vez de rasterizar un PDF, y por eso engrosa las líneas con
  MinFilter(3) y no (9) —la lámina del sitio son ~77 px/m contra los 374 px/m de un PDF a 300 dpi,
  así que con 9 las paredes salían de doce centímetros—. Cada piso tiene **sus propias** constantes
  (76,8 y 79,1 px/m: los dos dibujos de la lámina no están a la misma escala), de
  `tools/calibrar_planta.py`, que recibe el ancho y el fondo de la casa por argumento y acepta
  `FRANJA=0.13` para que la banda azul de marca no le compita al dibujo en la correlación; a lo que
  imprime hay que sumarle lo recortado (210 filas, y 700 columnas para el piso de la derecha).
  Costo medido, útil para repartir: el cuadro no vale lo mismo a lo largo del recorrido. De lejos
  sobre el agua son ~29 cuadros/hora; acercándose baja a 21 (entra más bosque y más reflejo); en
  la cenital sube a 38, porque desde arriba casi no entra bosque. s1 tardó 9,5 h, s2 8 h, s3 7 h
  y s5 6 h, en cuatro núcleos.
- Casa Ciprés (playa del norte, seca): `casa_cipres_3d.py`, heredada de Huingán. El modelo llegó
  como OBJ: `tools/obj_a_stl.py` → `stl/Modelo Casa Cipres.stl` → `tools/extraer_cipres_stl.py` →
  `assets/cipres/casa.blend`. Misma planta que Huingán (12,18 × 9,24) pero **techo de una sola
  agua** que sube a lo ancho de la fachada del mar (2,58 → 5,27 m) y piso en z = 0,00 sobre
  pilotes de 0,545. Recursos: `tools/get_assets_playa.sh`. HDRI **secluded_beach**, no
  flamingo_pan (ver `RECETA.md` §5). Secciones con
  `setsid nohup tools/render_cipres.sh s1 [s2 ...] &`. Es la primera casa con las **dos revisiones
  obligatorias resueltas**: `forrar_vanos_ventanas()` (los paños del frente vienen sin marco) y el
  corte sólo para rayos de cámara. No necesita `cerrar_puerta_acceso()`: en este modelo las hojas
  vienen cerradas, y `--vista puertas` lo verifica listándolas contra el plano de su muro.
  Fotos de aprobación con `tools/fotos_cipres.sh` (`output/cipres_propuesta/`).
  **s4 = `tools/plano_cipres.py`, y muestra sólo el primer piso.** La lámina del sitio trae
  "PRIMER PISO" y "SEGUNDO PISO", pero el modelo que llegó del Drive es de **un piso con doble
  altura**: medida la geometría de `assets/cipres/casa.blend`, sobre 1,9 m no hay nada construido
  salvo la lámpara colgante. Poner las dos plantas como en Boldo enseñaría un nivel que el
  recorrido 3D no tiene. Por lo mismo s3 **no** lleva la pausa por piso de la receta.
  Y sus tres números de calibración no los encuentra `tools/calibrar_planta.py` solo: converge a la
  escala correcta pero se va de posición, porque la duna y el matorral dan más gradiente que las
  paredes. Hubo que acotar la búsqueda a escalas posibles y al dibujo caído sobre la casa. La
  lámina además va **espejada en vertical** (su eje Y crece hacia abajo, al revés que el PDF de
  Huingán) y engrosada con MinFilter(3): a 56 px/m, un (9) deja paredes de 16 cm.
  **La casa no va apoyada en la arena.** La primera versión seguía la receta al pie ("arena y roca
  desnudas") y la revisión del cliente la rechazó: *"no se construye arriba de arena"*, *"debe ir
  más atrás, tiene que tener un antejardín y desde ahí hacia la playa"*, *"en la playa pero no en
  arena desértica"*. Se alejó la orilla (`SHORE_Y` −52, `SLOPE_W` 20), se plantó un antejardín
  continuo de ~18 m alrededor de la casa, se apagaron las ondas de viento donde hay jardín y se
  agregaron dados de hormigón bajo cada pilote (`build_fundaciones()`).
  **Y el sitio se marca con el patrón de plantación, no con el pavimento** (segunda vuelta de la
  misma revisión): tres anillos concéntricos con la casa y graduados en altura —patio de grava,
  cubresuelos, arbustos medianos, seto alto— continuos y parejos, contra una duna rala y en
  manchones afuera; más un cerco de tablillas (`build_cerco()`) en los tres lados del mar. Ese
  contraste de patrón es lo que dibuja el perímetro; el cambio de suelo solo no alcanza.
  **Y la vegetación va baja hacia el mar**: el anillo de borde se parte en `seto` (alto, atrás y
  a los costados) y `setob` (arbustos chicos, hacia la playa), y las escalas de cada especie se
  fijan contra su **alto medido** —están anotados en el script— porque a ojo salían matas de 3,9 m
  que el cliente leyó como árboles. La orilla quedó en −42 (no −52): más lejos la playa se va de
  cuadro y se pierde la primera línea al mar, que es lo que más les gusta.
  **Y nada de eso puede medirse con `house_dist` crudo**, que da rectángulos concéntricos con la
  casa: el sitio se lee como una estampa geométrica sobre la duna. `sitio_hp()` le suma una
  modulación angular suave y ruido de dos octavas, los anillos se traslapan, la duna entra al 35 %
  entre lo plantado y el cerco sigue esa misma curva por bisección. Es lo que pide la revisión
  *"que se vea más integrado al entorno y no tan cuadrado todo"*.
  **Y la frondosidad baja hacia el mar en degradado** (`mar`, continuo sobre todo el sitio, no un
  corte en la fachada): la misma franja se planta con hoja ancha hacia el cerro y con especies
  ralas y finas hacia el agua. En ese lado el relleno va con **pasto**, no con suculenta, que en
  masa se lee como manchones pálidos.
  **Y el color y el encuadre** (sexta vuelta, la primera que no es de paisajismo): *"puedes jugar
  con los contrastes de colores? Para q no se vean tan planas las imágenes en tonalidades???"* y
  *"¿darán la sensación de mirar a la playa?"*. Una duna del norte es monocroma de suyo, así que
  el contraste viene del color, no del valor: separación de tintes por luminancia en el
  compositor (`SPLIT_FRIO`/`SPLIT_CALIDO` + `HueSat`), look `AgX - High Contrast`, luces
  interiores ×1,6 —y `visible_camera = False`, que si no los paños de área salen flotando sobre
  el mar— y sobre todo **`build_nubes()`**: cúmulos proyectados sobre una cúpula de 4 km, sin
  volumen, visibles sólo para cámara y reflejos, que no tocan la iluminación y cuestan ~5 %. En
  vertical dos tercios del cuadro son cielo y un degradado liso ahí es media imagen plana.
  Del encuadre: **la fachada vidriada mira al mar y el cerro está enfrente**, así que ningún
  ángulo muestra la fachada y el mar a la vez. `izq` y `der` bajaron a 2,7–2,9 m y se abrieron
  al este y al oeste, donde la costa se curva y el agua reaparece, y se agregó **`mar`**: desde
  el living, el ventanal entero enmarcando la duna, la playa y el agua, con exposición propia
  (`AJUSTE`) porque tiene un rango dinámico que ninguna otra toma tiene.
  **Y el patio es gravilla de playa, no pavimento** (séptima vuelta: *"que el color gris del piso
  donde está la casa se vea menos cemento de ciudad y más playa"*): iba con losa y junta, que es
  el dibujo de un pavimento urbano. Ahora es conchuela y canto rodado por Voronoi, con la
  conchuela clara en minoría, relieve propio y acabado mate —estaba liso y pulido, que era la
  otra mitad del problema—. El perímetro se sigue marcando, pero por el grano.
  El detalle y lo que no funcionó están en `RECETA.md` §5 — leerlo antes de emplazar
  **cualquier** casa en una duna.
- Casa Huingan (playa): `casa_huingan_3d.py` (casa desde el STL con `tools/extraer_huingan_stl.py`; recursos de
  Poly Haven con `tools/get_assets_playa.sh`). Recorrido de dron por secciones (`SECCIONES` en el script):
  `setsid nohup tools/render_huingan.sh s1 [s2 ...] &` (cuadros en `frames_huingan/<sección>/`, avance en
  PROGRESO_RENDER.txt). El dron se aleja o acerca solo para que la casa ocupe siempre el mismo ancho de pantalla.
  Orden: s1 (aproximación) → s2 → s3 (corte, cenital) → s4 = `tools/plano_huingan.py` (planta sobre la cenital,
  post 2D desde el último cuadro de s3) → s5; MP4 de cada sección con `LOOK=dia tools/armar_video.sh`.

## Entorno en un contenedor nuevo

Los contenedores son efímeros: al empezar una sesión en uno nuevo hay que rearmar esto antes de
renderizar (nada de ello va al repo, son ~650 MB).

- Blender: instalar el módulo `bpy` en un venv, **fijando `bpy==5.0.1`, que sólo tiene rueda para
  Python 3.11**: `python3.11 -m venv venv-bpy && ./venv-bpy/bin/pip install bpy==5.0.1`. Luego usar
  `PY=$PWD/venv-bpy/bin/python` en los scripts de render. Verificar con
  `./venv-bpy/bin/python -c "import bpy; print(bpy.app.version_string)"`.
  **No tomar la última versión de bpy.** Con 5.2.3 (cp313) `casa_peumo_3d.py` no corre: aborta en
  `nevar()` con `NodeSocketInt.default_value expected an int type, not float` (lo vieron dos
  contenedores al rearmar el entorno desde esta receta, que antes decía 5.2.3). Si hace falta
  subir de versión, los enteros que van a sockets de Geometry Nodes hay que castearlos a `int`.
  Todas las secciones de una casa tienen que renderizarse **con la misma versión de bpy**: si se
  reparte una sección entre contenedores y uno usa otra versión, la diferencia se ve justo en el
  empalme.
  Si `pip install` se cuelga resolviendo dependencias, bajar la rueda directo de
  `pypi.org/pypi/bpy/json` con `curl -sSL -C -` y darle el nombre canónico (pip rechaza otro).
- Librerías gráficas: `bpy` aborta con SIGABRT sin ellas, aunque Cycles renderice en CPU.
  `apt-get install -y libegl1 libgl1 libglx-mesa0 libgl1-mesa-dri libxi6 libxrender1 libxxf86vm1
  libxfixes3 libsm6 libice6 libxkbcommon0 libwayland-client0`. Los avisos `EGL_BAD_MATCH` que
  quedan son inofensivos (no hay pantalla): el render igual se guarda.
- Recursos de Poly Haven de Huingan (251 MB, en .gitignore): `tools/get_assets_playa.sh`.
- Recursos de Boldo: `tools/get_assets_playa.sh` (matorral y rocas) **y**
  `tools/get_assets_lago.sh` (árboles y sotobosque, 1,3 GB), más
  `tools/get_assets_hdri.sh lago`.
