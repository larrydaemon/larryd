"""THE QUANTUM SIMULATOR, ONE FILE. Real math on an ordinary computer: it simulates, it is not faster than one.
  a perfect machine ..... the state itself: 2^n complex numbers
  a noisy machine ....... the density matrix: 4^n numbers, every noise worked out exactly, no guessing by chance
  qubit 0 ............... the rightmost bit, as at IBM: X on qubit 0 gives 0x1
Noise, once per gate: each qubit fades for as long as the gate takes (T1, T2), waiting qubits too. Only what is left of the
gate's error is added on top, so nothing is counted twice (the method of Qiskit's own device model). Z, S, T and RZ are
changes of frame: no time, no error. Any two qubits may meet: this machine has no wiring map."""
import ast, cmath, math, operator, random, re
from functools import lru_cache

R = 2 ** -.5
FIXED = {'h': ((R, R), (R, -R)), 'x': ((0, 1), (1, 0)), 'y': ((0, -1j), (1j, 0)), 'z': ((1, 0), (0, -1)),
         's': ((1, 0), (0, 1j)), 't': ((1, 0), (0, cmath.exp(.25j * math.pi)))}
AXIS = {'x': (1, 0, 0), 'rx': (1, 0, 0), 'y': (0, 1, 0), 'ry': (0, 1, 0), 'h': (R, 0, R), 'rz': (0, 0, 1)}
TURNS, PAIRS, FRAME = ('rx', 'ry', 'rz'), {'cx': 'x', 'cz': 'z'}, ('z', 's', 't', 'rz')
MENU = (*FIXED, *TURNS, *PAIRS)
MOST = {'state': 16, 'density': 8}                                     # the most qubits each way can carry here

def turn(axis, angle):
    """A turn by an angle around an axis of the ball."""
    (x, y, z), c, s = axis, math.cos(angle / 2), math.sin(angle / 2)
    return ((c - 1j * s * z, -1j * s * x - s * y), (-1j * s * x + s * y, c + 1j * s * z))

# ============================================================== THE CIRCUIT: a small, closed part of OpenQASM 3

SUMS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
def number(words):
    """An angle: numbers, pi, + - * / and nothing else."""
    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float): return node.value
        if isinstance(node, ast.Name) and node.id == 'pi': return math.pi
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -walk(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in SUMS: return SUMS[type(node.op)](walk(node.left), walk(node.right))
        raise ValueError(f'not an angle: {words}')
    try: value = float(walk(ast.parse(words.strip(), mode='eval').body))
    except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError): raise ValueError(f'not an angle: {words}') from None
    if not math.isfinite(value): raise ValueError(f'not an angle: {words}')
    return value

def read(qasm):
    """-> {qubits, bits, register, gates: [(name, angle, qubits)], measured: {bit: qubit}}. Anything off the menu is refused."""
    c = {'qubits': 0, 'bits': 0, 'register': '', 'gates': [], 'measured': {}}; q = ''
    def at(name, i, wire, size):
        if name != wire or int(i) >= size: raise ValueError(f'no such place: {name}[{i}]')
        return int(i)
    for line in (part.strip() for part in re.sub(r'//[^\n]*', '', qasm).split(';')):
        if not line or re.fullmatch(r'OPENQASM 3(\.\d+)?|include "stdgates\.inc"', line): continue
        if m := re.fullmatch(r'(qubit|bit)\[(\d{1,3})\] (\w+)', line):
            kind, size, name = m[1], int(m[2]), m[3]
            if not size or c['qubits' if kind == 'qubit' else 'bits']: raise ValueError(f'one {kind} register, at least 1 long')
            if kind == 'qubit': c['qubits'], q = size, name
            else: c['bits'], c['register'] = size, name
        elif m := re.fullmatch(r'(\w+)(?:\[(\d+)\])? = measure (\w+)(?:\[(\d+)\])?', line):
            if m[2] is None and m[4] is None:
                if (m[1], m[3]) != (c['register'], q) or c['bits'] != c['qubits']: raise ValueError(f'the registers do not match: {line}')
                c['measured'] = {i: i for i in range(c['bits'])}
            elif m[2] and m[4]: c['measured'][at(m[1], m[2], c['register'], c['bits'])] = at(m[3], m[4], q, c['qubits'])
            else: raise ValueError(f'not understood: {line}')
        elif (m := re.fullmatch(r'(\w+)\s*(?:\((.*)\))?\s+(\w+\[\d+\](?:\s*,\s*\w+\[\d+\])*)', line)) and m[1] in MENU:
            if c['measured']: raise ValueError('measuring comes last on this machine')
            on = [at(w, i, q, c['qubits']) for w, i in re.findall(r'(\w+)\[(\d+)\]', m[3])]
            if len(on) != (2 if m[1] in PAIRS else 1) or len(set(on)) != len(on): raise ValueError(f'wrong qubits: {line}')
            if (m[2] is not None) != (m[1] in TURNS): raise ValueError(f'an angle belongs to rx, ry and rz: {line}')
            c['gates'].append((m[1], number(m[2]) if m[2] is not None else None, on))
        else: raise ValueError(f'not on the menu: {line}')
    return c

