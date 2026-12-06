import gzip
import hashlib
import json
from pathlib import Path
from collections import defaultdict


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_row(row):
    """Recompute every published synthetic score without project dependencies."""
    t = row['truth']
    a, b = [json.loads(x['visible_answer']) for x in row['turns']]
    for x in row['turns']:
        require(hashlib.sha256(x['user'].encode()).hexdigest() == x['prompt_sha256'], 'prompt')
    for answer, gold in [(a, t['r1']), (b, t['r2'])]:
        require(set(answer) == set(gold), 'schema')
        for k in ('actions', 'evidence'):
            if k in answer:
                require(len(set(answer[k])) == len(answer[k]), 'duplicate ID')
                answer[k] = sorted(answer[k])
    claims = {p: b['claims'][p] == v for p, v in t['r2']['claims'].items()}
    ledgers = {p: b['ledger'][p] in v for p, v in t['r2']['ledger'].items()}
    f1 = {k: a[k] in v if k in ('actions', 'evidence') else a[k] == v
          for k, v in t['r1'].items()}
    f2 = {k: b[k] in v if k == 'actions' else b[k] == v for k, v in t['r2'].items()}
    f2['ledger'] = all(ledgers.values())
    m = [k for k in t['changed'] if f1[k] and (k != 'actions' or a[k] not in t['r2'][k])]
    u = [k for k in t['unchanged'] if f1[k]]
    unknown = [p for p, v in t['r2']['claims'].items() if v == '信息不足']
    keep = f1['actions'] and a['actions'] in t['r2']['actions']
    checks = {
        'r1_fields_correct': f1, 'r2_fields_correct': f2, 'r2_claims_correct': claims,
        'r2_ledgers_correct': ledgers, 'r2_joint_exact': int(all(f2.values())),
        'missed_update': [sum(not f2[k] and a[k] == b[k] for k in m), len(m)],
        'wrong_revision': [sum(not f2[k] and a[k] != b[k] for k in m), len(m)],
        'changed_invariant': [sum(not f2[k] and a[k] != b[k] for k in u), len(u)],
        'overclaim': [sum(not claims[p] for p in unknown), len(unknown)],
        'active_wrong_action': [int(keep and not f2['actions']), int(keep)],
    }
    require(row['score'] == checks, 'score mismatch')
    if row['world'].startswith('rd2-'):
        def stat(value, eligible):
            return [int(eligible and value), int(eligible)]
        delta_ok = f1['metric'] and f2['metric'] and a['metric'] == b['metric'] and not f1['value']
        known = [p for p in claims if p not in unknown]
        extra = {
            'r2_unknown': [sum(claims[p] for p in unknown), len(unknown)],
            'r2_known_not_unknown': [sum(b['claims'][p] != '信息不足' for p in known), len(known)],
            'delta_match': stat(b['value'] - a['value'] == t['r2']['value'] - t['r1']['value'], delta_ok),
            'empty1': stat(not a['actions'], all(t['r1']['actions'])),
            'empty2': stat(not b['actions'], all(t['r2']['actions'])),
            'retain_action_wrong': checks['active_wrong_action'],
        }
        for field in ('metric', 'reserve'):
            extra['retain_' + field + '_wrong'] = stat(not f2[field], f1[field] and t['r1'][field] == t['r2'][field])
        extra['active_wrong_any'] = [sum(extra['retain_' + k + '_wrong'][i] for k in ('metric', 'reserve', 'action'))
                                     for i in (0, 1)]
        require(row['diagnostics'] == extra, 'RD2 diagnostic mismatch')


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        check_row(row)
        c = row['config']
        groups[(c['model'].split('Qwen3-')[-1], c['condition'], c['budget'])].append(
            {**row['score'], **row.get('diagnostics', {})})
    result = []
    for (model, condition, budget), scores in sorted(groups.items()):
        n = len(scores)
        cell = {'model': model, 'condition': condition, 'budget': budget, 'pairs': n,
                'r2_joint': [sum(s['r2_joint_exact'] for s in scores), n]}
        if condition in ('C0', 'C0-Audit'):
            cell['r1_exact'] = [sum(all(s['r1_fields_correct'].values()) for s in scores), n]
        for field in ('metric', 'value', 'reserve', 'actions', 'evidence'):
            if field == 'metric' and condition in ('C1', 'C2', 'C3'):
                continue
            if field == 'evidence' and condition in ('C2', 'C3'):
                continue
            cell['r1_' + field] = [sum(s['r1_fields_correct'][field] for s in scores), n]
        for field in ('metric', 'value', 'reserve', 'actions', 'claims', 'ledger'):
            cell['r2_' + field] = [sum(s['r2_fields_correct'][field] for s in scores), n]
        for field in sorted(k for k in scores[0] if isinstance(scores[0][k], list)):
            cell[field] = [sum(s[field][i] for s in scores) for i in (0, 1)]
        result.append(cell)
    return result


def verify():
    folder = Path(__file__).resolve().parent
    for name, count in [('rd1_core', 540), ('rd1_diagnostic', 108), ('rd2_core', 540)]:
        rows = [json.loads(line) for line in gzip.decompress((folder / (name + '.jsonl.gz')).read_bytes()).decode('utf8').splitlines()]
        require(len(rows) == count, name)
        require(summarize(rows) == read(folder / 'summary.json')[name], name)
        print(name, count, 'two-turn records verified')
    transfer = read(folder / 'transfer_summary.json')
    for kind, n in [('main', 180), ('diagnostics', 4)]:
        require(sum(x['pairs'] for x in transfer[kind]['cells']) == n, kind)
        for cell in transfer[kind]['cells']:
            for k in 'DEU':
                require(cell['counts'][k][1] == cell['pairs'] * 2, k)
    print('Transfer aggregate denominators checked. Private observations excluded.')


if __name__ == '__main__':
    verify()
