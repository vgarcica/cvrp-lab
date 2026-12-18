# Estado del arte y rivales del artículo 2

Actualizado: 18‑12‑2026. Lo marcado como **[verificar]** no está comprobado en la fuente primaria.

## 1. Qué comparar y por qué

| Rival | Tipo | Por qué está | Código | Cómo lo ejecutamos |
|---|---|---|---|---|
| **HGS-CVRP** | algoritmo genético híbrido | referencia clásica en X; base de PyVRP-HGS | C++, MIT | `rivales/bin/hgs` (binario oficial) |
| **FILO** | ILS + recocido, granular | escalable; resultados publicados en X y Bélgica (XXL) | C++ (+ COBRA), MIT | `rivales/bin/filo` (parada por tiempo) |
| **FILO2** | FILO para 10⁴–10⁶ clientes | escalado a instancias enormes | C++, MIT | `rivales/bin/filo2` (parada por tiempo) |
| **AILS-II** | ILS adaptativo | el mejor en XL según Queiroga et al. (2026) | Java, MIT | `rivales/bin/AILSII.jar` + envoltorio |
| **PyVRP-ILS** (0.14) | ILS | rival del artículo 1; misma pila Python | pip | `cvrplab.pyvrp_puente` |
| **PyVRP-HGS** (0.12.2) | HGS en PyVRP | la versión de PyVRP anterior al cambio a ILS | pip (carpeta aparte) | `cvrplab.pyvrp_puente`; **excluido de R1 en adelante** (18‑12‑2026), se conserva en código y R0_humo |

Sobre «ALNS» (pregunta de Víctor, 16‑12): el ALNS clásico (Ropke y Pisinger 2006) no es estado del arte en CVRP
hoy. El que gana en instancias grandes es **AILS-II** (*Adaptive Iterated Local Search*), que es casi seguro el
que se recordaba. Si un revisor pidiera ALNS, la referencia sería un ALNS publicado para CVRP con código; no se
incluye de entrada.

Fuera de la primera ronda (sin código oficial a mano): **KGLS / KGLS-XXL** (Arnold y Sörensen 2019; Arnold,
Gendreau y Sörensen 2019) y **SISRs** (Christiaens y Vanden Berghe 2020). Queiroga et al. (2026) sí los
ejecutaron; sus resultados publicados en X y XL sirven como referencia citada **[verificar el acceso a código]**.

## 2. Referencias (título y enlace)

- Vidal, T. (2022). *Hybrid genetic search for the CVRP: Open-source implementation and SWAP\* neighborhood.*
  Computers & Operations Research 140, 105643. https://doi.org/10.1016/j.cor.2021.105643 · código:
  https://github.com/vidalt/HGS-CVRP
- Accorsi, L., Vigo, D. (2021). *A fast and scalable heuristic for the solution of large-scale capacitated vehicle
  routing problems.* Transportation Science 55(4), 832–856. https://doi.org/10.1287/trsc.2021.1059 · código:
  https://github.com/acco93/filo (+ https://github.com/acco93/cobra)
- Accorsi, L., Vigo, D. (2024). *Routing one million customers in a handful of minutes.* Computers & Operations
  Research 164, 106562. https://doi.org/10.1016/j.cor.2024.106562 · arXiv: https://arxiv.org/abs/2306.14205 ·
  código: https://github.com/acco93/filo2
- Máximo, V. R., Cordeau, J.-F., Nascimento, M. C. V. (2024). *AILS-II: An adaptive iterated local search heuristic
  for the large-scale capacitated vehicle routing problem.* INFORMS Journal on Computing 36(4), 974–986.
  https://doi.org/10.1287/ijoc.2023.0106 · arXiv: https://arxiv.org/abs/2205.12082 · código:
  https://github.com/vinymax10/AILS-CVRP
- Queiroga, E., Martinelli, R., Subramanian, A., Uchoa, E., Vidal, T. (2026). *The XL instances for the capacitated
  vehicle routing problem.* arXiv:2601.11467. https://arxiv.org/abs/2601.11467
- Uchoa, E. et al. (2017). *New benchmark instances for the capacitated vehicle routing problem.* EJOR 257(3),
  845–858. https://doi.org/10.1016/j.ejor.2016.08.012
- Arnold, F., Gendreau, M., Sörensen, K. (2019). *Efficiently solving very large-scale routing problems.* C&OR 107,
  32–42. https://doi.org/10.1016/j.cor.2019.03.006
- Wouda, N. A., Lan, L., Kool, W. (2024). *PyVRP: A high-performance VRP solver package.* INFORMS Journal on
  Computing 36(4), 943–955. https://doi.org/10.1287/ijoc.2023.0055
