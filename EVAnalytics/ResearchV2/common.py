import os
for var in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[var]='2'
import sqlite3, math, json, joblib
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as Regressor, HistGradientBoostingClassifier as Classifier, IsolationForest
from sklearn.metrics import average_precision_score
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
DB=ROOT.parent/'build'/'ev.db'
if not DB.is_file():
    DB=Path('C:/Atharva/Projects/EV/EVAnalytics/build/ev.db')
if not DB.is_file():
    raise FileNotFoundError('Run the base EVAnalytics/run.py first')
def read(sql):
    con=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    try: return pd.read_sql_query(sql,con)
    finally: con.close()
def write(rows,name):
    pd.DataFrame(rows).to_csv(OUT/(name+'.csv'),index=False)
def explain(model,x,background,groups,task):
    # Exact interventional group Shapley values on a fixed empirical background.
    assert sorted(sum(groups.values(),[]))==sorted(x.columns)
    n=len(groups)
    blocks=[]
    for mask in range(2**n):
        a=np.tile(background.to_numpy(dtype=float),(len(x),1))
        for j,cols in enumerate(groups.values()):
            if mask>>j&1:
                a[:,x.columns.get_indexer(cols)]=np.repeat(x[cols].to_numpy(),len(background),axis=0)
        blocks.append(a)
    m=pd.DataFrame(np.vstack(blocks),columns=x.columns)
    predict=model.predict_proba(m)[:,1] if task=='fault' else model.predict(m)
    v=predict.reshape(2**n,len(x),-1).mean(axis=2)
    phi={}
    for j,name in enumerate(groups):
        phi[name]=sum((v[mask|(1<<j)]-v[mask])/(n*math.comb(n-1,mask.bit_count()))
                      for mask in range(2**n) if not (mask>>j&1))
    assert np.allclose(v[0]+sum(phi.values()),v[-1])
    write(pd.DataFrame(phi).assign(row=x.index,baseline=v[0],prediction=v[-1]),task+'_shap')
def hold(ids):
    ids=np.sort(ids.unique())
    return np.random.default_rng(42).choice(ids,len(ids)//5,replace=False)
def inference(delta,month,comparison):
    # Paired circular moving blocks of complete days. Two-sided centered bootstrap test.
    x=np.asarray(delta)
    n=len(x)
    starts=np.random.default_rng(71).integers(n,size=(4000,math.ceil(n/7)))
    indices=((starts[:,:,None]+np.arange(7))%n).reshape(4000,-1)[:,:n]
    draws=x[indices].mean(axis=1)
    lo,hi=np.quantile(draws,[.025,.975])
    return dict(month=month,comparison=comparison,days=n,delta=x.mean(),low=lo,high=hi,
                p=(1+(abs(draws-x.mean())>=abs(x.mean())).sum())/4001)

