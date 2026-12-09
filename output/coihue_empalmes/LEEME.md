
## Bordes publicados por el contenedor coordinador

`frames_coihue/` esta en .gitignore, asi que los PNG de borde de cada tramo se cruzan por esta
carpeta. Cada empalme necesita **los dos lados** mas **un par vecino de cada lado** como base
local: la diferencia entre cuadros vecinos no es constante a lo largo de la toma (cambia con la
velocidad de camara), asi que un empalme se juzga contra sus vecinos inmediatos.

| empalme | lado izquierdo | lado derecho |
|---|---|---|
| 101 \| 102 (s3) | s3a (coordinador) | s3b |
| 215 \| 216 (s3) | s3b | s3d |
| 228 \| 229 (s3) | s3d | s3c (coordinador) |
| 144 \| 145 (s2) | s2a | s2b (coordinador) |
| 87 \| 88 (s5) | s5a | s5b |

Bases locales medidas por el coordinador, sobre PNG crudos (rgb24, media absoluta RGB):
Estan en `bases.txt`.
