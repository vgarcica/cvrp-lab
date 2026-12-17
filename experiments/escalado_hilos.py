# -*- coding: utf-8 -*-
"""Escalado de un proceso multihilo del método propio: hilos numba = cadenas del ILS y semillas de la EP en
paralelo. Se mide un solo proceso a la vez (sin otras cargas), afinado a un núcleo físico por hilo (por defecto
CPUs 0-7), de modo que hilos=8 ocupa las 8 CPU de la cuota del contenedor sin compartir núcleo físico.

    python experiments/escalado_hilos.py <T> <instancias> [hilos=1,2,4,8] [semilla=0] [cpus=0-7]

Por cada (instancia, hilos): gap, rutas, iteraciones del ILS, it/s = iteraciones / tiempo del ILS, cadenas,
pared, CPU de proceso (s) y cores efectivos = CPU/pared (tope 8 por la cuota). El speedup se calcula frente a
hilos = min(HILOS). Salida: results/diagnostico_<fecha>/escalado_hilos_<T>.jsonl + tabla resumen por pantalla."""
import json
import os
import sys
import time

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
T = float(sys.argv[1])
INST = sys.argv[2].split(",")
HILOS = [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "1,2,4,8").split(",")]
SEMILLA = int(sys.argv[4]) if len(sys.argv) > 4 else 0
CPUS_TXT = sys.argv[5] if len(sys.argv) > 5 else "0-7"

# NUMBA_NUM_THREADS antes de importar numba: tope de hilos del proceso (cambio por set_num_threads en cada fila)
os.environ["NUMBA_NUM_THREADS"] = str(max(HILOS))
sys.path.insert(0, os.path.join(RAIZ, "src"))


def _cpus(txt):
    out = set()
    for p in txt.split(","):
        if "-" in p:
            a, b = p.split("-")
            out.update(range(int(a), int(b) + 1))
        elif p.strip():
            out.add(int(p))
    return out


try:
    os.sched_setaffinity(0, _cpus(CPUS_TXT))
except Exception as e:                                   # plataforma sin sched_setaffinity
    print(f"aviso: sin afinidad ({e})", file=sys.stderr)

import cvrplab as C  # noqa: E402
from cvrplab.banco import calentar_metodos  # noqa: E402
from cvrplab.resolver import MEJORA_DEFECTO  # noqa: E402

METODO = "RACER+EP-ILS-RVNDi"
MEJORA = dict(MEJORA_DEFECTO)
C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
calentar_metodos([METODO], None, MEJORA)                 # compila la caché de numba fuera de la medida
for nm in INST:                                          # compila la ruta granular de cada instancia
    I = C.get_instance(nm)
    C.configurar(hilos=1)
    C.resolver(METODO, I, SEMILLA, tiempo=2.0, mejora=MEJORA)

salida = os.path.join(RAIZ, "results", f"diagnostico_{time.strftime('%Y-%m-%d')}",
                      f"escalado_hilos_{int(T)}.jsonl")
os.makedirs(os.path.dirname(salida), exist_ok=True)
filas = []
with open(salida, "w", encoding="utf-8") as fh:
    for nm in INST:
        I = C.get_instance(nm)
        bks = float(I["bks"])
        n = len(I["demand"]) - 1
        for k in HILOS:
            C.configurar(hilos=k)
            c0, w0 = time.process_time(), time.perf_counter()
            r = C.resolver(METODO, I, SEMILLA, tiempo=T, mejora=MEJORA)
            pared, cpu = time.perf_counter() - w0, time.process_time() - c0
            inf = r["info"]
            ils = inf.get("ils") or {}
            tp = inf.get("tiempos") or {}
            c = r["min_coste"][0]
            it = ils.get("iteraciones") or 0
            t_ils = ils.get("tiempo") or 0.0
            fila = dict(inst=nm, n=n, hilos=k, semilla=SEMILLA, gap=round(100 * (c / bks - 1), 3),
                        rutas=len(r["min_coste"][1]), it_ils=int(it), t_ils=round(t_ils, 2),
                        it_s=round(it / t_ils, 1) if t_ils else None, cadenas=ils.get("cadenas"),
                        epocas=ils.get("epocas"), t_ep=round(tp.get("ep", 0.0) or 0.0, 2),
                        t_const=round(r.get("tiempo_constructor") or 0.0, 2), pared=round(pared, 2),
                        cpu_s=round(cpu, 2), cpu_eff=round(cpu / pared, 2), cpus=sorted(_cpus(CPUS_TXT)))
            filas.append(fila)
            fh.write(json.dumps(fila) + "\n")
            print(json.dumps(fila), flush=True)

print("\n== Escalado de un proceso multihilo (base = hilos " + str(min(HILOS)) + ") ==")
print(f"{'instancia':<13}{'hilos':>6}{'it/s':>10}{'speedup':>9}{'cores':>7}{'cadenas':>8}"
      f"{'t_ils':>7}{'it_ils':>9}{'gap%':>8}")
for nm in INST:
    base = next((f["it_s"] for f in filas if f["inst"] == nm and f["hilos"] == min(HILOS)), None)
    for f in filas:
        if f["inst"] != nm:
            continue
        sp = f"{f['it_s'] / base:>8.2f}" if (base and f["it_s"]) else "     n/a"
        print(f"{f['inst']:<13}{f['hilos']:>6}{str(f['it_s']):>10}{sp}{f['cpu_eff']:>7.2f}"
              f"{str(f['cadenas']):>8}{f['t_ils']:>7.1f}{f['it_ils']:>9}{f['gap']:>8.3f}")
