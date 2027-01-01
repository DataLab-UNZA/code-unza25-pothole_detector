# Check of the marker positions (December 31, 2026)

Every marker's position comes from the GPS text that the dashcam writes on the picture. The first version read it with general OCR (Tesseract). This folder holds the check of all 17,674 stored markers against the text in their original frames, and the training of the reader that now does this job (`backend/services/overlay_reader.py`).

- **Reader:** the text is always at the same place and in the same font, so a small neural network names each character. It learned from the OCR's own readings of 31,678 saved frames, then again without the frames where the two disagreed unclearly. Three networks were trained, each tested only on clips that it had not learned from.
- **Test on hand transcriptions:** all 293 positions that the student annotators transcribed for the paper (set G3) are read exactly. The OCR with its corrections had 286 latitudes and 275 longitudes right. The strips were reduced to 960 pixels wide first, as in the saved frames. The app uses one network trained on all the clear frames.
- **First pass, on the saved frames (960 pixels wide):** software settled 17,497 markers; 174 faint strips were looked at one by one; three frames were not kept.
- **Second pass, on the original videos (January 1, 2027):** the saved frames are too small for a person to read, so `sharp.py` cut the same text out of the full-size videos (2560 x 1440) for all 17,674 markers, and `read_all_sharp.py` read it again. Every difference from the first pass was settled by looking at the full-size strip (`finalise.py`). 20 positions changed: 18 of the 174 faint ones, by at most 63 m, and two that both readers had misread in the small copies, by 4.3 km.
- **Check by the project lead:** Lighton Phiri compared 140 full-size strips with the reading made from them: every one that differed from the first pass, every move of more than 1 km and 43 others at random. He marked 16 readings as wrong, and all 16 were. They are corrected. A random sample of 100 markers that do not move is the next check.
- **Result:** 41 frames have no GPS text and one shows a faulty text. Of the 17,630 markers compared, 411 were more than 30 m off, 202 more than 100 m and 79 more than 1 km (61 of these shown on the map), the furthest 77 km. Among positions read from the text it was 288 of 16,867 (1.7%) over 30 m; among estimated ones 123 of 763 (16%). Eight more markers, in frames without GPS text, move more than 30 m because their neighbours were corrected: 419 in all, 271 of them shown. 41 positions stay estimates, instead of 804. The list is `positions-20270101.csv`.
- **Limit:** this compares the map with the text, not the text with the ground. Sometimes the dashcam's own GPS is wrong, for example just after it starts: one marker (26f03a5ce90a) is about 1.6 km from where the car was 13 seconds later, although its text was read correctly.
- **Not redone:** the 15 m merging. With the corrected positions, 214 markers are within 15 m of a surer marker of the same trip and would have been joined to it.

Order: `extract.py`, `fit.py`, `read.py`, `refit.py`, `read.py`, `g3.py` (test), `settle.py`, `decide.py`, `finish.py`, `dates.py`, `review.py`, `final_net.py`; `figures.py` gives the figures by run and by area. They are kept as a record: they expect to run in a folder two levels beside the job folders of the laptop. `find_in_frames.py` looks for number plates and faces in the whole frames, which are not public.

## Faults of the dashcam's own GPS (January 1, 2027)

Sometimes the text is read correctly but the car cannot have been there. `faults.py`, `faults2.py` and `faults3.py` look for jumps that are impossible at the speed shown in the text; `side.py` checks which side of a jump lies on roads that other trips drove. For 8 markers (2 of them on the map) the position is now the nearest good reading, or a point between two good readings, marked as estimated (`gps fault` in the list). The list in use is **`positions-20270101b.csv`** (1,257 rows, 49 estimated); it replaces `positions-20270101.csv`.

The figures by trip are in `figures-20270101b.txt` ("read" and "estimated" say how the earlier position was made).

Limits that remain:
- In the recording of May 27, 2023, markers in the minutes before the jump may also be off, by an unknown distance. They keep the position in the text.
- On the two trips of November 2024, the text often stands still and then catches up: half of the jumps are over 107 m (Livingstone to Lusaka) and 90 m (Lusaka), and 1 in 100 is over 356 m and 252 m. A marker can therefore be that far behind along the road.

