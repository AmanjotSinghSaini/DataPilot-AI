from functools import lru_cache
from pathlib import Path
from threading import RLock
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from database.connection import DB_PATH
from rag.vector_store import COLLECTION_NAME
from graph.state import AgentState
from graph.nodes import supervisor_node, rag_node, general_node, synthesis_node
from graph.hitl import prepare_sql_node, human_approval_node, execute_approved_sql_node, cancel_sql_node
from graph.routing import route_question, route_after_preparation, route_after_approval, route_after_sql

_build_lock = RLock()

@lru_cache(maxsize=1)
def _compile():
    graph = StateGraph(AgentState)
    for name, node in [
        ("supervisor", supervisor_node), ("prepare_sql", prepare_sql_node),
        ("human_approval", human_approval_node), ("execute_sql", execute_approved_sql_node),
        ("cancel", cancel_sql_node), ("rag", rag_node), ("general", general_node),
        ("synthesis", synthesis_node)
    ]:
        graph.add_node(name, node)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", route_question,
                                {x:x for x in ("prepare_sql","rag","general")})
    graph.add_conditional_edges("prepare_sql", route_after_preparation,
                                {x:x for x in ("human_approval","cancel")})
    graph.add_conditional_edges("human_approval", route_after_approval,
                                {x:x for x in ("execute_sql","cancel")})
    graph.add_conditional_edges("execute_sql", route_after_sql,
                                {x:x for x in ("prepare_sql","rag","synthesis","cancel")})
    graph.add_edge("rag", "synthesis")
    graph.add_edge("general", "synthesis")
    graph.add_edge("synthesis", END)
    graph.add_edge("cancel", END)
    return graph.compile(checkpointer=InMemorySaver())

def build_workflow():
    with _build_lock:
        return _compile()

def get_config(thread_id):
    return {"configurable":{"thread_id":thread_id}, "recursion_limit":30}

def run_workflow(question, thread_id="default", require_approval=False,
                 database_path=DB_PATH, collection_name=COLLECTION_NAME):
    app = build_workflow()
    config = get_config(thread_id)
    snapshot = app.get_state(config)
    if snapshot.next:
        raise RuntimeError("Resolve the pending SQL approval before starting another question.")
    db = str(Path(database_path).resolve()) if database_path is not None else None
    old = snapshot.values
    if old and (old.get("database_path") != db or old.get("collection_name") != collection_name):
        raise RuntimeError("Data sources changed. Start a new conversation thread.")
    state = {
        "question":question, "standalone_question":"", "route":"general", "reasoning":"",
        "sql_question":"", "rag_question":"", "database_path":db, "collection_name":collection_name,
        "require_approval":require_approval, "proposed_sql":"", "approved_sql":"",
        "approval_status":"pending", "approval_history":[], "sql_attempts":0,
        "previous_sql_error":"", "sql_result":{}, "rag_result":{}, "final_answer":"",
        "sources":[], "data":[], "execution_path":[], "errors":[], "success":False,
    }
    return app.invoke(state, config=config)

def get_pending_approval(thread_id="default"):
    snapshot = build_workflow().get_state(get_config(thread_id))
    for task in snapshot.tasks:
        for pending in task.interrupts:
            return pending.value
    return None

def resume_workflow(decision, thread_id="default"):
    if get_pending_approval(thread_id) is None:
        raise RuntimeError("No SQL approval is pending.")
    return build_workflow().invoke(Command(resume=decision), config=get_config(thread_id))

if __name__ == "__main__":
    print(build_workflow().get_graph().draw_mermaid())
