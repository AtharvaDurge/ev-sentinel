# EV Sentinel — Gate 4 results

**Status: completed for review; dashboard development not started.**

Four monthly folds (November–February), 275 zones, 1-hour and rolling 24-hour lead. MAE in occupancy percentage points. Final model fits use every eligible clean row; controlled ablation fits retain the Gate 3 100k sample budget. Results are retrospective; no untouched external dataset.

## Pooled accuracy — clean

| horizon | model | n | mae_pp | capacity_weighted_mae_pp | zone_mae_pp | rmse_pp |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | last_available | 729184 | 2.9558 | 2.5326 | 3.0546 | 7.1211 |
| 1 | last_week | 729184 | 7.9591 | 6.5562 | 8.1771 | 12.1410 |
| 1 | daytype_median | 729184 | 6.3173 | 5.1470 | 6.5004 | 9.7769 |
| 1 | similar_scaled | 729184 | 5.0304 | 3.9825 | 5.2059 | 7.8800 |
| 1 | ML | 729184 | 2.5239 | 2.0921 | 2.6081 | 6.1078 |
| 1 | adaptive | 729184 | 2.6946 | 2.2279 | 2.8013 | 6.5994 |
| 24 | last_available | 729184 | 6.5346 | 5.1617 | 6.7505 | 10.4695 |
| 24 | last_week | 729184 | 7.9591 | 6.5562 | 8.1771 | 12.1410 |
| 24 | daytype_median | 729184 | 6.3173 | 5.1470 | 6.5004 | 9.7769 |
| 24 | similar_scaled | 729184 | 6.2757 | 5.0197 | 6.4667 | 9.5476 |
| 24 | ML | 729184 | 5.7765 | 4.5722 | 5.9552 | 8.8141 |
| 24 | adaptive | 729184 | 5.8759 | 4.6444 | 6.0705 | 9.1553 |

## Pooled accuracy — all

| horizon | model | n | mae_pp | capacity_weighted_mae_pp | zone_mae_pp | rmse_pp |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | last_available | 792000 | 2.7572 | 2.4811 | 2.7572 | 6.9514 |
| 1 | last_week | 792000 | 8.4114 | 6.7800 | 8.4114 | 13.2862 |
| 1 | daytype_median | 792000 | 6.7602 | 5.3455 | 6.7602 | 11.0421 |
| 1 | similar_scaled | 792000 | 5.0884 | 4.0454 | 5.0884 | 8.1720 |
| 1 | ML | 792000 | 2.3855 | 2.0641 | 2.3855 | 6.0308 |
| 1 | adaptive | 792000 | 3.1838 | 2.4273 | 3.1838 | 8.1832 |
| 24 | last_available | 792000 | 6.3354 | 5.1354 | 6.3354 | 10.6281 |
| 24 | last_week | 792000 | 8.4114 | 6.7800 | 8.4114 | 13.2862 |
| 24 | daytype_median | 792000 | 6.7602 | 5.3455 | 6.7602 | 11.0421 |
| 24 | similar_scaled | 792000 | 6.4358 | 5.1269 | 6.4358 | 10.1186 |
| 24 | ML | 792000 | 5.9668 | 4.6626 | 5.9668 | 9.3405 |
| 24 | adaptive | 792000 | 6.2346 | 4.8115 | 6.2346 | 10.2814 |

## Monthly clean results

| horizon | month | last_available | last_week | daytype_median | similar_scaled | ML | adaptive |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2022-11 | 3.6955 | 8.6029 | 6.4057 | 5.5839 | 3.1437 | 3.2740 |
| 1 | 2022-12 | 2.9387 | 7.4655 | 6.3682 | 5.1256 | 2.4670 | 2.9078 |
| 1 | 2023-01 | 2.5380 | 7.9760 | 6.4558 | 4.7163 | 2.1577 | 2.2289 |
| 1 | 2023-02 | 2.5522 | 7.7658 | 5.9705 | 4.5900 | 2.2609 | 2.2530 |
| 24 | 2022-11 | 7.6602 | 8.6029 | 6.4057 | 7.0228 | 6.5631 | 6.5441 |
| 24 | 2022-12 | 6.4932 | 7.4655 | 6.3682 | 6.2436 | 5.6220 | 5.9203 |
| 24 | 2023-01 | 5.9082 | 7.9760 | 6.4558 | 5.9013 | 5.4546 | 5.5676 |
| 24 | 2023-02 | 5.9291 | 7.7658 | 5.9705 | 5.8292 | 5.3754 | 5.3495 |

