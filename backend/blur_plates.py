"""Blur number plates and faces in the public close-up photos of a finished run, before it is published.

  python blur_plates.py find data/jobs/<job>                       # look for plates and faces; writes the review sheet
  python blur_plates.py find data/jobs/<job> --drop 4,9 --add 31   # look at the sheet, then correct the choice by number
  python blur_plates.py apply data/jobs/<job>                      # rebuild blurred/ from plates.json (no detector needed)

Look at plates_review.jpg after "find": green boxes will be blurred, yellow ones will not. The numbers are used by
--drop and --add. The originals in crops/ are never changed: blurred copies go to blurred/, and publish_run.sh and
export_static.py use them in place of the originals. Both refuse a run that has no plates.json (not checked yet).
plates.json and plates_review.jpg stay on the laptop: they would point to the photos that had a plate.

Models (downloaded to models/ on first use): YOLOv9-t licence plate detector from open-image-models (MIT) and the
YuNet face detector from OpenCV Zoo (MIT). Needs opencv-python and onnxruntime. A small plate can still be missed.
"""
import argparse
import json
import shutil
import urllib.request
from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parent / "models"
PLATE = ("plates_yolov9t_640.onnx", "https://github.com/ankandrew/open-image-models/releases/download/assets/"
         "yolo-v9-t-640-license-plates-end2end.onnx")
FACE = ("faces_yunet.onnx", "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
        "face_detection_yunet/face_detection_yunet_2023mar.onnx")
LIST_FROM, PLATE_AUTO, FACE_AUTO = 0.10, 0.25, 0.70  # lowest score listed; blurred without being asked


def model(spec):
    f = MODELS / spec[0]
    if not f.exists():
        MODELS.mkdir(exist_ok=True)
        tmp = f.with_suffix(".part")
        urllib.request.urlretrieve(spec[1], tmp)
        tmp.rename(f)
    return str(f)


def without_drawing(im):
    """Remove the red box and its "Pothole 0.47" label, which the plate detector mistakes for a plate."""
    b, g, r = (im[:, :, i].astype(int) for i in range(3))
    red = ((r > 150) & (r - g > 90) & (r - b > 90)).astype(np.uint8)
    return cv2.inpaint(im, cv2.dilate(red, np.ones((5, 5), np.uint8)), 3, cv2.INPAINT_TELEA) if red.any() else im


def find_plates(session, im, size=640):
    h, w = im.shape[:2]
    r = min(size / w, size / h)
    nw, nh = round(w * r), round(h * r)
    dx, dy = (size - nw) // 2, (size - nh) // 2
    x = np.full((size, size, 3), 114, np.uint8)
    x[dy:dy + nh, dx:dx + nw] = cv2.resize(im, (nw, nh))
    x = x[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255
    out = session.run(None, {session.get_inputs()[0].name: x})[0].reshape(-1, 7)
    return [([float(v - o) / r for v, o in zip(d[1:5], (dx, dy, dx, dy))], float(d[6])) for d in out if d[6] >= LIST_FROM]


def find_faces(net, im):
    big = cv2.resize(im, None, fx=2, fy=2)
    net.setInputSize((big.shape[1], big.shape[0]))
    faces = net.detect(big)[1]
    return [] if faces is None else [([float(v) / 2 for v in (f[0], f[1], f[0] + f[2], f[1] + f[3])], float(f[14])) for f in faces]


def blur(im, box):
    """Reduce the box (with a margin) to 3 x 2 pixels and stretch it back: nothing readable is left."""
    h, w = im.shape[:2]
    mx, my = max(2, .12 * (box[2] - box[0])), max(2, .12 * (box[3] - box[1]))
    x1, y1 = max(0, int(box[0] - mx)), max(0, int(box[1] - my))
    x2, y2 = min(w, int(box[2] + mx) + 1), min(h, int(box[3] + my) + 1)
    if x2 - x1 >= 2 and y2 - y1 >= 2:
        small = cv2.resize(im[y1:y2, x1:x2], (3, 2), interpolation=cv2.INTER_AREA)
        im[y1:y2, x1:x2] = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)


