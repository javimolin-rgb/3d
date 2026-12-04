# Qué falta para cada casa

Lo que hay que conseguir **antes** de poder empezar. Complemento de `RECETA.md`, que dice cómo
hacerlo; esto dice qué falta para poder hacerlo.

## Orden de trabajo

El acordado con el usuario. No es por costo: Peumo y Boldo son de las familias más caras y van
primero.

1. ~~Lingue~~ ✅ campo
2. ~~Huingán~~ ✅ playa
3. ~~Peumo~~ ✅ nieve en el bosque
4. ~~Boldo~~ ✅ lago (las cinco secciones, 42 s)
5. **Mañío** — playa urbanizada
6. **Roble** — nieve tipo centro de ski
7. **Maitén** — mar roca
8. **Coihue** — campo, que se note el trigo (escena armada, fotos a revisión)
9. **Ciprés** — playa del norte (más seco)

Conviene que Peumo deje resuelto el material de nieve y Boldo el agua calma: Roble y Maitén
después heredan de ellos, igual que Mañío y Ciprés heredan de Huingán.

---

## Hecha: Peumo (nieve en el bosque)

Las cinco secciones y la secuencia de 1008 cuadros / 42 s están en `output/`. El render se repartió
entre tres contenedores; lo que se aprendió de eso (cómo medir un empalme, por qué el md5 de un PNG
de Blender nunca coincide, que la vara tiene que ser local) está en `CLAUDE.md`.

### Lo que se decidió

- ✅ **Ventanal Grande**, elegido por el usuario. Es con el que funciona el enganche: el vidrio
  sube hasta el frontón sin interrupciones. `assets/peumo/casa.blend` sale de ese archivo.
- ✅ **La planta sin cotas en PDF**, en `assets/peumo/planta_sin_cotas.pdf` (las dos plantas en
  una lámina, bajada del Drive de Neorigen). La sección 4 se puede hacer.
- ✅ **Cotas que el STL no dice**, medidas al convertirlo: piso terminado en z = 0,60 sobre
  pilotes (terreno en z = 0), segundo piso en z = 3,00, cumbrera en x = 7,61 a z = 6,53,
  frente vidriado en y = 2,05 y acceso en y = 12,35. Los faldones dan 28° y 33°, que confirma
  los 28° de `ENGANCHES.md`.

### Lo que ya está listo

- ✅ **El STL**, medido y verificado (ver tabla arriba).
- ✅ **HDRI bajados y medidos.** `tools/get_assets_hdri.sh nieve` trae seis; para un bosque
  nevado los candidatos son:

  | HDRI | `HDRI_SUN_U` | `SUN_ELEV` | Carácter |
  |---|---|---|---|
  | `snowy_forest_path_01` | 0.6010 | 20.6 | **Nublado**, luz difusa pareja — el más fiel a un bosque nevado |
  | `snowy_forest` | 0.6836 | 38.4 | Sol suave alto, algo de dirección |
  | `snowy_hillside` | 0.6004 | 19.9 | Sol marcado y bajo, bosque abierto |
  | `snowy_field` | 0.5999 | 22.0 | Sol fuerte, campo abierto con huellas |

  Mi recomendación es **`snowy_forest_path_01`**: en un bosque cerrado la luz llega rebotada y
  difusa, y eso además perdona mucho más el ruido a 32 samples que un sol duro entre troncos.
  Si se quiere que entren rayos de sol entre los árboles, `snowy_hillside`.
- ✅ **`tools/medir_sol_hdri.py`** — mide `HDRI_SUN_U` y `SUN_ELEV` de cualquier HDRI, que antes
  era un paso manual. Avisa cuándo el cielo es nublado (sin sol direccional).
- ✅ **`tools/medir_stl.py`** — dimensiones reales, origen y restos sueltos de cada STL.

### Lo que hay que construir, en orden

1. ✅ **Material de nieve con subsurface scattering**, en `snow_mat()` de `casa_peumo_3d.py`:
   scattering corto y apenas azulado (radio 0,09 / 0,11 / 0,17), relieve de tres escalas de ruido
   y grano fino sobre la rugosidad, que es de donde sale el destello.
2. ✅ **Nieve sobre las ramas**, como geometría: un cono apoyado sobre cada faldón de la conífera
   y un medio cilindro sobre cada rama de los árboles desnudos. No cae pareja —se sostiene en
   parches—, si no se ve como una torta de bodas.
3. ✅ **Bosque sureño.** No salió de Sapling: son coníferas de faldones por capas y árboles
   desnudos, instanciados con nodos de geometría sobre las dos mallas de terreno. Mucho más
   baratas de renderizar, y a esa distancia con bruma rinden igual. La bruma entre los troncos
   es la del compositor, con la escala acortada (22 m, 190).
4. ✅ **Ajustes de render**: `diffuse_bounces` de 2 a 3 por el albedo alto de la nieve, y vigilar
   la exposición para que no se queme con AgX. Única excepción a los ajustes de `RECETA.md` §3.
