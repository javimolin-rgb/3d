# Renders 3D Neorigen

Escenas de Blender (Cycles) generadas por script: `casa_cipres_3d.py`, `casa_lingue_3d.py` y
`casa_huingan_3d.py`.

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
9. Ciprés — playa del norte (más seco) ⚠️

⚠️ El primer Ciprés (campo al atardecer) **no** corresponde a su emplazamiento y está archivado
en `archivo/cipres_v1/`: no partir de ahí, Ciprés se rehace desde Huingán.

**`PENDIENTES.md`** dice qué falta para cada casa antes de poder empezar, con las medidas reales
de cada STL. Los STL están en `stl/` (falta solo el de Ciprés) y los HDRI de todas las familias
ya se bajan con `tools/get_assets_hdri.sh`.

**Las plantas sin cotas de la sección 4 ya no hay que pedirlas**: el sitio las publica y
`tools/get_planos_web.py` las baja a `assets/<casa>/planta_sin_cotas.png` (ocho de las nueve;
Ciprés no tiene planta publicada). Huingán y Peumo conservan su PDF del Drive, que es el que está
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

Y al cerrar una hoja sobre su bisagra hay **dos** formas de errarle, las dos vistas en Coihue y
las dos dejan el vano abierto en el render con el interior iluminado detrás:

- *Elegir el lado equivocado.* Pedir sólo "muro a izquierda y a derecha" para reconocer un vano
  no alcanza: una hoja metida en medio de un muro entero encuentra muro pegado por los dos
  lados, o sea holgura casi cero, que es justo lo que premia el criterio de "la que calce más
  justa". Hay que preguntar además si el plano está **macizo** en ese tramo, y eso se contesta
  con rayos contra el casco (no contra los marcos, que son perímetro y un rayo los cruza por el
  medio sin tocarlos), saliendo a 35 cm del plano para no chocar antes con el mobiliario.
- *Errarle al signo del giro.* El tramo que va a ocupar la hoja hay que sacarlo de la **misma
  fórmula del giro**, no escribirlo a mano: con la bisagra en el canto lejano, `cen ± sg*ancho`
  da el tramo del otro lado, así que el criterio elige bien el vano y el giro deja la hoja
  dentro del muro de al lado. La forma correcta es `cen[eje] + sg*(a - b)` para cada extremo.

La comprobación que lo cierra es un barrido de rayos contra las cuatro fachadas desde afuera:
cada impacto tiene que ser vidrio, hoja de puerta o muro, y ninguno puede cruzar la casa entera.

**2. El corte del plano no puede comerse las sombras.** El corte de s3 tiene que valer **sólo
para los rayos de cámara** (`Light Path > Is Camera Ray`). Si no, lo que queda sobre el plano
deja de existir también para el sol: el techo no proyecta sombra, pero los vidrios sí, y quedan
**los marcos de las ventanas volando sobre el suelo**, despegados de la casa y cada vez más
arriba a medida que el corte sube. El corte es un recurso de presentación, no un agujero en la
casa. Cómo revisarlo está en `RECETA.md` §3. Lo tienen resuelto `casa_roble_3d.py` y
`casa_coihue_3d.py`; Lingue, Huingán, Peumo y Boldo todavía no, así que al partir una casa nueva
desde ellas hay que llevarse el arreglo. Ojo además con el borrado de caras por nodos de
geometría que hacen Peumo y Boldo: eso **no** se arregla con `Is Camera Ray`, porque los nodos
se evalúan antes de trazar; el corte tiene que ser sólo de shader, y lo que cuesta son rebotes
de transparencia.

⚠️ **Las casas nuevas no están todas en `main`.** Roble, Mañío y Maitén viven en ramas, y buscar
sólo en `main` lleva a concluir que no existen —pasó: se dio por perdido `casa_roble_3d.py` y se
reescribió desde la receta algo que ya estaba hecho—. Antes de dar por inexistente cualquier
casa: `git fetch --all && git branch -a --sort=-committerdate`. Hoy:
`javieramolin/zealous-carson-5l6osh` (Maitén), `javieramolin/dreamy-gates-iqll9z` (Roble),
`javieramolin/lucid-shannon-5y7bt1` (Mañío).

## Renders de video (largos)

- Siempre que se renderice un video, dejar un proceso activo en segundo plano mientras dure
  el render (p. ej. un bucle `while` que espera los cuadros, con `run_in_background` y el
  timeout máximo, re-armándolo cuando expire). Si la sesión queda inactiva, el contenedor
  se suspende o reinicia y el render se corta.
