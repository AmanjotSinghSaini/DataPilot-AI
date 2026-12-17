
import json
import time

from uuid import uuid4

from graph.workflow import (
    run_workflow,
    resume_workflow,
    get_pending_approval
)


thread_id = str(uuid4())

require_approval = True

print("\n" + "=" * 60)
print("     DataPilot AI - Human-in-the-Loop")
print("=" * 60)

print("\nCommands:")
print("exit     - Exit application")
print("reset    - Reset conversation")
print("approval - Toggle SQL approval mode")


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

    if question.lower() == "approval":

        require_approval = not require_approval

        print(
            "Approval mode:",
            "ON" if require_approval else "OFF"
        )

        continue

    if not question:
        continue

    start_time = time.perf_counter()

    try:

        result = run_workflow(
            question=question,
            thread_id=thread_id,
            require_approval=require_approval
        )

        # A workflow may interrupt more than once
        # if a corrected SQL query is generated.

        while True:

            pending = get_pending_approval(
                thread_id
            )

            if pending is None:
                break

            print("\n" + "=" * 60)
            print("       HUMAN APPROVAL REQUIRED")
            print("=" * 60)

            print(
                "\nQuestion:",
                pending["question"]
            )

            print("\nGenerated SQL:")
            print(pending["proposed_sql"])

            print("\nChoose an action:")
            print("1. Approve")
            print("2. Edit SQL")
            print("3. Reject")

            choice = input(
                "\nEnter choice: "
            ).strip()

            if choice == "1":

                decision = {
                    "action": "approve"
                }

            elif choice == "2":

                edited_sql = input(
                    "\nEnter modified SQL "
                    "(single line): "
                ).strip()

                decision = {
                    "action": "edit",
                    "sql": edited_sql
                }

            elif choice == "3":

                reason = input(
                    "Reason (optional): "
                ).strip()

                decision = {
                    "action": "reject",
                    "reason": reason
                }

            else:

                print("Invalid choice. Try again.")
                continue

            result = resume_workflow(
                decision=decision,
                thread_id=thread_id
            )

        print("\n--- Supervisor Decision ---")
        print(
            "Route:",
            result.get("route", "").upper()
        )

        print("\n--- Execution Path ---")
        print(
            " -> ".join(
                result.get("execution_path", [])
            )
        )

        print("\n--- Approval Status ---")
        print(
            result.get("approval_status", "N/A")
            if result.get("route") in [
                "sql", "hybrid"
            ]
            else "Not required"
        )

        sql_result = result.get(
            "sql_result", {}
        )

        if sql_result.get("success"):

            print("\n--- Executed SQL ---")
            print(sql_result.get("sql_query"))

            print("\n--- Database Results ---")

            for row in result.get("data", [])[:10]:
                print(row)

        print("\n--- Final Answer ---")
        print(result.get("final_answer", ""))

        if result.get("sources"):

            print("\n--- Document Sources ---")

            for source in result["sources"]:
                print(source)

        if result.get("approval_history"):

            print("\n--- Approval Audit Trail ---")

            print(json.dumps(
                result["approval_history"],
                indent=2
            ))

        if result.get("errors"):

            print("\n--- Warnings ---")

            for error in result["errors"]:
                print(error)

        elapsed = round(
            time.perf_counter() - start_time,
            2
        )

        print(f"\nTotal elapsed time: {elapsed}s")

        print(
            "Status:",
            "Success"
            if result.get("success")
            else "Incomplete or cancelled"
        )

    except Exception as error:

        print(f"\nWorkflow error: {error}")
        print(
            "Use reset if the current workflow "
            "cannot be continued."
        )
