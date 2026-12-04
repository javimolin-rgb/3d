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

1. **Modelo** → el usuario entrega un STL (exportado de SketchUp, en mm), en `stl/`.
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

### El nivel especular: lo que más engaña al afinar un material

El Principled de Blender viene con **`Specular IOR Level` en 0,5**, y sobre una superficie
**oscura o mate** ese lóbulo se come al color base. Pasa desapercibido porque el síntoma no
parece de material: la superficie se ve *lavada*, y uno culpa a la bruma, a la exposición o al
HDRI.

Cómo se reconoce: **cambiar el albedo no cambia el render**. En Casa Coihue el revestimiento
carbón (albedo 2 %) medía sRGB (111, 102, 88) —crema— y bajarle el color a la mitad lo dejaba
en (107, 99, 86). Lo que se veía no era el color, era el reflejo. Con rugosidad 0,86 y
especular 0,10 cayó a (42, 34, 27), que es el carbón medido en las fotos del cliente.

Lo mismo valía para el paisaje: el trigal lejano, los potreros y los cerros tenían el especular
por defecto y por eso el fondo entero se veía lavado y plano, como si el paisaje se cortara. Un
trigal, un potrero y un cerro no son superficies brillantes.

La regla práctica: a todo lo que sea tierra, pasto, cultivo, roca o madera teñida oscura hay que
bajarle el especular a 0,06–0,20. En `casa_coihue_3d.py` está la función `mate()`, que lo hace
sobre un material ya armado.

Y el **sheen** tiene la misma trampa, peor: crece con el ángulo rasante, y el suelo visto hasta
el horizonte es siempre rasante. Un sheen de 0,10 puesto para imitar el brillo de un trigal
terminaba mandando por encima del color base y dejaba un velo pálido parejo. En un plano de
suelo, sheen 0.

**Cómo medirlo, que es lo único que sirve:** renderizar un cuadro con cada material pintado de
un color plano distinto (emisión, `view_transform = "Standard"`, sin compositor), y usar esa
imagen como **máscara** para medir el cuadro de verdad. Así se sabe qué objeto ocupa cada píxel
y cuánto mide, en vez de discutir a ojo. En Coihue, mirando a ojo se diagnosticó mal dos veces
—primero la bruma, después la malla del fondo— y la máscara lo resolvió en un render.

### Árboles por procedimiento: lo poco que hay que hacer bien

Un árbol de script se delata por tres cosas, y ninguna es "falta de detalle":

1. **El tamaño de la hoja.** La trampa es repartir pocos triángulos grandes: salen astillas
   planas con bordes rectos y la copa se lee como papel arrugado. En Coihue la primera versión
   tenía 460 hojas de hasta 2,2 m en un álamo de 15 m. Lo que corresponde son **manojos** de
   ~30 cm (tres triángulos cruzados en el mismo punto), y muchos.
2. **La densidad se mide por cobertura de la silueta, y se mide de verdad.** El número no se
   adivina: se renderiza el follaje como emisión plana, se cuentan los píxeles de la máscara y
   se comparan con los que ocuparía la silueta llena. En Coihue, 1.800 manojos daban 15.762 px
   donde la hilera ocupa unos 57.000 — 28 % de cobertura — y la fila se veía como un velo gris
   porque se veía el cielo **a través** de las copas. Con 3.200 manojos algo más grandes sube
   a 27.000 y el árbol se lee macizo. Con 520 era un esqueleto.
3. **El pie.** Un tronco que sale de un plano liso se ve apoyado *encima* del terreno aunque la
   altura esté exacta: falta la transición. Una mata de pasto de medio metro al pie lo resuelve,
   y conviene meterla **dentro de la malla del árbol** para que viaje con cada copia y funcione
   a cualquier distancia, sin un esparcido aparte.

Dos detalles más que cuestan poco: **ramas** dentro de la copa (sin ellas la copa flota sobre el
tronco como una bola de algodón) y **variación por objeto** con `Object Info > Random` en el
color del follaje, porque una hilera de copias de la misma malla se lee como clones recortados.
La escala también va en los tres ejes: estirando sólo Z, todos quedan del mismo ancho.