5. ❌ **Sombras azules**: descartado. El usuario dijo que las sombras le daban lo mismo, así que
   no se usó como criterio.
6. ✅ **Sección 4 (la planta de arquitectura)** con `tools/plano_peumo.py`. Las constantes que
   calzan el dibujo sobre la casa salen de `tools/calibrar_planta.py` (nuevo), **no se heredan de
   otra casa**: la lámina de Peumo trae las dos plantas y los valores de Huingán caían entre medio.
   Y sin desvanecimiento diferencial, que sobre nieve deja un contorno encendido alrededor de la casa.

El HDRI elegido **no** es el nublado que se recomendaba acá. `snowy_forest_path_01` daba luz difusa
pareja y el usuario lo vio *"muy tétrico"*: la idea es que den ganas de ir a desconectarse a la
montaña. Quedó `horn-koppe_snow` (`HDRI_SUN_U = 0.6000`, `SUN_ELEV = 28.2`), con sol alto y fuerte.
Multiplicar el HDRI entero no sirve para ganar sombras, porque escala sol y cielo por igual y la
razón entre ambos —que es de donde salen— no cambia: hay que elegir un HDRI que ya traiga sol.

---

## Lo que hace falta para cualquier casa

Estas tres cosas las necesita **toda** casa nueva, sin excepción. Sin la primera no se empieza.

### 1. El STL del modelo — lo entrega el usuario ✅ (casi todos recibidos)

Exportados de SketchUp, en mm, en la carpeta `stl/` del repo. Medidos con
`python3 tools/medir_stl.py stl/*.stl`:

| Casa | Casa real (m) | Triángulos | Restos sueltos |
|---|---|---|---|
| Peumo | 9,49 × 13,04 × 6,54 | 1.291.109 | 12 |
| Peumo (Ventanal Grande) | 9,49 × 13,04 × 6,54 | 1.270.894 | 1.224 |
| Boldo | 7,49 × 14,33 × 6,55 | 1.529.068 | — |
| Mañío | 16,02 × 11,15 × 5,07 | 864.905 | — |
| Roble | 8,79 × 16,81 × 6,55 | 1.608.021 | 1.224, origen en x −31,5 y +21,4 |
| Maitén | 16,27 × 11,84 × 8,10 | 1.426.653 | 298 |
| Coihue | 19,81 × 13,76 × 5,15 | 1.767.804 | — |
| **Ciprés** | — | — | 🔴 **falta** |

Los dos archivos de **Peumo son la misma casa**: masa principal idéntica, difieren en 1.224
triángulos (el ventanal) y en dónde está posicionada en el espacio. No son dos plantas distintas.

Al convertir: `tools/extraer_<nombre>_stl.py` produce `assets/<nombre>/casa.blend` (eso sí se
commitea). **Limpiar los restos y recentrar el origen** antes de calcular las medidas; ver el
aviso en `RECETA.md` §2.

### 2. Las cotas de la casa — se sacan del STL, pero conviene confirmarlas

Ancho y fondo ya están medidos arriba. Falta lo que el STL no dice: altura de **piso terminado**,
dónde está la **cumbrera**, dónde el **frente vidriado** y dónde el **acceso**. En Huingán están
en el encabezado del script (12,18 m de ancho, cumbrera en x = 8,9, piso en z = 0,23, terreno en
z = −0,31). Alimentan `CASA_BOX` y el encuadre adaptable: si están mal, el dron encuadra mal toda
la película.

### 3. La planta sin cotas — ya no bloquea a nadie

`assets/<nombre>/planta_sin_cotas.{pdf,png}`. Se calza sobre la cenital de s3.

**Deja de ser algo que pedirle al usuario**: el propio sitio publica la lámina "Planta y
Distribución" de cada modelo, y `python3 tools/get_planos_web.py` la baja a
`assets/<casa>/planta_sin_cotas.png` (1400 px de ancho, de sobra para mostrarla a 720x1280).
Están **ocho de las nueve**; Ciprés no tiene planta publicada, su página ni siquiera trae el
rótulo. Huingán y Peumo conservan el PDF del Drive, que es el dibujo calibrado en sus
`tools/plano_*.py`: la versión web es la misma planta con otra diagramación (vertical y con la
franja de marca, en vez de apaisada con los dos pisos rotulados), así que cambiarla obligaría a
recalibrar sin ganar nada.

Las nuevas son PNG, así que el `plano_<casa>.py` abre la imagen directo en vez de pasarla por
`pdftoppm`, que es la única línea que cambia respecto de `tools/plano_huingan.py`.

### Y por cada casa hay que escribir

- `casa_<nombre>_3d.py` — copiado de la familia que corresponda.
- `tools/extraer_<nombre>_stl.py` — copiado del de Huingán y ajustado a las zonas de esa planta.
- `tools/render_<nombre>.sh` — copia literal de `render_huingan.sh` cambiando el nombre.
- `tools/plano_<nombre>.py` — copiado del de Huingán, para s4.

