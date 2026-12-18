# -*- coding: utf-8 -*-
"""Rivales externos y planificador de campañas. Las pruebas que ejecutan un rival se saltan si no está
compilado (bash scripts/rivales/compilar_rivales.sh)."""
import json
import os

import numpy as np
import pytest

import cvrplab as C
from cvrplab import campana, rivales
from cvrplab.resolver import RIVALES, analizar_metodo, es_determinista, necesita_tiempo

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "instances")
EXTERNOS = ["HGS-CVRP", "FILO", "FILO2", "AILS-II"]


@pytest.fixture(scope="module")
def inst():
    C.configurar(data_dir=DATOS)
    return C.get_instance("X-n101-k25")


def test_registrados():
    for m in EXTERNOS:
        a = analizar_metodo(m)
        assert a["rival"] and RIVALES[m] == "externo"
        assert necesita_tiempo(m) and not es_determinista(m)


def test_ordenes(tmp_path):
    vrp = os.path.join(DATOS, "X-n101-k25.vrp")
    o, _ = rivales._comando("AILS-II", vrp, 12.5, 3, str(tmp_path))
    assert "-best" not in o, "con -best AILS-II para al alcanzar la BKS"
    assert o[o.index("-seed") + 1] == "3" and o[o.index("-limit") + 1] == "12.500"
    o, _ = rivales._comando("FILO2", vrp, 12.5, 3, str(tmp_path))
    assert o[o.index("--optimization-seconds") + 1] == "12"
    o, _ = rivales._comando("FILO", vrp, 0.2, 3, str(tmp_path))
    assert o[o.index("--time") + 1] == "1"
    o, _ = rivales._comando("HGS-CVRP", vrp, 7, 4, str(tmp_path))
    assert o[o.index("-t") + 1] == "7.000" and o[o.index("-seed") + 1] == "4" and o[o.index("-round") + 1] == "1"


@pytest.mark.parametrize("nombre", EXTERNOS)
def test_rival_ejecuta_y_valida(nombre, inst):
    if not rivales.disponible(nombre):
        pytest.skip(f"{nombre} no compilado")
    r = C.resolver(nombre, inst, rep=0, tiempo=2)
    c, s = r["min_coste"]
    ok, err = C.check_solution(s, inst["demand"], inst["capacity"])
    assert ok, err
    assert np.isclose(c, C.routes_cost(s, inst["D"]))
    assert 100 * (c / inst["bks"] - 1) < 5.0
    assert r["traza"] and all(np.diff([x["coste"] for x in r["traza"]]) < 0)
    assert r["tiempo"] < 2 + 5                     # AILS-II: arranque de la JVM y segundos enteros
    assert not r["info"]["avisos"], r["info"]["avisos"]


def test_limites():
    assert campana.limite(500, {"regla": "dimacs"}) == pytest.approx(1200)
    assert campana.limite(500, {"s_100": 60}) == pytest.approx(300)
    assert campana.limite(5000, {"s_100": 60, "max_s": 1800}) == pytest.approx(1800)
    assert campana.limite(100, {"tiempo_s": 10}) == 10


def test_trabajos_y_conjuntos(tmp_path):
    X = campana.instancias_de("X", DATOS)
    assert len(X) >= 22 and X[0] == "X-n101-k25"
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps(dict(instancias=["X-n101-k25", "X-n106-k14"], semillas=2,
                                   metodos=["RACER", "RACER+EP-ILS-RVNDi", "HGS-CVRP"],
                                   tiempo={"tiempo_s": 5}, paralelo=1)), encoding="utf-8")
    c = campana.leer_config(str(cfg), DATOS)
    ts = campana.trabajos(c, DATOS)
    # RACER (determinista) sólo con la primera semilla; los otros dos con las dos
    assert len(ts) == 2 * 1 + 2 * 2 * 2
    assert ts[0]["instancia"] == "X-n106-k14"      # de mayor a menor n
    assert len({campana.id_trabajo(t) for t in ts}) == len(ts)


