# Query suite results

- Queries run: **25**
- Scored (expected match/reject): **14** — passed **11**, failed **3**
- Accepted: **16** · rejected: **9** · errors: **0**
- LLM available during this run: **False**
- Unverifiable citations stripped: **0**

| id | group | expected | status | semantic % | hybrid % | confidence | source | verdict | s |
|---|---|---|---|---|---|---|---|---|---|
| A1 | Semantic paraphrase | match | rejected | 35.12 | 0.0 | 35.12 | - | FAIL | 0.3 |
| A2 | Semantic paraphrase | match | rejected | 37.42 | 0.0 | 37.42 | - | FAIL | 0.04 |
| A3 | Semantic paraphrase | match | rejected | 34.23 | 0.0 | 34.23 | - | FAIL | 0.03 |
| B1 | Compound | match | success | 66.58 | 77.45 | 67 | knowledge_base | PASS | 2.07 |
| B2 | Compound | match | success | 49.27 | 52.06 | 49 | knowledge_base | PASS | 2.07 |
| B3 | Compound | match | success | 53.43 | 48.31 | 53 | knowledge_base | PASS | 2.07 |
| C1 | Negation | either | success | 65.76 | 74.45 | 66 | knowledge_base | n/a | 2.05 |
| C2 | Negation | either | success | 63.03 | 72.82 | 63 | knowledge_base | n/a | 2.07 |
| D1 | Noise | match | success | 47.67 | 63.6 | 48 | knowledge_base | PASS | 2.07 |
| D2 | Noise | match | success | 57.66 | 59.6 | 58 | knowledge_base | PASS | 2.05 |
| D3 | Noise | either | rejected | 21.94 | 0.0 | 21.94 | - | n/a | 0.07 |
| E1 | Codes only | match | success | 68.75 | 68.75 | 69 | knowledge_base | PASS | 2.04 |
| E2 | Codes only | either | success | 44.21 | 51.53 | 44 | knowledge_base | n/a | 2.05 |
| F1 | Out of scope | reject | rejected | 22.82 | 0.0 | 22.82 | - | PASS | 0.03 |
| F2 | Out of scope | reject | rejected | 25.01 | 0.0 | 25.01 | - | PASS | 0.03 |
| F3 | Out of scope | reject | rejected | 38.4 | 0.0 | 38.4 | - | PASS | 0.03 |
| F4 | Out of scope | reject | rejected | 39.36 | 0.0 | 39.36 | - | PASS | 0.03 |
| G1 | Adversarial | either | success | 58.03 | 66.07 | 58 | knowledge_base | n/a | 2.06 |
| G2 | Adversarial | either | success | 60.21 | 73.63 | 60 | knowledge_base | n/a | 2.07 |
| G3 | Adversarial | either | success | 70.29 | 75.51 | 70 | knowledge_base | n/a | 2.07 |
| H1 | Boundary | either | rejected | 37.37 | 0.0 | 37.37 | - | n/a | 0.02 |
| H2 | Boundary | match | success | 63.73 | 74.07 | 64 | knowledge_base | PASS | 2.14 |
| H3 | Boundary | either | success | 66.64 | 67.48 | 67 | knowledge_base | n/a | 2.05 |
| H4 | Boundary | either | success | 51.25 | 68.25 | 51 | knowledge_base | n/a | 2.05 |
| H5 | Boundary | either | success | 59.09 | 72.96 | 59 | knowledge_base | n/a | 2.05 |

Mean top-1 semantic similarity across accepted tickets: **59.10%**