- Lanzar Blender separado de la sesión (`setsid nohup ... &`) y programar además una
  revisión con `send_later` como respaldo. **Pero ojo con qué hace y qué no hace ese respaldo:
  no acorta la caída.** Una tarea programada dentro de la sesión **no revive su propio
  contenedor**: cuando el host se reemplaza, el disparo se encola y llega recién cuando el worker
  vuelve por su cuenta (medido en Coihue: disparó a las 04:43 y se entregó a las 06:56, 2 h 14
  encolado). Sirve para que al volver haya una instrucción esperando que relance el render, no
  para detectar la caída antes. Tampoco la acorta un mensaje de otra sesión: se probó despertando
  cuatro contenedores caídos y los cuatro volvieron **a la misma hora y con el mismo kernel**, o
  sea cuando volvió la flota, no cuando llegó el mensaje. Hay que contar con que una caída de
  host cuesta el tiempo que tarde la plataforma.
- **Cuando el host está inestable, lo que manda es el ciclo de trabajo, no el ritmo.** En Coihue
  hubo tres reemplazos de contenedor en diez horas, cada uno con ~3 h muertas, y dos ramas en
  contenedores y ventanas distintas midieron lo mismo: 9,93 h de reloj para 4,2 h de render
  (**42 %**) y 615 min de reloj para 263 min de deltas válidos del log (**43 %**). O sea que no es
  rareza de un host: esa noche era propiedad de la flota.
  La consecuencia práctica más útil: **toda ETA que salga de dividir cuadros restantes por
  min/cuadro subestima por más del doble**, y hay que dividirla por el ciclo observado (en s1,
  3,2 h de render puro eran 7,5 h de reloj). Si los números de un reparto se van al diablo, antes
  de culpar al modelo de costo conviene medir el ciclo: lo que falla es que la mitad del reloj no
  se renderiza. Repartir por min/cuadro supone
  contenedores vivos; con ese ciclo, una rama con la mitad de cuadros y un host estable termina
  antes que una con buen ritmo y caídas, así que el ritmo medido hay que dividirlo por el ciclo
  observado de ese contenedor. Y con el ciclo tan bajo, **afinar los cortes rinde menos que
  mantener los renders vivos**: las horas de liberación con que se calcula un corte quedan
  obsoletas en la caída siguiente.
- El render es reanudable (`use_overwrite = False`): si se corta, borrar los cuadros
  marcadores vacíos (< 10 KB) y relanzar el mismo comando; sigue desde el último cuadro.
  Borrarlos no es cosmético: con `use_overwrite = False` **un marcador de 0 bytes cuenta como
  cuadro hecho**, así que si queda ahí el cuadro se salta **en silencio** y el hueco aparece
  recién al armar el video. Pasa en toda interrupción, y también al matar el proceso a propósito
  para recortarle el rango.
- **Un recorte mandado a un contenedor caído no se aplica**, y quien lo manda no puede saber
  cuándo se leerá. En Coihue el mensaje que le quitaba a s1 los cuadros 205-240 se entregó
  **3 h 20 después**, cuando su host volvió, y para entonces el relanzamiento automático ya había
  rendido 15 de los cuadros caros: `tools/render_<casa>.sh <sección>` rinde la sección **entera**
  por diseño, así que un contenedor que se relanza solo vuelve siempre a su rango original. La
  regla de abajo —cambiar proceso, relanzador, contador y bucle a la vez— supone que **el que
  recorta está despierto**, y en un reparto entre contenedores que se caen eso no se cumple. Lo
  que lo cierra es invertir quién manda: que el **receptor** lea su rango de la rama en cada
  relanzamiento (un `rango/<tramo>.txt` empujado junto a `avance/`) en vez de confiar en su
  estado local.
- **Al recortarle el rango a un contenedor, actualizar también su relanzador automático**, no
  sólo el Blender en marcha. Si el bucle de guardia lleva adentro el comando de relanzamiento con
  el rango viejo, la próxima caída del host lo revive con ese rango y sigue rindiendo cuadros que
  ya se le quitaron, **en silencio**: el recorte dura hasta la primera caída y nadie se entera
  hasta contar los cuadros. Hay que cambiar a la vez el proceso, el relanzador, los contadores y
  el bucle de espera.
