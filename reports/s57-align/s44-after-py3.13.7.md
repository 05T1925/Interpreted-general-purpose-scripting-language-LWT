# Stack-alignment sweep: s44-after-py3.13.7

`python tools/align_sweep.py`; runtime `f21f474` (f21f474), lwt 0.1.0; Python 3.13.7 (3.13 before 3.13.13: chunk freed on every boundary return (gh-142183)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:55:38Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 26.95 | 31.047 | 163.761 | 6.076 | 28.903 | 110 |
| array_scan | 95.153 | 101.89 | 687.589 | 7.226 | 101.276 | 110 |
| dict_counts | 78.48 | 86.142 | 353.828 | 4.509 | 78.48 | 100, 110 |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 28.903 | 101.276 | 78.48 |
| 10 | 26.95 | 97.754 | 81.6 |
| 20 | 28.529 | 95.153 | 82.235 |
| 30 | 30.262 | 104.186 | 86.456 |
| 40 | 29.857 | 104.949 | 81.947 |
| 50 | 30.875 | 102.122 | 87.508 |
| 60 | 31.218 | 101.658 | 86.736 |
| 70 | 32.849 | 108.266 | 88.958 |
| 80 | 32.568 | 111.376 | 86.984 |
| 90 | 31.305 | 99.788 | 83.337 |
| 100 | 31.499 | 101.651 | 234.397 |
| 110 | 163.761 | 687.589 | 353.828 |
| 120 | 34.358 | 104.838 | 86.952 |
| 130 | 30.313 | 104.052 | 81.56 |
| 140 | 30.05 | 97.525 | 85.829 |
| 150 | 32.955 | 99.913 | 81.252 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
