"""THE DRIFT: how a machine moves away from its last calibration. A slow wander plus jumps that come and go, both seen on
real superconducting qubits; the sizes here are our own choice, not measured on a real machine."""
import math, random

DAYS, STEP = 14, .25                                                   # hours between two moments
STEPS = int(DAYS * 24 / STEP)
DRIFT = {'turn_sd': .012, 'turn_hours': 30., 'jump_hours': 96., 'turn_jump': .03, 'read_jump': .08, 'back_hours': 8.}

def history(m, seed, on=True):
    """What the machine truly does: a slow wander that always pulls back, and jumps that come and go."""
    r, d, out = random.Random(seed), DRIFT, []
    pull = math.exp(-STEP / d['turn_hours']); kick = d['turn_sd'] * math.sqrt(1 - pull * pull)
    for q in range(len(m['t1'])):
        slow, tj, rj, line = r.gauss(0, d['turn_sd']), 0., 0., []
        for _ in range(STEPS):
            slow = slow * pull + r.gauss(0, kick)
            tj = (0. if r.random() < STEP / d['back_hours'] else tj) if tj else (r.choice((-1, 1)) * d['turn_jump'] if r.random() < STEP / d['jump_hours'] else 0.)
            rj = (0. if r.random() < STEP / d['back_hours'] else rj) if rj else (d['read_jump'] if r.random() < STEP / d['jump_hours'] else 0.)
            line.append((slow + tj, m['read_01'][q] + rj / 2, m['read_10'][q] + rj) if on else (0., m['read_01'][q], m['read_10'][q]))
        out.append(line)
    return out

def after(m, hours, seed=1):
    """The machine's settings so many hours after its calibration."""
    line = history(m, seed); t = min(int(hours / STEP), STEPS - 1); out = dict(m)
    for k, key in enumerate(('turn_error', 'read_01', 'read_10')):
        low = -.5 if k == 0 else 0.
        out[key] = [min(.5, max(low, m[key][q] + line[q][t][k] - line[q][0][k])) for q in range(len(m['t1']))]
    return out

def louder(m, times):
    """The same machine with every kind of noise so many times stronger."""
    out = {**m, **{k: [min(.5, x * times) for x in m[k]] for k in ('error_1', 'error_2', 'read_01', 'read_10')}}
    return {**out, **{k: [x / times for x in m[k]] for k in ('t1', 't2')}, 'turn_error': [max(-.5, min(.5, x * times)) for x in m['turn_error']]}
