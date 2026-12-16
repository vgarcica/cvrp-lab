# -*- coding: utf-8 -*-
"""Inventario y comprobación de las instancias (X, XL, XXL) y de sus BKS.

    python scripts/instancias.py                          # inventario: cuántas hay de cada conjunto
    python scripts/instancias.py --comprobar              # además: cada .sol es factible y su coste = "Cost"
    python scripts/instancias.py --importar C:/descargas/XL   # copia .vrp/.sol de una carpeta (recursiva)
    python scripts/instancias.py --bks                    # escribe instances/bks.csv (nombre, n, BKS, rutas)

--importar sirve para el XL completo (100 instancias, sólo en CVRPLIB: https://galgos.inf.puc-rio.br/cvrplib/):
descargar instancias y soluciones, descomprimir en cualquier carpeta e importar. Si una instancia ya existe y el
.vrp difiere, NO se sobrescribe (se avisa); si sólo cambia el .sol (BKS mejorada) se actualiza y se informa.
"""
import argparse
import glob
import hashlib
import os
import re
import shutil
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "src"))
DATOS = os.path.join(RAIZ, "instances")
ESPERADAS = {"X": 100, "XL": 100, "XXL": 10}


def _hash(f):
    return hashlib.sha256(open(f, "rb").read()).hexdigest()[:16]


def inventario(carpeta=DATOS):
    from cvrplab.campana import instancias_de
    out = {}
    for c in ESPERADAS:
        nombres = instancias_de(c, carpeta)
        sin_sol = [x for x in nombres if not os.path.exists(os.path.join(carpeta, x + ".sol"))]
        out[c] = dict(hay=len(nombres), esperadas=ESPERADAS[c], sin_sol=sin_sol)
    return out


def comprobar(carpeta=DATOS, conjuntos=("X", "XL", "XXL")):
    import cvrplab as C
    from cvrplab.campana import instancias_de
    C.configurar(data_dir=carpeta, float32=True)
    malas = []
    for c in conjuntos:
        for nm in instancias_de(c, carpeta):
            fs = os.path.join(carpeta, nm + ".sol")
            if not os.path.exists(fs):
                continue
            I = C.read_vrp(os.path.join(carpeta, nm + ".vrp"))
            rutas, coste = C.read_sol(fs)
            sol = [[0] + r + [0] for r in rutas]
            ok, err = C.check_solution(sol, I["demand"], I["capacity"])
            cc = C.routes_cost(sol, I["D"])
            bien = ok and coste is not None and abs(cc - coste) < 0.5
            print(f"{nm:16s} BKS {coste!s:>10} recalculado {cc:12.1f} rutas {len(rutas):4d} "
                  f"{'OK' if bien else 'MAL: ' + str(err)}", flush=True)
            if not bien:
                malas.append(nm)
            del I
    return malas


def importar(origen, carpeta=DATOS):
    patron = re.compile(r"^(X-n\d+-k\d+|XL-n\d+-k\d+|(Leuven|Antwerp|Ghent|Brussels|Flanders)[12])\.(vrp|sol)$")
    nuevos, bks, conflictos = 0, 0, []
    for f in sorted(glob.glob(os.path.join(origen, "**", "*.*"), recursive=True)):
        b = os.path.basename(f)
        if not patron.match(b):
            continue
        dst = os.path.join(carpeta, b)
        if not os.path.exists(dst):
            shutil.copy2(f, dst)
            nuevos += 1
        elif _hash(f) != _hash(dst):
            if b.endswith(".sol"):
                shutil.copy2(f, dst)
                bks += 1
                print(f"BKS actualizada: {b}")
            else:
                conflictos.append(b)
    print(f"{nuevos} ficheros nuevos, {bks} .sol actualizados, {len(conflictos)} .vrp distintos sin tocar: {conflictos}")


def escribir_bks(carpeta=DATOS):
    import csv
    from cvrplab.campana import _n_de, instancias_de
    from cvrplab.instances import read_sol
    with open(os.path.join(carpeta, "bks.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["conjunto", "instancia", "n", "bks", "rutas_bks", "sha256_vrp", "sha256_sol"])
        for c in ESPERADAS:
            for nm in instancias_de(c, carpeta):
                fs = os.path.join(carpeta, nm + ".sol")
                r, cst = read_sol(fs) if os.path.exists(fs) else ([], None)
                w.writerow([c, nm, _n_de(nm, carpeta), cst, len(r) or None, _hash(os.path.join(carpeta, nm + ".vrp")),
                            _hash(fs) if os.path.exists(fs) else None])
    print(f"-> {os.path.join(carpeta, 'bks.csv')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comprobar", action="store_true")
    ap.add_argument("--conjuntos", nargs="*", default=["X", "XL", "XXL"])
    ap.add_argument("--importar", metavar="CARPETA")
    ap.add_argument("--bks", action="store_true")
    a = ap.parse_args()
    if a.importar:
        importar(a.importar)
    for c, v in inventario().items():
        print(f"{c:4s}: {v['hay']:3d} de {v['esperadas']}" + (f" | sin .sol: {v['sin_sol']}" if v["sin_sol"] else ""))
    if a.comprobar:
        malas = comprobar(conjuntos=a.conjuntos)
        print("Todas las BKS son soluciones factibles con el coste indicado." if not malas else f"MAL: {malas}")
        if malas:
            sys.exit(1)
    if a.bks:
        escribir_bks()


if __name__ == "__main__":
    main()
