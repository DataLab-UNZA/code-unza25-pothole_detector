#!/usr/bin/env python3
"""Build version 1 of the Kaggle release of the Zambian Dashcam Pothole Evaluation Set (session 27, December 15, 2026).
Run from the paper repository root:
  python3 datasets/scripts-potholepaper26-build_kaggle_release.py

Inputs
  experiments/results/gt-potholepaper26-test-final.json      COCO ground truth after the D61/D63 patch (1,124 frames, 201 boxes, 72 ignore)
  experiments/results/export-potholepaper26-20261214-2.ndjson final labelling export (blur boxes for test and G2 frames; G2 labels)
  datasets/evalset/blurred/frames, blurred/g2/frames          EgoBlur-blurred frames
  datasets/evalset/db-potholepaper26-evalset-split.csv        frame provenance
  datasets/evalset/g2/*.csv, datasets/evalset/g3/*            G2 stretches and GPS survey; G3 crops
  experiments/results/g3-potholepaper26-groundtruth.csv       G3 adjudicated transcriptions
Output: datasets/evalset/kaggle/release-v1/ (staging) and datasets/evalset/kaggle/upload-v1/ (zips of about 80 MB and loose files,
named db-datalab26-zambia_dashcam_potholes-<part>; README.md and LICENCE.md are copied in by hand).
Every `blur` box that annotators or the reviewer drew (faces or plates EgoBlur missed) is blurred again here with the same
elliptical blur as datasets/scripts-potholepaper26-blur_evaluation_frames.py. Boxes drawn on the 1,920x1,080 exported
Chipata frames (zpe00000-zpe00025) are scaled by 4/3 to the VIOFO originals (D61). G2 stretch g2s06 is left out of
version 1 (D63; to be redone by David Tembo for version 2). Annotator user names are not released.
"""
import csv, json, os, shutil, zipfile
from collections import defaultdict
import cv2, numpy as np

GT = 'experiments/results/gt-potholepaper26-test-final.json'
EXPORT = 'experiments/results/export-potholepaper26-20261214-2.ndjson'
EV = 'datasets/evalset'
OUT = f'{EV}/kaggle/release-v1'
ZIPS = f'{EV}/kaggle/upload-v1'
SCALE = 1.15
DROP_G2 = {'g2s06'}
PART_BYTES = 80 * 1024 * 1024
PREFIX = 'db-datalab26-zambia_dashcam_potholes-'   # DataLab file naming convention


