# Stack-alignment sweep: s44-after-py3.10.21

`python tools/align_sweep.py`; runtime `f21f474` (f21f474), lwt 0.1.0; Python 3.10.21 (no frame data stack (CPython <= 3.10): not affected); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:56:55Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 31.155 | 32.995 | 38.632 | 1.24 | 31.775 | none |
| array_scan | 101.246 | 111.009 | 127.712 | 1.261 | 111.719 | none |
| dict_counts | 85.275 | 95.25 | 103.16 | 1.21 | 90.707 | none |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 31.775 | 111.719 | 90.707 |
| 10 | 32.511 | 107.176 | 89.767 |
| 20 | 32.236 | 113.799 | 103.16 |
| 30 | 36.978 | 116.856 | 89.056 |
| 40 | 33.047 | 107.975 | 102.199 |
| 50 | 38.632 | 121.518 | 97.131 |
| 60 | 33.542 | 116.556 | 97.513 |
| 70 | 32.942 | 110.244 | 95.607 |
| 80 | 35.668 | 127.712 | 101.27 |
| 90 | 34.485 | 106.763 | 85.275 |
| 100 | 31.845 | 101.246 | 86.108 |
| 110 | 31.525 | 108.798 | 98.679 |
| 120 | 34.899 | 112.779 | 94.893 |
| 130 | 32.369 | 110.298 | 87.299 |
| 140 | 31.155 | 105.255 | 99.46 |
| 150 | 36.605 | 120.543 | 91.193 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
