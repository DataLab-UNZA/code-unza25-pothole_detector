# Check of the marker positions (December 31, 2026)

Every marker's position comes from the GPS text that the dashcam writes on the picture. The first version read it with general OCR (Tesseract). This folder holds the check of all 17,674 stored markers against the text in their original frames, and the training of the reader that now does this job (`backend/services/overlay_reader.py`).

- **Reader:** the text is always at the same place and in the same font, so a small neural network names each character. It learned from the OCR's own readings of 31,678 saved frames, then again without the frames where the two disagreed unclearly. Three networks were trained, each tested only on clips that it had not learned from.
- **Test on hand transcriptions:** all 293 positions that the student annotators transcribed for the paper (set G3) are read exactly. The OCR with its corrections had 286 latitudes and 275 longitudes right. The strips were reduced to 960 pixels wide first, as in the saved frames. The app uses one network trained on all the clear frames.
- **Markers:** two readers agree, or the reader is sure and the car could have been there, for 17,497 markers. The other 174 were looked at one by one. 41 frames have no GPS text at all; three frames were not kept.
- **Result:** 416 markers are more than 30 m from the position in their own frame, 270 of them shown on the map; 77 are more than 1 km away (60 shown), the furthest 77 km. 49 positions stay estimates, instead of 804. The list, `positions-20261231.csv`, is added when the project lead has checked it.
- **Not redone:** the 15 m merging. With the corrected positions, 215 markers are within 15 m of a surer marker of the same trip and would have been joined to it.

Order: `extract.py`, `fit.py`, `read.py`, `refit.py`, `read.py`, `g3.py` (test), `settle.py`, `decide.py`, `finish.py`, `dates.py`, `review.py`, `final_net.py`. They are kept as a record: they expect to run in a folder two levels beside the job folders of the laptop. `find_in_frames.py` looks for number plates and faces in the whole frames, which are not public.
