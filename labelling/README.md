# Pothole Labelling

A small web tool for drawing pothole boxes on dashcam images. It was made for the Zambian Dashcam Pothole Evaluation Set, which measures how often a pothole model is right. Nothing has to be installed by the people who label: they only need a browser, also on a phone.

- Try it without an account: https://datalab.unza.zm/apps/pothole-labelling/demo.html (seven sample images, nothing is saved)
- Guide for the people who label: https://datalab.unza.zm/apps/pothole-labelling/guide.html
- Dataset made with it: https://doi.org/10.34740/kaggle/ds/14428335
- Paper: https://arxiv.org/abs/2612.43206

## What it does

- Each person signs in and sees only their own images. The boxes that a model suggests are shown dashed, to be kept, corrected or deleted.
- Boxes are `pothole`, `ignore` (too small or too far to judge) or `blur` (a face or number plate that is still readable). Each image also gets a road class, the light, and whether it can be used.
- Some images go to two people. An administrator sees where they disagree and saves the final label.
- Other kinds of task: the same pothole followed over several images, typing the GPS text, and one answer for each photo (`photo.html`).
- All labels can be downloaded as one file (NDJSON, one line for each label).

## Files

- `app.py`: the service (FastAPI and SQLite). `manage.py`: accounts, adding images, progress.
- `www/`: the pages. `build_demo.py` makes `www/demo.html` from `www/index.html`; run it after every change to that page.
- `deploy/`: installation on a server behind Apache, with a daily backup.

## Running it on your own computer

Python 3.9 or later:

```
cd labelling
python3 -m venv venv && . venv/bin/activate
pip install fastapi uvicorn
export LABEL_SECRET=$(openssl rand -hex 32) LABEL_COOKIE_PATH=/
mkdir -p data/images
python manage.py adduser yourname "Your Name" admin     # prints a password once
python manage.py import items.jsonl                     # the format is at the top of manage.py
uvicorn app:app --port 8002
```

The service answers under `/api/`; the pages in `www/` must be served from the same address, as `deploy/apache-pothole-labelling.conf` does. Blur faces and number plates before you add images. To see only the demo: `cd www && python3 -m http.server`.

## Licence and citation

The code is free software under AGPL-3.0-only, like the rest of this repository. The sample images in `www/demo/` are from the dataset above (Lighton Phiri and others, CC BY 4.0), made smaller. Please cite the software and the paper as shown in the [main README](../README.md#citation).
