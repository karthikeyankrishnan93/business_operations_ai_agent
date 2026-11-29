import os
import uuid
import logging
from contextlib import closing
import psycopg2
from psycopg2.extras import Json, RealDictCursor
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.task2_agent import BusinessOperationsAgent
from app import task1_tools

load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(title="Business Operations Approval Workflow")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5434"),
        dbname=os.getenv("DB_NAME", "business_operations"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        cursor_factory=RealDictCursor,
    )

def save_agent_run(run_id, user_input, agent_state, status="paused"):
    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agent_runs
                    (run_id, user_input, status, agent_state)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (run_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        agent_state = EXCLUDED.agent_state,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (run_id, user_input, status, Json(agent_state)),
                )

def get_agent_run(run_id):
    with closing(get_db_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM agent_runs WHERE run_id = %s",
                (run_id,),
            )
            return cur.fetchone()

def create_pending_action(run_id, tool_name, action_input):
    if not isinstance(action_input, dict):
        raise ValueError("Action input must be a dictionary.")

    if tool_name == "draft_email":
        if action_input.get("send") is not True:
            raise ValueError("Email sending approval is not required.")
    elif tool_name != "update_crm":
        raise ValueError("Unsupported approval action.")

    action_id = str(uuid.uuid4())

    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT run_id FROM agent_runs WHERE run_id = %s",
                    (run_id,),
                )

                if not cur.fetchone():
                    raise ValueError("Agent run not found.")

                cur.execute(
                    """
                    INSERT INTO pending_actions
                    (action_id, run_id, tool_name, action_input)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (action_id, run_id, tool_name, Json(action_input)),
                )

                cur.execute(
                    """
                    UPDATE agent_runs
                    SET status = 'paused',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE run_id = %s
                    """,
                    (run_id,),
                )

    return action_id

def request_approval(run_id, user_input, state, tool_name, arguments):
    save_agent_run(run_id, user_input, state, "paused")
    return create_pending_action(run_id, tool_name, arguments)

def execute_approved_action(tool_name, action_input):
    tools = {
        "draft_email": task1_tools.draft_email,
        "update_crm": task1_tools.update_crm,
    }

    function = tools.get(tool_name)

    if not function:
        raise ValueError("Unsupported action.")

    return function(**action_input)

def continue_agent(run_id, tool_result):
    run = get_agent_run(run_id)

    if not run:
        raise ValueError("Agent run not found.")

    state = run["agent_state"]
    agent = BusinessOperationsAgent()

    result = agent.resume(
        state,
        tool_result,
        approval_callback=request_approval,
    )

    save_agent_run(
        run_id,
        run["user_input"],
        result["agent_state"],
        result["status"],
    )

    return result

class RunRequest(BaseModel):
    user_input: str = Field(min_length=1, max_length=4000)

class ApprovalRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=150)
    comment: str = Field(default="", max_length=1000)

class RejectionRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=150)
    comment: str = Field(min_length=1, max_length=1000)

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/actions/pending")
def list_pending_actions():
    with closing(get_db_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM pending_actions
                WHERE status = 'pending'
                ORDER BY requested_at
                """
            )
            return cur.fetchall()

@app.get("/runs/{run_id}")
def get_run(run_id: str):
    run = get_agent_run(run_id)

    if not run:
        raise HTTPException(404, "Run not found.")

    return run

@app.post("/runs")
def start_agent_run(request: RunRequest):
    run_id = str(uuid.uuid4())

    save_agent_run(
        run_id,
        request.user_input,
        {},
        "running",
    )

    agent = BusinessOperationsAgent()

    result = agent.run(
        request.user_input,
        run_id=run_id,
        approval_callback=request_approval,
    )

    save_agent_run(
        run_id,
        request.user_input,
        result["agent_state"],
        result["status"],
    )

    return {
    "run_id": run_id,
    "status": result["status"],
    "response": result["response"],
    "action_id": result["action_id"],
    "tokens_used": result["tokens_used"],
    "input_tokens": result["input_tokens"],
    "output_tokens": result["output_tokens"],
    "execution_cost_usd": result["execution_cost_usd"],
    "execution_cost_inr": result["execution_cost_inr"],
    }

@app.post("/actions/{action_id}/approve")
def approve_action(action_id: str, request: ApprovalRequest):
    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM pending_actions
                    WHERE action_id = %s FOR UPDATE
                    """,
                    (action_id,),
                )

                action = cur.fetchone()

                if not action:
                    raise HTTPException(404, "Action not found.")

                if action["status"] != "pending":
                    raise HTTPException(409, "Action already reviewed.")

                cur.execute(
                    """
                    UPDATE pending_actions
                    SET status = 'approved',
                        reviewer = %s,
                        review_comment = %s,
                        reviewed_at = CURRENT_TIMESTAMP
                    WHERE action_id = %s
                    """,
                    (request.reviewer, request.comment, action_id),
                )

    try:
        tool_result = execute_approved_action(
            action["tool_name"],
            action["action_input"],
        )

        if not isinstance(tool_result, dict):
            tool_result = {"success": True, "data": tool_result}

        result = continue_agent(action["run_id"], tool_result)

    except Exception:
        logger.exception("Approval execution or agent resume failed")

        tool_result = {
            "success": False,
            "error": "Approved action or agent resume failed.",
        }

        result = None

    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE pending_actions
                    SET action_result = %s
                    WHERE action_id = %s
                    """,
                    (Json(tool_result), action_id),
                )

                if result is None:
                    cur.execute(
                        """
                        UPDATE agent_runs
                        SET status = 'action_failed',
                            updated_at = CURRENT_TIMESTAMP
                        WHERE run_id = %s
                        """,
                        (action["run_id"],),
                    )

    return {
        "action_id": action_id,
        "action_status": "approved",
        "run_status": result["status"] if result else "action_failed",
        "response": result["response"] if result else "Action execution failed.",
    }

@app.post("/actions/{action_id}/reject")
def reject_action(action_id: str, request: RejectionRequest):
    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM pending_actions
                    WHERE action_id = %s FOR UPDATE
                    """,
                    (action_id,),
                )

                action = cur.fetchone()

                if not action:
                    raise HTTPException(404, "Action not found.")

                if action["status"] != "pending":
                    raise HTTPException(409, "Action already reviewed.")

                cur.execute(
                    """
                    UPDATE pending_actions
                    SET status = 'rejected',
                        reviewer = %s,
                        review_comment = %s,
                        reviewed_at = CURRENT_TIMESTAMP
                    WHERE action_id = %s
                    """,
                    (request.reviewer, request.comment, action_id),
                )

    rejection = {
        "success": False,
        "error": "Action rejected by the reviewer.",
        "reviewer": request.reviewer,
        "comment": request.comment,
    }

    try:
        result = continue_agent(action["run_id"], rejection)
        run_status = result["status"]
        response = result["response"]

    except Exception:
        logger.exception("Agent resume after rejection failed")
        run_status = "action_failed"
        response = "Action was rejected. Agent resume failed."

    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE pending_actions
                    SET action_result = %s
                    WHERE action_id = %s
                    """,
                    (Json(rejection), action_id),
                )

                if run_status == "action_failed":
                    cur.execute(
                        """
                        UPDATE agent_runs
                        SET status = 'action_failed',
                            updated_at = CURRENT_TIMESTAMP
                        WHERE run_id = %s
                        """,
                        (action["run_id"],),
                    )

    return {
        "action_id": action_id,
        "action_status": "rejected",
        "run_status": run_status,
        "response": response,
    }