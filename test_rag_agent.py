
from agents.rag_agent import run_rag_agent


print("\n" + "=" * 50)
print("       DataPilot AI - RAG Agent")
print("=" * 50)

while True:

    question = input(
        "\nAsk DataPilot AI: "
    ).strip()

    if question.lower() in ["exit", "quit"]:
        print("Goodbye!")
        break

    if not question:
        continue

    result = run_rag_agent(question)

    if result["success"]:

        print("\n--- Business Answer ---")
        print(result["answer"])

        print("\n--- Cited Sources ---")

        for source in result["sources"]:

            print(
                f"[{source['citation_id']}] "
                f"{source['source']} | "
                f"Page: {source['page']} | "
                f"Similarity: {source['score']}"
            )

        print("\n--- Retrieved Documents ---")

        for document in result[
            "retrieved_documents"
        ]:

            print(
                f"{document['source']} | "
                f"Score: {document['score']}"
            )

        if result.get("citation_warning"):
            print(
                "\nWarning: Answer citations "
                "require verification."
            )

        print(
            f"\nExecution time: "
            f"{result['execution_time']} seconds"
        )

    else:
        print("\nError:", result["error"])
