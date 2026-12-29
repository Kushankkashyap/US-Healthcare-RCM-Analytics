# Basic Python EDA outputs

These reports were generated from the current synthetic 2 December dataset.

- Tables profiled: 33
- Claims loaded: 128,316
- Denial records loaded: 24,797
- Payment allocation rows: 456,332
- AR latest snapshot date: 2026-03-31

## Important interpretation notes
- Nulls are reported, not automatically removed or filled.
- Payment allocation reference nulls depend on payment_source; inspect business rules before treating them as errors.
- AR is semi-additive: this summary uses only the latest snapshot date, not all snapshot dates combined.
- This is synthetic data; observed payer/denial behaviour is not an industry benchmark.
- The analysis is intentionally basic and uses readable Pandas operations.
