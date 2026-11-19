# Stack-alignment sweep: s44-before-py3.13.7

`python tools/align_sweep.py`; runtime `344c255` (344c255), lwt 0.1.0; Python 3.13.7 (3.13 before 3.13.13: chunk freed on every boundary return (gh-142183)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:55:20Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 34.658 | 38.496 | 131.769 | 3.802 | 34.658 | 110 |
| array_scan | 125.632 | 133.425 | 582.377 | 4.636 | 130.215 | 110 |
| dict_counts | 107.33 | 114.546 | 317.738 | 2.96 | 107.895 | 100, 110 |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 34.658 | 130.215 | 107.895 |
| 10 | 36.875 | 135.455 | 113.665 |
| 20 | 36.057 | 127.97 | 108.11 |
| 30 | 35.154 | 134.889 | 111.354 |
| 40 | 37.767 | 131.961 | 115.427 |
| 50 | 38.575 | 136.097 | 117.189 |
| 60 | 38.663 | 143.841 | 118.432 |
| 70 | 38.525 | 141.576 | 117.614 |
| 80 | 40.615 | 137.668 | 107.919 |
| 90 | 37.747 | 125.632 | 112.874 |
| 100 | 35.867 | 131.148 | 229.82 |
| 110 | 131.769 | 582.377 | 317.738 |
| 120 | 38.467 | 130.145 | 118.101 |
| 130 | 38.761 | 142.549 | 116.237 |
| 140 | 39.442 | 131.766 | 107.33 |
| 150 | 39.546 | 130.523 | 108.275 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