---

## Lo que falta por familia

### Campo — para **Coihue** — escena armada, a la espera del visto bueno de las fotos

**Hecho:**
- ✅ **El STL**, de `stl/Casa Coihue + ventana.stl` con `tools/extraer_coihue_stl.py` →
  `assets/coihue/casa.blend` (1,05 M de caras). Vino limpio: 0 restos y origen casi en su
  sitio (esquina en x 0, y 0,03, z −0,35).
- ✅ **Cotas que el STL no dice**, medidas al convertirlo: piso terminado en z = 0,55 (169 m2
  de losa), frente vidriado en y = 3,13, fondo del cuerpo en y = 11,50, porche hasta 13,76.
  Techo a dos aguas **asimétrico con la cumbrera corriendo en Y** —cae a lo ancho, no a lo
  largo—: cumbrera en x = 7,03 a z = 5,07, faldones de 16,2° y 9,6°. El "16°" de
  `ENGANCHES.md` es el faldón corto.
- ✅ **Las zonas de la planta medidas de la lámina**, no supuestas: `assets/coihue/planta_sin_cotas.png`
  a 64,5 px/m, con los muros detectados por su relleno gris. Es la corrección que dejó
  pendiente Boldo. Son dos bandas **a lo largo**: al frente dormitorio 1 / living / comedor /
  cocina / dormitorio 2, y al fondo W.Cl., baño 1, escritorio, lavadero, chiflonera y baño de
  visitas, con dormitorio 3 y baño 2 en el ala derecha.
- ✅ **Modelo de trigo**, por procedimiento (no hizo falta buscar CC0): caña de tres tramos,
  espiga de diez granos pareados, **barbas** y una hoja arqueada, 19 triángulos por caña. Las
  barbas son lo que hace que se lea trigo a contraluz.
- ✅ **Viento**, con ruido 4D que además se desplaza en el sentido del viento: las rachas
  cruzan el campo en vez de temblar en el sitio.
- ✅ **HDRI de campo con sol bajo**: `tools/get_assets_hdri.sh campo` baja cinco, medidos con
  `tools/medir_sol_hdri.py`. Elegido `lonely_road_afternoon` (U = 0,6001, elevación 9,1°).
- ✅ **El corte sólo para los rayos de cámara** (la revisión 2 de `CLAUDE.md`), escrito desde
  la receta: **`casa_roble_3d.py` no existe en el repositorio ni en el historial de git**, así
  que no había de dónde heredarlo. Coihue es la primera casa que lo tiene.
- ✅ **Puertas cerradas sobre su bisagra** (revisión 1): la auditoría encontró hojas abiertas
  90°, entre ellas la del frente, parada en medio de la terraza. `cerrar_puertas()` cierra 12 y
  deja 2 dudosas, que informa en vez de forzar.

**Segunda vuelta sobre las fotos** (pedido del usuario: colores oficiales y terminar el fondo):

- ✅ **Paleta muestreada de las fotos del propio Neorigen** (neorigen.cl/modelo-coihue y la
  portada), no inventada: revestimiento de **tabla vertical teñida casi negra** —medida sRGB
  (40, 34, 34)— con la cara vidriada, el frontón y los cielos en **madera clara**, deck en
  madera miel, perfilería negra, y el **interior forrado en la misma madera clara** (antes era
  un beige rosado, y como se ve por todo el ventanal era lo que más desentonaba). El techo pasó
  a material propio (`Co_Techo`), porque en las fotos la textura corre distinto que en el muro.
- ✅ **El hallazgo que destrabó todo**: el `Specular IOR Level` por defecto (0,5) se come el
  color de las superficies oscuras y mates. El revestimiento carbón medía (111, 102, 88) y
  bajarle el albedo a la mitad no lo movía. Con especular 0,10 cae en (42, 34, 27). Lo mismo
  pasaba con el suelo, los potreros y los cerros: por eso el fondo se veía lavado. Está en
  `RECETA.md` §3 porque vale para todas las casas.
- ✅ **El fondo ya no se corta**: tres mallas de terreno (±100 m a 1 m, ±700 m a 7 m y ±7 km a
  90 m, cada una con un hueco del tamaño de la de adentro), relieve lejano que **se abre hacia
  el sol** —se levantó la cordillera en la dirección del sol y a 9° de elevación le tapó la luz,
  dejando la escena en sombra—, potreros como mosaico de celdas Voronoi con sus cercos, y
  cordillera con tres octavas de perfil.
- ✅ **Contexto**: hileras de álamos en los deslindes hasta el horizonte (la firma del valle
  central), tendido eléctrico siguiendo el camino, galpones vecinos, fardos y el pastizal del
  borde de la era, que es lo que hace que la casa se vea posada y no plantada en un redondel
  pelado.

