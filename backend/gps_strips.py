"""Cut the GPS text (speed, position, date and time) out of the original frame of every marker of a run.

  python gps_strips.py data/jobs/<job id> [<more jobs>]

The map shows this picture under the photo, so that anyone can compare the text with the position the
software read from it. The strip is the lowest 4% of the frame: the bonnet or the road just in front of the
car, not other vehicles or people. Reads clips/*/frames/, writes gps/<marker>.jpg; footage is not touched.
"""
import json
import sys
from pathlib import Path

import cv2

from services.overlay_reader import read_position, strip


if __name__ == "__main__":
    for job in map(Path, sys.argv[1:]):
        (job / "gps").mkdir(exist_ok=True)
        made = missing = 0
        for f in json.loads((job / "detections.geojson").read_text())["features"]:
            p = f["properties"]
            frame = cv2.imread(str(job / p["frame_image_path"]))
            if frame is None or not read_position(frame).found:  # no frame, or no GPS text in it
                missing += 1
                continue
            cv2.imwrite(str(job / "gps" / f"{p['id']}.jpg"), strip(frame), [cv2.IMWRITE_JPEG_QUALITY, 72])
            made += 1
        print(f"{job.name}: {made} pictures, {missing} frames missing or without GPS text")