## Quality group vs Gate 3

Mean Nov–Jan removal-minus-full MAE (positive indicates benefit). Gate 3 clean-trained/clean-test joint quality score was +0.386 pp; Gate 4 changes the fold-specific profile fit (all eligible zones rather than the designated 220), float precision of the residual anchor and historical median rules. Treat the changed score as a new controlled estimate, not an isolated causal effect of one code change. Raw means no retrospective training mask or profile exclusion; all means no retrospective evaluation mask. Trailing run length, gap and lagged saturation are prior-only predictors; completed-run masks are never input features.

| horizon | train_mode | sample | group | delta_pp |
| --- | --- | --- | --- | --- |
| 1 | clean | all | I_flatline | 0.0898 |
| 1 | clean | all | I_gap | 0.2011 |
| 1 | clean | all | I_quality | 0.1772 |
| 1 | clean | all | I_saturation | 0.0083 |
| 1 | clean | clean | I_flatline | 0.0362 |
| 1 | clean | clean | I_gap | 0.2083 |
| 1 | clean | clean | I_quality | 0.1847 |
| 1 | clean | clean | I_saturation | 0.0085 |
| 1 | raw | all | I_flatline | -0.0007 |
| 1 | raw | all | I_gap | 0.1843 |
| 1 | raw | all | I_quality | 0.1930 |
| 1 | raw | all | I_saturation | 0.0137 |
| 1 | raw | clean | I_flatline | -0.0056 |
| 1 | raw | clean | I_gap | 0.1940 |
| 1 | raw | clean | I_quality | 0.2052 |
| 1 | raw | clean | I_saturation | 0.0140 |
| 24 | clean | all | I_flatline | 0.0103 |
| 24 | clean | all | I_gap | 0.0206 |
| 24 | clean | all | I_quality | 0.0086 |
| 24 | clean | all | I_saturation | 0.0148 |
| 24 | clean | clean | I_flatline | -0.0008 |
| 24 | clean | clean | I_gap | 0.0247 |
| 24 | clean | clean | I_quality | 0.0173 |
| 24 | clean | clean | I_saturation | 0.0108 |
| 24 | raw | all | I_flatline | -0.0264 |
| 24 | raw | all | I_gap | 0.0071 |
| 24 | raw | all | I_quality | 0.0088 |
| 24 | raw | all | I_saturation | -0.0135 |
| 24 | raw | clean | I_flatline | -0.0228 |
| 24 | raw | clean | I_gap | -0.0071 |
| 24 | raw | clean | I_quality | 0.0120 |
| 24 | raw | clean | I_saturation | -0.0084 |

## Full factor scorecard

| horizon | group | mean_delta_pp | months_helpful | months | n |
| --- | --- | --- | --- | --- | --- |
| 1 | A_time | -0.0613 | 0 | 4 | 729184 |
| 1 | B_calendar | 0.0022 | 1 | 4 | 729184 |
| 1 | C_weather | 0.0000 | 0 | 4 | 729184 |
| 1 | D_price | -0.0039 | 1 | 4 | 729184 |
| 1 | E_infrastructure | -0.0098 | 2 | 4 | 729184 |
| 1 | F_spatial | 0.0000 | 0 | 4 | 729184 |
| 1 | G_history | -0.0817 | 0 | 4 | 729184 |
| 1 | H_regime | 0.0017 | 1 | 4 | 729184 |
| 1 | I_flatline | 0.0338 | 4 | 4 | 729184 |
| 1 | I_gap | 0.1929 | 4 | 4 | 729184 |
| 1 | I_quality | 0.1644 | 4 | 4 | 729184 |
| 1 | I_saturation | 0.0064 | 3 | 4 | 729184 |
| 1 | J_activity | -0.0341 | 1 | 4 | 729184 |
| 24 | A_time | 0.0326 | 4 | 4 | 729184 |
| 24 | B_calendar | 0.0064 | 3 | 4 | 729184 |
| 24 | C_weather | -0.0070 | 2 | 4 | 729184 |
| 24 | D_price | -0.0015 | 2 | 4 | 729184 |
| 24 | E_infrastructure | 0.0267 | 3 | 4 | 729184 |
| 24 | F_spatial | 0.0041 | 3 | 4 | 729184 |
| 24 | G_history | 0.2734 | 4 | 4 | 729184 |
| 24 | H_regime | 0.0182 | 3 | 4 | 729184 |
| 24 | I_flatline | -0.0037 | 1 | 4 | 729184 |
| 24 | I_gap | 0.0217 | 4 | 4 | 729184 |
| 24 | I_quality | 0.0181 | 3 | 4 | 729184 |
| 24 | I_saturation | 0.0064 | 2 | 4 | 729184 |
| 24 | J_activity | 0.0063 | 3 | 4 | 729184 |

