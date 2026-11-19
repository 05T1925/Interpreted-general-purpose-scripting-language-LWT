# Speed-up s44-after-py3.13.7 over s44-before-py3.13.7

Same interpreter on both sides: True. best_alignment compares each side at its own best depth and is the figure to quote; single_depth0 is what one fixed-depth measurement would have reported.

| case | at best alignment | median over depths | single depth 0 | same stdout |
|---|---:|---:|---:|---|
| arithmetic | 1.286x | 1.24x | 1.199x | True |
| array_scan | 1.32x | 1.31x | 1.286x | True |
| dict_counts | 1.368x | 1.33x | 1.375x | True |