def apply(job):
    boxes = json.loads((job / "plates.json").read_text())["blur"]
    out = job / "blurred"
    if out.exists():
        shutil.rmtree(out)
    if boxes:
        out.mkdir()
    for name, bs in boxes.items():
        im = cv2.imread(str(job / "crops" / f"{name}.jpg"))
        for b in bs:
            blur(im, b)
        cv2.imwrite(str(out / f"{name}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"{job.name}: {sum(map(len, boxes.values()))} plates or faces blurred in {len(boxes)} photos (blurred/)")


def review_sheet(job, items, cols=10, W=180, H=130):
    tiles = []
    for n, it in enumerate(items):
        im = cv2.imread(str(job / "crops" / f"{it['id']}.jpg"))
        x1, y1, x2, y2 = it["box"]
        z = min(W / max(40, 2 * (x2 - x1)), H / max(28, 2 * (y2 - y1)))
        m = np.float32([[z, 0, W / 2 - z * (x1 + x2) / 2], [0, z, H / 2 - z * (y1 + y2) / 2]])
        t = cv2.warpAffine(im, m, (W, H), flags=cv2.INTER_CUBIC, borderValue=(90, 90, 90))
        p, q = (tuple(int(v) for v in m @ np.float32([x, y, 1])) for x, y in ((x1, y1), (x2, y2)))
        cv2.rectangle(t, p, q, (0, 200, 0) if it["blur"] else (0, 255, 255), 1)
        cv2.putText(t, str(n), (3, 15), 0, .5, (0, 0, 0), 3)
        cv2.putText(t, str(n), (3, 15), 0, .5, (0, 255, 255), 1)
        tiles.append(t)
    while len(tiles) % cols:
        tiles.append(np.zeros((H, W, 3), np.uint8))
    if tiles:
        cv2.imwrite(str(job / "plates_review.jpg"), np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]))


def find(job, drop, add):
    cand = job / "plates_candidates.json"
    if (drop or add) and cand.exists():
        items = json.loads(cand.read_text())
    else:
        import onnxruntime as ort
        plates = ort.InferenceSession(model(PLATE), providers=["CPUExecutionProvider"])
        faces = cv2.FaceDetectorYN.create(model(FACE), "", (320, 320), 0.5)
        items = []
        photos = sorted((job / "crops").glob("*.jpg"))
        for n, f in enumerate(photos, 1):
            im = without_drawing(cv2.imread(str(f)))
            for kind, limit, found in (("plate", PLATE_AUTO, find_plates(plates, im)), ("face", FACE_AUTO, find_faces(faces, im))):
                items += [{"id": f.stem, "kind": kind, "box": [round(v, 1) for v in b], "score": round(s, 2), "blur": s >= limit}
                          for b, s in found]
            if n % 200 == 0:
                print(f"  {n} of {len(photos)} photos", flush=True)
        items.sort(key=lambda i: -i["score"])
    for n in drop:
        items[n]["blur"] = False
    for n in add:
        items[n]["blur"] = True
    cand.write_text(json.dumps(items))
    review_sheet(job, items)
    chosen = {}
    for i in items:
        if i["blur"]:
            chosen.setdefault(i["id"], []).append(i["box"])
    (job / "plates.json").write_text(json.dumps({"blur": chosen}))
    print(f"{len(items)} possible plates and faces, {sum(i['blur'] for i in items)} chosen."
          + (f" Check {job / 'plates_review.jpg'}" if items else ""))
    apply(job)


if __name__ == "__main__":
    numbers = lambda s: [int(n) for n in s.split(",") if n]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["find", "apply"])
    ap.add_argument("job", type=Path)
    ap.add_argument("--drop", type=numbers, default=[], help="numbers on the sheet that are not plates or faces")
    ap.add_argument("--add", type=numbers, default=[], help="numbers on the sheet to blur as well")
    a = ap.parse_args()
    find(a.job, a.drop, a.add) if a.step == "find" else apply(a.job)