def blur(img, boxes):
    """Copy of blur() in scripts-potholepaper26-blur_evaluation_frames.py."""
    h, w = img.shape[:2]
    fg, mask = img.copy(), np.zeros((h, w), np.uint8)
    for b in boxes:
        x1, y1, x2, y2 = b
        cx, cy, bw, bh = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) * SCALE, (y2 - y1) * SCALE
        x1, y1, x2, y2 = int(max(cx - bw / 2, 0)), int(max(cy - bh / 2, 0)), int(min(cx + bw / 2, w)), int(min(cy + bh / 2, h))
        if x2 <= x1 or y2 <= y1:
            continue
        fg[y1:y2, x1:x2] = cv2.blur(fg[y1:y2, x1:x2], (max(1, h // 2), max(1, w // 2)))
        cv2.ellipse(mask, ((x1 + x2) // 2, (y1 + y2) // 2), ((x2 - x1) // 2, (y2 - y1) // 2), 0, 0, 360, 255, -1)
    m3 = cv2.merge([mask] * 3) > 0
    return np.where(m3, fg, img)


def copy_or_blur(src, dst, boxes, w_label):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not boxes:
        shutil.copy2(src, dst)
        return 0
    img = cv2.imread(src)
    s = img.shape[1] / w_label
    img = blur(img, [[v * s for v in b] for b in boxes])
    cv2.imwrite(dst, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return len(boxes)


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    gt = json.load(open(GT))
    rows = [json.loads(l) for l in open(EXPORT)]
    split = {r['frame_id']: r for r in csv.DictReader(open(f'{EV}/db-potholepaper26-evalset-split.csv'))}
    test_ids = {i['frame_id'] for i in gt['images']}

    # blur boxes from every annotator and the reviewer, per item, with the width they were drawn at
    bl, bw = defaultdict(list), {}
    for r in rows:
        bx = [b['xyxy'] for b in r['boxes'] if b['cls'] == 'blur']
        if bx:
            bl[r['item_id']] += bx
            bw[r['item_id']] = r['width']
    log = []

    # test frames
    for im in gt['images']:
        f = im['frame_id']
        n = copy_or_blur(f'{EV}/blurred/frames/{f}.jpg', f'{OUT}/test/images/{f}.jpg', bl.get(f), bw.get(f, im['width']))
        if n:
            log.append(('test', f, n))
    # COCO without annotator user names
    g = json.loads(json.dumps(gt))
    for im in g['images']:
        im.pop('labelled_by', None)
    g['info'] = {'description': 'Zambian Dashcam Pothole Evaluation Set, version 1, test split', 'version': '1.0',
                 'year': 2026, 'date_created': '2026-12-15', 'contributor': 'DataLab Research Group, University of Zambia',
                 'note': 'category 1 = pothole; iscrowd = 1 marks ignore regions (detections inside count neither as true nor as false positives)'}
    g['licenses'] = [{'id': 1, 'name': 'CC BY 4.0', 'url': 'https://creativecommons.org/licenses/by/4.0/'}]
    json.dump(g, open(f'{OUT}/test/annotations_coco.json', 'w'))
    # YOLO labels (pothole boxes only) and frame table
    by = defaultdict(list)
    for a in g['annotations']:
        by[a['image_id']].append(a)
    os.makedirs(f'{OUT}/test/labels_yolo')
    with open(f'{OUT}/test/frames.csv', 'w', newline='') as fo:
        w = csv.writer(fo)
        w.writerow(['frame_id', 'file_name', 'width', 'height', 'source', 'trip_or_video', 'clip', 't_s', 'region', 'light',
                    'road_class', 'gt_source', 'n_potholes', 'n_ignore'])
        for im in g['images']:
            s, A = split[im['frame_id']], by[im['id']]
            pot = [a for a in A if not a['iscrowd']]
            with open(f"{OUT}/test/labels_yolo/{im['frame_id']}.txt", 'w') as fl:
                for a in pot:
                    x, y, bw_, bh = a['bbox']
                    fl.write(f"0 {(x + bw_ / 2) / im['width']:.6f} {(y + bh / 2) / im['height']:.6f} {bw_ / im['width']:.6f} {bh / im['height']:.6f}\n")
            w.writerow([im['frame_id'], im['file_name'], im['width'], im['height'], s['source'], s['unit'], s['clip'], s['t_s'],
                        im['region'].replace('test_', ''), im['light'], im['road_class'], im['gt_source'], len(pot), len(A) - len(pot)])

    # G2
    st = [r for r in csv.DictReader(open(f'{EV}/g2/db-potholepaper26-evalset-g2-stretches.csv')) if r['stretch_id'] not in DROP_G2]
    keep = {r['stretch_id'] for r in st}
    os.makedirs(f'{OUT}/g2', exist_ok=True)
    for name in ('stretches', 'gps_survey'):
        src = list(csv.DictReader(open(f'{EV}/g2/db-potholepaper26-evalset-g2-{name}.csv')))
        key = 'stretch_id' if name == 'stretches' else None
        if key is None:
            files = {r['file'] for r in st}
            src = [r for r in src if r['file'] in files]
        else:
            src = [r for r in src if r[key] in keep]
        with open(f'{OUT}/g2/{name}.csv', 'w', newline='') as fo:
            w = csv.DictWriter(fo, fieldnames=list(src[0].keys()))
            w.writeheader(); w.writerows(src)
    g2rows = {r['item_id']: r for r in rows if r['kind'] == 'g2' and r['item_id'][:5] in keep}
    with open(f'{OUT}/g2/annotations.csv', 'w', newline='') as fo:
        w = csv.writer(fo)
        w.writerow(['item_id', 'stretch_id', 'keyframe', 'file_name', 'width', 'height', 'class', 'pothole_id', 'x1', 'y1', 'x2', 'y2'])
        for iid in sorted(g2rows):
            r = g2rows[iid]
            for b in r['boxes']:
                if b['cls'] in ('pothole', 'ignore'):
                    w.writerow([iid, iid[:5], int(iid[-4:]), f'images/{iid[:5]}/{iid}.jpg', r['width'], r['height'], b['cls'],
                                b['pid'] if b['cls'] == 'pothole' else '', *[round(v, 1) for v in b['xyxy']]])
    for s in sorted(keep):
        d = f'{EV}/blurred/g2/frames/{s}'
        for p in sorted(os.listdir(d)):
            iid = f'{s}-{os.path.splitext(p)[0]}'   # k0001.jpg -> g2s01-k0001
            n = copy_or_blur(f'{d}/{p}', f'{OUT}/g2/images/{s}/{iid}.jpg', bl.get(iid), bw.get(iid, 2560))
            if n:
                log.append(('g2', iid, n))

    # G3
    os.makedirs(f'{OUT}/g3')
    shutil.copytree(f'{EV}/g3/crops', f'{OUT}/g3/crops')
    shutil.copy2(f'{EV}/g3/db-potholepaper26-evalset-g3-overlay_crops.csv', f'{OUT}/g3/crops.csv')
    shutil.copy2('experiments/results/g3-potholepaper26-groundtruth.csv', f'{OUT}/g3/groundtruth.csv')

    with open(f'{EV}/kaggle/db-potholepaper26-kaggle_v1-reblur_log.csv', 'w', newline='') as fo:
        w = csv.writer(fo); w.writerow(['set', 'item_id', 'boxes']); w.writerows(log)
    print('reblurred items', len(log), 'boxes', sum(x[2] for x in log))
    print('test images', len(os.listdir(f'{OUT}/test/images')), 'g2 stretches', sorted(keep),
          'g2 images', sum(len(os.listdir(f'{OUT}/g2/images/{s}')) for s in keep), 'g3 crops', len(os.listdir(f'{OUT}/g3/crops')))


def pack():
    """Zip images in parts of about 80 MB; small files stay loose."""
    if os.path.exists(ZIPS):
        shutil.rmtree(ZIPS)
    os.makedirs(ZIPS)
    groups = [('test_images', f'{OUT}/test/images', 'test/images')]
    groups += [(f'g2_images_{s}', f'{OUT}/g2/images/{s}', f'g2/images/{s}') for s in sorted(os.listdir(f'{OUT}/g2/images'))]
    groups += [('g3_crops_images', f'{OUT}/g3/crops', 'g3/crops'), ('test_labels_yolo', f'{OUT}/test/labels_yolo', 'test/labels_yolo')]
    for name, d, arc in groups:
        files, part, size = sorted(os.listdir(d)), 1, 0
        z = None
        for p in files:
            fs = os.path.getsize(f'{d}/{p}')
            if z is None or size + fs > PART_BYTES:
                if z: z.close()
                z = zipfile.ZipFile(f'{ZIPS}/{PREFIX}{name}-part{part:02d}.zip', 'w', zipfile.ZIP_STORED); part += 1; size = 0
            z.write(f'{d}/{p}', f'{arc}/{p}'); size += fs
        z.close()
    for rel in ('test/annotations_coco.json', 'test/frames.csv', 'g2/annotations.csv', 'g2/stretches.csv', 'g2/gps_survey.csv',
                'g3/crops.csv', 'g3/groundtruth.csv'):
        shutil.copy2(f'{OUT}/{rel}', f"{ZIPS}/{PREFIX}{rel.replace('/', '_')}")
    for name in ('g3_crops_images', 'test_labels_yolo'):   # single-part zips carry no part number
        os.rename(f'{ZIPS}/{PREFIX}{name}-part01.zip', f'{ZIPS}/{PREFIX}{name}.zip')
    for p in sorted(os.listdir(ZIPS)):
        print(f'{os.path.getsize(f"{ZIPS}/{p}") / 2**20:8.1f} MB  {p}')


if __name__ == '__main__':
    main()
    pack()