def test_variantes_en_campana(tmp_path):
    cfg = tmp_path / "c.json"
    variante = {"nombre": "V_ILS_SISR", "metodo": "RACER+EP-ILS-RVNDi",
                "mejora": {"ils_kw": {"orden_vnd": [-1] * 12}}}
    cfg.write_text(json.dumps(dict(instancias=["X-n101-k25"], semillas=2,
                                   metodos=["RACER", variante], tiempo={"tiempo_s": 5}, paralelo=1)),
                   encoding="utf-8")
    c = campana.leer_config(str(cfg), DATOS)
    ts = campana.trabajos(c, DATOS)
    assert len(ts) == 3                                  # RACER (determinista) + variante × 2 semillas
    t = [x for x in ts if x["metodo"] == "V_ILS_SISR"][0]
    assert t["metodo_base"] == "RACER+EP-ILS-RVNDi"
    assert t["mejora_extra"] == {"ils_kw": {"orden_vnd": [-1] * 12}}
    assert "V_ILS_SISR" in campana.id_trabajo(t)
    with pytest.raises(ValueError):
        campana._metodos({"metodos": ["RACER", {"nombre": "RACER", "metodo": "RACER"}]})


def test_agregar(tmp_path):
    d = tmp_path / "R"
    (d / "trabajos").mkdir(parents=True)
    for m, cst in (("A", 101.0), ("B", 102.0)):
        for s in (0, 1):
            r = dict(instancia="I1", n=10, metodo=m, semilla=s, limite=5.0, bks=100.0, coste=cst + s,
                     rutas=3, coste_min_rutas=cst + s, min_rutas=3, coste_en_limite=cst + s, tiempo=5.0,
                     traza=[(1.0, cst + 5), (4.0, cst + s)])
            (d / "trabajos" / f"I1__{m}__s{s}.json").write_text(json.dumps(r), encoding="utf-8")
    df = campana.agregar(str(d))
    assert len(df) == 4 and os.path.exists(d / "resumen.csv") and os.path.exists(d / "trazas.csv")
    g = df.groupby("Método")["Gap (mín. coste)"].mean()
    assert g["A"] == pytest.approx(1.5) and g["B"] == pytest.approx(2.5)


def test_nucleos_sin_hermanos():
    log, nf = os.cpu_count() or 1, campana.nucleos_fisicos()
    if log <= nf:
        pytest.skip("sin SMT")
    h = sorted(campana._hermanos(0) - {0})
    if not h:
        pytest.skip("topología no legible")
    with pytest.raises(ValueError):
        campana._nucleos([0, h[0]], 2)
    otro = next(k for k in range(log) if k not in campana._hermanos(0))
    assert campana._nucleos([0, otro], 2) == [0, otro]


def test_parse_cpu_list():
    assert campana.parse_cpu_list("0-2,4") == [0, 1, 2, 4]
    assert campana.parse_cpu_list("3,1,3") == [1, 3]
    with pytest.raises(ValueError):
        campana.parse_cpu_list("4-2")


def test_patrones_traza_notacion_cientifica():
    m1 = rivales._PATRON_TRAZA["FILO2"].search("  1.25  1000  1.4488e+05  84  0.12")
    assert m1 and float(m1.group(1)) == pytest.approx(144880.0)
    m2 = rivales._PATRON_INICIAL.search("routemin: obj = 9.40622e+05 routes = 631")
    assert m2 and float(m2.group(1)) == pytest.approx(940622.0)
    m3 = rivales._PATRON_TRAZA["FILO"].search("  50  50000  232931.0  281  1.5")
    assert m3 and float(m3.group(1)) == pytest.approx(232931.0)
    m4 = rivales._PATRON_TRAZA["AILS-II"].search("solution quality: 1.39111e5")
    assert m4 and float(m4.group(1)) == pytest.approx(139111.0)


def test_nucleos_auto_sin_hermanos():
    p = min(2, campana.nucleos_fisicos())
    ns = campana._nucleos("auto", p)
    assert len(ns) == p
    for i, a in enumerate(ns):
        for b in ns[i + 1:]:
            assert b not in campana._hermanos(a)
