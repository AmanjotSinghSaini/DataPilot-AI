"""Build a downloadable PDF from existing results only; no LLM or network calls."""
from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def build_report(result):
    buf=BytesIO()
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="DPBody",fontName="Helvetica",fontSize=10,leading=14,
                              spaceAfter=8,textColor=colors.HexColor("#203047"),splitLongWords=True))
    styles.add(ParagraphStyle(name="DPCell",parent=styles["DPBody"],fontSize=8,leading=10,spaceAfter=0))
    styles["Title"].textColor=colors.HexColor("#164D58")
    styles["Heading2"].textColor=colors.HexColor("#164D58")
    story=[]
    def p(text,style="DPBody"):
        # The core PDF font is Western European. Unsupported glyphs are substituted.
        text=str(text).encode("cp1252",errors="replace").decode("cp1252")
        return Paragraph(escape(text).replace("\n","<br/>"),styles[style])
    def add(text,style="DPBody"):
        story.append(p(text,style))
    add("DataPilot AI | Analysis report","Title")
    add(datetime.now(timezone.utc).strftime("Generated %Y-%m-%d %H:%M UTC"))
    add("Question","Heading2")
    add(result.get("question","")[:1500])
    add("Findings","Heading2")
    add(result.get("final_answer","No answer was produced.")[:16000])
    add("Workflow","Heading2")
    add(f"Route: {result.get('route','unknown')} | Status: {'completed' if result.get('success') else 'incomplete or failed'} | SQL approval: {result.get('approval_status','not applicable')}")
    add("Execution: "+" > ".join(result.get("execution_path",[])))
    sql=result.get("sql_result") or {}
    if sql.get("success"):
        add("Executed SQL","Heading2")
        add(sql.get("sql_query","")[:6000])
        rows=result.get("data") or []
        if rows:
            cols=list(sql.get("columns") or rows[0].keys())[:6]
            if cols:
                add(f"Result preview: first {min(25,len(rows))} rows, first {len(cols)} columns. Export CSV for the available full result.")
                values=[[p(c,"DPCell") for c in cols]]+[[p(str(row.get(c,""))[:200],"DPCell") for c in cols] for row in rows[:25]]
                table=Table(values,colWidths=[495/len(cols)]*len(cols),repeatRows=1)
                table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#D6ECEA")),
                    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F1F5F8")]),
                    ("VALIGN",(0,0),(-1,-1),"TOP"),
                    ("GRID",(0,0),(-1,-1),.3,colors.HexColor("#CBD5DF"))]))
                story.append(table)
        if sql.get("truncated"):
            add("Warning: SQL output was truncated by the application row limit.")
    docs=(result.get("rag_result") or {}).get("retrieved_documents") or []
    if docs:
        add("Retrieved document evidence","Heading2")
        cited={item.get("citation_id") for item in result.get("sources",[])}
        for i,doc in enumerate(docs[:4],1):
            add(f"[{i}] {doc.get('source','Unknown')} | page {doc.get('page',1)} | {'cited' if i in cited else 'retrieved'}")
            add(doc.get("content","")[:900])
    if result.get("errors"):
        add("Warnings","Heading2")
        for warning in result["errors"][:10]:
            add(str(warning)[:500])
    add("Review AI-generated findings and source evidence before making decisions. Similarity and ranking scores are not confidence probabilities.")
    SimpleDocTemplate(buf,pagesize=A4,leftMargin=50,rightMargin=50,topMargin=45,bottomMargin=45).build(story)
    return buf.getvalue()
