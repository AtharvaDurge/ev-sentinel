# EV Sentinel — Gate 3 results

**Revision note:** the original mixed-precision 1h result below is preserved as an historical experimental record. The subsequent controlled numerical audit reproduces it, identifies the inconsistent target/anchor subtraction, and reports the corrected four-fold Gate 3-equivalent baseline (2.626839 pp). See `../gate4/PRIMARY_REVISION.md` and `../gate4/protocol_diagnosis.csv`. Gate 3 source has been corrected; do not treat the original 2.267 pp as the corrected benchmark.

**Status: complete for review, not a final-model approval.** UrbanEV, 275 zones, September 2022–February 2023. Four expanding-window monthly tests (Nov–Feb). Numerical results here are from the CSVs in this directory. MAE and RMSE are occupancy percentage points (pp).

## Baselines first — clean target records

| Lead | Month | Latest available | Last week | Day-type median | Similar day | Full residual model | Reduced candidate |
|---|---|---:|---:|---:|---:|---:|---:|
| 1h | Nov | 3.696 | 8.603 | 6.397 | 6.574 | 2.854 | 2.868 |
| 1h | Dec | 2.939 | 7.466 | 6.374 | 6.115 | 2.200 | 2.248 |
| 1h | Jan | 2.538 | 7.976 | 6.453 | 6.610 | 1.965 | 1.972 |
| 1h | Feb | 2.552 | 7.766 | 5.950 | 6.003 | 1.981 | 1.987 |
| 24h | Nov | 7.660 | 8.603 | 6.397 | 6.564 | 6.585 | 6.580 |
| 24h | Dec | 6.493 | 7.466 | 6.374 | 6.133 | 5.692 | 5.668 |
| 24h | Jan | 5.908 | 7.976 | 6.453 | 6.524 | 5.477 | 5.469 |
| 24h | Feb | 5.929 | 7.766 | 5.950 | 6.070 | 5.349 | 5.356 |

On all 198,000 November records, one-hour persistence = 3.609 pp; full model = 2.803 pp. Pooled clean 1h improvement over persistence = 23.3% (2.956 to 2.267). Pooled clean 24h improvement over the strongest pooled baseline (day-type median) = 8.1% (6.312 to 5.802); November is a loss. For 24h the latest measurement is at t-24 rather than t-1. The reduced 1h candidate (time, price, history, quality) scores 2.287 pp; the reduced 24h candidate (no weather/price) scores 5.793 pp. These are exploratory joint-removal tests, not independent confirmations. All 858 forecast rows have a matching set of four baselines and identical denominators within each month, horizon, scope and subset. See forecast_metrics.csv and pooled_forecast_metrics.csv (including RMSE and bias).

## Data quality

9 Dec 2022 at 10:00, 12:00 and 13:00: occupancy 50.76%, 43.02%, 55.22% against active utilization 2.68%, 4.29%, 3.91%. Flag all 275 zones at those three hours. From 1 Feb 00:00 through 3 Feb 23:00, 38 zones went from positive to continuously zero (2,736 rows). Total incident rows: 3,561; 818 not already in the flatline mask. Combined mask: 90,267 of 1,194,600 rows. Gate 2 evidence shows raw daily occupancy falling from 28.71% on Jan 31 to 20.60% on Feb 1, rising to 29.10% on Feb 5; flatline exclusion reduces but does not eliminate the drop. Strong anomaly evidence, not proof of a specific failure mechanism. The archive has upstream filling; no raw telemetry is available to establish truth. Training excludes flagged labels using each historical cutoff's available prefix, and the causal occupancy–active-utilization gap is computed from historical inputs. Suspicious historical inputs may still enter lags.

| Test subset | Rows | Persistence 1h MAE | Clean-trained full 1h MAE | Raw-trained full 1h MAE |
|---|---:|---:|---:|---:|
| All | 792,000 | 2.757 | 2.244 | 2.207 |
| Without incident windows | 788,439 | 2.745 | 2.227 | 2.190 |
| Clean (without incidents/flatlines) | 729,184 | 2.956 | 2.267 | 2.332 |
| Incident only | 3,561 | 5.430 | 5.931 | 5.810 |
| Clean saturated | 1,937 | 35.890 | 39.318 | 37.233 |

