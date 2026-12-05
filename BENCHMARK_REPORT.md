# Benchmark Report

## Environment
- OS: Linux-6.18.64-x86_64-with-glibc2.41
- Python: 3.13.5
- Logical CPUs reported: 5
- Dataset: 600 deterministic synthetic observations
- Split: 390 train / 101 calibration / 109 test
- Source type: SYNTHETIC
- Selected model: DCF baseline
- Inference benchmark: 250 in-process calls

## Held-out test metrics
- MAE: ₹695.41
- RMSE: ₹1485.12
- R²: 0.999125

## Prediction interval coverage
| Nominal | Empirical | Mean width | Median width |
|---|---:|---:|---:|
| 80% | 75.23% | ₹1806.48 | ₹353.39 |
| 90% | 90.83% | ₹2932.93 | ₹573.74 |
| 95% | 95.41% | ₹4733.20 | ₹925.91 |

## In-process inference latency
- p50: 1.270 ms
- p95: 1.533 ms
- p99: 1.680 ms

## Interpretation and limitations
These results use deterministic synthetic data. The selected candidate is chosen using calibration MAE; the test set is held out for final reporting. The 80% empirical coverage should be compared with its nominal target and investigated if it remains low. R² is influenced by face-value scale variation. This benchmark measures local in-process inference only, not API throughput, concurrent load, or real-market accuracy. Group metrics are included in `reports/benchmark_report.json`.
