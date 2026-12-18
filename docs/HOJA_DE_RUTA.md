# Hoja de ruta de cvrp-lab

Registro vivo: estado, pendientes con fecha y decisiones. Lo más reciente arriba. El historial completo del
artículo 1 (versiones, experimentos D/F, decisiones) está en
`docs/envios/articulo1_racer/historico/HOJA_DE_RUTA_racer-cvrp.md` (privado).

## Estado (18‑12‑2026)

| Artículo | Estado |
|---|---|
| 1 · RACER (constructor) | Enviado a *Computers & Operations Research* el 14‑12‑2026; en la recepción técnica de Elsevier («NSE INGEST»), sin editor todavía. Código: `vgarcica/racer-cvrp` v0.8.8, doi:10.5281/zenodo.25166026 |
| 2 · Metaheurística completa | Empieza aquí. Objetivo Q1, marzo de 2027 (`docs/PLAN_ARTICULO2.md`) |
| 3 · CVRPTW | Desde abril de 2027. Objetivo Q2, junio–julio de 2027 |

## Pendientes

| # | Qué | Quién | Cuándo |
|---|---|---|---|
| 1 | Crear repositorio **privado** `cvrp-lab` en GitHub, descomprimir, primer commit (sin `docs/envios/`) | Víctor | ya |
| 2 | WSL2 + Ubuntu 24.04; `apt install git cmake g++ make default-jdk python3-venv`; `pip install -e .[experiments,pyvrp,dev]`; `pytest` | Víctor (o Claude Code) | esta semana |
| 3 | `bash scripts/rivales/compilar_rivales.sh` y `python scripts/campana.py configs/R0_humo.json` en WSL2 | Víctor | esta semana (~10 min) |
| 4 | ~~Fase 0~~ hecha el 16‑12 (parche 02): plazos arreglados; calidad sin cambios (ver ANALISIS §8) | — | hecho |
| 4b | Fijar el **banco de desarrollo** (12 instancias fuera de R1–R3, 4 clases de L) | Víctor + Claude | antes de la fase 1 |
| 5 | **R1** (piloto 20 X, 6 métodos sin PyVRP-HGS, 5 semillas, 0,6·n s) con el código del parche 02: línea base honesta en NYC (nodo 4, hasta 12 trabajadores) | máquina de Víctor | esta noche o la siguiente (~4,8 h con 12 en paralelo si el semáforo pasa) |
| 5b | **Fase 1: motor de búsqueda local v2** (granular por nodo, O(1), nodos activos, datos de segmento) | Claude Code | enero (2–3 semanas) |
| 6 | Leer AILS-II y FILO2 completos (presupuestos, máquinas, cómo informan) | Víctor + Claude | enero |
| 7 | Importar las 100 XL de CVRPLIB (`scripts/instancias.py --importar`) y `--comprobar` | Víctor | enero |
| 8 | Decidir tesis, presupuestos de R2–R4 y revista a la vista de R1 | Víctor | tras R1 |
| 9 | Artículo 1: esperar editor; si piden revisión, prioridad máxima (experimentos con racer-cvrp v0.8.8) | — | cuando llegue |
| 10 | Artículo 1: experimento opcional de Paessens como arranque en XL (pregunta probable de revisor, ~2 h) | — | si hay hueco antes de la revisión |

## Decisiones

**18‑12‑2026 · Migración a NYC (nodo 4), semáforo de 3 s y protección de reanudación**
- El contenedor 207 pasó al **nodo 4 (NYC, host `de8012239fa6`)**: Intel Xeon E5‑2695 v4 (36 núcleos físicos /
  36 hilos, sin SMT), cuota **12 CPU** y **32 000 MiB** (`cpuset 0-35`). El Ryzen 5 3600 de Helsinki quedó como
  máquina histórica. El gobernador `schedutil` (1,2–3,3 GHz) dispersa los núcleos con tareas cortas: el semáforo
  pasa a usar **tareas de 3 s por defecto** (`--objetivo 3.0`), configurable en el panel (3 s / 0,8 s).
