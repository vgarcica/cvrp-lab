# R1_X_piloto — comparativa nodo MAD (5) vs nodo NYC (4)

Comparación de los trabajos de la campaña `R1_X_piloto` ejecutados en las dos máquinas del contenedor
`lab_HPC`. Datos generados a partir de los JSON de trabajos:

- **NYC (nodo 4)**: `results/R1_X_piloto__20261218T090550Z__xeon-e5-2695-v4-36c-12cpu-31.25g/` — **600/600** trabajos.
- **MAD (nodo 5)**: `results/R1_X_piloto_nodo5_parcial/` — **460/700** trabajos (parcial).

## 1. Qué se compara

Configuración común de la campaña: 20 instancias `X-n*`, 5 semillas (0–4), 1 hilo por trabajo y límite de
tiempo proporcional a la instancia (`60 s` por cada 100 nodos → 60 s en `X-n101-k25` hasta 549 s en `X-n916-k207`,
idéntico en ambas máquinas). Se compara el **gap medio respecto al BKS** del coste alcanzado al agotar el límite.

La config de NYC tiene **6 métodos** (sin `PyVRP-HGS`); la de MAD tiene **7** (`PyVRP-HGS` extra).
Por eso la comparación se restringe a la intersección: **395 trabajos** (6 métodos × 20 instancias × 5 semillas,
65,8 % de la matriz común de 600). MAD completó además 65 trabajos de `PyVRP-HGS`, que no tienen pareja en NYC.

| | MAD (nodo 5) | NYC (nodo 4) |
|---|---|---|
| CPU | AMD Ryzen 9 9955HX (Zen 5), 32 hilos lógicos / 16 físicos | Intel Xeon E5‑2695 v4 @ 2,10 GHz (Broadwell‑EP), 36 físicos, sin SMT |
| Cuota / RAM | 8 CPU · 16 000 MiB | 12 CPU · 32 000 MiB |
| Paralelo / CPU por trabajo | 8 · CPUs `0-7` · 1 hilo | 12 · CPUs auto `1,3,5,9-10,12,14,16-17,19,22` · 1 hilo |
| Trabajos en R1 | 460 / 700 (parcial) | 600 / 600 (completa) |
| Pared / CPU | sesión principal 00:45→04:07 UTC (~409 trabajos) + 51 previos | 3,30 h de pared · 39,46 h CPU · paralelismo medio 11,95 |
| Benchmark ILS fuerte X-n1001 (1 hilo) | 181,1 it/s | 60,6 it/s (**MAD ≈ 3,0×**) |

**Mecanismo**: cada trabajo tiene un presupuesto de tiempo fijo; la máquina más rápida por núcleo ejecuta
muchas más iteraciones dentro del límite y obtiene mejores soluciones. El benchmark de `cvrp-lab` (ILS fuerte
a 1 hilo) da ~3,0× más throughput en Madrid que en NYC, coherente con la dirección del resultado de R1.

## 2. Resultado global (395 trabajos comunes)

| Métrica | NYC | MAD |
|---|---:|---:|
| Gap medio (%) | 0,2716 | **0,2166** |
| Gap mediano (%) | 0,2127 | **0,1659** |
| Óptimo BKS alcanzado (gap 0) | 60 / 395 (15,2 %) | **76 / 395 (19,2 %)** |

- **MAD reduce el gap medio un 20,2 % relativo** respecto a NYC (0,2166 vs 0,2716).
- Por pares idénticos (misma instancia, método y semilla): **MAD mejor en 237 (60,0 %)**, empate en 78 (19,7 %),
  NYC mejor en 80 (20,3 %). Sin contar empates, **MAD gana el 74,8 %** de las comparaciones decididas.

## 3. Por método

| Método | n | Gap NYC (%) | Gap MAD (%) | Mejora relativa | NYC | Empate | MAD | BKS NYC | BKS MAD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AILS-II | 66 | 0,0757 | 0,0757 | 0,0 % | 24 | 13 | 29 | 13 | 16 |
| FILO | 66 | 0,3301 | 0,2751 | 16,7 % | 21 | 9 | 36 | 8 | 12 |
| FILO2 | 66 | 0,2950 | 0,2562 | 13,1 % | 21 | 11 | 34 | 9 | 11 |
| HGS-CVRP | 66 | 0,2331 | 0,1404 | **39,8 %** | 0 | 20 | 46 | 17 | 20 |
| PyVRP-ILS | 65 | 0,2947 | 0,2314 | 21,5 % | 0 | 19 | 46 | 6 | 9 |
| RACER+EP-ILS-RVNDi | 66 | 0,4013 | 0,3214 | 19,9 % | 14 | 6 | 46 | 7 | 8 |

Lectura: los métodos que más aprovechan el tiempo extra (`HGS-CVRP`, `RACER`, `PyVRP-ILS`) son los que más
mejoran en MAD. `AILS-II` ya está casi en el óptimo en ambas máquinas (gap mediano ~0,05 %) y apenas cambia.

## 4. Por instancia

