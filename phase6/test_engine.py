import unittest
from .common import np,pd,read
from .engine import simulate

class Simulator(unittest.TestCase):
    def setUp(self):
        self.t=read('market/daily.csv').loc['1980':'1981']
        self.w=pd.DataFrame({0:1.,1:.6,2:0.,3:[1.,0.,.75,.3]*6},index=pd.period_range('1980-01','1981-12',freq='M'))

    def test_self_financing(self):
        sim=simulate(self.t,self.w)
        for k in self.w:
            held=10000.
            bills=0.
            path=[]
            for month,period in self.t.groupby(self.t.index.to_period('M')):
                target=self.w.loc[month,k]
                start=held+bills
                value=start
                for _ in range(10):
                    value=start-.001*abs(target*value-held)
                held=target*value
                bills=value-held
                for day in period.itertuples():
                    held*=1+day.market
                    bills*=1+day.rf
                    path.append(held+bills)
            np.testing.assert_allclose(sim.nav[:,k],path,rtol=1e-12)

    def test_controls(self):
        sim=simulate(self.t,self.w)
        np.testing.assert_allclose(sim.nav[:,0],10000*(1+self.t.market).cumprod())
        np.testing.assert_allclose(sim.nav[:,2],9990*(1+self.t.rf).cumprod())
        self.assertAlmostEqual(sim.turnover[:,2].sum(),1.)
        self.assertGreater(sim.turnover[1:,1].sum(),0)
        self.assertTrue((simulate(self.t,self.w,.005).nav[-1]<=sim.nav[-1]+1e-8).all())

    def test_bounds(self):
        with self.assertRaises(ValueError):simulate(self.t,self.w*1.05)
        with self.assertRaises(ValueError):simulate(self.t,self.w.iloc[:-1])
        self.t.iloc[0,0]=np.nan
        with self.assertRaises(ValueError):simulate(self.t,self.w)
