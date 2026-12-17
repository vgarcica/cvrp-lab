# -*- coding: utf-8 -*-
"""Diagnóstico (16-12-2026): tiempo de RACER (exhaustivo y g50, 1 hilo) y en qué fase se va: tiempo hasta n/2, n/4
y n/10 rutas, y evaluaciones por iteración en cuartos de la trayectoria.
    python experiments/diag_racer_fases.py X-n1001-k43,XL-n1981-k13,XL-n1701-k562
"""
import os, sys, time
os.environ["NUMBA_NUM_THREADS"] = "1"
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import numpy as np, cvrplab as C  # noqa: E402
from cvrplab.lazy import reduce_routes_lazy  # noqa: E402
C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
I0 = C.get_instance("X-n101-k25"); reduce_routes_lazy(I0["D"], I0["demand"], I0["capacity"]); reduce_routes_lazy(I0["D"], I0["demand"], I0["capacity"], granular_k=50)
for nm in sys.argv[1].split(","):
    I = C.get_instance(nm); n = len(I["demand"]) - 1
    for gk in (None, 50):
        t0 = time.perf_counter(); s, c, inf = reduce_routes_lazy(I["D"], I["demand"], I["capacity"], granular_k=gk); T = time.perf_counter() - t0
        R = len(s); ev = np.asarray(inf["evals_per_iter"]); it = len(ev)
        # tiempo hasta distintos nº de rutas
        out = []
        for frac in (0.5, 0.25, 0.1):
            stop = max(R + 1, int(n * frac))
            t0 = time.perf_counter(); reduce_routes_lazy(I["D"], I["demand"], I["capacity"], granular_k=gk, stop_at_routes=stop); out.append((stop, round(time.perf_counter() - t0, 2)))
        # evaluaciones por tramo de iteraciones
        q = np.array_split(ev, 4)
        print(nm, 'g' + str(gk), f"T={T:.2f}s rutas={R} iter={it} evals={ev.sum()} evals/iter tramos={[int(x.mean()) for x in q]} t_hasta={out}", flush=True)
