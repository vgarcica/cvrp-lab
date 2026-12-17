# -*- coding: utf-8 -*-
"""Diagnóstico de plazos (T1): método propio con 1 hilo y límite T; tiempo real, exceso y reparto por fases.
    python experiments/diag_plazos.py 10 X-n106-k14,X-n502-k39,...  [config_json]
config_json (opcional): dict con 'mejora' para resolver (p. ej. '{"ils_kw": {"orden_vnd": [-1]}}').
Salida: una línea JSON por instancia (stdout)."""
import json, os, sys, time
os.environ["NUMBA_NUM_THREADS"] = "1"
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import cvrplab as C  # noqa: E402
from cvrplab.banco import calentar_metodos  # noqa: E402
from cvrplab.resolver import MEJORA_DEFECTO  # noqa: E402

C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
T = float(sys.argv[1]); INST = sys.argv[2].split(",")
extra = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
sem = int(extra.pop("semilla", 0))
mejora = dict(MEJORA_DEFECTO, **extra.get("mejora", {}))
calentar_metodos(["RACER+EP-ILS-RVNDi", "RACERg50+EP-ILS-RVNDi"], None, mejora)
for nm in INST:
    I = C.get_instance(nm); n = len(I["demand"]) - 1
    m = "RACER+EP-ILS-RVNDi" if n <= 1000 else "RACERg50+EP-ILS-RVNDi"
    t0 = time.perf_counter()
    r = C.resolver(m, I, sem, tiempo=T, mejora=mejora)
    el = time.perf_counter() - t0
    inf = r["info"]; ils = inf.get("ils") or {}; tp = {k: round(v, 2) for k, v in (inf.get("tiempos") or {}).items()}
    c = r["min_coste"][0]
    print(json.dumps(dict(inst=nm, n=n, T=T, tiempo=round(r["tiempo"], 2), pared=round(el, 2),
                          exceso=round(100 * (r["tiempo"] / T - 1), 1), gap=round(100 * (c / I["bks"] - 1), 3),
                          rutas=len(r["min_coste"][1]), it_ils=ils.get("iteraciones"), t_cons=round(r["tiempo_constructor"], 2),
                          tiempos=tp)), flush=True)