# ============================================================== THE MATH

@lru_cache(maxsize=512)
def places(size, clear, held=0):
    """Every index with the clear bits at 0 and the held bits at 1."""
    return tuple(i for i in range(size) if not i & clear and i & held == held)

def apply(v, gate, target, control=None):
    """One gate on a list of 2^n numbers: they mix in pairs, in place."""
    (a, b), (c, d) = gate; t = 1 << target
    for i in places(len(v), t, 0 if control is None else 1 << control):
        x, y = v[i], v[i | t]; v[i], v[i | t] = a * x + b * y, c * x + d * y

def both(rho, n, gate, target, control=None):
    """The same gate on a density matrix: once on its rows, once mirrored on its columns."""
    apply(rho, gate, target, control)
    apply(rho, tuple(tuple(complex(x).conjugate() for x in row) for row in gate), target + n, None if control is None else control + n)

def fade(rho, n, q, time, m):
    """T1: a 1 falls to 0. T2: the phase blurs, T1's own share of it included."""
    if time <= 0: return
    r, c, keep, blur = 1 << q, 1 << q + n, math.exp(-time / m['t1'][q]), math.exp(-time / m['t2'][q])
    for i in places(len(rho), r | c):
        rho[i] += (1 - keep) * rho[i | r | c]; rho[i | r | c] *= keep; rho[i | r] *= blur; rho[i | c] *= blur

def scramble(rho, n, on, part):
    """Depolarizing: a part of the qubits' state is replaced by no knowledge at all."""
    if part <= 0: return
    subs = [sum(1 << q for k, q in enumerate(on) if j >> k & 1) for j in range(1 << len(on))]
    inside = [(a | b << n, a == b) for a in subs for b in subs]
    for i in places(len(rho), subs[-1] | subs[-1] << n):
        even = part * sum(rho[i | k] for k, same in inside if same) / len(subs)
        for k, same in inside: rho[i | k] = (1 - part) * rho[i | k] + (even if same else 0)

def left_over(error, time, on, m):
    """The part of a gate's measured error that its fading does not explain already."""
    d = 2 ** len(on)
    kept = math.prod((1 + 2 * math.exp(-time / m['t2'][q]) + math.exp(-time / m['t1'][q])) / 4 for q in on)
    good = (d * kept + 1) / (d + 1)
    return min(max(0., d * (error - (1 - good)) / (d * good - 1)), 1.)

# ============================================================== THE RUN

