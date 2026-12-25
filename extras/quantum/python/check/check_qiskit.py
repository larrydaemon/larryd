"""Our simulator against Qiskit and Qiskit Aer, on random circuits. The noise of every gate and every wait is built from Aer's own
thermal relaxation and depolarizing errors, with Aer's own rule for what is left of a gate's error; the reading errors by a matrix.
The circuits come from one seed, 20261224. Needs: pip install qiskit==2.6.3 qiskit-aer==0.18.4 numpy. Run: python check_qiskit.py"""
import json, math, os, random, sys
from multiprocessing import Pool
import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import DensityMatrix, Operator, SuperOp, Statevector
from qiskit_aer.noise import depolarizing_error, thermal_relaxation_error
from qiskit_aer.noise.device.models import _device_depolarizing_error
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(HERE))
import quantum as Q
with open(os.path.join(HERE, '..', 'machines', 'noisy.json')) as fh: M = json.load(fh)['settings']

def wild(n, size, r):
    out = []
    for _ in range(size):
        g = r.choice([g for g in Q.MENU if n > 1 or g not in Q.PAIRS]); on = r.sample(range(n), 2 if g in Q.PAIRS else 1)
        out.append((g, r.uniform(-7, 7) if g in Q.TURNS else None, on))
    return out
def ours(n, gates):
    body = ' '.join(g + (f'({a!r})' if a is not None else '') + ' ' + ', '.join(f'q[{q}]' for q in on) + ';' for g, a, on in gates)
    return Q.read(f'OPENQASM 3.0; include "stdgates.inc"; qubit[{n}] q; bit[{n}] c; {body} c = measure q;')
def alone(g, a, k):
    c = QuantumCircuit(k); getattr(c, g)(*([a] if a is not None else []), *range(k)); return c
def perfect(n, gates):
    c = QuantumCircuit(n)
    for g, a, on in gates: getattr(c, g)(*([a] if a is not None else []), *on)
    return Statevector(c)
def noisy(n, gates):
    v, clock = DensityMatrix.from_label('0' * n), [0.] * n
    def relax(q, t):
        nonlocal v
        if t > 0: v = v.evolve(SuperOp(thermal_relaxation_error(M['t1'][q], M['t2'][q], t)), [q])
    for g, a, on in gates:
        if g in Q.FRAME: v = v.evolve(Operator(alone(g, a, 1)), on); continue
        time, start = M['time_2' if len(on) == 2 else 'time_1'], max(clock[q] for q in on)
        for q in on: relax(q, start - clock[q])
        v = v.evolve(Operator(alone(g, a, len(on))), on)
        if len(on) == 1 and M['turn_error'][on[0]]:
            e = M['turn_error'][on[0]]; w = e * (math.pi if a is None else a); c = QuantumCircuit(1)
            if g == 'h': c.unitary(Operator(np.cos(w / 2) * np.eye(2) - 1j * np.sin(w / 2) * np.array([[1, 1], [1, -1]]) / np.sqrt(2)), [0])
            else: getattr(c, 'r' + g[-1])(w, 0)
            v = v.evolve(Operator(c), on)
        both = thermal_relaxation_error(M['t1'][on[0]], M['t2'][on[0]], time)
        if len(on) == 2: both = thermal_relaxation_error(M['t1'][on[1]], M['t2'][on[1]], time).tensor(both)
        for q in on: relax(q, time); clock[q] = start + time
        error = M['error_1'][on[0]] if len(on) == 1 else max(M['error_2'][q] for q in on)
        left = _device_depolarizing_error(on, error, both)
        if left is not None: v = v.evolve(SuperOp(left), on)
    for q in range(n): relax(q, max(clock) - clock[q])
    p = v.probabilities().reshape([2] * n)
    for q in range(n):
        up, down = M['read_01'][q], M['read_10'][q]
        p = np.moveaxis(np.tensordot(np.array([[1 - up, down], [up, 1 - down]]), p, axes=(1, n - 1 - q)), 0, n - 1 - q)
    return v.data, p.reshape(-1)

def judge(job):
    """One circuit on both sides -> the largest difference in the state, and in the chances."""
    way, n, g = job; c = ours(n, g)
    if way == 'perfect': return np.abs(np.array(Q.evolve(c)) - perfect(n, g).data).max(), 0.
    rho = Q.evolve(c, M); p = Q.chances(rho, c, M); d, q = noisy(n, g)
    return np.abs(np.array(rho).reshape(2 ** n, 2 ** n).T - d).max(), np.abs(np.array(p) - q).max()

if __name__ == '__main__':
    r = random.Random(20261224)
    for way, most in (('perfect', 60), ('noisy', 30)):
        jobs = [(way, n, wild(n, r.randint(5, most), r)) for n in (r.randint(1, 8) for _ in range(200))]
        with Pool(6) as pool: got = pool.map(judge, jobs, 4)
        sizes = [n for _, n, _ in jobs]
        print(f'{way}: {len(got)} circuits, {min(sizes)} to {max(sizes)} qubits ({sizes.count(8)} with 8), {sum(len(g) for _, _, g in jobs)} gates, '
              f'largest difference in the state {max(a for a, _ in got):.1e}, in the chances {max(b for _, b in got):.1e}', flush=True)
