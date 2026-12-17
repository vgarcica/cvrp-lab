# Cambios

## Parche 01 · 16‑12‑2026 · diagnóstico del motor
- `docs/ANALISIS_MEJORAS_MOTOR.md`: diagnóstico medido y catálogo de mejoras (búsqueda local, ILS, EP, RACER,
  escala, ajuste) con priorización por fases.
- `ils.ils(..., orden_vnd=None)`: operadores de la VND interna del ILS ([-1]*12 = SISR puro; [2, 0, 8, 1, 10] = sólo
  intra-ruta). Por defecto, el comportamiento de siempre. Se pasa con `mejora={"ils_kw": {"orden_vnd": [...]}}`.
- `experiments/diag_iteraciones_rivales.py`, `diag_ils_variantes.py`, `diag_racer_fases.py`,
  `diag_anytime_rivales.py` y sus salidas en `results/diagnostico_2026-12-16/`.
- `docs/PLAN_ARTICULO2.md`: T3 pasa a ser el motor de búsqueda local v2; nuevos T9 (flota) y T10 (perturbación y
  aceptación); orden revisado. `docs/HOJA_DE_RUTA.md`: pendientes y decisión del 16‑12 (tarde).

## 0.9.0.dev0 · 16‑12‑2026 · creación de cvrp-lab
- Paquete `cvrplab` a partir de `racer` (racer-cvrp v0.8.8). Ver `docs/ORIGEN.md`.
- `cvrplab.rivales`: HGS-CVRP, FILO, FILO2 y AILS-II como procesos externos; validación con el evaluador propio;
  traza de mejor coste; integración en `resolver` (nombres `HGS-CVRP`, `FILO`, `FILO2`, `AILS-II`).
- `scripts/rivales/compilar_rivales.sh`: descarga con commits fijados (sin las carpetas de resultados de
  FILO/FILO2) y compila; AILS-II con semilla (`Semilla.java`) y envoltorio que escribe la solución (`CvrpLab.java`).
- `cvrplab.campana` + `scripts/campana.py`: campañas instancia × método × semilla, un hilo por ejecución, en
  paralelo con afinidad, reanudables, con precalentamiento de numba, «coste en el límite» y agregación a CSV.
- `banco.calentar_metodos`: repite hasta que el ILS itera (antes, con la caché vacía, el ILS se compilaba dentro
  del primer presupuesto medido).
- `pyvrp_puente`: carpeta `_pyvrp/` relativa a la raíz del repositorio.
- `scripts/instancias.py` (inventario, importación de CVRPLIB, comprobación de BKS) y
  `scripts/comprobar_regresion.py` + `tests/datos/referencia_racer_v088.csv` (126 casos del artículo 1).
- Instancias: las 100 X.
- Configs R0 (humo), R1 (piloto 20 X) y borradores R2–R4.
- Tests: 57 (47 heredados + regresión + 9 de rivales y campañas).