**Tercera vuelta** (pedido: que el fondo sea campo y que la casa no se vea en medio de la nada):

- ✅ **El fondo es campo, no cordillera.** El cordón del horizonte bajó de ~1.500 m a ~200 m: a
  4 km eso son 3° de pantalla, o sea una línea de lomas de secano, contra los 20° de pared
  alpina que había antes. `cerros_mat` dejó de pintarse por altura (potrero/bosque/roca/nieve,
  que leía como montaña) y ahora lleva el mismo mosaico de potreros del valle, más apagado y
  con manchones de arboleda. Y la malla del parcelado llega a **2 km** en vez de 700 m, porque
  con el mosaico acabándose tan cerca el resto se veía como descampado.
- ✅ **La casa está en un predio, no suelta en el potrero.** Lo que la saca de "en medio de la
  nada" no es más paisaje, es la huella de que ahí se vive: cerco del predio con **portón** de
  tranquera, **entrada de ripio** del portón al porche con su explanada de estacionamiento,
  **huerta** de cuatro hileras de frutales sobre suelo despejado, dos **árboles de sombra**
  junto a la casa, **estanque de agua** sobre su torre y la **leña apilada**.
- ✅ **El valle habitado**: dos predios vecinos a media distancia (casa, galpones, arboleda y su
  propia cortina de álamos), que es lo que convierte el horizonte en un valle trabajado.
- ✅ **Los álamos dejaron de parecer espárragos**: la copa arrancaba al 20 % de la altura con
  190 hojas y la hilera se leía como una peineta. Ahora son 460 hojas desde el 13 %.
- ⚠️ El cerco del predio se corrió a 60-77 m del centro: con el predio chico cruzaba entre la
  cámara y la casa y dejaba un poste suelto en primer plano. Cualquier cosa que se agregue
  tiene que quedar **fuera de los 42 m** donde orbita el dron.

**Cuarta vuelta** (los árboles se veían falsos y flotando):

- ✅ **Hojas en manojos chicos y copa densa.** El defecto era el tamaño: 460 triángulos de
  hasta 2,2 m por álamo se leen como astillas planas. Ahora son 3.200 manojos de 30-58 cm. La
  densidad se midió, no se adivinó: con 1.800 manojos la máscara de follaje daba 15.762 px
  donde la hilera ocupa unos 57.000 (28 % de cobertura) y se veía el cielo a través de las
  copas; con 3.200 sube a 27.000 y el árbol se lee macizo.
- ✅ **Mata al pie, dentro de la malla del árbol.** Un tronco que sale de un plano liso se ve
  apoyado encima del terreno aunque la altura esté exacta. Al ir en la propia malla viaja con
  cada copia y sirve a cualquier distancia.
- ✅ **Ramas** en el árbol de copa (sin ellas la copa flota sobre el tronco) y **variación por
  objeto** en el color del follaje, porque una hilera de copias de la misma malla se lee como
  clones recortados. La escala va en los tres ejes, no sólo en Z.
- ✅ **`suelo(x, y)`**: las mallas media y lejana van hundidas 15 y 45 cm, así que todo lo que
  se plantaba con `terrain_h` quedaba flotando sobre ellas. Ahora todo usa la altura del suelo
  visible.
- ✅ Follaje más oscuro y menos saturado: un árbol contra un cielo de atardecer es casi una
  silueta, y el verde brillante es lo que lo delata como pegado.

**Quinta vuelta — revisión de Maca en el cronograma** (pieza `bb42e33d`, 2026-12-02):

Sus cuatro comentarios pedían: madera más clara "como las otras Neorigen", techo que se ve azul,
terminaciones de ventanas y puertas, bajar el pasto, poner jardín, sacar el poste de luz y la
terraza. Hecho:

- ✅ **Madera más clara**, al tono de las otras casas (Huingán va de 0,50/0,37/0,24 a
  0,72/0,56/0,38). Y la lección de fondo: lo que hacía ver la madera clara como **crema** no era
  el color sino la **exposición**. AgX desatura los claros, así que una tabla rubia al sol con la
  escena sobreexpuesta termina blanca — y uno la oscurece creyendo que es el color. Pasó dos
  veces. Quedó en −0,30; con −0,75 la escena entera se va a crepúsculo.
- ✅ **Techo azul**: era `Metallic = 0,55` en `ribbed_metal`. Con metálico alto lo que se ve en
  una superficie oscura no es el color base sino **el cielo reflejado**, y un techo mira hacia
  arriba, donde el cielo es azul: medía (62, 73, 82) y duplicarle el rojo al albedo lo dejó en
  (75, 80, 85). Un techo pintado es dieléctrico. Con `metal = 0,06` quedó en (84, 76, 68).
  Ojo también: la rugosidad de `ribbed_metal` va **enlazada**, así que fijarla con `mate()`
  después no hace nada; hay que pasarla por argumento.
