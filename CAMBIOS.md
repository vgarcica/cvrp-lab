# Cambios

## 17‑12‑2026 · protocolo HPC movido a `docs/` del contenedor y guarda de hilos hermanos
- `cvrp-lab/docs/PROTOCOLO_LABORATORIO_HPC.md` → `docs/PROTOCOLO_LABORATORIO_HPC.md` (raíz del contenedor, sirve
  a todos los laboratorios); nuevo índice `docs/README.md`; rutas internas y enlaces de `cvrp-lab` actualizados.
- `campana._nucleos`: valida que una lista explícita de `nucleos` no repita hilos hermanos SMT (`ValueError`) y
  `campana._hermanos`/`_parse_lista_cpu` leen `thread_siblings_list` de sysfs (con reserva SMT2). Test nuevo en
  `tests/test_rivales.py` (65 tests).
- Paquete de restauración previo: `restore/docs/20261217T121517Z_docs_PROTOCOLO_HPC_pre_modify.tar.gz`.

## 17‑12‑2026 · variantes en campaña, R0 y protocolo HPC
- `campana._metodos`: las entradas de `metodos` pueden ser cadenas o variantes
  `{"nombre", "metodo", "mejora"}`; el planificador las intercala en la misma campaña y `ejecutar_trabajo` fusiona
  la `mejora` de la variante sobre la de la campaña. Test nuevo en `tests/test_rivales.py` (64 tests en total).
- `configs/R0_humo.json`: `paralelo: 8` y `nucleos: [0..7]` (cuota cgroup = 8 CPU); `configs/R0_variantes.json`:
  ablación de 7 variantes del método propio (original, actual, ILS `rvnd_fijos=2`, intra‑ruta, SISR puro,
  `vnd_sel=1.0`, `k_rec2=20`), 2 X, 5 semillas, 10 s, 1 hilo.
- `results/R0_humo` rehecha (28 ejecuciones) y `results/R0_variantes` creada (70 ejecuciones), con
  `resumen_ampliado.csv` / `comparativa*.csv` derivados de los CSV de `campana.agregar`.
- `docs/PROTOCOLO_LABORATORIO_HPC.md` (hoy en `../docs/`): hardware y límites cgroup medidos, evidencia de `bench`, reparto de CPU,
  protocolo de campañas, checklist, ficha de máquina para el artículo y errores frecuentes. Enlazado desde
  `README.md`, `docs/PROTOCOLO_EXPERIMENTAL.md`, `docs/HOJA_DE_RUTA.md` y `results/README.md`.
- Paquete de restauración previo: `restore/cvrp-lab/20261217T110130Z_cvrp-lab_R0_variantes_pre_modify.tar.gz`
  (+ `.sha256`). No se modificó el núcleo del algoritmo.

## Parche 02 · 16‑12‑2026 · fase 0
- **T1 plazos.** `vnd_fast(..., plazo=)` y `_vi_core(..., plazo=)` se cortan al vencer (comprobación antes de cada
  operador). `rre_ep_vnd` pasa el plazo vigente a sus VND completas. La VNDi inicial de cada cadena del ILS recibe
  el fin del presupuesto. El ILS mira el reloj en cada iteración cuando tardan > 1 ms, y entonces su VNDi también
  recibe el plazo. XL-n1981 con 10 s: de 15,6 a 10,0 s.
- **`rvnd_fijos`** (`rre_ep_vnd`, `ils` y `MEJORA_DEFECTO`): con orden aleatorio, cross-exchange y SWAP* van
  siempre al final. **Por defecto 2 en el método completo** (en el artículo 1 era 0, permutación completa).
- `vndi._vi_core_ws` y `vi_buffers`: núcleo de la VNDi con vectores de trabajo dados. El ILS los reserva una vez.
- Opciones nuevas, desactivadas por defecto tras probarlas: `ils(vnd_sel=)` (VND selectiva), `ils(k_rec2=)`
  (reinserción sin escaneo completo) y `rre_ep_vnd(ep_max_L=)` / `mejora["ep_max_L"]` (EP sólo con rutas cortas;
  sin evaluar).
- `experiments/diag_plazos.py` y `diag_ils_opciones.py`; `configs/desarrollo/F0_*.json`; `results/desarrollo/`
  (campañas F0 antes/después y pruebas de la fase 0).
- Tests: 63 (+6: plazo de la VND, cuatro opciones del ILS y EP condicional). El test del ILS compila antes de
  medir aunque la caché de numba esté vacía.
- `docs/ANALISIS_MEJORAS_MOTOR.md` §8: resultado de la fase 0.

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
