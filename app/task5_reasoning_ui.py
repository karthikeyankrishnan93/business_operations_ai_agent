import os
import logging
from contextlib import closing
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException

load_dotenv()

logger = logging.getLogger(__name__)

router = APIRouter()

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5434"),
        dbname=os.getenv("DB_NAME", "business_operations"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        cursor_factory=RealDictCursor
    )

@router.get("/runs/{run_id}/steps")
def get_run_steps(run_id: str):
    """Return safe agent execution events from the audit trail."""

    try:
        with closing(get_db_connection()) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        step_id,
                        created_at,
                        event_type,
                        thought AS summary,
                        action,
                        action_input,
                        observation,
                        tokens_used,
                        status
                    FROM agent_steps
                    WHERE run_id = %s
                    ORDER BY step_id ASC
                    """,
                    (run_id,)
                )

                rows = cur.fetchall()

        steps = []

        for row in rows:
            steps.append({
                "step_id": row["step_id"],
                "created_at": (
                    row["created_at"].isoformat()
                    if row["created_at"] else None
                ),
                "event_type": row["event_type"],
                "summary": row["summary"],
                "action": row["action"],
                "action_input": row["action_input"],
                "observation": row["observation"],
                "tokens_used": row["tokens_used"],
                "status": row["status"]
            })

        return {
            "run_id": run_id,
            "total_steps": len(steps),
            "steps": steps
        }

    except psycopg2.Error:
        logger.exception("Unable to retrieve execution timeline")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve execution timeline."
        )