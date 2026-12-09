# Rango vigente de cada tramo de Casa Coihue

Cada archivo dice el rango de cuadros que le toca a un contenedor **ahora**, no el que le
tocaba cuando arrancó. Un contenedor que se relanza tiene que **leer esto de la rama** (`git
fetch` primero) antes de lanzar Blender, y no confiar en su estado local.

Por qué: `tools/render_<casa>.sh <seccion>` rinde la seccion **entera** por diseno (no toma
`--desde/--hasta`), asi que un relanzamiento automatico vuelve siempre al rango original. Y un
recorte mandado por mensaje a un contenedor caido **no se aplica**: en Coihue el recorte de s1
se entrego 3 h 20 despues de mandado y para entonces el relanzamiento ya habia rendido 15
cuadros caros duplicados. Quien recorta no puede saber cuando se leera su mensaje; quien revive
si puede leer la rama.

Formato: `<seccion> <desde> <hasta> <carpeta>`. Una linea por tramo.
