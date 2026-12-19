# -*- coding: utf-8 -*-
"""Motor de búsqueda local v2 (Fase 1 / T3) + ILS rápido sin cachés O(R²) ni copias O(n).

Arquitectura inspirada en FILO2 (Accorsi & Vigo 2024) y AILS-II (Máximo, Cordeau & Nascimento 2024):
- Representación doblemente enlazada de rutas en arrays 1D contiguos O(n + Rt).
- Cargas acumuladas y posiciones perezosas por ruta (q_up, pos, cum_dirty; FILO2 §2.2.6).
- Búsqueda local granular por nodo en O(1) con cola de nodos activos (estilo SVC / don't-look):
  Relocate (1-0), Or-opt (2-0 directo/invertido), Swap (1-1), Swap (2-1), Swap (2-2),
  2-opt intra-ruta (ambos cortes) y 2-opt* inter-ruta (TAIL y SPLIT, con fusión automática de rutas).
- Deshacer O(nodos tocados) por copia de respaldo únicamente de las rutas modificadas en cada iteración.
- Reconstrucción granular con comprobación rápida de holgura O(1) por ruta y plazos estrictos (T1).
"""
import math
import time
from concurrent.futures import ThreadPoolExecutor

import numba
import numpy as np
from numba import njit

from . import config as cfg
from .config import INF
from .instances import routes_cost
from .utils import _as_D, _knn_por_bloques

# Códigos de movimiento devueltos por el evaluador granular por nodo
_MOV_NONE = 0
_MOV_REL1_AFTER = 1       # mover u tras v
_MOV_REL1_BEFORE = 2      # mover u antes de v
_MOV_REL2_AFTER = 3       # mover (u, u2) tras v (flag=0 directo, flag=1 invertido)
_MOV_REL2_BEFORE = 4      # mover (u, u2) antes de v (flag=0 directo, flag=1 invertido)
_MOV_SWAP11 = 5           # intercambiar u y v
_MOV_SWAP21 = 6           # intercambiar (u, u2) con v (inter-ruta; flag=0 directo, flag=1 invertido)
_MOV_SWAP22 = 7           # intercambiar (u, u2) con (v, v2) (inter-ruta; flag bits: bit0 rev_u, bit1 rev_v)
_MOV_2OPT_AFTER = 8       # 2-opt intra: invertir [nxt[a] .. b]
_MOV_2OPT_BEFORE = 9      # 2-opt intra: invertir [a .. prv[b]]
_MOV_TAIL_AA = 10         # 2-opt* TAIL: u -> nxt[v], v -> nxt[u]
_MOV_TAIL_AB = 11         # 2-opt* TAIL: u -> v, prv[v] -> nxt[u] (permite fusión u=tail, v=head)
_MOV_SPLIT_AA = 12        # 2-opt* SPLIT: u -> v (inv. cabeza rv) y nxt[u] -> nxt[v] (inv. cola ru)
_MOV_SPLIT_BB = 13        # 2-opt* SPLIT: prv[u] -> prv[v] y u -> v (permite fusión u=head, v=head)

_EPS = 1e-9


# ----------------------------------------------------------------------------- utilidades de estado (numba)
@njit(cache=True)
def _route_cost_linked(r, head, nxt, D):
    u = head[r]
    if u == 0:
        return 0.0
    c = float(D[0, u])
    while True:
        w = nxt[u]
        if w == 0:
            c += float(D[u, 0])
            break
        c += float(D[u, w])
        u = w
    return c


@njit(cache=True)
def _ensure_cum(r, head, nxt, dem, q_up, pos, cum_dirty):
    """Actualiza q_up[x] y pos[x] sólo si la ruta r fue modificada (FILO2 §2.2.6)."""
    if not cum_dirty[r]:
        return
    u = head[r]
    acc = 0.0
    p = 0
    while u != 0:
        acc += dem[u]
        q_up[u] = acc
        pos[u] = p
        p += 1
        u = nxt[u]
    cum_dirty[r] = False


@njit(cache=True)
def _touch(r, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
           bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive):
    """Guarda instantánea de la ruta r la primera vez que se toca en esta iteración."""
    if r < 0 or in_touched[r] == stamp:
        return n_touched, bak_pos
    in_touched[r] = stamp
    t_routes[n_touched] = r
    t_off[n_touched] = bak_pos
    t_len[n_touched] = r_len[r]
    t_load[n_touched] = r_load[r]
    t_cost[n_touched] = r_cost[r]
    t_alive[n_touched] = alive[r]
    if alive[r] and r_len[r] > 0:
        u = head[r]
        while u != 0:
            bak_nodes[bak_pos] = u
            bak_pos += 1
            u = nxt[u]
    return n_touched + 1, bak_pos


@njit(cache=True)
def _restore_touched(n_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive, bak_nodes,
                     head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty):
    """Restaura únicamente las rutas modificadas en la iteración rechazada: O(nodos tocados)."""
    for k in range(n_touched):
        r = t_routes[k]
        L = t_len[k]
        al = t_alive[k]
        cum_dirty[r] = True
        if (not al) or L == 0:
            head[r] = 0
            tail[r] = 0
            r_len[r] = 0
            r_load[r] = 0.0
            r_cost[r] = 0.0
            alive[r] = False
            continue
        off = t_off[k]
        alive[r] = True
        r_len[r] = L
        r_load[r] = t_load[k]
        r_cost[r] = t_cost[k]
        first = bak_nodes[off]
        last = bak_nodes[off + L - 1]
        head[r] = first
        tail[r] = last
        prev_u = 0
        for i in range(L):
            u = bak_nodes[off + i]
            prv[u] = prev_u
            if prev_u != 0:
                nxt[prev_u] = u
            route_of[u] = r
            prev_u = u
        nxt[last] = 0


@njit(cache=True)
def _push_q(v, q_buf, q_tail, q_cap, in_q):
    if v > 0 and not in_q[v]:
        in_q[v] = True
        q_buf[q_tail] = v
        q_tail += 1
        if q_tail == q_cap:
            q_tail = 0
    return q_tail


@njit(cache=True)
def _push_nb(v, prv, nxt, q_buf, q_tail, q_cap, in_q):
    if v > 0:
        q_tail = _push_q(v, q_buf, q_tail, q_cap, in_q)
        p = prv[v]
        if p > 0:
            q_tail = _push_q(p, q_buf, q_tail, q_cap, in_q)
        s = nxt[v]
        if s > 0:
            q_tail = _push_q(s, q_buf, q_tail, q_cap, in_q)
    return q_tail


