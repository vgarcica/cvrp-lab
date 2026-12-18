# -*- coding: utf-8 -*-
"""Rivales externos del estado del arte, ejecutados como procesos aparte.

    HGS-CVRP  Vidal (2022), C++                     rivales/bin/hgs
    FILO      Accorsi y Vigo (2021), C++ (COBRA)    rivales/bin/filo     (terminación por tiempo)
    FILO2     Accorsi y Vigo (2024), C++            rivales/bin/filo2    (terminación por tiempo)
    AILS-II   Máximo, Cordeau y Nascimento (2024)   rivales/bin/AILSII.jar (envoltorio CvrpLab: -seed, -out)

Se compilan con scripts/rivales/compilar_rivales.sh (Linux o WSL2), con los commits fijados allí. La carpeta
de binarios es $CVRPLAB_RIVALES o <raíz del repositorio>/rivales/bin.

Reglas comunes (docs/PROTOCOLO_EXPERIMENTAL.md):
  * cada rival recibe el límite `tiempo` con su propio criterio de parada (FILO y FILO2 sólo admiten
    segundos enteros: se redondea); el tiempo de pared se mide desde fuera y se guarda aparte;
  * la solución final se lee del fichero que escribe el rival y se valida con el evaluador propio
    (capacidad, visitas únicas, coste recalculado con la matriz D); el coste que informa el rival no se usa;
  * la traza (mejor coste a lo largo del tiempo) usa la marca de tiempo de pared de cada línea de salida
    (FILO, FILO2, AILS-II) o el fichero .PG.csv de HGS-CVRP (tiempo de CPU del propio HGS);
  * `procesos` ejecuciones independientes en paralelo (semillas rep*procesos+k+1), y se queda la mejor,
    como en cvrplab.pyvrp_puente; `nucleos` fija la afinidad (taskset) de cada ejecución en Linux.
"""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .instances import check_solution, read_sol, routes_cost

_RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CARPETA_BIN = os.path.abspath(os.environ.get("CVRPLAB_RIVALES", os.path.join(_RAIZ, "rivales", "bin")))
JAVA_OPTS = os.environ.get("CVRPLAB_JAVA_OPTS", "-Xss64m -Xmx8g -XX:+UseSerialGC -XX:ActiveProcessorCount=1").split()

EXTERNOS = {
    "HGS-CVRP": "hgs",
    "FILO": "filo",
    "FILO2": "filo2",
    "AILS-II": "AILSII.jar",
}
# Mejor coste en cada línea de salida (None = la traza sale de otro sitio)
_NUM = r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
_PATRON_TRAZA = {
    "HGS-CVRP": None,
    "FILO": re.compile(rf"^\s*\d+\s+\d+\s+({_NUM})\s+\d+\s"),       # %  iter  objetivo  rutas ...
    "FILO2": re.compile(rf"^\s*[\d.]+\s+\d+\s+({_NUM})\s+\d+\s"),
    "AILS-II": re.compile(rf"solution quality:\s*({_NUM})"),
}
_PATRON_INICIAL = re.compile(rf"obj\s*=\s*({_NUM})")                 # FILO / FILO2 (C&W, routemin)


def ruta_binario(nombre):
    return os.path.join(CARPETA_BIN, EXTERNOS[nombre])


def disponible(nombre):
    """¿Está compilado el rival (y java en el PATH, para AILS-II)?"""
    if nombre not in EXTERNOS or not os.path.isfile(ruta_binario(nombre)):
        return False
    return shutil.which("java") is not None if nombre == "AILS-II" else os.access(ruta_binario(nombre), os.X_OK)


def versiones():
    """Contenido de rivales/VERSIONES.txt (commits compilados) o ''."""
    f = os.path.join(os.path.dirname(CARPETA_BIN), "VERSIONES.txt")
    return open(f, encoding="utf-8").read() if os.path.isfile(f) else ""


def _segundos_enteros(t):
    return str(max(1, int(round(t))))


