# Instancias

Ficheros `.vrp` en formato CVRPLIB (TSPLIB) y `.sol` con la mejor solución conocida (BKS) para calcular gaps.
Distancias euclídeas redondeadas al entero más próximo (`EUC_2D`), depósito en el nodo 1.

| Conjunto | Aquí | Del total | Fuente de los ficheros | Referencia |
|---|---|---|---|---|
| X | 100 | 100 | 22 de CVRPLIB (octubre de 2026, las del artículo 1) + 78 del espejo de PyVRP (`PyVRP/Instances`, commit 7474b06, agosto de 2026) | Uchoa et al. (2017), EJOR 257(3), 845–858, https://doi.org/10.1016/j.ejor.2016.08.012 |
| XL | 15 | 100 | CVRPLIB (octubre de 2026); 13 usadas en el artículo 1 + XL-n1514-k106 y XL-n2494-k194 | Queiroga et al. (2026), arXiv:2601.11467, https://arxiv.org/abs/2601.11467 |
| XXL | 10 | 10 | CVRPLIB (octubre de 2026) | Arnold, Gendreau y Sörensen (2019), C&OR 107, 32–42, https://doi.org/10.1016/j.cor.2019.03.006 |

Comprobación hecha al crear el repositorio: las 22 X y las 10 XXL del artículo 1 son **idénticas** (byte a byte el
`.vrp`, y el mismo coste de BKS) a las del espejo de PyVRP. Las otras 78 X vienen del espejo y sus BKS son las de
CVRPLIB en agosto de 2026: **actualizar desde CVRPLIB antes de las tablas finales** (`scripts/instancias.py --importar`).

XL completo (100): sólo en CVRPLIB, https://galgos.inf.puc-rio.br/cvrplib/ (descargar instancias y soluciones,
descomprimir e importar con `python scripts/instancias.py --importar <carpeta>`).

Las sintéticas `S-n<n>-L<L>-s<semilla>` no se guardan: el paquete las genera desde el nombre
(`cvrplab.instances.generar_sintetica`).
