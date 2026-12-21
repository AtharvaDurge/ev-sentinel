"""Aggregate Gate 3 outputs without tuning on the February evaluation."""
from pathlib import Path
import numpy as np
import pandas as pd
from gate2 import ROOT


def main():
    p=ROOT/"analytics/reports/gate3"
    m=pd.read_csv(p/"forecast_metrics.csv")
    keys=["horizon","scope","model","train_mode","sample"]
    result=[]
    for k,g in m.groupby(keys,sort=False):
        n=g.n.to_numpy()
        result.append(dict(zip(keys,k))|dict(n=int(n.sum()),months=len(g),
            mae_pp=float(np.average(g.mae_pp,weights=n)),
            rmse_pp=float(np.sqrt(np.average(g.rmse_pp**2,weights=n))),
            mean_bias_pp=float(np.average(g.bias_pp,weights=n))))
    pd.DataFrame(result).to_csv(p/"pooled_forecast_metrics.csv",index=False)
    score=pd.read_csv(p/"factor_scorecard.csv")
    longer=m.query("horizon==24 and scope=='network' and sample=='clean' and train_mode=='clean' and month!='2023-02'")
    pv=longer.pivot(index="month",columns="model",values="mae_pp")
    score["day_ahead_ablation_delta_pp"]=np.nan
    for group in ("C_weather","D_price"):
        score.loc[score.group.eq(group),"day_ahead_ablation_delta_pp"]=(pv["minus_"+group]-pv["full_residual"]).mean()
    score.to_csv(p/"factor_scorecard.csv",index=False)
    u=pd.read_csv(p/"univariate.csv")
    u=u.merge(score,on="group",how="left",validate="many_to_one")
    u["observed_direction"]=np.select([u.pearson>.05,u.pearson<-.05],["positive","negative"],default="weak_or_undefined")
    u["decision_scope"]="Group-level candidate only; individual incremental benefit not established"
    u.to_csv(p/"feature_scorecard.csv",index=False)
    subgroup=pd.read_csv(p/"permutation_subgroups.csv")
    subgroup.groupby(["segment","group"]).delta_mae_pp.agg(["mean","min","max","count"]).reset_index().to_csv(
        p/"subgroup_importance_summary.csv",index=False)


if __name__=="__main__":
    main()
