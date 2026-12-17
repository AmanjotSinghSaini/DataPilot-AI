from typing import Any, Literal, TypedDict

class AgentState(TypedDict, total=False):
    question: str
    standalone_question: str
    route: Literal["sql", "rag", "hybrid", "general"]
    reasoning: str
    sql_question: str
    rag_question: str
    database_path: str | None
    collection_name: str | None
    require_approval: bool
    proposed_sql: str
    approved_sql: str
    approval_status: str
    approval_history: list[dict]
    sql_attempts: int
    previous_sql_error: str
    sql_result: dict[str, Any]
    rag_result: dict[str, Any]
    final_answer: str
    sources: list[dict]
    data: list[dict]
    history: list[dict]
    execution_path: list[str]
    errors: list[str]
    success: bool
