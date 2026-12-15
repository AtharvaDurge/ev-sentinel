# Choosing one-hour EV occupancy forecasts and allocating charger fault reviews under limited capacity
Atharva Durge | Veermata Jijabai Technological Institute | Exploratory manuscript

## Abstract
We compare conditional forecast selection with fixed predictors on processed UrbanEV data and evaluate a separate alert allocation policy on Jiaxing transactions. In three monthly windows, the selector lowered average error relative to persistence in both spatial groups, while performance on congested hours was mixed. Reserving reviews recovered some faults following clean histories at a cost in overall detections. The evidence supports further testing on independent networks.

## Background and related work
The demand a driver experiences depends on occupied points, while maintenance investigations concern the outcome of individual transactions. Zhang et al. [1] supply session outcomes with detailed termination codes. Li et al. [2] provide hourly regional benchmarks derived from Shenzhen charging observations. Their records support different questions. Combining city identifiers would have no physical interpretation.

Ensemble methods have been applied to next-day charging availability [5]. UrbanEV also benchmarks sequence and spatial models [2]. Here we compare one-hour occupancy estimates with persistence and test a conditional choice among three fixed actions. Ghoreishi et al. [4] combine anomaly detection and energy forecasting at one site. We examine how filtering changes errors across many zones and whether the flagged histories disproportionately precede busy periods.

Thango and Duan [3] already investigate selective alerting and clean histories. We add an explicit comparison of several reserved review shares using a separately fitted classifier. The scope is prioritization of recorded outcomes. Equipment inspection or prevention effects require additional evidence.

We use the Shapley allocation principle of [6] for grouped explanations. Time series interval work [7,8] motivates checking observed coverage as conditions change. Our empirical calibration is simpler than their sequential algorithms. This is a targeted review. Originality and systematic coverage of prior work remain open.

## Data and evaluation
The analysis reads the verified EVAnalytics SQLite tables from Jiaxing and Shenzhen. The public datasets contain 441,077 transactions at 92 posts and 4,344 hourly records for each of 275 zones. UrbanEV occupancy is scaled using installed port counts. Upstream correction or interpolation may use future information. We evaluate the supplied processed series. No cross-city transfer is inferred.

### Conditional forecasting
For each test month from December 2022 through February 2023, reserve a reproducible random fifth of zones (55) from fitting. Fit the base histogram gradient booster before a 35-day pre-test window. On the following 21 days, fit three conditional absolute-loss regressions using the base model's out-of-sample forecasts. Choose the forecast with lowest predicted loss among the previous occupancy, the booster and their equal blend. The decision uses hour, day, recent occupancy, recent change, 24-hour volatility and model disagreement. Weekly repeats the target hour 168 hours earlier. The booster uses calendar, capacity, observed lags, change, volatility, and lagged prices and temperature.

Use the final 14 pre-test days from training zones to calibrate the absolute residual quantile at rank ceil(0.9 times (n+1)). Clip endpoints to 0–100. Report width and observed coverage by month, spatial group and traffic level. Temporal dependence and distribution shifts preclude a guarantee of 90% conditional coverage. Busy periods meet or exceed the zone's training 90th percentile, with a pooled training cutoff for unseen zones. Hence direct comparisons of busy subsets between groups require care. Extreme errors exceed 10 or 20 points. Underprediction costs three times overprediction in a sensitivity scenario.

Fit Isolation Forest on a fixed 40,000-example training sample with nominal 1% contamination, then exclude flagged training rows and refit the same booster. The outcome is kept out of the detector. All models score identical future hours. Source data effects and real demand spikes require external validation.

### Fault ranking
Expanding training windows end before each test quarter in Q2–Q4 2021. Only earlier completed outcomes are available, with ties excluded at plug-in. The eight recorded positive termination codes follow the base project's audit.json. Calendar, driver and post counts, prior rates (up to 20 sessions) and elapsed times enter the model. Eighteen randomly assigned posts are held out of fitting. Their histories are observable during evaluation. We exclude their outcomes from shared driver features. This tests transfer to observed locations with history, not cold starts or geographically separated districts.

The general classifier scores all eligible sessions. The specialist learns only from sessions preceded by at least 20 completed sessions on the post with no charger-side positive in the latest 20. For each quarter and spatial group, rank the top 1%, 5% or 10%, rounded down. Reserve 10%, 20% or 30% of these slots for the specialist's clean-history group. Remaining slots use general scores outside that group. Ties use chronological session order. This is retrospective batch selection. Online thresholds would require separate validation. Costs use hypothetical false-alert and miss penalties. At fixed budget a constant miss penalty preserves the ordering by hits. A separate priority penalty changes the trade-off.

### Explanations and uncertainty
Enumerate all coalitions of feature groups and average predictions over 24 deterministic sampled background training rows, replacing each included group by its observed values. Compute exact Shapley sums for these finite backgrounds on 128 last-fold observations per task and verify additive reconstruction. Interventional replacement can break feature correlations. Contributions explain the base booster, not the entire decision policy or a causal mechanism.

Use 4,000 paired circular moving-block bootstrap samples of seven consecutive days, preserving cross-sectional dependence within each day. Report percentile intervals and centered two-sided bootstrap p values with a plus-one correction. Apply Benjamini–Hochberg across 24 exploratory comparisons. Daily fault counts condition on the realized quarterly rankings. Inference excludes model refitting and repeated spatial splits. Short windows and overlapping training sets limit confidence.

<!--RESULTS-->

## Discussion
Persistence is a demanding benchmark. Optimizing for absolute error can prioritize stable hours, whereas large misses and busy periods expose other risks. Filtered training disproportionately removed histories associated with busy outcomes in these folds. This association cannot isolate the cause of the performance change. Interval coverage on unfamiliar zones needs recalibration before operational use. A fixed reserve can diversify investigations, but the cost of missed recurring outcomes must be weighed against the extra clean-history detections.

## Limitations and next study
These data were inspected during earlier development, so treat the results as exploratory. Replicate on a prospectively locked period and another network. Repeat spatial assignments and block lengths, test congestion-weighted selection, and obtain operator review costs and verified maintenance logs. No operational savings, novelty priority or prospective reliability is established.

## References
1. Zhang et al. (2025). Jiaxing transaction data. https://doi.org/10.1038/s41597-025-04982-1
2. Li et al. (2025). UrbanEV. https://doi.org/10.1038/s41597-025-04874-4
3. Thango and Duan (2026). Plug-in-time classification. https://doi.org/10.3390/wevj17090482
4. Ghoreishi et al. (2026). Anomaly detection and load forecasting. https://doi.org/10.1016/j.egyr.2026.109186
5. Predicting Electric Vehicle Charging Station Availability Using Ensemble Machine Learning (2021). https://doi.org/10.3390/en14237834
6. Lundberg and Lee. A Unified Approach to Interpreting Model Predictions. https://arxiv.org/abs/1705.07874
7. Xu and Xie. Conformal prediction for time series. https://arxiv.org/abs/2010.09107
8. Xu and Xie. Sequential Predictive Conformal Inference for Time Series. https://arxiv.org/abs/2212.03463