| Instancia | n | Límite (s) | Gap NYC (%) | Gap MAD (%) | ΔGap (pp) | NYC | Empate | MAD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| X-n101-k25 | 18 | 60 | 0,0163 | 0,0000 | +0,016 | 0 | 16 | 2 |
| X-n125-k30 | 18 | 74 | 0,2654 | 0,1578 | +0,108 | 2 | 6 | 10 |
| X-n148-k46 | 18 | 88 | 0,1685 | 0,0836 | +0,085 | 3 | 8 | 7 |
| X-n172-k51 | 18 | 103 | 0,0253 | 0,0145 | +0,011 | 1 | 15 | 2 |
| X-n195-k51 | 18 | 116 | 0,1971 | 0,1244 | +0,073 | 3 | 5 | 10 |
| X-n219-k73 | 18 | 131 | 0,0126 | 0,0070 | +0,006 | 1 | 10 | 7 |
| X-n242-k48 | 18 | 145 | 0,2115 | 0,1972 | +0,014 | 7 | 3 | 8 |
| X-n266-k58 | 18 | 159 | 0,3645 | 0,3638 | +0,001 | 4 | 2 | 12 |
| X-n289-k60 | 18 | 173 | 0,5027 | 0,4137 | +0,089 | 6 | 0 | 12 |
| X-n313-k71 | 18 | 187 | 0,3612 | 0,2914 | +0,070 | 5 | 0 | 13 |
| X-n336-k84 | 18 | 201 | 0,4270 | 0,3180 | +0,109 | 5 | 0 | 13 |
| X-n376-k94 | 18 | 225 | 0,0143 | 0,0136 | +0,001 | 4 | 6 | 8 |
| X-n420-k130 | 18 | 251 | 0,1412 | 0,1436 | −0,002 | 9 | 0 | 9 |
| X-n469-k138 | 18 | 281 | 0,6285 | 0,4993 | +0,129 | 3 | 0 | 15 |
| X-n524-k153 | 23 | 314 | 0,3307 | 0,2293 | +0,101 | 5 | 1 | 17 |
| X-n586-k159 | 24 | 351 | 0,3855 | 0,3104 | +0,075 | 6 | 0 | 18 |
| X-n655-k131 | 24 | 392 | 0,0507 | 0,0413 | +0,009 | 3 | 4 | 17 |
| X-n733-k159 | 24 | 439 | 0,2445 | 0,2027 | +0,042 | 5 | 2 | 17 |
| X-n819-k171 | 24 | 491 | 0,5296 | 0,4648 | +0,065 | 4 | 0 | 20 |
| X-n916-k207 | 24 | 549 | 0,4408 | 0,3556 | +0,085 | 4 | 0 | 20 |

MAD mejora o empata en las 20 instancias; solo `X-n420-k130` queda ligeramente a favor de NYC (−0,002 pp,
9–9 en victorias) y es ruido de una configuración muy plana. La cobertura de MAD es 18/30 trabajos en las
instancias pequeñas y 23–24/30 en las grandes (el parcial se detuvo a mitad de la matriz; los métodos con más
semillas completas son los 13 primeros `X-n*`).

## 5. Consecuencias

- Las dos máquinas **no producen resultados intercambiables**: MAD (Ryzen 9 9955HX, 8 CPU) rinde ~3× por núcleo
  en el ILS y por eso obtiene gaps ~20 % menores con el mismo presupuesto de tiempo. No procede fusionar ni
  comparar gaps de R1 entre nodos sin declarar la máquina.
- Como R1 es una campaña de **tiempo fijo**, la diferencia mide sobre todo la velocidad de la máquina, no la
  calidad intrínseca de los métodos. Para comparar algoritmos hay que hacerlo dentro de la misma máquina.
- El parcial de MAD sigue siendo **reanudable solo en MAD** (huella de hardware distinta); NYC no puede
  completarlo. Si se necesita la matriz completa en NYC, hay que lanzarla allí (la ejecución canónica de NYC ya
  está completa: 600/600).
- El `PyVRP-HGS` de MAD (65 trabajos) no tiene pareja en NYC; queda fuera de esta comparativa.

## 6. Reproducir

```bash
python3 - <<'PY'
# intersección de trabajos por id y resumen de gaps
import json, glob, statistics, collections
D = {
 'nyc':'results/R1_X_piloto__20261218T090550Z__xeon-e5-2695-v4-36c-12cpu-31.25g/trabajos',
 'mad':'results/R1_X_piloto_nodo5_parcial/trabajos'}
def load(d):
    return {j['id']:j for f in glob.glob(d+'/*.json') for j in [json.load(open(f))] if 'id' in j and 'coste' in j}
N,M=load(D['nyc']),load(D['mad']); C=sorted(set(N)&set(M))
g=lambda j:(j['coste']-j['bks'])/j['bks']*100
print(len(C), statistics.mean(g(N[k]) for k in C), statistics.mean(g(M[k]) for k in C))
PY
```

<sub>Generado el 2026‑12‑18 a partir de los JSON de `trabajos/`; cifras calculadas con Python (media, mediana
y recuentos por pares), sin redondeo previo. Documento relacionado: [`CVRP_benchmarks.md`](CVRP_benchmarks.md)
(máquinas y throughput) y [`PROTOCOLO_LABORATORIO_HPC.md`](PROTOCOLO_LABORATORIO_HPC.md) (límites reales).</sub>
