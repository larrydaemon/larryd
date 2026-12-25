"""THE RACE: when should a drifting machine be calibrated again? Four ways, the same drift for all of them.
  nothing ....... calibrated once, at the start
  clock ......... again every so many hours; the best interval wins its place
  probes ........ one simple method of many: small circuits, and a running tally (CUSUM) that says CLEAN or DRIFT
  perfect ....... always knows the true settings, for free: the floor nobody can beat
What drifts: how far each gate turns, and how each qubit is misread. T1, T2 and the gates' own errors stay as they are. A
calibration heals nothing: it measures the machine as it is now, and gates and readings are corrected by that until it moves
again. Both sides are tuned on one set of drift histories and scored on others. The drift model and the prices are our choice."""
import json, math, os, random, statistics, sys
from multiprocessing import Pool
import door, quantum as Q
from drift import DAYS, STEP, STEPS, history as drifting

PRICES, BUDGETS = (1_000, 10_000, 100_000), (.5, 1, 2, 4, 8)           # shots a calibration costs; budgets in calibrations a day
CLOCKS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 36, 48, 72, 168)
PROBES = [(e, s, h) for e in (.5, 1, 2, 4) for s in (90, 300, 900) for h in (3, 5, 8, 14)]     # hours apart, shots, the alarm's height
LONG = 9                                                               # quarter turns in the turning probe
M = door.machine('noisy')['settings']; N = 8
GRID, WIDE = 200, .2

def table(gates):
    """The chance of a 1 after these gates, for every turn error on a grid: the simulator itself, once per qubit."""
    c = Q.read(f'qubit[1] q; bit[1] c; {gates} c = measure q;'); out = []
    for q in range(N):
        m = {**{k: [M[k][q]] for k in door.LISTS}, 'time_1': M['time_1'], 'time_2': M['time_2'], 'read_01': [0.], 'read_10': [0.]}
        out.append([Q.evolve(c, {**m, 'turn_error': [WIDE * (2 * i / GRID - 1)]})[3].real for i in range(GRID + 1)])
    return out
def at(row, e):
    x = min(max((e / WIDE + 1) * GRID / 2, 0), GRID - 1e-9); i = int(x); return row[i] + (row[i + 1] - row[i]) * (x - i)
QUARTER = 'rx(pi/2) q[0]; '
T = {'turns': table(QUARTER * LONG), 'one': table('x q[0];'), 'job': table(QUARTER * 5)}
IDEAL = {'one': 1., 'job': .5}

def seen(p, up, down): return p * (1 - down) + (1 - p) * up
def wrong(q, true, known):
    """How far the corrected answers of two small jobs are from the right ones."""
    bad = 0
    for k, ideal in IDEAL.items():
        p = seen(at(T[k][q], true[0] - known[0]), true[1], true[2]); bad += abs((p - known[1]) / (1 - known[1] - known[2]) - ideal)
    return bad / len(IDEAL)

