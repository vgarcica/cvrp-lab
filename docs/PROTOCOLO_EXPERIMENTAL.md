# Protocolo experimental (artículo 2)

Reglas para que la comparación con el estado del arte resista a un revisor. Si algo de aquí cambia, se anota
la fecha y el motivo en `docs/HOJA_DE_RUTA.md` (decisiones).

## 1. Máquina y entorno
- **Una sola máquina** para todos los métodos de una campaña (la de Víctor). Se guarda CPU, sistema y versiones
  en cada JSON (`entorno`), y los commits de los rivales (`rivales/VERSIONES.txt`).
- **Campañas definitivas en WSL2 (Ubuntu 24.04)**: FILO y FILO2 sólo compilan con GCC/Clang (`-march=native`,
  `-flto`), y `taskset` sólo existe en Linux. Todos los métodos, también el nuestro, corren en el mismo WSL2.
  Windows nativo sirve para desarrollar, no para las tablas.
- Durante una campaña: equipo enchufado, plan de energía de alto rendimiento, sin suspensión, **sin usar el
  ordenador** y **sin tocar el código** (cambia lo que se mide e invalida la caché de numba).
- WSL2: dar memoria suficiente en `%UserProfile%\.wslconfig` (`memory=`), p. ej. el 75 % de la RAM.
- **Contenedor MAXSIM (medido el 18‑12‑2026, nodo 4 · NYC)**: una CPU Intel Xeon E5‑2695 v4 (2 sockets × 18
  núcleos = **36 núcleos físicos / 36 hilos lógicos, sin SMT**) con cuota cgroup de **12 CPU** y **32 000 MiB de
  RAM** (`cpuset 0-35`). La comparación de un hilo usa como máximo **12 trabajadores** (cuota); los pares del
  socket 0 (`0,2,…,22`) fueron la combinación más consistente en las pruebas. El gobernador `schedutil` da
  frecuencia variable: el semáforo usa tareas de 3 s por defecto (`--objetivo 3.0`). Configs: ajustar `paralelo`
  (hasta 12) y `nucleos` (`auto` o los pares del socket 0) al semáforo. Detalles, evidencia de estabilidad y
  ficha de máquina para el artículo en `../../docs/PROTOCOLO_LABORATORIO_HPC.md` (protocolo del laboratorio,
  transversal del contenedor). Máquinas históricas: nodo 5 (Madrid, Ryzen 9 9955HX, cuota 8 CPU, hasta el
  18‑12‑2026 04:49 UTC) y nodo 6 (Helsinki, Ryzen 5 3600, 6 núcleos / 12 hilos, cuota 12 CPU, hasta ~07:40 UTC).

## 2. Un hilo por ejecución, varias a la vez
- La literatura (HGS-CVRP, FILO, FILO2, AILS-II, Queiroga et al. 2026) compara **ejecuciones de un hilo**. Es la
  comparación principal: nuestro método con 1 hilo numba; cada rival, 1 proceso.
- `paralelo` ejecuciones simultáneas, cada una fijada a un **núcleo físico distinto** (`taskset`; en «auto», un
  representante por grupo de `thread_siblings_list`, nunca asumir pares). Por defecto, núcleos físicos − 2. Las variables `OMP/MKL/OPENBLAS_NUM_THREADS`
  van a 1; la JVM de AILS-II usa `-XX:+UseSerialGC -XX:ActiveProcessorCount=1`.
- Todas las ejecuciones simultáneas comparten caché L3 y memoria: el orden de los trabajos intercala métodos
  (semilla por fuera; instancias de mayor a menor; métodos alternos) para que esa carga se reparta por igual.
- **Comparación secundaria (opcional)**: nuestro método con N hilos frente a la mejor de N ejecuciones de cada
  rival, a igual tiempo de pared (lo que se hizo con PyVRP en el artículo 1). En este contenedor (6 núcleos
  físicos, 12 hilos lógicos, cuota 12 CPU) se declara el N usado (12 hilos lógicos o 6 físicos). Va aparte y no
  sustituye a la principal.

## 3. Presupuesto de tiempo
- Mismo límite T para todos. Cada rival lo recibe con su propio criterio de parada (detalles en
  `docs/ESTADO_DEL_ARTE.md` §4). **En el nuestro, T incluye la construcción.** En HGS-CVRP y AILS-II, T empieza tras
  leer la instancia (ligera ventaja para ellos: se acepta y se dice).
- Se guardan tres cosas por ejecución: coste final, **coste en el límite** y tiempo de pared medido desde fuera.
  - *Coste en el límite*: el final si el método terminó dentro de T + max(0,5 s; 1 %); si no, el mejor de su traza
    con t ≤ T. Así no premiamos a quien se pasa (AILS-II se pasa hasta ~1 s; FILO/FILO2 terminan en T).
  - *Excedido*: más de T + max(1 s; 5 %). Se informa en todas las tablas (nº de ejecuciones excedidas por método).
- Reglas de T (`tiempo` en la configuración): `{"regla": "dimacs"}` = 2,4·n s (DIMACS 2021); `{"s_100": x}` =
  x·n/100 s; `{"tiempo_s": x}`; con `max_s`/`min_s` opcionales.
