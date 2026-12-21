import gzip
import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from gate4 import (scalable_baselines, asof_mask, choices, choose_policy, quantile,
                   calendar_slices, ROOT)


class Gate4Tests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42)
        self.index=pd.date_range('2022-12-01',periods=24*70,freq='h')
        self.y=pd.DataFrame(rng.uniform(.1,.9,(len(self.index),4)),index=self.index)

    def test_scaled_median_future_invariance(self):
        for h in (1,24):
            t=1200; old,refs,_=scalable_baselines(self.y,h)
            changed=self.y.copy();changed.iloc[t-h+1:]=0
            new,refs2,_=scalable_baselines(changed,h)
            for k in old:np.testing.assert_allclose(old[k][t],new[k][t])
            self.assertEqual(refs[t],refs2[t]);self.assertTrue(all(r<=t-h for r in refs[t]))

    def test_asof_training_mask_prefix_invariance(self):
        t=1000; changed=self.y.copy();changed.iloc[t:]=0
        first,_=asof_mask(self.y,self.y,self.index[t]);other,_=asof_mask(changed,changed,self.index[t]);
        np.testing.assert_array_equal(first,other)
        self.assertFalse(first[t:].any())
        raw,_=asof_mask(changed,changed,self.index[t],True)
        self.assertTrue(raw[:t].all())

    def test_switch_causal(self):
        p=(12,.3,2,0,1)
        np.testing.assert_array_equal(choices(np.array([1,1,12,24]),np.array([.1,.4,.5,0]),p),[2,0,1,1])
        self.assertGreaterEqual(quantile([.01,.02,.03],.9),.03)

    def test_calendar_subsets(self):
        c=calendar_slices(pd.date_range('2023-01-20',periods=10,freq='D'))
        self.assertTrue(c['pre_holiday'][0]);self.assertEqual(c['spring_festival'].sum(),7)
        self.assertTrue(c['makeup'][-1]);self.assertTrue(c['workday'][-1]);self.assertTrue(c['weekend'][-1])

    def test_export_if_complete(self):
        p=ROOT/'app/data';manifest=p/'manifest.json'
        if not manifest.exists():self.skipTest('Run Gate 4 for output checks')
        m=json.loads(manifest.read_text())
        if m['status']!='complete':self.skipTest('Gate 4 still running')
        self.assertEqual(sum(x['rows'] for x in m['shards']),1584000)
        self.assertEqual(len(m['shards']),240)
        self.assertEqual(len(json.loads((p/'zones.json').read_text())),275)
        for shard in m['shards']:
            with gzip.open(p/shard['file'],'rt') as file:d=json.load(file)
            n=shard['rows'];self.assertEqual(n,len(d['hours'])*275)
            for field in ('actual','prediction','lower','upper','method','flags'):self.assertEqual(len(d[field]),n)
            self.assertTrue(all(0<=a<=b<=c<=10000 for a,b,c in zip(d['lower'],d['prediction'],d['upper'])))
            self.assertTrue(all(method in (0,1,2) for method in d['method']))
            for hour,refs in zip(d['hours'],d['reference_days']):
                target=pd.Timestamp(d['date'])+pd.Timedelta(hours=hour)
                self.assertTrue(all(pd.Timestamp(ref)+pd.Timedelta(hours=hour)<=target-pd.Timedelta(hours=d['horizon']) for ref in refs))
        self.assertIn('not shipped',m['saturation_classifier'])
        report=ROOT/'analytics/reports/gate4'
        metrics=pd.read_csv(report/'metrics.csv'); key=['horizon','month','sample','segment']
        self.assertTrue((metrics.groupby(key).n.nunique()==1).all())
        base=metrics[metrics.train_mode.eq('baseline')]
        self.assertTrue((base.groupby(key).model.nunique()==4).all())
        self.assertEqual(set(metrics.groupby(key).groups),set(base.groupby(key).groups))
        folds=pd.read_csv(report/'splits.csv')
        self.assertTrue((folds.train_rows>100000).all());self.assertEqual(folds.test_rows.sum(),1584000)


if __name__=='__main__':unittest.main()
