"""Generate, interrupt, validate and execute SQL as separate graph nodes."""
from datetime import datetime, timezone
from langgraph.types import interrupt

from agents.sql_agent import generate_sql, generate_answer
from database.query_validator import validate_sql
from tools.sql_tools import execute_sql

MAX_SQL_ATTEMPTS = 3

def _path(state, node):
    return state.get("execution_path", []) + [node]

def _error(state, message):
    return state.get("errors", []) + [message]

def _question(state):
    return state.get("sql_question") or state.get("standalone_question") or state["question"]

def prepare_sql_node(state):
    path = state.get("database_path")
    attempts = state.get("sql_attempts", 0)
    error = state.get("previous_sql_error") or "None"
    if path is None:
        error = "No dataset is loaded. Upload a CSV or Excel file first."
        attempts = MAX_SQL_ATTEMPTS
    while attempts < MAX_SQL_ATTEMPTS:
        attempts += 1
        try:
            query = validate_sql(generate_sql(_question(state), error, path), path)
            return {"proposed_sql": query, "approved_sql": "",
                    "approval_status": "pending", "sql_attempts": attempts,
                    "previous_sql_error": "", "execution_path": _path(state, "prepare_sql")}
        except Exception as exc:
            error = str(exc)[:500]
    return {"approval_status": "failed", "sql_attempts": attempts,
            "previous_sql_error": error, "sql_result": {"success": False, "error": error},
            "execution_path": _path(state, "prepare_sql")}

def human_approval_node(state):
    proposed = state["proposed_sql"]
    if state.get("require_approval", True):
        decision = interrupt({
            "type": "sql_approval",
            "question": state["question"],
            "sql_question": state.get("sql_question"),
            "proposed_sql": proposed,
            "allowed_actions": ["approve", "edit", "reject"],
            "message": "Review the SQL before executing it.",
            "attempt": state.get("sql_attempts", 1),
        })
    else:
        decision = {"action": "auto"}
    if not isinstance(decision, dict):
        decision = {"action": "reject"}
    action = decision.get("action", "reject")
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(),
             "original_sql": proposed}
    approved = ""
    errors = state.get("errors", [])
    if action == "reject":
        status, step = "rejected", "human_rejected"
        entry.update(action=status, reason=str(decision.get("reason", ""))[:300], execution_status="not_executed")
    else:
        try:
            if action == "edit":
                candidate = decision.get("sql", "")
                status, step = "edited", "human_approved"
            elif action == "approve":
                candidate = proposed
                status, step = "approved", "human_approved"
            elif action == "auto" and not state.get("require_approval", True):
                candidate = proposed
                status, step = "skipped", "auto_approval"
            else:
                raise ValueError("Invalid approval decision.")
            approved = validate_sql(candidate, state["database_path"])
            entry.update(action="auto_approved" if status == "skipped" else status,
                         approved_sql=approved, execution_status="pending")
        except Exception as exc:
            status, step = "failed", "approval_failed"
            entry.update(action="validation_failed", error=str(exc)[:500],
                         submitted_sql=str(decision.get("sql", ""))[:16000], execution_status="not_executed")
            errors = _error(state, f"Approval validation failed: {exc}")
    return {"approved_sql": approved, "approval_status": status,
            "approval_history": state.get("approval_history", []) + [entry],
            "errors": errors, "execution_path": _path(state, step)}

def execute_approved_sql_node(state):
    audit = [dict(entry) for entry in state.get("approval_history", [])]
    try:
        if state.get("approval_status") not in {"approved", "edited", "skipped"}:
            raise ValueError("Query has not been approved.")
        result = execute_sql(state["approved_sql"], database_path=state["database_path"])
    except Exception as exc:
        if audit:
            audit[-1].update(execution_status="failed", execution_error=str(exc)[:500])
        return {"sql_result": {"success": False, "error": str(exc)},
                "approval_history": audit,
                "approved_sql": "", "approval_status": "failed",
                "previous_sql_error": str(exc)[:500],
                "execution_path": _path(state, "sql_execution_failed")}
    if audit:
        audit[-1].update(execution_status="executed", executed_sql=result["sql_query"])
    errors = state.get("errors", [])
    try:
        answer = generate_answer(_question(state), result)
    except Exception as exc:
        answer = "SQL executed successfully. Automatic interpretation was unavailable; inspect the result table."
        errors = _error(state, f"Interpretation error: {exc}")
    return {"sql_result": {**result, "success": True, "answer": answer,
                           "attempts": state.get("sql_attempts", 1)},
            "data": result["rows"], "previous_sql_error": "", "errors": errors,
            "approval_history": audit,
            "execution_path": _path(state, "sql")}

def cancel_sql_node(state):
    rejected = state.get("approval_status") == "rejected"
    answer = ("SQL rejected. The rejected query was not executed." if rejected else
              "Unable to safely prepare, approve or execute this SQL query.")
    error = state.get("previous_sql_error", "")
    errors = state.get("errors", []) + ([error] if error else [])
    if error and not rejected:
        answer += "\n\n" + error
    history = (state.get("history", []) +
               [{"role":"user","content":state["question"][:1000]},
                {"role":"assistant","content":answer[:1500]}])[-6:]
    return {"final_answer": answer, "success": False, "errors": errors,
            "history": history, "execution_path": _path(state, "cancel")}
