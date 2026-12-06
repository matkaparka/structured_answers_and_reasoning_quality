"""Post hoc paired sensitivity checks using existing format-study responses only.

Run as a script beside audit.py, or import analyse() and pass audit.load() rows.
The subset fractions describe a finite set of choices. They are neither tests of
statistical significance nor independent replication probabilities.
"""
from collections import Counter, defaultdict
import json

if __package__:
    from .audit import load
else:
    from audit import load


def matched(rows, model):
    lookup = defaultdict(dict)
    for r in rows:
        if r['phase'] != 'D' or r['model'] != model or r['fmt'] not in ('F1', 'F3'):
            continue
        key = r['world'], r['task'], int(r['v'])
        assert r['fmt'] not in lookup[key]
        lookup[key][r['fmt']] = r
    assert len(lookup) == 84
    pairs = []
    for (world, task, side), formats in sorted(lookup.items()):
        a, b = formats['F1'], formats['F3']
        assert a['body'] == b['body']
        pairs.append((world, task, side, int(a['L']), int(b['L']),
                      int(a['joint']), int(b['joint'])))
    return pairs


def summary(pairs):
    n = len(pairs)
    result = {'inputs': n, 'base_ids': len({r[0] for r in pairs})}
    for key, i in [('label', 3), ('full_record', 5)]:
        x, y = sum(r[i] for r in pairs), sum(r[i + 1] for r in pairs)
        result[key] = {'F1': x, 'F3': y, 'delta_pp': 100 * (y-x)/n}
    return result


def selection_sensitivity(pairs):
    """Choose one matched input per base ID, uniformly among its 2 or 4 options.

    Convolution counts every selection exactly. Both formats use the same input.
    Each state stores the two F3-minus-F1 net counts across IDs processed so far.
    """
    by_id = defaultdict(list)
    for world, _, _, l1, l3, j1, j3 in pairs:
        by_id[world].append((l3-l1, j3-j1))
    n = len(by_id)
    dist = Counter({(0, 0): 1})
    count = 1
    for world, choices in sorted(by_id.items()):
        assert len(choices) in (2, 4)
        count *= len(choices)
        updated = Counter()
        for (l, j), multiplicity in dist.items():
            for dl, dj in choices:
                updated[l+dl, j+dj] += multiplicity
        dist = updated
    assert sum(dist.values()) == count
    def counts(predicate):
        hits = sum(mult for (l, j), mult in dist.items() if predicate(l, j))
        return {'count': hits, 'fraction': hits/count}
    def marginal(i):
        return {'min_delta_hits': min(state[i] for state in dist),
                'max_delta_hits': max(state[i] for state in dist),
                'mean_delta_pp': 100 * sum(s[i]*m for s,m in dist.items()) / (n * count)}
    return {'base_ids': n, 'selections': count,
            'label': marginal(0), 'full_record': marginal(1),
            'more_correct_labels': counts(lambda l,j: l > 0),
            'fewer_correct_records': counts(lambda l,j: j < 0),
            'both_strict_directions': counts(lambda l,j: l > 0 and j < 0)}


def analyse(rows):
    rows = list(rows)
    out = {'comparison': 'F3 minus F1',
           'interpretation': 'Exploratory sensitivity to input selection within observed base IDs. '
                             'Subsets overlap. Fractions are not p-values, confidence levels, or '
                             'probabilities of replication on new data.'}
    for model in ('8B', '32B'):
        pairs = matched(rows, model)
        worlds = {r[0] for r in pairs}
        tasks = {t:{r[0] for r in pairs if r[1] == t} for t in ('B', 'C')}
        overlap = tasks['B'] & tasks['C']
        assert (len(worlds), len(overlap)) == (37, 5)
        rest = [r for r in pairs if r[0] not in overlap]
        assert len(rest) == 64
        views = {'all': pairs, 'drop_shared_ids': rest}
        for t in tasks:
            views['task_'+t] = [r for r in pairs if r[1] == t]
        for v in (0, 1):
            views[f'side_{v}'] = [r for r in pairs if r[2] == v]
            one = [r for r in rest if r[2] == v]
            assert len(one) == len({r[0] for r in one}) == 32
            views[f'drop_shared_ids_side_{v}'] = one
        leave = [summary([r for r in pairs if r[0] != w]) for w in sorted(worlds)]
        bounds = {}
        for key in ('label', 'full_record'):
            vals = [s[key]['delta_pp'] for s in leave]
            bounds[key] = [min(vals), max(vals)]
        out[model] = {'subsets': {k:summary(z) for k,z in views.items()},
                      'leave_one_id_out_delta_pp_range': bounds,
                      'one_input_per_id': selection_sensitivity(pairs),
                      'one_input_per_unshared_id': selection_sensitivity(rest)}
    return out


if __name__ == '__main__':
    print(json.dumps(analyse(load()), indent=2, sort_keys=True))
