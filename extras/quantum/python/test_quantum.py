"""Known answers, laws that must always hold, and planted faults that must be caught."""
import contextlib, json, math, os, random, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import door, quantum as Q

def circuit(n, body, measure=True): return Q.read(f'OPENQASM 3.0; include "stdgates.inc"; qubit[{n}] q; bit[{n}] c; {body}' + (' c = measure q;' if measure else ''))
def ghz(n): return 'h q[0]; ' + ' '.join(f'cx q[{i}], q[{i+1}];' for i in range(n - 1))
def job(qasm, backend='perfect', shots=1000, seed=7): return {'program_id': 'sampler', 'backend': backend, 'params': {'pubs': [[qasm, None, shots]], 'options': {'simulator': {'seed_simulator': seed}}}}
def flat(n, **more): return {'t1': [1e9] * n, 't2': [1e9] * n, 'time_1': 0, 'time_2': 0, **{k: [0.] * n for k in door.LISTS[2:]}, **more}
def wild(n, size, r):
    out = []
    for _ in range(size):
        g = r.choice([g for g in Q.MENU if n > 1 or g not in Q.PAIRS]); on = r.sample(range(n), 2 if g in Q.PAIRS else 1)
        out.append(g + (f'({r.uniform(-7, 7)!r})' if g in Q.TURNS else '') + ' ' + ', '.join(f'q[{q}]' for q in on) + ';')
    return ' '.join(out)
QASM = 'OPENQASM 3.0; qubit[2] q; bit[2] c; h q[0]; cx q[0], q[1]; c = measure q;'

def known():
    """The known answers. Planted faults must break at least one of these lines."""
    near = lambda a, b: math.isclose(a, b, abs_tol=1e-12)
    for n in (1, 3, 8):
        for q in range(n): assert near(abs(Q.evolve(circuit(n, f'x q[{q}];'))[1 << q]), 1), 'X on qubit q is bit q'
    v = Q.evolve(circuit(2, 'h q[0]; cx q[0], q[1];')); assert near(v[0].real, Q.R) and near(v[3].real, Q.R) and near(abs(v[1]) + abs(v[2]), 0), 'Bell'
    p = Q.chances(Q.evolve(c := circuit(8, ghz(8))), c); assert near(p[0], .5) and near(p[255], .5), 'GHZ of 8'
    grover = 'h q[0]; h q[1]; h q[2];' + ''.join(' ' + ccz + ' h q[0]; h q[1]; h q[2]; x q[0]; x q[1]; x q[2]; ' + ccz + ' x q[0]; x q[1]; x q[2]; h q[0]; h q[1]; h q[2];' for ccz in [CCZ] * 2)
    p = Q.chances(Q.evolve(c := circuit(3, grover)), c); assert near(p[7], 121 / 128), f'Grover finds 7 with 121/128, got {p[7]}'
    v = Q.evolve(circuit(1, 'h q[0]; t q[0]; h q[0];')); assert near(abs(v[1]) ** 2, math.sin(math.pi / 8) ** 2), 'T between two H'
    v = Q.evolve(circuit(1, 'h q[0]; s q[0]; h q[0]; z q[0]; s q[0]; h q[0];')); assert near(abs(v[0]) ** 2, 1.) or near(abs(v[1]) ** 2, 1.), 'S and Z'
    v = Q.evolve(circuit(1, 'y q[0];')); assert near(v[1].imag, 1), 'Y'
    for g, want in (('rx', -1j), ('ry', 1), ('rz', 0)): assert abs(Q.evolve(circuit(1, f'{g}(pi/2) q[0];'))[1] - want * Q.R) < 1e-12, g
    m = flat(1, t1=[50e-6], t2=[70e-6], time_1=20e-6)
    # an X, then a waiting time: a second qubit's long gates make the first one wait
    m2 = flat(2, t1=[50e-6, 1e9], t2=[70e-6, 1e9], time_1=20e-6)
    c = circuit(2, 'x q[0]; x q[1]; x q[1]; x q[1];'); p = Q.chances(Q.evolve(c, m2), c, m2)
    assert near(p[1] + p[3], math.exp(-60 / 50)), 'T1 over 60 microseconds, once'
    v = Q.evolve(circuit(2, 'h q[0]; x q[1]; x q[1]; x q[1];', False), m2); assert near(abs(Q.part_of(v, 2, [0], True)[0][1]), .5 * math.exp(-60 / 70)), 'T2 over 60 microseconds, once'
    m = flat(1, read_01=[.1], read_10=[.3]); c = circuit(1, 'x q[0];'); assert near(Q.chances(Q.evolve(c, m), c, m)[0], .3), 'a 1 read as 0'
    c = circuit(1, 'z q[0];'); assert near(Q.chances(Q.evolve(c, m), c, m)[1], .1), 'a 0 read as 1'
    m = flat(1, turn_error=[.1]); c = circuit(1, 'rx(pi/2) q[0];'); assert near(Q.chances(Q.evolve(c, m), c, m)[1], math.sin(.55 * math.pi / 2) ** 2), 'a turn 10 percent too far'

