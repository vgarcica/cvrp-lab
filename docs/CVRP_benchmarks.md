# Comparativa de máquinas — cvrp-lab

Mediciones con `experiments/bench_maquina.py` (3 repeticiones, mediana) en tres máquinas:

- **laptop** (17‑12‑2026, `bench_laptop.json`).
- **Madrid · cloud** (17‑12‑2026, nodo 5 del contenedor `lab_HPC`, `bench_cloud.json`).
- **Helsinki** (18‑12‑2026, nodo 6 del contenedor `lab_HPC`, `bench_helsinki.json`).
- **NYC** (18‑12‑2026, nodo 4 del contenedor `lab_HPC`, `bench_nyc.json`).

Datos completos en `results/bench_maquinas_2026-12-17/`,
`results/bench_maquinas_2026-12-18/bench_helsinki.json` y
`results/bench_maquinas_2026-12-18/bench_nyc.json`. Protocolo y límites reales de cada máquina en
[`PROTOCOLO_LABORATORIO_HPC.md`](PROTOCOLO_LABORATORIO_HPC.md). La medición de Helsinki se hizo con el semáforo
previo `ESTABLE 5/5` (4 trabajadores, CPUs `[0, 3, 4, 5]`; informe `bench/results/preflight_cpu_20261218T065831Z.json`).

## 1. Máquinas

| | **laptop** | **Madrid · cloud** (nodo 5) | **Helsinki** (nodo 6) | **NYC** (nodo 4) |
|---|---|---|---|---|
| CPU | AMD Ryzen 7 260 w/ Radeon 780M (Zen 5) | AMD Ryzen 9 9955HX (Zen 5) | AMD Ryzen 5 3600 (Zen 2) | **Intel Xeon E5‑2695 v4 @ 2,10 GHz (Broadwell‑EP)** |
| Núcleos físicos / lógicos | 8 / 16 | 16 / 32 | 6 / 12 (SMT2: `0↔6, …, 5↔11`) | **36 / 36 (HT desactivado, sin SMT)** |
| Cuota de CPU | sin cuota | **8 CPU** (`cpu.max = 800000 100000`) | **12 CPU** (`cpu.max = 1200000 100000`) | **12 CPU** (`cpu.max = 1200000 100000`) |
| RAM | 31,3 GB | 8 GiB en la medida del 17‑12; después **16 000 MiB** = 15,625 GiB hasta la migración (host 89,8 GB) | **32 000 MiB** = 31,25 GiB de cuota (host 62,7 GB) | **32 000 MiB** = 31,25 GiB de cuota (host 121,5 GiB) |
| CPUs permitidas | 16 lógicas | 0–31 | 0–11 (`cpuset`) | 0–35 (`cpuset`; NUMA pares/impares) |
| Sistema | Windows 11 | Linux 7.0.0‑48 x86_64 glibc 2.39 | Linux 7.0.0‑48 x86_64 glibc 2.41 | Linux 7.0.0‑48 x86_64 glibc 2.41 |
| Python / numpy / numba | 3.12.13 / 2.4.6 / 0.65.1 | 3.12.3 / 2.5.5 / 0.68.1 | 3.13.5 / 2.5.5 / 0.68.1 | 3.13.5 / 2.5.5 / 0.68.1 |
| Capa de hilos | tbb | omp | omp | omp |
| Hilos medidos | 1, 8, 16 | 1, 8 | **1, 4, 6, 12** | **1, 6, 8, 12** |
| Commit de cvrp-lab | `5f98928` | `815934b` | `29e3ff4` (`entorno.git_commit` = null: git no está instalado en el contenedor) | `29e3ff4` (`entorno.git_commit` = null) |
| Hostname | — | no guardado (nodo 5) | `b7e25508b2be` | `de8012239fa6` |
| Fecha de medida | 17‑12‑2026T13:45:15 | 17‑12‑2026T14:49:01 | 18‑12‑2026T07:02:16 | 18‑12‑2026T07:59–08:04 |

`bench_helsinki.json` guarda ya en `hardware` el hostname y los límites cgroup (`cuota_cpu_cores`,
`cuota_cpu_raw`, `memoria_max_gib`, `memoria_max_bytes`, `cpuset`); los JSON antiguos no los incluían. El
`ram_gb` de `hardware` es la RAM del host (`psutil`), no la cuota del contenedor.

## 2. Constructor RACER / RACERg50 — tiempo mediano (s)