def play(way, seed, on=True):
    """-> (mean error, calibrations a day, probe shots a day)."""
    line, r = drifting(M, seed, on), random.Random(f'{way}{seed}'); known = [None] * N; bad = asked = again = 0
    def calibrate(t):                                                  # measured with 3,000 shots, so not perfectly
        for q in range(N):
            e, a, b = line[q][t]; known[q] = (e + r.gauss(0, .5 / math.sqrt(1000) / (LONG * math.pi / 4)), max(0., a + r.gauss(0, math.sqrt(a * (1 - a) / 1000))), max(0., b + r.gauss(0, math.sqrt(b * (1 - b) / 1000))))
        for q in range(N): expect[q] = [seen(T['turns'][q][GRID // 2], *known[q][1:]), seen(T['one'][q][GRID // 2], *known[q][1:]), known[q][1]]; tally[q] = [[0., 0.] for _ in range(3)]
    expect, tally = [None] * N, [None] * N; calibrate(0)
    for t in range(STEPS):
        if way[0] == 'perfect': bad += sum(wrong(q, line[q][t], line[q][t]) for q in range(N)); continue
        if way[0] == 'clock' and t and t % int(way[1] / STEP) == 0: calibrate(t); again += 1
        if way[0] == 'probes' and t and t % int(way[1] / STEP) == 0:
            each, drift = way[2] // 3, False; asked += way[2]
            for q in range(N):
                e, a, b = line[q][t]; truth = (seen(at(T['turns'][q], e - known[q][0]), a, b), seen(at(T['one'][q], e - known[q][0]), a, b), a)
                for k in range(3):
                    x = expect[q][k]; z = (r.binomialvariate(each, min(1., max(0., truth[k]))) - each * x) / math.sqrt(each * max(x * (1 - x), .5 / each))
                    up, down = tally[q][k]; tally[q][k] = [max(0., up + z - .5), max(0., down - z - .5)]; drift |= max(tally[q][k]) > way[3]
            if drift: calibrate(t); again += 1
        bad += sum(wrong(q, line[q][t], known[q]) for q in range(N))
    return bad / STEPS / N, again / DAYS, asked / DAYS

def one(a): return play(*a)
def mean(rows): return [statistics.fmean(x) for x in zip(*rows)]

def main():
    ways = [('perfect',), ('nothing',)] + [('clock', c) for c in CLOCKS] + [('probes', *p) for p in PROBES]
    tune, score = range(1000, 1016), range(5000, 5048)
    with Pool(8) as pool:
        got = pool.map(one, [(w, s) for w in ways for s in tune], 8); tuned = {w: mean(got[i * len(tune):(i + 1) * len(tune)]) for i, w in enumerate(ways)}
        picks = {}
        for price in PRICES:
            for b in BUDGETS:
                for side in ('clock', 'probes'):                       # the best setting that stays within the budget; doing nothing is always allowed
                    fits = [w for w in ways if w[0] in (side, 'nothing') and tuned[w][1] * price + tuned[w][2] <= b * price]
                    picks[price, b, side] = min(fits, key=lambda w: tuned[w][0])
        need = sorted(set(picks.values()) | {('perfect',), ('nothing',)}, key=str)
        got = pool.map(one, [(w, s) for w in need for s in score], 8); rows = {w: got[i * len(score):(i + 1) * len(score)] for i, w in enumerate(need)}
        calm = [w for w in need if w[0] == 'probes']; quiet = pool.map(one, [(w, s, False) for w in calm for s in list(score)[:16]], 8)
    floor = mean(rows[('perfect',)])[0]; out = {'floor': floor, 'nothing': mean(rows[('nothing',)])[0], 'days': DAYS, 'histories': len(score), 'races': []}
    for price in PRICES:
        for b in BUDGETS:
            line = {'price': price, 'budget': b}
            for side in ('clock', 'probes'):
                w = picks[price, b, side]; e, a, s = mean(rows[w]); line[side] = {'setting': w, 'error': e, 'shots': a * price + s, 'again': a}
            gap = [x[0] - y[0] for x, y in zip(rows[picks[price, b, 'clock']], rows[picks[price, b, 'probes']])]
            line['gap'], line['give'] = statistics.fmean(gap), 1.96 * statistics.stdev(gap) / math.sqrt(len(gap))
            line['winner'] = 'none' if abs(line['gap']) <= line['give'] else 'probes' if line['gap'] > 0 else 'clock'; out['races'].append(line)
    out['calm'] = {str(w): mean(quiet[i * 16:(i + 1) * 16])[1] for i, w in enumerate(calm)}
    with open(os.path.join(door.HERE, 'race.json'), 'w') as fh: json.dump(out, fh, indent=1)
    print(f"floor {floor:.4f}  nothing {out['nothing']:.4f}")
    for l in out['races']: print(l['price'], l['budget'], *(f"{s}: {l[s]['error']:.4f} {l[s]['setting'][1:]} {l[s]['shots']:.0f}/day" for s in ('clock', 'probes')), l['winner'], f"{l['gap']:.4f}+-{l['give']:.4f}", sep=' | ')
    print('drift off, calibrations a day:', out['calm'])
if __name__ == '__main__': main()
