"""Offline release checks and score reconstruction. Python 3.10+, no dependencies."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import argparse
import csv
import json
from pathlib import Path
import re
import sys

import audit
import independence
from verify_tasks import verify
from history.verify_history import verify as check_history

ROOT = Path(__file__).resolve().parent
SIZES = {'D':840, 'BC':960, 'RD3':3240, 'extension':48, 'RD3-cal':324, 'RD31-cal':120}


def integrity():
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        expected, name = line.split('  ', 1)
        assert sha256((ROOT/name).read_bytes()).hexdigest() == expected, name


def early_calibration():
    with (ROOT/'history/calibration/calibration_outcomes.csv').open(encoding='utf8',newline='') as f:
        rows = list(csv.DictReader(f))
    status = Counter(r[key] for r in rows for key in ('r1_status','r2_status'))
    assert len(rows) == 216 and status['unsent'] == 13 and sum(status.values()) == 432
    assert status['format_error'] == 87 and status['truncated'] == 14 and status['invalid_visible'] == 1
    assert sum(int(r['paired_valid']) for r in rows) == 158
    assert sum(int(r['r2_joint_given_paired_valid'] or 0) for r in rows) == 0
    print('Early calibration status counts checked for 419 submitted turns')


def scores():
    items = audit.items()
    assert len(items) == 1206
    for p in items.values():
        verify(p['prompt'], p['truth'], p['task'])
    print(len(items), 'unique prompt texts verified against independent solutions')
    seen, used, rows = set(), set(), []
    for phase, size in SIZES.items():
        jobs = list(audit.jsonl(phase))
        assert len(jobs) == size
        for j in jobs:
            key = (phase, j['id'])
            assert key not in seen and j['phase'] == phase
            seen.add(key)
            used.add(j['prompt_sha256'])
            assert j['status'] == 'ok' and j['finish_reason'] == 'stop'
            p = items[j['prompt_sha256']]
            assert p['task'] == j['task']
            answer, cfg, truth = j['visible_answer'], j['config'], p['truth']
            fmt = 'bits' if j['task']=='A' else cfg.get('format','F0')
            row = dict(phase=phase, id=j['id'], world=j['world'], task=j['task'], variant=j['v'],
                       width=j['k'], model=cfg['model'].split('-')[-1], budget=cfg['budget'],
                       format=fmt, prompt_sha256=j['prompt_sha256'], answer=answer)
            if fmt == 'bits':
                assert re.fullmatch('[01]{24}',answer)
                row['exact'] = int(answer == truth['bits'])
                for k, x, y in [('tp','1','1'),('fp','1','0'),('fn','0','1')]:
                    row[k] = sum(a == x and b == y for a,b in zip(answer,truth['bits']))
            else:
                parsed = audit.check_visible(p['prompt'], answer, fmt)
                a,b = truth['values']
                row.update(correct_M01=int(parsed['a']==a), correct_M02=int(parsed['b']==b),
                           correct_label=int(parsed['label']==truth['metric']), sum_ok=parsed['sum_ok'],
                           threshold_ok=parsed['line_ok'])
                row['exact'] = row['correct_M01'] * row['correct_M02'] * row['correct_label']
                assert not row['exact'] or parsed['passes']
            rows.append(row)
    assert used == set(items)
    missing = [json.loads(s) for s in (ROOT/'data/unsubmitted.jsonl').read_text('utf8').splitlines()]
    assert len(missing) == len({j['id'] for j in missing}) == 48
    for j in missing:
        assert j['phase'] == 'extension' and j['config']['model'].endswith('-32B')
        assert (j['phase'],j['id']) not in seen and j['prompt_sha256'] in used
    print(len(rows), 'single-turn responses scored, 48 unsubmitted cells kept separate')
    return rows


def csv_text(rows):
    sink = StringIO()
    writer = csv.DictWriter(sink, fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
                            lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return sink.getvalue()


def grouped(rows):
    keys = ['phase','task','model','budget','format']
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    for group, members in sorted(groups.items()):
        yield {**dict(zip(keys,group)), 'n':len(members),
               **{k:sum(r[k] for r in members) if k in members[0] else ''
                  for k in ('exact','correct_label','correct_M01','correct_M02','sum_ok','threshold_ok','tp','fp','fn')}}


def main():
    if not __debug__:
        sys.exit('Run without -O so verification is enabled.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='Write new files into a fresh directory')
    opt = parser.parse_args()
    integrity()
    early_calibration()
    check_history()
    rows = scores()
    summary = csv_text(list(grouped(rows)))
    buf = StringIO()
    with redirect_stdout(buf):
        audit.main()
    obj = json.loads(buf.getvalue())
    sens = independence.analyse(audit.load())
    for name, value in [('audit.json',obj),('sensitivity.json',sens)]:
        assert audit.read(ROOT/'results'/name) == value, name
    assert summary == (ROOT/'results/cells.csv').read_text(encoding='utf8')
    print('Matched reference counts, paired intervals, transitions and subset sensitivity.')
    for model in ('8B','32B'):
        for fmt in ('F1','F3'):
            block = obj['D'][f'{model}_{fmt}_all']
            print(model, fmt, 'label', block['L'], 'joint', block['joint'], 'of', block['n'])
    if opt.out:
        opt.out.mkdir(parents=True,exist_ok=False)
        for name, value in [('audit.json',obj),('sensitivity.json',sens)]:
            (opt.out/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n',encoding='utf8',newline='\n')
        for name, content in [('scores.csv',csv_text(rows)),('cells.csv',summary)]:
            (opt.out/name).write_text(content,encoding='utf8',newline='\n')


if __name__ == '__main__':
    main()
