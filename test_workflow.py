
import time
from uuid import uuid4

from graph.workflow import run_workflow


thread_id = str(uuid4())

print("\n" + "=" * 60)
print("       DataPilot AI - Agentic BI Copilot")
print("=" * 60)

print("\nAvailable capabilities:")
print("1. Database analytics")
print("2. Business document analysis")
print("3. Combined SQL + RAG analysis")
print("4. Conversational follow-up questions")

print("\nType 'exit' to quit.")
print("Type 'reset' to start a new conversation.")


while True:

    question = input(
        "\nAsk DataPilot AI: "
    ).strip()

    if question.lower() in ["exit", "quit"]:
        print("Goodbye!")
        break

    if question.lower() == "reset":
        thread_id = str(uuid4())
        print("Conversation reset.")
        continue

    if not question:
        continue

    start_time = time.perf_counter()

    try:
        result = run_workflow(
            question=question,
            thread_id=thread_id
        )

    except Exception as error:
        print(f"\nWorkflow error: {error}")
        continue

    elapsed = round(
        time.perf_counter() - start_time,
        2
    )

    print("\n" + "-" * 60)

    print("\n--- Supervisor Decision ---")
    print(f"Route: {result.get('route', '').upper()}")
    print(f"Reason: {result.get('reasoning', '')}")

    print("\n--- Execution Path ---")

    print(
        " -> ".join(
            result.get("execution_path", [])
        )
    )

    sql_result = result.get("sql_result", {})

    if sql_result.get("success"):

        print("\n--- Generated SQL ---")
        print(sql_result.get("sql_query", ""))

        print("\n--- Database Results ---")

        for row in result.get("data", [])[:10]:
            print(row)

    print("\n--- Final Business Insights ---")
    print(result.get("final_answer", ""))

    rag_result = result.get("rag_result", {})

    if rag_result.get("retrieved_documents"):

        print("\n--- Retrieved Document Evidence ---")

        for index, document in enumerate(
            rag_result["retrieved_documents"], 1
        ):

            print(
                f"[{index}] "
                f"{document['source']} | "
                f"Page: {document['page']} | "
                f"Similarity: {document['score']}"
            )

    if result.get("errors"):

        print("\n--- Execution Warnings ---")

        for error in result["errors"]:
            print(error)

    print(f"\nTotal execution time: {elapsed}s")

    print(
        "Status:",
        "Success" if result.get("success")
        else "Incomplete or failed"
    )

    print("-" * 60)
