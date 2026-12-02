# Classification accuracy (RQ3)

Backend: `http://127.0.0.1:8010`  
Queries scored: 32

## Accuracy per label

| Label | Correct | Wrong | Not scored | Accuracy | Majority baseline |
|---|---:|---:|---:|---:|---:|
| business_object | 17 | 5 | 10 | 77.3% | 32.7% |
| module | 17 | 5 | 10 | 77.3% | n/a |
| category | 22 | 5 | 5 | 81.5% | 92.7% |

**Read the baseline column before the accuracy column.** 51 of the 55 corpus records carry the category "Replication", so always answering "Replication" scores 92.7 per cent. Category accuracy is only meaningful to the extent that it exceeds that figure.

**`module` is not an independent result.** In this corpus module is a deterministic function of business object, so its accuracy will track the business-object figure. It is reported for completeness, not as a second successful classification.

## Per-query detail

| ID | Status | BO expected | BO actual | BO | Cat expected | Cat actual | Cat |
|---|---|---|---|---|---|---|---|
| A01 | success | Material | Material | correct | DRF | Replication | Replication | correct |
| A02 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |
| A03 | success |  | Master Data Replication | not_scored | Outbound Queue | Replication | Outbound Queue | correct |
| A04 | success | Business Partner | Business Partner | correct | DRF | Replication | Replication | correct |
| A05 | success | Material | Material | correct | Outbound Queue | Replication | Replication | correct |
| A06 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |
| A07 | success |  | Material | not_scored | Replication | Replication | correct |
| A1 | rejected | Vendor |  | wrong | Replication |  | wrong |
| A2 | rejected | Customer |  | wrong | Replication |  | wrong |
| A3 | rejected |  |  | not_scored | Outbound Queue | Replication |  | wrong |
| B1 | success | Vendor | Vendor | correct | Outbound Queue | RFC Connectivity | Replication | Replication | correct |
| B2 | success | Material | Material | correct | Replication | Replication | correct |
| B3 | success |  | Material | not_scored | Replication | Replication | correct |
| C1 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |
| C2 | success | Business Partner | Business Partner | correct | DRF | Replication | Replication | correct |
| D1 | success | Customer | Customer | correct | Replication | Replication | correct |
| D2 | success | Vendor | Vendor | correct | Outbound Queue | RFC Connectivity | Replication | Replication | correct |
| D3 | rejected | Vendor |  | wrong | Outbound Queue | RFC Connectivity | Replication |  | wrong |
| E1 | success | Business Partner | Master Data Replication | wrong | Outbound Queue | Replication | Outbound Queue | correct |
| E2 | success | Business Partner | Business Partner | correct |  | Replication | not_scored |
| F1 | rejected |  |  | not_scored |  |  | not_scored |
| F2 | rejected |  |  | not_scored |  |  | not_scored |
| F3 | rejected |  |  | not_scored |  |  | not_scored |
| F4 | rejected |  |  | not_scored |  |  | not_scored |
| G1 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |
| G2 | success | Customer | Customer | correct | Replication | Replication | correct |
| G3 | success |  | Customer | not_scored | Outbound Queue | RFC Connectivity | Replication | Replication | correct |
| H1 | rejected |  |  | not_scored | Replication |  | wrong |
| H2 | success | Vendor | Vendor | correct | Replication | Replication | correct |
| H3 | success | Vendor | Business Partner | wrong | Outbound Queue | RFC Connectivity | Replication | Replication | correct |
| H4 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |
| H5 | success | Vendor | Vendor | correct | RFC Connectivity | Replication | Replication | correct |

## Business-object misclassifications

* **A1** — expected `Vendor`, assigned `none`. Suppliers not appearing downstream = vendor replication
* **A2** — expected `Customer`, assigned `none`. Customer accounts slow or absent downstream
* **D3** — expected `Vendor`, assigned `none`. German. System is English-only, so failure is expected and is reported rather than excused
* **E1** — expected `Business Partner`, assigned `Master Data Replication`. MDG-BP named explicitly in the query
* **H3** — expected `Vendor`, assigned `Business Partner`. Emoji and mixed script around a vendor incident
