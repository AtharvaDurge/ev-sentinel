import gzip,json,unittest
import numpy as np
import pandas as pd
from gate4_primary import ROOT,low_confidence,typical_profile


class PrimaryExportTests(unittest.TestCase):
    def test_gate3_residual_precision_regression(self):
        from unittest.mock import patch
        from gate3 import fit_reg
        a=np.array([[1/3],[1/3]],np.float64); y=a.astype(np.float32)
        pairs=(np.array([0,1]),np.array([0,0]));fields={'a':y}
        with patch('gate3.HistGradientBoostingRegressor') as cls:
            cls.return_value.predict.return_value=np.zeros(2)
            fit_reg(fields,['a'],y,pairs,pairs,True,a)
            np.testing.assert_array_equal(cls.return_value.fit.call_args.args[1],np.zeros(2))

    def test_low_confidence_asof_separation(self):
        y=np.array([.95,.2,.2,.2,.2]);p=np.array([.4,.85,.2,.2,.2]);a=np.array([.4,.4,.2,.2,.2]);b=np.array([0,0,2,0,0]);s=np.array([1,1,1,24,1]);g=np.array([0,0,0,0,0])
        low,asof=low_confidence(y,p,a,b,s,g)
        np.testing.assert_array_equal(low,[1,1,1,1,0]);np.testing.assert_array_equal(asof,[0,1,0,1,0])
        other,_=low_confidence(np.zeros(5),p,a,np.zeros(5,int),s,g)
        np.testing.assert_array_equal(other,asof)

    def test_profile_future_invariance(self):
        idx=pd.date_range('2022-09-08',periods=72,freq='h');y=pd.DataFrame(.3,index=idx,columns=['a','b']);eligible=np.ones((72,2),bool);eligible[48:]=False
        daytype=np.array(['workday']*72);old=typical_profile(y,eligible,daytype)
        y.iloc[48:]=.99;self.assertEqual(old,typical_profile(y,eligible,daytype));self.assertEqual(old['workday']['occupancy'][0],[3000]*24)
        self.assertEqual(old['holiday']['occupancy'][0],[None]*24)

    def test_primary_export(self):
        p=ROOT/'app/data';m=json.loads((p/'manifest.json').read_text())
        if m.get('prediction_model')!='ML':self.skipTest('Primary export not yet completed')
        self.assertEqual(len(m['shards']),240);self.assertEqual(sum(s['rows'] for s in m['shards']),1584000)
        for shard in m['shards']:
            with gzip.open(p/shard['file'],'rt') as file:d=json.load(file)
            n=shard['rows'];self.assertEqual(len(d['low_confidence']),n)
            for key in ['prediction','lower','upper','adaptive_prediction','adaptive_lower','adaptive_upper','adaptive_method','low_confidence_asof']:self.assertEqual(len(d[key]),n)
            self.assertTrue(all(0<=l<=v<=u<=10000 for l,v,u in zip(d['adaptive_lower'],d['adaptive_prediction'],d['adaptive_upper'])))
            self.assertTrue(all(v==2 for v in d['method']))
            self.assertTrue(all(bool(b&32)==bool(w) and (not (a>=8000 or v>=8000 or b&7) or w) for b,w,a,v in zip(d['flags'],d['low_confidence'],d['actual'],d['prediction'])))
            self.assertTrue(all(not a or b for a,b in zip(d['low_confidence_asof'],d['low_confidence'])))
        with gzip.open(p/'typical_day_profiles.json.gz','rt') as f:t=json.load(f)
        self.assertEqual(len(t['folds']),8)
        for fold in t['folds']:
            for day in fold['day_types'].values():
                self.assertEqual(len(day['occupancy']),275);self.assertTrue(all(len(v)==24 for v in day['occupancy']));self.assertEqual(len(day['n']),275)
                for vals,counts in zip(day['occupancy'],day['n']):self.assertTrue(all((v is None)==(n==0) for v,n in zip(vals,counts)))
        daily=pd.read_csv(p/'daily_network.csv');self.assertEqual(len(daily),181);self.assertEqual(daily.date.nunique(),181)
        self.assertTrue(daily.occupancy.between(0,1).all());self.assertTrue(daily.utilisation.between(0,1).all());self.assertTrue(daily.incident_zone_hours.sum()==3561)
        audit=pd.read_csv(ROOT/'analytics/reports/gate4/primary_export_audit.csv');self.assertEqual(len(audit),8);self.assertTrue((abs(audit.mae_pp-audit.old_mae_pp)<1e-5).all())
        cov=pd.read_csv(p/'interval_coverage.csv');self.assertEqual(set(cov.model),{'ML','adaptive'})


if __name__=='__main__':unittest.main()
