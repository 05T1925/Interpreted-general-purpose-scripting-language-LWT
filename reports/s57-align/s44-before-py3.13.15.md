# Stack-alignment sweep: s44-before-py3.13.15

`python tools/align_sweep.py`; runtime `344c255` (344c255), lwt 0.1.0; Python 3.13.15 (3.13.13+: one chunk cached per thread (gh-142183 fixed)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:55:57Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 31.618 | 33.756 | 41.105 | 1.3 | 31.627 | none |
| array_scan | 110.335 | 114.898 | 133.049 | 1.206 | 112.264 | none |
| dict_counts | 92.642 | 97.98 | 119.336 | 1.288 | 94.999 | none |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 31.627 | 112.264 | 94.999 |
| 10 | 31.841 | 110.335 | 95.026 |
| 20 | 31.618 | 111.465 | 94.854 |
| 30 | 33.727 | 112.897 | 94.631 |
| 40 | 31.76 | 115.631 | 97.89 |
| 50 | 31.761 | 113.419 | 97.391 |
| 60 | 33.841 | 118.138 | 99.691 |
| 70 | 34.414 | 114.164 | 106.857 |
| 80 | 37.66 | 113.767 | 102.503 |
| 90 | 37.057 | 123.764 | 97.327 |
| 100 | 31.853 | 122.088 | 117.494 |
| 110 | 41.105 | 133.049 | 119.336 |
| 120 | 37.04 | 117.559 | 106.876 |
| 130 | 36.384 | 127.933 | 101.915 |
| 140 | 33.785 | 120.109 | 98.07 |
| 150 | 32.106 | 111.74 | 92.642 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
