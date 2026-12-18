# -*- coding: utf-8 -*-
"""Campañas de comparación con el estado del arte: (instancia × método × semilla) como trabajos
independientes, cada uno en un proceso nuevo y de un solo hilo, `paralelo` a la vez (uno por núcleo).

Por qué así (docs/PROTOCOLO_EXPERIMENTAL.md):
  * la literatura compara ejecuciones de un hilo: el método propio corre con 1 hilo numba y los rivales con
    1 proceso; varias ejecuciones simultáneas en núcleos distintos (afinidad con taskset en Linux/WSL2);
  * proceso nuevo por trabajo: sin estado compartido entre ejecuciones; la lectura de la instancia, la
    compilación numba y el arranque de PyVRP quedan fuera del tiempo medido;
  * cada trabajo deja su JSON (y su .sol) en <salida>/<nombre>/trabajos/: una campaña interrumpida se reanuda
    sin repetir nada; los CSV se rehacen con `agregar`.

Configuración (JSON en configs/):
  nombre, instancias (lista) o conjunto ("X", "XL", "XXL", "X+XL", ...), metodos, semillas (nº o lista),
  tiempo: {"regla": "dimacs"} (n·240/100 s) | {"s_100": 60} | {"tiempo_s": 600} | {"s_100": 60, "max_s": 3600},
  paralelo (trabajos simultáneos; por defecto núcleos físicos − 2), nucleos ("auto" | lista | null),
  hilos (hilos numba del método propio, 1 por defecto), mejora, rcw, objetivo.
  Cada entrada de `metodos` es un nombre o una variante con parámetros propios:
    {"nombre": "Etiqueta", "metodo": "RACER+EP-ILS-RVNDi", "mejora": {"rvnd_fijos": 0}}
  (`mejora` de la variante se fusiona sobre la `mejora` de la campaña; útil para ablaciones).
"""
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time

import numpy as np

from .maquina import comprobar_y_guardar, hardware_info

_RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CONJUNTOS = {"X": r"^X-n\d+-k\d+$", "XL": r"^XL-n\d+-k\d+$",
             "XXL": r"^(Leuven|Antwerp|Ghent|Brussels|Flanders)[12]$"}


# ----------------------------------------------------------------------------- configuración
def instancias_de(conjunto, carpeta):
    """Nombres de las instancias de un conjunto (o "X+XL") presentes en `carpeta`, ordenadas por n."""
    nombres = [os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(carpeta, "*.vrp"))]
    sel = []
    for c in conjunto.split("+"):
        sel += [x for x in nombres if re.match(CONJUNTOS[c.strip()], x)]
    return sorted(set(sel), key=lambda x: (_n_de(x, carpeta), x))


