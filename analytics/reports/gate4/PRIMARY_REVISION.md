# Gate 4 revision — primary ML data and numerical audit

Completed on the original UrbanEV archive. All eight monthly 1h/24h saved ML models were replayed on their original test rows. Replayed MAE agrees with Gate 4 to within 0.00001 pp in every fold. The primary app prediction and interval now belong to this standalone model; the adaptive experiment is preserved separately. No saturation classifier or dashboard is shipped.

## Numerical regression investigation

Controlled one-hour comparisons use the same 729,184 clean test rows, chronological folds, and random seed. The training masks and model feature lists match. The changed similar-day baseline is not a learned-model input; the persistence anchor has the same numerical meaning. The median reference changes can affect adaptive forecasts but do not explain standalone ML MAE.

| Experiment (only one change from original Gate 3 unless marked bridge) | Pooled clean MAE (pp) |
|---|---:|
| Gate 3 original, reproduced | 2.267308 |
| Only fit profile clusters on all 275 rather than 220 zones | 2.267308 |
| Only use consistent float32 instead of mixed float32/float64 subtraction | 2.626839 |
| Only use all clean training rows | 2.295414 |
| Only use Gate 4 selected hyperparameters | 2.265966 |
| Bridge: all-zone profiles + consistent precision | 2.626839 |
| Bridge: additionally all training rows | 2.594871 |
| Bridge: additionally selected hyperparameters (Gate 4 reproduced) | 2.523909 |
| Gate 4 with consistent float64 residual and anchor instead | 2.523908 |

The original Gate 3 used a float32 occupancy label minus a float64 lagged occupancy. If the exact occupancy fraction remained unchanged, the two representations could nevertheless differ. Across the four original clean training folds (overlapping expanding histories), 968,454 of 1,114,205 equal-occupancy labels had artificial nonzero residuals (maximum approximately 2.96e-8 in occupancy fraction). Their signs affect absolute-loss fitting, not just the displayed decimal precision. This is numerical inconsistency, not future-data leakage. A causal relationship between residual sign and a particular gradient tree path has not been independently established beyond the controlled precision intervention.

Gate 3 source now aligns the anchor to the label dtype before subtraction and makes the latest baseline float32. The `only_float32` arm is a complete corrected replay of the four Gate 3 one-hour fits. The corrected sampled reference is 2.626839 pp; Gate 4's full-row/selected-config model at 2.523909 pp improves on that by 3.92%. The original Gate 3 results are preserved as historical records of the mixed-precision run; they must not be presented as the corrected reference. No test-month-driven precision or hyperparameter selection was used for primary export. The Gate 4 final model was already consistent; reproducing it with float64 corroborates the result. Full fold-by-fold and audit details: `protocol_diagnosis.csv`, `protocol_diagnosis_pooled.csv`, `protocol_audit.csv`.

## New primary intervals and caution flags

Nominal 90% intervals are based on earlier clean held-out ML errors from each fold's chosen configuration, then applied to its refit point model. Day-type-specific quantile with pooled fallback. Not exact conformal guarantees in dependent time series. Measured row-level coverage:

| Subset | 1h | 24h |
|---|---:|---:|
| All rows | 90.11% | 88.76% |
| Clean rows | 89.52% | 89.42% |
| Clean actual occupancy >=80% | 51.32% | 44.76% |
| Clean predicted occupancy >=80% | 69.08% | 77.34% |
| Clean saturated | 21.42% | 2.79% |
| Incident only | 85.59% | 57.40% |
| All flagged low-confidence rows | 85.95% | 77.34% |
| All unflagged rows | 90.74% | 90.61% |
| All forecast-time warning rows | 85.48% | 76.53% |

The threshold of 80% is a conservative operational threshold requested in this revision, not a learned optimum. `low_confidence` is the retrospective union of high observed/predicted/latest occupancy, saturation, incident or flatline flags, and prior quality warnings. `low_confidence_asof` uses only prediction, latest available occupancy, past flat streak >=24h, and absolute past occupancy–utilisation gap >=30pp. The flags are warnings, not calibrated risk estimates; never expose the retrospective flag as if known at forecast issue time. Low-confidence coverage varies with the mix of predictable flatlines and difficult saturated observations. No guarantee on individual forecasts. Full ML and adaptive coverage is exported in `interval_coverage.csv` and `monthly_interval_coverage.csv`.

## App-ready data

Daily JSON gzip shards retain the original hour-major, fixed zone-order structure, basis-point occupancy units and reference-day arrays. `prediction`, `lower`, `upper`, `method` now represent ML; optional `adaptive_prediction`, `adaptive_lower`, `adaptive_upper`, `adaptive_method` are original adaptive data. `flags` bit 32 mirrors `low_confidence`; all original flag bits preserved. The reference-day lists represent median/scaled baseline candidates, actually used only when the adaptive method chooses the median. `typical_day_profiles.json.gz` gives 24 values per day type per zone per fold (and per-cell eligible counts, null when unavailable), exclusively from clean training rows before the fold cutoff. `daily_network.csv` gives 181 observed calendar days with raw/clean capacity-weighted occupancy and utilisation and anomaly/holiday tags. Daily summaries are descriptive, not forecasts. All 240 shards and 1,584,000 predictions are included. See the manifest and README for exact schema.
