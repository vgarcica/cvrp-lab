# -*- coding: utf-8 -*-
"""Campaña frente al estado del arte (instancia × método × semilla, un hilo por ejecución, varias a la vez).

    python scripts/campana.py configs/R0_humo.json                  # ejecutar (reanuda solo)
    python scripts/campana.py configs/R1_X_piloto.json --estimar    # trabajos y horas, sin ejecutar
    python scripts/campana.py configs/R1_X_piloto.json --paralelo 6 # sustituye al del JSON
    python scripts/campana.py configs/R1_X_piloto.json --agregar    # rehacer los CSV desde los JSON
    python scripts/campana.py configs/R1_X_piloto.json --solo FILO2 # sólo los trabajos cuyo id contiene FILO2
    python scripts/campana.py configs/R1_X_piloto.json --carpeta results/R1_X_piloto_nodo5_parcial

Resultados en results/<nombre>/: trabajos/*.json y *.sol (uno por ejecución), ejecuciones.csv, trazas.csv,
resumen.csv, config.json, errores.log. Detalles en cvrplab.campana y docs/PROTOCOLO_EXPERIMENTAL.md.
"""
import argparse
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "src"))          # sin necesidad de pip install


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", help="fichero JSON de configs/")
    ap.add_argument("--salida", default=os.path.join(AQUI, "..", "results"))
    ap.add_argument("--carpeta", help="carpeta concreta de resultados (por defecto <salida>/<nombre>)")
    ap.add_argument("--data-dir", default=os.environ.get("CVRPLAB_DATA", os.path.join(AQUI, "..", "instances")))
    ap.add_argument("--paralelo", type=int, help="trabajos simultáneos (sustituye al del JSON)")
    ap.add_argument("--nucleos", help="CPUs para los trabajadores: lista/rango (0,1,2,3,4,5 o 0-5) o auto")
    ap.add_argument("--estimar", action="store_true", help="sólo contar trabajos y horas")
    ap.add_argument("--agregar", action="store_true", help="sólo rehacer los CSV")
    ap.add_argument("--solo", help="filtro (subcadena) sobre el id de trabajo")
    ap.add_argument("--trabajo", help=argparse.SUPPRESS)       # uso interno: un trabajo en este proceso
    ap.add_argument("--calentar", help=argparse.SUPPRESS)      # uso interno: precalentamiento de numba
    a = ap.parse_args()
    salida, data_dir = os.path.abspath(a.salida), os.path.abspath(a.data_dir)
    from cvrplab import campana
    c = campana.leer_config(a.config, data_dir)
    if a.paralelo:
        c["paralelo"] = a.paralelo
    if a.nucleos:
        c["nucleos"] = "auto" if a.nucleos.strip().lower() == "auto" else campana.parse_cpu_list(a.nucleos)
    if a.calentar:
        campana.precalentar(c, data_dir, json.loads(a.calentar))
        return
    if a.trabajo:
        dir_c = a.carpeta if (a.carpeta and os.path.isabs(a.carpeta)) else os.path.join(salida, a.carpeta or c["nombre"])
        carpeta = os.path.join(dir_c, "trabajos")
        os.makedirs(carpeta, exist_ok=True)
        campana.ejecutar_trabajo(json.loads(a.trabajo), c, data_dir, carpeta)
        return
    if a.estimar:
        e = campana.estimar(c, data_dir)
        print(f"{c['nombre']}: {e['trabajos']} trabajos = {e['instancias']} instancias × {e['metodos']} métodos × "
              f"{e['semillas']} semillas | {e['horas_cpu']:.1f} h CPU | {e['paralelo']} en paralelo -> "
              f"≈ {e['horas_pared']:.1f} h de pared")
        return
    if a.agregar:
        dir_c = a.carpeta if (a.carpeta and os.path.isabs(a.carpeta)) else os.path.join(salida, a.carpeta or c["nombre"])
        df = campana.agregar(dir_c, data_dir)
        print("sin trabajos" if df is None else f"{len(df)} ejecuciones agregadas")
        return
    errores = campana.lanzar(a.config, salida, data_dir, paralelo=a.paralelo, solo=a.solo, nucleos=a.nucleos,
                             carpeta=a.carpeta)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
