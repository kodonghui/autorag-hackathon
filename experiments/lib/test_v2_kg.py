import ast
from pathlib import Path
import tempfile
import unittest
from v2_kg import KnowledgeGraph, KnowledgeTable, TABLE_PROMPT, dump_rows, normalize, relation, chunks


class V2KnowledgeTests(unittest.TestCase):
    def test_exact_table_prompt(self):
        tree=ast.parse(Path('/home/orca/work/qwen-prep/scripts/extract_v2.py').read_text())
        original=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                      and any(isinstance(t,ast.Name) and t.id=='PROMPT' for t in n.targets))
        self.assertEqual(TABLE_PROMPT,original)
    def test_normalization(self):
        self.assertEqual(normalize('(주) 한빛 전자'),normalize('한빛전자'))
        self.assertEqual(relation('납품 장소'),relation('납품위치'))
        self.assertNotEqual(relation('납품일'),relation('검수일'))
    def test_shared_chunks(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'c.jsonl'
            dump_rows(p,[{'id':0,'doc':'documents/PJ-001/x','text':'가'*1000}])
            self.assertEqual(chunks(p)[0]['chunk_id'],0)
            dump_rows(p,[{'id':0,'doc':'documents/PJ-001/x','text':'가'*1001}])
            with self.assertRaises(ValueError):
                chunks(p)
    def test_table_rank(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'t.jsonl'
            dump_rows(p,[{'project':'PJ-001','item':label,'value':v,'date':date,
                          'source':'documents/PJ-001/x','chunk_id':i} for i,label,v,date in
                         [(1,'매입 단가','123','2026-01-01'),(2,'품목','A','2026-01-02'),
                          (3,'매입 단가','456','2026-02-01')]])
            self.assertEqual(KnowledgeTable(p).search('PJ-001 매입 단가'),[3,1,2])
    def test_graph_hops_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'g.jsonl'
            rows=[
                dict(project='PJ-001',entity_type='사업',entity='PJ-001',relation='고객사',value='한빛전자',target_type='고객사',chunk_id=1),
                dict(project='PJ-001',entity_type='고객사',entity='(주)한빛전자',relation='담당',value='홍길동',target_type='사람',chunk_id=2),
                dict(project='PJ-002',entity_type='사업',entity='PJ-002',relation='고객사',value='한빛전자',target_type='고객사',chunk_id=3),
                dict(project='PJ-001',entity_type='품목',entity='R820',relation='매입 단가',value='500',previous_value='400',reason='환율 변경',chunk_id=4)]
            dump_rows(p,rows)
            g=KnowledgeGraph(p)
            got=g.search('PJ-001 매입 단가가 바뀐 이유')
            self.assertEqual(got[0],4)
            self.assertNotIn(3,got)
            self.assertEqual(g.ranked_rows('PJ-001 매입 단가 변경 이유')[0]['reason'],'환율 변경')
            self.assertIn(2,g.search('한빛전자 담당'))
            self.assertEqual(g.search('아무 근거 없음'),[])

if __name__=='__main__':
    unittest.main()