- El benchmark de NYC (1/6/8/12 hilos) está en `results/bench_maquinas_2026-12-18/bench_nyc.json` y en
  `../../docs/CVRP_benchmarks.md`: 491,3 it/s con 12 hilos (8,13×), R1 estimada ≈4,84 h de pared.
- `cvrp-lab` guarda `maquina.json` por campaña y **bloquea la reanudación** si cambia CPU, núcleos, SMT, cuota o
  RAM; `scripts/campana.py` admite `--carpeta` para reanudar carpetas archivadas. El panel HPC muestra la
  compatibilidad de hardware y deshabilita «Reanudar» cuando la máquina no coincide (por ejemplo,
  `R1_X_piloto_nodo5_parcial`).
- El parcial de R1 del nodo 5 sigue archivado y visible en el panel como `R1_X_piloto_nodo5_parcial`; la R1
  canónica queda limpia (600 trabajos) y sin lanzar hasta decidir trabajadores/CPUs con el semáforo de 3 s.

**18‑12‑2026 · R1 sin PyVRP-HGS y benchmark de 1/4/6/12 hilos**
- PyVRP-HGS (0.12.2) deja de incluirse en las campañas **R1 en adelante** (antiguo y redundante). **No se borra**:
  método, puente y versión siguen intactos y R0_humo lo conserva. `R1_X_piloto` y `R2_X_completo` pasan a 6
  métodos; R1 queda en **600 trabajos**, ~39,4 h de CPU (~6,8 h de pared con 6 en paralelo); R2 en ~206 h de CPU
  (~35 h con 6 en paralelo). R3 y R4 ya lo excluían.
- El parcial de R1 del nodo 5 (460/700 trabajos, 7 métodos) se conserva archivado en
  `results/R1_X_piloto_nodo5_parcial/`; la R1 nueva del nodo 6 se lanzará limpia, sin mezclar máquinas.
- `experiments/bench_maquina.py`: reparte el resto de N iteraciones entre las primeras cadenas cuando N no es
  divisible entre H, usa `--hilos` por defecto 1,4,6,12 y guarda hostname, cuota CPU (`cpu.max`), `memory.max` y
  cpuset en `hardware`. Medida en Helsinki en `results/bench_maquinas_2026-12-18/bench_helsinki.json`; comparativa
  con portátil y Madrid en `../../docs/CVRP_benchmarks.md`.
- Ficha de hardware comparada **MAD (nodo 5)** vs **Helsinki (nodo 6)** en
  `../../docs/PROTOCOLO_LABORATORIO_HPC.md`, con los valores medidos (mandan sobre el prompt del contenedor).

**18‑12‑2026 · Migración al nodo 6 (Helsinki) y afinidad flexible**
- El contenedor 207 pasó del nodo 5 (Ryzen 9 9955HX, cuota 8 CPU, 16 000 MiB) al nodo 6 (Ryzen 5 3600, 6 núcleos
  físicos / 12 hilos, cuota 12 CPU, 32 000 MiB, host `b7e25508b2be`) el 18‑12 a las 04:49 UTC; R1 quedó
  interrumpida con **460/700** trabajos hechos (240 pendientes).
- Semáforo en el nodo 6 con `--cpus auto`: 6 trabajadores → NO_ESTABLE (0/5 y 2/5 limpias); 5 → NO_ESTABLE (2/5);
  4 → ESTABLE (4/5, CV mediano 4,74 %, paralelo 3,83/4). Informes
  `../bench/results/preflight_cpu_20261218T061948Z.json`, `062103Z`, `062133Z` y `062219Z`.
- `bench/estabilidad_cpu.py` admite `--cpus` (lista/rango/auto) y calibra en la CPU elegida; `campana.py` admite
  `--nucleos` y `_nucleos("auto")` ya no supone pares: usa `thread_siblings_list`; `banco.entorno()` guarda
  `afinidad_cpu`; configs R0/R1 pasan a `paralelo: 6`, `nucleos: [0..5]`.
