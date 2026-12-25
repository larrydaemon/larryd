"""THE DOOR: inbound, process, outbound, A job comes in the shape of an IBM Sampler job, and its
answer leaves in the same shape. The machine is a settings file with a checksum: one changed by hand is refused."""
import hashlib, json, os, re, time
import drift, quantum

HERE = os.path.dirname(os.path.abspath(__file__))
VALID, PARTIAL, INVALID = 'valid', 'partial', 'invalid'
SHOTS = 100_000
LISTS = ('t1', 't2', 'error_1', 'error_2', 'turn_error', 'read_01', 'read_10')

def identity_hash(*words): return hashlib.sha256(json.dumps(words).encode()).hexdigest()
def checksum(body): return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

def lawful(s, n):
    """A machine's settings, checked against nature: T2 is never more than twice T1."""
    ok = all(len(s[k]) == n and all(type(x) in (int, float) for x in s[k]) for k in LISTS) and min(s['time_1'], s['time_2']) >= 0
    if not ok or not all(0 < b <= 2 * a for a, b in zip(s['t1'], s['t2'])): raise ValueError('T1 and T2 must be above 0, and T2 at most twice T1')
    if not all(0 <= x <= .5 for k in ('error_1', 'error_2', 'read_01', 'read_10') for x in s[k]) or not all(abs(x) <= .5 for x in s['turn_error']):
        raise ValueError('an error is out of its range')
    return s

def machine(name, folder=os.path.join(HERE, 'machines')):
    if not re.fullmatch(r'[a-z0-9_]{1,40}', str(name)) or not os.path.isfile(os.path.join(folder, name + '.json')): raise ValueError(f'no such machine: {name}')
    with open(os.path.join(folder, name + '.json')) as fh: pack = json.load(fh)
    if checksum({k: v for k, v in pack.items() if k != 'checksum'}) != pack.get('checksum'): raise ValueError('the machine file was changed by hand: its checksum does not hold')
    if pack['settings']: lawful(pack['settings'], pack['qubits'])
    return pack

class Host:
    """The only thing that remembers: what was asked, what it became, and a log where each line holds the one before."""
    def __init__(self, folder=None): self.gate, self.log, self.folder = {}, [], folder or os.path.join(HERE, 'machines')

    def ask(self, job):
        # ========================================================== INBOUND
        try:
            params = job.get('params') or {}; pubs = params.get('pubs') or []
            own = (params.get('options') or {}).get('simulator') or {}
            seed, times, hours = own.get('seed_simulator'), own.get('noise_times', 1), own.get('hours_since_calibration', 0)   # the last two are this lab's own
            lacks = [k for k, v in (('program_id', job.get('program_id')), ('backend', job.get('backend')), ('pubs', pubs), ('seed_simulator', seed)) if v in (None, '', [])]
            if lacks: return {'state': PARTIAL, 'lacks': lacks}
            if job['program_id'] != 'sampler' or type(seed) is not int: raise ValueError('the program is sampler, and the seed a whole number')
            if len(pubs) != 1: raise ValueError('one circuit at a time')
            qasm, values, shots = (list(pubs[0]) + [None, None])[:3]; shots = 1024 if shots is None else shots
            if values: raise ValueError('put the angles in the circuit itself')
            if type(shots) is not int or not 1 <= shots <= SHOTS: raise ValueError(f'1 to {SHOTS} shots')
            if type(times) not in (int, float) or not .1 <= times <= 10 or type(hours) not in (int, float) or not 0 <= hours <= 300: raise ValueError('noise 0.1 to 10 times, 0 to 300 hours')
            pack, circuit = machine(job['backend'], self.folder), quantum.read(str(qasm))
            lacks = [k for k in ('qubits', 'bits', 'measured') if not circuit[k]]
            if lacks: return {'state': PARTIAL, 'lacks': lacks}
            if circuit['qubits'] > pack['qubits']: raise ValueError(f"{pack['qubits']} qubits at most on {pack['name']}")
        except (ValueError, TypeError, AttributeError) as e: return {'state': INVALID, 'said': str(e)}
        h = identity_hash(pack['checksum'], json.dumps(circuit, sort_keys=True), shots, seed, float(times), float(hours))
        if h in self.gate: return {**self.gate[h], 'said': 'skip'}
        # ========================================================== PROCESS
        began, m = time.perf_counter(), pack['settings']
        if m: m = lawful(drift.louder(drift.after(m, hours) if hours else m, times), pack['qubits'])
        v = quantum.evolve(circuit, m); p = quantum.chances(v, circuit, m)
        got = quantum.sample(p, shots, seed); took = time.perf_counter() - began
        # ========================================================== OUTBOUND
        samples = [hex(x) for x in got]; counts = {k: samples.count(k) for k in sorted(set(samples), key=lambda x: int(x, 16))}
        out = {'results': [{'data': {circuit['register']: {'samples': samples, 'num_bits': circuit['bits']}}, 'metadata': {'shots': shots}}]}
        made = {'state': VALID, 'record': h[:16], 'ibm_job_id': None, 'simulated': True, 'machine': pack['name'], 'result': out, 'counts': counts,
                'chances': p, 'seconds': round(took, 4), 'receipt': checksum({'job': h, 'result': out}), 'view': self.view(v, circuit, m)}
        entry = {'record': made['record'], 'receipt': made['receipt'], 'machine': pack['checksum'], 'at': time.time()}
        prev = self.log[-1]['hash'] if self.log else ''
        self.log.append({'prev': prev, 'entry': entry, 'hash': checksum([prev, entry])}); self.gate[h] = made
        return made

    def view(self, v, circuit, m):
        """What the page may draw: each light, each pair proven entangled, each group and how close it is to GHZ."""
        n, mixed = circuit['qubits'], bool(m); lights, team = [], list(range(n))
        for q in range(n): lights.append(quantum.part_of(v, n, [q], mixed)[1][1].real)
        for _, _, on in circuit['gates']:
            if len(on) == 2: a, b = team[on[0]], team[on[1]]; team = [a if t == b else t for t in team]
        groups = [[q for q in range(n) if team[q] == t] for t in sorted(set(team))]
        pairs = [[a, b] for g in groups for i, a in enumerate(g) for b in g[i + 1:] if quantum.entangled(quantum.part_of(v, n, [a, b], mixed))]
        return {'lights': lights, 'pairs': pairs, 'groups': [{'on': g, 'ghz': quantum.together(v, n, g, mixed)} for g in groups if len(g) > 2]}

    def log_holds(self):
        prev = ''
        for line in self.log:
            if line['prev'] != prev or line['hash'] != checksum([prev, line['entry']]): return False
            prev = line['hash']
        return True