def _n_de(nombre, carpeta):
    m = re.search(r"-n(\d+)", nombre)
    if m:
        return int(m.group(1)) - 1
    with open(os.path.join(carpeta, nombre + ".vrp"), encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if ln.upper().startswith("DIMENSION"):
                return int(ln.split(":")[1]) - 1
    return 0


def limite(n, regla):
    """Segundos de presupuesto para n clientes según la regla de la configuración."""
    if regla.get("regla") == "dimacs":
        t = 2.4 * n                                    # DIMACS 2021: T_max = n·240/100 s
    elif "s_100" in regla:
        t = regla["s_100"] * n / 100
    elif "tiempo_s" in regla:
        t = float(regla["tiempo_s"])
    else:
        raise ValueError(f"Regla de tiempo desconocida: {regla}")
    if regla.get("max_s"):
        t = min(t, float(regla["max_s"]))
    if regla.get("min_s"):
        t = max(t, float(regla["min_s"]))
    return float(t)


def nucleos_fisicos():
    try:
        import psutil
        return psutil.cpu_count(logical=False) or os.cpu_count() or 1
    except Exception:
        return max(1, (os.cpu_count() or 2) // 2)


def leer_config(ruta, data_dir):
    with open(ruta, encoding="utf-8") as fh:
        c = {k: v for k, v in json.load(fh).items() if not k.startswith("_")}
    c.setdefault("nombre", os.path.splitext(os.path.basename(ruta))[0])
    if "instancias" not in c:
        c["instancias"] = instancias_de(c["conjunto"], data_dir)
    s = c.get("semillas", 5)
    c["semillas"] = list(range(s)) if isinstance(s, int) else list(s)
    c.setdefault("hilos", 1)
    c.setdefault("paralelo", max(1, nucleos_fisicos() - 2))
    c.setdefault("nucleos", "auto")
    c.setdefault("objetivo", "coste")
    c.setdefault("mejora", {})
    c.setdefault("rcw", None)
    return c


def _metodos(c):
    """Normaliza c["metodos"]: cadenas o variantes dict(nombre, metodo, mejora)."""
    from .resolver import analizar_metodo
    out, vistos = [], set()
    for m in c.get("metodos", []):
        if isinstance(m, dict):
            if "metodo" not in m:
                raise ValueError(f"Variante sin 'metodo': {m!r}")
            base = analizar_metodo(m["metodo"])["nombre"]
            nombre = str(m.get("nombre") or base)
            extra = dict(m.get("mejora") or {})
        else:
            base = analizar_metodo(m)["nombre"]
            nombre, extra = base, {}
        if nombre in vistos:
            raise ValueError(f"Método o variante duplicado en la campaña: {nombre!r}")
        vistos.add(nombre)
        out.append(dict(nombre=nombre, metodo=base, mejora=extra))
    return out


def trabajos(c, data_dir):
    """Lista de trabajos (dict) en el orden de ejecución: semilla por fuera, y dentro instancias de mayor a
    menor n con los métodos intercalados (la deriva de la máquina y la carga se reparten entre métodos)."""
    from .resolver import es_determinista
    out = []
    for s in c["semillas"]:
        for inst in sorted(c["instancias"], key=lambda x: -_n_de(x, data_dir)):
            n = _n_de(inst, data_dir)
            for mv in _metodos(c):
                if s != c["semillas"][0] and es_determinista(mv["metodo"]):
                    continue
                out.append(dict(instancia=inst, n=n, metodo=mv["nombre"], metodo_base=mv["metodo"],
                                mejora_extra=mv["mejora"], semilla=int(s), limite=limite(n, c["tiempo"])))
    return out


def id_trabajo(t):
    m = re.sub(r"[^A-Za-z0-9.+-]+", "_", t["metodo"])
    return f"{t['instancia']}__{m}__s{t['semilla']}"


def estimar(c, data_dir):
    ts = trabajos(c, data_dir)
    cpu = sum(t["limite"] for t in ts) / 3600
    p = int(c["paralelo"])
    return dict(trabajos=len(ts), horas_cpu=cpu, horas_pared=cpu / p * 1.03, paralelo=p,
                instancias=len(c["instancias"]), metodos=len(_metodos(c)), semillas=len(c["semillas"]))


# ----------------------------------------------------------------------------- un trabajo (proceso hijo)
def ejecutar_trabajo(t, c, data_dir, carpeta):
    """Se ejecuta en un proceso nuevo (scripts/campana.py --trabajo). Escribe <id>.json y <id>.sol."""
    os.environ.setdefault("NUMBA_NUM_THREADS", str(max(1, int(c.get("hilos") or 1))))
    from . import config as cfg
    from .banco import calentar_metodos, entorno, instancia, rcw_para
    from .resolver import MEJORA_DEFECTO, analizar_metodo, resolver
    cfg.configurar(hilos=int(c.get("hilos") or 1), data_dir=data_dir, float32=c.get("float32"))
    mejora = dict(MEJORA_DEFECTO, procesos_pyvrp=1, procesos_rivales=1,
                  **(c.get("mejora") or {}), **(t.get("mejora_extra") or {}))
    m = t.get("metodo_base") or t["metodo"]
    a = analizar_metodo(m)
    I = instancia(t["instancia"])                        # lectura fuera del tiempo
    rcw = c.get("rcw")
    calentar_metodos([m], rcw, mejora)                   # compilación numba fuera del tiempo
    if a["rival"] and a["version"] != "externo" or a["mejora"] == "PyVRP-ILS":
        from .banco import _preparar_pyvrp
        _preparar_pyvrp(I, [m], mejora)                  # pool y precarga de PyVRP fuera del tiempo
    t0 = time.time()
    r = resolver(m, I, t["semilla"], tiempo=t["limite"], objetivo=c["objetivo"],
                 rcw=rcw_para(I, rcw) if m.startswith("RCW") else rcw, mejora=mejora)
    (cc, sc), (cr, sr) = r["min_coste"], r["min_rutas"]
    bks = float(I["bks"]) if I.get("bks") is not None else None
    traza = [(float(x["t"]), float(x["coste"])) for x in r["traza"]]
    # Calidad en el límite: la final si el método terminó a tiempo (tolerancia max(0,5 s; 1 %)); si no, la mejor
    # de la traza con t <= límite (AILS-II y algún método propio se pasan; FILO/FILO2 escriben la traza con retraso)
    if r["tiempo"] <= t["limite"] + max(0.5, 0.01 * t["limite"]):
        en_T = [cc]
    else:
        en_T = [x[1] for x in traza if x[0] <= t["limite"] + 1e-9]
    inf = r.get("info") or {}
    res = dict(t, id=id_trabajo(t), bks=bks, coste=cc, rutas=len(sc), coste_min_rutas=cr, min_rutas=len(sr),
               coste_en_limite=min(en_T) if en_T else None, tiempo=r["tiempo"],
               tiempo_constructor=None if np.isnan(r.get("tiempo_constructor", np.nan))
               else r["tiempo_constructor"],
               coste_constructor=inf.get("coste_constructor"),
               iteraciones_ils=(inf.get("ils") or {}).get("iteraciones"),
               rival=dict(orden=inf.get("orden"), avisos=inf.get("avisos"), excedido=inf.get("excedido"))
               if inf.get("rival") else None,
               inicio=t0, traza=traza, entorno=entorno())
    base = os.path.join(carpeta, id_trabajo(t))
    with open(base + ".sol", "w", encoding="utf-8") as fh:
        for k, rr in enumerate(sc, 1):
            fh.write(f"Route #{k}: {' '.join(str(v) for v in rr if v != 0)}\n")
        fh.write(f"Cost {cc:.0f}\n")
    with open(base + ".json.tmp", "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, default=float)
    os.replace(base + ".json.tmp", base + ".json")       # atómico: un JSON a medias no cuenta como hecho
    return res


# ----------------------------------------------------------------------------- planificador
def lanzar(ruta_config, salida, data_dir, paralelo=None, solo=None, verbose=True, nucleos=None, carpeta=None):
    """Ejecuta los trabajos pendientes de la campaña. `solo`: filtro (subcadena) sobre el id.
    `nucleos` (lista/rango o "auto") sustituye al del JSON y se valida antes de escribir config.json.
    `carpeta`: carpeta concreta de resultados (por defecto <salida>/<nombre>); permite reanudar una
    carpeta histórica o archivada sin cambiar su nombre."""
    c = leer_config(ruta_config, data_dir)
    if paralelo:
        c["paralelo"] = int(paralelo)
    if nucleos is not None:
        c["nucleos"] = "auto" if str(nucleos).strip().lower() == "auto" else parse_cpu_list(nucleos)
    p = int(c["paralelo"])
    nucleos = _nucleos(c["nucleos"], p)          # valida afinidad y hermanos SMT antes de nada
    dir_c = os.path.abspath(carpeta) if carpeta else os.path.join(salida, c["nombre"])
    carpeta = os.path.join(dir_c, "trabajos")
    os.makedirs(carpeta, exist_ok=True)
    comprobar_y_guardar(dir_c, hardware_info())   # no mezclar máquinas en una campaña reanudada
    cfg_path = os.path.join(dir_c, "config.json")
    if os.path.exists(cfg_path):
        try:
            previo = json.load(open(cfg_path, encoding="utf-8"))
        except Exception:
            previo = None
        if isinstance(previo, dict) and (previo.get("nucleos") != c.get("nucleos")
                                         or int(previo.get("paralelo") or 0) != p):
            backup = os.path.join(dir_c, "config_anterior_%s.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
            if not os.path.exists(backup):
                shutil.copy2(cfg_path, backup)
                if verbose:
                    print(f"  config.json anterior conservado en {os.path.basename(backup)}", flush=True)
    with open(cfg_path, "w", encoding="utf-8") as fh:
        json.dump(c, fh, ensure_ascii=False, indent=1)
    ts = [t for t in trabajos(c, data_dir) if not os.path.exists(os.path.join(carpeta, id_trabajo(t) + ".json"))]
    if solo:
        ts = [t for t in ts if solo in id_trabajo(t)]
    if ts:
        _precalentar_en_proceso(ruta_config, c, salida, data_dir, verbose)
    e = estimar(c, data_dir)
    pend = sum(t["limite"] for t in ts) / 3600
    if verbose:
        print(f"[{c['nombre']}] {e['trabajos']} trabajos ({len(ts)} pendientes) | {e['instancias']} instancias × "
              f"{e['metodos']} métodos × {e['semillas']} semillas | {p} en paralelo | pendiente ≈ "
              f"{pend:.1f} h CPU ≈ {pend / p * 1.03:.1f} h de pared | afinidad: "
              f"{nucleos if nucleos[0] is not None else 'no (sin taskset)'}", flush=True)
    cola = list(ts)
    cerrojo = threading.Lock()
    errores, hechos = [], []

    def obrero(k):
        while True:
            with cerrojo:
                if not cola:
                    return
                t = cola.pop(0)
            orden = [sys.executable, os.path.join(_RAIZ, "scripts", "campana.py"), os.path.abspath(ruta_config),
                     "--trabajo", json.dumps(t), "--salida", salida, "--data-dir", data_dir,
                     "--carpeta", dir_c]
            if nucleos[k] is not None:
                orden = ["taskset", "-c", str(nucleos[k])] + orden
            env = dict(os.environ, NUMBA_NUM_THREADS=str(max(1, int(c["hilos"]))), OMP_NUM_THREADS="1",
                       MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONIOENCODING="utf-8")
            t0 = time.time()
            pr = subprocess.run(orden, capture_output=True, text=True, env=env, errors="replace")
            el = time.time() - t0
            with cerrojo:
                if pr.returncode != 0:
                    errores.append((id_trabajo(t), pr.stderr[-3000:]))
                    with open(os.path.join(dir_c, "errores.log"), "a", encoding="utf-8") as fh:
                        fh.write(f"=== {id_trabajo(t)} ({time.strftime('%Y-%m-%d %H:%M:%S')})\n{pr.stderr[-3000:]}\n")
                    if verbose:
                        print(f"  ERROR {id_trabajo(t)} (ver errores.log)", flush=True)
                    if len(errores) >= 3 and not hechos:        # algo está mal montado: no gastar la noche
                        cola.clear()
                        print("  Tres errores sin ningún trabajo correcto: se detiene la campaña.", flush=True)
                    continue
                hechos.append(t)
                if verbose:
                    try:
                        r = json.load(open(os.path.join(carpeta, id_trabajo(t) + ".json"), encoding="utf-8"))
                        g = "" if not r["bks"] else f"gap {100 * (r['coste'] / r['bks'] - 1):6.3f}%"
                        print(f"  [{len(ts) - len(cola):>5}/{len(ts)}] {t['instancia']:<14} {t['metodo']:<24} "
                              f"s{t['semilla']} | {g} | {r['tiempo']:7.1f} s (límite {t['limite']:.0f}; "
                              f"pared {el:.0f})", flush=True)
                    except Exception:
                        pass

    hilos = [threading.Thread(target=obrero, args=(k,), daemon=True) for k in range(p)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    agregar(dir_c, data_dir)
    if errores and verbose:
        print(f"[{c['nombre']}] {len(errores)} trabajos con error: relanzar (se reanuda) tras revisar errores.log")
    return errores


def instancias_precalentamiento(c, data_dir):
    """La menor instancia de la campaña por encima de cada umbral de n en que cambia el código que se ejecuta
    (granular del ILS desde 400 y 1000, VND granular desde 2000)."""
    ns = sorted({(_n_de(i, data_dir), i) for i in c["instancias"]})
    sel = []
    for umbral in (0, 400, 1000, 2000):
        cand = [x[1] for x in ns if x[0] >= umbral]
        if cand and cand[0] not in sel:
            sel.append(cand[0])
    return sel


def precalentar(c, data_dir, instancias):
    """Ejecuciones cortas de los métodos propios para llenar la caché de numba (cache=True) antes de medir: sin
    esto, la primera ejecución de cada método compila dentro del tiempo medido (visto en R0: 23 s con límite 10)."""
    from . import config as cfg
    from .banco import calentar_metodos, instancia, rcw_para
    from .resolver import MEJORA_DEFECTO, analizar_metodo, necesita_tiempo, resolver
    cfg.configurar(hilos=int(c.get("hilos") or 1), data_dir=data_dir, float32=c.get("float32"))
    mejora = dict(MEJORA_DEFECTO, procesos_pyvrp=1, procesos_rivales=1, **(c.get("mejora") or {}))
    propios = [mv for mv in _metodos(c) if not analizar_metodo(mv["metodo"])["rival"]]
    rcw = c.get("rcw")
    calentar_metodos([mv["metodo"] for mv in propios], rcw, mejora)   # compila EP, VND e ILS (repite hasta que el ILS itera)
    for nm in instancias:
        I = instancia(nm)
        for mv in propios:
            m = mv["metodo"]
            if analizar_metodo(m)["mejora"] == "PyVRP-ILS":
                continue
            resolver(m, I, 0, tiempo=2.0 if necesita_tiempo(m) else None, objetivo=c["objetivo"],
                     rcw=rcw_para(I, rcw) if m.startswith("RCW") else rcw,
                     mejora=dict(mejora, **mv["mejora"]))


def _precalentar_en_proceso(ruta_config, c, salida, data_dir, verbose):
    from .resolver import analizar_metodo
    if not any(not analizar_metodo(mv["metodo"])["rival"] for mv in _metodos(c)):
        return
    sel = instancias_precalentamiento(c, data_dir)
    if verbose:
        print(f"  precalentamiento (caché de numba) en {', '.join(sel)} ...", flush=True)
    t0 = time.time()
    pr = subprocess.run([sys.executable, os.path.join(_RAIZ, "scripts", "campana.py"), os.path.abspath(ruta_config),
                         "--calentar", json.dumps(sel), "--salida", salida, "--data-dir", data_dir],
                        capture_output=True, text=True, errors="replace",
                        env=dict(os.environ, NUMBA_NUM_THREADS=str(max(1, int(c["hilos"])))))
    if pr.returncode != 0:
        raise RuntimeError("Falló el precalentamiento:\n" + pr.stderr[-3000:])
    if verbose:
        print(f"  precalentamiento: {time.time() - t0:.0f} s", flush=True)


def parse_cpu_list(txt):
    """'0,2' o '0-2' (o una lista) -> [0, 2] / [0, 1, 2], ordenado y sin repetir."""
    if isinstance(txt, (list, tuple, set)):
        out = {int(x) for x in txt}
    else:
        out = set()
        for parte in str(txt).replace("\n", "").split(","):
            parte = parte.strip()
            if not parte:
                continue
            if "-" in parte:
                a, b = (int(x) for x in parte.split("-", 1))
                if b < a:
                    raise ValueError(f"rango de CPUs inválido: {parte!r}")
                out.update(range(a, b + 1))
            else:
                out.add(int(parte))
    if not out or any(c < 0 for c in out):
        raise ValueError(f"lista de CPUs inválida: {txt!r}")
    return sorted(out)


_parse_lista_cpu = parse_cpu_list


def _cpus_permitidas():
    try:
        return sorted(os.sched_getaffinity(0))
    except Exception:
        return list(range(os.cpu_count() or 1))


def _nucleos(nucleos, p):
    if nucleos is None or not shutil.which("taskset") or platform.system() != "Linux":
        return [None] * p
    permitidas = _cpus_permitidas()
    if nucleos == "auto":
        # un trabajo por núcleo físico: un representante de cada grupo de hermanos SMT (sysfs), no asumir pares
        grupos = {}
        for c in permitidas:
            clave = tuple(sorted(_hermanos(c) & set(permitidas))) or (c,)
            grupos.setdefault(clave, c)
        disp = sorted(grupos.values())
        if p > len(disp):
            raise ValueError(f"paralelo={p} > núcleos físicos disponibles ({len(disp)})")
        return disp[:p]
    nucleos = parse_cpu_list(nucleos)
    fuera = [c for c in nucleos if c not in permitidas]
    if fuera:
        raise ValueError(f"CPUs fuera de la afinidad permitida ({permitidas}): {fuera}")
    if len(nucleos) < p:
        raise ValueError(f"paralelo={p} pero sólo {len(nucleos)} núcleos en 'nucleos'")
    nucleos = nucleos[:p]
    for i, a in enumerate(nucleos):
        for b in nucleos[i + 1:]:
            if b in _hermanos(a):
                raise ValueError(f"núcleos {a} y {b} son hilos hermanos (SMT): usar un núcleo físico por trabajo")
    return nucleos


def _hermanos(cpu):
    """Hilos lógicos hermanos (SMT) de `cpu`, incluido él mismo; {cpu} si no hay SMT o no se puede leer."""
    try:
        ruta = f"/sys/devices/system/cpu/cpu{int(cpu)}/topology/thread_siblings_list"
        with open(ruta, encoding="utf-8") as fh:
            return set(_parse_lista_cpu(fh.read()))
    except Exception:
        log = os.cpu_count() or 1
        nf = nucleos_fisicos()
        if log == 2 * nf:
            return {cpu, cpu + nf if cpu < nf else cpu - nf}
        return {cpu}


# ----------------------------------------------------------------------------- agregación
def agregar(dir_c, data_dir=None):
    """JSON de trabajos -> ejecuciones.csv (columnas compatibles con cvrplab.banco), trazas.csv, resumen.csv.
    Con data_dir, el gap se calcula con la BKS vigente en esa carpeta (no con la que había al ejecutar)."""
    import pandas as pd
    from .instances import read_sol
    filas, trazas, bks_actual = [], [], {}
    for f in sorted(glob.glob(os.path.join(dir_c, "trabajos", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        bks = r.get("bks")
        if data_dir:                     # BKS vigente en instances/ (se actualizan antes de las tablas finales)
            if r["instancia"] not in bks_actual:
                fs = os.path.join(data_dir, r["instancia"] + ".sol")
                bks_actual[r["instancia"]] = read_sol(fs)[1] if os.path.exists(fs) else None
            bks = bks_actual[r["instancia"]] or bks
        gap = (lambda x: np.nan if (x is None or not bks) else 100 * (x / bks - 1))
        filas.append({"Instancia": r["instancia"], "n": r["n"], "BKS": bks, "Método": r["metodo"],
                      "rep": r["semilla"], "Coste (mín. coste)": r["coste"], "Rutas (mín. coste)": r["rutas"],
                      "Gap (mín. coste)": gap(r["coste"]), "Coste (mín. rutas)": r["coste_min_rutas"],
                      "Rutas (mín. rutas)": r["min_rutas"], "Gap (mín. rutas)": gap(r["coste_min_rutas"]),
                      "Gap en el límite": gap(r.get("coste_en_limite")), "Tiempo (s)": r["tiempo"],
                      "Límite (s)": r["limite"], "Tiempo constructor (s)": r.get("tiempo_constructor"),
                      "Gap constructor": gap(r.get("coste_constructor")),
                      "Iteraciones ILS": r.get("iteraciones_ils"),
                      "Exceso (%)": 100 * (r["tiempo"] / r["limite"] - 1),
                      "Excedido": bool(r["tiempo"] > r["limite"] + max(1.0, 0.05 * r["limite"])
                                       or (r.get("rival") or {}).get("excedido")),
                      "Inicio": r.get("inicio")})
        trazas += [{"Instancia": r["instancia"], "n": r["n"], "Método": r["metodo"], "rep": r["semilla"],
                    "t (s)": t, "Gap (mín. coste)": gap(cst), "Gap (mín. rutas)": gap(cst), "Rutas (mín. rutas)": np.nan}
                   for t, cst in r["traza"]]
    if not filas:
        return None
    df = pd.DataFrame(filas).sort_values(["n", "Instancia", "Método", "rep"]).reset_index(drop=True)
    dt = pd.DataFrame(trazas)
    df.to_csv(os.path.join(dir_c, "ejecuciones.csv"), index=False)
    dt.to_csv(os.path.join(dir_c, "trazas.csv"), index=False)
    res = (df.groupby("Método", sort=False)
             .agg(Ejecuciones=("rep", "size"), Instancias=("Instancia", "nunique"),
                  **{"Gap medio (%)": ("Gap (mín. coste)", "mean"),
                     "Gap en el límite (%)": ("Gap en el límite", "mean"),
                     "Tiempo medio (s)": ("Tiempo (s)", "mean"), "Excedidos": ("Excedido", "sum")})
             .reset_index())
    mejor = df.groupby(["Instancia", "Método"])["Gap (mín. coste)"].min().unstack()
    res["Gap del mejor (%)"] = res["Método"].map(mejor.mean())
    res.to_csv(os.path.join(dir_c, "resumen.csv"), index=False)
    return df


def tabla_por_instancia(df, valor="Gap (mín. coste)"):
    """Instancia × método: media de `valor` sobre semillas (para el anexo del artículo)."""
    return df.pivot_table(index=["n", "Instancia"], columns="Método", values=valor, aggfunc="mean")


def comparar(df, referencia, col="Gap (mín. coste)"):
    """referencia frente a cada método: diferencia media, victorias por instancia (medias por semilla) y
    Wilcoxon emparejado por instancia (las medias por instancia son las observaciones independientes)."""
    import pandas as pd
    p = df.pivot_table(index="Instancia", columns="Método", values=col, aggfunc="mean")
    out = []
    for m in p.columns:
        if m == referencia:
            continue
        d = (p[referencia] - p[m]).dropna()
        pv = np.nan
        try:
            from scipy.stats import wilcoxon
            if len(d) >= 6 and np.any(np.abs(d) > 1e-12):
                pv = float(wilcoxon(d).pvalue)
        except ImportError:
            pass
        out.append({"Frente a": m, "Instancias": len(d), "Dif. media (puntos)": d.mean(),
                    f"gana {referencia}": int((d < -1e-9).sum()), "gana el otro": int((d > 1e-9).sum()),
                    "empates": int((d.abs() <= 1e-9).sum()), "p Wilcoxon": pv})
    return pd.DataFrame(out)
