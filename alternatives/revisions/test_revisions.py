import tempfile
from pathlib import Path
import unittest
import pandas as pd
from .build import pairs,validate

class Revisions(unittest.TestCase):
    def setUp(self):
        self.d=pd.DataFrame(dict(date=['2023-11-29','2023-12-28','2024-01-29'],ticker='A',
                                 start_date='2023-08-01',security='Co1'))
        self.rows=[['2023-12-22','A','Next Quarter','2024-03-31',1,3],
                   ['2024-01-19','A','Current Quarter','2024-03-31',2,4],
                   ['2024-01-28','A','Current Quarter','2024-03-31',-40,5],
                   ['2024-02-02','A','Current Quarter','2024-03-31',-40,5]]
    def run_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'eps.csv'
            pd.DataFrame(self.rows,columns='date act_symbol period period_end_date consensus count'.split()).to_csv(path,index=False)
            x=pairs(self.d,path)
            validate(x,self.d)
            return x
    def test_later_data_are_ignored(self):
        x=self.run_case()
        self.assertEqual(x.rev_shift.iloc[2],.25)
        self.assertEqual(x.rev_asof.iloc[2],'2024-01-19')
        self.rows=self.rows[:2]
        pd.testing.assert_frame_equal(self.run_case(),x)
    def test_different_period(self):
        self.rows[0][3]='2023-12-31'
        self.assertTrue(self.run_case().rev_shift.isna().all())
    def test_reused_ticker(self):
        self.d.loc[1,'security']='Co2'
        self.assertTrue(self.run_case().rev_shift.isna().all())
    def test_sparse(self):
        self.rows[0][-1]=1
        self.assertTrue(self.run_case().rev_shift.isna().all())
    def test_duplicate(self):
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            self.run_case()
    def test_both_zero(self):
        self.rows[0][4]=self.rows[1][4]=0
        self.assertEqual(self.run_case().rev_shift.iloc[2],0)
