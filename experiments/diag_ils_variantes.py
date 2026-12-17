# -*- coding: utf-8 -*-
"""Diagnóstico (16-12-2026): el mismo ILS (1 cadena, RVND, semilla 1) desde el mismo arranque (RACER[g50] + VND
best_of_two) con tres VND internas: «completa» (12 operadores), «intra» (sólo intra-ruta) y «ninguna» (SISR puro).
A «intra» y «ninguna» se les aplica una VND final a la mejor solución (su tiempo cuenta).

    python experiments/diag_ils_variantes.py 30 X-n1001-k43,XL-n1701-k562,XL-n1981-k13
Salida: results/diagnostico_2026-12-16/ils_variantes_<T>.jsonl
"""
import json, os, sys, time
os.environ["NUMBA_NUM_THREADS"] = "1"
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import cvrplab as C  # noqa: E402
from cvrplab.ils import ils  # noqa: E402
from cvrplab.vnd import vnd_fast  # noqa: E402

C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
T = float(sys.argv[1]); INST = sys.argv[2].split(",")
VAR = {"completa": None, "intra": [2, 0, 8, 1, 10], "ninguna": [-1] * 12}
I0 = C.get_instance("X-n101-k25")                       # compilar fuera de la medida
s0 = C.construir("RACER", I0, 0)["min_coste"][1]
for v in VAR.values():
    ils([s0], I0["D"], I0["demand"], I0["capacity"], 0.5, cadenas=1, rvnd=True, orden_vnd=v)
salida = os.path.join(RAIZ, "results", "diagnostico_2026-12-16", f"ils_variantes_{int(T)}.jsonl")
with open(salida, "w", encoding="utf-8") as fh:
    for nm in INST:
        I = C.get_instance(nm); n = len(I["demand"]) - 1
        t0 = time.perf_counter()
        t_c = time.perf_counter()
        s = C.construir("RACER" if n <= 1000 else "RACERg50", I, 0)["min_coste"][1]
        t_c = time.perf_counter() - t_c
        s, c, _ = vnd_fast(s, I["D"], I["demand"], I["capacity"], mode="best_of_two", granular_k="auto")
        fila = dict(inst=nm, n=n, rutas=len(s), gap_arranque=100 * (c / I["bks"] - 1), t_constructor=t_c,
                    t_vnd_inicial=time.perf_counter() - t0 - t_c)
        fh.write(json.dumps(fila) + "\n"); print(json.dumps(fila), flush=True)
        for nv, v in VAR.items():
            t0 = time.perf_counter()
            sol, cst, inf = ils([s], I["D"], I["demand"], I["capacity"], T, cadenas=1, semilla=1, rvnd=True, orden_vnd=v)
            t_ils = time.perf_counter() - t0
            if v is not None:
                sol, cst, _ = vnd_fast(sol, I["D"], I["demand"], I["capacity"], mode="best_of_two", granular_k="auto")
            fila = dict(inst=nm, variante=nv, gap=100 * (cst / I["bks"] - 1), rutas=len(sol), it=inf["iteraciones"],
                        it_s=inf["iteraciones"] / t_ils, t=time.perf_counter() - t0)
            fh.write(json.dumps(fila) + "\n"); print(json.dumps(fila), flush=True)
