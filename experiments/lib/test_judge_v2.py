import unittest,json
from pathlib import Path
import judge_v2 as j
from g_rag_common import read_prompts
class JudgeTests(unittest.TestCase):
    def test_original_prompt_still_parseable(self):
        self.assertEqual(len(read_prompts()),4)
    def test_fixed_prompt_has_no_document_placeholder(self):
        p=j.load_prompts(j.VERSION)
        self.assertNotIn('<evidence>',p[1])
        self.assertEqual(len(p),2)
        q=j.GOLD['dev']['DEV-001']
        x=j.messages(q,'existing answer',p,'SHOULD_NOT_APPEAR')
        self.assertNotIn('SHOULD_NOT_APPEAR',j.canonical(x))
        self.assertEqual(x[0]['content'],p[0])
    def test_source_counts(self):
        snap=json.loads((j.IN/'aggregate.json').read_text())
        for arm,expected in [('R3',207),('G2',173),('R4-X',201),('R5',199)]:
            rows,sources,hits=j.load_arm(arm,snap)
            self.assertEqual(len(rows),300)
            self.assertEqual(sum(v['v1_correct'] for v in sources.values()),expected)
            self.assertEqual(len(hits),255)
    def test_reason_scope_and_composition(self):
        self.assertEqual(j.reason_flags(j.GOLD['dev']['DEV-004']),(False,False))
        self.assertEqual(j.reason_flags(j.GOLD['dev']['DEV-001']),(True,True))
        self.assertEqual(j.reason_flags(j.GOLD['dev']['DEV-006']),(True,False))
        self.assertEqual(j.expected_verdict({'value':'correct','added_wrong_fact':True,'reason':'na'},False),'partial')
        self.assertEqual(j.expected_verdict({'value':'correct','added_wrong_fact':False,'reason':'wrong'},True),'partial')
        self.assertEqual(j.expected_verdict({'value':'correct','added_wrong_fact':False,'reason':'wrong'},False),'correct')
    def test_cache_key(self):
        a=j.cache_key('DEV-001','a',j.VERSION)
        self.assertNotEqual(a,j.cache_key('DEV-002','a',j.VERSION))
        self.assertNotEqual(a,j.cache_key('DEV-001','b',j.VERSION))
        self.assertNotEqual(a,j.cache_key('DEV-001','a','JUDGE-v2.3'))
    def test_gold_frozen(self):
        gold={'dev':'f527de0810e0302d99200a80706644b10976ea7e5807b4a507bd9dbac5832e7d',
              'test':'9237a13a052b2ac1fb03ce0ea15b92644d264091a61eec6d20b996436c056a28'}
        for s,x in gold.items():
            self.assertEqual(j.sha256_file(j.DATASET/f'golden-{s}.jsonl'),x)
    def test_adaptive_backoff(self):
        g=j.AdaptiveGate(100)
        self.assertEqual(g.limit,100)
        for _ in range(10):
            self.assertTrue(g.acquire()); g.release(429,False)
        self.assertEqual(g.limit,50)
        self.assertEqual(g.delay,2.)
        self.assertGreater(g.until,j.time.monotonic())
    def test_pilot_approval(self):
        p=json.loads((j.OUT/'pilot-v3.json').read_text())
        self.assertEqual(p['n'],10)
        self.assertLessEqual(p['mean_input_tokens'],1000)
        self.assertTrue(p['approved_for_v2_4'])
if __name__=='__main__': unittest.main()
