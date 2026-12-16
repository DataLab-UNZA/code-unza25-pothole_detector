#!/usr/bin/env python3
"""Apply the D61 change to a test ground-truth file (session 24, December 14, 2026). Run from the repo root:
  python3 datasets/scripts-potholepaper26-gt_viofo_patch.py experiments/results/gt-potholepaper26-test-final.json

25 test frames that had been taken from the exported 1,920x1,080 Chipata file
(vlogs-chipata26-scheduled-dashcam-exploring_chipata-3-20260617.mp4) were replaced by the same moments in the VIOFO
originals (2,560x1,440; datasets/evalset/superseded-exported_chipata_frames/db-potholepaper26-evalset-viofo_match.csv).
Their boxes are scaled by 4/3 (the export was a plain rescale; checked visually). zpe00001 was the vlog's title card,
not road footage, and is dropped (Lighton, December 14, 2026). Idempotent: frames already at 2,560 are left alone.
Run it again after any re-export of the ground truth.
Session 26 (December 15, 2026): the only box on zpe00019 (1,790,595,24,12 at 1,920x1,080) sits on a car door handle,
not a pothole; it is removed (Lighton). zpe00019 stays in the test set as a frame without potholes.
"""
import json, sys

p = sys.argv[1]
gt = json.load(open(p))
ids = {f'zpe{i:05d}' for i in range(26)}
drop = {i['id'] for i in gt['images'] if i['frame_id'] == 'zpe00001'}
scale = {}
for im in gt['images']:
    if im['frame_id'] in ids and im['frame_id'] != 'zpe00001' and im['width'] == 1920:
        scale[im['id']] = 2560 / 1920
        im['width'], im['height'] = 2560, 1440
gt['images'] = [i for i in gt['images'] if i['id'] not in drop]
z19 = {i['id'] for i in gt['images'] if i['frame_id'] == 'zpe00019'}
anns = []
for a in gt['annotations']:
    if a['image_id'] in drop:
        continue
    if a['image_id'] in z19 and not a['iscrowd']:
        continue
    s = scale.get(a['image_id'])
    if s:
        a['bbox'] = [round(v * s, 1) for v in a['bbox']]
        a['area'] = round(a['bbox'][2] * a['bbox'][3], 1)
    anns.append(a)
gt['annotations'] = anns
gt['info']['note'] = gt['info'].get('note', '') + '; D61: 25 Chipata frames from VIOFO originals, zpe00001 dropped; zpe00019 door-handle box removed'
json.dump(gt, open(p, 'w'))
print(len(gt['images']), 'images,', sum(1 for a in anns if not a['iscrowd']), 'pothole boxes,',
      sum(1 for a in anns if a['iscrowd']), 'ignore regions; rescaled', len(scale), 'dropped', len(drop))
