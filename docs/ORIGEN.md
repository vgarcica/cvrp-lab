# Origen del código

`cvrp-lab` parte de **racer-cvrp v0.8.8** (código del artículo 1; público en https://github.com/vgarcica/racer-cvrp,
archivado en Zenodo con doi:10.5281/zenodo.25166026), copiado el 16‑12‑2026.

## Qué se copió y qué cambió

| racer-cvrp v0.8.8 | cvrp-lab | Cambio |
|---|---|---|
| `src/racer/` | `src/cvrplab/` | Renombrado del paquete (`import racer` → `import cvrplab`; las funciones `racer`, `racer_vnd`, `racer_ep_vnd` y los nombres de constructor `RACER…` no cambian). Variables de entorno `RACER_*` → `CVRPLAB_*` |
| `tests/test_racer.py` | `tests/test_motor.py` | + prueba de regresión frente a v0.8.8; el test del ILS compila antes de medir |
| `scripts/experimento.py` | igual | imports |
| `experiments/verificacion_equivalencia.py` | igual | imports |
| `instances/` (22 X, 15 XL, 10 XXL) | `instances/` (100 X, 15 XL, 10 XXL) | + 78 X del espejo de PyVRP (ver `instances/README.md`) |
| — | `src/cvrplab/rivales.py`, `campana.py`, `scripts/campana.py`, `scripts/instancias.py`, `scripts/comprobar_regresion.py`, `scripts/rivales/`, `configs/R*.json`, `tests/test_rivales.py`, `tests/datos/referencia_racer_v088.csv` | nuevos |
| `banco.calentar_metodos` | igual + repetición | repite el calentamiento hasta que el ILS itera (ver HOJA, 16‑12) |
| `pyvrp_puente.CARPETA` | relativo a la raíz del repositorio | antes relativo al directorio de trabajo |
| `RACER+EP-ILS-RVNDi` (método completo) | desde el parche 02 (16‑12) | plazos estrictos y `rvnd_fijos=2` (cross-exchange y SWAP* al final de las VND completas): ya no es exactamente el del artículo 1 |

No se copiaron: configuraciones D/F, `results/`, notebook, `scripts/tablas_articulo1.py`, `figuras_articulo1.py`,
`comprobar_articulo1.py` (sustituido por `comprobar_regresion.py` con su tabla de referencia), baselines de VeRyPy.

## Regla para el artículo 1
Cualquier experimento para la **revisión del artículo 1** se hace con **racer-cvrp v0.8.8** (la versión citada
en el artículo), no con cvrp-lab. Si hiciera falta código nuevo para la revisión, se publica como v0.8.9 en
racer-cvrp y se dice en la respuesta a los revisores.

## Comprobación de que el motor es el mismo
- `python scripts/comprobar_regresion.py`: 126 casos (22 X, 32 sintéticas, 13 XL × 2, Leuven1–2) con el mismo
  coste, rutas y evaluaciones que los CSV del artículo 1.
- `pytest`: los 47 tests de racer-cvrp siguen pasando (+ 10 nuevos).