@njit(cache=True)
def _remove_node(u, r, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem):
    p = prv[u]
    s = nxt[u]
    if p != 0:
        nxt[p] = s
    else:
        head[r] = s
    if s != 0:
        prv[s] = p
    else:
        tail[r] = p
    nxt[u] = -1
    prv[u] = -1
    route_of[u] = -1
    r_len[r] -= 1
    r_load[r] -= dem[u]
    r_cost[r] += float(D[p, s]) - float(D[p, u]) - float(D[u, s])
    cum_dirty[r] = True
    if r_len[r] == 0:
        alive[r] = False
        r_load[r] = 0.0
        r_cost[r] = 0.0
        head[r] = 0
        tail[r] = 0


@njit(cache=True)
def _insert_node_after(u, v, r, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem):
    """Inserta u en ruta r justo después de v (v=0 => al principio de r)."""
    if v == 0:
        s = head[r]
        head[r] = u
        prv[u] = 0
        nxt[u] = s
        if s != 0:
            prv[s] = u
        else:
            tail[r] = u
        r_cost[r] += float(D[0, u]) + float(D[u, s]) - float(D[0, s])
    else:
        s = nxt[v]
        nxt[v] = u
        prv[u] = v
        nxt[u] = s
        if s != 0:
            prv[s] = u
        else:
            tail[r] = u
        r_cost[r] += float(D[v, u]) + float(D[u, s]) - float(D[v, s])
    route_of[u] = r
    r_len[r] += 1
    r_load[r] += dem[u]
    alive[r] = True
    cum_dirty[r] = True


@njit(cache=True)
def _reverse_chain(a, b, nxt, prv):
    """Invierte los punteros internos de la subcadena a -> ... -> b (a y b incluidos).
    No toca los enlaces externos de prv[a] ni nxt[b]."""
    cur = a
    stop = nxt[b]
    prev_n = stop
    while cur != stop:
        nx = nxt[cur]
        nxt[cur] = prev_n
        prv[cur] = nx
        prev_n = cur
        cur = nx


@njit(cache=True)
def _reverse_subseg_in_route(a, b, r, head, tail, nxt, prv, cum_dirty):
    """Invierte in-place el segmento [a .. b] dentro de la ruta r (pos[a] < pos[b])."""
    p = prv[a]
    s = nxt[b]
    _reverse_chain(a, b, nxt, prv)
    # Ahora b es el nuevo primero del segmento y a es el nuevo último
    prv[b] = p
    if p != 0:
        nxt[p] = b
    else:
        head[r] = b
    nxt[a] = s
    if s != 0:
        prv[s] = a
    else:
        tail[r] = a
    cum_dirty[r] = True


@njit(cache=True)
def _recalc_route_meta(r, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem):
    """Recalcula metadatos y route_of de una ruta tras 2-opt* (O(|r|), exacto y libre de deriva)."""
    u = head[r]
    cum_dirty[r] = True
    if u == 0:
        tail[r] = 0
        r_len[r] = 0
        r_load[r] = 0.0
        r_cost[r] = 0.0
        alive[r] = False
        return
    alive[r] = True
    prv[u] = 0
    cnt = 0
    ld = 0.0
    c = float(D[0, u])
    prev_u = 0
    while u != 0:
        route_of[u] = r
        prv[u] = prev_u
        cnt += 1
        ld += dem[u]
        w = nxt[u]
        if w != 0:
            c += float(D[u, w])
        else:
            c += float(D[u, 0])
            tail[r] = u
        prev_u = u
        u = w
    r_len[r] = cnt
    r_load[r] = ld
    r_cost[r] = c


