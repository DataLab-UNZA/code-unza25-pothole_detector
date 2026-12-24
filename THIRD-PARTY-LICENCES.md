# Third-party software, models and data

The code in this repository is under the GNU Affero General Public License, version 3 (see `LICENSE`). It uses the following, which keep their own licences.

| Item | Used for | Licence | In this repository? |
|---|---|---|---|
| Ultralytics | Running and exporting the `.pt` detector | AGPL-3.0 | No, installed with pip |
| Samdutse/pothole-yolov8, keremberke/yolov8s-pothole-segmentation | Pothole detectors | None stated on their pages; both were trained with Ultralytics YOLOv8 | No, downloaded by `backend/download_model.py` |
| ONNX Runtime | Running the models | MIT | No |
| OpenCV | Reading and drawing images | Apache-2.0 | No |
| Tesseract and pytesseract | Reading the GPS overlay | Apache-2.0 | No |
| FastAPI | Web services | MIT | No |
| YOLOv9-t number plate detector (open-image-models), YuNet face detector (OpenCV Zoo) | Blurring before publishing | MIT | No, downloaded on first use |
| Next.js, React, react-dropzone, axios, leaflet.markercluster, react-leaflet-cluster | Web pages | MIT | Built pages in `docs/` |
| Leaflet | Maps | BSD-2-Clause | Built pages in `docs/` and `backend/static/` |
| react-leaflet, @react-leaflet/core 4.2.1 (Copyright 2020 Paul Le Cam and contributors) | Maps | Hippocratic License 2.1 (https://firstdonoharm.dev/version/2/1/license) | Built pages in `docs/` |
| Zambia Electoral Geospatial Dataset (https://doi.org/10.34740/kaggle/dsv/18483094) | Area names | CC BY 4.0 | `backend/boundaries/` |
| Zambian Dashcam Pothole Evaluation Set (https://doi.org/10.34740/KAGGLE/DSV/24268544) | Evaluation | CC BY 4.0 | No |

The Hippocratic License adds conditions of use that the AGPL does not have. Anyone who redistributes the built web pages must also follow it.

## Additional permission for react-leaflet

Additional permission under section 7 of the GNU Affero General Public License, version 3: if you modify this program, or any covered work, by linking or combining it with react-leaflet or @react-leaflet/core (or a modified version of those libraries), which are under the Hippocratic License 2.1, the licensor of this program grants you additional permission to convey the resulting work. Corresponding Source for a non-source form of such a combination includes the source code of the parts of react-leaflet used as well as that of the covered work.
