# CLAUDE.md — instrucciones para trabajar en cvrp-lab

Laboratorio privado de Víctor García Carrasco (UPC, Departamento de Estadística e Investigación Operativa) para el
**artículo 2**: la metaheurística completa (RACER + EP + ILS) frente al estado del arte del CVRP, y después el
**artículo 3** (CVRPTW). Deriva de `racer-cvrp` v0.8.8, el código público del artículo 1 (ver `docs/ORIGEN.md`).

## Cómo trabajar con Víctor
- Español, respuestas breves y directas. Si pide brevedad, nada de preámbulos.
- Al terminar una tarea con varios pasos: qué cambió y dónde, en pocas líneas. Si cambia el texto de un artículo, decir
  **qué cambió y en qué sección/tabla**.
- Pendientes siempre como tabla con columna **«Cuándo»**. Las ejecuciones largas van **de noche**; decir cuánto duran
  (`python scripts/campana.py <config> --estimar`).
- Órdenes para su máquina: **Windows** (PowerShell/cmd) para lo general; **WSL2 (Ubuntu)** para compilar y ejecutar los
  rivales y para las campañas definitivas (ver `docs/PROTOCOLO_EXPERIMENTAL.md`).
- Cuando se pidan o citen artículos: título + enlace (DOI o arXiv). No inventar referencias; si no se puede verificar,
  decirlo.
- Evitar incoherencias y *cherry-picking*: se informan todas las instancias y todas las semillas de cada campaña, también
  donde perdemos. Cada número del artículo sale de un CSV de `results/` mediante un script, nunca a mano.

## Git y confidencialidad
- Repositorio **privado**. `docs/envios/` (borradores, cartas, revisiones) está en `.gitignore` y **nunca** se sube.
- Commits sin líneas `Co-Authored-By` ni menciones a Claude o a herramientas de IA. Autor: Víctor.
- No hacer push ni crear repositorios públicos sin que Víctor lo pida. Antes de cualquier publicación (Zenodo/GitHub
  público al enviar el artículo 2) se crea un repositorio limpio sin `docs/` ni `CLAUDE.md` (como se hizo con
  racer-cvrp).
- La declaración de uso de IA generativa de cada artículo la exige la revista y se mantiene.

## Estructura
```
src/cvrplab/          paquete (numba): constructores, EP, VND/VNDi, ILS, banco, rivales externos, campañas
  rivales.py          HGS-CVRP, FILO, FILO2, AILS-II como procesos externos (validación con evaluador propio)
  pyvrp_puente.py     PyVRP-ILS (instalado, >= 0.13) y PyVRP-HGS (0.12.2 en _pyvrp/)
  campana.py          planificador: instancia × método × semilla, 1 hilo por ejecución, N en paralelo, reanudable
  resolver.py         nombres de método: <constructor>[+<mejora>] o rival (ver docstring)
scripts/
  campana.py          CLI de campañas (configs/R*.json)       experimento.py  banco multihilo (estilo artículo 1)
  instancias.py       inventario, importación y comprobación de BKS
  comprobar_regresion.py   los constructores deben reproducir v0.8.8 (126 casos)
  rivales/compilar_rivales.sh   descarga (commits fijados) y compila los rivales en rivales/ (ignorado por git)
configs/              R0 (humo), R1 (piloto X), R2–R4 (borradores de las campañas del artículo 2)
instances/            100 X, 15 de las 100 XL, 10 XXL (+ README con fuentes)
results/              una carpeta por campaña (JSON por ejecución + CSV agregados)
docs/                 PLAN_ARTICULO2, ANALISIS_MEJORAS_MOTOR, ESTADO_DEL_ARTE, PROTOCOLO_EXPERIMENTAL, HOJA_DE_RUTA, ORIGEN
docs/envios/          PRIVADO (gitignored): articulo1_racer/, articulo2_metaheuristica/, articulo3_cvrptw/
```

## Órdenes habituales
```bash
pip install -e .[experiments,pyvrp,dev]
python -m pytest -q                                   # 57 tests; los de rivales se saltan si no están compilados
bash scripts/rivales/compilar_rivales.sh              # WSL2/Linux; ~2 min
python scripts/campana.py configs/R0_humo.json        # prueba de humo (~5 min)
python scripts/campana.py configs/R1_X_piloto.json --estimar
python scripts/comprobar_regresion.py --conjuntos X SINT
```

## Reglas técnicas que no se negocian
1. **Exactitud de RACER**: cualquier cambio en `lazy.py`, `rac.py`, `cw.py` o los constructores debe pasar
   `scripts/comprobar_regresion.py` (mismo coste y rutas que v0.8.8) y `experiments/verificacion_equivalencia.py`.
   Si cambian las evaluaciones, es una aceleración (bien) y se dice; si cambia una trayectoria, es un error.
2. **Nada de números de memoria**: tablas y cifras del artículo se generan con scripts desde `results/`.
3. **Comparaciones sólo dentro de la misma campaña** (misma sesión, misma máquina, mismos controles). No comparar
   gaps absolutos entre sesiones.
4. **No tocar el código durante una campaña** (invalida la caché de numba y cambia lo que se mide).
5. Las soluciones de los rivales se validan siempre con el evaluador propio; su coste informado no se usa.
6. Los tests deben pasar antes de cada commit.
