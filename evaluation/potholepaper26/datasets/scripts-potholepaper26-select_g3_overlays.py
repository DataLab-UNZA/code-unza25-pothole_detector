"""G3 ground truth: 300 overlay-strip crops for hand transcription (session 03, December 5, 2026). Run from the repo root.
Protocol: 150 raw VIOFO (100 day, 50 night) + 150 YouTube from 2023-24 uploads only. Only 26 evaluation frames come
from 2023-24 uploads (YouTube cannot be reached from China), so all 26 are taken and the remaining 124 come from raw
footage in the same 2:1 day:night ratio (83 day, 41 night) - noted in the datasheet.
Frames are drawn at random (seed 20261205) from the evaluation frames, excluding black frames. The crop is the bottom
5.5% of the frame (the strip gps_parser.read_overlay reads), enlarged 2x for raw and 3x for YouTube so digits are legible."""
import csv, os, random
import cv2

SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
PLAN = 'datasets/evalset/db-potholepaper26-evalset-sample_plan.csv'
YT = 'datasets/db-potholepaper26-footage_manifest-youtube.csv'
FR = 'datasets/evalset/frames'
OUT = 'datasets/evalset/g3'
os.makedirs(f'{OUT}/crops', exist_ok=True)

year = {r['video_id']: r['year'] for r in csv.DictReader(open(YT))}
plan = {r['frame_id']: r for r in csv.DictReader(open(PLAN))}
rows = [r for r in csv.DictReader(open(SPLIT)) if r['prescreen'] != 'dark']
rnd = random.Random(20261205)
yt = [r for r in rows if r['source'] == 'youtube' and year[plan[r['frame_id']]['clip']] in ('2023', '2024')]
short = max(0, 150 - len(yt))
n_day = 100 + round(short * 2 / 3)
n_night = 50 + short - round(short * 2 / 3)
day = [r for r in rows if r['source'] == 'raw' and r['light'] == 'day']
night = [r for r in rows if r['source'] == 'raw' and r['light'] == 'night']
pick = ([(r, 'youtube_2023_24') for r in yt[:150]] + [(r, 'raw_day') for r in rnd.sample(day, n_day)]
        + [(r, 'raw_night') for r in rnd.sample(night, n_night)])
pick.sort(key=lambda x: x[0]['frame_id'])

with open(f'{OUT}/db-potholepaper26-evalset-g3-overlay_crops.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['crop_id', 'frame_id', 'stratum', 'source', 'light', 'crop_w', 'crop_h'])
    for k, (r, st) in enumerate(pick, 1):
        img = cv2.imread(f"{FR}/{r['frame_id']}.jpg")
        h = img.shape[0]
        strip = img[int(h * (1 - 0.055)):h, :]
        s = 3 if r['source'] == 'youtube' else 2
        strip = cv2.resize(strip, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
        cid = f'g3c{k:03d}'
        cv2.imwrite(f'{OUT}/crops/{cid}.jpg', strip, [cv2.IMWRITE_JPEG_QUALITY, 92])
        w.writerow([cid, r['frame_id'], st, r['source'], r['light'], strip.shape[1], strip.shape[0]])
print('youtube_2023_24', len(yt[:150]), '| raw_day', n_day, '| raw_night', n_night, '| total', len(pick))