Holiday, pre-holiday, Spring Festival, calendar weekdays/weekends, workdays and ordinary weekend results appear in factor_scorecard.csv with row counts and month counts. Small holiday sample sizes and correlated features prevent causal interpretation.

## Weather, price, calendar by day type

| horizon | segment | group | mean_delta_pp | months | n |
| --- | --- | --- | --- | --- | --- |
| 1 | holiday | B_calendar | 0.0026 | 2 | 55016 |
| 1 | holiday | C_weather | 0.0000 | 2 | 55016 |
| 1 | holiday | D_price | -0.0153 | 2 | 55016 |
| 1 | holiday_or_pre | B_calendar | 0.0013 | 2 | 67836 |
| 1 | holiday_or_pre | C_weather | 0.0000 | 2 | 67836 |
| 1 | holiday_or_pre | D_price | -0.0062 | 2 | 67836 |
| 1 | overall | B_calendar | 0.0022 | 4 | 729184 |
| 1 | overall | C_weather | 0.0000 | 4 | 729184 |
| 1 | overall | D_price | -0.0039 | 4 | 729184 |
| 1 | pre_holiday | B_calendar | -0.0023 | 2 | 12820 |
| 1 | pre_holiday | C_weather | 0.0000 | 2 | 12820 |
| 1 | pre_holiday | D_price | 0.0073 | 2 | 12820 |
| 1 | spring_festival | B_calendar | 0.0029 | 1 | 35995 |
| 1 | spring_festival | C_weather | 0.0000 | 1 | 35995 |
| 1 | spring_festival | D_price | 0.0026 | 1 | 35995 |
| 1 | weekday | B_calendar | 0.0025 | 4 | 523148 |
| 1 | weekday | C_weather | 0.0000 | 4 | 523148 |
| 1 | weekday | D_price | -0.0035 | 4 | 523148 |
| 1 | weekend | B_calendar | 0.0015 | 4 | 206036 |
| 1 | weekend | C_weather | 0.0000 | 4 | 206036 |
| 1 | weekend | D_price | -0.0048 | 4 | 206036 |
| 24 | holiday | B_calendar | -0.0326 | 2 | 55016 |
| 24 | holiday | C_weather | -0.0085 | 2 | 55016 |
| 24 | holiday | D_price | 0.0039 | 2 | 55016 |
| 24 | holiday_or_pre | B_calendar | -0.0275 | 2 | 67836 |
| 24 | holiday_or_pre | C_weather | -0.0122 | 2 | 67836 |
| 24 | holiday_or_pre | D_price | 0.0039 | 2 | 67836 |
| 24 | overall | B_calendar | 0.0064 | 4 | 729184 |
| 24 | overall | C_weather | -0.0070 | 4 | 729184 |
| 24 | overall | D_price | -0.0015 | 4 | 729184 |
| 24 | pre_holiday | B_calendar | 0.0074 | 2 | 12820 |
| 24 | pre_holiday | C_weather | -0.0086 | 2 | 12820 |
| 24 | pre_holiday | D_price | 0.0140 | 2 | 12820 |
| 24 | spring_festival | B_calendar | -0.1079 | 1 | 35995 |
| 24 | spring_festival | C_weather | -0.0353 | 1 | 35995 |
| 24 | spring_festival | D_price | -0.0075 | 1 | 35995 |
| 24 | weekday | B_calendar | 0.0024 | 4 | 523148 |
| 24 | weekday | C_weather | -0.0034 | 4 | 523148 |
| 24 | weekday | D_price | -0.0022 | 4 | 523148 |
| 24 | weekend | B_calendar | 0.0171 | 4 | 206036 |
| 24 | weekend | C_weather | -0.0157 | 4 | 206036 |
| 24 | weekend | D_price | 0.0007 | 4 | 206036 |

