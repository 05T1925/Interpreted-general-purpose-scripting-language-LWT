# Stack-alignment sweep: gold-modes-py3.13.15

`python tools/align_sweep.py`; runtime `worktree`, lwt 0.3.0; Python 3.13.15 (3.13.13+: one chunk cached per thread (gh-142183 fixed)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:58:44Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| inline | 297.227 | 305.912 | 312.818 | 1.052 | 307.964 | none |
| barrier | 309.973 | 317.901 | 324.06 | 1.045 | 314.27 | none |

Per depth (ms):

| depth | inline | barrier |
|---:|---:|---:|
| 0 | 307.964 | 314.27 |
| 10 | 302.672 | 317.452 |
| 20 | 304.316 | 319.703 |
| 30 | 302.16 | 318.543 |
| 40 | 297.227 | 319.836 |
| 50 | 309.197 | 317.064 |
| 60 | 305.709 | 314.88 |
| 70 | 304.193 | 309.973 |
| 80 | 306.677 | 324.06 |
| 90 | 311.128 | 320.191 |
| 100 | 312.818 | 319.1 |
| 110 | 304.941 | 319.036 |
| 120 | 312.659 | 318.351 |
| 130 | 308.782 | 315.58 |
| 140 | 301.256 | 317.427 |
| 150 | 306.115 | 310.71 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