- R1 no se reanuda sin decisión: los 460 trabajos previos son del nodo 5 y los 240 pendientes irían en el nodo 6;
  no mezclar máquinas en una misma tabla sin declararlo. Opciones: reiniciar R1 en el nodo 6 (4–6 trabajadores) o
  reanudar documentando la migración.

**17‑12‑2026 · Comparativa portátil vs cloud y R1 preparada**
- `bench_cloud.json` y `bench_laptop.json` guardados en `results/bench_maquinas_2026-12-17/`; comparativa en
  `../../docs/CVRP_benchmarks.md` (máquinas, constructor RACER, escalado del ILS, throughput de campaña).
- `configs/R1_X_piloto.json`: añadidos `paralelo: 8` y `nucleos: [0..7]` (cuota cgroup de 8 CPU del contenedor;
  sin ellos se habría lanzado con el valor por defecto 14). Estimación: 700 trabajos, 46,0 h CPU, ≈5,9 h de pared
  con 8 en paralelo (+ precalentamiento).
- Preflight de CPU 14:58 UTC: **ESTABLE** (5/5 rondas limpias, paralelo mediano 7,79/8,0, CV 1,20 %, ralentización
  1,12×, throttling 0,07 %).

**17‑12‑2026 · R0 actualizada, variantes y protocolo HPC del contenedor**
- Máquina medida: una CPU AMD Ryzen 9 9955HX (16 núcleos físicos, 32 hilos lógicos) con cuota cgroup v2 de
  **8 CPU** y **8 GiB de RAM**; `bench/results/summary.json` confirma paralelismo efectivo máximo ≈ 8. Protocolo y
  ficha de máquina en `../../docs/PROTOCOLO_LABORATORIO_HPC.md` (transversal del contenedor).
- `campana` admite variantes con `mejora` propia dentro de `metodos` (un solo planificador, orden intercalado,
  misma afinidad). 65 tests pasan.
- `results/R0_humo` rehecha el 17‑12 con el parche 02, 8 en paralelo, 2 semillas, 10 s (1 min 20 s con
  precalentamiento): 28 ejecuciones válidas. Gap medio: AILS‑II 0,016 %, FILO2 0,028 %, PyVRP‑ILS 0,036 %,
  **RACER+EP‑ILS‑RVNDi 0,048 %**, FILO 0,050 %, HGS‑CVRP 0,080 %, PyVRP‑HGS 0,185 %; AILS‑II excedió T en las 4
  ejecuciones (~11,1 s). No es un resultado (prueba de humo).
- `results/R0_variantes` (7 variantes × 2 X × 5 semillas × 10 s, 8 en paralelo): ILS `rvnd_fijos=2` 0,045 %,
  Original (`rvnd_fijos=0`) 0,056 %, Actual (parche 02) 0,060 %; ILS intra‑ruta 0,166 %, SISR puro 0,180 %,
  `k_rec2=20` 0,217 %, `vnd_sel=1.0` 0,373 %. Diferencias de décimas de punto en 10 s: indicio, no conclusión.

**16‑12‑2026 (noche) · Fase 0 terminada** (parche 02; `docs/ANALISIS_MEJORAS_MOTOR.md` §8)
- Plazos: el método respeta T con 1 hilo (XL-n1981 con 10 s: de 15,6 a 10,0 s).
- `rvnd_fijos=2` por defecto: las VND completas dejan cross-exchange y SWAP* al final. VND inicial de XL-n1981 de
  9,2 a ~1,5 s. En cvrp-lab, `RACER+EP-ILS-RVNDi` ya no es exactamente el del artículo 1.
- F0 (7 instancias × 3 semillas × 30 s): calidad media igual (2,230 → 2,223 %, p = 0,81). VND selectiva y
  reinserción sin escaneo completo, probadas y descartadas.