- **Dos tramos de la misma sección rendidos en contenedores distintos no pueden compartir
  carpeta**: `tools/armar_video.sh` codifica **todos** los PNG de la carpeta que recibe, así que
  si en `frames_<casa>/s3/` conviven los cuadros 1-101 y los 229-240 el MP4 sale con los dos
  pedazos pegados. Cada tramo a su propia carpeta (`--out frames_<casa>/s3c/f_`, que conserva la
  numeración del cuadro), y contar los PNG antes de codificar.
- `tools/render_<casa>.sh` **no pasa `--desde/--hasta`**: para recortar un tramo hay que lanzar
  Blender directo replicando los mismos flags (`--vista dron --tramo <t> --res 720x1280
  --samples 32 --out frames_<casa>/<t>/f_`) más el rango. Y `--out` es obligatorio: sin él
  Blender aborta con `Couldn't create directory for file cuadro.png0001.png`.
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
- **Repartir una casa entre varios contenedores: cómo decidir los cortes.** En Coihue se
  repartieron las cuatro secciones entre seis contenedores y el total bajó de 86 h a ~9. Lo que
  hay que medir, en este orden:
  1. **El costo del cuadro sigue a la elevación de la cámara**, y hay que anclarlo con dos
     mediciones propias (en Coihue: 14° → 4,15 min/cuadro, cenital a 89,5° → 6,20). El modelo
     predijo 6,18 min donde otro contenedor midió 6,00: 3 % de error, suficiente para repartir.
     **Pero sólo cerca de las anclas: en el tramo intermedio sobreestima fuerte.** Con las dos
     anclas de arriba, a ~69° de elevación el modelo pide 5,65 min/cuadro y la medición dio 3,9
     —45 % de más—, porque el costo real cae **más rápido que lineal** y el ancla de la cenital
     arrastra la recta hacia arriba en todo el tramo alto. Y ése es justo el tramo donde viven
     s2, s3 y s5. Antes de repartir con el modelo conviene **re-anclarlo con una medición
     intermedia** en vez de interpolar entre los extremos: sobreestimar el costo de una rama
     hace que se le quite cola a quien no la necesitaba.
     **Vale sólo donde hay encuadre adaptable**, que es donde la dirección fija la distancia. En
     la sección de aproximación (s1) la casa va fuera del encuadre y la distancia cambia 2,8×
     (135 → 49 m): ahí manda la distancia, no la elevación, y aplicar el ancla da 2,1× de error.
     Lo que **sí** está medido en s1, sobre 100 deltas: el costo es **plano, o levemente
     decreciente, de 135 a 58 m** — 1,98 min/cuadro en los primeros bloques, una loma de +6,7 %
     a media distancia que no sale del ±0,2 de ruido del host, y de vuelta a 1,99.
     **Pero eso vale sólo hasta ~57 m: por debajo hay una rampa fuerte**, medida en el mismo
     host (o sea con la máquina controlada) y monótona: 57,1 m → 1,92 min/cuadro y 51,1 m →
     3,03, **+57 % en seis metros**, diez veces el ±0,2 de ruido. No es host enfermo, que
     *abarata*. El último cuarto de s1 cuesta ~1,6× el primero, así que **repartir s1 por mitades
     de cuadros parte mal**: los cuadros 150-240 valen mucho más que los 1-150 y el corte por
     costo acumulado no cae por la mitad.
     Esa rampa **revive el mecanismo del subpíxel con el umbral corregido**: el argumento era
     bueno (lo caro es el sombreado translúcido y las barbas) y la constante estaba mal. El
     umbral es **empírico, ~55 m con cañas de 30 mm a 720 px**, y no se deriva de la separación
     entre cañas (7,3 cm a 190/m², que daba ~80 m y no aparecía): lo que se resuelve es la caña y
     la barba, más finas que la separación.
     **Lo que no hay es un mecanismo confirmado, y conviene no inventarlo.** Dos cosas que se
     anotaron como explicación y no resisten la medición: que de lejos haya menos trigo (falso:
     las tres bandas están calibradas a la misma cantidad de cañas por m² —190, 154 y 170— y el
     docstring de `trigal()` cuenta que un primer intento con 57 en la de lejos se descartó
     porque el trigal se raleaba con la distancia; lo ralo de esa banda son los puntos de
     instancia, 5 matonas/m², no las cañas), y que la caña subpíxel abarate el cuadro de lejos
     —el argumento es razonable (lo caro es el sombreado translúcido y las barbas, y con 30 mm a
     720 px la separación entre cañas mide 1 px a unos 80 m) pero **predice una rampa al
     acercarse que no aparece en los datos**. Una hipótesis que queda abierta, sin medir, es que
     la casa desplace trigo: a 65 m tapa buena parte del encuadre y una pared difusa es más
     barata que caña translúcida. Esa también se descartó al medir: los cuadros siguientes, en
     máquina nueva y sobre el mismo tramo de distancia, volvieron a ~2,0. Para repartir basta con
     lo medido: en s1 ni la elevación ni la distancia mueven el costo de forma medible entre 135
     y 58 m, y se puede tomar como constante.
     **Lo único que movió el costo de verdad fue un host enfermo**, y de ahí sale el criterio
     para reconocerlo: una máquina a punto de ser reemplazada abarata los cuadros (en s1, un
     bloque entero a 1,62 contra 1,98 de base, −17 %) y **el abaratamiento no se revierte al
     seguir en la misma máquina pero sí desaparece al cambiar de host**. Si un tramo se pone
     sospechosamente rápido, no lo anotes como dato de contenido hasta ver los cuadros siguientes
     en una máquina recién arrancada.
     Y para medir ritmos, **los contadores de `avance/` no sirven**: lagean en los dos extremos
     (el bucle de push empuja cada tanto) y tras una caída el valor viejo se quedó corto respecto
     de los cuadros que de verdad había en disco, así que dividir el salto de contador por el
     reloj de pared sobrestima la velocidad —en s1 dio 1,57 min/cuadro donde el log decía 2,09—.
     El ritmo se saca de las marcas de tiempo de `Saved:` en el `render.log` de cada tramo.
  2. **El corte va por costo acumulado, no por cantidad de cuadros.** En s3 el costo sube hacia
     la cenital y en s5 baja al descender, así que los cortes caen en 101/240 y 87/192, no en la
     mitad. Partir por cantidad dejaba 11,4 h contra 9,3 en s3.
  3. **Un reinicio re-sortea el hardware, así que el reparto hay que re-anclarlo después de cada
     caída.** No es que la máquina se degrade: es otra. En s3 de Coihue el contenedor de
     reemplazo midió 4,37 min/cuadro donde el que se murió medía 2,68, con el mismo bpy, el mismo
     comando y la misma escena: **1,63× más lento**, y el factor contra el modelo pasó de 0,571 a
     0,796. Ese 1,63× es el salto entre dos hosts, **no el rango**: al tercer reemplazo el mismo
     tramo midió 6,11 min/cuadro (factor 1,074), o sea **2,28× entre el host más rápido y el más
     lento** de los tres, y cada reemplazo salió peor que el anterior. Un factor medido vale sólo
     para el host que lo midió; si se anota un número, que sea el rango. O sea que el 1,74× con que se eligió un corte al principio era propiedad de un
     contenedor que ya no existe, y seguir usándolo deja el reparto calibrado contra una máquina
     muerta. Después de cada caída: pedir el ritmo nuevo de cada rama y recalcular los cortes.
  4. **Las máquinas no rinden igual, y eso pesa más que el punto de corte.** Dos contenedores
     midiendo el mismo trabajo dieron 4,12 y 3,02 min/cuadro: 1,74×. Con el corte por costo puro
     las mitades de s3 quedaban en 9,9 y 5,7 h; igualando *tiempos* en vez de costo, en 7,2 y 7,3.
     Hay que **medir el ritmo de cada contenedor y recortar los rangos**, no suponer simetría.
  5. **No promediar los primeros ~10 cuadros de un proceso**: salen caros por cachés frías y el
     primero además incluye el armado de escena. La ventana de arranque es **más larga de lo que
     parece**: medida cuadro a cuadro en s2, los cuadros 2-6 del proceso dieron 3,760 de media y
     los 8 siguientes 3,061, o sea **1,23× entre el arranque y el régimen estable**. La señal de
     que ya estabilizó es la desviación, que baja de 0,33 a 0,082. Calibrar una máquina con sus
     primeros cinco o diez cuadros la hace parecer un 20-25 % más lenta de lo que es, y eso
     **infla las razones entre hosts**: un 1,33× medido así era en realidad 1,24× al comparar los
     dos procesos completos del mismo host. Ese armado
     **depende mucho de la máquina**, más que el render: es casi todo Python de un solo hilo,
     mientras que Cycles usa los cuatro núcleos, y entre contenedores fue de 12 a 44 s. Dos
     formas de medirlo, que no miden lo mismo: restarle al cuadro 1 el costo medio de un cuadro
     da el armado puro (44 s), y renderizar un cuadro a resolución completa y a un cuarto y
     quedarse con la parte que no baja con los píxeles da armado **más** BVH (47 s); la
     diferencia son los ~3 s de BVH, que se pagan en cada cuadro. Por eso **un cuadro suelto no
     sirve para calibrar la velocidad de una máquina**: carga el armado encima.
  6. **Y la base contra la que se juzga un empalme puede variar mucho dentro de una sección.**
     En s2 de Coihue la diferencia media entre cuadros vecinos pasó de **2,20 al principio a 7,56
     al final**: casi 4×. Con la base del principio, un empalme perfectamente limpio habría leído
     **+240 %**. Es el caso de s5 de Peumo (5,9 → 7,8) pero mucho más marcado, y confirma que la
     vara tiene que ser el par de vecinos inmediatos de cada lado del empalme, nunca una media de
     la sección. Y el gradiente puede ser mucho más brusco por cuadro: en los últimos 36 cuadros
     de s1 la base cae de **6,78 a 1,56**, 4,3× en 36 cuadros, porque el dron frena al cerrar la
     aproximación. O sea que no basta con medir la base "en esta sección": hay que medirla en el
     par de vecinos pegado al empalme.
  7. **No extrapolar pendientes de ventanas cortas.** Con ±0,2 min de ruido del host, un ajuste
     lineal sobre 8-15 cuadros da pendientes que proyectadas a la sección entera dan absurdos
     (−12 min/cuadro en s2, −6,3 en s1). Se descartan.
     **Pero la regla no vale cuando el cambio es mucho mayor que el ruido**: en s5 el costo cayó
     de 6,3-6,7 en la cenital a ~4,0 al descender, que son 2 min, diez veces el ±0,2 del host. Eso
     es cambio de régimen, no ruido, y ahí **la media de la serie completa no describe nada y no
     sirve para proyectar**: con la media (5,79) ese tramo cerraba a las 08:05 y con el régimen
     vigente a las 06:20. La media es el resumen correcto salvo que haya un salto mayor que el
     ruido, y entonces manda el régimen vigente.
     **Ojo: ese ~4,0 del descenso es propiedad del host que lo midió, no del contenido.** Otro
     contenedor midió el final del mismo descenso (s5 168-188, 20 deltas de un solo proceso) en
     **5,84 de media, desv 0,326**, con una caída interna suave (6,03 → 5,02, −17 %) en vez del
     salto que predice el régimen de arriba. Con una sola serie **no se puede separar máquina de
     contenido**: entre hosts se midió 1,33× para el mismo contenido en s2, así que un host 1,45×
     más lento explicaría la diferencia entera. La consecuencia práctica es que proyectar un
     tramo de s5 con el ~4,0 **sin saber en qué host va a correr** puede errar por 1,5×: los 25
     cuadros que parecían hora y media eran dos y media. Para cerrarlo haría falta medir el mismo
     rango en dos hosts, o la cenital y el descenso en el mismo host.
     Y al revés: **descartar los dos primeros cuadros no alcanza si la ventana es de cuatro.**
     En s1 se anotó 1,92 min/cuadro con cuatro deltas que cayeron justo antes de la rampa; el
     mismo host sobre 43 deltas dio 2,41. Una ventana corta no sólo tiene ruido: puede caer
     entera dentro de un régimen que está por terminar.
  8. **Hay un punto donde repartir deja de rendir**: cuando todas las ramas quedan parejas. En
     Coihue, bajar la rama más larga de 8,9 a 5,3 h con un contenedor más habría ganado 0,9 h,
     porque el cuello pasaba a ser otra rama. Y pasarle la cola a un contenedor **ocupado** no
     sirve: el cuello deja de ser el ritmo y pasa a ser su hora de liberación.
     **El traspaso necesita las dos condiciones a la vez: que el receptor se libere temprano y
     que no sea más lento que quien entrega.** Pasarle cuadros a una máquina más lenta agrega más
     tiempo del que le quita al cuello, aunque se libere antes. La cuenta, con `n` cuadros de
     cola, el receptor libre a la hora `T`, `W` los minutos de `T` hasta la ETA del cuello sin
     recorte, `p` el ritmo puro del receptor y `c` el ciclo de trabajo: el traspaso sólo conviene
     si **n·p ≤ c·W**. En Coihue, con n = 50, c = 0,43 y receptores que se liberaban 2 h antes
     (W = 120), salía p ≤ 1,03 min/cuadro contra los ~3,1 reales: el recorte habría empujado la
     casa de 14:40 a 18:40. Mirar sólo la hora de liberación, sin el ritmo, lleva a empeorarla.
     **Y con el host inestable aparece una tercera condición que pesa más que las dos: estar
     vivo.** Un contenedor que ya cerró su sección y sigue de pie le gana a uno más rápido que
     arrastra 2-3 h muertas por caída, aunque sea algo más lento en el mismo contenido. En Coihue
     se le pasaron 13 cuadros cenitales de la rama más lenta a un contenedor que medía 6,2
     min/cuadro contra los 6,11 del que los entregaba —o sea **peor ritmo**— y el cuello de la
     casa bajó una hora, porque el que entregaba llevaba cuatro hosts y cuatro caídas. Cuando las
     horas muertas superan el tiempo de render, la disponibilidad manda sobre el ritmo.
  El armado final, con los tramos que llegan de cada contenedor, va con
  `tools/armar_secuencia_coihue.sh` (comprueba cuadros y parámetros de codificación antes de pegar
  con `concat -c copy`) y los empalmes se juzgan con `tools/verificar_empalmes.py`.
