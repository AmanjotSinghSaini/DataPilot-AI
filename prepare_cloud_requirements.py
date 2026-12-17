"""Create a portable direct-dependency requirements.txt from your tested venv."""
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
import shutil

packages = ["langchain", "langchain-core", "langchain-community", "langchain-groq",
    "langgraph", "python-dotenv", "pandas", "numpy", "sqlalchemy", "sqlglot",
    "pydantic", "streamlit", "plotly", "openpyxl", "langchain-qdrant",
    "langchain-huggingface", "langchain-text-splitters", "qdrant-client",
    "sentence-transformers", "pymupdf", "reportlab"]
lines,missing=[],[]
for package in packages:
    try:
        lines.append(f"{package}=={version(package)}")
    except PackageNotFoundError:
        missing.append(package)
if missing:
    raise SystemExit("Missing installed packages: " + ", ".join(missing) + ". Existing requirements.txt unchanged.")
path=Path(__file__).resolve().parent/"requirements.txt"
backup=path.with_name("requirements.txt.phase5.bak")
if path.exists() and not backup.exists():
    shutil.copy2(path,backup)
path.write_text("\n".join(lines)+"\n",encoding="utf-8")
print("Pinned tested direct dependencies in requirements.txt. Review for any extra packages you added manually.")