| Caso | Madrid 1h | Madrid 8h | Helsinki 1h | Helsinki 4h | Helsinki 6h | Helsinki 12h | Laptop 1h | Laptop 8h | Laptop 16h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RACER · X-n1001-k43 | 0,232 | 0,087 | 0,526 | 0,258 | 0,229 | 0,245 | 0,773 | 0,356 | 0,355 |
| RACERg50 · Leuven1 | 1,110 | 0,303 | 2,405 | 1,010 | 0,778 | 0,839 | 3,926 | 1,432 | 1,384 |

Escalado en Helsinki (1h → 4h / 6h / 12h):

| Caso | 4h | 6h | 12h |
|---|---:|---:|---:|
| RACER · X-n1001-k43 | 2,04× | **2,30×** | 2,15× |
| RACERg50 · Leuven1 | 2,38× | **3,09×** | 2,87× |

- **Por núcleo**, el Ryzen 9 9955HX de Madrid sigue siendo ~2,2–2,3× más rápido que el Ryzen 5 3600 de Helsinki
  (0,232 vs 0,526 s en RACER; 1,110 vs 2,405 s en Leuven1). Frente al portátil, Helsinki es 1,47–1,63× más
  rápido con 1 hilo.
- El constructor (paralelismo `prange` de Numba) satura en **6 hilos** (un núcleo físico por hilo) y con 12 hilos
  **empeora ligeramente** (2,15× y 2,87×): los hilos hermanos SMT comparten recursos y el coste de sincronización
  no compensa. Con 12 hilos, Helsinki aún es 1,45–1,65× más rápido que el portátil con 16 hilos, pero queda
  2,8× por detrás de Madrid con 8 hilos.

## 3. ILS a trabajo fijo N — tiempo mediano (s)

Mismas iteraciones totales N en todas las máquinas; cuando N no es divisible entre H, el resto se reparte entre
las primeras cadenas (p. ej. N=3200 con 6 hilos → 533–534 por cadena). El reparto y los `coste_check` quedan en
el JSON; la verificación determinista entre máquinas para el mismo número de hilos es correcta.

| Instancia (N) | Madrid 1h | Madrid 8h | Helsinki 1h | Helsinki 4h | Helsinki 6h | Helsinki 12h | Laptop 1h | Laptop 8h | Laptop 16h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| X-n502-k39 (N=3200) | 3,039 | 0,433 | 4,890 | 1,288 | 0,941 | 0,675 | 4,663 | 0,741 | 0,533 |
| X-n1001-k43 (N=640) | 3,535 | 0,548 | 6,326 | 1,804 | 1,346 | 0,905 | 8,916 | 1,401 | 1,082 |
| XL-n1094-k157 (N=960) | 3,206 | 0,727 | 6,173 | 2,766 | 1,912 | 1,270 | 7,914 | 1,888 | 1,357 |
| XL-n1701-k562 (N=160) | 2,358 | 0,486 | 4,504 | 1,761 | 1,230 | 1,026 | 5,607 | 1,239 | 1,088 |
| XL-n1981-k13 (N=64) | 4,481 | 1,111 | 7,537 | 3,179 | 2,314 | 1,965 | 9,232 | 2,028 | 1,346 |

Escalado en Helsinki (speedup de tiempo total, 1h → 4h / 6h / 12h):

| Instancia (N) | 4h | 6h | 12h | Helsinki 1h vs Madrid 1h |
|---|---:|---:|---:|---:|
| X-n502-k39 (N=3200) | 3,80× | 5,20× | **7,24×** | 1,61× más lento |
| X-n1001-k43 (N=640) | 3,51× | 4,70× | **6,99×** | 1,79× más lento |
| XL-n1094-k157 (N=960) | 2,23× | 3,23× | 4,86× | 1,93× más lento |
| XL-n1701-k562 (N=160) | 2,56× | 3,66× | 4,39× | 1,91× más lento |
| XL-n1981-k13 (N=64) | 2,37× | 3,26× | 3,84× | 1,68× más lento |

Throughput total (iteraciones/s):

| Instancia | Madrid 1h | Madrid 8h | Helsinki 1h | Helsinki 4h | Helsinki 6h | Helsinki 12h |
|---|---:|---:|---:|---:|---:|---:|
| X-n502-k39 | 1.052,9 | 7.382,7 | 654,4 | 2.484,9 | 3.402,0 | 4.738,1 |
| X-n1001-k43 | 181,1 | 1.168,7 | 101,2 | 354,9 | 475,4 | 707,0 |
| XL-n1094-k157 | 299,5 | 1.321,4 | 155,5 | 347,1 | 502,0 | 755,9 |
| XL-n1701-k562 | 67,9 | 329,5 | 35,5 | 90,9 | 130,0 | 156,0 |
| XL-n1981-k13 | 14,3 | 57,6 | 8,5 | 20,1 | 27,7 | 32,6 |

