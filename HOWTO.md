# Pothole Detector v2 (rebuilt October 26, 2026) — HOW-TO

Dashcam video → keyframes (OpenCV) → GPS overlay OCR (Tesseract) → YOLO pothole detection (Ultralytics, CPU) → SQLite → Leaflet map of Zambia.
Rebuilt from `scripts-unza25-pothole_detector_project` (specification) and `notes-unza25-pothole_detector_project-presentation_notes`.

All commands below are run from the repository root (`code-unza25-pothole_detector/`) unless stated otherwise.

---

## 1. Environment (backend)

System packages (Tesseract OCR and Node.js):

```bash
sudo apt update
sudo apt install -y tesseract-ocr nodejs npm ffmpeg
tesseract --version     # must print 4.x or 5.x
node --version          # must be v18.17 or newer
```

Create the virtual environment inside this project folder and install into it:

```bash
git clone https://github.com/DataLab-UNZA/code-unza25-pothole_detector.git
cd code-unza25-pothole_detector
python3 -m venv env-datalab_pothole_mapper_app
source env-datalab_pothole_mapper_app/bin/activate
pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r backend/requirements.txt
```

The prompt then starts with `(env-datalab_pothole_mapper_app)`. Each time you come back, run the `cd` and `source` lines again; type `deactivate` to leave.
The CPU-only PyTorch line comes first because otherwise pip pulls about 3 GB of CUDA libraries that a CPU-only machine cannot use.

Check the GPS parser works on your machine (uses the real dashcam frame in `tests/`):

```bash
python tests/test_gps_parser.py
```

Expected output ends with `All GPS parser tests passed.` and shows
`{'latitude': -15.305353, 'longitude': 28.321301, 'timestamp': '2026-02-09T13:14:16', 'speed_kmh': 52, ...}`.

## 2. Frontend dependencies

```bash
cd frontend
npm install
cd ..
```

## 3. Model download

Default: **Samdutse/pothole-yolov8** (YOLOv8s, object detection, fine-tuned on the Smartathon pothole dataset from Roboflow Universe; model card reports mAP50 0.816, mAP50-95 0.518).

```bash
cd backend
python download_model.py          # saves backend/models/pothole.pt and prints its classes
cd ..
```

Equivalent direct download:

```bash
wget -O backend/models/pothole.pt https://huggingface.co/Samdutse/pothole-yolov8/resolve/main/best.pt
```

Alternative if the default is poor on Lusaka footage: **keremberke/yolov8s-pothole-segmentation** (YOLOv8s segmentation, 23.8 MB; the backend uses its boxes):

```bash
cd backend && python download_model.py --alt && cd ..
```

Licence: neither model card states a licence. Both were trained with Ultralytics YOLOv8, which is AGPL-3.0, so treat the weights as AGPL-3.0 (fine for research and teaching demonstrations; do not ship them in closed-source software). Model pages:
https://huggingface.co/Samdutse/pothole-yolov8 and https://huggingface.co/keremberke/yolov8s-pothole-segmentation

Any other Ultralytics `.pt` (e.g. the capstone `best.pt`, or one trained in Colab) can be dropped in as `backend/models/pothole.pt`, or used without copying via `POTHOLE_MODEL=/full/path/best.pt`.

Quick visual check of the model on the clip (the command from the original notes; opens a live window, press `q` to stop):

```bash
yolo predict model=backend/models/pothole.pt source="$(find ~ -name sample-unza25-pothole_detector-central_street_to_great_east_road.mp4 -print -quit)" save=False show=True conf=0.4
```

### Fallback: train your own on Colab

`colab/train_pothole_yolo11n-colab-20261026.ipynb` — upload it to Colab, set the runtime to T4 GPU, Run all. It asks for a Roboflow API key (free account → Settings → API Keys), downloads Roboflow Universe `nyamuu/potholeyolov8-bmpsd` v1 (780 images, CC BY 4.0), trains YOLO11n for 60 epochs (about 15–25 minutes on a T4), prints mAP50, and saves `MyDrive/pothole_detector-v2/pothole-yolo11n-best.pt`. Copy that file to `backend/models/pothole.pt`.

## 4. Run (two commands, two terminals)

Terminal 1 — backend (activate the environment first):

```bash
source env-datalab_pothole_mapper_app/bin/activate
cd backend && uvicorn main:app --port 8000
```

Terminal 2 — frontend:

```bash
cd frontend && npm run dev
```

Open http://localhost:3000. API documentation: http://localhost:8000/docs. Model check: http://localhost:8000/api/health.

## 5. Process the sample video

### Command line (no upload, no browser needed)

```bash
source env-datalab_pothole_mapper_app/bin/activate
cd backend
python process_video.py "$(find ~ -name sample-unza25-pothole_detector-central_street_to_great_east_road.mp4 -print -quit)"
```

It prints progress, then the paths of `map.html` and `detections.geojson`. The job also appears on the web Results page (the backend does not need to be running while you do this).

Defaults (demo-safe): every 30th frame, at most 300 keyframes, confidence ≥ 0.4, frames whose GPS cannot be read, or whose position is more than ~300 m from the median of the neighbouring keyframes (an OCR digit error), are skipped and listed in `skipped_frames.json` and `processing.log`. Override with `--interval 15 --max-keyframes 300 --conf 0.3`. The 4 min 25 s clip at 30 fps gives about 265 keyframes.

### Web upload

Uploading the full clip works, but a one-minute cut is quicker for a live demonstration:

```bash
SRC="$(find ~ -name sample-unza25-pothole_detector-central_street_to_great_east_road.mp4 -print -quit)"
ffmpeg -i "$SRC" -ss 00:00:00 -t 00:01:00 -c copy ~/Videos/sample-unza25-pothole_detector-first_minute.mp4
```

Then go to http://localhost:3000/upload, drop the file, press **Detect potholes**; the page moves to the map automatically when processing finishes.

## 6. Where the outputs are

Each run creates its own folder under `backend/data/jobs/`, named by date and time (the command line prints its path), containing:

| File | Purpose |
|---|---|
| `map.html` | Standalone Leaflet map (no build step, Leaflet bundled locally). Double-click to open; works even if Next.js fails. |
| `detections.geojson` | One point per detection: id, latitude, longitude, confidence, timestamp, frame_image_path, speed, video time. Opens in QGIS or geojson.io. |
| `track.geojson` | The dashcam route (all keyframes with readable GPS). |
| `frames/*.jpg` | Annotated keyframes that contain potholes (boxes drawn). |
| `stats.json`, `processing.log`, `skipped_frames.json` | Run summary, per-frame log, frames skipped for unreadable or implausible GPS. |

All detections are also stored in SQLite: `backend/data/potholes.db` (tables `jobs`, `detections`).

Open the newest standalone map from the project folder:

```bash
xdg-open "$(ls -td backend/data/jobs/*/ | head -1)map.html"
```

## 7. Screenshot-worthy screens

1. **Home page** — http://localhost:3000 : the five-step pipeline.
2. **Upload page** — http://localhost:3000/upload : drag-and-drop zone, settings, progress bar while processing.
3. **Map with markers** — http://localhost:3000/results : red markers (size = confidence) along the dashed dashcam route; statistics and the Province / Search / GPS tabs on the left.
4. **Marker popup** — click any marker (or a row in the table, which flies to it): the annotated frame, confidence, overlay timestamp, speed and coordinates.
5. **Detected frame** — click the image in a popup to open the full annotated frame with the bounding box.
6. **Fallback map** — `map.html` from section 6, same markers and popups.


## 8. Known limitations