Any negligible weather contribution should be interpreted as adding little/nothing beyond recent occupancy and the other predictors at this horizon, not as weather being irrelevant to actual demand.

## Switch and calibration

| horizon | month | streak_threshold | gap_threshold | normal | warning | severe | persistence_count | median_count | ml_count | pooled_radius_pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2022-11 | 24 | 0.3000 | ML | daytype_median | daytype_median | 0 | 11209 | 186791 | 10.0000 |
| 1 | 2022-12 | 24 | 0.3000 | ML | daytype_median | daytype_median | 0 | 13539 | 191061 | 7.0990 |
| 1 | 2023-01 | 24 | 0.3000 | ML | persistence | daytype_median | 9413 | 14166 | 181021 | 5.5556 |
| 1 | 2023-02 | 24 | 0.3000 | ML | persistence | daytype_median | 8250 | 24643 | 151907 | 4.2553 |
| 24 | 2022-11 | 12 | 0.1500 | ML | daytype_median | daytype_median | 0 | 33506 | 164494 | 15.1515 |
| 24 | 2022-12 | 24 | 0.3000 | ML | daytype_median | daytype_median | 0 | 13464 | 191136 | 13.0286 |
| 24 | 2023-01 | 24 | 0.3000 | ML | persistence | daytype_median | 9555 | 13100 | 181945 | 10.7533 |
| 24 | 2023-02 | 24 | 0.3000 | ML | persistence | daytype_median | 8174 | 24706 | 151920 | 9.9001 |

## Nominal 90% intervals - measured coverage

