import unittest
import numpy as np
import pandas as pd

from gate2 import calendar, features, flat_flags, causal_regime


class Gate2Tests(unittest.TestCase):
    def test_holidays(self):
        index = pd.date_range("2022-09-01", "2023-02-28", freq="D")
        tags = calendar(index)
        self.assertEqual(int(tags.holiday.ne("none").sum()),20)
        self.assertEqual(int(tags.makeup.sum()),4)
        self.assertEqual(tags.loc["2022-10-08","day_type"],"workday")
        self.assertEqual(tags.loc["2023-01-29","day_type"],"workday")
        self.assertEqual(tags.loc["2023-01-27","holiday"],"Spring Festival")
        self.assertEqual(tags.loc["2023-01-28","holiday"],"none")
        self.assertTrue(tags.loc["2023-02-05","lantern"])
        self.assertFalse(tags.loc["2023-02-06","school_break_planned"])

    def test_run_flags_are_retrospective(self):
        f=pd.DataFrame({"a":[1]*24+[2]*10+[3]*24})
        mask,streak=flat_flags(f)
        self.assertEqual(int(mask.a.sum()),48)
        self.assertEqual(streak.a.iloc[23],24)
        self.assertEqual(streak.a.iloc[24],1)
        prefix=flat_flags(f.iloc[:12])[1]
        pd.testing.assert_series_equal(prefix.a,streak.a.iloc[:12])
        self.assertFalse(flat_flags(f.iloc[:12])[0].a.any())

    def test_future_perturbation(self):
        idx=pd.date_range("2022-09-01",periods=220,freq="h")
        cols=["1","2","3"]
        rng=np.random.default_rng(42)
        m={k:pd.DataFrame(rng.random((220,3)),index=idx,columns=cols) for k in
           ("occupancy","duration","volume","e_price","s_price")}
        w=pd.DataFrame(rng.random((220,6)),index=idx,columns=["T","P0","P","U","nRAIN","Td"])
        cap=pd.Series([4,5,6],index=cols)
        adj=pd.DataFrame([[1,1,0],[1,1,1],[0,1,1]],columns=cols)
        cutoff=idx[190]
        f,cal=features(m,w,cap,adj)
        altered={k:v.copy() for k,v in m.items()}
        for v in altered.values(): v.loc[cutoff:]=9999
        ww=w.copy();ww.loc[cutoff:]=9999
        g,cal2=features(altered,ww,cap,adj)
        for key in f:
            pd.testing.assert_frame_equal(f[key].loc[:cutoff],g[key].loc[:cutoff],obj=key)
        pd.testing.assert_frame_equal(cal.loc[:cutoff],cal2.loc[:cutoff])
        self.assertEqual(f["weather_T"].loc[cutoff,"1"],w.loc[idx[189],"T"])
        oracle,_=features(m,w,cap,adj,scenario=True)
        self.assertEqual(oracle["weather_T"].loc[cutoff,"1"],w.loc[cutoff,"T"])

    def test_regime_only_completed_days(self):
        idx=pd.date_range("2022-09-01",periods=60*24,freq="h")
        occ=pd.DataFrame({"1":np.sin(np.arange(len(idx))/24)+2},index=idx)
        cap=pd.Series({"1":5})
        cutoff=pd.Timestamp("2022-10-18 10:00")
        altered=occ.copy()
        altered.loc[cutoff:]=100
        pd.testing.assert_frame_equal(causal_regime(occ,cap).loc[:cutoff.normalize()],
                                      causal_regime(altered,cap).loc[:cutoff.normalize()])
        self.assertTrue(causal_regime(occ,cap).loc["2022-10-10","regime_state"] in (-1,0,1))


if __name__=="__main__":
    unittest.main()

