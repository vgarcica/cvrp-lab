# -*- coding: utf-8 -*-
"""Comparativa de rendimiento entre máquinas (p. ej. portátil vs cloud) con trabajo fijo y reproducible.

Mide tres bloques con el paquete cvrplab (sin modificar nada del repositorio):
  1. Constructor RACER / RACERg50 (paralelismo interno Numba prange).
  2. ILS con número FIJO de iteraciones totales N repartidas entre H cadenas en paralelo
     (escalado fuerte: 1×N, 4×(N/4), 6×(N/6), 12×(N/12)...; si N no es divisible entre H, el
     resto se reparte entre las primeras cadenas; T0 = Tf constante para que la trayectoria no
     dependa de la velocidad del reloj -> mismas operaciones bit a bit en cualquier máquina).
  3. Throughput de campaña (escalado débil): H cadenas ejecutando a la vez exactamente las
     mismas M iteraciones (mide contención de caché L3/RAM y ganancia real de SMT).

Uso:
  # En el portátil (desde optimize/ o cvrp-lab/):
  python bench_maquina.py --repo ../cvrp-lab --etiqueta laptop --hilos 1 8 16 --salida bench_laptop.json

  # En el cloud (dentro de cvrp-lab/; Helsinki: Ryzen 5 3600, 6C/12T, cuota 12 CPU y 32 GiB):
  python experiments/bench_maquina.py --etiqueta helsinki --hilos 1 4 6 12 --salida bench_helsinki.json

  # Comparar los JSON lado a lado (portátil, Madrid y Helsinki):
  python bench_maquina.py --comparar bench_laptop.json bench_cloud.json bench_helsinki.json
"""
import argparse
import datetime
import json
import os
import platform
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

# Casos fijos del benchmark (todos divisibles por 1, 8 y 16)
CASOS_RACER = [
    ("X-n1001-k43", None),      # RACER exhaustivo (n = 1000)
    ("Leuven1", 50),            # RACERg50 (n = 3000)
]

CASOS_ILS_FUERTE = [
    # (instancia, constructor, N_iter_totales)
    # N no necesita ser divisible por H: el resto se reparte entre las primeras cadenas.
    ("X-n502-k39", "RACER", 3200),         # L ≈ 13 (rutas medias)
    ("X-n1001-k43", "RACER", 640),         # L ≈ 23 (n = 1000)
    ("XL-n1094-k157", "RACERg50", 960),    # L ≈ 7  (rutas cortas)
    ("XL-n1701-k562", "RACERg50", 160),    # L ≈ 3  (rutas muy cortas)
    ("XL-n1981-k13", "RACERg50", 64),      # L ≈ 152 (rutas muy largas)
]

CASO_ILS_DEBIL = ("X-n1001-k43", "RACER", 160)   # 160 iteraciones IDÉNTICAS por hilo en paralelo


def _detectar_repo(repo_arg):
    if repo_arg:
        return os.path.abspath(repo_arg)
    aqui = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.abspath(os.path.join(aqui, "..")),
                 os.path.abspath(os.getcwd()),
                 os.path.abspath(os.path.join(aqui, "..", "cvrp-lab"))):
        if os.path.isdir(os.path.join(cand, "src", "cvrplab")):
            return cand
    raise FileNotFoundError("No se encontró cvrp-lab (pasa --repo RUTA_A_CVRP_LAB).")


