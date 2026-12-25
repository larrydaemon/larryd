"""The numbers in the paper's tables, from the simulator itself. Needs nothing. Run: python tables.py"""
import json, os, statistics, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(HERE))
import quantum as Q
with open(os.path.join(HERE, '..', 'machines', 'noisy.json')) as fh: M = json.load(fh)['settings']

def chain(n):
    """All qubits entangled: H on the first, then a CX from each qubit to the next."""
    return Q.read(f'qubit[{n}] q; bit[{n}] c; h q[0]; ' + ' '.join(f'cx q[{i}], q[{i + 1}];' for i in range(n - 1)) + ' c = measure q;')
def fidelity(rho, n):
    """<GHZ| rho |GHZ>, the reading errors not included."""
    last = 2 ** n - 1
    return ((rho[0] + rho[last | last << n]).real + 2 * rho[last << n].real) / 2
def timed(n, m, runs=21):
    c, out = chain(n), []; Q.evolve(c, m)                              # one run first, not counted
    for _ in range(runs): t = time.perf_counter(); Q.evolve(c, m); out.append(time.perf_counter() - t)
    return statistics.median(out) * 1000

if __name__ == '__main__':
    for n in range(2, 9):
        c = chain(n); rho = Q.evolve(c, M); p = Q.chances(rho, c, M); print(f'{n} qubits: all agree {100 * (p[0] + p[-1]):.1f}%, fidelity {fidelity(rho, n):.3f}, group {Q.together(rho, n, list(range(n)), True):.3f}')
    c = chain(2); got = Q.sample(Q.chances(Q.evolve(c, M), c, M), 1000, 7); print('two qubits, 1000 shots, seed 7:', sum(x in (1, 2) for x in got), 'disagree')
    for n, m in ((8, None), (16, None), (4, M), (8, M)): print(f"{'noisy' if m else 'perfect'} {n} qubits: {timed(n, m):.2f} ms")
    if os.path.exists(f := os.path.join(HERE, '..', 'race.json')):
        with open(f) as fh: d = json.load(fh)
        for r in d['races']: print(r['price'], r['budget'], f"clock {100 * r['clock']['error']:.2f}, probes {100 * r['probes']['error']:.2f}, difference {-100 * r['gap']:+.3f} +- {100 * r['give']:.3f}", r['probes']['setting'][0], r['winner'])