| horizon | model | segment | n | coverage | capacity_weighted_coverage | mean_width_pp |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ML | actual_ge80 | 8190 | 0.5132 | 0.4454 | 12.5892 |
| 1 | ML | asof_warning | 39301 | 0.7174 | 0.7595 | 12.3587 |
| 1 | ML | holiday | 55016 | 0.9577 | 0.9755 | 13.6508 |
| 1 | ML | holiday_or_pre | 67836 | 0.9437 | 0.9656 | 13.3526 |
| 1 | ML | low_confidence | 41016 | 0.6898 | 0.7374 | 12.4067 |
| 1 | ML | makeup | 10594 | 0.9266 | 0.9589 | 11.0175 |
| 1 | ML | no_asof_warning | 689883 | 0.9053 | 0.9311 | 12.2788 |
| 1 | ML | not_low_confidence | 688168 | 0.9074 | 0.9322 | 12.2758 |
| 1 | ML | ordinary_weekend | 171865 | 0.8852 | 0.9202 | 10.1683 |
| 1 | ML | overall | 729184 | 0.8952 | 0.9246 | 12.2831 |
| 1 | ML | poi:cluster_0 | 282580 | 0.9408 | 0.9635 | 12.2448 |
| 1 | ML | poi:cluster_1 | 293645 | 0.8826 | 0.9114 | 12.3219 |
| 1 | ML | poi:cluster_2 | 152959 | 0.8350 | 0.8675 | 12.2796 |
| 1 | ML | pre_holiday | 12820 | 0.8836 | 0.9188 | 12.0732 |
| 1 | ML | predicted_ge80 | 5721 | 0.6908 | 0.6425 | 12.1666 |
| 1 | ML | profile:profile_0 | 297633 | 0.9434 | 0.9572 | 12.1362 |
| 1 | ML | profile:profile_1 | 304768 | 0.8878 | 0.9246 | 12.4451 |
| 1 | ML | profile:profile_2 | 126783 | 0.7996 | 0.8562 | 12.2387 |
| 1 | ML | spring_festival | 35995 | 0.9747 | 0.9891 | 13.7263 |
| 1 | ML | weekday | 523148 | 0.8956 | 0.9236 | 12.9487 |
| 1 | ML | weekend | 206036 | 0.8940 | 0.9272 | 10.5932 |
| 1 | ML | workday | 502303 | 0.8917 | 0.9202 | 12.8569 |
| 1 | adaptive | holiday | 55016 | 0.9581 | 0.9747 | 14.0179 |
| 1 | adaptive | holiday_or_pre | 67836 | 0.9431 | 0.9635 | 13.7612 |
| 1 | adaptive | makeup | 10594 | 0.9266 | 0.9588 | 11.0187 |
| 1 | adaptive | ordinary_weekend | 171865 | 0.8952 | 0.9272 | 12.0933 |
| 1 | adaptive | overall | 729184 | 0.9016 | 0.9297 | 13.9871 |
| 1 | adaptive | poi:cluster_0 | 282580 | 0.9464 | 0.9671 | 13.9140 |
| 1 | adaptive | poi:cluster_1 | 293645 | 0.8903 | 0.9185 | 14.0405 |
| 1 | adaptive | poi:cluster_2 | 152959 | 0.8406 | 0.8713 | 14.0196 |
| 1 | adaptive | pre_holiday | 12820 | 0.8787 | 0.9104 | 12.6598 |
| 1 | adaptive | profile:profile_0 | 297633 | 0.9487 | 0.9605 | 13.8648 |
| 1 | adaptive | profile:profile_1 | 304768 | 0.8969 | 0.9301 | 14.2339 |
| 1 | adaptive | profile:profile_2 | 126783 | 0.8027 | 0.8637 | 13.6806 |
| 1 | adaptive | spring_festival | 35995 | 0.9757 | 0.9895 | 14.0239 |
| 1 | adaptive | weekday | 523148 | 0.9014 | 0.9285 | 14.6706 |
| 1 | adaptive | weekend | 206036 | 0.9023 | 0.9327 | 12.2515 |
| 1 | adaptive | workday | 502303 | 0.8977 | 0.9253 | 14.6317 |
| 24 | ML | actual_ge80 | 8190 | 0.4476 | 0.4655 | 25.6804 |
| 24 | ML | asof_warning | 44915 | 0.7620 | 0.8059 | 24.5563 |
| 24 | ML | holiday | 55016 | 0.9061 | 0.9485 | 21.6382 |
| 24 | ML | holiday_or_pre | 67836 | 0.8978 | 0.9420 | 21.8791 |
| 24 | ML | low_confidence | 47832 | 0.7239 | 0.7816 | 24.6596 |
| 24 | ML | makeup | 10594 | 0.8927 | 0.9358 | 21.1114 |
| 24 | ML | no_asof_warning | 684269 | 0.9028 | 0.9454 | 24.2949 |
| 24 | ML | not_low_confidence | 681352 | 0.9061 | 0.9468 | 24.2865 |
| 24 | ML | ordinary_weekend | 171865 | 0.8763 | 0.9324 | 22.4782 |
| 24 | ML | overall | 729184 | 0.8942 | 0.9397 | 24.3110 |
| 24 | ML | poi:cluster_0 | 282580 | 0.9296 | 0.9617 | 24.1948 |
| 24 | ML | poi:cluster_1 | 293645 | 0.8803 | 0.9320 | 24.4649 |
| 24 | ML | poi:cluster_2 | 152959 | 0.8554 | 0.9077 | 24.2302 |
| 24 | ML | pre_holiday | 12820 | 0.8619 | 0.9111 | 22.9127 |
| 24 | ML | predicted_ge80 | 3447 | 0.7734 | 0.7931 | 25.0800 |
| 24 | ML | profile:profile_0 | 295473 | 0.9425 | 0.9604 | 23.6680 |
| 24 | ML | profile:profile_1 | 304097 | 0.8914 | 0.9433 | 24.8415 |
| 24 | ML | profile:profile_2 | 129614 | 0.7906 | 0.8853 | 24.5320 |
| 24 | ML | spring_festival | 35995 | 0.9161 | 0.9520 | 21.1920 |
| 24 | ML | weekday | 523148 | 0.9009 | 0.9430 | 25.0711 |
| 24 | ML | weekend | 206036 | 0.8771 | 0.9314 | 22.3809 |
| 24 | ML | workday | 502303 | 0.8990 | 0.9412 | 25.2308 |
| 24 | adaptive | holiday | 55016 | 0.9036 | 0.9457 | 21.7091 |
| 24 | adaptive | holiday_or_pre | 67836 | 0.8947 | 0.9381 | 21.9621 |
| 24 | adaptive | makeup | 10594 | 0.8855 | 0.9327 | 21.1485 |
| 24 | adaptive | ordinary_weekend | 171865 | 0.8843 | 0.9366 | 23.2836 |
| 24 | adaptive | overall | 729184 | 0.8946 | 0.9397 | 24.5691 |
| 24 | adaptive | poi:cluster_0 | 282580 | 0.9315 | 0.9631 | 24.4612 |
| 24 | adaptive | poi:cluster_1 | 293645 | 0.8809 | 0.9326 | 24.7227 |
| 24 | adaptive | poi:cluster_2 | 152959 | 0.8527 | 0.9034 | 24.4739 |
| 24 | adaptive | pre_holiday | 12820 | 0.8562 | 0.9022 | 23.0475 |
| 24 | adaptive | profile:profile_0 | 295473 | 0.9430 | 0.9609 | 23.9133 |
| 24 | adaptive | profile:profile_1 | 304097 | 0.8919 | 0.9428 | 25.1279 |
| 24 | adaptive | profile:profile_2 | 129614 | 0.7906 | 0.8857 | 24.7533 |
| 24 | adaptive | spring_festival | 35995 | 0.9151 | 0.9514 | 21.2423 |
| 24 | adaptive | weekday | 523148 | 0.8992 | 0.9419 | 25.1605 |
| 24 | adaptive | weekend | 206036 | 0.8829 | 0.9340 | 23.0676 |
| 24 | adaptive | workday | 502303 | 0.8971 | 0.9400 | 25.3222 |