Cleaning improves performance on clean data but does not make the model good at anomalies or full capacity. The target is observed occupancy, not unconstrained demand: no overload or waiting-queue claim is supported.

## Factors and generalization

Nov–Jan single-group removal and permutation (positive deltas mean removing/shuffling hurts):

| Group | Removal delta (pp) | Permutation delta (pp) | Decision candidate |
|---|---:|---:|---|
| History | +0.278 | +15.897 | Retain |
| Data quality/context | +0.386 | +1.406 | Retain |
| Time | +0.097 | +0.141 | Retain |
| Price | +0.022 | +0.005 | Weak retain |
| Infrastructure/profile | +0.011 | +0.055 | Retest |
| Previous energy/activity | +0.007 | +0.031 | Retest |
| Regime | +0.005 | +0.000 | Retest |
| Calendar | ~0 | +0.002 | Retest |
| Weather | 0 | 0 | Drop candidate |
| Spatial | -0.004 | ~0 | Drop candidate |

History permutation also moves the residual anchor and is not directly comparable to ordinary predictor permutations. 24h weather and price removal improve mean Nov–Jan MAE by 0.008 and 0.005 pp respectively. Actual target weather/price is an oracle experiment only, not deployment weather predictions. 55 target-held-out zones: clean 1h persistence 3.073, full 2.428, reduced 2.425 pp (148,653 test rows). Prior history for these zones is available; this is warm-start transfer, not a cold start. Group-level recommendations are exploratory, not evidence of individual causal effects.

Training-only 24-hour occupancy-shape clusters have adjacent-fold adjusted Rand index 0.647, 0.760, 0.689. These are moderately stable, not fixed zone types. Calendar-adjusted daily residual segmentation (minimum 7 days) detects breaks at Dec 3/6 (penalty-dependent), and Feb 1 and 8 (both tested penalties). POI cluster and occupancy-profile-cluster results are exported separately. There is no basis for assigning a COVID cause. Jan 20 pre-festival tag is anticipatory, not observed travel. Official source: [2022 State Council calendar](https://www.miit.gov.cn/xwdt/szyw/art/2021/art_7b1476be470e4822981e13042894096a.html) and [2023 State Council calendar](https://app.www.gov.cn/govdata/gov/202212/08/495070/article.html).

## Saturation classifier — clean test labels

| Month | Positives | Precision | Recall | AP | Persistence AP | Raw → calibrated Brier |
|---|---:|---:|---:|---:|---:|---:|
| Nov | 881 | 11.20% | 36.44% | .1016 | .0647 | .0069 → .0044 |
| Dec | 591 | 34.50% | 11.68% | .2255 | .1103 | .0055 → .0030 |
| Jan | 378 | 8.14% | 73.28% | .0832 | .0782 | .0038 → .0027 |
| Feb | 87 | 17.45% | 29.89% | .1016 | .1640 | .0015 → .0007 |

Classifier transfer to held-out zones loses to persistence AP in all months. Calibration reduces Brier scores on the network but rare positives and unstable precision/recall mean alerts are not deployment ready. Inspect saturation_metrics.csv for baseline precision/recall, all-label sensitivity and held-out results.

## Validation status and next decision

Seven unit tests passed (future perturbations, both horizons, calendar, incident prefix, completed-day regime, flatlines, and profile clustering). All models were fit with fixed train-only samples (regression cap 100k; monthly full tests). February was excluded from scorecard selection but reviewed descriptively previously, so cannot be called a blind test. Forecast weather archive not available; oracle is a sensitivity bound. No final model, production dashboard or publication claim at this gate. Recommend testing a robust baseline/model decision system and handling saturation separately in Gate 4 with predeclared selection and new blind observations if available.
