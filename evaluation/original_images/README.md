# Blurring the original images

How the whole original images behind the 9,514 markers on the map were blurred before they were published (HOWTO §44). The scripts are kept as a record: they expect the private job folders and the search results on the laptop, and the unblurred images are not published.

1. `evaluation/gps_check/frames.py` searched every image for number plates and faces (YOLOv9-t plate model and YuNet).
2. `boxes.py` joins double finds. `choose.py` keeps all small finds (also uncertain ones) and the large ones that were real when looked at.
3. `persons2.py` finds people and motorcycles (YOLO11n, COCO) and looks again for the plates of motorcycles.
4. `final_boxes.py` adds the head of every person, and a band over motorcycles whose plate was not found.
5. `make_original.py` writes the blurred copies.

Result: 15,825 areas blurred in 4,309 images. The project lead looked at 60 blurred images (35 with and 25 without blurred areas at the time of sampling) and found no readable plate or recognisable face.