- CVRPLib BKS Challenge (12‑01 a 11‑02‑2026, 100 XL): https://galgos.inf.puc-rio.br/cvrplib/en/bks_challenge/overview
  (informe: https://galgos.inf.puc-rio.br/cvrplib/uploads/files/report.pdf). Los métodos de los equipos son el
  estado del arte «sin límite de recursos» en XL; no son comparables con ejecuciones de un hilo, pero hay que citarlo.

## 3. Resultados publicados de referencia (Queiroga et al. 2026, arXiv v1)

Un hilo por ejecución (Calcul Québec / Digital Research Alliance of Canada; CPU no indicada en el texto).

| Método | X, 50 ejec. × 10 min: gap mejor / medio (%) | XL: gap medio a la BKS inicial (%) |
|---|---|---|
| AILS-II | 0,01 / 0,08 | 0,07 |
| HGS-CVRP | 0,07 / 0,15 | — |
| FILO2 | 0,07 / 0,19 | 0,21 |
| FILO | 0,08 / 0,22 | 0,25 |
| SISRs | 0,08 / 0,24 | — |
| KGLS-XXL | 0,29 / 0,48 | 1,00 |
| LKH-3 | 0,96 / 1,61 | — |
| OR-Tools | 2,96 / 3,95 | — |

En XL: 60 ejecuciones de 2 h por método e instancia; AILS-II dio la BKS inicial en la mayoría. HGS-CVRP, SISRs,
LKH-3 y OR-Tools no estaban ajustados para esa escala (resultados «indicativos» según los autores).
**[verificar]** estas cifras contra la versión publicada del artículo antes de citarlas.

Lectura: con 10 minutos en X, todos los buenos métodos están por debajo del 0,25 %. Nuestro método estaba en
0,43–0,46 % con 2 s/100 clientes y 16 hilos (artículo 1, D2): con presupuestos cortos competimos; con
presupuestos de minutos, hoy no. El artículo 2 tiene que situarse con honestidad en esa curva (ver PLAN).

## 4. Detalles de ejecución de cada rival (lo que hace `cvrplab.rivales`)

Commits fijados en `scripts/rivales/compilar_rivales.sh` (16‑12‑2026):

| Repositorio | Commit |
|---|---|
| vidalt/HGS-CVRP | 1a927955cd2861a29d978f0d359d6e647db9319c |
| acco93/cobra | 58513f3d4ddda98815a3899b43111c2025fde14a |
| acco93/filo | 0fe9474c0030c7ce7a461ed316fef77702468c5e |
| acco93/filo2 | 17b8f844b4779832d673b59d6ba28aedee1cba52 |
| vinymax10/AILS-CVRP | e631331c76f001e652af9895e27f0fd8da8698c0 |

- **HGS-CVRP**: `hgs inst.vrp sol -t T -seed s -round 1`. El límite es **tiempo de CPU** (`clock()`), contado desde
  después de leer la instancia; con `-t`, al llegar a 20 000 iteraciones sin mejora **reinicia** la población en
  lugar de parar (usa todo el tiempo). Traza: `sol.PG.csv` (cada mejora, con su tiempo de CPU).
- **FILO**: compilado con `-DTIMEBASED_TERMINATION=ON`; `--time T` en **segundos enteros** (redondeo) de tiempo
  total. Escribe `<inst>.vrp_seed-<s>.vrp.sol`. Traza: líneas de progreso (cada ~2 s; marca de tiempo externa).
- **FILO2**: `-DENABLE_TIMELIMIT=ON`; `--optimization-seconds T` (enteros) = tiempo total; **no corta durante la
  preparación** (en instancias enormes puede pasarse). Traza: progreso cada ~1 s.
- **FILO/FILO2 «_it»**: también se compilan con parada por iteraciones (la de sus artículos) por si se quiere
  reproducir sus tablas; no se usan en las campañas.
- **AILS-II**: dos cambios mínimos y documentados, sin tocar el algoritmo:
  1. el original crea sus `Random` **sin semilla** (no reproducible): se sustituye `new Random()` por
     `new Random(Auxiliary.Semilla.siguiente())`, todos derivados de `-seed`;
  2. el original **no escribe la solución final**: el envoltorio `SearchMethod.CvrpLab` añade `-out` (formato
     CVRPLIB). Se ejecuta sin `-best` (con él, para al alcanzar ese valor: ventaja que los demás no tienen).
  La parada por tiempo compara segundos enteros (`(ms)/1000`): se pasa hasta ~1 s del límite; por eso se mide la
  **calidad en el límite** con la traza (líneas «solution quality», marca de tiempo externa). JVM:
  `-Xss64m -Xmx8g -XX:+UseSerialGC -XX:ActiveProcessorCount=1` (variable `CVRPLAB_JAVA_OPTS`): un hilo de GC, para
  no usar núcleos ajenos. Distancias redondeadas a `short` (máx. 32 767): basta para X, XL y XXL (Flanders ≈ 28 600).
- **PyVRP-ILS / PyVRP-HGS**: como en el artículo 1, pero con 1 proceso por ejecución en las campañas.
  **PyVRP-HGS no se incluye en R1 en adelante** (antiguo y redundante; decisión del 18‑12‑2026): el método y su
  puente siguen disponibles sin cambios para reproducir R0 y resultados anteriores.

Todas las soluciones se validan con nuestro evaluador (capacidad, visita única, coste recalculado con la matriz D).
Si el coste informado difiere en más de 0,5 se anota en `info.avisos` (no ha pasado en las pruebas).

## 5. Pendiente sobre el estado del arte

| Qué | Cuándo |
|---|---|
| Leer AILS-II y FILO2 completos: qué presupuestos y máquinas usan, cómo informan el tiempo | antes de fijar R2 |
| Comprobar en el informe del BKS Challenge qué métodos usaron los equipos y si hay código | enero |
| Buscar si existe código de KGLS/SISRs; si no, citarlos sólo con resultados publicados | enero |
| Búsqueda Scopus de metaheurísticas CVRP 2024–2026 a gran escala (que no se nos escape un rival nuevo) | antes de escribir la introducción |
