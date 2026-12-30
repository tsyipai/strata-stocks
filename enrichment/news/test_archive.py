"""Negative coverage fixtures and timing checks."""
import unittest
import pandas as pd
from .archive import audit,clean,summarize,coverage,DESIGN

class Audit(unittest.TestCase):
    def test_offsets_malformed_and_multi(self):
        stamp='2011-05-05 12:30:00-04:00'
        q=pd.DataFrame(dict(ticker=['ABC','ABC','XYZ','ABC','ABC','D','G',''],
                title=['news A','NEWS  A ','news a','earnings','other','ok','fine','missing'],
                date=[stamp]*4+['2011-05-05 13:30:00-05:00','2011-11-11 14:00:00-05:00','G',stamp]))
        rows,s=clean(q.rename(columns={'ticker':'stock'}))
        self.assertEqual(s['valid_rows'],5)
        self.assertEqual(s['malformed_time'],1)
        self.assertEqual(s['inconsistent_eastern_offset'],1)
        self.assertEqual(s['other_invalid'],1)
        self.assertEqual(s['deduplicated_rows'],4)
        self.assertEqual(s['single_symbol_rows'],2)
        day=summarize(rows,pd.DataFrame(dict(ticker=['ABC']))).iloc[0]
        self.assertEqual((day.tags,day.unshared),(2,1))

    def test_calendar_boundaries_and_symbol_window(self):
        days=['2010-12-28','2010-12-29','2011-01-13','2011-01-27','2011-01-28','2011-01-29']
        daily=pd.DataFrame(dict(day=days,ticker='ABC',tags=1,unshared=1))
        data=pd.DataFrame(dict(date=['2011-01-30']*3+['2020-06-30'],ticker=['ABC','ABC','XYZ','ABC'],
                               boundary=['2000-01-01','2011-01-14','2011-01-14','2011-01-14']))
        out=audit(data,daily)
        self.assertEqual(out.loc[0,'tagged_titles'],3)
        self.assertEqual(out.loc[1,'tagged_titles'],1)
        self.assertEqual(out.loc[1,'last_tag'],'2011-01-27')
        self.assertTrue(pd.isna(out.loc[2,'tagged_titles']))
        self.assertFalse(out.loc[3,'in_span'])
        self.assertFalse(DESIGN['training_allowed'])

    def test_future_rows_do_not_change_past_counts(self):
        d=pd.DataFrame(dict(date=['2013-12-29'],ticker=['XYZ'],boundary=['2013-01-01']))
        daily=pd.DataFrame(dict(day=['2013-12-24','2013-12-29','2015-01-01'],ticker='XYZ',tags=2,unshared=1))
        pd.testing.assert_frame_equal(audit(d,daily),audit(d,daily.iloc[:1]))

if __name__=='__main__':unittest.main()