CCZ = 'cx q[1], q[2]; rz(-pi/4) q[2]; cx q[0], q[2]; rz(pi/4) q[2]; cx q[1], q[2]; rz(-pi/4) q[2]; cx q[0], q[2]; rz(pi/4) q[1]; rz(pi/4) q[2]; cx q[0], q[1]; rz(pi/4) q[0]; rz(-pi/4) q[1]; cx q[0], q[1];'

@contextlib.contextmanager
def planted(where, name, value):
    old = getattr(where, name); setattr(where, name, value)
    try: yield
    finally: setattr(where, name, old)

class Math(unittest.TestCase):
    def test_known_answers(self): known()
    def test_planted_faults_are_caught(self):
        apply, fade, turn = Q.apply, Q.fade, Q.turn
        faults = {'the qubits in the wrong order': ('apply', lambda v, g, t, c=None: apply(v, g, len(bin(len(v))) - 4 - t, None if c is None else len(bin(len(v))) - 4 - c)),
                  'the control forgotten': ('apply', lambda v, g, t, c=None: apply(v, g, t)),
                  'a T that turns too far': ('FIXED', {**Q.FIXED, 't': Q.FIXED['s']}),
                  'an H with a wrong sign': ('FIXED', {**Q.FIXED, 'h': ((Q.R, Q.R), (-Q.R, Q.R))}),
                  'turns the wrong way': ('turn', lambda a, w: turn(a, -w)),
                  'decay counted twice': ('fade', lambda r, n, q, t, m: (fade(r, n, q, t, m), fade(r, n, q, t, m))),
                  'no decay at all': ('fade', lambda *a: None)}
        for name, (what, bad) in faults.items():
            with self.subTest(name), planted(Q, what, bad), self.assertRaises(AssertionError): known()
        known()
    def test_the_chances_always_sum_to_one(self):
        r = random.Random(1); m = door.machine('noisy')['settings']
        for n in (1, 2, 4, 5):
            c = circuit(n, wild(n, 25, r))
            for s in (None, m): self.assertAlmostEqual(sum(Q.chances(Q.evolve(c, s), c, s)), 1, 10)
    def test_a_noisy_machine_without_noise_is_the_perfect_one(self):
        r = random.Random(2)
        for n in (1, 3, 4):
            c = circuit(n, wild(n, 30, r)); a, b = Q.chances(Q.evolve(c), c), Q.chances(Q.evolve(c, flat(n)), c, flat(n))
            self.assertLess(max(abs(x - y) for x, y in zip(a, b)), 1e-12)
    def test_the_gate_error_is_the_error_measured(self):
        """Average over the six directions of the ball: exactly the error the machine file states, fading included."""
        m = flat(1, t1=[50e-6], t2=[70e-6], time_1=1e-6, error_1=[.03]); kept = 0
        for a in range(6):
            v = [0j] * 4; s = Q.turn(((1, 0, 0), (0, 1, 0), (0, 0, 1))[a // 2], math.pi / 2 * (1 if a % 2 else -1)) if a < 4 else (((1, 0), (0, 1)) if a == 4 else ((0, 1), (1, 0)))
            v[0] = 1 + 0j; Q.both(v, 1, s, 0); want = list(v); Q.fade(v, 1, 0, 1e-6, m); Q.scramble(v, 1, [0], Q.left_over(.03, 1e-6, [0], m))
            kept += sum((want[i | j << 1] * v[j | i << 1]).real for i in (0, 1) for j in (0, 1)) / 6
        self.assertAlmostEqual(1 - kept, .03, 12)
    def test_the_samples_follow_the_chances(self):
        c = circuit(3, wild(3, 20, random.Random(3))); p = Q.chances(Q.evolve(c), c); n = 40000; got = Q.sample(p, n, 5)
        chi = sum((got.count(i) - n * x) ** 2 / (n * x) for i, x in enumerate(p) if x > 1e-9)
        self.assertLess(chi, 24.3)                                      # 7 degrees: 1 in 1000
        self.assertEqual(got, Q.sample(p, n, 5)); self.assertNotEqual(got, Q.sample(p, n, 6))

class Entangled(unittest.TestCase):
    def pairs(self, n, body): return door.Host().view(Q.evolve(c := circuit(n, body)), c, None)
    def test_pairs_and_groups(self):
        self.assertEqual(self.pairs(2, 'h q[0]; cx q[0], q[1];')['pairs'], [[0, 1]])
        self.assertEqual(self.pairs(2, 'h q[0]; h q[1];')['pairs'], [])
        g = self.pairs(8, ghz(8)); self.assertEqual(g['pairs'], []); self.assertAlmostEqual(g['groups'][0]['ghz'], 1, 10); self.assertEqual(g['groups'][0]['on'], list(range(8)))
        w = self.pairs(3, 'ry(1.9106332362490186) q[0]; ry(pi/4) q[1]; cx q[0], q[1]; ry(-pi/4) q[1]; cx q[1], q[2]; cx q[0], q[1]; x q[0];')
        self.assertEqual(w['pairs'], [[0, 1], [0, 2], [1, 2]]); self.assertLess(w['groups'][0]['ghz'], .5 + 1e-9)
    def test_never_said_of_products(self):
        r = random.Random(4)
        for _ in range(40):
            body = ' '.join(f'{g}({r.uniform(-7, 7)}) q[{q}];' for q in range(4) for g in ('ry', 'rz', 'rx')) + ' cx q[0], q[1]; cx q[1], q[2]; cx q[2], q[3]; cx q[2], q[3]; cx q[1], q[2]; cx q[0], q[1];'
            self.assertEqual(self.pairs(4, body)['pairs'], [])
            self.assertLessEqual(self.pairs(4, body)['groups'][0]['ghz'], .5 + 1e-9)

class Door(unittest.TestCase):
    def test_a_job(self):
        h = door.Host(); a = h.ask(job(QASM)); self.assertEqual(a['state'], door.VALID); self.assertEqual(set(a['counts']), {'0x0', '0x3'})
        self.assertEqual(sum(a['counts'].values()), 1000); self.assertRegex(a['record'], r'^[0-9a-f]{16}$'); self.assertIsNone(a['ibm_job_id'])
        self.assertEqual(h.ask(job(QASM))['said'], 'skip'); self.assertEqual(len(h.log), 1)
        b = door.Host().ask(job(QASM)); self.assertEqual((a['receipt'], a['record']), (b['receipt'], b['record']))
        self.assertNotEqual(h.ask(job(QASM, seed=8))['receipt'], a['receipt'])
    def test_what_is_refused_or_held(self):
        h = door.Host(); bad = QASM.replace
        for q in (bad('h q[0]', 'sx q[0]'), bad('q[1];', 'q[5];'), bad('cx q[0], q[1]', 'cx q[0], q[0]'), bad('h q[0]', 'rx(__import__("os")) q[0]'), bad('h q[0]', 'rx(9**9) q[0]'),
                  bad('h q[0]', 'rx(1e999) q[0]'), bad('h q[0]', 'h(1) q[0]'), bad('h q[0]', 'rx q[0]'), QASM + ' h q[0];', bad('qubit[2]', 'qubit[20]').replace('bit[2] c', 'bit[20] c'), 'hello'):
            with self.subTest(q): self.assertEqual(h.ask(job(q))['state'], door.INVALID)
        self.assertEqual(h.ask(job(QASM, shots=0))['state'], door.INVALID); self.assertEqual(h.ask(job(QASM, '../noisy'))['state'], door.INVALID)
        self.assertEqual(h.ask(job(QASM, seed=None)), {'state': door.PARTIAL, 'lacks': ['seed_simulator']}); self.assertEqual(h.ask({})['state'], door.PARTIAL)
        self.assertEqual(h.ask(job(bad('c = measure q;', '')))['lacks'], ['measured']); self.assertEqual(h.log, [])
    def test_a_changed_machine_or_log_is_seen(self):
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(os.path.join(door.HERE, 'machines', 'noisy.json'), d); f = os.path.join(d, 'noisy.json'); h = door.Host(d)
            self.assertEqual(h.ask(job(QASM, 'noisy'))['state'], door.VALID)
            with open(f) as fh: pack = json.load(fh)
            pack['settings']['t1'][0] *= 2
            with open(f, 'w') as fh: json.dump(pack, fh)
            self.assertIn('changed by hand', h.ask(job(QASM, 'noisy', seed=9))['said'])
        self.assertTrue(h.log_holds()); h.log[0]['entry']['receipt'] = 'x'; self.assertFalse(h.log_holds())
    def test_noise_and_drift_change_the_answer(self):
        def ask(**own): j = job(QASM, 'noisy'); j['params']['options']['simulator'].update(own); return door.Host().ask(j)
        a, b, c = ask(), ask(noise_times=4), ask(hours_since_calibration=72)
        for x in (a, b, c): self.assertEqual(x['state'], door.VALID); self.assertAlmostEqual(sum(x['chances']), 1, 10)
        self.assertGreater(b['chances'][1] + b['chances'][2], a['chances'][1] + a['chances'][2]); self.assertNotEqual(a['chances'], c['chances'])
        for bad in ({'noise_times': 0}, {'noise_times': 99}, {'noise_times': 'x'}, {'hours_since_calibration': -1}, {'hours_since_calibration': float('nan')}): self.assertEqual(ask(**bad)['state'], door.INVALID)
        for hours in range(0, 301, 20):
            for times in (.1, 1, 10): door.lawful(door.drift.louder(door.drift.after(door.machine('noisy')['settings'], hours), times), 8)
    def test_nature_is_kept(self):
        with self.assertRaises(ValueError): door.lawful(flat(1, t1=[1.], t2=[2.1]), 1)

if __name__ == '__main__': unittest.main()
