# -*- coding: utf-8 -*-
"""Comparación rápida de opciones del ILS desde el mismo arranque (RACERg50 + VND con orden fijo), 1 hilo.
    python experiments/diag_ils_opciones.py T INST1,INST2 SEMILLAS '{"nombre": {kwargs de ils()}, ...}' [salida.jsonl]
Una línea JSON por (instancia, opción, semilla): gap, rutas, iteraciones, it/s."""
import json, os, sys, time
os.environ["NUMBA_NUM_THREADS"] = "1"
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import cvrplab as C  # noqa: E402
from cvrplab.ils import ils, _ORDEN  # noqa: E402
from cvrplab.vnd import vnd_fast  # noqa: E402

C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
T = float(sys.argv[1]); INST = sys.argv[2].split(","); SEM = int(sys.argv[3]); OPC = json.loads(sys.argv[4])
salida = open(sys.argv[5], "a", encoding="utf-8") if len(sys.argv) > 5 else None
I0 = C.get_instance("X-n101-k25"); s0 = C.construir("RACER", I0, 0)["min_coste"][1]
for kw in OPC.values():                                   # compilar cada variante fuera de la medida
    for t in (0.05, 3.0, 20.0):
        if ils([s0], I0["D"], I0["demand"], I0["capacity"], t, cadenas=1, **kw)[2]["iteraciones"] > 0:
            break
for nm in INST:
    I = C.get_instance(nm); D, d, Q = I["D"], I["demand"], I["capacity"]; n = len(d) - 1
    s = C.construir("RACERg50", I, 0)["min_coste"][1]
    s, c, _ = vnd_fast(s, D, d, Q, order=tuple(int(o) for o in _ORDEN), mode="original", granular_k=20 if n >= 400 else None)
    for nombre, kw in OPC.items():
        for sem in range(1, SEM + 1):
            t0 = time.perf_counter()
            sol, cst, inf = ils([s], D, d, Q, T, cadenas=1, semilla=sem, rvnd=True, **kw)
            el = time.perf_counter() - t0
            fila = dict(inst=nm, n=n, opcion=nombre, semilla=sem, T=T, gap=round(100 * (cst / I["bks"] - 1), 4),
                        rutas=len(sol), it=inf["iteraciones"], it_s=round(inf["iteraciones"] / el, 1), t=round(el, 2))
            print(json.dumps(fila), flush=True)
            if salida:
                salida.write(json.dumps(fila) + "\n"); salida.flush()