- **Detection quality is unverified on Lusaka footage.** No precision or recall has yet been measured on Zambian footage. Check a clip with the `yolo predict … show=True` command; if it misses obvious potholes, lower `--conf` to 0.25, switch to the alternative model, or fine-tune with the Colab notebook.
- **The models were trained elsewhere** (Saudi and mixed public imagery), not on Zambian roads; expect false positives on shadows, patches and speed humps and misses on water-filled potholes.
- **OCR**: tested on a real dashcam frame (`52 KM/H S15.305353 E28.321301 … 09/02/2026 13:14:16`, date on the right) and on the spec format (`49 KM/H S15.39546 E28.34733 29/03/2024 08:35:17`, all on the left). A frame whose overlay cannot be read is skipped and logged; readings that imply a jump of more than 60 m/s are treated as OCR errors.
- **Location accuracy** is that of the dashcam GPS (a few metres) and marks the car's position, not the pothole's, which is typically 5–20 m ahead.
- **Several boxes in one frame** become several markers at the same point.
- **Not built** (as in the original notes' "next phase"): clustering, filtering by confidence/date/province, statistics dashboard, export from the UI, real-time processing.
- **Map tiles and place search need internet.** The default base map is Esri Streets, with Esri Satellite and OpenStreetMap selectable top right (Esri needs no API key; CARTO now does). OpenStreetMap's own servers refuse `map.html` opened from disk (403 \"Access blocked\"); it works when the same page is opened through the backend, which is what the "Standalone map.html" link on the web Results page does. Without internet, markers, route and popups still display on a grey background.
- **One video at a time**; processing is CPU-only. Uploads of large clips go straight to the backend; the command-line route avoids the upload altogether.

## 9. Project layout

```
pothole_detector-v2-20261026/
├── HOWTO.md
├── environment.yml                      # conda alternative: conda env create -f environment.yml
├── backend/                             # FastAPI
│   ├── main.py                          # POST /api/upload, POST /api/process, GET /api/results/{jobId}, /api/status, /api/jobs
│   ├── process_video.py                 # command-line processing
│   ├── download_model.py
│   ├── requirements.txt
│   ├── services/
│   │   ├── video_processor.py           # keyframes, GPS, detection, outputs
│   │   ├── pothole_detector.py          # Ultralytics YOLO wrapper (detect or segment weights)
│   │   ├── gps_parser.py                # Tesseract OCR + tolerant regex
│   │   ├── exporter.py                  # detections.geojson, track.geojson, map.html
│   │   └── db.py                        # SQLite
│   ├── static/leaflet/                  # Leaflet 1.9.4 (BSD-2-Clause) for map.html
│   └── models/                          # pothole.pt goes here
├── frontend/                            # Next.js 14 + TypeScript + Tailwind + react-leaflet + react-dropzone
│   ├── src/app/{page,upload/page,results/page}.tsx
│   ├── components/{VideoUpload,PotholeMap,MapSidebar,ResultsTable}.tsx
│   └── lib/api.ts                       # API base URL, data types, province zoom levels
├── colab/train_pothole_yolo11n-colab-20261026.ipynb
└── tests/
    ├── frame_sample.png                 # a real dashcam frame for OCR testing (only the GPS text kept; the scene is blacked out)
    ├── test_gps_parser.py
    └── make_smoke_test_video.py         # synthetic clip for testing the plumbing only, not detection
```

If the backend runs on another port or machine, start the frontend with `NEXT_PUBLIC_API_URL=http://localhost:8001 npm run dev`.

## 10. Public deployment (datalab.unza.zm/apps/road-condition and GitHub Pages)

Added December 3, 2026. Live app: https://datalab.unza.zm/apps/road-condition/ · static mirror: https://datalab-unza.github.io/code-unza25-pothole_detector/

**Design.** The DataLab server is small (1 vCPU, 1.9 GB RAM) and also runs the Drupal site, so the server install is lean:
- the model runs with ONNX Runtime (`backend/models/pothole.onnx`, about 300 MB RAM) instead of PyTorch;
- the frontend is a static Next.js export served directly by Apache, so no Node process runs;
- uvicorn (127.0.0.1:8001) runs under systemd at the lowest priority with a 1 GB memory cap (`deploy/potholes-api.service`);
- Apache serves `/apps/road-condition/` from `/opt/potholes/www` and proxies its `api/` and `data/` (the old `/potholes/` address redirects permanently) (`deploy/apache-potholes.conf`, included in the existing `drupal-le-ssl.conf` vhost, so no DNS change);
- uploads need the staff token (`UPLOAD_TOKEN` in `/opt/potholes/potholes.env`, shared privately); the map is public;
- `PUBLIC_MODE=1` publishes only close-up crops around each detection (`crops/`), never full frames or videos. Number plates and faces in the crops are blurred before publishing (§35).

**Build the frontend** (on a laptop, from `frontend/`):

```bash
rm -rf out && NEXT_PUBLIC_BASE_PATH=/apps/road-condition NEXT_PUBLIC_API_URL=/apps/road-condition NEXT_PUBLIC_PUBLIC_MODE=1 npx next build
```

**Export the ONNX model** (on a laptop, in the backend environment): `python download_model.py --onnx`, then copy `models/pothole.onnx` to `/opt/potholes/app/backend/models/` on the server.

**Install or update on the server:** copy `frontend/out/` to the server, then `sudo bash deploy/deploy.sh <path to out>`. It creates the `potholes` user, installs `tesseract-ocr` and the lean Python packages (`deploy/requirements-server.txt`), clones or pulls this repository into `/opt/potholes/app`, and reloads Apache after a config test. Check with `systemctl status potholes-api` and `curl -s http://127.0.0.1:8001/api/health`.

**Process footage on a laptop and publish the results** (much faster than the 1-core server, where a 3-minute clip takes about 5–10 minutes):

```bash
python process_video.py <video>                         # laptop; creates data/jobs/<job id>/
rsync -a data/jobs/<job id> <server>:/opt/potholes/app/backend/data/jobs/
sudo -u potholes /opt/potholes/venv/bin/python /opt/potholes/app/backend/import_job.py \
     /opt/potholes/app/backend/data/jobs/<job id> --title "Chipata, June 16, 2026"
```

**Static public map (GitHub Pages):** from `backend/`, run `python export_static.py <job id> ...`; it writes `docs/` (GeoJSON, route, crops and a Leaflet page). Commit `docs/` and push. Pages serves `main` → `/docs`.

## 11. Batch-process a whole drive (many clips into one run)

`batch_process.py` turns a folder of dashcam clips (including the locked `RO/` clips) into ONE job, for example one per day of driving. It is resumable: a clip already processed is skipped, so the run can be stopped (Ctrl+C) and restarted with the same command. Detections closer than 15 m are merged (the same pothole is usually seen in two or three consecutive keyframes); the most confident one is kept and its popup says how many frames saw it (`--merge-m 0` keeps all).

```bash
cd backend
python batch_process.py ~/Projects/work/2026/vlogs/vlogs-chipata26-scheduled-dashcam-exploring_chipata-20260617/DCIM \
       --date 20260616 --job chipata-20260616 --title "Chipata, June 16, 2026"
```

A 3-minute clip takes about 1–2 minutes on a laptop with ONNX Runtime (`pip install onnxruntime`), so allow several hours for a full day's footage. Publish only the small files (crops and GeoJSON, not `clips/`) to the server, then import:

```bash
rsync -a --exclude clips data/jobs/chipata-20260616 <server>:/tmp/
sudo mv /tmp/chipata-20260616 /opt/potholes/app/backend/data/jobs/ && sudo chown -R potholes: /opt/potholes/app/backend/data/jobs/chipata-20260616
sudo -u potholes /opt/potholes/venv/bin/python /opt/potholes/app/backend/import_job.py \
     /opt/potholes/app/backend/data/jobs/chipata-20260616 --title "Chipata, June 16, 2026"
```

The static map (`export_static.py`) clusters markers and has a survey-run filter ("All survey runs" by default). Pass every job to publish in one call, as `runs.json` is rewritten each time.

## 12. Road Condition Monitor: address, all-runs map and phone layout

Added December 3, 2026. The app was renamed **Road Condition Monitor** and moved to https://datalab.unza.zm/apps/road-condition/ (apps sit under `/apps/`, apart from Drupal content such as publications; `/potholes/` redirects permanently). Potholes are the first defect type; cracking, rutting and others are meant to become further layers and filters in the same app. Server paths (`/opt/potholes`, the `potholes-api` service) are unchanged.

- **All survey runs** is the default view of `/results` (`/results?job=<id>` opens one run). It uses `GET /api/results-all` (every finished run's detections tagged with `jobId`, plus each run's route). Markers are clustered with Leaflet.markercluster (`react-leaflet-cluster`), unclustered from zoom 17.
- Detections now store `seen` (frames that saw the pothole) and `clip`; the columns are added to older databases automatically on start-up, and `import_job.py` fills them from `detections.geojson`. Re-import a batch job to fill them.
- **Phones** (narrower than 1024 px): a menu button opens the navigation; below it, a run selector and a **Map | List** switch. The list holds the summary, confidence filter, navigation and detections; tapping a detection returns to the map and flies to it.

## 13. Chipata publishing and quality notes

Added December 3, 2026.

- **Quality (Chipata, June 2026):** about 58% of raw detections score 40–50%, mostly debris, sticks and tyre marks on gravel roads; concrete kerb and divider blocks are detected even above 70%. The public map therefore **opens at 50% confidence** (the slider still goes down to the run's 40% threshold), and every detection stays in the database. Kerb blocks need model work on Zambian roads, not a higher floor.
- **June 17 run:** 54 clips, 421 raw → 198 merged detections (15 m), 93% of keyframes geolocated. Published on the server on December 3, 2026.
- **GPS overlay parsing:** the parser now tries every coordinate candidate in the OCR text and keeps the first pair inside Zambia, so a garbled left-hand copy no longer hides a readable right-hand copy. It also accepts `~`, `+`, `%` as the decimal point and `8` for `S`. Most remaining "GPS not parsed" frames are genuinely unreadable (glare, bright sky behind the overlay).
- **Routes:** batch runs store one line per clip in `track.geojson`; the API now returns all of them (`tracks`, a list of lines) instead of only the first clip's line.
- **Replacing a job:** to remove a run from the live app, delete its rows from `jobs` and `detections` in `/opt/potholes/app/backend/data/potholes.db` (as the `potholes` user) and its folder under `data/jobs/`.

## 14. Map-first layout, GPS interpolation and area names

Added December 3, 2026.

- **Home page is the map.** `/` opens the all-runs map; the former landing text ("how it works") is in **About**. Old `/results` and `/results?job=<id>` links redirect to `/` and `/?job=<id>`.
- **Detections list** shows 25 at a time with **Load more**; picking a pothole on the map that is further down expands the list to include it.
- **Route spikes:** a single route point that jumps more than 1 km away and straight back (a misread GPS digit) is dropped from route lines (`services/exporter.py: despike`), in batch output, the API and the static map.
- **GPS interpolation (new runs only):** frames whose overlay cannot be read still go through detection; their position is interpolated in video time between the nearest good fixes before and after, if those are at most 10 s apart (`MAX_GAP_S` in `services/video_processor.py`). Such detections carry `gps_interpolated` and the popup says *Position estimated from nearby GPS readings*. Stats gain `keyframes_interpolated`. On the June 16 log this would recover about 39% of the lost keyframes. Test: `python tests/test_gps_interpolation.py`.
- **Area names:** each detection gets `province`, `district`, `constituency` and `ward` from the 2016–2021 electoral boundaries in `backend/boundaries/` (from the DataLab Zambia Electoral Geospatial Dataset, https://doi.org/10.34740/kaggle/dsv/18483094, CC BY 4.0; simplified to about 50 m, rebuilt from the dataset's GeoJSON with shapely). Lookup is pure Python (`services/admin_areas.py`), so the server needs no GIS packages. Names are stored on import; older rows are filled automatically when the API starts. Points within about 50 m of a boundary may fall on the wrong side.
- **Area filter:** the sidebar's **Area** section has Province → District → Constituency → Ward drop-downs listing only areas with potholes (with counts). Choosing one filters the map, list and figures, draws the area's outline (`GET /api/area?level=ward|constituency|district&name=…&district=…`) and zooms to it.
- **Static map** popups also show the ward, constituency, district and province, and it has a confidence slider that opens at 50%.

## 15. Chipata June 16 published; old single-clip job removed; static mirror

Added December 4, 2026.

- **June 16 run:** 86 clips, 1,280 raw → 589 merged detections (15 m); 327 at ≥50% and 27 at ≥70%. 11,712 of 14,840 keyframes geolocated (79%); 2,528 frames had unreadable GPS and 666 were rejected as outliers. Clips 1–50 ran with the old parser and 51–86 with the parser fix; none had GPS interpolation (§14), which arrived later. A re-run with interpolation would recover about 39% of the lost keyframes. Published on the server on December 4, 2026 as "Chipata, June 16, 2026" (job `chipata-20260616`). Two detections fall outside the ward boundaries (no area names).
- **Old single-clip job `20261203-045421-c5d122` removed** (its rows in `jobs` and `detections`, and its folder). The live app shows exactly two runs.
- **Route lines:** some June 16 stretches have runs of consecutive frames whose longitude is misread by exactly 0.04° (about 4.3 km east). Lines are now split at jumps over 1 km and pieces under 5 points dropped (`services/exporter.py: clean_lines`), in the API and static map. A few longer wrong stretches still show as short stubs east of the town centre; detections recorded in those stretches may be misplaced by the same amount.
- **Static mirror** (https://datalab-unza.github.io/code-unza25-pothole_detector/): re-exported with both runs in one call, `python export_static.py chipata-20260616 chipata-20260617` (job folders without `clips/` under `backend/data/jobs/`).
- **DataLab website:** an **Apps** page (https://datalab.unza.zm/apps, Drupal node 97, Basic page, main-menu link "Apps" between Publications and News) links to the live app, the static mirror and the source code. Edit it in Drupal under Content → Apps.

## 16. Representatives card, phone zoom fix and GPS digit flips
- **Source of the MPs.** On December 4, 2026 ECZ's website (https://www.elections.org.zm/?page_id=4293) had only the 2026 presidential results (by constituency); there were no 2026 National Assembly or councillor results, and the results dashboard (results.elections.org.zm) returned 503. With Lighton's approval the MPs were taken from the National Assembly of Zambia's list of constituencies and members (https://www.parliament.gov.zm/members/constituencies, 227 constituency pages). A member counts as elected in 2026 only when their page's "Parliamentary History" lists `<constituency> - 2026 - <party>` (158 of 227); the others are kept in the CSV with `verified_2026 = no` and never shown.
- **Files** (`backend/boundaries/`): `leaders_2026_mps.csv` (as collected, with the source URL per row), `leaders_2026_matched.json` (what the app uses), `build_leaders.py` (rebuilds both from the collected text: `python boundaries/build_leaders.py <raw.txt>`). **Councillors:** none; ECZ had not published 2026 ward results, so the card says so. Re-check ECZ (General Election Results page) and the results dashboard in a later session.
- **Matching to 2016–2021 boundaries:** a 2016–2021 constituency gets an MP only if exactly one 2026 constituency in the same province has the same name, its member is confirmed for 2026, and no new 2026 constituency shares its first word (e.g. Chipata Central is not matched because 2026 also has Chipata North, so the area was probably split). Result: 63 of 156 matched; the 93 others, with reasons, are in `docs/leaders_2026_unmatched.md`. For the Chipata runs, Luangeni is matched; Chipata Central and Kasenengwa are not.
- **UI:** choosing a constituency (and ward) in the Area filter shows a **Representatives** card under it: MP and party, or why none is shown; councillor "not yet published"; source link and a note that the map uses 2016–2021 boundaries. Neutral: no party colours or commentary. API: `GET /api/representatives`. The static mirror does not have the card.
- **Phone zoom fix:** picking an area in the List tab now zooms correctly the first time the Map tab is shown. Cause: the fit ran while the map was hidden (0 px) and was then cut short by the resize when it reappeared. `components/PotholeMap.tsx` now waits 120 ms, skips while hidden, resizes without panning, then fits.
- **GPS digit flips:** pass 2a in `services/video_processor.py` also compares each fix with the median of ±20 neighbouring fixes (`FLIP_WINDOW`) and rejects it when latitude or longitude differs in exactly one digit worth ≥ 0.01° (`FLIP_MIN_DEG`) and the jump is too far to have been driven; such frames are then interpolated (§14) or skipped as `gps_digit_flip`. Test: `python tests/test_gps_interpolation.py`. Applies to new runs only; June 16 gains it if re-run (about 5 h, new job id, then remove the old job as in §15).
- **Area outline fixes:** (a) choosing province, district and constituency quickly could leave the district's outline on the map (a slower, older reply arrived last); older replies are now ignored. (b) The 2016–2021 ward layer labels about 30 wards near Chama (e.g. Mazonde, Nkhankha, Luangwa) as district "Chipata"; district outlines are now drawn from the constituency layer instead. Worth correcting in the Kaggle dataset (DOI 10.34740/kaggle/dsv/18483094).

## 17. Labelling service (evaluation set)

Added December 6, 2026. A small browser-only labelling tool for the Zambian dashcam evaluation set, beside the Road Condition Monitor at https://datalab.unza.zm/apps/pothole-labelling/. Code in `labelling/`: `app.py` (FastAPI + SQLite: sign-in, per-annotator queues, pre-labels, save, admin progress and NDJSON export), `www/index.html` (draw/resize/delete boxes, `pothole`/`ignore`, cluster tag, frame tags, G2 pothole IDs, G3 overlay transcription; keys 1/2, Delete, Enter, arrows; works on phones; every user can change their own password; admins without a batch land on a progress dashboard), `www/guide.html` (one-page guide), `manage.py` (accounts, item import, reassignment). Deployed by `sudo bash labelling/deploy/deploy.sh` to `/opt/pothole-labelling` as service `pothole-labelling` (port 8002, Nice 19, 256 MB cap, reuses `/opt/potholes/venv`). Nightly database backup at 04:47 Lusaka to the server and to the Google Drive folder "DataLab pothole labelling backups". Only EgoBlur-anonymised frames are uploaded; images are served only to signed-in users.

## 18. ECZ re-check and June 16 re-run (session 08)

- **ECZ re-check (December 6, 2026):** ECZ's General Election Results page (https://www.elections.org.zm/?page_id=4293) still lists only the 2026 presidential results for 2026; no 2026 National Assembly or councillor results. https://results.elections.org.zm/ still returns 503. The representatives card is unchanged: MPs from the National Assembly of Zambia site (§16), councillor "not yet published by ECZ". When ECZ publishes, add councillors (ward name + district match, unambiguous only) and switch the MP source to ECZ.
- **June 16 re-run:** runs on the laptop after `git pull` (the laptop clone was 14 commits behind), as a new job so the published run stays live meanwhile:

```bash
cd ~/Projects/work/2026/code-unza25-pothole_detector && git pull && cd backend
source ~/Projects/academic/2026/misc-unza26-bucea_talk/pothole_detector-v2-20261026/env-datalab_pothole_mapper_app/bin/activate
python ../tests/test_gps_interpolation.py
nohup python batch_process.py ~/Projects/work/2026/vlogs/vlogs-chipata26-scheduled-dashcam-exploring_chipata-20260617/DCIM \
       --date 20260616 --job chipata-20260616-v2 --title "Chipata, June 16, 2026" >> run-20260616-v2.log 2>&1 &
```

  The laptop has no conda: use the venv above (the one the published runs were made with). Follow progress with `tail -f run-20260616-v2.log`.

  Then compare `stats.json` of `chipata-20260616-v2` with `chipata-20260616` (keyframes geolocated, interpolated, `gps_digit_flip`, detections at ≥50%), publish v2 as in §11, remove `chipata-20260616` as in §15, and re-export the mirror: `python export_static.py chipata-20260616-v2 chipata-20260617`.

## 19. June 16 v2 run started (session 09)

- **December 6, 2026:** session 08's v2 run had not started (the laptop clone was not pulled and §18 named a conda environment the laptop does not have). Lighton pulled, the GPS interpolation and digit-flip tests passed, and job `chipata-20260616-v2` started at about 19:40 Lusaka (§18 command, now corrected). The paper track's EgoBlur job runs at the same time, so the run may take longer than 5 hours.
- **ECZ re-check (December 6, 2026):** still only 2026 presidential results; no National Assembly or councillor results. Representatives card unchanged.
- **Live check:** `/api/results-all` serves `chipata-20260617` and `chipata-20260616`; the map loads at 375 px and at the pane's desktop width with two runs and 442 detections in the list.
- **Next:** when `backend/data/jobs/chipata-20260616-v2/stats.json` exists (86 clips), compare with `chipata-20260616`, publish v2 (§11), remove the old job (§15), re-export the mirror (§18).

## 20. June 16 v2 published, MP re-check and councillors (session 10)

Added December 7, 2026.

- **June 16 re-run published** (job `chipata-20260616-v2`, title "Chipata, June 16, 2026"; 86 clips, 4.9 h on the laptop with EgoBlur running alongside). Against the old run: geolocated keyframes 11,712 → 12,774 of 14,840 (78.9% → 86.1%; 11,673 read plus 1,101 interpolated); skipped for unreadable GPS 2,462 → 1,794, outliers 666 → 218, digit flips 54 (new check); raw detections 1,280 → 1,382; merged 589 → 628 (59 at interpolated positions); ≥50% 327 → 351; ≥70% 27 → 33. Skip counts are from the per-clip `skipped_frames.json` files.
- **Old job `chipata-20260616` removed** from the server (589 detection rows, its `jobs` row and its folder; database copy first at `/opt/potholes/potholes.db.bak-20261207`). The live app shows exactly two runs: 826 detections, 466 at ≥50%.
- **Static mirror** re-exported with `python export_static.py chipata-20260616-v2 chipata-20260617`; `docs/runs/chipata-20260616` deleted. The mirror popups now also show the 2026 MP and, where known, the ward councillor and mayor or council chairperson (`docs/representatives.json`), with the boundaries and sources explained under About.
- **MPs re-checked** on the National Assembly site (December 6): 55 more members are listed for their 2026 seats, so 92 of 156 2016–2021 constituencies now show an MP (was 63). Most new entries have no party on the site; the card says "party not listed". Nkana and Wusakile both list the same member, so neither is matched. Rebuild from the CSV: `python boundaries/build_leaders.py --csv`.
- **Councillors.** ECZ's results dashboard still returned 503 for 2026, so councillors and the mayor or council chairperson come from each council's own gov.zm site (usually "Civic Leaders"), used only when the page is clearly the 2026 council. Files: `boundaries/leaders_2026_councillors.csv` (as collected, with source URL and date), `boundaries/build_councillors.py` → `councillors_2026_matched.json` (keys `district|ward`, matched by ward name within the 2016–2021 district). Eastern Province: Chipata, Chadiza, Chipangali and Lundazi used, 36 of 49 wards matched; the other councils' status is in `docs/councillors_2026_coverage.md`. Council domains follow `www.<district>council.gov.zm`. The sites need the built-in browser (the shells fail certificate checks there).
- **ECZ re-check** (December 6 and 7): only 2026 presidential results; no National Assembly or councillor results.

## 21. Chinsali to Chitambo published; councillors along the Great North Road; publish tools (session 11)

Added December 8, 2026.

- **New run** `chinsali_chitambo-20260214` ("Chinsali to Chitambo, February 14, 2026"; footage `vlogs-muchinga26-scheduled-dashcam-chinsali_to_chitambo-20260214`, read only). 62 clips of about 6 minutes each, 6.0 h on the laptop. Keyframes geolocated 28,338 of 28,956 (97.9%; 27,255 read, 1,083 interpolated); raw 2,902 → merged 1,875 detections (57 at interpolated positions); ≥50% 996, ≥70% 98. Muchinga 1,813 (Mpika 1,076, Chinsali 630, Chama 106, Shiwang'andu 1), Central 62 (Serenje). The Chama detections (clips 9–12, about 11°S 32°E) lie where the 2016–2021 boundaries put the Great North Road inside Chama district; they are not GPS errors. The live app now has three runs: 2,701 detections, 1,462 at ≥50%.
- **Long runs go in Lighton's own terminal.** Background jobs started from the remote device shell stop when the call ends. Start `batch_process.py` with `nohup … &` in a laptop terminal and keep the laptop awake. A run's stdout is buffered, so follow progress with `ls backend/data/jobs/<job>/clips | wc -l` (one folder per clip started) rather than the log.
- **Publish tools.** Review a finished run with `cd backend && python run_summary.py <job>` (geolocation, merged detections, ≥50% and ≥70%, by province and district; changes nothing). Publish from the laptop with `bash deploy/publish_run.sh <job> "<title>" [--remove <old-job>]`: it packs the job without `clips/` and `frames/`, copies it to the server, backs up the database to `/opt/potholes/potholes.db.bak-<date>`, imports, optionally removes an old job, restarts the API and lists the live runs. (`ROOT=<repo>` lets it run from a copy outside the repository.)
- **Frontend redeployed** (`rcm-www-20261208-chinsali_chitambo.zip`): the representatives card and the mirror popups now hide the mayor or chairperson line when a council lists none.
- **Static mirror** re-exported with all three runs: `python export_static.py chinsali_chitambo-20260214 chipata-20260616-v2 chipata-20260617`.
- **Councillors** (council websites found with each site's WordPress page search, `/?rest_route=/wp/v2/pages&search=civic`): Chinsali (mayor and 14 wards), Kanchibiya (chairperson and 9 wards; 2016–2021 district Mpika) and Chibombo (12 wards from its two constituency pages) added; 54 of 84 collected wards now match. Shiwang'andu, Chitambo and Kabwe list only the council head; Mpika, Lavushimanda, Serenje and Kapiri Mposhi pages pre-date the 2026 election; Mkushi has placeholders. Details in `docs/councillors_2026_coverage.md`.
- **ECZ re-check (December 8, 2026):** still only the 2026 presidential results; https://results.elections.org.zm/ returns 503.

## 22. Chitambo to Lusaka published; faster decoding (session 12)

Added December 9, 2026.

- **New run** `chitambo_lusaka-20260214` ("Chitambo to Lusaka, February 14, 2026"; footage `vlogs-muchinga26-scheduled-dashcam-chitambo_to_lusaka-20260214`, read only). 52 clips (lengths vary, 41 s to 10 min), 7.54 h of footage. Run on the ThinkPad T14 from December 8, 2026, 16:50 to 22:59 Zambia time: 22,149 s (6.15 h), `POTHOLE_THREADS=4`, OpenCV decoder (commit 7fc2a8d). Keyframes geolocated 27,105 of 27,128 (99.9%; 27,062 read, 43 interpolated, 23 skipped); raw 815 → merged 560 detections (1 at an interpolated position); ≥50% 274, ≥70% 25. Central 502 (Serenje 184, Kabwe 99, Kapiri Mposhi 82, Chibombo 80, Mkushi 57), Lusaka 58 (Lusaka 42, Chongwe 16). Published December 9, 2026 with `deploy/publish_run.sh` (database backup `potholes.db.bak-20261209-0043`). The live app now has four runs: 3,261 detections, 1,736 at ≥50%.
- **Earlier runs, footage vs processing time** (T14, 1 thread, OpenCV): Chipata June 17 2.25 h footage, 2.53 h processing; Chipata June 16 v2 4.12 h, 4.95 h; Chinsali to Chitambo 8.04 h footage, 6.04 h processing (§21's "6.0 h" is the processing time).
- **Faster runs** (commit a553dfc). The dashcam writes an I-frame every 15 frames and we keep every 30th frame, so every kept frame is an I-frame. With PyAV installed (`pip install av`), `process_video` decodes only the I-frames: identical frames and detections, about 3x less decoding (41 s test clip: decoding 13.6 s → 4.1 s; whole clip 30.5 s → 22.5 s on 2 cores). It falls back to OpenCV when PyAV is missing, when a clip's I-frames do not cover every kept frame, or with `POTHOLE_FAST_DECODE=0`. `processing.log` names the decoder used. The ONNX detector uses 1 thread unless `POTHOLE_THREADS` is set; use `POTHOLE_THREADS=4` on the T14. Recommended start command for the next run:
  `POTHOLE_THREADS=4 nohup python batch_process.py <DCIM folder> --date <yyyymmdd> --job <job> --title "<title>" > run-<job>.log 2>&1 &`
- **Tool fixes.** `run_summary.py` now prints footage and processing hours separately (it used to print processing time as if it were footage). `publish_run.sh` waits for the API health check after the restart instead of a fixed 3 s pause (the run list failed once because the API was still starting).
- **Static mirror** re-exported with all four runs: `python export_static.py chitambo_lusaka-20260214 chinsali_chitambo-20260214 chipata-20260616-v2 chipata-20260617`.
- **Paper track (potholepaper26):** its figure of the live app shows three runs; re-take the screenshots now that four are live. Popup and legend are unchanged.
- **ECZ re-check (December 8, 2026):** the General Election Results page still has only the 2026 presidential results (by constituency); no National Assembly or councillor results.

## 23. Lusaka to Livingstone (partial) published; Southern Province councillors (session 13)

Added December 9, 2026.

- **New run** `lusaka_livingstone-20260315` ("Lusaka to Livingstone (partial), March 15, 2026"; footage `vlogs-livingstone26-lusaka_to_livingstone-20260315`, read only). The folder holds only 7 of the drive's clips (numbers 24–27, 31–32 and 41: 09:37–10:17, 10:47–11:07 and 12:27–12:37, apparently the selection kept for a vlog edit), each 10 min at 2560×1440: 1.17 h of footage. Run on the ThinkPad T14 on December 9, 2026, 11:48 to 12:31 Zambia time, with nothing else running: 2,561 s (0.71 h, about 0.6× real time), `POTHOLE_THREADS=4`, PyAV I-frame decoder (commit b394cdd). Keyframes geolocated 3,914 of 4,200 (93.2%; 3,505 read, 409 interpolated, 286 skipped; more GPS gaps than earlier runs); raw 174 → merged 119 detections (16 at interpolated positions); ≥50% 48, ≥70% 3. All Southern: Mazabuka 72, Choma 31, Monze 16 (the footage stops before Livingstone). Published December 9, 2026 with `deploy/publish_run.sh` (database backup `potholes.db.bak-20261209-1627`, server time). The live app now has five runs: 3,380 detections, 1,784 at ≥50%.
- **Static mirror** re-exported with all five runs: `python export_static.py lusaka_livingstone-20260315 chitambo_lusaka-20260214 chinsali_chitambo-20260214 chipata-20260616-v2 chipata-20260617`.
- **Server app code** updated to the new councillors with `sudo git -C /opt/potholes/app pull` and an API restart (the frontend is unchanged).
- **Paper track (potholepaper26):** fifth run for RQ5 (the first clean timing with the PyAV decoder and 4 threads); re-take the live-app screenshots (five runs).
- **Councillors, Southern Province (December 9, 2026).** Livingstone City Council used: the mayor (Bright Hanankamba) and 18 ward councillors (page updated November 25, 2026); 13 matched, two through spelling aliases (Mosi-o-Tunya = Musi-o-tunya, Simoonga = Simonga, in `ALIASES` in `build_councillors.py`). Kafue and Mazabuka list only the council head (ward cards are placeholders); Kalomo shows ward photographs without names; Choma and Monze pages pre-date the 2026 election; Chilanga has none. 67 of 102 collected wards now match. Details in `docs/councillors_2026_coverage.md`.
- **Fix in `build_councillors.py`.** Matched wards are now keyed on the boundary layer's own spelling (`district|ward` as in `wards_2016_2021.geojson`), which is what the app looks up; before, a council spelling that differed only in case or punctuation (e.g. "Dr. Mubitana" vs "Dr.mubitana") matched but was never shown. No earlier entries were affected.
- **ECZ re-check (December 9, 2026):** the General Election Results page is unchanged since November 6, 2026 (presidential results only).

## 24. Mkushi to Chinsali published; DataLab look, Statistics page, offline copy from the same app (session 14)

Added December 13, 2026.

- **New run** `mkushi_chinsali-20260210` ("Mkushi to Chinsali, February 10, 2026"; footage `vlogs-chinsali26-scheduled-dashcam-mkushi_to_chinsali-20260210/DCIM/Movie`, read only: 27 clips in `Movie/` and 35 in the locked `Movie/RO/`, all picked up by `batch_process.py`). 62 clips, 8.75 h of footage at about 30 Mbit/s (2.3 GB per 10-minute clip). Run on the ThinkPad T14 on December 12, 2026, 08:58 to 19:24 Zambia time, `POTHOLE_THREADS=4`, PyAV I-frame decoder: 37,631 s (10.42 h, 1.19× real time; the high bitrate makes decoding slower than earlier runs at 0.6×). Nothing else ran on the T14 during the run (the Paper track's overnight script did not run that day), so the timing is clean. Keyframes geolocated 30,938 of 31,501 (98.2%; 29,363 read, 1,575 interpolated); raw 3,476 → merged 2,042 detections (93 at interpolated positions); ≥50% 1,078, ≥70% 114; none without area names. Muchinga 1,727, Central 315; Mpika 927, Chinsali 655, Serenje 286, Chama 142 (2016–2021 boundaries), Mkushi 29, Shiwang'andu 3. Published December 13, 2026 with `deploy/publish_run.sh`. The live app now has six runs: 5,422 detections, 2,862 at ≥50%.
- **Timing lesson:** estimate run time from the footage bitrate, not only its length. High-bitrate clips (over 2 GB per 10 minutes) take about 1.1–1.2× real time; the earlier 0.6× applied to lighter clips. A run can be stopped (`kill <pid>`) and restarted with the same command: finished clips are skipped and timing is recorded per clip.
- **Next footage:** Mufulira to Lusaka, January 21, 2026 (Luanshya and Mpongwe), on the Seagate drive in two folders (`vlogs-mufulira26-scheduled-dashcam-mufulira_to_lusaka-1-20260121`, 56 clips, and `-2-20260121`, 13 clips; 10.57 h). No other clips anywhere carry 20260121, so run it as one job by pointing `batch_process.py` at the drive's `projects/2026/vlogs` folder with `--date 20260121`. Then the complete Lusaka to Livingstone trip of July 14, 2026 (`vlogs-livingstone26-scheduled-dashcam-lusaka_to_livingstone-20260714`, 62 clips, 9.27 h; 10 clips carry another date). The drive has none of the missing March 15 clips.
- **Interface (commits 5712f16, f6b6bf2):** DataLab look (white header, indigo `#3B3FB0`, Montserrat and Roboto, road icon); "Staff upload" hidden in the public build and the offline copy (staff use `/upload/` directly); base maps Topographic (Esri up to zoom 13, OpenStreetMap from zoom 14), Light grey, Satellite with labels, OpenStreetMap (CARTO now needs an API key, so it is not used); indigo cluster bubbles; "Potholes detected · where?" opens a ranked list of provinces and districts; a reset-view button under the zoom controls; plainer wording ("Trip", "How sure the model is", "Potholes found"); the detections list shows 10 at a time; Area and Navigate sections fold.
- **Popup:** MP (2026), ward councillor and council head again (shared loader `lib/reps.ts`); ward, constituency, district and province are links that apply the area filter; the position links to Google Maps; "Footage by Dr. Lighton Phiri" linked to https://lightonphiri.org.
- **Footage credit:** `batch_process.py --recorded-by "<name>"` (default "Lighton Phiri") writes `recorded_by` to the run's stats. The frontend maps it to a contributor in `CONTRIBUTORS` (`frontend/lib/api.ts`: display name, website, other links); runs without the field are credited to Dr. Lighton Phiri.
- **Statistics page** (`/stats/`): trip and certainty filters, summary tiles, potholes by area (stacked by certainty; click to go from province to district, constituency and ward), potholes by trip, a table with CSV download and "View on map" links (`/?province=…&district=…`, read once when the map loads). Certainty levels use one indigo ramp (the map's red/orange/yellow fail colour-blind checks for charts).
- **Offline copy** (https://datalab-unza.github.io/code-unza25-pothole_detector/) is now the same Next.js app built with `NEXT_PUBLIC_STATIC=1`, reading `docs/data/*.json` written by `backend/export_static.py` in the API's own shapes. Rebuild it with `bash deploy/build_mirror.sh <job> [<job> ...]` (needs `frontend/node_modules` and the job folders in `backend/data/jobs/`; keeps `docs/*.md`). It cannot draw area outlines. The old hand-written `public_map.html` is gone.
- **Apache:** app pages are served with `Cache-Control: no-cache` (hashed `_next/static` files stay cached), so a deploy shows at once (commit fd35865; server pulled and `deploy.sh` re-run).
- **DataLab website:** "Apps" moved under Research and renamed "Tools" (node 97, address `/apps` unchanged).
- **Councillors and ECZ re-check (December 11, 2026):** no change. Chinsali (mayor and 14 wards) already in the data; Mkushi, Chitambo and Shiwang'andu list only their chairpersons (ward cards are placeholders); Serenje, Mpika and Lavushimanda pages pre-date the 2026 election. ECZ's General Election Results page is unchanged since November 6, 2026.
- **Analytics (planned):** self-hosted Matomo for the whole site, installed by the DataLab Website track (datalabweb26, session 03); this track then adds the tracking snippet and events.

## 25. Mufulira to Lusaka published; faster first load, Matomo, Copperbelt councillors (session 15)

- **Run:** `mufulira_lusaka-20260121`, "Mufulira to Lusaka, January 21, 2026". 69 clips, 10.57 h of footage, processed in 4.59 h (0.43× real time; `POTHOLE_THREADS=4`, `pyav_iframes`) on December 15, 2026. Keyframes 38,052: 35,486 GPS read, 1,553 interpolated, 1,013 skipped (97.3% geolocated). Detections raw 3,434 → merged 1,761; ≥50% 1,010; ≥70% 101. Copperbelt 1,219, Central 502, Lusaka 40. Published with `deploy/publish_run.sh`; seven runs live (7,183 detections; 3,872 ≥50%). Offline copy rebuilt with all seven.
- **Drive path:** after a remount the Seagate drive is at `/run/media/lightonphiri/LPHIRI-SEAGATE-2TB` (read-only, ntfs3). `/media/lightonphiri/LPHIRI-SEAGATE-2TB` is then an empty leftover folder and `batch_process.py` reports "0 clips". Check with `findmnt -l | grep -i seagate`.
- **Speed:** this run (0.43×) was far faster than Mkushi to Chinsali (1.19×) at a similar bitrate (about 29 Mbit/s). Per-clip time rose from about 218 s early in the run to about 386 s at the end. The cause is not established (machine load is the likely factor); report processing time as observed, per run.
- **Faster first load:** `/api/results-all` is cached in memory (rebuilt when a run, its track or the database changes), gzip-compressed, and route lines are thinned (5 decimals, points at least 20 m apart; `services/exporter.thin_line`, also used for the offline copy). 5.0 MB uncompressed (4–7 s) → 0.56 MB. Apache also compresses JSON and GeoJSON under `api/` and `data/`.
- **Area fixes:** the 2016–2021 ward layer had ward Muchinga (60108413, Shiwang'andu constituency) as Chama district; corrected to Chinsali (248 detections). The constituency layer spelled Mpongwe district "Mpomgwe"; corrected (the constituency name keeps that spelling, which the MP lookup is keyed to). Area names are now recomputed for all detections whenever the boundary files change (hash stored in the `meta` table).
- **Analytics:** cookieless Matomo, site 2, tracker `https://datalab.unza.zm/analytics/` (`frontend/components/Analytics.tsx`, `lib/analytics.ts`). Page views on every navigation; events: Statistics/Opened, Statistics/CSV download (level), Map/Popup area link (level), Map/Google Maps link. About page explains it and links to https://datalab.unza.zm/privacy.
- **Councillors (December 15, 2026):** Mufulira (22, page_id 3123), Kitwe (27 named; six "John Doe" placeholders and five wards not in the 2016–2021 layer left out), Masaiti (19 and chairperson Diana Mossi). 163 councillors, 121 matched. Luanshya and Mpongwe have no councillor page; Kapiri Mposhi's pre-dates the 2026 election. ECZ: still no 2026 ward results.

## 26. Lusaka to Livingstone published; lighter Statistics page, Pemba councillors, overnight queue (session 16)

- **Run:** `lusaka_livingstone-20260714`, "Lusaka to Livingstone, July 14, 2026". 52 clips, 8.31 h of footage, processed in 4.58 h by the log (16,484 s; stats.json 4.27 h), that is 0.55× real time as processing ÷ footage (the paper reports footage ÷ processing: 1.81×), `POTHOLE_THREADS=4`, `pyav_iframes`, on December 16, 2026 (03:44–08:20). Keyframes 29,900: 26,981 GPS read, 649 interpolated, 2,270 without position (92.4% geolocated; nearly all from clip 1 and the start of clip 2, before the GPS fix). Detections raw 471 → merged 427; ≥50% 167; ≥70% 9; 17 at interpolated positions. Southern 380, Lusaka 47 (Choma 142, Monze 94, Mazabuka 66, Kalomo 57, Chilanga 18, Livingstone 16, Lusaka 15, Kafue 14, Kazungula 5). Published with `deploy/publish_run.sh`; the partial March 15 run is kept (different date; the "all trips" statistics count the shared stretch twice). Eight runs live: 7,610 detections, 4,039 at ≥50%. Offline copy rebuilt with all eight (`bash deploy/build_mirror.sh` with the eight job ids; it now also writes `data/stats.json`).
- **Footage:** the Lusaka to Livingstone folder `vlogs-livingstone26-scheduled-dashcam-lusaka_to_livingstone-20260714` holds 52 clips dated July 14 (8.30 h, 97.7 GB; sequence 1–57, the gaps are dashcam photos) plus 10 clips of local Livingstone driving on July 15 and 16 (not processed). The earlier brief's "62 clips, 9.27 h" counted the whole folder. `vlogs-livingstone26-scheduled-dashcam-livingstone_to_lusaka-20260717` holds no video.
- **GPS cold start:** the dashcam had no GPS fix until 03:57:41, about 12 minutes into the trip. Clip 1 (03:45) has no position on any of its 600 keyframes and took 1,216 s (2× real time) because every frame without GPS gets several OCR retries; from clip 3 on, clips took about 250 s (0.42×).
- **Councillors (December 16, 2026):** Pemba Town Council (page_id 2627, updated December 14, 2026; chairperson Beltshazzar M. Mwiinga): 12 ward councillors, 5 matched. In the 2016–2021 ward layer the Pemba wards sit under Choma district; aliases Habankululu → Habunkululu and Hamaunda → Hamaundu. 175 councillors, 126 matched. Not usable: Kafue (page_id 4593, a template naming only chairperson Dr. Venna Zulu), Mazabuka (page_id 4405 "Civic Leaders 2026 to 2031", a template naming only Mayor Kelvin Muleya), Choma (civic leaders page from 2025; 2026 Mayor Honest Mweemba named in news posts), Chilanga (chairperson Buumba Mulunda sworn in September 9, 2026; no ward list), Monze and Kalomo (pages last changed in 2025, before the election), Zimba (2026 pages empty). ECZ: results portal returned 503 on December 16, 2026; still no 2026 ward results.
- **Mpongwe:** the 2016–2021 constituency "Mpomgwe" renamed Mpongwe in `constituencies_2016_2021.geojson` (area names recompute automatically). `build_leaders.py` now names the 2026 successors of a split constituency ("split in 2026 into Mpongwe East, Mpongwe West"); 27 constituencies changed wording, matched MPs unchanged at 92 of 156.
- **Lighter Statistics page:** new `GET /api/stats` (`backend/stats_summary.py`): counts per run, area and certainty band (`areas` = [province, district, constituency, ward]; `counts` = [run index, area index, low, medium, high]). With seven runs: 14 KB (3.4 KB gzipped) instead of `/api/results-all` (5.0 MB, 0.70 MB gzipped); totals identical. The offline copy writes `data/stats.json`. The certainty choices (any, 50%+, 70%+) sit on the band edges, so no per-detection confidence is needed.
- **Footage not yet processed (December 16, 2026):** June 18, 2026 Chipata to Lusaka (79 three-minute clips, 07:16–15:27, `vlogs-lusaka26-scheduled-dashcam-blessings_lindiwe_tracy_also_chipata-20260626`); 2023 Sinda trip (`vlogs-sinda23-trip_to_kalimba_for_ambuyas_funeral-20230630`: July 1, 26 clips, 05:29–17:57; July 2, 31 clips, 05:08–14:52; some in `DCIM/Movie/RO/`); Lusaka city driving in 2023 (three folders, about 185 clips), 2024 (95) and 2026 (about 354 apart from June 18); November 7, 2024 Livingstone to Lusaka (64 clips). All 2560×1440 like the 2026 dashcam. Order agreed with Lighton: June 18, 2026 next, then 2026 Lusaka city folders, then 2023 Sinda after a one-clip GPS test.
- **Overnight queue:** `backend/run_queue.sh <queue.tsv>` runs jobs one after another (tab-separated lines: folder, date prefix, job, title; `#` lines ignored). It skips a job whose `data/jobs/<job>/stats.json` exists and a folder with no matching clips (drive not mounted), and `batch_process.py` already skips finished clips, so a stopped queue can simply be restarted. Each job logs to `run-<job>.log`; the queue's own log lists start, end and skips. Two queues are ready in `backend/queues/`: `queue-2026-lusaka-night1.tsv` (Chipata to Lusaka June 18; Lusaka June 20 to 26; Lusaka June 28 to July 9; about 21 h of footage) and `queue-2026-lusaka-night2.tsv` (Lusaka July 10 and 13; July 24 to August 4; Lusaka and Chilanga August 4 to 6; about 20 h). No clip appears in two 2026 Lusaka folders. A third queue, `queue-2023-roads.tsv`, holds the 2023 road trips: Lusaka to Kafue Gorge and back (May 24 to 25, 2023; `vlogs-chikankata23-lusaka_to_kafue_gorge-20230524`, 46 clips) and Lusaka to Sinda and back (July 1 to 2, 2023; 57 clips). Older clips from February to April 2023 appear in several 2023 folders, so the 2023 jobs use date prefixes that take only the trip days. Order agreed with Lighton (December 16, 2026): night 1 (2026 Lusaka, with Chipata to Lusaka), then the 2023 road trips after a one-clip GPS test, then night 2. Publish each finished job with `deploy/publish_run.sh` as before.

## 27. Night 1 queue published: Chipata to Lusaka and two Lusaka city runs; 2023 GPS test (session 17)

- **Queue:** `queue-2026-lusaka-night1.tsv` ran in Lighton's terminal from December 16, 2026, 10:46 to 22:53 (12.1 h for 21.1 h of footage, 296 clips), `POTHOLE_THREADS=4`, `pyav_iframes`, all three jobs exit 0. Published with `deploy/publish_run.sh` (Chipata to Lusaka on December 16; the two Lusaka runs on December 17). Eleven runs live: 8,930 detections, 4,626 at ≥50%. Offline copy rebuilt with all eleven (`bash deploy/build_mirror.sh` with the eleven job ids; inputs `jobs7-potholeapp26-15.tgz`, `job-lusaka_livingstone-20260714-potholeapp26-16.tgz`, `jobs3-night1-potholeapp26-17.tgz` in `~/Projects/Claude outputs/`).
- **`chipata_lusaka-20260618`**, "Chipata to Lusaka, June 18, 2026": 79 three-minute clips, 3.94 h; 12,721 s by the log (stats.json 3.40 h), 0.90× real time. Keyframes 14,181: 14,043 read, 116 interpolated, 22 without position (99.8%). Raw 634 → merged 492; ≥50% 230; ≥70% 22. Lusaka 426, Eastern 66 (Chongwe 392, Katete 34, Lusaka 34, Chipata 25, Nyimba 6, Petauke 1). Districts follow the 2016 layer, so Rufunsa, Luangwa and Sinda stretches fall under older districts.
- **`lusaka-20260620`**, "Lusaka, June 20 to 26, 2026" (June 20, 22, 24, 26; same folder, prefix 2026062): 143 three-minute clips, 6.64 h; 12,585 s, 0.53×. Keyframes 23,918: 20,733 read, 125 interpolated, 3,060 without position (87.2%; GPS cold starts after parking and evening clips). Raw 806 → merged 409; ≥50% 179; ≥70% 15. Lusaka 405, Chibombo 2, Chongwe 2.
- **`lusaka-20260628`**, "Lusaka, June 28 to July 9, 2026" (`vlogs-lusaka26-scheduled-dashcam-misc_jackilla_chibu-20260709`, ten-minute clips): 74 clips, 10.54 h; 18,349 s, 0.48×. Keyframes 37,951: 36,828 read, 769 interpolated, 354 without position (99.1%). Raw 804 → merged 419; ≥50% 178; ≥70% 12. Lusaka 332, Chongwe 52, Kafue 35.
- **Speed:** clip length is not what made Chipata to Lusaka slow (the three-minute Lusaka clips ran at 0.53×); the rural run had far more detections and crops per keyframe. City runs merge about half of the raw detections because the same roads are driven repeatedly.
- **2023 GPS test:** new `backend/gps_check.py <clip> [--frames N] [--save-dir DIR]` reads evenly spaced frames with ffmpeg (read-only) and runs the same overlay OCR; PASS at ≥70% geolocated. May 24, 2023 (`20230524115211_000596.MP4`, 2560×1440): 8/8. July 1, 2023 (`20230701120419_000886.MP4`): 7/8 (one frame unreadable; one longitude misread as 31.01688 instead of 31.51688, which the batch outlier filter handles). The 2023 overlay needs no parser change, so `queue-2023-roads.tsv` can run as is.
- **Trip list:** the trip selector on the map now lists runs by footage date (from the job id), newest first.
- **Councillors:** Lusaka City Council has no usable 2026 ward list: lcc.gov.zm has an expired TLS certificate (December 16, 2026) and news reports give only older lists. ECZ still has no 2026 ward results.
- **Commits:** 7e3532e (gps_check.py, trip order; frontend deployed), plus this HOWTO and the rebuilt offline copy.

## 28. 2023 road trips published: Lusaka to Kafue Gorge and Lusaka to Sinda; queue fixes (sessions 18 and 19)

- **Queue:** `queue-2023-roads.tsv` (the drive's `projects/2023/vlogs`, 2560×1440 VIOFO footage, three years older than the 2026 runs), `POTHOLE_THREADS=4`, `pyav_iframes`, started in Lighton's terminal on December 17, 2026, 19:47. Kafue ran straight through; Sinda was interrupted twice (laptop switched off about 11:45 on December 18; a drive read error at about 14:30) and restarted each time, finishing at 16:55. Thirteen runs are now live: 10,509 detections. Offline copy rebuilt with all thirteen (inputs `jobs7-potholeapp26-15.tgz`, `job-lusaka_livingstone-20260714-potholeapp26-16.tgz`, `jobs3-night1-potholeapp26-17.tgz`, `jobs2-2023roads-potholeapp26-19.tgz` in `~/Projects/Claude outputs/`).
- **`lusaka_kafue_gorge-20230524`**, "Lusaka to Kafue Gorge and back, May 24 to 25, 2023": 46 clips, 6.33 h; 7.82 h processing (sum of per-clip times, `stats.processing_seconds`; 1.24× real time); 7.99 h by the clock (December 17, 2026, 19:47:49 to December 18, 03:46:58). Corrected in session 20: session 19 gave "3.99 h by the clock (0.63×)", which no log supports. Keyframes 45,556: 42,169 read, 3,199 interpolated, 188 without position (99.6%). Raw 1,339 → merged 799; ≥50% 317; ≥70% 32. Southern 557, Lusaka 242 (Mazabuka 395, Siavonga 162, Lusaka 144, Kafue 59, Chilanga 39; the Kafue Gorge stretch is in Chikankata today but falls under Mazabuka and Siavonga in the 2016 layer). Published December 18, 2026.
- **`lusaka_sinda-20230701`**, "Lusaka to Sinda and back, July 1 to 2, 2023": 56 of 57 clips, 7.24 h; 9.43 h processing (sum of per-clip times; 1.30× real time). Run in three segments (December 18, 2026: about 03:47 to 09:42, about 11:57 to 14:09, 15:24:00 to 16:55:15), so there is no single clock time. Corrected in session 20 (was "about 1.0× real time"). Keyframes 52,140: 48,443 read, 3,036 interpolated, 661 without position (98.7%). Raw 1,318 → merged 780; ≥50% 379; ≥70% 33. Eastern 466, Lusaka 314 (Chongwe 314, Petauke 313, Nyimba 153; Rufunsa, Luangwa and Sinda stretches fall under the older districts). Clip `DCIM/Movie/RO/20230702132133_000917.MP4` (10 min, July 2, about 13:21) failed twice with an input/output error on the drive (header readable, full read stalls), so it is missing; `stats.json` lists it under `clips_failed`. Published December 18, 2026.
- **Queue fixes (9b521af):** `batch_process.py` now skips a clip that fails to read (writes `clips/<clip>/failed.txt`), finishes the job without it, lists it in `stats.json` `clips_failed` and exits 3; `run_queue.sh` re-runs a job that has failed clips (so a restart retries them), reports the real exit code (it used to print `$?` of `date`, always 0) and appends to `run-<job>.log` instead of overwriting it. Restart from `backend/` with the environment active; if `git pull` fails on local changes, the `cd backend` on the same line does not run.
- **Area filter note (517e4c2):** under the area filter: "Areas follow the 2016–2021 electoral boundary layer, so some district names differ from today's". Deployed December 17, 2026.
- **Councillors:** no usable 2026 lists for Rufunsa, Luangwa, Nyimba, Petauke, Katete or Sinda; lcc.gov.zm still has no ward list (`docs/councillors_2026_coverage.md`).
- **Night 2 (`queue-2026-lusaka-night2.tsv`):** checked read-only: 147 clips, 20.2 h, 236 GB, all readable; about 23 h to process at the December rate.

## 29. Night 2 queue: three Lusaka city runs; missing-footage notes; processing times corrected (session 20)
Night 2 (`backend/queues/queue-2026-lusaka-night2.tsv`) started in Lighton's terminal on December 18, 2026, 17:39:11 (`backend/run-queue-2026-lusaka-night2.log`). Times below are processing times (sum of per-clip times, `stats.processing_seconds`), the measure used for every run.
- **`lusaka-20260710`**, "Lusaka, July 10 and 13, 2026": 10 clips, 1.27 h of footage; 0.78 h processing (0.61× real time; 17:39 to 18:28 by the clock). Keyframes 4,573: 3,529 read, 57 interpolated (78.4% geolocated, lower than usual because the GPS overlay could not be read on many July 10 frames, so the route line has gaps). Raw 76 → merged 46; ≥50% 20; ≥70% 0. All in Lusaka district. Published December 18, 2026 (14 runs, 10,555 detections).
- **Missing-footage note (d981a1e):** the Statistics page lists, under "Potholes by trip", each trip whose `stats.clips_failed` is not empty, with the start time read from the clip name (e.g. Sinda: one clip, July 2, 2023, 13:21). Respects the trip filter.
- **Map chip (ab215fb):** the trip details on the map (desktop sidebar) show "N clip(s) missing" in amber, linking to Statistics. Both deployed December 18, 2026 (`rcm-out-potholeapp26-20.tgz`).
- **Processing times corrected (0506126):** §28 said Kafue Gorge took "3.99 h by the clock (0.63×)" and Sinda "about 1.0× real time"; neither is supported by any log. Correct: Kafue Gorge 7.82 h (7.99 h by the clock, December 17, 19:47:49 to December 18, 03:46:58); Sinda 9.43 h (three segments, so no single clock time). Reported to the Paper track (session 32).
- **`lusaka-20260724`**, "Lusaka, July 24 to August 4, 2026": 81 clips, 10.46 h; 4.92 h processing (0.47×; 18:28:44 to 23:50:06 by the clock). Keyframes 37,675: 36,008 read, 923 interpolated (98.0%). Raw 754 → merged 451; ≥50% 198; ≥70% 18; 16 interpolated positions. Lusaka 448, Chongwe 3. Published December 19, 2026.
- **`lusaka_chilanga-20260804`**, "Lusaka and Chilanga, August 4 to 6, 2026": 56 clips, 8.47 h; 3.45 h processing (0.41×; December 18, 23:50:07 to December 19, 03:39:58). Keyframes 30,494: 29,617 read, 356 interpolated (98.3%). Raw 710 → merged 442; ≥50% 174; ≥70% 8; 7 interpolated positions. Lusaka 420, Kafue 22 (the 2016–2021 layer has no Chilanga district, so the Chilanga stretch counts under Kafue). Published December 19, 2026.
- **Night 2 totals:** 147 clips, 20.2 h of footage, 9.15 h processing (0.45×), 939 detections; all clips read, no failures. The queue finished at 03:39:58 on December 19, 2026.
- **Totals after night 2:** 16 runs, 11,448 detections (live app and offline copy).
- **Offline copy** rebuilt with all 16 runs (inputs in `~/Projects/Claude outputs/`: the four listed in §28 plus `jobs3-night2-potholeapp26-20.tgz`).

## 30. 2024 trips and Lusaka to Mkushi queue (session 21)
Unprocessed footage on LPHIRI-SEAGATE-2TB was listed read-only (listing and ffprobe only) and compared with the 16 published job ids. Queue `backend/queues/queue-2024-trips-and-mkushi.tsv` (b1eb698, c3a880c): 201 clips, about 33.5 h of footage, about 29 h estimated (0.45× city, 1.25× highway). Chifwema runs first so that a short 2024 run shows early whether the 2024 overlay reads. `gps_check.py` on `20241112122101_000121.MP4` gave 12/12 frames geolocated (PASS). Started in Lighton's terminal on December 19, 2026, 05:42:04 (`backend/run-queue-2024-trips-and-mkushi.log`).
- **Drive drop:** LPHIRI-SEAGATE-2TB disconnected at about 07:55; the last 5 Chifwema clips failed to open and the other three jobs were skipped ("0 clips"). Lighton reconnected it and restarted the queue at 13:02:57 (first log kept as `run-queue-2024-trips-and-mkushi-part1.log`); only the 5 missing clips were re-run.
- **`lusaka-20241112`**, "Lusaka, November 9 to 15, 2024": 19 clips (one November 9 clip in `RO/`), 2.56 h of footage; 2.98 h processing (1.16×). Keyframes 18,403: 17,714 read, 556 interpolated (99.3%). Raw 771 → merged 235; ≥50% 117; ≥70% 29; 9 interpolated positions. Lusaka 223, Chongwe 12. Published December 19, 2026 (17 runs).
- **`lusaka_mkushi-20260209`**, "Lusaka to Mkushi, February 9, 2026": 41 clips, 6.25 h; 2.98 h processing (0.48×; 13:47:44 to 17:01:07 by the clock). Keyframes 22,492: 20,422 read, 1,379 interpolated (96.9%). Raw 1,193 → merged 678; ≥50% 369; ≥70% 36; 37 interpolated positions. Central 637 (Kabwe 357, Kapiri Mposhi 117, Mkushi 90, Chibombo 73), Lusaka 41 (Lusaka 33, Chongwe 8). With "Mkushi to Chinsali" this completes Lusaka to Chinsali. Published December 20, 2026 (18 runs).
- **`lusaka-20241129`**, "Lusaka, November 29 to December 6, 2024": 76 clips, 10.21 h; 9.51 h processing (0.93×; December 19, 17:01:08 to December 20, 02:51:38). Keyframes 73,557: 71,061 read, 1,513 interpolated (98.7%). Raw 4,412 → merged 1,328; ≥50% 711; ≥70% 90; 38 interpolated positions. Lusaka 1,147, Kafue 97, Chilanga 31, Chongwe 29, Chibombo 24. Published December 20, 2026 (19 runs, 13,689 detections).
- **`livingstone_lusaka-20241107`**, "Livingstone to Lusaka, November 7 to 8, 2024": 65 clips, 10.16 h; 8.26 h processing (0.81×; 02:51:38 to 11:25:33 by the clock). Keyframes 73,129: 71,401 read, 1,617 interpolated (99.8%). Raw 3,554 → merged 1,427; ≥50% 614; ≥70% 61; 35 interpolated positions. Southern 1,283 (Choma 396, Mazabuka 395, Kalomo 221, Monze 175, Pemba 73, Kazungula 22, Livingstone 1), Lusaka 144 (Kafue 67, Lusaka 54, Chilanga 23). Published December 20, 2026.
- **Queue totals:** 201 clips, 29.2 h of footage, 23.7 h processing (0.81×), 3,668 detections; no clips lost (the five that failed during the drive drop were re-read). The queue finished at 11:25:33 on December 20, 2026.
- **Totals:** 20 runs, 15,116 detections (live app and offline copy).
- **Offline copy** rebuilt with all 20 runs (inputs in `~/Projects/Claude outputs/`: the five listed in §29 plus `jobs4-2024trips_mkushi-potholeapp26-21.tgz`, which excludes the per-clip `clips/` folders).
- Not queued: the 2023 "unsorted" folders (Lusaka and misc, about 330 clips), Kafue Gorge cycling (3 clips) and the Mathew Bwalya clips (8); left for a later queue once sorted.
- App commits are authored "Lighton Phiri" <lighton.phiri@unza.ac.zm> from this session on (as in the Paper track).

## 31. 2023 unsorted Lusaka footage queue; footage processed on the Statistics page (session 22)
The five 2023 folders left out in §30 were listed read-only (listing and ffprobe only). Clips were grouped into runs by recording date (from the file names). Queue `backend/queues/queue-2023-unsorted.tsv` (81cd8e6): 6 jobs, 233 clips, 330 GB, about 27 h of footage. `gps_check.py` passed on one clip per folder, all in Lusaka: `20230522164229_000003.MP4` 6/6, `20230611154805_000688.MP4` 6/6, `20230630162204_000819.MP4` 4/4, `20230719135246_000176.MP4` 4/4. Started in Lighton's terminal on December 20, 2026, 14:07:29 (`backend/run-queue-2023-unsorted.log`).
- **Several date prefixes per job** (81cd8e6): the date field of a queue line, and `batch_process.py --date`, now take comma-separated prefixes (e.g. `20230526,20230527`), so a job can pick its days without catching clips that belong elsewhere.
- **Left out:** the `RO/` (locked) clips of February 19 to May 24, 2023 (14 clips; the same files are on the `misc23` and `mostly_lusaka` cards, and `20230524132157_000604.MP4` is already in `lusaka_kafue_gorge-20230524`), and `vlogs-chikankata23-kafue_gorge_cycling-20230524` (GoPro, no dashcam overlay). The `RO/` clips that belong to a card's own days (June 24 and 30; July 3, 4 and 6) are included.
- **Footage processed** (eed11c1, 364b677): the Statistics page has a table of footage per trip (clips, hours = frames ÷ fps, share of keyframes located on the map, missing clips) with an "All trips" total; it follows the Trip selector. Frontend build `rcm-out-potholeapp26-22.tgz` deployed on December 20, 2026 and checked at 375 px and desktop (20 trips, 1,190 clips, 134.8 h before this queue).
- **`lusaka-20230522`**, "Lusaka, May 22, 2023": 8 clips, 1.24 h of footage; 1.10 h processing (0.89×; 14:07:29 to 15:15:33). Keyframes 8,934: 8,861 read, 29 interpolated (99.5%). Raw 172 → merged 114; ≥50% 43; ≥70% 2; 2 interpolated positions. Lusaka 111, Chongwe 3. Published December 20, 2026 (21 runs).
- **`lusaka-20230526`**, "Kafue Gorge to Lusaka, May 26, and Lusaka, May 27, 2023" (queued as "Lusaka, May 26 to 27, 2023"; the May 26 clips start near Kafue Gorge, Mazabuka district in the 2016–2021 layer, and drive back to Lusaka from 18:00 to 20:30): 27 clips, 3.68 h; 5.09 h processing (1.38×; 15:15:33 to 20:27:42). Keyframes 26,509: 24,722 read, 1,624 interpolated (99.4%). Raw 562 → merged 390; ≥50% 180; ≥70% 8; 21 interpolated positions. Southern 191 (Mazabuka), Lusaka 199 (Lusaka 142, Kafue 32, Chongwe 13, Chilanga 12). Published December 21, 2026 (22 runs).
- **`lusaka-20230602`**, "Lusaka, June 2 to 11, 2023": 33 clips, 4.12 h; 4.41 h processing (1.07×; December 20, 20:27:42 to December 21, 00:59:56). Keyframes 29,673: 27,468 read, 1,310 interpolated (97.0%). Raw 1,138 → merged 352 (long standstills); ≥50% 169; ≥70% 9; 20 interpolated positions. Lusaka 351, Chongwe 1. Published December 21, 2026 (23 runs).
- **Drive drop:** LPHIRI-SEAGATE-2TB disconnected during `lusaka-20230624` (18 June 30 clips, 14:48 to 19:55, failed; both July jobs skipped with "0 clips"; queue ended 08:23:43 on December 21). Lighton reconnected it and restarted the queue at 11:52:47 (first log kept as `run-queue-2023-unsorted-part1.log`); only the 18 clips were re-read.
- **`lusaka-20230624`**, "Lusaka, June 24 to 30, 2023": 73 clips (3 in `RO/`), 7.82 h; 9.39 h processing (1.20×; December 21, 00:59:56 to 08:23:43, then 11:52:47 to 14:06:52). Keyframes 56,335: 52,022 read, 3,010 interpolated (97.7%). Raw 2,683 → merged 768; ≥50% 322; ≥70% 19; 44 interpolated positions. Lusaka 768. Published December 21, 2026 (24 runs).
- **`lusaka-20230703`**, "Lusaka, July 3 to 15, 2023": 39 clips (4 in `RO/`), 4.75 h; 5.33 h processing (1.12×; 14:06:52 to 19:35:01). Keyframes 34,176: 32,450 read, 1,213 interpolated (98.5%). Raw 1,006 → merged 408; ≥50% 182; ≥70% 11; 14 interpolated positions. Lusaka 401, Chongwe 7. Published December 21, 2026 (25 runs).
- **`lusaka-20230716`**, "Lusaka, July 16 to 26, 2023": 53 clips, 5.39 h; 6.70 h processing (1.24×; December 21, 19:35:01 to December 22, 02:26:43). Keyframes 38,824: 35,024 read, 2,462 interpolated (96.6%). Raw 1,338 → merged 526; ≥50% 261; ≥70% 19; 31 interpolated positions. Lusaka 515, Chongwe 9, Kafue 1, Mazabuka 1. Published December 22, 2026 (26 runs).
- **Queue totals:** 233 clips, 27.0 h of footage, 32.0 h processing (1.19×; slower than the 0.86× to 1.16× expected for city runs), 2,558 detections; no clips lost (the 18 that failed during the drive drop were re-read). The queue finished at 02:26:43 on December 22, 2026.
- **Totals:** 26 runs, 17,674 detections (8,682 at 50% or more); 1,423 clips and 161.8 h of footage on the Statistics page.
- **Offline copy** rebuilt with all 26 runs. Inputs in `~/Projects/Claude outputs/`: the six listed in §30 plus `jobs6-2023unsorted-potholeapp26-22.tgz` (28 MB, without `clips/`). Build order (oldest footage first): lusaka-20230522 lusaka_kafue_gorge-20230524 lusaka-20230526 lusaka-20230602 lusaka-20230624 lusaka_sinda-20230701 lusaka-20230703 lusaka-20230716, then the 2024 and 2026 runs as in §30.
- **Unprocessed footage listed in §30:** all queued; only the excluded locked clips and the GoPro cycling folder remain.
- **About page architecture** (4f6de53): seven-step pipeline (Record, Keyframes, GPS overlay, Detection, Merge, Areas, Publish) and a three-part "How the parts fit together" diagram (laptop processing, DataLab server with SQLite and the read-only FastAPI JSON API behind Apache, browser and offline copy), built in HTML so it reflows at 375 px. Frontend build `rcm-out-potholeapp26-22b.tgz` deployed December 22, 2026. A plain-language primer for Lighton is in Google Drive: `notes-unza25-pothole_detector_project-application_primer` (https://docs.google.com/document/d/1fN811Q3DM_O83Z0DbbXB8epuqBsHdA_cfqsC9-Op0qg/edit).
- **Overlapping trips:** merging works within one job only, so roads driven in several years show several sets of markers under "All trips". Planned for session 23: a default "latest survey" view per road segment (using each run's driven route, not only its detections) and a "compare periods" view.

## 32. Latest survey view and comparison (session 23)
- **Model decision** (Lighton, December 22, 2026): no re-run with YOLO11 (about 133 h of processing and new paper figures; Figure 9 of the paper shows no detector clearly better). The app keeps `Samdutse/pothole-yolov8` at confidence 0.40. The 26 published runs are final for arXiv v1.
- **Matomo:** the Road Condition Monitor is site ID 2 (`frontend/lib/analytics.ts`; recorded in the DataLab website `UPGRADE-LOG.md`, December 12, 2026). The offline copy is an alias of the same site.
- **Decisions shared with the Paper track** (reply of December 22, 2026, potholepaper26 session 34; paper draft 20261222-2, commit 6d6b281):
  - **D88, deployed detector:** the live app and all 26 published runs use `Samdutse/pothole-yolov8` (one-class YOLOv8s from Hugging Face), zero-shot, ONNX Runtime on CPU, stored at confidence 0.40. YOLO11n and YOLO11s are fine-tuning experiments only and are not deployed. Always name the live model "Samdutse/pothole-yolov8 (YOLOv8s)".
  - **D89, keep YOLOv8, no re-run** (Lighton's decision): on the 1,124-frame test set (201 potholes), full frame, at 0.4, Samdutse has recall 0.040 (8 potholes) and precision 0.066; fine-tuned YOLO11 has recall 0.005 to 0.010 (1 to 2 potholes) and precision 0.09 to 0.22 on a handful of detections. mAP50: 0.024 against 0.013 to 0.025. Best F1 (tuned on the test set): 0.069 against 0.058 to 0.073. No detector is clearly better and none is accurate enough on Zambian roads. Replace the detector only when a locally fine-tuned model is clearly better on the test set, and then only for footage recorded from then on.
  - **D90, processing:** keyframes are every 30th frame (1 per second at 30 fps, 2026 footage; 2 per second at 60 fps, 2023 and 2024 footage); Tesseract OCR with the error-correcting parser, outlier filters and interpolation; threshold 0.40 stored, 50% and above shown by default; area names from the 2016–2021 electoral boundaries; processing offline on the laptop, only GeoJSON, routes and crops uploaded to a read-only FastAPI and SQLite service; the model never runs on the server; processing time is the sum of per-clip times.
  - **D91, merging:** 15 m within one run only, none across runs, so a pothole passed on several runs appears once for each. Totals are "detections", not "potholes".
  - **D92, shares:** the paper's "positioned" share excludes interpolation (`keyframes_with_gps / keyframes_processed`), as does the summary card "Frames with a GPS position"; "located on the map" in the Footage processed table includes it.
  - **D93, totals:** arXiv v1 reports all-survey totals (26 runs, 17,674 detections); the "latest survey" and "compare periods" views are future work there. A journal version would report both. Published statistics must not change for v1.
- **Design** (agreed with Lighton, December 22, 2026). Similar tools report on short road sections and keep "latest" and "all" as separate layers (Vaisala RoadAI: 10 m segments; Mapillary map styles; Montreal 2010/2015 pavement slider), none on single defects.
- **Latest survey (default map view):** the unit is a place on the road, never a whole trip. A detection is hidden only when a later run drove within 20 m of it in the same direction (within 60°), whether or not that run detected anything. Trips that share only part of a route are therefore handled road by road, crossing a road does not count as driving it, and each direction is replaced only by a later drive in that direction. Runs are ordered by their last day; within a run, the 15 m merge applies and nothing is replaced. Result: 13,065 of 17,674 detections (6,511 of 8,682 at 50% or more).
- **Why same direction:** same road and direction driven again within 45 days: 36% of detections found again within 15 m (nearby random points on the route: 24%); opposite direction only: about 20%, no better than chance.
- **All surveys** (`?view=all`) is the earlier behaviour. A single trip is shown in full, as before.
- **Compare periods** (`?view=compare&from=2024&to=2026`): periods are the calendar years of the footage. Road driven in both periods in the same direction is cut into stretches of up to 500 m that follow the route (not grid squares, so parallel roads are never pooled). Counts use the latest survey within each period and all stored detections (0.40 and above). Verdict: under 6 detections in the two periods together "too few to judge"; |a − b| / √(a + b) of 2.5 or more "fewer/more detected"; otherwise "similar". Never "repaired".
- **Frame-rate correction:** 2023 and 2024 footage was read at 2 keyframes per second, 2026 at 1 (D90), which alone finds more in the earlier years. A detection seen in n keyframes at twice the rate counts min(1, n / 2) when compared with 1 per second. This lowers 2024 from 922 to about 671 and 2023 from 729 to about 514 in the comparisons with 2026; without it, 15 stretches instead of 7 would be marked "fewer" for 2024 and 2026. Raw counts are always shown; verdicts use the adjusted ones.
- **Check of the rule:** four pairs of surveys made weeks apart: 6 of 132 judged stretches flagged (about 1 in 20). Period pairs:

  | Periods | Road in both | Earlier → later detections | Adjusted | Fewer | More | Similar | Too few |
  |---|---|---|---|---|---|---|---|
  | 2023 and 2024 | 159 km | 623 → 796 | same rate | 2 | 8 | 61 | 616 |
  | 2023 and 2026 | 157 km | 729 → 448 | 514 → 448 | 1 | 1 | 40 | 700 |
  | 2024 and 2026 | 197 km | 922 → 390 | 671 → 390 | 7 | 1 | 36 | 1,264 |

  Kilometres count each driving direction separately.
- **Limits:** a GPS error over 20 m can leave an old marker showing; two same-direction roads under 20 m apart can be confused; season, light, speed and lane differ between periods, so part of any change may come from the footage and not the road; the frame-rate correction is an estimate.
- **Code:** `backend/services/surveys.py` (rules, pure Python), `backend/build_surveys.py` (writes `data/surveys.json`; run by `deploy/publish_run.sh` after each import), `GET /api/surveys`, `export_static.py` (same file for the offline copy), `frontend/components/ComparePanel.tsx`, `frontend/lib/surveys.ts`. Tests: `python -m pytest tests/test_surveys.py`. After removing or re-importing a run by hand, run `build_surveys.py` again.
- **Statistics page:** published totals unchanged (`/api/stats` is byte-identical); new tables "Latest survey of each road" and "Change between two periods", each with a CSV download. Counts are now labelled "detections" (D91).
- **Map behaviour:** moving the certainty slider or switching view no longer moves the map; on phones, tapping a list entry now goes to that place (the map used to reframe over it).
- **Frontend build** `rcm-out-potholeapp26-23.tgz`; offline copy rebuilt with the same 26 runs (order in §31).

## 33. Photo review of the comparison, and two changes to it (session 24)
- **Paper track decisions** (potholepaper26 session 34, December 22, 2026, answering the session 23 brief):
  - **D94:** arXiv v1 keeps the all-survey totals (26 runs, 17,674 detections, 8,682 at 50% and above). It now says that the map opens on the latest survey of each road (6,511 of 8,682 shown), that "All surveys" shows the paper's totals, and that a third view compares two years. Supersedes the future-work part of D93.
  - **D95:** paper Figures 4 to 6 recaptured from `?view=all`.
  - **D96:** the paper compares no detection counts between years, so it needs no frame-rate caveat beyond D90. The repeatability result (36% against 24%) and the period comparisons go to the journal version, with a script in the paper repository.
  - **D97:** no draw.io or SVG architecture diagrams exist: the session 22 architecture brief never reached the Paper track. It was sent again in session 24. The About page keeps its HTML diagrams until the SVG files arrive.
  - **D98:** draft 20261222-3, awaiting Lighton's approval for arXiv.
- **Review of the 8 stretches flagged for 2024 and 2026** (all 94 crops, by eye). None shows a real change in the road:

  | Road | Middle of stretch | 2024 → 2026 | What the crops show | Possible potholes |
  |---|---|---|---|---|
  | Kamloops Road | -15.40224, 28.33910 | 14 → 0 | 13 dashboard fitting, 1 worn marking | 0 |
  | Nangwenya Road, Kalingalinga | -15.40067, 28.33110 | 12 → 0 | 11 dashboard fitting, 1 worn marking | 0 |
  | Nangwenya Road, Mass Media | -15.40417, 28.31925 | 12 → 0 | 7 dashboard fitting, 2 markings or bumps | 3 |
  | Independence Avenue | -15.42268, 28.29358 | 15 → 2 | other cars, kerbs, paint, glare, shadows | 1 |
  | Kafue Road, Makeni | -15.47580, 28.26025 | 0 → 7 | slots in a concrete wall | 0 |
  | Makishi Road, north | -15.40892, 28.28801 | 12 → 0 | kerb stones in the dark | 0 |
  | Makishi Road, south | -15.41489, 28.28893 | 8 → 0 | kerb stones in the dark | 1 |
  | Kayombo Road | -15.42336, 28.29033 | 12 → 0 | kerb stones in the dark | 0 |

- **No known repairs:** Lighton knows of no patched roads among those he uses often (December 22, 2026), so there is no stretch yet on which "fewer detected" can be tested against a real repair.
- **Why not a minimum certainty:** the kerb stones score up to 0.81. With a minimum of 0.7 one stretch is still flagged and all others become "too few to judge" (at 0.5: 2 flagged, 9 similar, 1,297 too few).
- **Change 1, boxes that cannot be potholes are left out of Compare periods:** the box is at the same place on the screen (overlap, IoU, of 0.8 or more) as at least 5 others of the same trip and day, so it is part of the car; or it covers more than 10% of the frame (trees, walls, sky). Over all 26 runs: 741 and 672 detections, 1,243 with either sign (7.0%); 511 of the 8,682 at 50% or more. Checked by eye: two random crops from each of the 26 groups of repeated boxes and 40 random large boxes, no pothole in any.
- **Change 2, "Filmed in the dark, not judged":** a stretch with enough detections is not judged when at least half of those in either period were recorded with the sun below the horizon (calculated from the time and position on the overlay).
- **Unchanged:** Latest survey, All surveys, Statistics totals and the published files keep all 17,674 detections (D94). `stats.json` is byte-identical.
- **Result:**

  | Periods | Detections counted | Left out | Fewer | More | Similar | Dark | Too few |
  |---|---|---|---|---|---|---|---|
  | 2023 and 2024 | 576 → 718 | 125 | 1 | 4 | 43 | 16 | 623 |
  | 2023 and 2026 | 676 → 418 | 83 | 0 | 2 | 15 | 21 | 704 |
  | 2024 and 2026 | 833 → 368 | 111 | 1 | 1 | 16 | 20 | 1,270 |

  The 2 stretches still flagged for 2024 and 2026 (Independence Avenue and Kafue Road) are false alarms too; the panel says so.
- **Check of the rule:** all 41 pairs of trips made within 45 days that share judged stretches. Flagged before: 43 of 515 (8.3%); after: 15 of 273 (5.5%).
- **Limits:** kerbs by day, cars, markings and walls are still counted. The time of day is known for detections, not for the route, so a drive in the dark that detected nothing is not recognised. Box sizes assume 2560 × 1440 frames (`FRAME_PX`).
- **Phones:** Compare periods now opens on the flagged stretches (it opened on the whole region), and the reset button returns to them.
- **Code:** `not_road` and `is_dark` in `backend/services/surveys.py`; each stretch in `surveys.json` has `out` (detections left out per period); the CSV has two "Left out" columns; `export_static.py` passes the boxes to the same rules. 3 new tests (11 in `tests/test_surveys.py`).
- **Script for the paper:** `python evaluation/count_not_road.py` prints the 1,243 of 17,674 and the share per run from `docs/data` (the published files), without the server or the footage.
- **Paper track replies to the session 24 brief** (December 22, 2026):
  - **D99:** v1 totals unchanged; one limitation sentence says that at least 7% (1,243 of 17,674) of the detections cannot be road defects. Journal version: mask the dashboard and reject very large boxes before merging. Draft 20261222-4.
  - **D100:** no architecture figure in v1. The three draw.io diagrams (architecture, pipeline, interaction) are planned for Paper session 35, after arXiv v1, in `figures/drawio/` of the paper repository, each with an SVG for the About page.
- **Frontend build** `rcm-out-potholeapp26-24.tgz`; offline copy rebuilt with the same 26 runs.

## 34. Photo review for the other two pairs of years (session 25)
- **arXiv v1 not submitted** (checked December 23, 2026: no submission in the Paper track's decisions; package 20261223 built that morning). The main map therefore stays as it is, because v1 quotes 6,511 detections for the latest survey.
- **draw.io diagrams:** `figures/drawio/` does not exist in the paper repository yet, so the About page keeps its HTML diagrams.
- **Paper track decisions** (potholepaper26 session 34, December 22 and 23, 2026):
  - **D101 to D103:** affiliations; the paper names Road Safety in Zambia as the parent project; models, datasets and software cited where used.
  - **D104 (revises D100), confirmed by D107:** architecture figure A goes into arXiv v1, drawn in Paper session 35 before submission. The draw.io files A, B and C, with PDF and SVG exports, follow for slides and the website; the SVG paths come to the App track once drawn.
  - **D105:** the limitation sentence now states the rule as measured (same place on the screen, IoU 0.8 or more, as at least five others of the same run and day; or over a tenth of the frame). Figures unchanged. Draft 20261223.
  - **D106:** journal version uses 15 of 273 (5.5%) against 43 of 515 (8.3%) as the control for Compare periods.
- **Review of the 7 stretches flagged for 2023 and 2024, and 2023 and 2026** (all 76 crops, by eye). None shows a real change in the road:

  | Years | Road | Middle of stretch | Detections | What the crops show | Possible road damage |
  |---|---|---|---|---|---|
  | 2023, 2024 | Addis Ababa Drive | -15.40707, 28.30770 | 12 → 2 | 4 street lamps, 2 verges, kerb, shadow, windscreen reflection, litter; 2024: dirt, car door | 2 (2023) |
  | 2023, 2024 | Great East Road, Rhodes Park | -15.39911, 28.30720 | 0 → 9 | 4 car parts, bicycle, marks on paving and dirt, 1 blur | 0 |
  | 2023, 2024 | Independence Avenue, Kamwala | -15.42275, 28.29337 | 3 → 14 | other cars, road paint, kerbs, glare, shadows | 1 (2023) |
  | 2023, 2024 | Independence Avenue, Woodlands | -15.43243, 28.33048 | 0 → 9 | 8 white kerb stones by day, 1 patch of grass | 0 |
  | 2023, 2024 | Great East Road, Kamanga | -15.37608, 28.37861 | 0 → 7 | 5 blurred spots, probably on the windscreen; 2 dark shapes on the verge | 0 |
  | 2023, 2026 | Kafue Road, Makeni | -15.47547, 28.26041 | 0 → 8 | 7 slots in a concrete wall, 1 sign on it | 0 |
  | 2023, 2026 | Kamloops Road | -15.38932, 28.34248 | 1 → 11 | kerb stones, litter and openings in the drain, car door; 2023: road arrow | 0 |

  With the 2 stretches of §33, all 9 stretches flagged now are false alarms. Independence Avenue (Kamwala) and Kafue Road are flagged in two pairs, on mostly the same photos.
- **App:** text of the Compare periods panel and the About page now covers all three pairs of years. No rule, count or data file changed (`docs/data` is identical after the rebuild).
- **Proposal, not built: a third sign of a box that cannot be a pothole.** A box that ends above y = 600 of 1,440 is above the road. There are 360 such detections, 353 of them not caught by the two rules of §33 (236 of those in Latest survey). In a random 40 of the 353, all were sky, trees, birds, the sun or street lamps. Between 600 and 650 real road appears, so 600 is the limit. Addis Ababa Drive would go from 12 → 2 to 8 → 2 and no longer be flagged. It would change the paper's 1,243 (D99, D105) and 15 of 273 (D106), so it should wait for arXiv v1 and go in together with the main map change.
- **Number plates in close-up photos:** done in session 26 (§35).
- **Frontend build** `rcm-out-potholeapp26-25.tgz`; offline copy rebuilt with the same 26 runs.

## 35. Number plates and faces blurred; draw.io diagrams on the About page (session 26)
December 23, 2026.
- **arXiv v1 not submitted** (checked December 23, 2026; draft 20261223-3 awaits approval), so the main map and the detection rules are unchanged. No count changed: 26 runs, 17,674 detections.
- **Check of all 17,674 published close-up photos.** Two licence plate detectors (YOLOv9-t and YOLOv9-s, open-image-models) read every photo at a low score (0.10), a third pass zoomed in on every vehicle found by YOLOX, and YuNet looked for faces. All results were reviewed by eye on contact sheets. **742 likely plates and 16 faces, in 581 photos of all 26 runs, are blurred**; roughly 70 of the plates could be read in full or in part, and the rest are blurred as a precaution. A small plate or face can still have been missed, and the About page says how to report one.
- **The drawn box misleads the detector.** Each photo has a red box and the label "Pothole 0.47" drawn on it, which plate detectors take for a plate. `blur_plates.py` removes the red drawing before looking.
- **How the blur works:** each plate or face, with a margin, is reduced to 3 x 2 pixels and stretched back, so nothing readable is left.
- **New step before publishing a run** (laptop, `backend/`):
  1. `python blur_plates.py find data/jobs/<job>` looks for plates and faces and writes `plates_review.jpg` in the job folder.
  2. Look at the sheet: green boxes will be blurred, yellow ones will not. To correct: `python blur_plates.py find data/jobs/<job> --drop 4,9 --add 31`.
  3. Run the false marker filter on the run and push its list (§39).
  4. Publish as usual (§21). `publish_run.sh` and `export_static.py` use the blurred copies and stop if the run was not checked.
- **Originals:** `crops/` on the laptop is never changed; blurred copies are in `blurred/`. `plates.json`, `plates_candidates.json` and the review sheet stay on the laptop and are never published.
- **Commit codes changed on December 23, 2026.** The photos were replaced in every version of the offline copy, so all commits have new codes and the tag `potholepaper26-arxiv-v1` moved with them. Codes quoted in this file are the new ones. A clone made before that date must be brought in line with `git fetch origin && git reset --hard origin/main` (untracked files are kept), never `git pull`.
- **About page:** Privacy text corrected (photos can show vehicles, people or part of the street; plates and faces blurred where found; contact address), and the Paper track's three draw.io diagrams added from `figures/drawio/` in the paper repository (`frontend/public/diagrams/`). The paper repository holds the originals: copy the SVG files again if they change.
- **Database backup (new, nightly):** `deploy/backup_db.sh`, installed as `/usr/local/sbin/potholes-backup.sh` and started by `/etc/cron.d/potholes-backup` at 03:07 server time (05:07 Lusaka). It takes a consistent copy, checks it, keeps 30 days in `/opt/potholes/backups/` and copies it to the Google Drive folder "DataLab Road Condition Monitor backups" (lighton.phiri@unza.ac.zm). Log: `/var/log/potholes-backup.log`. First run and a test restore from Drive done on December 23, 2026 (26 runs, 17,674 detections). To restore: stop `potholes-api`, unzip the wanted copy over `backend/data/potholes.db`, `chown potholes:potholes` it, start the service. The close-up photos are not in this backup; they and the database can also be rebuilt from the job folders on the laptop with `import_job.py`. `publish_run.sh` still makes its own copy before each import.
- **Paper track decisions** (potholepaper26 session 35, December 23, 2026):
  - **D108:** architecture figure in the paper (Figure 4) and three draw.io diagrams with PDF and SVG exports; use the SVG files in browsers and the PDF files elsewhere.
  - **D109:** definitions and citations pass over the whole paper; seven references added.
  - **D110:** six statements corrected, for approval with the draft. Two concern this app: some published crops showed readable plates, with blurring described as planned (now done); and the claim of nightly backups of the server database was removed (nightly backups now exist).
  - **D111:** the paper says "commodity computer" in place of "laptop" and "without a graphics processing unit"; the hardware is given once and in the cost table. The About page and the diagrams use the same wording.
  - **D112:** the last section of the paper is now "Conclusion, Ongoing and Future Work". Draft 20261223-3.
  - **D113:** the paper now says that plates and faces in the published crops are blurred (figures above), that the check came after first publication, and that a very small plate may have been missed; requirement R5 mentions the nightly backup again. Draft 20261223-4.
  - **D114:** arXiv v1 was held until the new commit codes were on GitHub, which they are since December 23, 2026 (release tag now 291eb8a; `evaluation/count_not_road.py` added in 5c99cd0a).

## 36. Boxes that are almost never potholes hidden everywhere (session 27)
December 23, 2026.
- **arXiv v1 was submitted on December 23, 2026** (submit/8555008, on hold, no number yet), so the main map could be cleaned. The app as the paper describes it (26 runs, 17,674 detections, 8,682 at 50% and above) is kept as the tag `road-condition-monitor-arxiv-v1` (commit 2176fd82). The older tag `potholepaper26-arxiv-v1` holds the evaluation code; its offline copy has 7 runs only.
- **Three rules** (`hidden_rules` in `backend/services/surveys.py`; boxes are in pixels of the 2,560 × 1,440 frame; one rule is enough):

  | Rule | Exact test | All certainties | 50% and above |
  |---|---|---|---|
  | Same place on the screen | overlap (IoU) of 0.8 or more with at least 5 other boxes of the same run and day | 741 | 236 |
  | Very large | area over 10% of the frame | 672 | 373 |
  | Above the road | lower edge above row 600 (y2 < 600) | 360 | 178 |
  | **Any rule** | | **1,596** | **683** |

- **Totals:** hidden boxes come out before the latest survey is worked out.

  | | Before | After | Before, 50% and above | After, 50% and above |
  |---|---|---|---|---|
  | All surveys | 17,674 | 16,078 | 8,682 | 7,999 |
  | Latest survey | 13,065 | 12,021 | 6,511 | 6,075 |

- **Photo check:** the photos of all 1,596 were looked at, most of them small on contact sheets and about 50 larger. 7 clearly show road damage and 7 are unclear, so say "almost never a pothole", never "cannot be a pothole":
  - Same place: 2 clear (27f766f48a9d and e7079e8235e8, the same broken patch seen while the car stood still), 1 unclear (a0a218d8c8b2). The rest are the dashboard fitting, window frame, reflections, and dark sky, verges or kerbs that fill the same part of the picture.
  - Very large: 5 clear (81bc96d20840, 83406d062b3d, 4eb0c228d593 and 98896599d0b8 are broken surfaces; 578269680eeb is a hole full of water), 6 unclear (99b27c7e7e4e, 2bd9cfc8ba5d, c43e30975b03, 30ca6fd8dcee, 8b0ebed6a74e and ab0c04df65f3: broken road edges and worn surfaces).
  - Above the road: none. All are sky, trees, lamps, solar panels, signs, vehicles or buildings; two are on the road surface or kerb far ahead (a line across the road, a drain opening), neither a pothole.
- **Tests on hand labels:** the Paper track found that the second and third rules hide none of its 289 labelled pothole boxes. The first rule needs a whole run; it hides nothing in the two runs that contain the labelled stretches, so labels do not test it, and the photo check above is its only test.
- **Where they are hidden:** Latest survey, All surveys, single trips, Statistics, area totals and Compare periods. One line under the summary and one on the Statistics page give the number; the About page explains the rules (`/about#hidden`).
- **Nothing is deleted.** The database, the job folders and the published photos keep every detection. Two downloads list them with the rule in `hidden_rule`: `GET /api/detections.csv` (every run; `data/detections.csv` in the offline copy) and `GET /api/geojson/<job>` (one run).
- **Compare periods** (third rule added):

  | Periods | Detections counted | Left out | Fewer | More | Similar | Dark | Too few |
  |---|---|---|---|---|---|---|---|
  | 2023 and 2024 | 556 → 713 | 150 | 0 | 4 | 44 | 16 | 623 |
  | 2023 and 2026 | 653 → 409 | 115 | 0 | 2 | 14 | 19 | 707 |
  | 2024 and 2026 | 827 → 360 | 125 | 1 | 1 | 16 | 19 | 1,271 |

  Addis Ababa Drive is no longer flagged; the 8 stretches that still are were all found to be false alarms in §33 and §34.
- **Trips made at most 45 days apart:** 11 of 263 judged stretches flagged (4.2%); with the two earlier rules 15 of 273 (5.5%). Script: `python evaluation/check_weeks_apart.py` (38 pairs of trips still have judged stretches; §33 counted 41 before stretches filmed in the dark were set aside).
- **One marker may cover more than one pothole:** now said in every popup and in the Merge step of the About page. The 15 m merging is unchanged (D125, D129).
- **Second copy of the unmerged detections:** `data-potholeapp26-per_clip_detections-26_runs-20261223.tar.gz` (3.6 MB, text only: `detections.geojson` and `stats.json` of all 1,423 clips and 26 runs, 36,345 unmerged detections) is in the Google Drive folder "DataLab Road Condition Monitor backups" (lighton.phiri@unza.ac.zm) and in `~/Projects/Claude outputs/potholeapp26-27/`. The checksum of the Drive copy was compared with the original. Merging can be redone from it without the footage.
- **Offline copy when only rules, areas or texts change** (no job folders needed): build the frontend with `NEXT_PUBLIC_BASE_PATH=/code-unza25-pothole_detector NEXT_PUBLIC_STATIC=1 NEXT_PUBLIC_PUBLIC_MODE=1`, replace everything in `docs/` except `*.md`, `.nojekyll` and `data/` with `out/`, then `cd backend && python export_static.py --refresh`.
- **Paper track decisions that concern the app** (potholepaper26 sessions 35 and 36, December 23, 2026):
  - **D115:** paper, bibliography and submodule moved to the new commit codes; the submodule folder in the paper repository on the laptop still holds the old history, so never push from it.
  - **D118:** the paper counts the February 14, 2026 drive (Chinsali to Lusaka) as one journey, published here as two runs. The 26 runs are unchanged.
  - **D122:** arXiv submission, as above.
  - **D125:** the 15 m merging joins real potholes that are close together (64 markers for 191 labelled potholes on five stretches). Boxes from one frame should never be merged.
  - **D126:** hiding bonnet boxes and very large boxes would hide 1 of 201 labelled potholes on the paper's test frames. Their bonnet line depends on the camera mount and is not used here.
  - **D128:** a zero-shot Grounding DINO detector scores mAP50 0.046 on the test set (best earlier detector 0.025). Experiments continue; the app's detector stays.
  - **D129:** published runs, merging and detector stay as they are for now; the journal version will cite both tags.

## 37. Photo checks by the project lead, and markers on vehicles (session 28)
December 24, 2026.
- **Tag `road-condition-monitor-journal-v1`** (commit 29751885): the app as the journal version reports it (26 runs, 16,078 detections shown, 12,021 in the latest survey, 1,596 hidden). Everything below came later.
- **Check 1, hidden boxes** (`evaluation/photo_checks/hidden_boxes-20261224.csv`). Lighton judged 114 photos in mixed order, without the rule, the certainty or the earlier decision; he knew that 14 were selected and 100 random, not which.

  | Photos | Road damage | Not road damage | Unclear |
  |---|---|---|---|
  | 100 at random from the other 1,582 | 0 | 100 | 0 |
  | 7 noted as clear damage in §36 | 3 | 4 | 0 |
  | 7 noted as unclear in §36 | 0 | 6 | 1 |

  For the random 100, the 95% exact interval for road damage is 0 to 3.6%. These answers replace the counts of 7 and 7 in §36. Pick: `random.Random(20261224).sample` from the ids in sorted order.
- **Check 2, shown markers** (`evaluation/photo_checks/shown_markers-20261224.csv`). 416 photos in mixed order: 300 at random from the 16,078 shown (`random.Random(20261225).sample`, sorted ids) and the 118 that a vehicle detector had flagged (2 in both). The 300 estimate how many markers on the map are real:

  | Of the random 300 | Photos | Road damage | No damage | Unclear | On a vehicle |
  |---|---|---|---|---|---|
  | All | 300 | 118 (39%; 95% interval 34 to 45%) | 89 | 83 | 10 |
  | 50% certainty and above | 152 | 72 (47%; 39 to 56%) | 38 | 37 | 5 |
  | Under 50% | 148 | 46 (31%; 24 to 39%) | 51 | 46 | 5 |
  | Filmed in daylight | 255 | 114 (45%; 38 to 51%) | 67 | 66 | 8 |
  | Filmed in the dark (`is_dark`) | 45 | 4 (9%; 2 to 21%) | 22 | 17 | 2 |

  2,095 of the 16,078 markers were filmed in the dark (1,012 at 50% and above).
  Limits: one reviewer, small photos (at most 360 pixels wide), one look at each; "road damage" includes broken edges and surfaces, not only potholes. The button for "no damage" was called "something else" for the first three photos. **The 39% and the other shares in this table were provisional; the corrected ones are in §38.** Lighton counted repaired patches as road damage in this check. Patches in good condition are being separated from the 122 damage answers, so the share can only stay the same or fall. Reflections of the dashboard of the filming car were answered "on a vehicle" or "unclear".
- **Vehicle detector:** YOLOX-l (Megvii, release 0.1.1rc0) on the published photos, with the drawn box removed (`without_drawing`). Flagged when a vehicle of score 0.3 or more covers at least 70% of the box and is at least 2.2 times its size: 118 of 16,078. Lighton found 82 of them on a vehicle, so about 3 in 10 flags are wrong and **no automatic rule was added**. It also misses most: 8 of his 10 vehicle answers in the random 300 were not flagged.
- **87 markers hidden as "on a vehicle"** (`backend/services/on_vehicle.json`, read by `hidden_rules`): every photo that he answered "on a vehicle" except q169, q202 and q216, which seem to show road and were left on the map. It is a list, not a rule: add an id only after looking at its photo. The downloads give the reason "on a vehicle (photo checked)".

  | | Before (journal tag) | Now | Before, 50% and above | Now, 50% and above |
  |---|---|---|---|---|
  | All surveys | 16,078 | 15,991 | 7,999 | 7,952 |
  | Latest survey | 12,021 | 11,981 | 6,075 | 6,052 |
  | Hidden | 1,596 | 1,683 | 683 | 730 |

  Compare periods: the same stretches are flagged as before.
- **Nightly backup:** the first automatic run worked (December 24, 03:07 server time).
- **GitHub Support:** request #5200132 sent on December 24, 2026, to remove the cached commits from before the history rewrite.

## 38. Final photo checks, false marker filter and licence (session 29)
December 24, 2026.
- **Licence:** the code is under AGPL-3.0-only (`LICENSE`); licences of what it uses are in `THIRD-PARTY-LICENCES.md`. AGPL was chosen because Ultralytics is under it. react-leaflet is under the Hippocratic License 2.1, which adds conditions that the AGPL does not have; it is part of the built pages in `docs/`, and an additional permission in `THIRD-PARTY-LICENCES.md` (AGPL section 7) allows the combination. Cite the software with `CITATION.cff` (author: Lighton Phiri).
- **Check 2 corrected** (`evaluation/photo_checks/shown_markers-20261224.csv`, columns `second_look_patches` and `final_answer`). Of the 122 photos answered "road damage", the second look gave 61 road damage, 31 repaired patch, 27 unclear and 3 no damage. **These figures replace the provisional ones in §37:**

  | Of the random 300 | Photos | Road damage | Repaired patch |
  |---|---|---|---|
  | All | 300 | 59 (20%; 95% interval 15 to 25%) | 31 |
  | 50% certainty and above | 152 | 36 (24%; 17 to 31%) | 24 |
  | Under 50% | 148 | 23 (16%; 10 to 22%) | 7 |
  | Daylight | 255 | 57 (22%; 17 to 28%) | 30 |
  | Dark | 45 | 2 (4%; 1 to 15%) | 1 |

- **Check 3** (`shown_markers_check_3-20261224.csv`): 450 new random markers and 50 repeats (`random.Random(20261226)`). The 186 photos answered "road damage" had a second look in check 4: 124 road damage, 47 repaired patch, 14 unclear, 1 no damage (column `final_answer`).
- **Check 4** (`shown_markers_check_4-20261224.csv`, `random.Random(20261227)`): t001 to t186 are that second look; t187 to t336 are 150 new random markers, used only to test the finished filter.
- **How many markers are real, before the filter** (final; all three random samples agree):

  | Random markers | Photos | Road damage | Repaired patch | No damage or on a vehicle | Unclear |
  |---|---|---|---|---|---|
  | Check 2 | 300 | 59 (20%) | 31 | 102 | 108 |
  | Check 3 | 450 | 113 (25%) | 56 | 170 | 111 |
  | Check 4 | 150 | 34 (23%) | 33 | 60 | 23 |
  | **All** | **900** | **206 (23%; 95% interval 20 to 26%)** | **120 (13%)** | **332 (37%)** | **242 (27%)** |

  Road damage by certainty: 122 of 445 (27%; 23 to 32%) at 50% and above, 84 of 455 (18%; 15 to 22%) below. By light: 201 of 779 (26%; 23 to 29%) in daylight, 5 of 121 (4%; 1 to 9%) in the dark. The first 300 were drawn when 87 markers on vehicles were still shown. The answers of check 4 had the patch button from the start and one look; those of checks 2 and 3 had a second look at the damage answers only.
- **Steadiness:** with the final answers, 35 of the 50 repeats agree (70%; kappa 0.60); for damage or not, 46 of 50 (92%; kappa 0.75). Before the second look of check 3: 33 (66%; 0.55) and 43 (86%; 0.64).
- **False marker filter, live since December 24, 2026** (`evaluation/false_marker_filter/`: code, training record, results, the filter itself in `filter_model.npz`). On photos it had not learned from, it hides 281 of 332 clearly false markers (85%), 3 of 206 with road damage (1%), 10 of 120 patches (8%) and 76 of 242 unclear ones. Of the 530 markers left, 203 (38%; 34 to 43%) show road damage, 110 a patch, 51 no damage and 166 are unclear.
- **What the app hides** (`backend/services/false_markers.json`, written by `write_hidden_lists.py`): the filter's list, and every marker that Lighton answered "no damage". His answer counts more than the filter: the 8 markers that he answered road damage or patch and the filter would hide stay on the map. The 18 new "on a vehicle" answers went into `on_vehicle.json` (now 105).

  | | Session 28 | Now | Session 28, 50% and above | Now, 50% and above |
  |---|---|---|---|---|
  | All surveys | 15,991 | 9,514 | 7,952 | 5,124 |
  | Latest survey | 11,981 | 8,099 | 6,052 | 4,362 |
  | Hidden | 1,683 | 8,160 | 730 | 3,558 |

  Reasons (a marker can have two): photo filter 6,134, photo checked 325, on a vehicle 105, the three rules as in §36.
- **Compare periods:** no stretch is flagged any more (8 before), and only 10 stretches have enough detections to be judged (79 before). The earlier flags rested on false markers.
- **A new run** has to go through the filter before it is published: see §39.
- **Markers filmed in the dark** have no rule of their own; the filter handles them.
- **Labelling service:** photo check mode (`labelling/www/photo.html`, item kind `photo`); prepare photos with `labelling/prepare_photo_check.py`. Reviewers with only photo items go straight to it. Live at https://datalab.unza.zm/apps/pothole-labelling/.

## 39. The filter as part of publishing a run (session 30)
December 24, 2026.
- **Order for a new run**, from the repository root on the laptop, after `run_summary.py`:
  1. `cd backend && python blur_plates.py find data/jobs/<job>` and check the sheet (§35).
  2. `python evaluation/false_marker_filter/false_marker_filter.py run backend/data/jobs/<job>`. It reads the photos as they will be published, scores them with the filter as it is (no training), writes `evaluation/false_marker_filter/runs/<job>.csv` and adds the markers to hide to `backend/services/false_markers.json`. Needs `pip install timm pandas` once, and downloads the image model (about 350 MB) from Hugging Face the first time.
  3. Commit and push `evaluation/false_marker_filter/runs/` and `backend/services/`.
  4. `bash deploy/publish_run.sh <job> "<title>"`. It now stops, before anything is copied, if a marker of the run has not been through the filter, or if the lists on the server (after a `git pull` there) differ from those on the laptop.
  5. Rebuild the offline copy as before.
- **To try it without changing anything:** add `--try <folder>` to step 2; the scores go to that folder and the lists are left alone.
- **Test on a published run** (`lusaka_chilanga-20260804`, no change to the map): 442 markers, 60 hidden by the other rules, 382 scored in 51 s on 2 cores. All 382 scores and all 270 "hide" decisions are the same as in `scores-20261224.csv`. The two stops in `publish_run.sh` were tested too.
- **`write_hidden_lists.py`** rebuilds the lists from the stored scores (`scores-20261224.csv` and `runs/*.csv`) and Lighton's answers; without new runs, it gives exactly the lists in use.
- **Limit:** the filter was trained on photos of these 26 trips. On a new road or camera, check some of the photos that it hides, as in §38.

**Compare periods, kept as an early version** (Lighton's decision, December 24, 2026)
- **Measured after the filter** (all three pairs of years; the calculation is unchanged):

  | Stretch length | Can be judged | Flagged between trips at most 45 days apart |
  |---|---|---|
  | 500 m (in use) | 10 of 2,737 | 10 of 72 (14%) |
  | 1 km | 12 of 2,396 | 9 of 79 |
  | 2 km | 16 of 2,216 | 2 of 68 |
  | 5 km | 19 of 2,111 | 4 of 75 |

  Before the filter, 11 of 263 (4%) were flagged between trips weeks apart (§36), so the "1 in 25" on the page was out of date. Longer stretches do not make many more places judgeable.
- **Changed, wording only:** a note that is always visible above the comparison on the map and on the Statistics page (`CompareNote` in `ComparePanel.tsx`), "about 1 in 7 (10 of 72)" in place of "1 in 25", and a sentence on the About page. The totals can mislead: 2024 against 2026 gives 283 and 105 detections on the same roads, but the 2024 footage was read at twice as many frames a second (215 and 105 at the same rate).
- **Plan after the paper is published:** (1) a better detector, since the present one found 8 of 201 labelled potholes; (2) repeat trips on the same roads with the same camera settings and frame rate, some only weeks apart, to measure how much two trips differ when the road has not changed; (3) then choose the stretch length and the limits again. Check with `evaluation/check_weeks_apart.py`.

**Numbered release with a DOI**
- **Version 2.0.0**, tag `v2.0.0`, DOI https://doi.org/10.5281/zenodo.25592672 (published December 24, 2026). The DOI 10.5281/zenodo.25592670 stands for all versions and always leads to the latest one; use the first one in a paper. The 2024 student prototype counts as version 1. A DOI names one fixed copy of the software, so that papers can say exactly which version they used.
- **Steps, also for a later version:** (1) on Zenodo, make a draft (for a later version: "New version" on the last record) and reserve its DOI; (2) put the version, date and DOI in `CITATION.cff` and `README.md`, and commit; (3) tag that commit; (4) `git archive --format=zip --prefix=road-condition-monitor-2.0.0/ -o road-condition-monitor-2.0.0.zip v2.0.0 -- . ':!docs'`; (5) add the zip to the draft, check it and publish; (6) add the version to the About page (§40). Treat publishing as final.
- `docs/` is left out of the zip because the map photos and map data take about 235 MB; they stay in the repository.
- The record is made by hand; Zenodo has no access to the GitHub organisation.
- `tests/frame_sample.png` now holds only the GPS text of the frame; the street scene is blacked out.

## 40. Version history on the About page (session 30)
December 24, 2026.
- **What visitors see:** `/about#versions` lists the numbered versions, what changed and when, with the DOI and the code of each version. A line at the top of the page names the current release.
- **To update it:** edit `frontend/lib/versions.ts`, then rebuild and deploy the app and the offline copy. Between releases, add visible changes (new trips, rules, views, changed totals) under "Since version ...". At a release, give that entry its number, date, tag and DOI, start a new "Since version ..." entry when needed, and change the line at the top of `frontend/src/app/about/page.tsx`.
- **Not in 2.0.0:** this section was added after the release, so the Zenodo copy does not have it.
- **Privacy text corrected** (Paper decision D142): the page no longer says that the results of the plate and face check "were reviewed by eye", because no author had checked them. In §35, "reviewed by eye" has the same limit.
- **Photo check by Lighton** (reported by the Paper track, December 24, 2026): none of the 581 blurred photos and none of 300 random others (from the 17,093 not blurred) shows a readable plate or a recognisable face. Nothing had to be blurred, and the About page now says this. Limit: 0 of 300 still allows up to about 1.2% of the photos not looked at (95% exact interval), so the page keeps the sentence that something may have been missed.

## 41. New dataset DOI and the journal experiments (session 31)
December 24, 2026. Nothing changed on the live app: no marker, total or page.
- **Dataset link:** version 2 of the Zambian Dashcam Pothole Evaluation Set is on Kaggle with more number plates and faces blurred; frames, names and labels are the same (Paper decisions D146 to D151). Cite https://doi.org/10.34740/kaggle/ds/14428335, which always opens the current version. The DOI of version 1 now opens a page saying that the dataset was deleted, so do not use it as a link. It was replaced in `THIRD-PARTY-LICENCES.md`, `evaluation/potholepaper26/README.md`, the notes of the GitHub release `potholepaper26-arxiv-v1` and the related works of the Zenodo record. The tagged copies and the 2.0.0 zip are fixed and keep the old one.
- **Experiments for the journal version:** 7 scripts, 4 notebooks and 8 result files were added to `evaluation/potholepaper26/experiments/` (Paper decision D148). The tag `potholepaper26-journal-v1` marks them. The app does not use them.
- **Still to come:** when the arXiv number is announced, add the link to the Zenodo record, `README.md`, `CITATION.cff`, `evaluation/potholepaper26/README.md` and the About page, with a line in the version history.

## 42. The GPS text of the original image, and a check of every position (session 31, December 31, 2026)
Asked by Lighton: the close-up photos leave out the GPS text, so nobody could notice when the OCR had misread it.
- **On the map:** each marker shows the GPS text cut out of its original frame (`gps/<id>.jpg` in the job folder; 9,493 of 9,514 markers on the map). The rest have no GPS text in the frame, or the frame was not kept. `backend/gps_strips.py` makes these pictures for a finished run; new runs get them while they are processed. `publish_run.sh` stops if they are missing.
- **Reading:** `backend/services/overlay_reader.py` reads speed and position; the OCR stays for the clock and as a fallback. `video_processor.py` also rejects a position that the car could not have reached from its neighbours (50 m/s), so a misread fix no longer spoils the estimates beside it.
- **Check of all markers:** `evaluation/gps_check/README.md`. 419 markers move more than 30 m, 79 more than 1 km.
- **Done on January 1, 2027, see §43. To put the corrections in** (he checked the list on January 1, 2027), on the laptop and on the server: `python apply_positions.py ../evaluation/gps_check/positions-20270101.csv`, then `build_surveys.py` and a restart; then the offline copy. Tested on copies with the list of December 31: 17,674 markers, none without an area, and a second run changes nothing.
- **Sharper pictures to come:** the strips on the map come from the small saved frames and are hard to read. `evaluation/gps_check/sharp.py` cuts them out of the original videos instead (laptop and external drive; it only reads the videos). They will replace the ones on the map.
- **Known then, done in §43:** the green route lines still have spikes from misread positions; the offline copy has no GPS text yet.

## 43. Corrected positions live, sharp GPS text and cleaner route lines (session 32, January 1, 2027)
- **Positions:** `positions-20270101.csv` was applied on the laptop, the server and the offline copy. Of 17,674 stored markers, 1,252 moved: 427 by more than 30 m and 84 by more than 1 km. 8 of them had a fault of the dashcam's own GPS and are estimated; the list in use is `positions-20270101b.csv` (see `evaluation/gps_check/README.md`). Totals did not change (9,514 shown, 8,160 hidden). The position from before stays in `detections.geojson` as `ocr_latitude` and `ocr_longitude`. Copies from before: `/opt/potholes/potholes.db.bak-20270101-before_positions` and `geojson.bak-20270101-before_positions.tgz` on the server.
- **Sharp pictures:** `gps/<id>.jpg` now comes from the full-size videos (581 x 132 pixels, JPEG quality 50, about 10 KB). The address ends in `?v=2`, because browsers keep the old picture otherwise; raise the number in `main.py` and `export_static.py` if the pictures are ever replaced again. New runs cut them from the full-size video while it is processed.
- **Route lines:** `drop_detours` in `backend/services/exporter.py` leaves out points that jump away and later jump back by the same distance, which is what a misread digit does. `trim_ends` drops a few points that lie a jump away at either end. Both work when the lines are read, so `track.geojson` is unchanged. Test: `tests/test_route_lines.py`.
- **Offline copy:** for corrected positions on the same runs, `python apply_positions.py <list> --jobs ../docs/data`, then `python export_static.py --refresh`. It now has the GPS text too (docs/ is about 350 MB; the limit of GitHub Pages is 1 GB).

## 44. Original images, the paper's link and the labelling demo (session 32, January 1, 2027)
- **View original image:** each marker on the map links to its whole original image, with number plates, faces and heads blurred (`evaluation/original_images/`). The copies are on the server only, in `data/jobs/<job>/original/<id>.webp` (960 x 540, 384 MB in all); the offline copy links to the live ones. `frames/` stays blocked. The list of what was blurred is private and stays on the laptop.
- **New runs have no original images** until they are blurred and checked in the same way; the link then simply does not show.
- **To remove one image:** delete that file on the server and restart `potholes-api`.
- **Paper:** the README, CITATION.cff, the About page and `evaluation/potholepaper26/README.md` link to https://arxiv.org/abs/2612.43206 (without a version number).
- **Labelling demo:** https://datalab.unza.zm/apps/pothole-labelling/demo.html, a separate page without a password. `labelling/build_demo.py` makes it from `index.html`; run it after every change to that page. Images and labels: `labelling/www/demo/` (7 images of the public dataset). The page never calls the service.
- **Boundary file:** the district of three constituencies was wrong: Kwacha (Kabwe, now Kitwe), Chimwemwe ("Kiwe", now Kitwe) and Ndola Central ("Ndola Central", now Ndola). No marker was affected. The same names should be checked in the Kaggle electoral dataset.
- **Check of the blurred original images:** 0 of 60 had a readable plate or a recognisable face. That still allows up to about 6% of the others (95% exact interval), so the About page keeps the sentence that something may have been missed.
- **Version 2.1.0**, tag `v2.1.0`, DOI https://doi.org/10.5281/zenodo.25869885, made by the steps in §39. The Zenodo record of 2.0.0 also links to the paper now.

