"""Patch the known Phase 5 UI without replacing the user's app.py."""
from pathlib import Path
import ast
import shutil

path=Path(__file__).resolve().parent/"app.py"
original=path.read_text(encoding="utf-8-sig")
updated=original
patches=[
    ("# PHASE6_DEMO_BOOTSTRAP",
     "db_path, collection_name, table_names, chunk_count, doc_error = source_status()",
     """# PHASE6_DEMO_BOOTSTRAP
if s.mode == "Demo":
    from utils.demo_bootstrap import prepare_demo
    with st.spinner("Preparing demo sources if needed..."):
        for warning in prepare_demo():
            st.warning(warning)

db_path, collection_name, table_names, chunk_count, doc_error = source_status()"""),
    ("# PHASE6_PDF_EXPORT",
     '    st.markdown(result.get("final_answer") or "No answer was produced.")',
     '''    st.markdown(result.get("final_answer") or "No answer was produced.")
    # PHASE6_PDF_EXPORT
    if result.get("success"):
        try:
            from utils.phase6_report import build_report
            st.download_button("Download analysis PDF", build_report(result),
                               f"datapilot_{message_id[:8]}.pdf", mime="application/pdf",
                               key=f"pdf_{message_id}")
        except Exception as exc:
            st.caption(f"PDF export unavailable: {exc}")'''),
    ("# PHASE6_RETRIEVAL_METRICS",
     '                st.write(doc.get("content",""))',
     '''                # PHASE6_RETRIEVAL_METRICS
                if "retrieval_method" in doc:
                    st.caption(f"Retrieval: {doc['retrieval_method']} · BM25: {doc.get('bm25_score',0):.3f} · Rank fusion: {doc.get('fusion_score',0):.4f}")
                st.write(doc.get("content",""))'''),
]
for marker,anchor,replacement in patches:
    if marker in updated:
        continue
    if updated.count(anchor)!=1:
        raise SystemExit(f"Cannot locate unique UI anchor {marker}. app.py was NOT changed. Contact me with your app.py.")
    updated=updated.replace(anchor,replacement,1)
ast.parse(updated)
if updated==original:
    print("Phase 6 UI already applied.")
else:
    backup=path.with_name("app.py.phase5.bak")
    if not backup.exists():
        shutil.copy2(path,backup)
    path.write_text(updated,encoding="utf-8")
    print("Phase 6 UI applied. Backup: app.py.phase5.bak")