# ----------------------------------------------------------------------------- evaluación y aplicación de movimientos
@njit(cache=True)
def _eval_best_for_u(u, nn, k_ls, head, tail, nxt, prv, route_of, r_len, r_load,
                     q_up, pos, cum_dirty, D, dem, Q, usar_2seg):
    """Evalúa todos los operadores granulares O(1) para el nodo u y sus k_ls vecinos.
    Devuelve (best_delta, best_type, best_v, best_flag)."""
    ru = route_of[u]
    if ru < 0:
        return 0.0, _MOV_NONE, 0, 0
    pu = prv[u]
    su = nxt[u]
    du = dem[u]
    d_pu_u = float(D[pu, u])
    d_u_su = float(D[u, su])
    d_rem1 = float(D[pu, su]) - d_pu_u - d_u_su

    u2 = su
    has_u2 = usar_2seg and (u2 != 0)
    du2 = 0.0
    su2 = 0
    d_rem2 = 0.0
    if has_u2:
        du2 = du + dem[u2]
        su2 = nxt[u2]
        d_rem2 = float(D[pu, su2]) - d_pu_u - float(D[u2, su2])

    best_d = -_EPS
    best_t = _MOV_NONE
    best_v = 0
    best_f = 0

    k_lim = min(k_ls, nn.shape[1])
    for j in range(k_lim):
        v = nn[u, j]
        if v <= 0 or v == u:
            continue
        rv = route_of[v]
        if rv < 0:
            continue
        pv = prv[v]
        sv = nxt[v]
        dv = dem[v]
        same_r = (ru == rv)
        d_uv = float(D[u, v])
        d_pv_v = float(D[pv, v])
        d_v_sv = float(D[v, sv])

        # ---- 1. Relocate (1-0)
        if same_r or (r_load[rv] + du <= Q + _EPS):
            if v != pu:                               # u tras v
                d = d_rem1 + d_uv + float(D[u, sv]) - d_v_sv
                if d < best_d:
                    best_d = d; best_t = _MOV_REL1_AFTER; best_v = v; best_f = 0
            if v != su:                               # u antes de v
                d = d_rem1 + float(D[pv, u]) + d_uv - d_pv_v
                if d < best_d:
                    best_d = d; best_t = _MOV_REL1_BEFORE; best_v = v; best_f = 0

        # ---- 2. Or-opt / Relocate-2 (2-0)
        if has_u2 and v != u2 and (same_r or (r_load[rv] + du2 <= Q + _EPS)):
            d_u2_v = float(D[u2, v])
            if v != pu:                               # (u, u2) tras v
                d_dir = d_rem2 + d_uv + float(D[u2, sv]) - d_v_sv
                if d_dir < best_d:
                    best_d = d_dir; best_t = _MOV_REL2_AFTER; best_v = v; best_f = 0
                d_rev = d_rem2 + d_u2_v + float(D[u, sv]) - d_v_sv
                if d_rev < best_d:
                    best_d = d_rev; best_t = _MOV_REL2_AFTER; best_v = v; best_f = 1
            if v != su2:                              # (u, u2) antes de v
                d_dir = d_rem2 + float(D[pv, u]) + d_u2_v - d_pv_v
                if d_dir < best_d:
                    best_d = d_dir; best_t = _MOV_REL2_BEFORE; best_v = v; best_f = 0
                d_rev = d_rem2 + float(D[pv, u2]) + d_uv - d_pv_v
                if d_rev < best_d:
                    best_d = d_rev; best_t = _MOV_REL2_BEFORE; best_v = v; best_f = 1

        # ---- 3. Swap (1-1)
        if same_r:
            if v == su:                               # adyacentes u -> v
                d = float(D[pu, v]) + float(D[u, sv]) - d_pu_u - d_v_sv
            elif u == sv:                             # adyacentes v -> u
                d = float(D[pv, u]) + float(D[v, su]) - d_pv_v - d_u_su
            else:
                d = (float(D[pu, v]) + float(D[v, su]) - d_pu_u - d_u_su +
                     float(D[pv, u]) + float(D[u, sv]) - d_pv_v - d_v_sv)
            if d < best_d:
                best_d = d; best_t = _MOV_SWAP11; best_v = v; best_f = 0
        else:
            if (r_load[ru] - du + dv <= Q + _EPS) and (r_load[rv] - dv + du <= Q + _EPS):
                d = (float(D[pu, v]) + float(D[v, su]) - d_pu_u - d_u_su +
                     float(D[pv, u]) + float(D[u, sv]) - d_pv_v - d_v_sv)
                if d < best_d:
                    best_d = d; best_t = _MOV_SWAP11; best_v = v; best_f = 0

        # ---- 4. Swap (2-1) y Swap (2-2) inter-ruta
        if (not same_r) and has_u2:
            if (r_load[ru] - du2 + dv <= Q + _EPS) and (r_load[rv] - dv + du2 <= Q + _EPS):
                d_u_side = float(D[pu, v]) + float(D[v, su2]) - d_pu_u - float(D[u2, su2])
                d_v_dir = float(D[pv, u]) + float(D[u2, sv]) - d_pv_v - d_v_sv
                d = d_u_side + d_v_dir
                if d < best_d:
                    best_d = d; best_t = _MOV_SWAP21; best_v = v; best_f = 0
                d_v_rev = float(D[pv, u2]) + float(D[u, sv]) - d_pv_v - d_v_sv
                d = d_u_side + d_v_rev
                if d < best_d:
                    best_d = d; best_t = _MOV_SWAP21; best_v = v; best_f = 1

            v2 = sv
            if v2 != 0:
                dv2 = dv + dem[v2]
                if (r_load[ru] - du2 + dv2 <= Q + _EPS) and (r_load[rv] - dv2 + du2 <= Q + _EPS):
                    sv2 = nxt[v2]
                    d_v2_sv2 = float(D[v2, sv2])
                    d_u2_su2 = float(D[u2, su2])
                    c_v_dir = float(D[pu, v]) + float(D[v2, su2])
                    c_v_rev = float(D[pu, v2]) + float(D[v, su2])
                    if c_v_rev < c_v_dir:
                        best_vu = c_v_rev - d_pu_u - d_u2_su2
                        fv = 2
                    else:
                        best_vu = c_v_dir - d_pu_u - d_u2_su2
                        fv = 0
                    c_u_dir = float(D[pv, u]) + float(D[u2, sv2])
                    c_u_rev = float(D[pv, u2]) + float(D[u, sv2])
                    if c_u_rev < c_u_dir:
                        best_uv = c_u_rev - d_pv_v - d_v2_sv2
                        fu = 1
                    else:
                        best_uv = c_u_dir - d_pv_v - d_v2_sv2
                        fu = 0
                    d = best_vu + best_uv
                    if d < best_d:
                        best_d = d; best_t = _MOV_SWAP22; best_v = v; best_f = fu | fv

        # ---- 5. 2-opt intra-ruta (ambos cortes)
        if same_r:
            _ensure_cum(ru, head, nxt, dem, q_up, pos, cum_dirty)
            if pos[u] < pos[v]:
                a, b = u, v
                pa, sa, pb, sb = pu, su, pv, sv
                d_a_sa, d_b_sb = d_u_su, d_v_sv
                d_pa_a, d_pb_b = d_pu_u, d_pv_v
                gap = pos[v] - pos[u]
            else:
                a, b = v, u
                pa, sa, pb, sb = pv, sv, pu, su
                d_a_sa, d_b_sb = d_v_sv, d_u_su
                d_pa_a, d_pb_b = d_pv_v, d_pu_u
                gap = pos[u] - pos[v]
            if gap >= 2:
                # Corte después de a y después de b: invierte [sa .. b]
                d = d_uv + float(D[sa, sb]) - d_a_sa - d_b_sb
                if d < best_d:
                    best_d = d; best_t = _MOV_2OPT_AFTER; best_v = v; best_f = 0
                # Corte antes de a y antes de b: invierte [a .. pb]
                d = float(D[pa, pb]) + d_uv - d_pa_a - d_pb_b
                if d < best_d:
                    best_d = d; best_t = _MOV_2OPT_BEFORE; best_v = v; best_f = 0
        else:
            # ---- 6. 2-opt* inter-ruta: TAIL y SPLIT (cargas acumuladas perezosas)
            _ensure_cum(ru, head, nxt, dem, q_up, pos, cum_dirty)
            _ensure_cum(rv, head, nxt, dem, q_up, pos, cum_dirty)
            lu1 = q_up[u]
            lu2 = r_load[ru] - lu1
            lv1 = q_up[v]
            lv2 = r_load[rv] - lv1

            # TAIL_AA: u -> sv y v -> su
            if not (su == 0 and sv == 0):
                if (lu1 + lv2 <= Q + _EPS) and (lv1 + lu2 <= Q + _EPS):
                    d = float(D[u, sv]) + float(D[v, su]) - d_u_su - d_v_sv
                    if d < best_d:
                        best_d = d; best_t = _MOV_TAIL_AA; best_v = v; best_f = 0

            # TAIL_AB: u -> v y pv -> su (incluye fusión si su==0 y pv==0)
            lv1_b = lv1 - dv
            lv2_b = r_load[rv] - lv1_b
            if not (su == 0 and pv != 0 and False):  # siempre bien definido
                if (lu1 + lv2_b <= Q + _EPS) and (lv1_b + lu2 <= Q + _EPS):
                    d = d_uv + float(D[pv, su]) - d_u_su - d_pv_v
                    if d < best_d:
                        best_d = d; best_t = _MOV_TAIL_AB; best_v = v; best_f = 0

            # SPLIT_AA: u -> v (inv. cabeza rv) y su -> sv (inv. cola ru); fusiona si su==0 y sv==0
            if (lu1 + lv1 <= Q + _EPS) and (lu2 + lv2 <= Q + _EPS):
                d = d_uv + float(D[su, sv]) - d_u_su - d_v_sv
                if d < best_d:
                    best_d = d; best_t = _MOV_SPLIT_AA; best_v = v; best_f = 0

            # SPLIT_BB: pu -> pv y u -> v; fusiona si pu==0 y pv==0
            lu1_b = lu1 - du
            lu2_b = r_load[ru] - lu1_b
            if (lu1_b + lv1_b <= Q + _EPS) and (lu2_b + lv2_b <= Q + _EPS):
                d = float(D[pu, pv]) + d_uv - d_pu_u - d_pv_v
                if d < best_d:
                    best_d = d; best_t = _MOV_SPLIT_BB; best_v = v; best_f = 0

    return best_d, best_t, best_v, best_f


