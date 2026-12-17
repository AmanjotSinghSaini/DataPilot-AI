def route_question(state):
    route = state.get("route", "general")
    if route in ("sql", "hybrid"):
        return "prepare_sql"
    return route if route == "rag" else "general"

def route_after_preparation(state):
    return "cancel" if state.get("approval_status") == "failed" else "human_approval"

def route_after_approval(state):
    return ("execute_sql" if state.get("approval_status") in ("approved", "edited", "skipped")
            else "cancel")

def route_after_sql(state):
    if not state.get("sql_result", {}).get("success"):
        history = state.get("approval_history", [])
        if history and history[-1].get("action") == "edited":
            return "cancel"
        return "prepare_sql" if state.get("sql_attempts", 0) < 3 else "cancel"
    return "rag" if state.get("route") == "hybrid" else "synthesis"
