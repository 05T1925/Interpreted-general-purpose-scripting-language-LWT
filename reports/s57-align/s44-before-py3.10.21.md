# Stack-alignment sweep: s44-before-py3.10.21

`python tools/align_sweep.py`; runtime `344c255` (344c255), lwt 0.1.0; Python 3.10.21 (no frame data stack (CPython <= 3.10): not affected); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:56:37Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| arithmetic | 48.946 | 53.669 | 69.673 | 1.423 | 51.562 | none |
| array_scan | 182.647 | 190.971 | 266.409 | 1.459 | 189.448 | none |
| dict_counts | 145.428 | 159.878 | 249.476 | 1.715 | 249.476 | 0 |

Per depth (ms):

| depth | arithmetic | array_scan | dict_counts |
|---:|---:|---:|---:|
| 0 | 51.562 | 189.448 | 249.476 |
| 10 | 69.673 | 195.953 | 155.199 |
| 20 | 56.175 | 182.647 | 151.025 |
| 30 | 53.21 | 193.455 | 149.044 |
| 40 | 48.946 | 187.961 | 145.428 |
| 50 | 51.409 | 188.894 | 160.082 |
| 60 | 55.783 | 187.778 | 154.631 |
| 70 | 54.128 | 191.629 | 164.444 |
| 80 | 51.816 | 266.409 | 169.368 |
| 90 | 54.557 | 204.857 | 162.963 |
| 100 | 51.323 | 190.313 | 149.376 |
| 110 | 51.348 | 187.86 | 171.538 |
| 120 | 61.806 | 193.251 | 164.45 |
| 130 | 62.843 | 221.597 | 196.141 |
| 140 | 60.809 | 202.536 | 159.674 |
| 150 | 52.283 | 186.372 | 150.074 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
