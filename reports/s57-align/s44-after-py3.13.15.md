# Stack-alignment sweep: s44-after-py3.13.15

`python tools/align_sweep.py`; runtime `f21f474` (f21f474), lwt 0.1.0; Python 3.13.15 (3.13.13+: one chunk cached per thread (gh-142183 fixed)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:56:09Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 24.526 | 26.052 | 27.324 | 1.114 | 25.898 | none |
| array_scan | 82.581 | 85.698 | 89.115 | 1.079 | 86.108 | none |
| dict_counts | 66.972 | 72.57 | 76.978 | 1.149 | 69.921 | none |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 25.898 | 86.108 | 69.921 |
| 10 | 25.666 | 84.916 | 69.493 |
| 20 | 24.526 | 83.856 | 66.972 |
| 30 | 24.837 | 83.35 | 72.527 |
| 40 | 26.295 | 85.823 | 71.123 |
| 50 | 26.016 | 89.115 | 76.978 |
| 60 | 26.52 | 88.85 | 75.487 |
| 70 | 26.874 | 86.46 | 74.715 |
| 80 | 26.413 | 88.676 | 75.234 |
| 90 | 26.115 | 84.554 | 68.778 |
| 100 | 24.688 | 84.424 | 75.007 |
| 110 | 27.324 | 87.395 | 73.632 |
| 120 | 24.933 | 86.041 | 71.391 |
| 130 | 26.088 | 82.581 | 71.594 |
| 140 | 25.343 | 85.573 | 73.263 |
| 150 | 26.624 | 85.259 | 72.612 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
