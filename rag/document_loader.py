
from pathlib import Path

import pymupdf
from langchain_core.documents import Document


BASE_DIR = Path(__file__).resolve().parents[1]
DOCUMENTS_DIR = BASE_DIR / "data" / "documents"

SUPPORTED_EXTENSIONS = {".pdf", ".txt"}


def load_document(file_path):
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    extension = file_path.suffix.lower()
    documents = []

    if extension == ".pdf":

        with pymupdf.open(file_path) as pdf:

            for page_number, page in enumerate(pdf):
                text = page.get_text().strip()

                if text:
                    documents.append(
                        Document(
                            page_content=text,
                            metadata={
                                "source": file_path.name,
                                "page": page_number + 1,
                                "file_type": "pdf"
                            }
                        )
                    )

    elif extension == ".txt":

        text = file_path.read_text(
            encoding="utf-8-sig"
        ).strip()

        if text:
            documents.append(
                Document(
                    page_content=text,
                    metadata={
                        "source": file_path.name,
                        "page": 1,
                        "file_type": "txt"
                    }
                )
            )

    else:
        raise ValueError(
            f"Unsupported file type: {extension}"
        )

    return documents


def load_documents(folder_path=DOCUMENTS_DIR):

    folder_path = Path(folder_path)

    if not folder_path.exists():
        raise FileNotFoundError(folder_path)

    documents = []

    for file_path in sorted(folder_path.iterdir()):

        if (
            file_path.is_file()
            and file_path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):
            loaded = load_document(file_path)
            documents.extend(loaded)

            print(
                f"Loaded: {file_path.name} "
                f"({len(loaded)} document sections)"
            )

    return documents


if __name__ == "__main__":

    documents = load_documents()

    print(f"\nTotal documents: {len(documents)}")

    if documents:
        print("\nSample document:")
        print(documents[0])