- ✅ **Bajar el pasto**: la caña pasó de 0,78-1,12 m a 0,50-0,76. El deck y la base de la casa
  estaban tapados.
- ✅ **Jardín**: anillo de césped corto alrededor de la casa (atributo `orilla` extendido con
  `jardin_d`), descontando el ripio de la entrada y la huella de la casa.
- ✅ **Fuera el poste de luz**: se quitó la llamada a `tendido()`; la función queda escrita.
- ✅ **Terminaciones de ventanas y puertas** (aclarado: "que tengan puertas y ventanas y no sólo
  el hueco"). Se portó `forrar_vanos_ventanas()` de `casa_roble_3d.py`, que forra de oscuro el
  canto del vano: sin eso el revestimiento claro del interior asoma por el borde y deja un marco
  pálido, y con el canto forrado la ventana tiene profundidad. Forró **20 ventanas** sin tocar
  una cota, porque las encuentra tirando rayos contra los paños de vidrio del modelo. Más la
  perfilería en gris grafito con brillo en el canto.
- ✅ **Reja de madera** del jardín (`reja_madera()`: pilares y tablas horizontales), por dentro
  de la órbita del dron para que entre en cuadro. El `cerco()` de alambre se queda sólo para el
  deslinde largo del predio: a diez metros de la casa tres hebras no se ven.

**Dónde están las otras casas**: Roble, Mañío y Maitén **no están en `main`**, viven en ramas
(`javieramolin/dreamy-gates-iqll9z`, `lucid-shannon-5y7bt1`, `zealous-carson-5l6osh`). Buscando
sólo en `main` se dio por inexistente `casa_roble_3d.py` y se reescribió desde la receta algo que
ya estaba resuelto. Antes de dar por perdida una casa: `git fetch --all && git branch -a`.

**Un defecto del archivo que apareció revisando esto**: nueve funciones estaban **definidas tres
veces** (por reemplazos de texto sin límite al editar el script). Python usa la última, así que
la `cerros_mat` activa era la **vieja de montaña** y mi versión de campo era código muerto: el
fondo seguía pintándose por altura con roca y nieve, y se veía parecido sólo porque el relieve
quedó tan bajo que nunca llegaba a esas cotas. Eliminadas 738 líneas duplicadas; conviene correr
`grep -n "^def " casa_coihue_3d.py | ... | uniq -c` después de editar el script por script.

**Sexta vuelta — segunda revisión de Maca** (cronograma, 2026-12-04):

- ✅ **Los colores estaban al revés.** Lo que pidió, textual: *"marcos negros, alero negro y
  madera en fachada. Está al revés en los renders"*. Y tenía razón: el extractor llama `chapa`
  a la envolvente vertical —que es casi todo lo que se ve de la casa— y ahí iba el revestimiento
  oscuro, mientras la madera clara iba en el cielo del alero. Ahora la envolvente es **madera
  clara** y el alero y los marcos van **negros**. El nombre `chapa` quedó porque viene del
  extractor, pero el material es madera.
- ✅ **"Que no se vea la casa verde."** La fachada en sombra medía (52, 53, 35), con el verde
  por encima del rojo: la ilumina el cielo, que es azul, y la madera no tenía rojo suficiente
  para sostener el tono. Con el albedo despejado contra la foto del sitio quedó en (63, 50, 11)
  al sol y (171, 132, 93) a plena luz, contra el objetivo (199, 134, 84).
- ✅ **"Sacar un palo alto que está en el pasto."** No era un poste: era **una hoja de puerta**
  que mi `cerrar_puertas()` mandaba a 3,5 m detrás de la casa. El error era de índice: el pivote
  de giro decía `cen[1 - eje]`, que para una hoja delgada en Y toma la **x** como coordenada y.
  Corregido a `cen[eje]`, y además se agregó la condición de que una hoja cerrada tiene que
  quedar dentro de la huella de la casa.
- ✅ **Terraza de acceso** (`build_terraza_acceso()`): 7,6 × 3,4 m con faldón oscuro, pilares y
  dos peldaños, en vez de la escalera de 2,6 × 0,78 que trae el modelo. Es lo que aclaró en el
  hilo —*"no muebles, terraza más amplia que esa escalera, para que tuviera entrada"*—, y la
  misma operación que `build_acceso()` de Casa Roble.

**Séptima vuelta — "la casa no es tan blanca, fíjate cómo viene en el modelo":**

El color de la casa se venía adivinando de fotos de atardecer de **otros** modelos, y por eso
pasó por rosado, mostaza y crema sin acertar. La referencia buena son **los renders oficiales
de Casa Coihue** en `neorigen.cl/modelo-coihue`: ahí la casa es tabla vertical de madera
**marrón medio** (sRGB 130, 90, 57), con techo, alero y marcos negros (67, 62, 53), un volumen
de testero negro y un deck amplio de madera (108, 77, 56). Medidos esos valores y despejado el
albedo contra lo que el render propio estaba dando, el revestimiento quedó en (141, 103, 70).

Antes de eso se descartó que el color viniera en el archivo: **el STL no trae color**. Un STL
binario puede guardar color por cara en los 2 bytes de atributo, pero en éste los 1.767.804
triángulos tienen el atributo en cero (lo exportó ImageToStl.com). Así que la paleta sólo puede
salir de las imágenes publicadas — conviene sacarla de **las del propio modelo**, no de otro.

**Octava vuelta — "ve que las partes negras y claras sean pertinentes":** revisadas una por una
contra los renders oficiales de `neorigen.cl/modelo-coihue`.

| parte | referencia | estado |
|---|---|---|
| Revestimiento | tabla vertical, madera marrón media (130, 90, 57) | ✅ |
| Cubierta | negra, junta alzada en el sentido de la pendiente | ✅ |
| **Banda del alero** | faja negra de ~30 cm en todo el borde del techo | ✅ **construida** |
| Cielo del alero | negro | ✅ |
| Marcos de ventanas y puertas | negros, delgados | ✅ |
| Forro interior | madera clara | ✅ |
| Deck | madera (108, 77, 56) | ✅ |
| **Un volumen de testero negro** | negro entero, tabla vertical | ⚠️ **no está** |

La banda del alero **no venía en el STL**: la cubierta es una losa cuyo canto mide milímetros, así
que el techo terminaba contra el muro sin remate. `build_alero_negro()` la construye colgando un
paño del **borde real** de la cubierta: junta las caras inclinadas que miran hacia arriba, saca
sus aristas de contorno (las que pertenecen a una sola de ellas) y cuelga de cada una. Así sigue
los dos faldones y los dos aguilones sin suponer pendientes ni cotas. Son 144 aristas.

**Novena vuelta — la lámina de dos caras y el sol alto:**

El cliente mandó una lámina que muestra el modelo **por delante y por detrás**, que es lo que
faltaba para repartir el negro sin adivinar:

- **Madera**: la fachada vidriada (−Y) y el testero de oriente.
- **Tabla negra**: la cara de servicio (+Y) y el testero de poniente.
- **Negro siempre**: cubierta, faja del alero y perfilería.

Lo hace `pintar_negro()`, que sólo toca caras **verticales y exteriores** y las reconoce por el
material que el extractor ya les puso, así que no se mete con el muro interior (que se ve por el
ventanal) ni con la cubierta. Las dos constantes `NEGRO_X` (hasta dónde llega el testero negro)
y `NEGRO_Y` (desde dónde empieza la cara de servicio) son lo único que hay que tocar si el
testero negro resultara ser el otro: la geometría no distingue una cara de otra, así que el
reparto va declarado en el script y no deducido.

- ✅ **Sol más alto y menos de lado.** Los cinco HDRI de campo son de sol bajo (1 a 13°), que es
  lo que encendía las espigas a contraluz pero también lo que generaba sombras larguísimas y
  mucho contraste. Se pasó al cielo de día de Casa Lingue (`--hdri dia`, 59,5° de elevación,
  azimut 160°): luz pareja, sombras cortas y las dos caras largas de la casa legibles. Los
  cinco de atardecer siguen disponibles por `--hdri`.
- ⚠️ El cambio de cielo **obliga a recalibrar la madera**: el albedo estaba sobresaturado para
  compensar el cielo azul del sol bajo (el azul bajó hasta 0,031) y con luz neutra salía
  naranja. Quedó en (0,300 0,160 0,072).

**Falta:**
- 🟠 **El visto bueno sobre las fotos** (`output/coihue_propuesta/`). Hasta que no
  esté, no se renderiza video: `RECETA.md` §0.
- 🟡 `tools/plano_coihue.py` para la sección 4. La lámina ya está bajada; las constantes salen
  de `tools/calibrar_planta.py` sobre el **último cuadro de s3**, así que no se puede calibrar
  antes de tener la cenital. Coihue es de un piso, así que la lámina lleva una sola planta.
- 🟢 `tools/fotos_coihue.sh` y `tools/render_coihue.sh` ya escritos. No hay sección `s3p`: la
  pausa por piso de `RECETA.md` §1 es para casas de más de un piso.

### Playa — para **Mañío** y **Ciprés**

**Ya está:** `casa_huingan_3d.py` completo (duna, matorral, pasarela, mar con oleaje y espuma),
5 HDRI de costa en `assets/playa/ph/hdri/` y 16 modelos + 2 texturas de Poly Haven que baja
`tools/get_assets_playa.sh`.

Es la familia **más barata de arrancar**: casi todo se hereda.

**Falta para Mañío (urbanizada):**
- 🟡 Contexto urbano: casas vecinas más densas y cercanas, costanera o calle pavimentada, postes,
  muros de contención. Hoy `build_context()` hace casas sueltas y camino de tierra.
- 🟡 Vegetación ornamental (césped, palmeras o especies de jardín). La que hay es matorral
  silvestre.

**Falta para Ciprés (norte, seco):**
- 🟢 Nada que descargar: `flamingo_pan_2k.exr` ya está y es el más árido de los cinco. Hay que
  medirle el `HDRI_SUN_U` y la elevación del sol.
- 🟡 Ajustes de clima seco: menos bruma, sol más alto, sombras más duras, arena más clara, casi
  nada de verde. Es parametrizar lo que ya existe, no construir cosas nuevas.
- Ojo: **no partir de `archivo/cipres_v1/`**, que es campo al atardecer y está archivado.

### Costa rocosa — para **Maitén**

**Ya está:** todo el océano de Huingán. `cape_hill_2k.exr` y `white_cliff_top_2k.exr` calzan con
el carácter.

**Falta:**
- 🟡 **Geometría de costa rocosa.** Hoy la orilla es una parábola suave de arena (`shore_y`,
  `SHORE_K`). Hay que reemplazarla por roca: formaciones, cantos, poza de marea.
- 🟡 **Espuma contra la roca.** La espuma actual se calcula por profundidad del agua, que sirve
  para una playa en pendiente. Contra un farellón hay que concentrarla donde el agua golpea la
  piedra, y agregar salpicadura.
- 🟢 Rocas CC0: `namaqualand_boulder_02` y `coast_rocks_01` ya los baja el script de assets.

### Lago — para **Boldo** — hecho

Fotos aprobadas y **las cinco secciones**: s1 (240), s2 (192), s3 (240), s4 (264) y s5 (192), en
`output/casa_boldo_s*.mp4`, unidas en `output/casa_boldo_secuencia.mp4` (1128 cuadros, 47 s). Son
cinco segundos más que los 42 de la receta porque s4 muestra los dos pisos con sus recintos
rotulados, y la pausa sobre el 2do piso es más larga: es el único momento del recorrido donde ese
piso aparece.

s4 se hizo con `tools/plano_boldo.py` y la lámina bajada del sitio
(`assets/boldo/planta_sin_cotas.png`). Dos cosas que hubo que ajustar y valen para las que vienen:
el engrosado de líneas baja a MinFilter(3), porque la lámina del sitio tiene 76,8 px/m contra los
374 px/m de un PDF a 300 dpi; y el recorte en metros deja fuera el rótulo "PRIMER PISO", que cae
en y 14,6..14,9 mientras el dibujo termina en el borde del porch, y = 14,2 (se midió contando
tinta por fila, no a ojo).

**Lo que se construyó:**

- ✅ **La casa**, de `stl/Modelo Casa Boldo.stl` con `tools/extraer_boldo_stl.py` →
  `assets/boldo/casa.blend`. El STL vino limpio (0 restos) pero desplazado (esquina en
  x = −0,75, y = −0,05, z = −0,55).
- ✅ **Cotas que el STL no dice**, medidas al convertirlo: piso terminado en z = 0,55, segundo
  piso en 3,25, cumbrera en x = 5,60 a z = 6,55, testero vidriado en y = 3,10 y acceso en
  y = 12,40. Los dos faldones dan **32°** (no 38°, ver la corrección en `ENGANCHES.md`), con
  alero bajo en 3,00 y alto en 5,38: el techo es mucho más asimétrico que el de Huingán.
- ✅ **Agua calma**: el modificador Ocean casi apagado (escala 0,045, viento 3,2, *choppiness* 0,
  sin espuma) y el shader con tres bumps mínimos. De la espuma de Huingán queda sólo la línea
  mojada donde el agua lame la piedra.
- ✅ **El lago como lago y no como mar**: es una elipse de 1400 × 860 m (`lake_d`), con la orilla
  cercana a 14 m del testero y la opuesta a 860. Así el agua se cierra contra los cerros por los
  cuatro lados y **no hay línea de horizonte de agua**, que es lo que delataba el truco.
- ✅ **Ribera opuesta**: cerros que arrancan en el agua y suben a 150-200 m, con la cordillera
  detrás (hasta ~740 m, con nieve sobre los 540). Es la mitad de la imagen, porque se refleja.
- ✅ **Muelle de madera** que entra 9 m al agua, más la pasarela que baja el talud: es lo único
  vertical cerca de la cámara que el espejo duplica, y da la escala del agua.
- ✅ **Bosque con árboles de verdad** (`tools/get_assets_lago.sh`, 1,3 GB de Poly Haven CC0):
  fir, pine, island_tree y tree_small, en dos bandas de detalle, más sotobosque (helechos,
  nalquilla, matas, renuevos). **Esto no era opcional**: en un lago el bosque se ve dos veces
  —el real y el reflejado— y las copas de esferas desplazadas que bastaban de fondo en Huingán
  se notaban el doble. Con árboles reales la escena cambió por completo.
- ✅ **Bruma recalibrada**: la de Huingán estaba hecha para fundir el mar con el cielo y acá
  borraba la ribera de enfrente. Quedó en 0,40 con escala 1900 m (era 0,62 y 900).

**Una diferencia que dejó a la vista la lámina**: la planta real reparte los recintos en dos
bandas **a lo largo** —estar, cocina y lavadero de un lado; dormitorio 1, baño y dormitorio 2 del
otro— mientras que `tools/extraer_boldo_stl.py` supuso tres franjas transversales. Eso sólo
cambia qué material recibe cada mueble del interior (que se ve a través del ventanal), no la
geometría ni nada del exterior, así que no se rehízo el render. Si alguna vez se vuelve a
extraer la casa, conviene corregir las zonas de `clasificar()` contra la lámina.

**Lo que se aprendió del render** (sirve para planificar las que vienen): el cuadro no cuesta lo
mismo a lo largo del recorrido. De lejos sobre el agua son ~29 cuadros/hora; a medida que el dron
se acerca baja a 21, porque entra más bosque y más reflejo; en la cenital sube a 38, porque desde
arriba casi no entra bosque. En total: s1 9,5 h, s2 8 h, s3 7 h y s5 6 h en cuatro núcleos. El
contenedor se reinició dos veces y las dos se retomó sin perder más de 40 minutos, borrando el
cuadro marcador a medio escribir y relanzando el mismo comando.

HDRI bajados y medidos con `tools/get_assets_hdri.sh lago` (se eligió **`lakeside`**):

| HDRI | `HDRI_SUN_U` | `SUN_ELEV` | Carácter |
|---|---|---|---|
| `lakeside` | 0.6001 | 31.8 | Sol claro de día, orilla con roca y árboles |
| `lakeside_sunrise` | 0.6003 | 5.3 | Sol muy bajo, contraluz sobre el agua |
| `montorfano` | 0.6035 | 17.5 | Nublado, lago alpino entre montañas |
| `shudu_lake` | 0.6101 | 9.7 | Nublado, montaña |

**Falta:**
- 🟡 **Agua calma.** Bajar muchísimo escala y fuerza del modificador Ocean hasta dejarla casi
  espejo. Es sacar, no agregar.
- 🟡 **Orilla opuesta.** Es lo más importante y no existe en ninguna escena: cerros y bosque al
  otro lado, porque **el reflejo es la mitad de la imagen**. En el mar el horizonte queda vacío;
  en un lago, no.

### Nieve — para **Peumo** y **Roble**

La familia **más cara**: no hay nada hecho.

**Ya está:** los HDRI, bajados y medidos con `tools/get_assets_hdri.sh nieve`. Para Peumo ver el
bloque de arriba; para **Roble** (ladera abierta, sol) el indicado es **`horn-koppe_snow`**
(`HDRI_SUN_U = 0.6000`, `SUN_ELEV = 28.2`), alpino y con sol marcado. `snow_field_2` es nublado
con huellas en la nieve, útil si se quiere un día plano.

**Falta:**
- 🔴 **Material de nieve con subsurface scattering.** Es lo que decide si se ve nieve o yeso
  blanco. No existe nada parecido en el repo. **Lo resuelve Peumo y Roble lo hereda.**
- 🟡 **Nieve sobre la vegetación** (Peumo): no alcanza con el suelo blanco, tiene que haber carga
  de nieve en las ramas. Es trabajo de geometría, no solo de material.
- 🟡 **Árboles de bosque sureño nevado** (Peumo) y **contexto de montaña** (Roble: pistas,
  andariveles, huellas en la nieve).
- 🟡 **Ajuste de render**: subir `diffuse_bounces` de 2 a 3 por el albedo alto, y vigilar la
  exposición para que la nieve no se queme con AgX. Única excepción a los ajustes de `RECETA.md`.
- Verificar en las fotos de aprobación que **las sombras salgan azules**, no grises.

---

## Resumen

Los HDRI y los STL ya **no bloquean a nadie**, salvo el de Ciprés. Lo que queda, en el orden de
trabajo acordado:

| # | Casa | Lo que bloquea |
|---|---|---|
| — | todas | ✅ STL recibidos, salvo **Ciprés** 🔴; plantas de s4 bajadas del sitio, salvo Ciprés |
| 3 | **Peumo** | Material de nieve con SSS + nieve en las ramas |
| 4 | ~~Boldo~~ | ✅ hecho; sólo falta la lámina de planta para s4 |
| 5 | **Mañío** | Contexto urbano y vegetación ornamental |
| 6 | **Roble** | Hereda la nieve de Peumo; falta contexto de montaña |
| 7 | **Maitén** | Reescribir la orilla rocosa y la espuma contra la piedra |
| 8 | **Coihue** | Trigo y viento resueltos; esperando el visto bueno de las fotos |
| 9 | **Ciprés** | 🔴 **Falta el STL**; lo demás es solo parametrizar Huingán |