Empirical prior residual quantiles; refitting and serial dependence mean coverage is not formally guaranteed.

## Training rows and selected parameters

| horizon | month | train_rows | ablation_clean_rows | calibration_rows | test_rows | config |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2022-11 | 332183 | 100000 | 35570 | 198000 | (35, 31, 0.12) |
| 1 | 2022-12 | 524946 | 100000 | 45226 | 204600 | (35, 31, 0.12) |
| 1 | 2023-01 | 723122 | 100000 | 44388 | 204600 | (35, 31, 0.12) |
| 1 | 2023-02 | 908961 | 100000 | 36360 | 184800 | (45, 23, 0.1) |
| 24 | 2022-11 | 327296 | 100000 | 36991 | 198000 | (35, 31, 0.12) |
| 24 | 2022-12 | 518769 | 100000 | 45314 | 204600 | (35, 31, 0.12) |
| 24 | 2023-01 | 716932 | 100000 | 44049 | 204600 | (45, 23, 0.1) |
| 24 | 2023-02 | 903900 | 100000 | 36079 | 184800 | (65, 15, 0.08) |

## Approximate permutation SHAP (top eight)

| horizon | feature | mean_abs_shap_pp |
| --- | --- | --- |
| 1 | persistence_anchor | 14.9688 |
| 1 | occupancy_utilization_gap | 1.3416 |
| 1 | gap_mean_6 | 1.2698 |
| 1 | flat_streak | 0.3962 |
| 1 | hour_cos | 0.3607 |
| 1 | lag24 | 0.2007 |
| 1 | hour_sin | 0.1816 |
| 1 | lag1 | 0.1513 |
| 24 | persistence_anchor | 14.0283 |
| 24 | lag24 | 4.5491 |
| 24 | lag168 | 1.8542 |
| 24 | profile_mean | 1.6393 |
| 24 | utilization | 0.4344 |
| 24 | lag25 | 0.3153 |
| 24 | occupancy_utilization_gap | 0.2929 |
| 24 | hour_cos | 0.2824 |

Sampled paths include anchor as separate player. Attribution is predictive, not causal.

## Saturation classification: failed shipping criterion

| month | average_precision | persistence_ap | beats_baseline |
| --- | --- | --- | --- |
| 2022-11 | 0.1016 | 0.0647 | True |
| 2022-12 | 0.2255 | 0.1103 | True |
| 2023-01 | 0.0832 | 0.0782 | True |
| 2023-02 | 0.1016 | 0.1640 | False |

Failed in February. No saturation classifier or classifier scores are exported to the app.

## Offline app data

240 daily compressed shards; 1,584,000 predictions; 19.83 MiB total app data. Includes methods, intervals, flags, reference-day lists, coordinates, capacity, zone-type metrics, and factor scorecard. See README for decoding contract.

## Decision

The full-row ML model has lower pooled MAE than the adaptive selector at both horizons. On all rows at 1h, the switch also loses to persistence. The selector should remain an experimental option; do not claim it is superior. Primary predictions and intervals are standalone ML, adaptive fields are secondary. See PRIMARY_REVISION.md for the precision diagnosis and revised data contract. Do not claim 90% coverage for every subgroup. The saturation classifier is rejected. Gate 4 is complete for mentor review; final deployment and dashboard are not authorized by this analysis.