- El ILS (cadenas en paralelo) aprovecha mejor los 12 hilos lógicos que el constructor: hasta **7,24×** en
  X-n502 y **6,99×** en X-n1001; en XL baja a **3,84–4,86×** por presión de caché/memoria y por la fracción
  secuencial. La ganancia de SMT (12 hilos sobre 6 físicos) es real pero limitada.
- Con 12 hilos, Helsinki queda **1,56–2,11×** por detrás de Madrid con 8 hilos en tiempo (0,47–0,64× de su
  throughput). Frente al portátil con 16 hilos va desde 1,46× más lento en XL-n1981 hasta 1,20× más rápido en
  X-n1001 (en X-n502, 1,27× más lento; en XL-n1094/XL-n1701, 1,06–1,07× más rápido).
- El resultado por núcleo de Madrid (Zen 5, 2026) frente a Helsinki (Zen 2, 2019) explica la diferencia: en 1
  hilo Helsinki es 1,22–1,41× más rápido que el portátil en ILS (salvo X-n502, 0,95×) y 1,68–1,93× más lento que
  Madrid.

## 4. Throughput de campaña (160 iteraciones idénticas por hilo, X-n1001-k43)

| Máquina | Hilos | Tiempo mediano (s) | it/s totales | it/s por hilo |
|---|---:|---:|---:|---:|
| Madrid · cloud | 1 | 0,948 | 168,8 | 168,8 |
| Madrid · cloud | 8 | 1,070 | 1.195,9 | 149,5 |
| **Helsinki** | 1 | 1,665 | 96,1 | 96,1 |
| **Helsinki** | 4 | 1,826 | 350,4 | 87,6 |
| **Helsinki** | 6 | 2,038 | 471,1 | 78,5 |
| **Helsinki** | 12 | 2,615 | **734,3** | 61,2 |
| Laptop | 1 | 2,320 | 69,0 | 69,0 |
| Laptop | 8 | 2,702 | 473,7 | 59,2 |
| Laptop | 16 | 3,750 | 682,6 | 42,7 |

- Escalado de Helsinki: 1→4 = **3,65×** (eficiencia 91,2 %), 1→6 = **4,90×** (81,7 %), 1→12 = **7,64×**
  (63,7 %). Pasar de 6 a 12 hilos (SMT) da **1,56×** de throughput total (el tiempo solo sube 1,28×).
- Helsinki con 12 hilos supera ligeramente al portátil con 16 (734,3 vs 682,6 it/s, **1,08×**) y se queda en el
  **61 %** del throughput de Madrid con 8 hilos (734,3 vs 1.195,9 it/s). Con 1 hilo, Helsinki es 1,39× más
  rápido que el portátil y 0,57× de Madrid.

## 5. Lectura para las campañas

- **Comparación principal (1 hilo por ejecución)**: en Helsinki el máximo físico limpio es **6 trabajadores**
  (un núcleo físico por trabajo, nunca hermanos SMT). El techo de cuota es 12 CPU, pero el host tiene 6 núcleos
  y es compartido; el semáforo del 18‑12 pasó **ESTABLE 5/5 con 4 trabajadores** (CV mediano 0,74 %, paralelo
  3,97/4, throttling 0 %). Usar 4–6 según el semáforo y documentar las CPUs.
- **Escalado multihilo de un proceso**: el constructor rinde mejor con 6 hilos que con 12; el ILS gana con 12
  (hasta 7,2×) pero no es lineal. La comparación secundaria «N hilos frente a la mejor de N ejecuciones» debe
  declarar si N = 6 (físicos) o 12 (lógicos con SMT).
- **Cambio de máquina**: Madrid (Ryzen 9 9955HX, cuota 8 CPU) y Helsinki (Ryzen 5 3600, cuota 12 CPU) **no son
  intercambiables**; los resultados de una campaña no se mezclan entre nodos. Las diferencias de throughput
  (Madrid ~1,6–2,3× más rápido por núcleo según carga) obligan a documentar la máquina en cada tabla.

## 6. Reproducir

