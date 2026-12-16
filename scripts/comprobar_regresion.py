# -*- coding: utf-8 -*-
"""Regresión frente a racer-cvrp v0.8.8 (artículo 1): los constructores deterministas deben dar EXACTAMENTE
el mismo coste, número de rutas y número de simulaciones de candidatos que en el artículo.

Referencia: tests/datos/referencia_racer_v088.csv (126 casos, extraídos de los CSV de racer-cvrp v0.8.8):
    X     22 X  · CW y RACER (D1), RAC-control y RACER con evaluaciones (D0b)
    SINT  sintéticas F1 con n <= 2000 · CW, RAC-control, RACER, RACERg50 (con evaluaciones)
    XL    13 XL · coste de CW y RACERg50 (F5)
    XXL   Leuven1-2 · coste de RACERg50 (F3)

Cualquier aceleración «exacta» de RACER en el artículo 2 (mejor hueco por ruta, cotas, candidatos cercanos...)
tiene que pasar esta comprobación sin diferencias en coste y rutas; las evaluaciones pueden BAJAR (es lo que se
busca) pero entonces se informa como cambio de rendimiento, no de trayectoria (--evaluaciones-informativas).

    python scripts/comprobar_regresion.py                      # todo (unos minutos; XL/XXL necesitan las instancias)
    python scripts/comprobar_regresion.py --conjuntos X SINT
    python scripts/comprobar_regresion.py --evaluaciones-informativas
"""
import argparse
import os
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
REFERENCIA = os.path.join(RAIZ, "tests", "datos", "referencia_racer_v088.csv")

import pandas as pd  # noqa: E402


def comprobar(conjuntos=("X", "SINT", "XL", "XXL"), hilos=0, evaluaciones=True, n_max=None, verbose=True):
    import cvrplab as C
    from cvrplab import banco
    C.configurar(hilos=hilos, float32=True, data_dir=os.path.join(RAIZ, "instances"))
    ref = pd.read_csv(REFERENCIA)
    ref = ref[ref.conjunto.isin(conjuntos)]
    filas = []
    for f in ref.to_dict("records"):
        I = banco.instancia(f["instancia"])
        if n_max is not None and len(I["demand"]) - 1 > n_max:
            continue
        r = C.construir(f["constructor"], I, 0)
        coste, sol = r["min_coste"]
        ev = r["info"].get("evaluaciones")
        igual_c = abs(coste - f["coste"]) <= 1e-6 * max(1.0, f["coste"])
        igual_r = pd.isna(f["rutas"]) or len(sol) == int(f["rutas"])
        igual_e = pd.isna(f["evaluaciones"]) or ev is None or int(ev) == int(f["evaluaciones"])
        ok = igual_c and igual_r and (igual_e or not evaluaciones)
        filas.append(dict(Conjunto=f["conjunto"], Instancia=f["instancia"], Constructor=f["constructor"],
                          Coste=coste, **{"Coste v0.8.8": f["coste"]}, Rutas=len(sol), **{"Rutas v0.8.8": f["rutas"]},
                          Evaluaciones=ev, **{"Evaluaciones v0.8.8": f["evaluaciones"]},
                          **{"Misma trayectoria": bool(igual_c and igual_r), "Mismas evaluaciones": bool(igual_e)},
                          Igual=bool(ok)))
        if verbose:
            print(f"{f['conjunto']:4s} {f['instancia']:16s} {f['constructor']:12s} coste {coste:12.1f} / "
                  f"{f['coste']:12.1f}  {'OK' if ok else 'DISTINTO'}", flush=True)
    df = pd.DataFrame(filas)
    if verbose and len(df):
        print(df.groupby("Conjunto")[["Igual", "Misma trayectoria", "Mismas evaluaciones"]].sum()
                .assign(comprobados=df.groupby("Conjunto").size()))
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--conjuntos", nargs="*", default=["X", "SINT", "XL", "XXL"])
    ap.add_argument("--hilos", type=int, default=0)
    ap.add_argument("--evaluaciones-informativas", action="store_true",
                    help="no exigir el mismo nº de evaluaciones (sí coste y rutas)")
    ap.add_argument("--salida", default=os.path.join(RAIZ, "results", "regresion_v088.csv"))
    a = ap.parse_args()
    df = comprobar(a.conjuntos, a.hilos, evaluaciones=not a.evaluaciones_informativas)
    os.makedirs(os.path.dirname(a.salida), exist_ok=True)
    df.to_csv(a.salida, index=False)
    print(f"-> {a.salida}")
    sys.exit(0 if len(df) and df["Igual"].all() else 1)


if __name__ == "__main__":
    main()