- Armar el MP4 con `tools/armar_video.sh` (`LOOK=dia` para Casa Lingue).
- El medidor de avance (`PROGRESO_RENDER.txt`) saca el total de cuadros de cada sección del
  script de la casa, y hay que **anclar la búsqueda al bloque `SECCIONES`**: buscar el primer
  `"s3":` del archivo encuentra antes `VIDEO_G0`, que son cuadros de inicio en el video completo
  y no totales de sección. Para s1 da 0, la división por cero tumba el bucle y el archivo de
  avance **nunca se escribe** —el render sigue igual, así que no se nota hasta que el usuario
  pregunta cómo va—. Ya pasó en Peumo y volvió a pasar en Coihue, portado de un script anterior
  al arreglo: al partir el script de una casa nueva desde Boldo o Huingán (que tienen `SECCIONES`
  antes que nada) hay que llevarse el anclaje. `SOLO_PROGRESO=1 tools/render_<casa>.sh s1 ...`
  reengancha el medidor a un render que ya está corriendo, sin tocarlo.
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
- **Nivel especular**: el Principled viene con `Specular IOR Level` en 0,5 y sobre superficies
  oscuras o mates se come el color base. El síntoma es que **cambiar el albedo no cambia el
  render** y todo se ve lavado. Afecta igual a la casa (revestimiento oscuro) y al paisaje
  (tierra, cultivo, cerros). Bajarlo a 0,06–0,20 con `mate()` de `casa_coihue_3d.py`. El sheen
  es peor: crece con el ángulo rasante, y un suelo hasta el horizonte es siempre rasante, así
  que en planos de suelo va en 0. Detalle y cómo medirlo en `RECETA.md` §3.
