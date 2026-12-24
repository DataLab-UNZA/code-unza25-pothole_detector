"""Turns the filter's scores and the reviewer's answers into the lists that the app reads:
backend/services/false_markers.json and backend/services/on_vehicle.json.
  python3 write_hidden_lists.py                 # the scores in this folder: scores-20261224.csv and runs/*.csv
  python3 write_hidden_lists.py scores.csv      # other scores for the first 26 runs (after `false_marker_filter.py fit`), and runs/*.csv
`false_marker_filter.py run <job folder>` does this for a new run.
The reviewer's answer counts more than the filter: a marker answered road damage or repaired patch is never hidden by the filter; one
answered no damage or on a vehicle is hidden, whatever its score. Unclear ones follow the filter."""
import json
import sys

import pandas as pd

import false_marker_filter as f

KEPT = {'q169', 'q202', 'q216'}  # answered "on a vehicle" in check 2, but they seem to show road (HOWTO §37)
S = f.ROOT / 'backend' / 'services'


def every_answer():
    a = pd.read_csv(f.CHECKS / 'shown_markers-20261224.csv')
    a = a[~a.photo.isin(KEPT)][['id', 'final_answer']].rename(columns={'final_answer': 'answer'})
    b = f.answers()[['id', 'answer']]
    b = b[~b.id.isin(pd.read_csv(f.CHECKS / 'shown_markers-20261224.csv').id)]
    c = pd.read_csv(f.CHECKS / 'shown_markers_check_4-20261224.csv')
    return pd.concat([a, b, c[c.part == 'fresh'][['id', 'answer']]]).set_index('id').answer


def main(scores=f.HERE / 'scores-20261224.csv'):
    s = pd.concat([pd.read_csv(p, dtype={'id': str}) for p in (scores, *sorted(f.RUNS.glob('*.csv')))]).set_index('id').hide
    assert s.index.is_unique, 'a marker is in two files of scores'
    a = every_answer()
    assert a.index.is_unique
    low = set(s.index[s == 1])
    seen = lambda *k: set(a.index[a.isin(k)])
    old = json.loads((S / 'on_vehicle.json').read_text(encoding='utf-8'))
    old['ids'] = sorted(set(old['ids']) | seen('vehicle'))
    (S / 'on_vehicle.json').write_text(json.dumps(old, indent=0, ensure_ascii=False) + '\n', encoding='utf-8')
    checked = seen('no_damage')
    out = {'note': 'Markers whose close-up photo shows no road damage (HOWTO §38). checked: seen by Lighton Phiri, December 24, 2026. '
                   'filter: found by evaluation/false_marker_filter; written by write_hidden_lists.py, do not edit by hand.',
           'checked': sorted(checked), 'filter': sorted(low - checked - seen('damage', 'patch', 'vehicle') - set(old['ids']))}
    (S / 'false_markers.json').write_text(json.dumps(out, indent=0, ensure_ascii=False) + '\n', encoding='utf-8')
    print({k: len(v) for k, v in out.items() if k != 'note'}, 'on a vehicle', len(old['ids']), 'kept although the filter would hide them', len(low & seen('damage', 'patch')))


if __name__ == '__main__':
    main(*sys.argv[1:2])
