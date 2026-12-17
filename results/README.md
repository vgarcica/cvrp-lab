# results/

Una carpeta por campaña (`configs/<nombre>.json` → `results/<nombre>/`):

| Fichero | Qué |
|---|---|
| `config.json` | la configuración tal como se ejecutó |
| `trabajos/<instancia>__<método>__s<semilla>.json` | una ejecución: coste, rutas, coste en el límite, tiempos, traza, entorno, orden del rival |
| `trabajos/*.sol` | la solución (formato CVRPLIB). **No se versiona** (`.gitignore`), se queda en local |
| `ejecuciones.csv` | una fila por ejecución (columnas compatibles con `cvrplab.banco`) |
| `trazas.csv` | mejor coste a lo largo del tiempo |
| `resumen.csv` | por método: gap medio, gap en el límite, gap del mejor, tiempo, ejecuciones excedidas |
| `errores.log` | trabajos fallidos (se relanzan al volver a ejecutar la campaña) |
| `resumen_ampliado.csv`, `comparativa*.csv` | agregados derivados con script (mediana, desviación, iteraciones ILS, comparación pareada de variantes) |

`python scripts/campana.py configs/<nombre>.json --agregar` rehace los CSV desde los JSON con las BKS vigentes en
`instances/`. En `config.json`, cada entrada de `metodos` puede ser un nombre o una variante con `mejora` propia
(`{"nombre", "metodo", "mejora"}`; ver `configs/R0_variantes.json`). Tablas y figuras del artículo: con scripts
sobre estos CSV (por escribir: `scripts/tablas_articulo2.py`).
