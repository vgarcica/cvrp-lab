# -*- coding: utf-8 -*-
"""Diagnóstico (16-12-2026): calidad de AILS-II y FILO2 en los primeros segundos (traza), para comparar con lo que
da RACER solo. 1 hilo, semilla 1.
    python experiments/diag_anytime_rivales.py 10 XL-n1981-k13,X-n1001-k43
Salida: results/diagnostico_2026-12-16/anytime_<T>.jsonl
"""
import json, os, sys
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import cvrplab as C  # noqa: E402
from cvrplab import rivales  # noqa: E402

C.configurar(data_dir=os.path.join(RAIZ, "instances"))
T = float(sys.argv[1]); INST = sys.argv[2].split(",")
with open(os.path.join(RAIZ, "results", "diagnostico_2026-12-16", f"anytime_{int(T)}.jsonl"), "w") as fh:
    for nm in INST:
        I = C.get_instance(nm); b = I["bks"]
        for riv in ("AILS-II", "FILO2"):
            tr = rivales.ejecutar(riv, I["ruta"], T, 1)["traza"]
            puntos = {}
            for t in (1, 2, 3, 5, 8, 10, 20, 30):
                if t <= T:
                    v = [c for tt, c in tr if tt <= t]
                    puntos[t] = round(100 * (min(v) / b - 1), 2) if v else None
            fila = dict(inst=nm, metodo=riv, primer_punto=(round(tr[0][0], 2), round(100 * (tr[0][1] / b - 1), 2)) if tr else None,
                        gap_a_t=puntos)
            fh.write(json.dumps(fila) + "\n"); print(json.dumps(fila), flush=True)