Y ojo al medir un árbol a contraluz: una caja de píxeles sobre la copa cae casi toda en el
**cielo que se ve entre las ramas**, y da a entender que el árbol es más claro que el fondo
cuando no lo es. En Coihue esa medición mandó a bajar la translucidez de 0,32 a 0,13 sin que la
imagen cambiara nada — el síntoma era de cobertura, no de material. Medido con máscara sobre
los píxeles de follaje de verdad, la copa daba (80, 75, 55) contra un cielo de (129, 125, 107),
que es justo donde tiene que estar. La translucidez igual importa, pero pasada de 0,5 la copa
entera se vuelve traslúcida: 0,25 enciende el borde sin perder el cuerpo.

### Cuidado con las mallas hundidas: los objetos quedan flotando

Cuando el terreno se arma en varias mallas y las de afuera van hundidas unos centímetros para
que en el borde gane la fina, **todo lo que se plante con la altura real del terreno queda
flotando sobre ellas**. Es poco —15 cm— pero basta para que un árbol o un poste se vea apoyado
encima en vez de clavado. En `casa_coihue_3d.py` lo resuelve `suelo(x, y)`, que devuelve la
altura del suelo *visible* según qué malla cubre ese punto, y es la que usa todo lo que se
planta.

### Puertas y ventanas: que se vean, no que estén

La revisión del cliente lo dijo en una línea: *"con lo de puertas y ventanas se refiere a que
tengan puertas y ventanas y no sólo el hueco"*. No es que falten —el STL trae los paños y los
marcos—, es que **no se leen**. Dos arreglos, los dos ya escritos:

- **`cerrar_puertas()`** gira sobre su bisagra las hojas que SketchUp exporta abiertas 90°.
- **`forrar_vanos_ventanas(M)`** forra de oscuro el canto del vano. Sin eso el revestimiento
  claro del interior asoma por el borde y deja **un marco pálido** alrededor de cada ventana;
  con el canto forrado se ve el espesor del muro, el vidrio queda retranqueado y la ventana
  tiene profundidad. No se repinta la malla del STL —el casco tiene caras enormes y cualquier
  criterio geométrico que agarre la jamba agarra también medio muro interior—: se construye una
  tira delgada por dentro del hueco.

Está en `casa_roble_3d.py` y portada a `casa_coihue_3d.py`. Es **genérica**: encuentra las
ventanas tirando rayos contra los paños de vidrio del propio modelo, así que sirve para
cualquier STL sin tocarle una cota. En Coihue forró 20 ventanas sin ajustes.

### Rejas, no sólo cercos de alambre

El `cerco()` de postes y alambre sirve para un deslinde de cien metros, pero a diez de la casa
no dice nada: tres hebras finas casi no se ven. Lo que cierra el predio a la vista es una **reja
de madera** (`reja_madera()`: pilares y tablas horizontales), y es de lo que más aporta a que la
casa deje de verse puesta en medio del campo. Va por dentro de la órbita del dron para que entre
en cuadro, y con la madera más gris que la de la casa: una reja que calza exacto con el
revestimiento se ve de catálogo.

### El color de la casa sale del render oficial del modelo, no de cualquier foto

El STL **no trae color**: un STL binario puede guardar color por cara en los 2 bytes de
atributo, pero los que exporta ImageToStl.com los dejan en cero (comprobado en Coihue, 1,76 M de
triángulos todos a 0x0000). Así que la paleta hay que sacarla de las imágenes publicadas — y de
**las del propio modelo**, que es lo que más tiempo costó aprender en Coihue: la paleta se
estuvo adivinando de fotos de atardecer de otras casas y pasó por rosado, mostaza y crema antes
de que el cliente dijera *"la casa no es tan blanca, fíjate cómo viene en el modelo"*.

Cada modelo tiene su página en `neorigen.cl/modelo-<casa>` con sus renders oficiales. De ahí se
miden los valores con una caja de píxeles por material. En Coihue dieron: revestimiento de tabla
vertical **(130, 90, 57)**, techo y alero **(67, 62, 53)**, deck **(108, 77, 56)**.

Y el albedo **no es** ese número: hay que despejarlo contra lo que el render propio está dando,
porque el especular pone un piso que no depende del color (ver abajo). El método que funciona es
medir con máscara, comparar contra la foto y escalar el albedo por la razón.