def _comando(nombre, vrp, tiempo, semilla, carpeta):
    """-> (orden, fichero de solución)."""
    b = ruta_binario(nombre)
    base = os.path.splitext(os.path.basename(vrp))[0]
    if nombre == "HGS-CVRP":
        sol = os.path.join(carpeta, base + ".sol")
        return [b, vrp, sol, "-t", f"{tiempo:.3f}", "-seed", str(semilla), "-round", "1"], sol
    if nombre == "FILO":
        sol = os.path.join(carpeta, f"{os.path.basename(vrp)}_seed-{semilla}.vrp.sol")
        return [b, vrp, "--outpath", carpeta + os.sep, "--seed", str(semilla), "--time", _segundos_enteros(tiempo)], sol
    if nombre == "FILO2":
        sol = os.path.join(carpeta, f"{os.path.basename(vrp)}_seed-{semilla}.vrp.sol")
        return [b, vrp, "--outpath", carpeta + os.sep, "--seed", str(semilla),
                "--optimization-seconds", _segundos_enteros(tiempo)], sol
    if nombre == "AILS-II":
        sol = os.path.join(carpeta, base + ".sol")
        # Sin -best: con -best el original para al alcanzar ese valor (ventaja que los demás no tienen).
        return (["java", *JAVA_OPTS, "-jar", b, "-file", vrp, "-rounded", "true", "-stoppingCriterion", "Time",
                 "-limit", f"{tiempo:.3f}", "-seed", str(semilla), "-out", sol], sol)
    raise KeyError(nombre)


def _con_afinidad(orden, nucleo):
    """Prefijo taskset (afinidad a un núcleo) y stdbuf (salida por líneas, para la traza) si existen."""
    pre = []
    if nucleo is not None and shutil.which("taskset"):
        pre += ["taskset", "-c", str(nucleo)]
    if shutil.which("stdbuf"):
        pre += ["stdbuf", "-oL", "-eL"]
    return pre + orden


def ejecutar(nombre, vrp, tiempo, semilla, nucleo=None, margen=None, guardar_salida=None):
    """Una ejecución de un rival. Devuelve dict(rutas, coste_informado, segundos, traza=[(t, coste)],
    salida (últimas líneas), orden, codigo, excedido). `margen`: segundos de gracia antes de matar el
    proceso (por defecto 0,5·tiempo + 120: FILO2 no corta durante la preparación)."""
    if not disponible(nombre):
        raise FileNotFoundError(f"{nombre}: no está compilado en {CARPETA_BIN} "
                                f"(bash scripts/rivales/compilar_rivales.sh)")
    vrp = os.path.abspath(vrp)
    margen = 0.5 * tiempo + 120 if margen is None else margen
    with tempfile.TemporaryDirectory(prefix=f"cvrplab_{nombre}_") as carpeta:
        orden, fsol = _comando(nombre, vrp, tiempo, semilla, carpeta)
        orden = _con_afinidad(orden, nucleo)
        patron = _PATRON_TRAZA[nombre]
        traza, lineas, excedido = [], [], False
        t0 = time.perf_counter()
        p = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                             cwd=carpeta, errors="replace")
        vigilante = threading.Timer(tiempo + margen, p.kill)
        vigilante.start()
        try:
            for ln in p.stdout:
                t = time.perf_counter() - t0
                lineas.append(ln.rstrip("\n"))
                if len(lineas) > 4000:
                    del lineas[:2000]
                m = (patron.search(ln) if patron is not None else None) or (
                    _PATRON_INICIAL.search(ln) if nombre in ("FILO", "FILO2") else None)
                if m:
                    traza.append((t, float(m.group(1))))
            codigo = p.wait()
        finally:
            vigilante.cancel()
        segundos = time.perf_counter() - t0
        excedido = codigo != 0 and segundos >= tiempo + margen - 1
        if guardar_salida:
            with open(guardar_salida, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lineas))
        if not os.path.isfile(fsol):                   # nombre exacto según la versión: buscarlo
            cand = sorted(glob.glob(os.path.join(carpeta, f"*seed-{semilla}*.sol")))
            fsol = cand[0] if cand else fsol
        if not os.path.isfile(fsol):
            raise RuntimeError(f"{nombre} sin solución (código {codigo}{', matado por tiempo' if excedido else ''}): "
                               f"{' '.join(orden)}\n" + "\n".join(lineas[-15:]))
        rutas, coste = read_sol(fsol)
        if nombre == "HGS-CVRP" and os.path.isfile(fsol + ".PG.csv"):
            traza = []
            for ln in open(fsol + ".PG.csv", encoding="utf-8", errors="replace"):
                partes = ln.strip().split(";")
                if len(partes) >= 4:
                    traza.append((float(partes[3]), float(partes[2])))
    return dict(rutas=rutas, coste_informado=coste, segundos=segundos, traza=traza, salida=lineas[-30:],
                orden=" ".join(orden), codigo=codigo, excedido=excedido)


