# RoadWatch: AI-Based Pothole Detection and Reporting Web Application

RoadWatch is a web app where citizens upload a road photo, an AI model
detects potholes and cracks, rates how severe they are, and pins them
on a map. Authorities can then track repairs and decide which roads
to fix first.

## Features
- Upload a road photo or take one with the camera
- Pothole and crack detection using YOLOv8
- Severity rating: low, medium or high
- Location from photo GPS, with a manual option
- Interactive map with a heatmap of damaged areas
- Admin page to update repair status
- Statistics page

## Tech stack
Python, YOLOv8 (Ultralytics), Streamlit, Folium, SQLite, OpenCV

## Dataset
RDD2022 road damage dataset

## Progress
| Week | Task | Status |
|---|---|---|
| 1 | Setup, dataset, converter | In progress |
| 2 | Train YOLOv8n, detection and severity code | Pending |
| 3 | Train YOLOv8s, GPS extraction | Pending |
| 4 | Working app: upload, detect, save, map | Pending |
| 5 | Admin page, stats, heatmap | Pending |
| 6 | Video input, email complaint | Pending |
| 7 | Testing and deployment | Pending |
| 8 | Report, PPT, demo video | Pending |

## How to run
Coming soon.