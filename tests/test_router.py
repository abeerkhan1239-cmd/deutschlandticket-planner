"""The search is checked against methods that share none of its code."""
import numpy as np
import pandas as pd
import pytest
from scipy.optimize import LinearConstraint, milp

from planner.router import Router


def random_network(seed, stations=6, trips=14):
    rng = np.random.default_rng(seed)
    rows, paid = [], rng.random(trips) < 0.4
    for t in range(trips):
        path, time = rng.permutation(stations)[:rng.integers(2, 5)], int(rng.integers(0, 200))
        for a, b in zip(path, path[1:]):
            ride = int(rng.integers(5, 40)) // (2 if paid[t] else 1) + 1
            rows.append((t, a, b, time, time + ride, float(rng.integers(5, 60))))
            time += ride + int(rng.integers(0, 4))
    t, f, to, dep, arr, km = map(np.array, zip(*rows))
    day = frozenset({"20270101"})
    info = pd.DataFrame(dict(route_short_name=[f"T{i}" for i in range(trips)], agency_name="x", paid=paid,
                             dates=[day] * trips))
    conns = dict(trip=t.astype(np.int32), frm=f.astype(np.int32), to=to.astype(np.int32), dep=dep.astype(np.int32),
                 arr=arr.astype(np.int32), km=km.astype(np.float32), board=np.ones(len(t), bool),
                 alight=np.ones(len(t), bool))
    return dict(conns=conns, trips=info, station_name=[str(i) for i in range(stations)], per_day=np.ones(stations),
                change=np.full(stations, 5, np.int32), walks={}, dates=["20270101"])


def solve_integer_program(net, origin, target, weights):
    """The same trip as an integer program: choose hops and changes so that they form one path.
    Minimises  w0 * arrival + w1 * trains + w2 * paid km."""
    c, paid = net["conns"], net["trips"].paid.to_numpy()
    n = len(c["dep"])
    arcs, cost = [], []                       # node h = "sitting on hop h"; n = start, n+1 = end
    for h in range(n):
        own = weights[2] * c["km"][h] * paid[c["trip"][h]]
        if c["frm"][h] == origin:
            arcs.append((n, h)); cost.append(own + weights[1])
        if c["to"][h] == target:
            arcs.append((h, n + 1)); cost.append(weights[0] * c["arr"][h])
        for g in range(n):
            if c["to"][g] != c["frm"][h]:
                continue
            if c["trip"][g] == c["trip"][h] and h == g + 1:
                arcs.append((g, h)); cost.append(own)
            elif c["trip"][g] != c["trip"][h] and c["arr"][g] + 5 <= c["dep"][h]:
                arcs.append((g, h)); cost.append(own + weights[1])
    A = np.zeros((n + 2, len(arcs)))
    for k, (a, b) in enumerate(arcs):
        A[a, k] += 1
        A[b, k] -= 1
    rhs = np.zeros(n + 2); rhs[n], rhs[n + 1] = 1, -1
    if not arcs:
        return None
    res = milp(cost, constraints=LinearConstraint(A, rhs, rhs), integrality=np.ones(len(arcs)))
    return res.fun if res.success else None


@pytest.mark.parametrize("seed", range(60))
def test_same_optimum_as_integer_program(seed):
    net = random_network(seed)
    router = Router(net)
    found = router.search(0, 1, "20270101", 0, 300, eps_km=0.0, limit=1000, max_transfers=20)
    for weights in ((1, 0.01, 0.001), (0.1, 30, 0.01), (0.1, 1, 5), (1, 10, 1)):
        exact = solve_integer_program(net, 0, 1, weights)
        ours = min((weights[0] * j.arr + weights[1] * len(j.legs) + weights[2] * j.paid_km for j in found), default=None)
        if exact is None:
            assert ours is None
        else:
            assert ours == pytest.approx(exact, abs=1e-3)


@pytest.mark.parametrize("seed", range(30))
def test_results_are_valid_and_not_dominated(seed):
    net = random_network(seed, stations=8, trips=30)
    found = Router(net).search(0, 1, "20270101", 0, 300, eps_km=0.0, limit=1000)
    for j in found:
        assert j.legs[0].frm == 0 and j.legs[-1].to == 1
        for a, b in zip(j.legs, j.legs[1:]):
            assert a.to == b.frm and a.arr + 5 <= b.dep
        assert j.paid_km == pytest.approx(sum(l.km for l in j.legs if l.paid), abs=1e-3)
        for k in found:
            better = (k.arr <= j.arr, len(k.legs) <= len(j.legs), k.paid_km <= j.paid_km, k.dep >= j.dep)
            assert k is j or not all(better)
