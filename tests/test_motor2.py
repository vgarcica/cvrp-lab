# -*- coding: utf-8 -*-
"""Pruebas de correctitud, fuzzing de Δ y plazos del motor v2 (Fase 1 / T3)."""
import os
import numpy as np
import pytest

import cvrplab as C
from cvrplab import motor2
from cvrplab.instances import check_solution, routes_cost
from cvrplab.utils import _knn_por_bloques

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "instances")


def _instancia_aleatoria(n, Q, seed, float32=False):
    rng = np.random.default_rng(seed)
    xy = rng.integers(0, 500, size=(n + 1, 2)).astype(np.float64)
    diff = xy[:, None, :] - xy[None, :, :]
    D = np.floor(np.sqrt((diff ** 2).sum(-1)) + 0.5)
    np.fill_diagonal(D, 0.0)
    if float32:
        D = D.astype(np.float32)
    dem = np.zeros(n + 1, dtype=np.float64)
    dem[1:] = rng.integers(1, max(2, Q // 3), size=n)
    return D, dem, float(Q)


def _sol_aleatoria(n, dem, Q, seed):
    rng = np.random.default_rng(seed)
    perm = rng.permutation(np.arange(1, n + 1))
    rutas, cur, ld = [], [], 0.0
    for u in perm:
        if cur and ld + dem[u] > Q:
            rutas.append([0] + cur + [0])
            cur, ld = [int(u)], float(dem[u])
        else:
            cur.append(int(u))
            ld += float(dem[u])
    if cur:
        rutas.append([0] + cur + [0])
    return rutas


def _assert_invariantes(est, D, dem, Q):
    sol = est.rutas(mejor=False)
    ok, err = check_solution(sol, dem, Q)
    assert ok, f"Solución infactible: {err}"
    n = D.shape[0]
    vistos = set()
    coste_sum = 0.0
    for r in range(est.Rt):
        if not est.alive[r]:
            assert est.head[r] == 0 and est.tail[r] == 0 and est.r_len[r] == 0
            assert abs(est.r_load[r]) < 1e-9 and abs(est.r_cost[r]) < 1e-9
            continue
        u = int(est.head[r])
        assert u > 0 and est.prv[u] == 0
        seq = []
        ld = 0.0
        prev_u = 0
        while u != 0:
            assert est.route_of[u] == r
            assert est.prv[u] == prev_u
            assert u not in vistos
            vistos.add(u)
            seq.append(u)
            ld += float(dem[u])
            prev_u = u
            u = int(est.nxt[u])
        assert prev_u == int(est.tail[r])
        assert len(seq) == int(est.r_len[r])
        assert abs(ld - float(est.r_load[r])) < 1e-6
        assert ld <= Q + 1e-6
        c_ex = float(routes_cost([[0] + seq + [0]], D))
        assert abs(c_ex - float(est.r_cost[r])) < 1e-5, f"r_cost {est.r_cost[r]} vs exact {c_ex}"
        coste_sum += c_ex
    assert len(vistos) == n - 1
    assert abs(coste_sum - float(routes_cost(sol, D))) < 1e-5


@pytest.mark.parametrize("float32", [False, True])
def test_delta_fuzzing_evaluador_y_aplicacion(float32):
    """Verifica que todo movimiento elegido por _eval_best_for_u y aplicado por _apply_move
    coincide en Δ (< 1e-5) con el recálculo exacto y mantiene todos los invariantes."""
    vistos_tipos = set()
    for seed in range(12):
        n = 35 if seed < 8 else 55
        Q = 18 if seed % 2 == 0 else 45
        D, dem, Q = _instancia_aleatoria(n, Q, seed=100 + seed, float32=float32)
        sol0 = _sol_aleatoria(n, dem, Q, seed=200 + seed)
        nn = _knn_por_bloques(D, min(30, n - 1), excluir_deposito=True)
        est = motor2._EstadoV2(sol0, D, dem, Q, extra=4)
        _assert_invariantes(est, D, dem, Q)

        q_up = np.zeros(est.n, np.float64)
        pos = np.zeros(est.n, np.int64)
        cum_dirty = np.ones(est.Rt, np.bool_)
        q_buf = np.empty(est.n + 2, np.int64)
        in_q = np.zeros(est.n, np.bool_)
        z1 = np.zeros(1, np.int64)
        zf = np.zeros(1, np.float64)
        zb = np.zeros(1, np.bool_)

        for _ in range(3):
            for u in range(1, est.n):
                bd, bt, bv, bf = motor2._eval_best_for_u(
                    u, nn, nn.shape[1], est.head, est.tail, est.nxt, est.prv,
                    est.route_of, est.r_len, est.r_load, q_up, pos, cum_dirty, D, dem, Q, True
                )
                if bt == motor2._MOV_NONE:
                    continue
                vistos_tipos.add(int(bt))
                c_antes = float(routes_cost(est.rutas(mejor=False), D))
                motor2._apply_move(
                    bt, u, bv, bf, est.head, est.tail, est.nxt, est.prv,
                    est.route_of, est.r_len, est.r_load, est.r_cost, est.alive,
                    q_up, pos, cum_dirty, D, dem,
                    0, z1, z1, z1, z1, zf, zf, zb, z1, 0, 0, q_buf, 0, est.n + 2, in_q
                )
                in_q[:] = False
                _assert_invariantes(est, D, dem, Q)
                c_desp = float(routes_cost(est.rutas(mejor=False), D))
                delta_real = c_desp - c_antes
                assert abs(delta_real - bd) < 1e-4, (
                    f"Discrepancia Δ en mov={bt} (flag={bf}, seed={seed}): pred={bd}, real={delta_real}"
                )
                assert delta_real < -1e-9
    # Comprobar que se ejercitaron múltiples familias de operadores
    assert len(vistos_tipos) >= 6, f"Pocos tipos de movimiento ejercitados: {vistos_tipos}"


def test_delta_todos_los_13_codigos_forzados():
    """Fuerza explícitamente movimientos aleatorios factibles de los 13 códigos para cubrir casos borde."""
    rng = np.random.default_rng(777)
    probados = set()
    for seed in range(25):
        n = 28
        Q = 22
        D, dem, Q = _instancia_aleatoria(n, Q, seed=500 + seed, float32=False)
        sol0 = _sol_aleatoria(n, dem, Q, seed=600 + seed)
        est = motor2._EstadoV2(sol0, D, dem, Q, extra=4)
        q_up = np.zeros(est.n, np.float64)
        pos = np.zeros(est.n, np.int64)
        cum_dirty = np.ones(est.Rt, np.bool_)
        q_buf = np.empty(est.n + 2, np.int64)
        in_q = np.zeros(est.n, np.bool_)
        z1 = np.zeros(1, np.int64)
        zf = np.zeros(1, np.float64)
        zb = np.zeros(1, np.bool_)

        for mov_t in range(1, 14):
            for _ in range(40):
                u = int(rng.integers(1, est.n))
                v = int(rng.integers(1, est.n))
                if u == v:
                    continue
                ru, rv = int(est.route_of[u]), int(est.route_of[v])
                pu, su = int(est.prv[u]), int(est.nxt[u])
                pv, sv = int(est.prv[v]), int(est.nxt[v])
                same_r = (ru == rv)
                flag = 0
                ok_m = False
                if mov_t == motor2._MOV_REL1_AFTER:
                    ok_m = (v != pu) and (same_r or est.r_load[rv] + dem[u] <= Q)
                elif mov_t == motor2._MOV_REL1_BEFORE:
                    ok_m = (v != su) and (same_r or est.r_load[rv] + dem[u] <= Q)
                elif mov_t == motor2._MOV_REL2_AFTER:
                    u2 = su
                    flag = int(rng.integers(0, 2))
                    ok_m = (u2 != 0 and v != u2 and v != pu and
                            (same_r or est.r_load[rv] + dem[u] + dem[u2] <= Q))
                elif mov_t == motor2._MOV_REL2_BEFORE:
                    u2 = su
                    flag = int(rng.integers(0, 2))
                    ok_m = (u2 != 0 and v != u2 and v != int(est.nxt[u2]) and
                            (same_r or est.r_load[rv] + dem[u] + dem[u2] <= Q))
                elif mov_t == motor2._MOV_SWAP11:
                    ok_m = same_r or (est.r_load[ru] - dem[u] + dem[v] <= Q and
                                      est.r_load[rv] - dem[v] + dem[u] <= Q)
                elif mov_t == motor2._MOV_SWAP21:
                    u2 = su
                    flag = int(rng.integers(0, 2))
                    ok_m = ((not same_r) and u2 != 0 and
                            est.r_load[ru] - dem[u] - dem[u2] + dem[v] <= Q and
                            est.r_load[rv] - dem[v] + dem[u] + dem[u2] <= Q)
                elif mov_t == motor2._MOV_SWAP22:
                    u2, v2 = su, sv
                    flag = int(rng.integers(0, 4))
                    ok_m = ((not same_r) and u2 != 0 and v2 != 0 and
                            est.r_load[ru] - dem[u] - dem[u2] + dem[v] + dem[v2] <= Q and
                            est.r_load[rv] - dem[v] - dem[v2] + dem[u] + dem[u2] <= Q)
                elif mov_t in (motor2._MOV_2OPT_AFTER, motor2._MOV_2OPT_BEFORE):
                    if same_r:
                        motor2._ensure_cum(ru, est.head, est.nxt, dem, q_up, pos, cum_dirty)
                        ok_m = abs(int(pos[u]) - int(pos[v])) >= 2
                elif mov_t in (motor2._MOV_TAIL_AA, motor2._MOV_TAIL_AB,
                               motor2._MOV_SPLIT_AA, motor2._MOV_SPLIT_BB):
                    if not same_r:
                        motor2._ensure_cum(ru, est.head, est.nxt, dem, q_up, pos, cum_dirty)
                        motor2._ensure_cum(rv, est.head, est.nxt, dem, q_up, pos, cum_dirty)
                        lu1, lu2 = q_up[u], est.r_load[ru] - q_up[u]
                        lv1, lv2 = q_up[v], est.r_load[rv] - q_up[v]
                        if mov_t == motor2._MOV_TAIL_AA:
                            ok_m = (not (su == 0 and sv == 0)) and lu1 + lv2 <= Q and lv1 + lu2 <= Q
                        elif mov_t == motor2._MOV_TAIL_AB:
                            lv1b, lv2b = lv1 - dem[v], est.r_load[rv] - (lv1 - dem[v])
                            ok_m = lu1 + lv2b <= Q and lv1b + lu2 <= Q
                        elif mov_t == motor2._MOV_SPLIT_AA:
                            ok_m = lu1 + lv1 <= Q and lu2 + lv2 <= Q
                        elif mov_t == motor2._MOV_SPLIT_BB:
                            lu1b, lu2b = lu1 - dem[u], est.r_load[ru] - (lu1 - dem[u])
                            lv1b, lv2b = lv1 - dem[v], est.r_load[rv] - (lv1 - dem[v])
                            ok_m = lu1b + lv1b <= Q and lu2b + lv2b <= Q
                if ok_m:
                    motor2._apply_move(
                        mov_t, u, v, flag, est.head, est.tail, est.nxt, est.prv,
                        est.route_of, est.r_len, est.r_load, est.r_cost, est.alive,
                        q_up, pos, cum_dirty, D, dem,
                        0, z1, z1, z1, z1, zf, zf, zb, z1, 0, 0, q_buf, 0, est.n + 2, in_q
                    )
                    in_q[:] = False
                    _assert_invariantes(est, D, dem, Q)
                    probados.add(mov_t)
                    break
    assert probados == set(range(1, 14)), f"Faltaron códigos por probar: {set(range(1, 14)) - probados}"


def test_restore_touched_bit_a_bit():
    """Verifica que _restore_touched revierte exactamente todas las mutaciones de una iteración."""
    D, dem, Q = _instancia_aleatoria(50, 25, seed=901, float32=False)
    sol0 = _sol_aleatoria(50, dem, Q, seed=902)
    nn = _knn_por_bloques(D, 25, excluir_deposito=True)
    est = motor2._EstadoV2(sol0, D, dem, Q, extra=6)
    snap = (est.head.copy(), est.tail.copy(), est.nxt.copy(), est.prv.copy(),
            est.route_of.copy(), est.r_len.copy(), est.r_load.copy(), est.r_cost.copy(), est.alive.copy())

    q_up = np.zeros(est.n, np.float64)
    pos = np.zeros(est.n, np.int64)
    cum_dirty = np.ones(est.Rt, np.bool_)
    in_touched = np.zeros(est.Rt, np.int64)
    t_routes = np.empty(est.Rt, np.int64)
    t_off = np.empty(est.Rt, np.int64)
    t_len = np.empty(est.Rt, np.int64)
    t_load = np.empty(est.Rt, np.float64)
    t_cost = np.empty(est.Rt, np.float64)
    t_alive = np.empty(est.Rt, np.bool_)
    bak_nodes = np.empty(est.n + 8, np.int64)
    q_buf = np.empty(est.n + 2, np.int64)
    in_q = np.zeros(est.n, np.bool_)

    for stamp in range(1, 10):
        q_tail = 0
        for u in range(1, est.n):
            q_tail = motor2._push_q(u, q_buf, q_tail, est.n + 2, in_q)
        n_touched, bak_pos, movs = motor2._ls_v2_core(
            est.head, est.tail, est.nxt, est.prv, est.route_of,
            est.r_len, est.r_load, est.r_cost, est.alive,
            q_up, pos, cum_dirty, nn, 25, D, dem, Q, True,
            q_buf, 0, q_tail, est.n + 2, in_q,
            stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
            bak_nodes, 0, 0, 1e300, 50
        )
        assert movs > 0 and n_touched > 0
        motor2._restore_touched(
            n_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive, bak_nodes,
            est.head, est.tail, est.nxt, est.prv, est.route_of,
            est.r_len, est.r_load, est.r_cost, est.alive, cum_dirty
        )
        assert np.array_equal(est.head, snap[0])
        assert np.array_equal(est.tail, snap[1])
        assert np.array_equal(est.nxt, snap[2])
        assert np.array_equal(est.prv, snap[3])
        assert np.array_equal(est.route_of, snap[4])
        assert np.array_equal(est.r_len, snap[5])
        assert np.allclose(est.r_load, snap[6])
        assert np.allclose(est.r_cost, snap[7])
        assert np.array_equal(est.alive, snap[8])


def test_resolver_ls2_ils2_y_ep_ils2_plazos():
    """Integración completa de LS2, ILS2 y EP-ILS2 vía resolver() con comprobación de plazos."""
    C.configurar(data_dir=DATOS, hilos=1)
    I = C.get_instance("X-n101-k25")

    # Precalentar caché numba de motor2 antes de comprobar el plazo
    C.resolver("RACERg50+ILS2", I, rep=0, tiempo=0.1)

    r0 = C.resolver("RACERg50+LS2", I, rep=0)
    c0, s0 = r0["min_coste"]
    assert check_solution(s0, I["demand"], I["capacity"])[0]
    assert c0 <= r0["info"]["coste_constructor"] + 1e-9

    r1 = C.resolver("RACERg50+ILS2", I, rep=0, tiempo=2.0)
    c1, s1 = r1["min_coste"]
    assert check_solution(s1, I["demand"], I["capacity"])[0]
    assert r1["tiempo"] < 2.5
    assert r1["info"]["ils"]["iteraciones"] > 0
    assert c1 <= c0 + 1e-6

    r2 = C.resolver("RACERg50+EP-ILS2", I, rep=0, tiempo=2.0)
    c2, s2 = r2["min_coste"]
    assert check_solution(s2, I["demand"], I["capacity"])[0]
    assert r2["tiempo"] < 2.5
    assert r2["info"]["ils"]["iteraciones"] > 0
