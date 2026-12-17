
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)


def split_documents(
    documents,
    chunk_size=800,
    chunk_overlap=150
):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        add_start_index=True,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    chunks = splitter.split_documents(documents)

    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = index

    print(f"Created {len(chunks)} chunks.")

    return chunks


if __name__ == "__main__":

    from rag.document_loader import load_documents

    documents = load_documents()
    chunks = split_documents(documents)

    if chunks:
        print("\nSample chunk:")
        print(chunks[0].page_content)

        print("\nMetadata:")
        print(chunks[0].metadata)
