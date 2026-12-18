# cvrp-lab

Laboratorio (privado) para el CVRP: la metaheurística propia — **RACER** (*Route Absorption Construction with Exact
Re-evaluation*) + bolsa de expulsión (EP) + ILS — frente al estado del arte, con el mismo presupuesto y en la misma
máquina: **HGS-CVRP**, **FILO**, **FILO2**, **AILS-II**, **PyVRP-ILS** (0.14) y **PyVRP-HGS** (0.12.2).
PyVRP-HGS se conserva en el código y en la prueba de humo, pero **queda fuera de las campañas R1 en adelante**
(18-12-2026: antiguo y redundante).

Deriva de [racer-cvrp v0.8.8](https://github.com/vgarcica/racer-cvrp) (artículo 1). Ver `docs/ORIGEN.md`.

## Documentación
| Fichero | Contenido |
|---|---|
| `CLAUDE.md` | convenciones de trabajo (también para Claude Code) |
| `docs/PLAN_ARTICULO2.md` | hipótesis, paquetes de trabajo T1–T10, campañas, revista, calendario |
| `docs/ANALISIS_MEJORAS_MOTOR.md` | diagnóstico medido del motor y catálogo priorizado de mejoras |
| `docs/ESTADO_DEL_ARTE.md` | rivales, referencias, resultados publicados, cómo se ejecuta cada uno |
| `docs/PROTOCOLO_EXPERIMENTAL.md` | reglas de comparación (un hilo, tiempo, semillas, estadística) |
| `../docs/PROTOCOLO_LABORATORIO_HPC.md` | **transversal del contenedor**: hardware real, reparto de CPU, checklist de campañas y ficha de máquina |
| `../docs/CVRP_benchmarks.md` | comparativa portátil vs cloud (17‑12‑2026): constructor RACER, escalado del ILS y throughput de campaña |
| `docs/HOJA_DE_RUTA.md` | estado, pendientes con fecha, decisiones |
| `docs/envios/` | **privado, fuera de git**: una carpeta por artículo (borradores, cartas, revisiones) |

## Instalación

**Windows (desarrollo)**
```powershell
cd C:\ruta\cvrp-lab
python -m venv .venv; .venv\Scripts\activate
pip install -e .[experiments,pyvrp,dev]
python -m pytest -q
```

**WSL2 / Ubuntu 24.04 (rivales y campañas definitivas)**
```bash
sudo apt update && sudo apt install -y git cmake g++ make default-jdk python3-venv python3-dev
cd ~ && git clone git@github.com:vgarcica/cvrp-lab.git && cd cvrp-lab     # o copiar la carpeta a ~/
python3 -m venv .venv && source .venv/bin/activate
pip install -e .[experiments,pyvrp,dev]
bash scripts/rivales/compilar_rivales.sh          # ~2 min; deja rivales/bin/ y rivales/VERSIONES.txt
python -m pytest -q                               # 65 tests (los de rivales ya no se saltan)
python scripts/campana.py configs/R0_humo.json    # prueba de humo, ~1-2 min con 6 en paralelo
```
Trabajar dentro del sistema de ficheros de Linux (`~/cvrp-lab`), no en `/mnt/c/...` (mucho más lento).

## Campañas
```bash
python scripts/campana.py configs/R1_X_piloto.json --estimar    # trabajos y horas
python scripts/campana.py configs/R1_X_piloto.json              # ejecutar (se reanuda solo si se corta)
python scripts/campana.py configs/R1_X_piloto.json --agregar    # rehacer ejecuciones.csv, trazas.csv, resumen.csv
```
Cada ejecución es un proceso de un hilo, fijado a un núcleo, con su JSON en `results/<campaña>/trabajos/`.
Al arrancar se guarda `maquina.json` (CPU, núcleos, SMT, cuota y RAM del cgroup); si una campaña interrumpida se
intenta reanudar en una máquina distinta, `campana.lanzar` aborta. `--carpeta` permite reanudar una carpeta
histórica concreta (p. ej. `results/R1_X_piloto_nodo5_parcial/`).
Nombres de método: los del artículo 1 (`RACER+EP-ILS-RVNDi`, `RACERg50+EP-ILS-RVNDi`, `CW+EP-ILS-RVNDi`, …) y los
rivales `HGS-CVRP`, `FILO`, `FILO2`, `AILS-II`, `PyVRP-ILS`, `PyVRP-HGS` (este último ya no se incluye en R1+).
Para ablaciones, `metodos` admite variantes con parámetros propios:
`{"nombre": "Original (rvnd_fijos=0)", "metodo": "RACER+EP-ILS-RVNDi", "mejora": {"rvnd_fijos": 0}}`
(ver `configs/R0_variantes.json` y `../docs/PROTOCOLO_LABORATORIO_HPC.md` §4.4).

## Comprobaciones
```bash
python scripts/comprobar_regresion.py      # constructores idénticos a v0.8.8 (126 casos)
python scripts/instancias.py --comprobar   # las BKS son soluciones factibles con su coste
python experiments/verificacion_equivalencia.py 21 300 60   # banco adversarial RAC = RACER
```

## Licencias
Código propio: MIT. Los rivales se descargan de sus repositorios (todos MIT) y no se redistribuyen aquí.
