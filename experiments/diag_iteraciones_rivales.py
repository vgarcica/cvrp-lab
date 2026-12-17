# -*- coding: utf-8 -*-
"""Diagnóstico (16-12-2026): gap e iteraciones a T segundos, 1 hilo, del método propio (RACER[g50]+EP-ILS-RVNDi)
frente a AILS-II, FILO2 y HGS-CVRP (semilla 1). Iteraciones: ILS propio; AILS-II («iteraciones» del envoltorio);
FILO2 (columna de iteraciones de su progreso); HGS-CVRP (líneas «It»; sólo si las imprime).

    python experiments/diag_iteraciones_rivales.py 30 [X-n502-k39,X-n1001-k43,...]
Salida: results/diagnostico_2026-12-16/rivales_<T>.jsonl
"""
import json, os, re, sys
os.environ["NUMBA_NUM_THREADS"] = "1"
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import cvrplab as C  # noqa: E402
from cvrplab import rivales  # noqa: E402
from cvrplab.banco import calentar_metodos  # noqa: E402

C.configurar(hilos=1, data_dir=os.path.join(RAIZ, "instances"))
T = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
INST = sys.argv[2].split(",") if len(sys.argv) > 2 else [
    "X-n502-k39", "X-n1001-k43", "XL-n1094-k157", "XL-n1701-k562", "XL-n1981-k13"]
salida = os.path.join(RAIZ, "results", "diagnostico_2026-12-16", f"rivales_{int(T)}.jsonl")
calentar_metodos(["RACER+EP-ILS-RVNDi", "RACERg50+EP-ILS-RVNDi"])
with open(salida, "w", encoding="utf-8") as fh:
    for nm in INST:
        I = C.get_instance(nm)
        n = len(I["demand"]) - 1
        m = "RACER+EP-ILS-RVNDi" if n <= 1000 else "RACERg50+EP-ILS-RVNDi"
        r = C.resolver(m, I, 0, tiempo=T)
        inf, c = r["info"], r["min_coste"][0]
        ils, tp = inf.get("ils") or {}, inf.get("tiempos") or {}
        fila = dict(inst=nm, n=n, metodo="propio", rutas=len(r["min_coste"][1]), gap=100 * (c / I["bks"] - 1),
                    it=ils.get("iteraciones"), t_ils=ils.get("tiempo"), t_ep=tp.get("ep"), t_cons=r["tiempo_constructor"],
                    gap_cons=100 * (inf["coste_constructor"] / I["bks"] - 1), tiempo=r["tiempo"])
        fh.write(json.dumps(fila) + "\n"); print(json.dumps(fila), flush=True)
        for riv in ("AILS-II", "FILO2", "HGS-CVRP"):
            e = rivales.ejecutar(riv, I["ruta"], T, 1)
            s, cc, _ = rivales._validar(e["rutas"], I, riv)
            txt = "\n".join(e["salida"])
            if riv == "AILS-II":
                mm = re.search(r"iteraciones=(\d+)", txt); it = int(mm.group(1)) if mm else None
            elif riv == "FILO2":
                f = re.findall(r"^\s*[\d.]+\s+(\d+)\s+\d+(?:\.\d+)?\s+\d+\s", txt, re.M); it = int(f[-1]) if f else None
            else:
                f = re.findall(r"^It\s+(\d+)", txt, re.M); it = int(f[-1]) if f else None
            fila = dict(inst=nm, n=n, metodo=riv, rutas=len(s), gap=100 * (cc / I["bks"] - 1), it=it, tiempo=e["segundos"])
            fh.write(json.dumps(fila) + "\n"); print(json.dumps(fila), flush=True)
