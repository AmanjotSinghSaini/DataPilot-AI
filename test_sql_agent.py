
from agents.sql_agent import run_sql_agent


print("\n" + "=" * 50)
print("       DataPilot AI - SQL Agent")
print("=" * 50)

while True:
    question = input("\nAsk DataPilot AI: ").strip()

    if question.lower() in ["exit", "quit"]:
        print("Goodbye!")
        break

    if not question:
        continue

    result = run_sql_agent(question)

    if result["success"]:
        print("\n--- Generated SQL ---")
        print(result["sql_query"])

        print("\n--- Database Results ---")

        for row in result["data"][:10]:
            print(row)

        print("\n--- Business Insights ---")
        print(result["answer"])

        print(
            f"\nSQL execution time: "
            f"{result['execution_time']} seconds"
        )

        print(f"Attempts: {result['attempts']}")

    else:
        print("\nError:", result["error"])
