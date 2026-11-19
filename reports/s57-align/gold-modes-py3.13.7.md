# Stack-alignment sweep: gold-modes-py3.13.7

`python tools/align_sweep.py`; runtime `worktree`, lwt 0.3.0; Python 3.13.7 (3.13 before 3.13.13: chunk freed on every boundary return (gh-142183)); depths 0..150 step 10, best of 3 passes; 2026-11-19T10:58:10Z.

| case | best ms | median ms | worst ms | worst/best | depth 0 ms | slow depths (>1.6x best) |
|---|---:|---:|---:|---:|---:|---|
| inline | 358.635 | 449.758 | 813.233 | 2.268 | 562.183 | 130 |
| barrier | 339.939 | 368.998 | 508.435 | 1.496 | 353.272 | none |

Per depth (ms):

| depth | inline | barrier |
|---:|---:|---:|
| 0 | 562.183 | 353.272 |
| 10 | 545.427 | 350.719 |
| 20 | 358.635 | 343.511 |
| 30 | 370.724 | 362.617 |
| 40 | 374.864 | 378.513 |
| 50 | 438.218 | 462.178 |
| 60 | 501.176 | 508.435 |
| 70 | 420.097 | 471.459 |
| 80 | 461.298 | 452.424 |
| 90 | 390.601 | 388.125 |
| 100 | 366.075 | 389.84 |
| 110 | 360.495 | 375.378 |
| 120 | 525.594 | 359.963 |
| 130 | 813.233 | 354.446 |
| 140 | 474.836 | 345.927 |
| 150 | 495.391 | 339.939 |

stdout was identical at every depth for every case. Background: https://github.com/python/cpython/issues/142183.
