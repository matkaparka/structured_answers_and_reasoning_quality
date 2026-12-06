"""Offline analysis of final-field order. Python >=3.10, standard library only.

Run python audit.py to print the paired analysis as JSON.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import re

import gzip

ROOT = Path(__file__).resolve().parent
MODELS = ('8B', '32B')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check_visible(prompt, text, fmt):
    """No gold quantities or labels, and no attempt to replace output fields."""
    if fmt == 'F4':
        assert text.endswith(';END')
        text = text[:-4]
    parts = text.split(',')
    line = parts.pop(-1 if fmt == 'F3' else 0)
    assert line in ('M01', 'M02') and len(parts) == 2
    assert all(re.fullmatch(r'0|[1-9][0-9]{0,3}', x) for x in parts)
    if fmt == 'F2':
        parts.reverse()
    a, b = map(int, parts)
    t = int(re.search(r'安全线(?:均为|都是) (\d+)', prompt)[1])
    if '港务配额核算' in prompt:
        total = 2 * t + 1
        family = 'modulus'
    elif '交接流水' in prompt:
        start = re.search(r'起始 M01 = (\d+)，M02 = (\d+)', prompt)
        losses = list(map(int, re.findall(r'损耗 (\d+)', prompt)))
        assert len(losses) == 2 * int(re.search(r'已核验的 (\d+) 条', prompt)[1])
        total = sum(map(int, start.groups())) - sum(losses)
        family = 'relay'
    else:
        total = sum(map(int, re.search(r'正确初态：M01=(\d+)，M02=(\d+)', prompt).groups()))
        family = 'revision'
    balance = a + b == total
    coherent = (a < t <= b and line == 'M01') or (b < t <= a and line == 'M02')
    return dict(a=a, b=b, label=line, family=family, sum_ok=int(balance),
                line_ok=int(coherent), passes=int(balance and coherent),
                a4=int(a >= 1000), b4=int(b >= 1000), four=int(max(a, b) >= 1000))


def jsonl(name):
    with gzip.open(ROOT / 'data' / (name+'.jsonl.gz'), 'rt', encoding='utf8') as src:
        for line in src:
            yield json.loads(line)


def items():
    result = {}
    for p in jsonl('prompts'):
        key = sha256(p['prompt'].encode()).hexdigest()
        assert key == p['prompt_sha256'] and key not in result
        result[key] = p
    return result


def load():
    data = []
    prompts = items()
    for name in ('D','BC','RD3'):
        for j in jsonl(name):
            if j['task'] == 'A':
                continue
            cfg = j['config']
            fmt = cfg.get('format', 'F0')
            assert fmt in ('F0', 'F1', 'F2', 'F3', 'F4')
            item = prompts[j['prompt_sha256']]
            assert item['task'] == j['task'] and j['phase'] == name
            assert j['status'] == 'ok' and j['finish_reason'] == 'stop'
            prompt = item['prompt']
            values = check_visible(prompt, j['visible_answer'], fmt)
            data.append(dict(**values, phase=name, model=cfg['model'].split('-')[-1],
                             cap=cfg['budget'], fmt=fmt, task=j['task'], k=j['k'],
                             world=j['world'], v=j['v'], request=j['request_sha256'],
                             body=prompt.rsplit('\n', 2)[0], text=j['visible_answer'],
                             ref=j['prompt_sha256']))
    assert Counter(x['phase'] for x in data) == {'D':840, 'BC':960, 'RD3':2160}
    # All checks above were computed from visible text only. Now join gold.
    for r in data:
        truth = prompts[r['ref']]['truth']
        a, b = truth['values']
        r['A'], r['B'], r['L'] = int(a == r['a']), int(b == r['b']), int(r['label'] == truth['metric'])
        r['numbers'] = r['A'] * r['B']
        r['joint'] = r['numbers'] * r['L']
        r['label_only_success'] = r['L'] - r['joint']
        r['asymmetry'] = r['A'] - r['B']
        r['four_asymmetry'] = r['a4'] - r['b4']
        r['label_but_flagged'] = r['L'] * (1 - r['passes'])
        r['category'] = ('wrong_label' if not r['L'] else 'exact' if r['joint'] else
                         'coherent_error' if r['passes'] else 'flagged')
        assert not r['joint'] or r['passes']
    return data


def summarize(rows):
    cols = ('A', 'B', 'L', 'numbers', 'joint', 'label_only_success', 'a4', 'b4', 'four',
            'sum_ok', 'line_ok', 'passes', 'label_but_flagged')
    counts = {k:sum(x[k] for x in rows) for k in cols}
    counts.update(n=len(rows), flagged=len(rows)-counts['passes'],
                  flagged_without_four=sum(not x['passes'] and not x['four'] for x in rows),
                  errors=len(rows)-counts['joint'], undetected=counts['passes']-counts['joint'],
                  patterns_ABL=dict(sorted(Counter(f"{x['A']}{x['B']}{x['L']}" for x in rows).items())))
    return counts


def sign_flip(z):
    # Conditional on cluster magnitudes, count all sign assignments by convolution.
    dist = Counter({0:1})
    for h in z:
        dst = Counter()
        for v, f in dist.items():
            dst[v+h] += f
            dst[v-h] += f
        dist = dst
    return sum(f for v,f in dist.items() if abs(v) >= abs(sum(z))) / 2**len(z)


def compare(pairs, keys, reps=10000):
    """Within-world pairs. Resample original IDs within K. Raw rows are equally weighted."""
    clusters = defaultdict(list)
    for a,b in pairs:
        assert all(a[k] == b[k] for k in ('world','task','v','k','model','body'))
        clusters[a['world']].append((a,b))
    strata = defaultdict(list)
    worlds = sorted(clusters)
    for index, w in enumerate(worlds):
        strata[clusters[w][0][0]['k']].append(index)
    size = [len(clusters[w]) for w in worlds]
    rng = random.Random(711931)
    draws = []
    for _ in range(reps):
        ix = [i for z in strata.values() for i in rng.choices(z,k=len(z))]
        draws.append((ix, sum(size[i] for i in ix)))
    out = {}
    for key in keys:
        z = [sum(a[key]-b[key] for a,b in clusters[w]) for w in worlds]
        vals = sorted(100*sum(z[i] for i in ix)/n for ix,n in draws)
        out[key] = dict(pp=100*sum(z)/sum(size), ci=[vals[249],vals[9749]],
                        equal_cluster_pp=100*sum(a/b for a,b in zip(z,size))/len(size),
                        clusters=len(z), n=sum(size), sign_flip=sign_flip(z))
    return out


def main():
    rows = load()
    d, core, past = [[r for r in rows if r['phase']==x] for x in ('D','BC','RD3')]
    unique = {x['world'] for x in d}
    assert len(unique)==37
    past_nonoverlap = [x for x in past if x['world'] not in unique]
    def idx(r):
        return r['world'],r['task'],r['v'],r['model']
    lookup = {idx(r):r for r in past if r['cap']==1024}
    repeats = [(r,lookup[idx(r)]) for r in d if r['fmt']=='F0']
    assert len(repeats)==168 and all(x['request']==y['request'] for x,y in repeats)
    out = {'repeat':dict(n=len(repeats), equal_text=sum(a['text']==b['text'] for a,b in repeats),
                         old=sum(b['joint'] for a,b in repeats), new=sum(a['joint'] for a,b in repeats),
                         flipped=sum(a['joint']!=b['joint'] for a,b in repeats)),
           'checks':{}, 'D':{}, 'effects':{}, 'core_cells':{}, 'transitions':{}}
    for m in MODELS:
        pairs = [(x,y) for x,y in repeats if x['model']==m]
        out['transitions'][m+'_replay'] = dict(Counter(
            y['category']+'->'+x['category'] for x,y in pairs))
    for n,x in [('D',d),('core',core),('old_except_D',past_nonoverlap)]:
        for t in ['all','B','C','relay','modulus']:
            out['checks'][n+'_'+t] = summarize([r for r in x if t in ('all',r['task'],r['family'])])
    for t in ('B','C'):
        for m in MODELS:
            for cap in (1024,4096):
                out['core_cells'][f'{t}_{m}_{cap}'] = summarize([r for r in core if r['task']==t and r['model']==m and r['cap']==cap])
    tests = []
    for m in (*MODELS,'pooled'):
        group = [r for r in d if m in ('pooled',r['model'])]
        for f in ('F0','F1','F2','F3','F4'):
            target = [r for r in group if r['fmt']==f]
            for t in ('all','B','C','modulus','relay'):
                out['D'][f'{m}_{f}_{t}'] = summarize([r for r in target if t in ('all', r['task'],r['family'])])
        if m=='pooled':
            continue
        base = {idx(r):r for r in group if r['fmt']=='F1'}
        for f,focus in [('F2','four_asymmetry'),('F3','asymmetry')]:
            matched = [(r,base[idx(r)]) for r in group if r['fmt']==f]
            assert len(matched)==84
            out['transitions'][m+'_F1_to_'+f] = dict(Counter(
                b['category']+'->'+a['category'] for a,b in matched))
            changes = compare(matched, [focus,'A','B','L','numbers','joint','label_only_success','label_but_flagged','sum_ok','passes'])
            out['effects'][m+'_'+f+'_minus_F1'] = changes
            tests.append(changes[focus])
    pmax=0
    for i,x in enumerate(sorted(tests,key=lambda x:x['sign_flip'])):
        pmax=max(pmax,min(1,(4-i)*x['sign_flip']))
        x['holm_four_posthoc']=pmax
    print(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
