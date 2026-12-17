"""Run source-level retrieval benchmark (offline embeddings) and optional real text-to-SQL evaluation."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from statistics import mean
from time import perf_counter

RAG_CASES=[
    ("How many days do customers have to return products?","refund_policy.txt"),
    ("Who approves refunds over 500 dollars?","refund_policy.txt"),
    ("How long does refund processing take?","refund_policy.txt"),
    ("Which shipping option is free over $100?","shipping_policy.txt"),
    ("What delivery timeline applies to First Class?","shipping_policy.txt"),
    ("Which customer segments does the company serve?","company_overview.txt"),
    ("What are the company's main product categories?","company_overview.txt"),
    ("What should managers do about loss-making products?","business_strategy.txt"),
    ("How should excessive discounting be managed?","business_strategy.txt"),
    ("Which category is a strategic expansion area?","business_strategy.txt"),
]
SQL_CASES=[
    ("How many order line records are in the database?", "SELECT COUNT(*) FROM orders"),
    ("What is total sales revenue?", "SELECT SUM(sales) FROM orders"),
    ("What is total profit?", "SELECT SUM(profit) FROM orders"),
    ("What is total sales by region?", "SELECT region,SUM(sales) FROM orders GROUP BY region"),
    ("Which category has the highest total profit? Return category and total profit.",
     "SELECT category,SUM(profit) FROM orders GROUP BY category ORDER BY SUM(profit) DESC LIMIT 1"),
]

def rag_eval():
    from rag.retriever import retrieve_documents
    from rag.vector_store import get_collection_count
    if not get_collection_count():
        raise RuntimeError("Index the demo documents first: python index_documents.py")
    metrics={}
    for mode in ("dense","hybrid"):
        cases=[]
        for question,expected in RAG_CASES:
            t=perf_counter()
            rows=retrieve_documents(question,mode=mode)
            sources=[str(row["source"]).lower() for row in rows]
            ranks=[i for i,src in enumerate(sources,1) if Path(src).name==expected]
            cases.append({"question":question,"expected":expected,"sources":sources,
                          "hit":bool(ranks),"reciprocal_rank":1/ranks[0] if ranks else 0,
                          "latency_s":round(perf_counter()-t,4)})
        metrics[mode]={"source_hit_at_4":mean(c["hit"] for c in cases),
                       "source_mrr_at_4":mean(c["reciprocal_rank"] for c in cases),
                       "mean_latency_s":mean(c["latency_s"] for c in cases),"cases":cases}
    return metrics

def same(a,b):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isclose(a,b,rel_tol=1e-6,abs_tol=.005)
    return a==b

def compare_rows(actual, expected):
    remaining=[list(r.values()) for r in expected]
    if len(actual)!=len(remaining):
        return False
    for r in actual:
        values=list(r.values())
        match=next((i for i,e in enumerate(remaining)
                    if len(values)==len(e) and all(same(a,b) for a,b in zip(values,e))),None)
        if match is None:
            return False
        remaining.pop(match)
    return True

def sql_eval():
    from database.connection import DB_PATH
    from agents.sql_agent import generate_sql
    from tools.sql_tools import execute_sql
    if not DB_PATH.is_file():
        raise RuntimeError("Run python -m database.ingestion first.")
    cases=[]
    for question,gold in SQL_CASES:
        t=perf_counter()
        reference=execute_sql(gold)
        try:
            generated=generate_sql(question)
            actual=execute_sql(generated)
            ok=not actual["truncated"] and compare_rows(actual["rows"],reference["rows"])
            cases.append({"question":question,"expected_sql":gold,"generated_sql":generated,
                          "execution_match":ok,"latency_s":round(perf_counter()-t,4)})
        except Exception as exc:
            cases.append({"question":question,"execution_match":False,"error":str(exc)[:300],
                          "latency_s":round(perf_counter()-t,4)})
    return {"execution_accuracy":mean(c["execution_match"] for c in cases),
            "mean_latency_s":mean(c["latency_s"] for c in cases),"cases":cases}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--rag",action="store_true")
    parser.add_argument("--sql",action="store_true",help="Uses five live Groq calls; benchmark queries execute read-only without HITL.")
    args=parser.parse_args()
    if not (args.rag or args.sql):
        parser.error("Choose --rag, --sql, or both.")
    report={"run_at":datetime.now(timezone.utc).isoformat(),"notes":"Small demo benchmark; source retrieval is not answer faithfulness. SQL comparison checks row values and column order."}
    if args.rag:
        report["rag"]=rag_eval()
        for mode,m in report["rag"].items():
            print(f"{mode}: source hit@4 {m['source_hit_at_4']:.1%}, MRR@4 {m['source_mrr_at_4']:.3f}, latency {m['mean_latency_s']:.2f}s")
    if args.sql:
        report["sql"]=sql_eval()
        print(f"SQL execution accuracy: {report['sql']['execution_accuracy']:.1%}")
    out=Path("outputs")/"phase6_evaluation.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report,indent=2,default=str),encoding="utf-8")
    print("Saved:",out)
if __name__=="__main__":
    main()
