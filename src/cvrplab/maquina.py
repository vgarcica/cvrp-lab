# -*- coding: utf-8 -*-
"""Huella de hardware de la máquina efectiva (cgroup incluido).

Sirve para impedir que una campaña interrumpida se reanude en otra máquina: mezclar
trabajos de CPUs, cuotas o RAM distintas invalida las tablas del artículo. La misma
huella se calcula en el panel HPC (PHP) y aquí (Python) para comparar sin ambigüedad.
"""
import hashlib
import json
import os
import platform
import socket
import time


def _leer(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _cpu_model():
    for ln in _leer("/proc/cpuinfo").splitlines():
        if ln.lower().startswith("model name"):
            return " ".join(ln.split(":", 1)[1].split())
    return ""


def _cuota_cpu():
    raw = _leer("/sys/fs/cgroup/cpu.max")
    if raw:
        p = raw.split()
        if len(p) >= 2 and p[0] != "max":
            try:
                return int(p[0]) / int(p[1]), raw
            except ValueError:
                pass
    q = _leer("/sys/fs/cgroup/cpu.cfs_quota_us")
    per = _leer("/sys/fs/cgroup/cpu.cfs_period_us")
    if q and per:
        try:
            if int(q) > 0:
                return int(q) / int(per), "cfs %s/%s" % (q, per)
        except ValueError:
            pass
    return None, raw


def _memoria_max():
    raw = _leer("/sys/fs/cgroup/memory.max")
    return int(raw) if raw.isdigit() else None


def _grupos_hermanos(permitidas):
    logical = len(permitidas)
    grupos = {}
    for c in permitidas:
        raw = _leer("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % int(c))
        sib = set()
        if raw:
            for parte in raw.split(","):
                parte = parte.strip()
                if "-" in parte:
                    a, b = (int(x) for x in parte.split("-", 1))
                    sib.update(range(a, b + 1))
                elif parte.isdigit():
                    sib.add(int(parte))
        if not sib:
            sib = {c}
        sib &= set(permitidas)
        grupos[tuple(sorted(sib))] = True
    return grupos


def huella(info):
    """SHA-1 estable entre Python y PHP de los campos que definen la máquina efectiva."""
    def n(x):
        return "none" if x is None else str(int(x))

    partes = [
        str(info.get("arch") or ""),
        str(info.get("cpu_model") or ""),
        n(info.get("logical_cpus")),
        n(info.get("physical_cores")),
        "1" if info.get("smt") else "0",
        n(info.get("threads_per_core")),
        "none" if info.get("quota_cpu_cores") is None else "%.3f" % float(info["quota_cpu_cores"]),
        n(info.get("memory_max_bytes")),
    ]
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()


def hardware_info():
    """Campos que definen la máquina efectiva (CPU, núcleos, SMT, cuota y RAM del cgroup)."""
    try:
        allowed = sorted(os.sched_getaffinity(0))
    except Exception:
        allowed = list(range(os.cpu_count() or 1))
    physical = None
    try:
        import psutil
        physical = psutil.cpu_count(logical=False)
    except Exception:
        pass
    grupos = _grupos_hermanos(allowed)
    threads = max((len(g) for g in grupos), default=1)
    quota, quota_raw = _cuota_cpu()
    info = {
        "hostname": socket.gethostname(),
        "cpu_model": _cpu_model(),
        "arch": platform.machine(),
        "logical_cpus": len(allowed),
        "physical_cores": physical,
        "smt": threads > 1,
        "threads_per_core": threads,
        "quota_cpu_cores": round(quota, 3) if quota is not None else None,
        "cpu_max": quota_raw,
        "memory_max_bytes": _memoria_max(),
        "allowed_cpus": allowed,
    }
    info["fingerprint"] = huella(info)
    return info


def leer_guardada(dir_c):
    try:
        data = json.load(open(os.path.join(dir_c, "maquina.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def guardar(dir_c, hw):
    path = os.path.join(dir_c, "maquina.json")
    if os.path.exists(path):
        return
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"guardado_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
                   "origen": "cvrp-lab", **hw}, fh, ensure_ascii=False, indent=1)


def _legacy_de_trabajo(dir_c):
    """Datos de hardware deducibles de un trabajo antiguo (antes de existir maquina.json)."""
    import glob
    files = sorted(glob.glob(os.path.join(dir_c, "trabajos", "*.json")))
    if not files:
        return None
    try:
        e = json.load(open(files[0], encoding="utf-8")).get("entorno") or {}
    except (OSError, ValueError):
        return None
    if not isinstance(e, dict):
        return None
    return {
        "hostname": e.get("hostname"),
        "cpu_model": e.get("cpu_model") or "",
        "arch": None,
        "logical_cpus": e.get("cpu_count"),
        "physical_cores": e.get("nucleos_fisicos"),
        "smt": e.get("smt"),
        "threads_per_core": e.get("hilos_por_nucleo"),
        "quota_cpu_cores": e.get("cuota_cpu_cores"),
        "memory_max_bytes": e.get("memoria_max_bytes"),
        "fingerprint": e.get("hardware_fingerprint"),
    }


def diferencias(guardada, actual):
    """Lista legible de diferencias entre la huella guardada y la máquina actual."""
    dif = []

    def cmp(campo, etiqueta, fmt=str):
        a, b = guardada.get(campo), actual.get(campo)
        if a is None or b is None:
            return
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and campo != "smt":
            igual = abs(float(a) - float(b)) < 0.01
        elif campo == "smt":
            igual = bool(a) == bool(b)
        else:
            igual = str(a).strip() == str(b).strip()
        if not igual:
            dif.append("%s: lanzamiento=%s actual=%s" % (etiqueta, fmt(a), fmt(b)))

    cmp("cpu_model", "CPU")
    cmp("logical_cpus", "CPUs lógicas")
    cmp("physical_cores", "núcleos físicos")
    cmp("smt", "SMT", lambda x: "sí" if x else "no")
    cmp("threads_per_core", "hilos/núcleo")
    cmp("quota_cpu_cores", "cuota CPU", lambda x: "%.2f" % float(x))
    cmp("memory_max_bytes", "RAM máxima", lambda x: "%.2f GiB" % (int(x) / 1073741824))
    cmp("arch", "arquitectura")
    return dif


def comprobar_y_guardar(dir_c, hw):
    """Bloquea la reanudación si la campaña existente se lanzó en otra máquina."""
    guardada = leer_guardada(dir_c)
    if guardada is None:
        legacy = _legacy_de_trabajo(dir_c)
        if legacy is not None:
            if legacy.get("fingerprint") == hw["fingerprint"]:
                guardar(dir_c, hw)
                return
            dif = diferencias(legacy, hw)
            if not dif and not legacy.get("cpu_model") and legacy.get("quota_cpu_cores") is None:
                raise RuntimeError(
                    "No se puede reanudar la campaña: el lanzamiento no guardó firma de hardware "
                    "suficiente para verificar que sea la misma máquina. Archiva esta carpeta y "
                    "lanza una campaña nueva.")
            if dif:
                raise RuntimeError(
                    "No se puede reanudar la campaña en esta máquina: el hardware es distinto ("
                    + "; ".join(dif) + "). Archiva esta carpeta y lanza una campaña nueva.")
            guardar(dir_c, hw)
            return
        guardar(dir_c, hw)
        return
    if guardada.get("fingerprint") and hw.get("fingerprint"):
        if guardada["fingerprint"] != hw["fingerprint"]:
            dif = diferencias(guardada, hw)
            detalle = "; ".join(dif) if dif else "huella de hardware distinta"
            raise RuntimeError(
                "No se puede reanudar la campaña en esta máquina: el hardware es distinto ("
                + detalle + "). Archiva esta carpeta y lanza una campaña nueva.")
        return
    dif = diferencias(guardada, hw)
    if dif:
        raise RuntimeError(
            "No se puede reanudar la campaña en esta máquina: el hardware es distinto ("
            + "; ".join(dif) + "). Archiva esta carpeta y lanza una campaña nueva.")