- No hay victorias rápidas: el siguiente paso con efecto es la fase 1 (motor de búsqueda local v2).

**16‑12‑2026 (tarde) · Diagnóstico del motor** (`docs/ANALISIS_MEJORAS_MOTOR.md`, datos en
`results/diagnostico_2026-12-16/`)
- R0 por sí solo no dice nada (100 clientes, 10 s). Medido a 30 s, 1 hilo: en rutas medias estamos cerca de
  AILS-II/FILO2 (X-n502: 0,10 frente a 0,06–0,07 %); en los extremos de L, muy lejos (XL-n1701: 4,1 frente a 0,5 %;
  XL-n1981: 7,4 frente a 1,2 %).
- El constructor no es el cuello de botella (≤ 1 % de T con 0,6·n s hasta n = 8000); sí la búsqueda local por pares
  de rutas: 24 it/s (rutas de 3) y 3,6 it/s (rutas de 152). Sin la VND inter-ruta, ×100 iteraciones y mejor gap
  en las XL extremas.
- En rutas cortas el gap es sobre todo flota (594 rutas frente a 567 de la BKS y 569 de AILS-II).
- Prioridades: fase 0 (victorias rápidas) → R1 → motor de búsqueda local v2 → perturbación/aceptación y flota con
  la maquinaria de RACER (vecindario de absorción de rutas: candidata a aportación del artículo 2).
- `ils(..., orden_vnd=...)`: VND interna configurable ([-1]*12 = SISR puro) para las ablaciones.

**16‑12‑2026 · Creación de cvrp-lab**
- Repositorio nuevo y privado para el artículo 2 (y luego el 3). Paquete `cvrplab` = `racer` v0.8.8 renombrado;
  versión 0.9.0.dev0. Los experimentos del artículo 1 (configs D/F, resultados, notebook) se quedan en racer-cvrp.
- Rivales: HGS-CVRP, FILO, FILO2, AILS-II (externos, commits fijados) + PyVRP-ILS 0.14 y PyVRP-HGS 0.12.2.
  «ALNS» → AILS-II es el estado del arte a gran escala; el ALNS clásico no se incluye de entrada.
- Comparación principal **de un hilo** (como la literatura), con ejecuciones en paralelo fijadas a núcleos
  (`cvrplab.campana`). La de 16 hilos frente a «mejor de 16» queda como secundaria.
- Campañas definitivas en **WSL2**: FILO/FILO2 no compilan con MSVC y `taskset` es de Linux.
- AILS-II: parche mínimo de semilla y envoltorio que escribe la solución (el original no fija semilla ni guarda
  la solución). Sin `-best`.
- Presupuesto de trabajo 0,6·n s (un cuarto de DIMACS): DIMACS completo en las 100 X costaría ~160 h por campaña.

**16‑12‑2026 · Hallazgos al montar el laboratorio (prueba R0, contenedor de 2 núcleos)**
- Con la caché de numba vacía, `calentar_metodos` no llegaba a compilar el ILS (la EP/VND se comía los 0,6 s) y
  la primera ejecución medida lo compilaba dentro de su presupuesto: X-n106-k14 con límite 10 s tardó 20 s y no
  hizo ninguna iteración de ILS (gap 1,43 %). Corregido: el calentamiento repite con más tiempo hasta que el ILS
  itera, y la campaña precalienta en un proceso aparte antes de lanzar trabajos. Con la corrección: 10,0 s y 0,13 %.
  En el artículo 1 la caché ya estaba llena por campañas anteriores con el mismo código del ILS, así que no afecta
  a sus resultados, pero conviene saberlo.
- R0 (10 s, 2 X, 2 semillas; sólo comprueba la cadena, no es un resultado): todos los rivales dan soluciones
  válidas con nuestro evaluador; AILS-II se pasa ~1,2 s del límite (segundos enteros + arranque de la JVM).