- Casa Coihue (campo con trigo): `casa_coihue_3d.py` (casa desde el STL con
  `tools/extraer_coihue_stl.py`; HDRI de campo con sol bajo con `tools/get_assets_hdri.sh campo`,
  elegido `lonely_road_afternoon`). El trigo es **por procedimiento**, no descargado: espigas con
  barbas en tres bandas de detalle, con viento de ruido 4D que se desplaza. Fotos de aprobación
  con `tools/fotos_coihue.sh` (`output/coihue_propuesta/`), secciones con
  `setsid nohup tools/render_coihue.sh s1 [s2 ...] &`. Es de **un piso**: no hay sección `s3p`.
  `--sin_casa 1` arma el paisaje sin cargar el STL, que es como conviene iterar el trigal.
  Tiene el corte de s3 correcto (sólo rayos de cámara), las hojas de puerta cerradas sobre su
  bisagra (`cerrar_puertas()`) y el canto de los vanos forrado (`forrar_vanos_ventanas()`,
  portada de `casa_roble_3d.py`), que es lo que hace que las ventanas se lean como ventanas y
  no como huecos. Reja de madera del jardín con `reja_madera()` y terraza de acceso con
  `build_terraza_acceso()`.
  **Paleta de la envolvente**: madera marrón media en la fachada, alero y marcos negros. Ojo que
  el extractor llama `chapa` a la envolvente vertical —es un nombre heredado, no un material—:
  ahí va la madera, y lo oscuro va en el alero (`cielo`) y la perfilería. Tenerlo al revés fue
  lo primero que marcó el cliente. Los valores se miden sobre los **renders oficiales del
  propio modelo** en `neorigen.cl/modelo-<casa>`, no sobre fotos de otras casas: el STL no trae
  color (atributo de color en cero) y adivinarlo de otra foto costó cuatro vueltas.
  `build_alero_negro()` construye la faja negra del borde del techo, que el STL no trae, y
  `pintar_negro()` reparte la tabla negra. Ese reparto **no se deduce de la geometría** —no hay
  nada que distinga una cara de otra— así que va declarado, y sale de las **elevaciones
  oficiales** (ver abajo): los dos muros de alero (±X, los de 11 m) negros enteros, la fachada
  de acceso (+Y) negra sólo del oriente de `NEGRO_ACCESO_X` = 14,3 y madera en el resto, y la
  fachada de la terraza (−Y) toda en madera. Lo que el cliente marcó es justamente eso: **en una
  misma fachada, una mitad negra y la otra clara**; pintar la cara de servicio entera de negro
  (lo que hacía la versión anterior con `NEGRO_X`/`NEGRO_Y`) no es lo que trae el modelo.

  **s4 = `tools/plano_coihue.py`**, la planta calzada sobre la cenital (Coihue es de un piso, así
  que no lleva la lámina de dos plantas lado a lado con que cierra Boldo). La lámina es el PNG del
  sitio, `assets/coihue/planta_sin_cotas.png`, que se abre directo en vez de rasterizar un PDF: son
  64,1 px/m contra los 374 px/m de un PDF a 300 dpi, así que engrosa las líneas con MinFilter(3) y
  no (9), que daría paredes de catorce centímetros. Las constantes salen de
  `tools/calibrar_planta.py frames_coihue/s3 assets/coihue/planta_sin_cotas.png todo 19.81 13.76`
  con `FRANJA=0.13` (la banda azul del encabezado le compite al dibujo en la correlación), y a lo
  que imprime hay que sumarle las 211 filas recortadas: PX0, PY0, PPM = 79,3 · 1360,8 · 64,1. La
  lámina no necesita rotarse: su horizontal es el eje X del modelo y la terraza queda abajo, que es
  −Y, igual que en el modelo. Son 144 cuadros, y empieza y termina exactamente en la cenital, así
  que empalma con el último cuadro de s3 y el primero de s5 sin salto.

  **Las elevaciones oficiales son la referencia buena para el color, mejor que los renders
  ambientados.** Están en el Drive de Neorigen, en `07 Casa Coihue - OK / Render-PNG`:
  *Elevación Acceso*, *Lateral 1*, *Lateral 2*, *Frontal + ventana* y una *Axonométrica*. Son
  renders de estudio con luz plana, así que el color que muestran está mucho más cerca del
  albedo que el de los renders de atardecer del sitio —perseguir el color en esos fue lo que
  llevó la madera a un café oscuro—. Medido ahí: negro sRGB (28, 25, 23), madera al sol
  (218, 186, 152), techo (16–33) o sea **negro, no gris**.

  Para bajarlas: `mcp__Google_Drive__read_file_content` devuelve vacío en imágenes y el enlace
  público de `drive.usercontent.google.com` devuelve la página de login (están compartidas con
  personas, no por enlace). La que sirve es `mcp__Google_Drive__download_file_content`, que
  devuelve la imagen y además la deja en disco.

  Para calzar una elevación con el modelo: la **cumbrera** es la referencia. Corre en Y, está
  en x = 7,03 y los aleros en x = 0 y x = 19,06, así que la pendiente es corta y empinada al
  poniente y larga y suave al oriente; el perfil del techo de la lámina dice de inmediato si la
  vista está espejada. En *Acceso* (+Y) la izquierda de la lámina es el **oriente**.
  **Sol**: va con `--hdri dia` (59,5° de elevación). Los cinco HDRI de campo son de sol bajo y
  daban sombras larguísimas; el cliente pidió el sol más alto y menos de lado. Ojo que cambiar
  de cielo obliga a recalibrar la madera: el albedo afinado contra un cielo azul de sol bajo
  sale naranja con luz neutra.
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