def _validar(rutas, I, contexto, coste_informado=None):
    sol = [[0] + [int(v) for v in r if int(v) != 0] + [0] for r in rutas if len(r)]
    ok, err = check_solution(sol, I["demand"], I["capacity"])
    if not ok:
        raise RuntimeError(f"{contexto}: solución no válida: {err}")
    c = float(routes_cost(sol, I["D"]))
    aviso = None
    if coste_informado is not None and abs(c - coste_informado) > 0.5:
        aviso = f"coste informado {coste_informado} != recalculado {c}"
    return sol, c, aviso


def _comprobar_deposito(ruta_vrp):
    """Los rivales numeran los clientes 1..n con el depósito = primer nodo del fichero (como CVRPLIB)."""
    with open(ruta_vrp, encoding="utf-8", errors="replace") as fh:
        texto = fh.read()
    m = re.search(r"DEPOT_SECTION\s+(-?\d+)", texto)
    if m and int(m.group(1)) != 1:
        raise ValueError(f"{ruta_vrp}: depósito en el nodo {m.group(1)}; los rivales necesitan el depósito en el 1.")


def correr(nombre, I, rep, tiempo, procesos=1, nucleos=None, t_offset=0.0):
    """`procesos` ejecuciones independientes de un rival en paralelo (semillas rep*procesos+k+1); se queda la
    mejor. Mismo formato que cvrplab.pyvrp_puente.correr: dict(min_coste, min_rutas, tiempo, traza, info)."""
    procesos = int(procesos or 1)
    _comprobar_deposito(I["ruta"])
    sems = [rep * procesos + k + 1 for k in range(procesos)]
    nucleos = list(nucleos) if nucleos else [None] * procesos
    with ThreadPoolExecutor(max_workers=procesos) as ex:
        runs = list(ex.map(lambda k: ejecutar(nombre, I["ruta"], tiempo, sems[k], nucleos[k % len(nucleos)]),
                           range(procesos)))
    validas = []
    avisos = []
    for k, r in enumerate(runs):
        s, c, aviso = _validar(r["rutas"], I, f"{I.get('name')}/{nombre}/semilla {sems[k]}", r["coste_informado"])
        validas.append((c, s))
        if aviso:
            avisos.append(f"semilla {sems[k]}: {aviso}")
    c, s = min(validas, key=lambda t: (t[0], len(t[1])))
    ev = sorted((t, cc) for r in runs for t, cc in r["traza"])
    traza, mejor = [], np.inf
    for t, cc in ev:
        if cc < mejor:
            mejor = cc
            traza.append(dict(t=t_offset + t, coste=cc, rutas=np.nan, coste_min_rutas=cc, min_rutas=np.nan))
    return dict(min_coste=(c, s), min_rutas=(c, s), tiempo=max(r["segundos"] for r in runs), traza=traza,
                tiempo_constructor=np.nan,
                info=dict(rival=nombre, procesos=procesos, semillas=sems, avisos=avisos,
                          excedido=any(r["excedido"] for r in runs), orden=runs[0]["orden"]))