@njit(cache=True)
def _apply_move(mov_t, u, v, flag, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive,
                q_up, pos, cum_dirty, D, dem,
                stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                bak_nodes, n_touched, bak_pos, q_buf, q_tail, q_cap, in_q):
    """Aplica el movimiento seleccionado, registra rutas tocadas y encola nodos afectados."""
    ru = route_of[u]
    rv = route_of[v]
    if stamp > 0:
        n_touched, bak_pos = _touch(ru, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                                    bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive)
        if rv != ru:
            n_touched, bak_pos = _touch(rv, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                                        bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive)

    # Encolar vecinos previos al cambio
    q_tail = _push_nb(u, prv, nxt, q_buf, q_tail, q_cap, in_q)
    q_tail = _push_nb(v, prv, nxt, q_buf, q_tail, q_cap, in_q)

    if mov_t == _MOV_REL1_AFTER:
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _insert_node_after(u, v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_REL1_BEFORE:
        pv = prv[v]
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        # si pv era u (imposible porque v != su), pv sigue siendo el predecesor real de v
        pv = prv[v]
        _insert_node_after(u, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_REL2_AFTER:
        u2 = nxt[u]
        q_tail = _push_nb(u2, prv, nxt, q_buf, q_tail, q_cap, in_q)
        _remove_node(u2, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        if flag == 0:
            _insert_node_after(u, v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u2, u, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            _insert_node_after(u2, v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, u2, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_REL2_BEFORE:
        u2 = nxt[u]
        q_tail = _push_nb(u2, prv, nxt, q_buf, q_tail, q_cap, in_q)
        _remove_node(u2, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        pv = prv[v]
        if flag == 0:
            _insert_node_after(u, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u2, u, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            _insert_node_after(u2, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, u2, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_SWAP11:
        if ru == rv and nxt[u] == v:
            _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, v, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        elif ru == rv and nxt[v] == u:
            _remove_node(v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(v, u, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            pu = prv[u]
            pv = prv[v]
            _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _remove_node(v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(v, pu, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_SWAP21:
        u2 = nxt[u]
        q_tail = _push_nb(u2, prv, nxt, q_buf, q_tail, q_cap, in_q)
        pu = prv[u]
        pv = prv[v]
        _remove_node(u2, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _insert_node_after(v, pu, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        if flag == 0:
            _insert_node_after(u, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u2, u, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            _insert_node_after(u2, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, u2, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_SWAP22:
        u2 = nxt[u]
        v2 = nxt[v]
        q_tail = _push_nb(u2, prv, nxt, q_buf, q_tail, q_cap, in_q)
        q_tail = _push_nb(v2, prv, nxt, q_buf, q_tail, q_cap, in_q)
        pu = prv[u]
        pv = prv[v]
        _remove_node(u2, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(u, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(v2, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _remove_node(v, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        if (flag & 2) == 0:
            _insert_node_after(v, pu, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(v2, v, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            _insert_node_after(v2, pu, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(v, v2, ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        if (flag & 1) == 0:
            _insert_node_after(u, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u2, u, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        else:
            _insert_node_after(u2, pv, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
            _insert_node_after(u, u2, rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_2OPT_AFTER:
        _ensure_cum(ru, head, nxt, dem, q_up, pos, cum_dirty)
        a, b = (u, v) if pos[u] < pos[v] else (v, u)
        sa = nxt[a]
        sb = nxt[b]
        d_c = float(D[a, b]) + float(D[sa, sb]) - float(D[a, sa]) - float(D[b, sb])
        _reverse_subseg_in_route(sa, b, ru, head, tail, nxt, prv, cum_dirty)
        r_cost[ru] += d_c

    elif mov_t == _MOV_2OPT_BEFORE:
        _ensure_cum(ru, head, nxt, dem, q_up, pos, cum_dirty)
        a, b = (u, v) if pos[u] < pos[v] else (v, u)
        pa = prv[a]
        pb = prv[b]
        d_c = float(D[pa, pb]) + float(D[a, b]) - float(D[pa, a]) - float(D[pb, b])
        _reverse_subseg_in_route(a, pb, ru, head, tail, nxt, prv, cum_dirty)
        r_cost[ru] += d_c

    elif mov_t == _MOV_TAIL_AA:
        su = nxt[u]
        sv = nxt[v]
        nxt[u] = sv
        if sv != 0:
            prv[sv] = u
        nxt[v] = su
        if su != 0:
            prv[su] = v
        _recalc_route_meta(ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _recalc_route_meta(rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_TAIL_AB:
        su = nxt[u]
        pv = prv[v]
        # ru: head[ru] .. u -> v .. tail[rv]
        nxt[u] = v
        prv[v] = u
        # rv: head[rv] .. pv -> su .. tail[ru]
        if pv != 0:
            nxt[pv] = su
            if su != 0:
                prv[su] = pv
        else:
            head[rv] = su
            if su != 0:
                prv[su] = 0
        _recalc_route_meta(ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _recalc_route_meta(rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_SPLIT_AA:
        # Route ru: head[ru]..u -> rev(head[rv]..v)
        # Route rv: rev(su..tail[ru]) -> sv..tail[rv]
        su = nxt[u]
        sv = nxt[v]
        hu = head[ru]
        tu = tail[ru]
        hv = head[rv]
        # Separar las 4 piezas primero
        nxt[u] = 0
        if su != 0:
            prv[su] = 0
        nxt[v] = 0
        if sv != 0:
            prv[sv] = 0
        # Invertir [hv .. v] -> ahora v es cabeza y hv es cola
        _reverse_chain(hv, v, nxt, prv)
        prv[v] = u
        nxt[u] = v
        nxt[hv] = 0
        head[ru] = hu
        # Invertir [su .. tu] si su != 0 -> ahora tu es cabeza y su es cola
        if su != 0:
            _reverse_chain(su, tu, nxt, prv)
            prv[tu] = 0
            nxt[su] = sv
            if sv != 0:
                prv[sv] = su
            head[rv] = tu
        else:
            head[rv] = sv
            if sv != 0:
                prv[sv] = 0
        _recalc_route_meta(ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _recalc_route_meta(rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    elif mov_t == _MOV_SPLIT_BB:
        # Route ru: head[ru]..pu -> rev(head[rv]..pv)
        # Route rv: rev(u..tail[ru]) -> v..tail[rv]
        pu = prv[u]
        pv = prv[v]
        hu = head[ru]
        tu = tail[ru]
        hv = head[rv]
        # Separar las 4 piezas
        if pu != 0:
            nxt[pu] = 0
        prv[u] = 0
        if pv != 0:
            nxt[pv] = 0
        prv[v] = 0
        # Construir ru: [hu..pu] + rev([hv..pv])
        if pv != 0:
            _reverse_chain(hv, pv, nxt, prv)
            nxt[hv] = 0
            if pu != 0:
                nxt[pu] = pv
                prv[pv] = pu
                head[ru] = hu
            else:
                prv[pv] = 0
                head[ru] = pv
        else:
            head[ru] = hu if pu != 0 else 0
        # Construir rv: rev([u..tu]) + [v..tv]
        _reverse_chain(u, tu, nxt, prv)
        prv[tu] = 0
        nxt[u] = v
        prv[v] = u
        head[rv] = tu
        _recalc_route_meta(ru, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)
        _recalc_route_meta(rv, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty, D, dem)

    # Encolar vecinos tras el cambio
    q_tail = _push_nb(u, prv, nxt, q_buf, q_tail, q_cap, in_q)
    q_tail = _push_nb(v, prv, nxt, q_buf, q_tail, q_cap, in_q)
    return n_touched, bak_pos, q_tail


# ----------------------------------------------------------------------------- búsqueda local granular (SVC / activos)
@njit(cache=True, nogil=True)
def _ls_v2_core(head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive,
                q_up, pos, cum_dirty, nn, k_ls, D, dem, Q, usar_2seg,
                q_buf, q_head, q_tail, q_cap, in_q,
                stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                bak_nodes, n_touched, bak_pos, plazo, max_movs):
    """Drena la cola de nodos activos aplicando el mejor movimiento granular O(1) por nodo."""
    movs = 0
    while q_head != q_tail and movs < max_movs:
        if plazo < 1e200 and (movs & 63) == 0 and movs > 0:
            ahora = 0.0
            with numba.objmode(ahora="float64"):
                ahora = time.perf_counter()
            if ahora >= plazo:
                break
        u = q_buf[q_head]
        q_head += 1
        if q_head == q_cap:
            q_head = 0
        in_q[u] = False
        if route_of[u] < 0:
            continue
        bd, bt, bv, bf = _eval_best_for_u(
            u, nn, k_ls, head, tail, nxt, prv, route_of, r_len, r_load,
            q_up, pos, cum_dirty, D, dem, Q, usar_2seg
        )
        if bt != _MOV_NONE:
            n_touched, bak_pos, q_tail = _apply_move(
                bt, u, bv, bf, head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive,
                q_up, pos, cum_dirty, D, dem,
                stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                bak_nodes, n_touched, bak_pos, q_buf, q_tail, q_cap, in_q
            )
            movs += 1
    # Limpiar marcas de cola si cortó por plazo
    while q_head != q_tail:
        u = q_buf[q_head]
        q_head += 1
        if q_head == q_cap:
            q_head = 0
        in_q[u] = False
    return n_touched, bak_pos, movs


# ----------------------------------------------------------------------------- ILS v2 (numba)
@njit(cache=True)
def _mejor_hueco_linked(r, v, head, nxt, r_load, alive, D, dem, Q, blink, mejor, br, bprev):
    if (not alive[r]) or head[r] == 0 or r_load[r] + dem[v] > Q + _EPS:
        return mejor, br, bprev
    prev_u = 0
    cur = head[r]
    while True:
        if blink <= 0.0 or np.random.random() >= blink:
            d = float(D[prev_u, v]) + float(D[v, cur]) - float(D[prev_u, cur])
            if d < mejor:
                mejor = d
                br = r
                bprev = prev_u
        if cur == 0:
            break
        prev_u = cur
        cur = nxt[cur]
    return mejor, br, bprev


@njit(cache=True, nogil=True)
def _ils_v2_cadena(head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive,
                   b_head, b_tail, b_nxt, b_prv, b_alive,
                   D, dem, Q, nn, k_ls, k_rec, coste, mejor_coste,
                   T0, Tf, t_ini, t_fin, plazo, max_iter, cbar, Lmax, blink,
                   semilla, max_rutas, lexico_rutas, usar_2seg):
    """Bucle ILS v2: SISR + reconstrucción granular + ls_v2 en nodos activos + deshacer O(tocados)."""
    np.random.seed(semilla)
    n = D.shape[0]
    Rt = head.shape[0]
    q_up = np.zeros(n, np.float64)
    pos = np.zeros(n, np.int64)
    cum_dirty = np.ones(Rt, np.bool_)

    # Estructuras de respaldo O(tocados)
    in_touched = np.zeros(Rt, np.int64)
    t_routes = np.empty(Rt, np.int64)
    t_off = np.empty(Rt, np.int64)
    t_len = np.empty(Rt, np.int64)
    t_load = np.empty(Rt, np.float64)
    t_cost = np.empty(Rt, np.float64)
    t_alive = np.empty(Rt, np.bool_)
    bak_nodes = np.empty(n + 8, np.int64)

    # Cola de nodos activos (SVC)
    q_cap = n + 2
    q_buf = np.empty(q_cap, np.int64)
    in_q = np.zeros(n, np.bool_)

    # Vectores de ruina/reconstrucción
    rem = np.empty(n, np.int64)
    claves = np.empty(n, np.float64)
    arruinada = np.zeros(Rt, np.int64)
    marca = np.zeros(Rt, np.int64)
    seg_buf = np.empty(n, np.int64)

    nr_actual = 0
    for r in range(Rt):
        if alive[r] and r_len[r] > 0:
            nr_actual += 1
    nr_mejor = 0
    for r in range(Rt):
        if b_alive[r] and b_head[r] != 0:
            nr_mejor += 1

    stamp = 0
    rec_mark = 0
    it = 0
    acept = 0
    mejoras = 0
    movs_tot = 0
    ahora = 0.0
    with numba.objmode(ahora="float64"):
        ahora = time.perf_counter()
    paso = 1
    t_ult = ahora
    it_ult = 0
    k_ruin = nn.shape[1]

    while it < max_iter:
        if it - it_ult >= paso:
            with numba.objmode(ahora="float64"):
                ahora = time.perf_counter()
            if ahora >= plazo:
                break
            if it > it_ult:
                dt_it = (ahora - t_ult) / (it - it_ult)
                paso = 1 if dt_it > 1e-3 else (8 if dt_it > 1e-4 else 32)
            t_ult = ahora
            it_ult = it
        it += 1
        stamp += 1
        fr = min(1.0, max(0.0, (ahora - t_ini) / max(1e-9, t_fin - t_ini)))
        T = T0 * (Tf / T0) ** fr

        n_touched = 0
        bak_pos = 0
        q_head = 0
        q_tail = 0

        # ---------------- destrucción SISR
        Lbar = (n - 1) / max(1, nr_actual)
        lsmax = min(Lmax, Lbar)
        ksmax = max(1.0, 4.0 * cbar / (1.0 + lsmax) - 1.0)
        ks = int(np.random.random() * ksmax) + 1
        nrem = 0
        c0 = 1 + np.random.randint(n - 1)
        nar = 0
        for j in range(-1, k_ruin):
            c = c0 if j < 0 else nn[c0, j]
            if c <= 0:
                continue
            r = route_of[c]
            if r < 0 or arruinada[r] == stamp:
                continue
            arruinada[r] = stamp
            n_touched, bak_pos = _touch(
                r, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive
            )
            L_r = r_len[r]
            lmt = min(float(L_r), lsmax)
            L_cut = int(np.random.random() * lmt) + 1
            # Extraer secuencia de la ruta en seg_buf y localizar c
            p_c = 0
            idx_s = 0
            cur = head[r]
            while cur != 0:
                if cur == c:
                    p_c = idx_s
                seg_buf[idx_s] = cur
                idx_s += 1
                cur = nxt[cur]
            lo = max(0, p_c - L_cut + 1)
            hi = min(p_c, L_r - L_cut)
            ini = lo + np.random.randint(hi - lo + 1)
            # Encolar bordes que quedan antes de borrar
            if ini > 0:
                q_tail = _push_q(seg_buf[ini - 1], q_buf, q_tail, q_cap, in_q)
            if ini + L_cut < L_r:
                q_tail = _push_q(seg_buf[ini + L_cut], q_buf, q_tail, q_cap, in_q)
            for k in range(ini, ini + L_cut):
                v = seg_buf[k]
                _remove_node(v, r, head, tail, nxt, prv, route_of, r_len, r_load, r_cost,
                             alive, cum_dirty, D, dem)
                rem[nrem] = v
                nrem += 1
            nar += 1
            if nar >= ks:
                break

        # ---------------- reconstrucción granular con respaldo rápido por holgura
        u_ord = np.random.random() * 11.0
        for k in range(nrem):
            v = rem[k]
            if u_ord < 4.0:
                claves[k] = np.random.random()
            elif u_ord < 8.0:
                claves[k] = -dem[v]
            elif u_ord < 10.0:
                claves[k] = -float(D[0, v])
            else:
                claves[k] = float(D[0, v])
        order_idx = np.argsort(claves[:nrem])

        fallo = False
        nr_cand = nr_actual
        # Ajustar nr_cand si alguna ruta arruinada quedó vacía
        for k in range(n_touched):
            if t_alive[k] and (not alive[t_routes[k]]):
                nr_cand -= 1

        k_rec_lim = min(k_rec, k_ruin)
        for kk in range(nrem):
            v = rem[order_idx[kk]]
            rec_mark += 1
            mejor = INF
            br = -1
            bprev = 0
            dv = dem[v]
            if k_rec_lim > 0:
                for q in range(k_rec_lim):
                    nb = nn[v, q]
                    rr = route_of[nb]
                    if rr >= 0 and marca[rr] != rec_mark:
                        marca[rr] = rec_mark
                        if r_load[rr] + dv <= Q + _EPS:
                            mejor, br, bprev = _mejor_hueco_linked(
                                rr, v, head, nxt, r_load, alive, D, dem, Q, blink, mejor, br, bprev
                            )
            if br < 0:
                # Respaldo rápido: salta rutas llenas en 1 comparación contigua (r_load[rr] + dv <= Q)
                for rr in range(Rt):
                    if alive[rr] and marca[rr] != rec_mark and r_load[rr] + dv <= Q + _EPS:
                        mejor, br, bprev = _mejor_hueco_linked(
                            rr, v, head, nxt, r_load, alive, D, dem, Q, blink, mejor, br, bprev
                        )
            if br < 0:
                # Abrir ruta nueva si cabe en max_rutas
                hueco = -1
                for rr in range(Rt):
                    if not alive[rr]:
                        hueco = rr
                        break
                if hueco < 0 or nr_cand >= max_rutas:
                    fallo = True
                    break
                n_touched, bak_pos = _touch(
                    hueco, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                    bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive
                )
                _insert_node_after(v, 0, hueco, head, tail, nxt, prv, route_of, r_len, r_load, r_cost,
                                   alive, cum_dirty, D, dem)
                nr_cand += 1
                q_tail = _push_q(v, q_buf, q_tail, q_cap, in_q)
            else:
                n_touched, bak_pos = _touch(
                    br, stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                    bak_nodes, n_touched, bak_pos, head, nxt, r_len, r_load, r_cost, alive
                )
                _insert_node_after(v, bprev, br, head, tail, nxt, prv, route_of, r_len, r_load, r_cost,
                                   alive, cum_dirty, D, dem)
                q_tail = _push_nb(v, prv, nxt, q_buf, q_tail, q_cap, in_q)

        if not fallo:
            plazo_ls = plazo if paso == 1 else 1e300
            n_touched, bak_pos, movs = _ls_v2_core(
                head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive,
                q_up, pos, cum_dirty, nn, k_ls, D, dem, Q, usar_2seg,
                q_buf, q_head, q_tail, q_cap, in_q,
                stamp, in_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive,
                bak_nodes, n_touched, bak_pos, plazo_ls, 100000
            )
            movs_tot += movs
            # Calcular delta exacto de coste y nº de rutas sólo sobre las rutas tocadas: O(n_touched)
            nuevo = coste
            nr_new = nr_actual
            for k in range(n_touched):
                r = t_routes[k]
                if t_alive[k]:
                    nuevo -= t_cost[k]
                    nr_new -= 1
                if alive[r]:
                    nuevo += r_cost[r]
                    nr_new += 1
            umbral = coste - T * math.log(np.random.random() + 1e-300)
            if lexico_rutas:
                acepta = (nr_new < nr_actual) or (nr_new == nr_actual and nuevo < umbral)
            else:
                acepta = (nr_new <= max_rutas) and (nuevo < umbral)
        else:
            # Limpiar marcas de cola
            while q_head != q_tail:
                uq = q_buf[q_head]
                q_head += 1
                if q_head == q_cap:
                    q_head = 0
                in_q[uq] = False
            acepta = False
            nuevo = coste
            nr_new = nr_actual

        if acepta:
            acept += 1
            coste = nuevo
            nr_actual = nr_new
            mejor_q = (nr_new < nr_mejor) if lexico_rutas else False
            if mejor_q or (nuevo < mejor_coste - _EPS and (not lexico_rutas or nr_new <= nr_mejor)):
                mejor_coste = nuevo
                nr_mejor = nr_new
                b_head[:] = head
                b_tail[:] = tail
                b_nxt[:] = nxt
                b_prv[:] = prv
                b_alive[:] = alive
                mejoras += 1
        else:
            _restore_touched(
                n_touched, t_routes, t_off, t_len, t_load, t_cost, t_alive, bak_nodes,
                head, tail, nxt, prv, route_of, r_len, r_load, r_cost, alive, cum_dirty
            )

    return it, coste, mejor_coste, acept, mejoras, movs_tot


# ----------------------------------------------------------------------------- estado Python y envoltorios públicos
class _EstadoV2:
    """Estado de una cadena en formato doblemente enlazado."""

    def __init__(self, rutas, D, dem_f, Q, extra):
        n = D.shape[0]
        rl = [[int(v) for v in r if v != 0] for r in rutas]
        rl = [r for r in rl if r]
        R = len(rl)
        Rt = max(1, R + extra)
        self.n = n
        self.Rt = Rt
        self.head = np.zeros(Rt, np.int64)
        self.tail = np.zeros(Rt, np.int64)
        self.nxt = np.full(n, -1, np.int64)
        self.prv = np.full(n, -1, np.int64)
        self.nxt[0] = 0
        self.prv[0] = 0
        self.route_of = np.full(n, -1, np.int64)
        self.r_len = np.zeros(Rt, np.int64)
        self.r_load = np.zeros(Rt, np.float64)
        self.r_cost = np.zeros(Rt, np.float64)
        self.alive = np.zeros(Rt, np.bool_)
        for r, seq in enumerate(rl):
            self.alive[r] = True
            self.head[r] = seq[0]
            self.tail[r] = seq[-1]
            self.r_len[r] = len(seq)
            ld = 0.0
            c = float(D[0, seq[0]])
            prev_u = 0
            for idx, u in enumerate(seq):
                self.route_of[u] = r
                self.prv[u] = prev_u
                if prev_u != 0:
                    self.nxt[prev_u] = u
                    c += float(D[prev_u, u])
                ld += float(dem_f[u])
                prev_u = u
            self.nxt[seq[-1]] = 0
            c += float(D[seq[-1], 0])
            self.r_load[r] = ld
            self.r_cost[r] = c
        self.coste = float(self.r_cost[self.alive].sum())
        self.b_head = self.head.copy()
        self.b_tail = self.tail.copy()
        self.b_nxt = self.nxt.copy()
        self.b_prv = self.prv.copy()
        self.b_alive = self.alive.copy()
        self.mejor_coste = self.coste
        self.iter = 0
        self.movs = 0

    def pulir_completa(self, D, dem_f, Q, nn, k_ls, usar_2seg=True, plazo=np.inf):
        n = self.n
        Rt = self.Rt
        q_up = np.zeros(n, np.float64)
        pos = np.zeros(n, np.int64)
        cum_dirty = np.ones(Rt, np.bool_)
        q_cap = n + 2
        q_buf = np.empty(q_cap, np.int64)
        in_q = np.zeros(n, np.bool_)
        q_tail = 0
        for u in range(1, n):
            if self.route_of[u] >= 0:
                q_buf[q_tail] = u
                in_q[u] = True
                q_tail += 1
        # Dummies para stamp=0 (sin respaldo)
        z1 = np.zeros(1, np.int64)
        zf = np.zeros(1, np.float64)
        zb = np.zeros(1, np.bool_)
        _, _, movs = _ls_v2_core(
            self.head, self.tail, self.nxt, self.prv, self.route_of,
            self.r_len, self.r_load, self.r_cost, self.alive,
            q_up, pos, cum_dirty, nn, k_ls, D, dem_f, float(Q), bool(usar_2seg),
            q_buf, 0, q_tail, q_cap, in_q,
            0, z1, z1, z1, z1, zf, zf, zb, z1, 0, 0, float(plazo), 1000000
        )
        self.coste = float(sum(_route_cost_linked(r, self.head, self.nxt, D)
                               for r in range(Rt) if self.alive[r]))
        self.b_head[:] = self.head
        self.b_tail[:] = self.tail
        self.b_nxt[:] = self.nxt
        self.b_prv[:] = self.prv
        self.b_alive[:] = self.alive
        self.mejor_coste = self.coste
        return movs

    def rutas(self, mejor=True):
        hd = self.b_head if mejor else self.head
        nx = self.b_nxt if mejor else self.nxt
        al = self.b_alive if mejor else self.alive
        out = []
        for r in range(self.Rt):
            if al[r] and hd[r] != 0:
                seq = [0]
                u = int(hd[r])
                while u != 0:
                    seq.append(u)
                    u = int(nx[u])
                seq.append(0)
                out.append(seq)
        return out


def ls_v2(rutas, D, dem, Q, k_ls=40, usar_2seg=True, nn=None, plazo=None):
    """Búsqueda local granular v2 independiente sobre una solución."""
    D = _as_D(D)
    n = D.shape[0]
    dem_f = np.ascontiguousarray(dem, dtype=np.float64)
    k_eff = min(int(k_ls), max(1, n - 2))
    if nn is None:
        nn = _knn_por_bloques(D, k_eff, excluir_deposito=True)
    est = _EstadoV2(rutas, D, dem_f, Q, extra=2)
    movs = est.pulir_completa(D, dem_f, Q, nn, k_eff, usar_2seg=usar_2seg,
                              plazo=np.inf if plazo is None else float(plazo))
    sol = est.rutas(mejor=True)
    c = float(routes_cost(sol, D))
    return sol, c, dict(movimientos=int(movs))


def ils_v2(iniciales, D, dem, Q, tiempo, cadenas=None, semilla=0, k_ls=40, k_rec=40,
           cbar=10.0, lmax=10.0, blink=0.01, t0_rel=0.5, tf_rel=0.005, usar_2seg=True,
           epoca=None, sync=2, lexico_rutas=False, max_rutas=None, extra_rutas=None,
           traza=None, t_ref=None):
    """ILS v2 (motor granular por nodo O(1) + nodos activos + deshacer O(tocados))."""
    t_start = time.perf_counter()
    D = _as_D(D)
    n = D.shape[0]
    dem_f = np.ascontiguousarray(dem, dtype=np.float64)
    cadenas = cadenas or numba.get_num_threads()
    k_max = min(max(int(k_ls), int(k_rec), 60), max(1, n - 2))
    nn = _knn_por_bloques(D, k_max, excluir_deposito=True)
    k_ls_eff = min(int(k_ls), nn.shape[1])
    k_rec_eff = min(int(k_rec), nn.shape[1])
    R0 = max(len(s) for s in iniciales)
    extra = extra_rutas if extra_rutas is not None else max(8, R0 // 6)

    t_fin = t_start + float(tiempo)
    ch = []
    for k in range(cadenas):
        est = _EstadoV2(iniciales[k % len(iniciales)], D, dem_f, Q, extra)
        if time.perf_counter() < t_fin - 1e-3:
            est.pulir_completa(D, dem_f, Q, nn, k_ls_eff, usar_2seg=usar_2seg, plazo=t_fin)
        ch.append(est)

    max_r = [max_rutas if max_rutas is not None else c.Rt for c in ch]
    if lexico_rutas:
        max_r = [int(c.alive.sum()) for c in ch]
    ae = np.mean([c.coste for c in ch]) / max(1, n - 1 + R0)
    T0, Tf = float(t0_rel) * ae, float(tf_rel) * ae
    t_ini = time.perf_counter()
    epoca = epoca or max(0.2, min(2.0, max(0.2, t_fin - t_ini) / 20))
    traza = traza if traza is not None else []
    t_ref = t_start if t_ref is None else t_ref
    nep = 0

    def correr(k, plazo):
        c = ch[k]
        r = _ils_v2_cadena(
            c.head, c.tail, c.nxt, c.prv, c.route_of, c.r_len, c.r_load, c.r_cost, c.alive,
            c.b_head, c.b_tail, c.b_nxt, c.b_prv, c.b_alive,
            D, dem_f, float(Q), nn, k_ls_eff, k_rec_eff, c.coste, c.mejor_coste,
            T0, Tf, t_ini, t_fin, float(plazo), 1 << 40,
            float(cbar), float(lmax), float(blink),
            int(np.random.SeedSequence([semilla, k, nep]).generate_state(1)[0] >> 1),
            int(max_r[k]), bool(lexico_rutas), bool(usar_2seg)
        )
        it, c.coste, mc, _, _, movs = r
        c.iter += int(it)
        c.movs += int(movs)
        c.mejor_coste = float(mc)
        return int(it)

    clave = (lambda c: (int((c.b_alive & (c.b_head != 0)).sum()), c.mejor_coste)) if lexico_rutas else \
        (lambda c: (0, c.mejor_coste))

    with ThreadPoolExecutor(cadenas) as ex:
        while time.perf_counter() < t_fin - 1e-3:
            plazo = min(t_fin, time.perf_counter() + epoca)
            list(ex.map(lambda k: correr(k, plazo), range(cadenas)))
            nep += 1
            mejor = min(ch, key=clave)
            traza.append(dict(t=time.perf_counter() - t_ref, coste=mejor.mejor_coste,
                              rutas=int((mejor.b_alive & (mejor.b_head != 0)).sum()),
                              iter=int(sum(c.iter for c in ch))))
            if sync and nep % sync == 0 and cadenas > 1 and time.perf_counter() < t_fin - epoca / 2:
                orden = sorted(range(cadenas), key=lambda k: clave(ch[k]))
                sol = mejor.rutas(mejor=True)
                for k in orden[(cadenas + 1) // 2:]:
                    nueva = _EstadoV2(sol, D, dem_f, Q, extra)
                    nueva.iter = ch[k].iter
                    nueva.movs = ch[k].movs
                    ch[k] = nueva
                    if lexico_rutas:
                        max_r[k] = int(nueva.alive.sum())

    mejor = min(ch, key=clave)
    sol = mejor.rutas(mejor=True)
    coste = float(routes_cost(sol, D))
    info = dict(
        por_cadena=[(float(routes_cost(c.rutas(mejor=True), D)), c.rutas(mejor=True)) for c in ch],
        traza=traza,
        iteraciones=int(sum(c.iter for c in ch)),
        movimientos=int(sum(c.movs for c in ch)),
        cadenas=cadenas,
        epocas=nep,
        T0=T0,
        Tf=Tf,
        tiempo=time.perf_counter() - t_start,
    )
    return sol, coste, info
