import unittest
from rag.hybrid_search import bm25_scores, rank_candidates

def row(content, score, source):
    return {"content":content,"score":score,"source":source,"page":1,"chunk_id":1}

class HybridTests(unittest.TestCase):
    def test_keywords_rescue_low_dense_score(self):
        rows=[row("Refund requests above 500 need regional manager approval.",.18,"refund.txt"),
              row("General management and revenue.",.70,"sales.txt")]
        results=rank_candidates("refund requests approval",rows)
        self.assertIn("refund.txt",[r["source"] for r in results])
        self.assertEqual(next(r for r in results if r["source"]=="refund.txt")["retrieval_method"],"bm25")
    def test_combined_signal(self):
        rows=[row("Refund processing takes seven business days.",.8,"refund.txt"),
              row("Orders are sent daily.",.72,"shipping.txt")]
        self.assertEqual(rank_candidates("refund processing",rows)[0]["source"],"refund.txt")
    def test_no_match(self):
        self.assertEqual(rank_candidates("zebra", [row("finance",.1,"a")]),[])
    def test_dedup_and_limit(self):
        r=row("refund",.8,"a")
        self.assertEqual(len(rank_candidates("refund",[r,r,row("refund",.7,"b")],k=2)),2)
    def test_bm25(self):
        scores,coverage=bm25_scores("refund policy",["refund policy","shipping","refund"])
        self.assertGreater(scores[0],scores[1])
        self.assertEqual(coverage[0],1)
        self.assertEqual(scores[1],0)
if __name__ == "__main__":
    unittest.main()
