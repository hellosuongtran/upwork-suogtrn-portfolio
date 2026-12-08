# Gate score against injected defects

Orders: 2000. Orders with a defect that should be stopped: 251.

| Measure | Value |
|---|---:|
| Defective orders stopped (fix or block) | 210 of 251 (83.7%) |
| Good orders wrongly stopped | 22 of 1749 (1.26%) |
| Exact verdict match, all orders | 1937 of 2000 (96.9%) |
| Exact verdict match, AI-reviewed orders | 143 of 206 (69.4%) |

| Expected \ Got | pass | fix | block | pending |
|---|---:|---:|---:|---:|
| pass | 1727 | 22 | 0 | 0 |
| fix | 41 | 115 | 0 | 0 |
| block | 0 | 0 | 95 | 0 |

| Injected defect | Orders | Correct verdict |
|---|---:|---:|
| none | 1667 | 1667 (100%) |
| vague_address | 46 | 46 (100%) |
| landmark_address | 40 | 40 (100%) |
| pin_near | 37 | 37 (100%) |
| pin_far | 32 | 32 (100%) |
| missing_coords | 29 | 29 (100%) |
| duplicate | 23 | 23 (100%) |
| edge_pin_explained | 22 | 0 (0%) |
| vague_with_keyword | 21 | 0 (0%) |
| cod_high_legit | 20 | 20 (100%) |
| landmark_wrong_district | 20 | 0 (0%) |
| outside_city | 17 | 17 (100%) |
| bad_weight | 14 | 14 (100%) |
| cod_negative | 12 | 12 (100%) |
