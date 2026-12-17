# Hoja de ruta de cvrp-lab

Registro vivo: estado, pendientes con fecha y decisiones. Lo más reciente arriba. El historial completo del
artículo 1 (versiones, experimentos D/F, decisiones) está en
`docs/envios/articulo1_racer/historico/HOJA_DE_RUTA_racer-cvrp.md` (privado).

## Estado (16‑12‑2026)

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
| 5 | **R1** (piloto 20 X, 7 métodos, 5 semillas, 0,6·n s) con el código del parche 02: línea base honesta | máquina de Víctor | esta noche o la siguiente (~8 h con 6 en paralelo) |
| 5b | **Fase 1: motor de búsqueda local v2** (granular por nodo, O(1), nodos activos, datos de segmento) | Claude Code | enero (2–3 semanas) |
| 6 | Leer AILS-II y FILO2 completos (presupuestos, máquinas, cómo informan) | Víctor + Claude | enero |
| 7 | Importar las 100 XL de CVRPLIB (`scripts/instancias.py --importar`) y `--comprobar` | Víctor | enero |
| 8 | Decidir tesis, presupuestos de R2–R4 y revista a la vista de R1 | Víctor | tras R1 |
| 9 | Artículo 1: esperar editor; si piden revisión, prioridad máxima (experimentos con racer-cvrp v0.8.8) | — | cuando llegue |
| 10 | Artículo 1: experimento opcional de Paessens como arranque en XL (pregunta probable de revisor, ~2 h) | — | si hay hueco antes de la revisión |

## Decisiones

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
