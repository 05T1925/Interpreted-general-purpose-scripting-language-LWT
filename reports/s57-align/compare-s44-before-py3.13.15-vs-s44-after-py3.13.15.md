# Speed-up s44-after-py3.13.15 over s44-before-py3.13.15

Same interpreter on both sides: True. best_alignment compares each side at its own best depth and is the figure to quote; single_depth0 is what one fixed-depth measurement would have reported.

| case | at best alignment | median over depths | single depth 0 | same stdout |
|---|---:|---:|---:|---|
| arithmetic | 1.289x | 1.296x | 1.221x | True |
| array_scan | 1.336x | 1.341x | 1.304x | True |
| dict_counts | 1.383x | 1.35x | 1.359x | True |