### Tres perillas que engañan: especular, metálico y exposición

Las tres producen el mismo síntoma —**cambiar el color base no cambia el render**— y las tres se
diagnostican mal como "problema de color":

- **`Specular IOR Level`** (0,5 por defecto) se come el color de las superficies oscuras y mates.
- **`Metallic`** hace que lo que se vea sea el **entorno reflejado** y no el color base. En
  Coihue el techo salía azul con `Metallic = 0,55`: miraba al cielo. Duplicarle el rojo al
  albedo no lo movió; bajar el metálico a 0,06 sí. Un techo pintado es un dieléctrico.
- **La exposición**, con AgX, desatura los claros. Una madera clara al sol con la escena
  sobreexpuesta sale **crema**, y la tentación es oscurecer el color — que fue justo lo que el
  cliente pidió revertir. La perilla correcta es la exposición.

Y una trampa de `ribbed_metal`: su rugosidad va **enlazada** a un nodo de ruido, así que fijarla
después con `mate()` no hace nada. Hay que pasarla por argumento.

### Editar el script por script: cuidado con los duplicados

Varias de estas escenas se editan con reemplazos de texto desde Python. `str.replace` sin `count`
reemplaza **todas** las ocurrencias, y una inserción tipo `s.replace(ancla, nuevo + ancla)` sobre
un ancla repetida duplica bloques enteros. En Coihue terminaron **nueve funciones definidas tres
veces** (738 líneas). Python se queda con la última, así que una corrección hecha por índice de
slice —que toca la primera— queda como **código muerto**: la `cerros_mat` de campo no se estaba
usando y el fondo seguía pintándose con la versión vieja de montaña. Después de editar un script
así, vale la pena comprobarlo:

```bash
grep -n "^def \|^class " casa_<nombre>_3d.py | awk '{print $2}' | sed 's/(.*//' | sort | uniq -c | awk '$1>1'
```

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

Mirarlo a ojo no siempre alcanza: si el suelo tiene vegetación alta la sombra se pierde entre
las plantas, y desde una cámara baja el techo se ve de canto y cortarlo no se nota. Conviene
hacerlo **con números**, que además no depende del criterio de nadie: se renderiza **dos veces
la misma toma**, una con el corte a media altura y otra sin corte, y se restan. Si el corte está
bien hecho la diferencia queda confinada a la casa y el suelo da cero; si se está comiendo las
sombras, la diferencia se extiende por todo el suelo. La toma tiene que ser **alta**, para ver a
la vez la casa y el suelo donde cae su sombra. En Coihue (`--vista corte_test` y `--vista
corte_sin`, que son la misma cámara) dio 13,87 de diferencia media en la casa y **0,01** en el
suelo y la sombra.

Está resuelto en **`casa_coihue_3d.py`** (`section_groups()`, más `revisar_sombra_corte()` para
el cuadro de prueba); Lingue, Huingán, Peumo y Boldo todavía tienen la versión vieja, así que al
derivar una casa nueva de ellas hay que llevarse el arreglo.

> ⚠️ Esta receta decía que el arreglo estaba en `casa_roble_3d.py`, no se encontró en `main` y
> se concluyó —mal— que el archivo no existía, reescribiéndolo desde esta sección. **Sí existe**,
> en la rama `javieramolin/dreamy-gates-iqll9z`. La lección vale para todo el repositorio: las
> casas nuevas (Roble, Mañío, Maitén) están en ramas, no en `main`, así que antes de dar algo por
> perdido hay que correr `git fetch --all && git branch -a --sort=-committerdate`.

Y ojo con el segundo trozo del corte: Peumo y Boldo, además del shader, borran con nodos de
geometría las caras que quedan sobre el plano. **Eso no se puede arreglar con `Is Camera Ray`**:
los nodos de geometría se evalúan una vez, antes de trazar, así que borrar la cara la borra
también para el sol. En Coihue el corte es **sólo de shader**, y lo que cuesta son rebotes de
transparencia (16 en vez de 10).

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
| 8 | **Coihue** | Campo, *que se note el trigo* | Campo | `casa_lingue_3d.py` | escena lista, fotos a revisión |
| 9 | **Ciprés** | Playa del norte (más seco) | Playa | `casa_huingan_3d.py` ⚠️ | pendiente |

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
fondo. Resuelto en `casa_coihue_3d.py`; lo que se aprendió, por si sirve para otra escena de
cultivo:

- **El trigo se modela, no se tiñe.** Una caña son 19 triángulos: tres tramos de caña, espiga de
  diez granos pareados, **barbas** y una hoja arqueada. Las barbas son lo que lo hace leer como
  trigo a contraluz; sin ellas es pasto amarillo. Y la hoja va angosta: con una hoja larga y
  plana el trigal de cerca se llena de hojuelas.
- **Translucidez en el material**, que es el equivalente al subsurface de la nieve: la paja es
  casi un papel y con el sol detrás se enciende. Sin eso el trigal a contraluz es una masa negra.
  El color sale de `Object Info > Random`, si no el campo se ve de alfombra.
- **Tres bandas de detalle con la misma densidad de cañas por m2** (~150-190): espigas sueltas
  hasta 16 m, matas de 14 cañas hasta 42, matas de 34 hasta 72, y de ahí el material. Si las
  bandas no empatan en cañas/m2 el trigal se ralea con la distancia y se ve dónde termina cada
  una. Más allá de 72 m la caña es subpíxel a 720 px de ancho: ahí manda el color del material,
  no la geometría, y ese material tiene que medir **igual de oscuro y de saturado** que el trigo
  instanciado (se mide sobre un cuadro de prueba, no a ojo).
- **Viento con ruido 4D que además se desplaza** en el sentido del viento: la cuarta dimensión
  avanza con el tiempo (la espiga vibra en el sitio) y el punto de muestreo se corre (la racha
  cruza el campo). Las dos cosas juntas son lo que se ve en un trigal.
- **Sol bajo y el trigo a contraluz** es lo que da el efecto: `tools/get_assets_hdri.sh campo`
  baja cinco candidatos de campo con sol bajo. Quedó `lonely_road_afternoon` (9,1°). Con
  `bloem_field_sunrise` (1,1°) la casa queda en silueta y no se lee la arquitectura.

Tres trampas de los nodos de geometría que costaron varios cuadros de prueba, y que valen para
cualquier esparcido:

1. **`Distance Min` en 0 con reparto POISSON no genera ningún punto.** Hay que darle un valor.
2. **`Density Max` y `Density Factor` no son lo mismo**: el primero es la densidad tope en
   puntos/m2 y el segundo un campo **de 0 a 1** que la modula. Mandarle la densidad ya
   multiplicada a los dos satura el factor en 1 y se pierden las exclusiones (era, caminos).
3. **`Rotate Instances` con `Local Space` apagado lee el pivote en coordenadas del mundo.**
   Dejarlo en (0,0,0) hace girar cada instancia alrededor del origen de la escena: las de cerca
   casi no se mueven y las de lejos salen disparadas o se hunden. El pivote tiene que ser la
   **posición de la propia instancia**.

Y una del terreno: si la malla gruesa del fondo y la fina se superponen, la gruesa **asoma por
encima** aunque las dos muestreen la misma función de altura, porque con paso de 10 m corta las
curvas por la cuerda. Hundirla no alcanza; hay que hacerle un hueco del tamaño de la fina.

**Playa** — base resuelta en Huingán: duna, matorral costero, pasarela, mar con oleaje y espuma.
- *Mañío* (**urbanizada**): el mar y la arena se reutilizan tal cual; lo que cambia es el
  contexto y la vegetación. Más casas vecinas y más cerca, costanera o calle pavimentada en vez
  de camino de tierra, postes y muros de contención, vegetación **domesticada** (césped, palmeras
  o especies ornamentales) en vez de matorral silvestre. La duna deja de ser salvaje.
- *Ciprés* (**norte, seco**): mismo mar, clima opuesto. Casi nada de verde — arena y roca
  desnudas, alguna mata rala y aislada. Luz más dura y vertical: subir `SUN_ELEV`, bajar
  `aerosol_density` del cielo físico y **reducir la bruma** (`mist_settings.depth` más corto),
  porque el aire seco del norte deja ver lejos con nitidez. Sombras más marcadas y contrastadas.
  `flamingo_pan` es el HDRI más cercano a ese carácter árido. Arena más clara y amarilla.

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
