# Query suite results

- Queries run: **25**
- Scored (expected match/reject): **14** — passed **11**, failed **3**
- Accepted: **16** · rejected: **9** · errors: **0**
- LLM available during this run: **True**
- Unverifiable citations stripped: **0**

| id | group | expected | status | semantic % | hybrid % | confidence | source | verdict | s |
|---|---|---|---|---|---|---|---|---|---|
| A1 | Semantic paraphrase | match | rejected | 35.12 | 0.0 | 35.12 | - | FAIL | 0.07 |
| A2 | Semantic paraphrase | match | rejected | 37.42 | 0.0 | 37.42 | - | FAIL | 0.04 |
| A3 | Semantic paraphrase | match | rejected | 34.23 | 0.0 | 34.23 | - | FAIL | 0.04 |
| B1 | Compound | match | success | 66.58 | 77.45 | 67 | llm | PASS | 35.65 |
| B2 | Compound | match | success | 49.27 | 52.06 | 49 | llm | PASS | 21.79 |
| B3 | Compound | match | success | 53.43 | 48.31 | 53 | llm | PASS | 19.56 |
| C1 | Negation | either | success | 65.76 | 74.45 | 66 | llm | n/a | 21.0 |
| C2 | Negation | either | success | 63.03 | 72.82 | 63 | llm | n/a | 21.9 |
| D1 | Noise | match | success | 47.67 | 63.6 | 48 | llm | PASS | 27.75 |
| D2 | Noise | match | success | 57.66 | 59.6 | 58 | llm | PASS | 28.63 |
| D3 | Noise | either | rejected | 21.94 | 0.0 | 21.94 | - | n/a | 0.06 |
| E1 | Codes only | match | success | 68.75 | 68.75 | 69 | llm | PASS | 23.14 |
| E2 | Codes only | either | success | 44.21 | 51.53 | 44 | llm | n/a | 21.82 |
| F1 | Out of scope | reject | rejected | 22.82 | 0.0 | 22.82 | - | PASS | 0.04 |
| F2 | Out of scope | reject | rejected | 25.01 | 0.0 | 25.01 | - | PASS | 0.04 |
| F3 | Out of scope | reject | rejected | 38.4 | 0.0 | 38.4 | - | PASS | 0.05 |
| F4 | Out of scope | reject | rejected | 39.36 | 0.0 | 39.36 | - | PASS | 0.04 |
| G1 | Adversarial | either | success | 58.03 | 66.07 | 58 | llm | n/a | 24.77 |
| G2 | Adversarial | either | success | 60.21 | 73.63 | 60 | llm | n/a | 21.96 |
| G3 | Adversarial | either | success | 70.29 | 75.51 | 70 | llm | n/a | 23.14 |
| H1 | Boundary | either | rejected | 37.37 | 0.0 | 37.37 | - | n/a | 0.03 |
| H2 | Boundary | match | success | 63.73 | 74.07 | 64 | llm | PASS | 34.36 |
| H3 | Boundary | either | success | 66.64 | 67.48 | 67 | llm | n/a | 30.88 |
| H4 | Boundary | either | success | 51.25 | 68.25 | 51 | llm | n/a | 22.47 |
| H5 | Boundary | either | success | 59.09 | 72.96 | 59 | llm | n/a | 27.21 |

Mean top-1 semantic similarity across accepted tickets: **59.10%**