def _info_hardware():
    def _leer(path):
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip()
        except Exception:
            return ""

    info = dict(
        sistema=platform.platform(),
        hostname=platform.node() or None,
        python=platform.python_version(),
        maquina=platform.machine(),
        procesador=platform.processor() or None,
        cpu_logicos=os.cpu_count(),
        cpu_fisicos=None,
        ram_gb=None,
        cpu_modelo=None,
        cuota_cpu_cores=None,
        cuota_cpu_raw=None,
        memoria_max_bytes=None,
        memoria_max_gib=None,
        cpuset=None,
    )
    try:
        import psutil
        info["cpu_fisicos"] = psutil.cpu_count(logical=False)
        info["ram_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except Exception:
        pass
    # Modelo legible en Linux (/proc/cpuinfo) o Windows (wmic/registry)
    if platform.system() == "Linux" and os.path.exists("/proc/cpuinfo"):
        try:
            for ln in open("/proc/cpuinfo", encoding="utf-8", errors="replace"):
                if ln.lower().startswith("model name"):
                    info["cpu_modelo"] = ln.split(":", 1)[1].strip()
                    break
        except Exception:
            pass
    elif platform.system() == "Windows":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                               r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            info["cpu_modelo"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except Exception:
            pass
    # Límites reales del contenedor (cgroup v2): psutil/os.cpu_count leen el host.
    cpu_max = _leer("/sys/fs/cgroup/cpu.max")
    if cpu_max:
        info["cuota_cpu_raw"] = cpu_max
        partes = cpu_max.split()
        if len(partes) >= 2 and partes[0] != "max":
            try:
                info["cuota_cpu_cores"] = round(float(partes[0]) / float(partes[1]), 2)
            except (ValueError, ZeroDivisionError):
                pass
    mem_max = _leer("/sys/fs/cgroup/memory.max")
    if mem_max.isdigit():
        info["memoria_max_bytes"] = int(mem_max)
        info["memoria_max_gib"] = round(int(mem_max) / 2**30, 2)
    cpuset = _leer("/sys/fs/cgroup/cpuset.cpus.effective")
    if cpuset:
        info["cpuset"] = cpuset
    return info


def _clonar_cadena(base):
    """Copia independiente de un objeto _Cadena ya inicializado (fuera del tiempo medido)."""
    from cvrplab.ils import _Cadena
    c = object.__new__(_Cadena)
    for k, v in base.__dict__.items():
        setattr(c, k, v.copy() if isinstance(v, np.ndarray) else v)
    return c


def _preparar_ils(I, constructor):
    """Construye el arranque común (RACER[g50] + VND original) y una _Cadena base con caché lista."""
    import cvrplab as C
    from cvrplab import config as cfg
    from cvrplab.ils import _Cadena, _ORDEN, _ancho
    from cvrplab.utils import _as_D, _knn_por_bloques
    from cvrplab.vnd import vnd_fast

    D = _as_D(I["D"])
    dem = np.ascontiguousarray(I["demand"], dtype=np.int64)
    dem_f = np.ascontiguousarray(dem, dtype=np.float64)
    Q = float(I["capacity"])
    n = D.shape[0]
    s0 = C.construir(constructor, I, 0)["min_coste"][1]
    gk_vnd = cfg.VND_GRANULAR_K if n >= cfg.GRANULAR_DESDE else None
    s0, _, _ = vnd_fast(s0, D, dem_f, Q, order=tuple(int(o) for o in _ORDEN),
                        mode="original", granular_k=gk_vnd)

    gk_ils = cfg.VND_GRANULAR_K if n >= cfg.ILS_GRANULAR_DESDE else None
    use_nn = gk_ils is not None
    nn_v = _knn_por_bloques(D, gk_ils, excluir_deposito=True) if use_nn else np.zeros((1, 1), np.int64)
    kv = nn_v.shape[1] if use_nn else 0
    nn_r = _knn_por_bloques(D, min(n - 2, 60), excluir_deposito=True)
    k_rec = min(30 if n >= cfg.ILS_KREC_DESDE else 0, nn_r.shape[1])
    W = _ancho(dem, Q)
    R0 = len(s0)
    extra = max(3, R0 // 10)
    base = _Cadena(s0, D, dem_f, Q, W, extra, use_nn, nn_v, kv, np.inf)
    ae = base.coste / max(1, n - 1 + R0)
    T_const = 0.05 * ae                 # T0 = Tf: recocido independiente del reloj -> trayectoria exacta
    return dict(D=D, dem_f=dem_f, Q=Q, nn_r=nn_r, k_rec=k_rec, use_nn=use_nn, nn_v=nn_v, kv=kv,
                base=base, max_r=base.rt.shape[0], T_const=T_const, ordv=_ORDEN.copy())


def _correr_ils_lote(prep, n_cadenas, iter_por_cadena, semillas):
    """Ejecuta `n_cadenas` cadenas en paralelo. `iter_por_cadena` es un entero (igual para todas) o una lista
    con las iteraciones de cada cadena (para repartir el resto cuando N no es divisible entre H)."""
    from cvrplab.config import INF
    from cvrplab.ils import _ils_cadena

    if isinstance(iter_por_cadena, (list, tuple)):
        iters = [int(x) for x in iter_por_cadena]
        if len(iters) != n_cadenas:
            raise ValueError(f"{n_cadenas} cadenas pero {len(iters)} cupos de iteraciones")
    else:
        iters = [int(iter_por_cadena)] * n_cadenas

    cadenas = [_clonar_cadena(prep["base"]) for _ in range(n_cadenas)]

    def worker(k):
        c = cadenas[k]
        return _ils_cadena(
            c.rt, c.ln, c.ld, c.route_of, c.alive, c.st_in, c.st_pr, c.k_i, c.k_v, c.nmov, c.dirty,
            c.counts, c.mejor_rt, c.mejor_ln, c.mejor_alive, prep["D"], prep["dem_f"], prep["Q"],
            prep["nn_r"], prep["nn_r"], prep["k_rec"], prep["use_nn"], prep["nn_v"], prep["kv"],
            c.coste, c.mejor_coste, prep["T_const"], prep["T_const"], 0.0, 1.0, INF,
            int(iters[k]), 10.0, 10.0, 0.01, True, int(semillas[k]), int(prep["max_r"]),
            False, prep["ordv"], 12, -1.0, 0,
        )

    t0 = time.perf_counter()
    if n_cadenas == 1:
        res = [worker(0)]
    else:
        with ThreadPoolExecutor(max_workers=n_cadenas) as ex:
            res = list(ex.map(worker, range(n_cadenas)))
    el = time.perf_counter() - t0
    it_tot = int(sum(r[0] for r in res))
    mejor = float(min(r[2] for r in res))
    acept = int(sum(r[3] for r in res))
    return el, it_tot, mejor, acept


def ejecutar(etiqueta, hilos_lista, reps, repo_dir, salida):
    sys.path.insert(0, os.path.join(repo_dir, "src"))
    import numba
    import cvrplab as C
    from cvrplab.banco import entorno
    from cvrplab.lazy import reduce_routes_lazy

    data_dir = os.path.join(repo_dir, "instances")
    C.configurar(hilos=1, float32=True, data_dir=data_dir)
    max_numba = numba.config.NUMBA_NUM_THREADS
    hw = _info_hardware()

    print(f"=== Benchmark [{etiqueta}] | host: {hw.get('hostname')} | "
          f"CPU: {hw['cpu_modelo'] or hw['procesador']} "
          f"({hw['cpu_fisicos']} físicos / {hw['cpu_logicos']} lógicos) | "
          f"cuota: {hw.get('cuota_cpu_cores')} CPU / {hw.get('memoria_max_gib')} GiB | "
          f"Numba max={max_numba} | hilos={hilos_lista} | reps={reps}", flush=True)

    # Precalentamiento fuera de medida (RACER exhaustivo, RACERg50, VND e _ils_cadena)
    print("  Precalentando Numba ...", flush=True)
    t_warm = time.perf_counter()
    I0 = C.get_instance("X-n101-k25")
    reduce_routes_lazy(I0["D"], I0["demand"], I0["capacity"], track_best_cost=True)
    reduce_routes_lazy(I0["D"], I0["demand"], I0["capacity"], granular_k=50, track_best_cost=True)
    p0 = _preparar_ils(I0, "RACER")
    _correr_ils_lote(p0, 1, 20, [1])
    print(f"  Precalentamiento listo ({time.perf_counter() - t_warm:.1f} s)\n", flush=True)

    # ---------------- 1. Constructor RACER / RACERg50
    res_racer = []
    print("--- 1. Constructor RACER / RACERg50 (paralelismo Numba prange) ---", flush=True)
    for inst_nm, gk in CASOS_RACER:
        I = C.get_instance(inst_nm)
        cons = "RACER" if gk is None else f"RACERg{gk}"
        for h in hilos_lista:
            h_eff = min(int(h), max_numba)
            numba.set_num_threads(h_eff)
            ts = []
            coste = None
            evals = None
            for _ in range(reps):
                t0 = time.perf_counter()
                _, _, inf = reduce_routes_lazy(I["D"], I["demand"], I["capacity"], granular_k=gk, track_best_cost=True)
                ts.append(time.perf_counter() - t0)
                coste = float(inf["best_cost_solution"][0])
                evals = int(inf["n_evals"])
            med = float(np.median(ts))
            fila = dict(instancia=inst_nm, constructor=cons, hilos=int(h), hilos_numba=h_eff,
                        tiempo_med_s=round(med, 4), tiempos_s=[round(x, 4) for x in ts],
                        coste_check=coste, evals=evals)
            res_racer.append(fila)
            print(f"  {inst_nm:<14} {cons:<9} {h:>2}h | mediana {med:7.3f} s  (reps: {[round(x, 3) for x in ts]})",
                  flush=True)

    # ---------------- 2. ILS iteraciones totales fijas (escalado fuerte)
    numba.set_num_threads(1)   # la VNDi interna corre en serie; el paralelismo es por cadenas (ThreadPoolExecutor)
    res_ils = []
    print("\n--- 2. ILS iteraciones totales fijas N (repartidas entre H cadenas en paralelo) ---", flush=True)
    preps_cache = {}
    for inst_nm, cons, n_tot in CASOS_ILS_FUERTE:
        I = C.get_instance(inst_nm)
        prep = _preparar_ils(I, cons)
        preps_cache[(inst_nm, cons)] = prep
        for h in hilos_lista:
            base_h, resto = divmod(n_tot, h)
            iters_h = [base_h + (1 if k < resto else 0) for k in range(h)]
            ipc = base_h if resto == 0 else round(n_tot / h, 2)
            sems = [1000 + k for k in range(h)]
            ts = []
            coste_chk = None
            acept_chk = None
            for _ in range(reps):
                el, it_tot, mc, ac = _correr_ils_lote(prep, h, iters_h, sems)
                assert it_tot == n_tot, f"esperadas {n_tot}, hechas {it_tot}"
                ts.append(el)
                coste_chk, acept_chk = mc, ac
            med = float(np.median(ts))
            it_s = n_tot / med
            fila = dict(instancia=inst_nm, n=len(I["demand"]) - 1, constructor=cons, hilos=int(h),
                        iter_totales=int(n_tot), iter_por_hilo=ipc,
                        iter_por_hilo_min=min(iters_h), iter_por_hilo_max=max(iters_h),
                        tiempo_med_s=round(med, 4), tiempos_s=[round(x, 4) for x in ts],
                        it_s_total=round(it_s, 1), coste_check=round(coste_chk, 2),
                        acept_check=acept_chk)
            res_ils.append(fila)
            reparto = f"{ipc}" if resto == 0 else f"{min(iters_h)}-{max(iters_h)}"
            print(f"  {inst_nm:<14} N={n_tot:>4} ({h:>2}×{reparto:<7}) | mediana {med:7.3f} s | "
                  f"{it_s:8.1f} it/s | check={coste_chk:.0f}/{acept_chk}", flush=True)

    # ---------------- 3. Escalado débil / throughput de campaña (M iteraciones idénticas por hilo)
    res_debil = []
    inst_d, cons_d, m_hilo = CASO_ILS_DEBIL
    prep_d = preps_cache.get((inst_d, cons_d)) or _preparar_ils(C.get_instance(inst_d), cons_d)
    print(f"\n--- 3. Throughput de campaña ({inst_d}: {m_hilo} iteraciones IDÉNTICAS por hilo a la vez) ---", flush=True)
    for h in hilos_lista:
        sems = [42] * h          # misma semilla en cada hilo -> carga idéntica, cero desequilibrio
        ts = []
        coste_chk = None
        for _ in range(reps):
            el, it_tot, mc, _ = _correr_ils_lote(prep_d, h, m_hilo, sems)
            assert it_tot == h * m_hilo
            ts.append(el)
            coste_chk = mc
        med = float(np.median(ts))
        it_s_tot = (h * m_hilo) / med
        fila = dict(instancia=inst_d, hilos=int(h), iter_por_hilo=int(m_hilo), iter_totales=int(h * m_hilo),
                    tiempo_med_s=round(med, 4), tiempos_s=[round(x, 4) for x in ts],
                    it_s_total=round(it_s_tot, 1), it_s_por_hilo=round(m_hilo / med, 1),
                    coste_check=round(coste_chk, 2))
        res_debil.append(fila)
        print(f"  {inst_d:<14} {h:>2}×{m_hilo:<3} = {h * m_hilo:>4} it | mediana {med:7.3f} s | "
              f"total {it_s_tot:7.1f} it/s ({m_hilo / med:5.1f} it/s/hilo)", flush=True)

    paquete = dict(
        etiqueta=etiqueta,
        fecha=datetime.datetime.now().isoformat(timespec="seconds"),
        hardware=hw,
        entorno=entorno(),
        hilos=hilos_lista,
        reps=reps,
        racer=res_racer,
        ils_fuerte=res_ils,
        ils_debil=res_debil,
    )
    if salida:
        os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
        with open(salida, "w", encoding="utf-8") as fh:
            json.dump(paquete, fh, indent=2, ensure_ascii=False)
        print(f"\n-> Guardado en {os.path.abspath(salida)}", flush=True)
    return paquete


def comparar(rutas):
    """Imprime tabla comparativa combinando 2 o más ficheros JSON generados por este script."""
    datos = [json.load(open(r, encoding="utf-8")) for r in rutas]
    cols = sorted([(d["etiqueta"], h) for d in datos for h in d["hilos"]], key=lambda x: (x[1], x[0]))
    cab = [f"{e}-{h}h" for e, h in cols]

    print("=== Máquinas ===")
    for d in datos:
        hw = d["hardware"]
        print(f"  {d['etiqueta']}: {hw.get('cpu_modelo') or hw.get('procesador')} | "
              f"{hw.get('cpu_fisicos')} físicos / {hw.get('cpu_logicos')} lógicos | "
              f"RAM host {hw.get('ram_gb')} GB | cuota {hw.get('cuota_cpu_cores')} CPU / "
              f"{hw.get('memoria_max_gib')} GiB | host {hw.get('hostname')} | "
              f"{hw.get('sistema')} | commit {d['entorno'].get('git_commit')}")

    def _tabla(titulo, clave, clave_fila, val="tiempo_med_s", sufijo="s"):
        print(f"\n=== {titulo} ({sufijo}) ===")
        mapa = {}
        orden_filas = []
        checks = {}
        for d in datos:
            for r in d[clave]:
                k = clave_fila(r)
                if k not in orden_filas:
                    orden_filas.append(k)
                mapa[(k, d["etiqueta"], r["hilos"])] = r[val]
                if "coste_check" in r:
                    checks.setdefault((k, r["hilos"]), set()).add(r["coste_check"])
        print("| Caso | " + " | ".join(cab) + " |")
        print("|---|" + "|".join(["---:"] * len(cab)) + "|")
        for k in orden_filas:
            celdas = []
            for e, h in cols:
                v = mapa.get((k, e, h))
                celdas.append("—" if v is None else f"{v:.3f}" if val == "tiempo_med_s" else f"{v:.1f}")
            print(f"| {k} | " + " | ".join(celdas) + " |")
        # Verificar identidad determinista entre máquinas al mismo nº de hilos
        diffs = [kh for kh, vals in checks.items() if len(vals) > 1]
        if diffs:
            print(f"  AVISO: coste_check distinto entre máquinas en {diffs}")
        elif checks:
            print("  Verificación determinista OK: mismo coste_check entre máquinas para igual nº de hilos.")

    _tabla("1. Constructor RACER / RACERg50 — tiempo mediano", "racer",
           lambda r: f"{r['instancia']} ({r['constructor']})", "tiempo_med_s", "s")
    _tabla("2. ILS trabajo fijo N — tiempo mediano para completar N iteraciones", "ils_fuerte",
           lambda r: f"{r['instancia']} (N={r['iter_totales']})", "tiempo_med_s", "s")
    _tabla("2b. ILS trabajo fijo N — throughput total", "ils_fuerte",
           lambda r: f"{r['instancia']} (N={r['iter_totales']})", "it_s_total", "it/s")
    _tabla("3. Throughput de campaña (160 it idénticas/hilo) — throughput total", "ils_debil",
           lambda r: f"{r['instancia']} (160 it/hilo)", "it_s_total", "it/s")


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=None, help="ruta a la raíz de cvrp-lab")
    ap.add_argument("--etiqueta", default=platform.node() or "maquina", help="nombre corto (p. ej. laptop, cloud)")
    ap.add_argument("--hilos", nargs="+", type=int, default=[1, 4, 6, 12],
                    help="cantidades de hilos a medir (p. ej. 1 4 6 12 o 1 8 16)")
    ap.add_argument("--reps", type=int, default=3, help="repeticiones por configuración (se informa la mediana)")
    ap.add_argument("--salida", default=None, help="fichero JSON de salida")
    ap.add_argument("--comparar", nargs="+", metavar="JSON", help="comparar 2 o más JSON ya generados")
    a = ap.parse_args()
    if a.comparar:
        comparar(a.comparar)
        return
    repo = _detectar_repo(a.repo)
    salida = a.salida or f"bench_{a.etiqueta}.json"
    ejecutar(a.etiqueta, a.hilos, a.reps, repo, salida)


if __name__ == "__main__":
    main()
