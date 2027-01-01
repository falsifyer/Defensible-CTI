# Defensible-CTI Rust V6 | Calibrated alert triage

Does probability calibration improve a review queue? This reproducible experiment tests two classifiers against independent SMS labels. It does not estimate exploitability, validate the documentary confidence ceiling, or measure human analysts. No raw messages or model services are needed for the packaged offline run.

## Reproduce

Linux, Rust 1.85.1, Python 3.11+, shell and curl. From this directory in the GitHub checkout, download the pinned UCI archive once. The full V6 distribution already includes features.txt, so skip the first two commands there.

```sh
curl -fsSL https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip -o sms.zip
python3 prepare.py sms.zip
sh test.sh
```

Open Panel-V6.html locally. The dashboard is in Spanish. The check script validates the projection digest, held-out labels, confusion matrices and Brier scores. The reference values are regression checks recorded after the experiment. No external audit or preregistration is implied.

## Design

[Almeida & Hidalgo (2011), UCI SMS Spam Collection](https://doi.org/10.24432/C5CC84), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived features and results. Of 5,574 messages, 5,137 groups remain after case folding, whitespace normalization and digit-run masking. Keep one original example per group, excluding ambiguous labels (none in this revision). Related templates may remain. Hash normalized keys into 10 buckets. Use 0–5 for training (3,107), 6–7 for calibration (1,042), 8–9 for evaluation (988). This is a single grouped split of historical data. No temporal or cross-domain validation.

The binary learns a logistic model and a Gaussian naive Bayes model on log-transformed counts of characters, words, digits, uppercase letters, exclamation marks, question marks, currency signs and URL markers. Training data alone determine centering and scale. Fit a separate sigmoid with slope and intercept on each model's calibration logits. Clip Bayes logits to ±12. Use the training spam rate as a constant baseline.

## Held-out results at probability ≥ 0.50

| Predictor | Brier ↓ | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|
| Training prevalence | 0.10596 | 0 | 0 | 119 | 869 |
| Logistic | 0.02134 | 104 | 10 | 15 | 859 |
| Logistic + sigmoid | 0.02142 | 100 | 9 | 19 | 860 |
| Gaussian NB | 0.03479 | 110 | 29 | 9 | 840 |
| Gaussian NB + sigmoid | 0.02802 | 100 | 18 | 19 | 851 |

The raw logistic model has the smallest observed Brier score. Raw Bayes misses six fewer spam messages at the cost of 19 extra false positives. Brier measures overall squared probability error. Use the reliability diagram to inspect calibration separately. Sparse bins are unstable. Threshold exploration on these results is descriptive only. Freeze any new policy before testing it on fresh labels.
