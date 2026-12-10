import unittest
from all300_aggregate import wilson,mcnemar,vector_metric
class Stats(unittest.TestCase):
    def test_wilson(self):
        self.assertIsNone(wilson(0,0))
        self.assertAlmostEqual(wilson(0,10)[1],.2775327999,places=8)
        self.assertAlmostEqual(wilson(10,10)[0],.7224672001,places=8)
    def test_mcnemar_exact_two_sided_and_pairs(self):
        a={'a':True,'b':True,'c':True,'d':False,'unpaired':True}
        b={'a':False,'b':False,'c':False,'d':False,'other':True}
        result=mcnemar(a,b)
        self.assertEqual(result['paired_n'],4)
        self.assertEqual(result['up'],3)
        self.assertEqual(result['down'],0)
        self.assertEqual(result['p_exact'],.25)
        self.assertEqual(result['delta_pp'],75)
    def test_error_not_success_and_unanswerable_excluded(self):
        r={'a':{'hit':1,'need':1,'err':'timeout'},'b':{'hit':0,'need':0,'err':None},'c':{'hit':1,'need':2,'err':None}}
        self.assertEqual(vector_metric(r,{},'hit_all'),{'a':False,'c':False})
        self.assertEqual(vector_metric(r,{},'hit_any'),{'a':False,'c':True})
        j={'a':{'verdict':'correct','err':'timeout'},'b':{'verdict':'correct','err':None}}
        self.assertEqual(vector_metric(r,j,'accuracy'),{'a':False,'b':True})
if __name__=='__main__':unittest.main()
