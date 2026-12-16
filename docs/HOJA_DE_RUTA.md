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
| 4 | **T1 plazos estrictos** (EP/VND/ILS/RCW) con 1 hilo; comprobar exceso en R0 y en las 20 X de R1 con 5 s | Claude Code | antes de R1 |
| 5 | **R1** (piloto 20 X, 7 métodos, 5 semillas, 0,6·n s) | máquina de Víctor | una noche tras T1 (~8 h con 6 en paralelo) |
| 6 | Leer AILS-II y FILO2 completos (presupuestos, máquinas, cómo informan) | Víctor + Claude | enero |
| 7 | Importar las 100 XL de CVRPLIB (`scripts/instancias.py --importar`) y `--comprobar` | Víctor | enero |
| 8 | Decidir tesis, presupuestos de R2–R4 y revista a la vista de R1 | Víctor | tras R1 |
| 9 | Artículo 1: esperar editor; si piden revisión, prioridad máxima (experimentos con racer-cvrp v0.8.8) | — | cuando llegue |
| 10 | Artículo 1: experimento opcional de Paessens como arranque en XL (pregunta probable de revisor, ~2 h) | — | si hay hueco antes de la revisión |

## Decisiones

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
