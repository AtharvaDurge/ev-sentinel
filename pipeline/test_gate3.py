import unittest
import numpy as np
import pandas as pd
from gate3 import make_features, incident_mask, tags, cluster_profiles, similar_baselines


class Gate3Tests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42)
        self.index=pd.date_range("2022-09-01",periods=24*40,freq="h")
        self.cols=["1","2","3","4","5","6"]
        self.m={k:pd.DataFrame(rng.random((len(self.index),6)),index=self.index,columns=self.cols)
                for k in ("occupancy","duration","volume","e_price","s_price")}
        self.w=pd.DataFrame(rng.random((len(self.index),6)),index=self.index,
                           columns=["T","P0","P","U","nRAIN","Td"])
        self.cap=pd.Series(np.repeat(4,6),index=self.cols)
        self.adj=pd.DataFrame(np.ones((6,6)),columns=self.cols)

    def test_horizons_future_invariance(self):
        target=800
        for h in (1,24):
            _,before,groups=make_features(self.m,self.w,self.cap,self.adj,h)
            # Mutate the first unavailable observation through the end of the series.
            altered={k:v.copy() for k,v in self.m.items()}
            for frame in altered.values():frame.iloc[target-h+1:]=999
            weather=self.w.copy();weather.iloc[target-h+1:]=999
            _,after,_=make_features(altered,weather,self.cap,self.adj,h)
            for name,group in groups.items():
                if group in ("oracle","price_oracle"): continue
                np.testing.assert_allclose(before[name][target],after[name][target],equal_nan=True,err_msg=name)
            np.testing.assert_allclose(before["occupancy_utilization_gap"][target],
                (self.m["occupancy"].iloc[target-h]-self.m["duration"].iloc[target-h])/self.cap)
            self.assertFalse(np.allclose(before["oracle_weather_T"][target],after["oracle_weather_T"][target]))

    def test_calendar_and_incident_prefix(self):
        idx=pd.date_range("2022-12-01","2023-02-05",freq="h")
        occupancy=pd.DataFrame(1.,index=idx,columns=["a","b"])
        occupancy.loc["2023-02-01":"2023-02-03","a"]=0
        mask=incident_mask(occupancy,occupancy)
        self.assertEqual(int(mask.sum().sum()),3*2+72)
        self.assertFalse(incident_mask(occupancy.loc[:"2023-02-02"],occupancy).loc["2023-02-01":].any().any())
        self.assertTrue(tags(idx).loc["2023-01-20","pre_spring_travel"].all())

    def test_profile_cluster_future_invariance(self):
        y=self.m["occupancy"]/self.cap
        mask=pd.DataFrame(False,index=y.index,columns=y.columns)
        cutoff=y.index[700]
        labels,profiles=cluster_profiles(y,mask,cutoff,y.columns[:4])
        changed=y.copy();changed.loc[cutoff:]=100
        labels2,profiles2=cluster_profiles(changed,mask,cutoff,y.columns[:4])
        pd.testing.assert_series_equal(labels,labels2)
        pd.testing.assert_frame_equal(profiles,profiles2)


if __name__=="__main__":
    unittest.main()
