# NG-56 — Bengali Alignment Quality Diagnostics

## Purpose

Extend the existing benchmark for comparing normalized aligner output with a manually reviewed Bengali reference timeline. This is an evaluation tool, not an aligner.

## Added metrics

For each matched word or phoneme ID, the benchmark reports:

- Signed start and end boundary error (hypothesis minus reference), making systematic early/late drift visible.
- Absolute start/end and midpoint errors, including the existing MAE, median and p95 summaries.
- Duration absolute error (duration MAE).
- Interval intersection-over-union (IoU), measuring temporal overlap independently of label correctness.
- Up to ten worst matched intervals, ordered by their largest absolute start/end boundary error.

The tier summary retains coverage, missing/unexpected IDs, invalid intervals, label mismatches, tolerance accuracy and configurable pass/fail gates.

## Usage

The existing CLI remains unchanged:

```bash
python voice/alignment_benchmark.py reviewed-reference.json aligner-output.json \
  --tolerance-ms 50 \
  --minimum-coverage 0.95 \
  --minimum-boundary-accuracy 0.95 \
  --output alignment-benchmark.json
```

The JSON report includes the additional metrics under each `words` and `phonemes` tier.

## Data and privacy

CI uses synthetic fixtures only. Real Bengali recordings and reviewed annotations must remain local and satisfy the NG-52 consent, license/provenance, transcript review, independent annotation review and SHA-256 requirements. Do not commit recordings, personal identifiers, consent documents or private review reports.

## Limitations

IoU and timestamp errors quantify temporal agreement; they do not prove that phoneme labels are linguistically correct, that the aligner generalizes to Bengali speech, or that rendered mouth motion is perceptually synchronized. A genuinely licensed and consented gold set, qualified human review and listening/watching the representative output remain necessary. No 5-minute MP4 is generated for this milestone.