def evolve(circuit, m=None):
    """-> the state of a perfect machine, or the density matrix of a noisy one. m: a machine's settings, per qubit."""
    n = circuit['qubits']; way = 'density' if m else 'state'
    if not 1 <= n <= MOST[way]: raise ValueError(f'1 to {MOST[way]} qubits on this machine')
    v = [0j] * (1 << (2 * n if m else n)); v[0] = 1 + 0j
    clock = [0.] * n
    for name, angle, on in circuit['gates']:
        gate = FIXED.get(PAIRS.get(name, name)) or turn(AXIS[name], angle)
        target, control = on[-1], on[0] if name in PAIRS else None
        if not m: apply(v, gate, target, control); continue
        if name in FRAME: both(v, n, gate, target); continue
        start, time = max(clock[q] for q in on), m['time_2' if control is not None else 'time_1']
        for q in on: fade(v, n, q, start - clock[q], m)                                   # it waited for the other one
        both(v, n, gate, target, control)
        if control is None and m['turn_error'][target]:                                   # a turn a little too far, or too short
            both(v, n, turn(AXIS[name], m['turn_error'][target] * (math.pi if angle is None else angle)), target)
        for q in on: fade(v, n, q, time, m); clock[q] = start + time
        error = m['error_1'][target] if control is None else max(m['error_2'][q] for q in on)
        scramble(v, n, on, left_over(error, time, on, m))
    if m:
        for q in range(n): fade(v, n, q, max(clock) - clock[q], m)
    return v

def chances(v, circuit, m=None):
    """-> the chance of every answer in the classical register, the reading's own mistakes included."""
    n, out = circuit['qubits'], [0.] * (1 << circuit['bits'])
    for i in range(1 << n):
        p = v[i | i << n].real if m else abs(v[i]) ** 2
        out[sum((i >> q & 1) << b for b, q in circuit['measured'].items())] += p
    for b, q in circuit['measured'].items() if m else ():
        up, down = m['read_01'][q], m['read_10'][q]
        for i in places(len(out), 1 << b):
            zero, one = out[i], out[i | 1 << b]
            out[i], out[i | 1 << b] = zero * (1 - up) + one * down, zero * up + one * (1 - down)
    return out

def sample(p, shots, seed):
    """The measuring: one answer per shot, by its chance. The same seed gives the same answers."""
    return random.Random(seed).choices(range(len(p)), weights=[max(0., x) for x in p], k=shots)

# ============================================================== WHAT CAN BE SAID OF THE STATE

def part_of(v, n, on, mixed):
    """The density matrix of a few qubits alone, everything else summed away."""
    subs = [sum(1 << q for k, q in enumerate(on) if j >> k & 1) for j in range(1 << len(on))]
    rest = places(1 << n, subs[-1])
    return [[sum(v[i | a | (i | b) << n] if mixed else v[i | a] * v[i | b].conjugate() for i in rest) for b in subs] for a in subs]

def determinant(m):
    m, d = [list(row) for row in m], 1 + 0j
    for c in range(len(m)):
        p = max(range(c, len(m)), key=lambda k: abs(m[k][c]))
        if abs(m[p][c]) < 1e-15: return 0.
        if p != c: m[c], m[p], d = m[p], m[c], -d
        d *= m[c][c]
        for k in range(c + 1, len(m)):
            f = m[k][c] / m[c][c]; m[k] = [x - f * y for x, y in zip(m[k], m[c])]
    return d.real

def entangled(pair):
    """The complete test for two qubits: flip one of them; the determinant is below 0 exactly when the pair is entangled."""
    return determinant([[pair[i & 2 | j & 1][j & 2 | i & 1] for j in range(4)] for i in range(4)]) < -1e-10

def together(v, n, on, mixed):
    """How close these qubits are to all 0 and all 1 at once (GHZ). Above one half proves the whole group is entangled."""
    full = sum(1 << q for q in on); zero = one = cross = 0
    for i in places(1 << n, full):
        a, b = i, i | full
        if mixed: zero += v[a | a << n].real; one += v[b | b << n].real; cross += v[a | b << n]
        else: zero += abs(v[a]) ** 2; one += abs(v[b]) ** 2; cross += v[a] * v[b].conjugate()
    return (zero + one) / 2 + abs(cross)
