"""The two inner loops of the search, compiled with Numba.

Lists of labels are stored as linked lists inside flat arrays (head[] and next[]),
because Numba is fast on arrays and slow on Python objects.
"""
import numpy as np
from numba import njit

INF = 10 ** 9


@njit(cache=True)
def after(head, nxt, e_dep, e_arr, station, time):
    """Profile lookup: earliest arrival at the target when ready at `station` at `time`.
    Entries are chained from the earliest departure to the latest, and a later departure
    never arrives earlier, so the first entry we can still catch is the best one."""
    e = head[station]
    while e >= 0:
        if e_dep[e] >= time:
            return e_arr[e]
        e = nxt[e]
    return INF


@njit(cache=True)
def profile(run, frm, to, dep, arr, board, alight, change, w_ptr, w_to, w_min, target, n_stations, n_runs):
    """Backward scan: best[h] = earliest arrival at the target if you are sitting on hop h."""
    m = len(run)
    on = np.full(n_runs, INF, np.int64)
    best = np.full(m, INF, np.int64)
    head = np.full(n_stations, -1, np.int64)
    nxt, e_dep, e_arr = np.empty(m, np.int64), np.empty(m, np.int64), np.empty(m, np.int64)
    n = 0
    for h in range(m - 1, -1, -1):
        b = on[run[h]]
        if alight[h]:
            t = to[h]
            if t == target:
                b = min(b, arr[h])
            else:
                b = min(b, after(head, nxt, e_dep, e_arr, t, arr[h] + change[t]))
            for k in range(w_ptr[t], w_ptr[t + 1]):
                there = arr[h] + w_min[k]
                b = min(b, there if w_to[k] == target else after(head, nxt, e_dep, e_arr, w_to[k], there))
        if b >= INF:
            continue
        on[run[h]] = best[h] = b
        if board[h]:
            f = frm[h]
            if head[f] < 0 or b < e_arr[head[f]]:
                e_dep[n], e_arr[n], nxt[n] = dep[h], b, head[f]
                head[f] = n
                n += 1
    return best, head, nxt[:n], e_dep[:n], e_arr[:n]


@njit(cache=True)
def _insert(head, nxt, L, key, new, eps):
    """Add label `new` to the list at head[key] unless dominated; drop the ones it dominates.
    L columns: 0 ready, 1 trains, 2 paid km, 3 departure."""
    e = head[key]
    while e >= 0:
        if L[e, 0] <= L[new, 0] and L[e, 1] <= L[new, 1] and L[e, 2] <= L[new, 2] + eps and L[e, 3] >= L[new, 3]:
            return False
        e = nxt[e]
    prev, e = -1, head[key]
    while e >= 0:
        after_e = nxt[e]
        if L[new, 0] <= L[e, 0] and L[new, 1] <= L[e, 1] and L[new, 2] <= L[e, 2] + eps and L[new, 3] >= L[e, 3]:
            if prev < 0:
                head[key] = after_e
            else:
                nxt[prev] = after_e
        else:
            prev = e
        e = after_e
    nxt[new] = head[key]
    head[key] = new
    return True


@njit(cache=True)
def scan(run, frm, to, dep, arr, km, paid, board, alight, best, change, w_ptr, w_to, w_min,
         origin, target, start, window, extra, max_trains, eps, n_stations, n_runs, cap):
    """Forward scan with Pareto labels. Returns the label table and the head of the goal list."""
    L = np.empty((cap, 4), np.float64)          # ready/arrival, trains, paid km, departure
    P = np.empty((cap, 4), np.int64)            # parent label, run, first hop, last hop
    nxt = np.empty(cap, np.int64)
    s_head = np.full(n_stations + 1, -1, np.int64)   # last slot = the goal list
    r_head = np.full(n_runs, -1, np.int64)           # labels currently riding each train
    goal = n_stations
    walk_from_origin = np.full(n_stations, -1, np.int64)
    walk_from_origin[origin] = 0
    for k in range(w_ptr[origin], w_ptr[origin + 1]):
        walk_from_origin[w_to[k]] = w_min[k]
    n = 0
    for h in range(len(run)):
        if n + 2000 > cap:
            return L[:n], P[:n], nxt[:n], -2
        r, f, t = run[h], frm[h], to[h]
        if board[h]:
            if walk_from_origin[f] >= 0:
                leave = dep[h] - walk_from_origin[f]
                if start <= leave <= start + window:
                    L[n, 0], L[n, 1], L[n, 2], L[n, 3] = 0, 1, 0, leave
                    P[n, 0], P[n, 1], P[n, 2], P[n, 3] = -1, r, h, h
                    n += _insert(r_head, nxt, L, r, n, eps)
            e = s_head[f]
            while e >= 0:
                if L[e, 0] <= dep[h] and L[e, 1] < max_trains:
                    L[n, 0], L[n, 1], L[n, 2], L[n, 3] = 0, L[e, 1] + 1, L[e, 2], L[e, 3]
                    P[n, 0], P[n, 1], P[n, 2], P[n, 3] = e, r, h, h
                    n += _insert(r_head, nxt, L, r, n, eps)
                    if n + 1000 > cap:
                        return L[:n], P[:n], nxt[:n], -2
                e = nxt[e]
        e = r_head[r]
        if e < 0:
            continue
        if paid[h]:
            while e >= 0:
                L[e, 2] += km[h]
                e = nxt[e]
        if not alight[h] or t == origin:
            continue
        e = r_head[r]
        while e >= 0:
            # Branch and bound: even the best continuation loses to a journey we already have
            cut, g = False, s_head[goal]
            while g >= 0:
                if L[g, 0] <= best[h] and L[g, 1] <= L[e, 1] and L[g, 2] <= L[e, 2] + eps and L[g, 3] >= L[e, 3]:
                    cut = True
                    break
                g = nxt[g]
            if not cut:
                for k in range(w_ptr[t] - 1, w_ptr[t + 1]):
                    if k < w_ptr[t]:                         # stay at this station
                        place, ready = t, arr[h] + change[t] + extra
                        if t == target:
                            place, ready = goal, arr[h]
                    else:                                    # or walk to a neighbouring one
                        place, ready = w_to[k], arr[h] + w_min[k] + extra
                        if place == origin:
                            continue
                        if place == target:
                            place, ready = goal, arr[h] + w_min[k]
                    if n + 10 > cap:
                        return L[:n], P[:n], nxt[:n], -2
                    L[n, 0], L[n, 1], L[n, 2], L[n, 3] = ready, L[e, 1], L[e, 2], L[e, 3]
                    P[n, 0], P[n, 1], P[n, 2], P[n, 3] = P[e, 0], r, P[e, 2], h
                    n += _insert(s_head, nxt, L, place, n, eps)
            e = nxt[e]
    return L[:n], P[:n], nxt[:n], s_head[goal]
