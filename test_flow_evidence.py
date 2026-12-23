import unittest
import app
class FlowEvidence(unittest.TestCase):
    def test_closed_buckets_only(self):
        now=3605;times=[900,1800,2700,3600]
        cvd={'result':{'timestamp':times,'data':{'buy_volume':['2','3','4','1000'],'sell_volume':['1','1','1','1']}}}
        book={'result':{'timestamp':times,'data':{'bid':{'liquidity005':['8','8','8','1']},'ask':{'liquidity005':['2','2','2','1000']}}}}
        out=app.futures_flow_evidence(cvd,book,now)
        self.assertEqual(out['status'],'VERIFIED'); self.assertEqual(out['cvd_delta'],6)
        self.assertAlmostEqual(out['taker_imbalance'],.5);self.assertAlmostEqual(out['near_book_imbalance'],.6)
    def test_missing_bucket_is_unavailable(self):
        p={'result':{'timestamp':[1800,2700],'data':{}}}
        self.assertEqual(app.futures_flow_evidence(p,p,3605)['status'],'UNAVAILABLE')
    def test_missing_trade_volume_not_zero(self):
        times=[900,1800,2700];p={'result':{'timestamp':times,'data':{'buy_volume':['0']*3,'sell_volume':['0']*3}}}
        book={'result':{'timestamp':times,'data':{'bid':{'liquidity005':['8']*3},'ask':{'liquidity005':['2']*3}}}}
        self.assertEqual(app.futures_flow_evidence(p,book,3605)['status'],'UNAVAILABLE')
if __name__=='__main__':unittest.main()