- **Coste de la regla DIMACS** en las 100 X: 41 222 clientes × 2,4 s = 27,5 h de CPU por método y semilla. Con 6
  métodos × 5 semillas y 6 en paralelo serían ~137 h: inviable de entrada. Presupuesto de trabajo: **0,6·n s
  (s_100 = 60, un cuarto de DIMACS)**: 6,9 h por método y semilla en las 100 X (con 6 métodos × 5 semillas,
  ~206 h de CPU, ~35 h de pared con 6 en paralelo). **PyVRP-HGS queda excluido de R1 en adelante** (18‑12‑2026:
  antiguo y redundante); se conserva en el código y en R0_humo, no se borra.
- **Las curvas de calidad frente a tiempo de una ejecución con límite T no equivalen a ejecuciones con límites
  menores**: FILO/FILO2 (recocido con temperatura según el tiempo), AILS-II (ajuste de la distancia de referencia
  según el límite) y el nuestro (fracción de EP) planifican según T. Si el artículo informa de varios
  presupuestos, cada uno es una campaña (o un subconjunto) con su propio T.

## 4. Instancias
- X (100), XL (100; aquí 15: el resto se importa de CVRPLIB con `scripts/instancias.py --importar`), XXL (10).
- BKS: los `.sol` de `instances/`. `python scripts/instancias.py --comprobar` verifica que cada BKS es una solución
  factible con el coste indicado; `--bks` guarda `instances/bks.csv` con los hashes. **Antes de las tablas finales**
  se actualizan las BKS desde CVRPLIB y se recalculan los gaps con `campana.agregar` (el coste de cada ejecución
  está guardado; el gap se recalcula).
- **Ajuste de parámetros (irace) con instancias que no salen en las tablas**: generadas con el generador de XL de
  CVRPLIB o un subconjunto de X separado de antemano. Se documenta la partición antes de ajustar.

## 5. Semillas, réplicas y estadística
- 5 semillas por instancia y método (10 en X si el presupuesto lo permite). Semillas: `rep` para el nuestro;
  `rep + 1` para los rivales (con `procesos = 1`).
- Por instancia: gap medio, mejor y desviación. Entre métodos: **Wilcoxon de rangos con signo emparejado por
  instancia** sobre las medias por instancia (las observaciones independientes son las instancias, no las
  ejecuciones), con corrección de Holm cuando se compara un método con varios. Victorias/empates/derrotas por
  instancia. Perfiles de rendimiento como figura.
- Se informan **todas** las instancias y semillas de cada campaña, incluidas las que perdemos. Nada de elegir
  subconjuntos después de ver los resultados. Si una instancia o un método se excluye, se dice cuál y por qué.

## 6. Reproducibilidad
- Cada campaña: `configs/R*.json` (versionado) → `results/<nombre>/` con `config.json`, un JSON por ejecución
  (coste, traza, tiempos, entorno, orden exacta del rival) y los CSV agregados. Los `.sol` se quedan en local.
- Al arrancar, `campana.lanzar` escribe `maquina.json` en la carpeta de la campaña (huella de CPU, núcleos, SMT,
  cuota CPU y RAM del cgroup) y la incluye en `entorno` de cada trabajo. Una campaña interrumpida **no se puede
  reanudar** si la huella de la máquina actual difiere: se archiva y se lanza una nueva. El panel HPC aplica la
  misma comprobación antes de lanzar.
- Los rivales se compilan con commits fijados; el envoltorio y el parche de semilla de AILS-II están en
  `scripts/rivales/` y descritos en `docs/ESTADO_DEL_ARTE.md`.
- La caché de numba se llena antes de medir (precalentamiento automático): sin ello, la primera ejecución compila
  dentro de su presupuesto (visto en R0: 20 s con límite 10 y ninguna iteración de ILS).

## 7. Lecciones del artículo 1 que aplican aquí
1. **Efecto de sesión**: D2c y D2 (mismo código, distinto día) diferían un 20 % en iteraciones de ILS. Los
   controles van en la misma campaña; no se comparan gaps absolutos entre campañas.
2. **Plazos**: en Flanders2 el RCW se pasó un 20 % y el ILS no llegó a ejecutarse (la ronda de EP no se
   interrumpía). Todo método debe respetar T; se mide y se informa el exceso.
3. **Igualdad de condiciones**: el RCW ganaba «gratis» cuando tenía más tiempo que RACER; se corrigió dándole el
   mismo tiempo. Aquí la regla es la misma para todos: mismo T, misma máquina, mismo número de hilos.
4. **Cifras desde scripts**: en el artículo 1 hubo 5 redondeos que no coincidían con los CSV hasta que las tablas
   se regeneraron con `scripts/tablas_articulo1.py`. Aquí, todas las tablas desde el primer borrador con script.
5. **Equivalencia exacta**: la regla I3 tenía un fallo silencioso con K ≤ 5 que sólo apareció con un banco
   adversarial. Cualquier aceleración de RACER pasa `comprobar_regresion.py` y `verificacion_equivalencia.py`.
6. **BKS y versiones**: anotar de dónde y cuándo salen las BKS; fijar versiones de todo lo externo.
