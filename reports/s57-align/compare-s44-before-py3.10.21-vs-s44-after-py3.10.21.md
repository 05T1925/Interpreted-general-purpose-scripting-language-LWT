# Speed-up s44-after-py3.10.21 over s44-before-py3.10.21

Same interpreter on both sides: True. best_alignment compares each side at its own best depth and is the figure to quote; single_depth0 is what one fixed-depth measurement would have reported.

| case | at best alignment | median over depths | single depth 0 | same stdout |
|---|---:|---:|---:|---|
| arithmetic | 1.571x | 1.627x | 1.623x | True |
| array_scan | 1.804x | 1.72x | 1.696x | True |
| dict_counts | 1.705x | 1.679x | 2.75x | True |