```bash
cd /var/www/html/cvrp-lab
/opt/lab-venv/bin/python experiments/bench_maquina.py --etiqueta helsinki --hilos 1 4 6 12 --reps 3 \
  --salida results/bench_maquinas_2026-12-18/bench_helsinki.json
python experiments/bench_maquina.py --comparar \
  results/bench_maquinas_2026-12-17/bench_laptop.json \
  results/bench_maquinas_2026-12-17/bench_cloud.json \
  results/bench_maquinas_2026-12-18/bench_helsinki.json
```

Antes de cualquier campaña en el contenedor: `python3 bench/estabilidad_cpu.py` (semáforo de CPU; ver protocolo
HPC). En este turno, el semáforo previo a la medida fue `preflight_cpu_20261218T065831Z.json`: **ESTABLE**, 4
trabajadores, CPUs `[0, 3, 4, 5]`, 5/5 rondas limpias, paralelo 3,97/4, CV 0,74 %, throttling 0 %.

## 7. NYC (nodo 4, 18‑12‑2026)

Máquina: Intel Xeon E5‑2695 v4 (36 núcleos / 36 hilos, sin SMT), cuota 12 CPU, 32 000 MiB, `cpuset 0-35`.
El benchmark se ejecutó con 1, 6, 8 y 12 hilos (3 repeticiones, mediana) pese a que el semáforo con 12
trabajadores a 0,8 s dio `NO_ESTABLE` (CV 15–24 %): la medida queda marcada como **host inestable**, con
frecuencia variable (`schedutil`). El semáforo con tareas de 3 s dio `ESTABLE` 4/5 en un momento tranquilo.

**Constructor RACER / RACERg50 — tiempo mediano (s)**

| Caso | 1 h | 6 h | 8 h | 12 h |
|---|---:|---:|---:|---:|
| RACER · X-n1001-k43 | 0,8786 | 0,5378 | 0,4816 | 0,3583 |
| RACERg50 · Leuven1 | 2,7981 | 1,4039 | 1,2230 | 1,1092 |

**ILS a trabajo fijo N — tiempo mediano (s) y speedup a 12 h**

| Instancia (N) | 1 h | 6 h | 8 h | 12 h | Speedup 12 h |
|---|---:|---:|---:|---:|---:|
| X-n502-k39 (3200) | 8,3831 | 1,9854 | 1,7029 | 1,1537 | 7,27× |
| X-n1001-k43 (640) | 10,5654 | 2,7377 | 1,9078 | 1,7168 | 6,15× |
| XL-n1094-k157 (960) | 9,5568 | 3,3053 | 2,6848 | 1,8499 | 5,17× |
| XL-n1701-k562 (160) | 7,1221 | 2,5353 | 1,9800 | 1,5448 | 4,61× |
| XL-n1981-k13 (64) | 12,2378 | 4,1769 | 3,2847 | 3,4957 | 3,50× |

En XL-n1981-k13, 12 h (3,496 s) es más lento que 8 h (3,285 s), coherente con la inestabilidad del host.

**Throughput de campaña (160 iteraciones idénticas por hilo, X-n1001-k43)**

| Hilos | it/s totales | it/s por hilo | Speedup | Eficiencia | R1 estimada (39,4 h CPU) |
|---:|---:|---:|---:|---:|---:|
| 1 | 60,4 | 60,4 | 1,00× | 100 % | 39,40 h |
| 6 | 248,3 | 41,4 | 4,11× | 68,5 % | 9,58 h |
| 8 | 334,9 | 41,9 | 5,54× | 69,3 % | 7,11 h |
| **12** | **491,3** | **40,9** | **8,13×** | **67,8 %** | **4,84 h** |

Lectura: por núcleo NYC es la máquina más lenta de las cuatro (60,4 it/s con 1 hilo frente a 96,1 de Helsinki,
168,8 de Madrid y 69,0 del portátil); con 12 hilos queda en 491,3 it/s, por debajo de Madrid con 8 (1 195,9),
Helsinki con 12 (734,3) y el portátil con 16 (682,6). El escalado 6→12 es bueno (1,98×) porque no hay SMT, pero
la eficiencia se queda en ~68 % por la variabilidad del host. La estimación de R1 con 12 trabajadores es
**≈4,84 h de pared** (39,4 h CPU / 8,13×).

Resultados de la campaña R1 comparados entre nodos (MAD parcial vs NYC completa):
[`R1_MAD_vs_NYC.md`](R1_MAD_vs_NYC.md).
