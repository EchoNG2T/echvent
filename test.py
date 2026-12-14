import unittest
from unittest.mock import patch
from datetime import datetime
from feed import NY
from screen import filters,primary_us
from publish import prepare
from daily import checked_history, refresh

class PublicScreen(unittest.TestCase):
    def test_screen(self):
        self.assertTrue(all(filters(2e9,80,80,1.0001,900000001).values()))
        self.assertFalse(any(filters(2e9-1,79,80,1,9e8).values()))
        self.assertTrue(primary_us(dict(symbol="BRK-B",exchange="NYQ")))
        self.assertFalse(primary_us(dict(symbol="KEY-PK",exchange="NYQ")))

    def test_rejects_replay(self):
        for seed in [True,False]:
            with self.assertRaises(ValueError):
                prepare({},dict(seed=seed,universe=96,screened=96))

    def test_checks_close_and_volume(self):
        day="2026-12-14"
        q=dict(symbol="ABC",regularMarketTime=int(datetime(2026,12,14,16,tzinfo=NY).timestamp()),
               regularMarketOpen=100,regularMarketDayHigh=99.9,regularMarketDayLow=97,
               regularMarketPrice=99,regularMarketVolume=500000)
        with patch("feed.session_prices",return_value=(100,100.15,97,99.01)):
            rows,_=checked_history({day:[100,99.9,97,99,500000]},[day],q)
            self.assertEqual(rows[day],[100,100.15,97,99,500000])
            with self.assertRaises(ValueError):
                checked_history({day:[100,102,97,101,500000]},[day],q)

    def test_zero_matches_preserves_only_derived_membership(self):
        meta=dict(asOf="2026-12-14",validFor="2026-12-15",universe=2150,screened=1600,validated=1550,
                  errors=0,completedAt="2026-12-14T16:55:12-05:00",matches=0,reconciled=2,seed=False)
        results=prepare({},meta,dict(asOf="2026-12-11",rows=[dict(t="ABC",private="example")]))
        self.assertEqual(results["rows"],[])
        self.assertEqual(results["prior"],dict(asOf="2026-12-11",symbols=["ABC"]))
        self.assertEqual(prepare({},meta,results),results)
