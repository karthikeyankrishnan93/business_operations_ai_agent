import os
import re
import logging
from contextlib import closing
import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5434"),
        dbname=os.getenv("DB_NAME", "business_operations"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD")
    )

def redact_sensitive_data(value):
    sensitive_keys = {
        "password",
        "secret",
        "secretkey",
        "apikey",
        "accesstoken",
        "refreshtoken",
        "authorization",
        "bearertoken",
        "phone",
        "mobile",
        "email",
        "aadhaar",
        "ssn",
        "pan",
        "dob",
        "dateofbirth",
        "address",
        "customername",
        "fullname",
        "firstname",
        "lastname",
        "accountnumber",
        "bankaccount",
        "cardnumber",
        "cvv"
    }

    if isinstance(value, dict):
        safe_data = {}

        for key, item in value.items():
            normalized_key = re.sub(
                r"[^a-z0-9]",
                "",
                str(key).lower()
            )

            if normalized_key in sensitive_keys:
                safe_data[key] = "[REDACTED]"
            else:
                safe_data[key] = redact_sensitive_data(item)

        return safe_data

    if isinstance(value, list):
        return [
            redact_sensitive_data(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return tuple(
            redact_sensitive_data(item)
            for item in value
        )

    if isinstance(value, str):

        value = re.sub(
            r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
            "[REDACTED_EMAIL]",
            value
        )

        phone_pattern = (
            r"(?<![A-Za-z0-9])"
            r"\+?\d[\d\s().-]{8,}\d"
            r"(?![A-Za-z0-9])"
        )

        def mask_phone(match):
            digits = re.sub(r"\D", "", match.group())

            if 10 <= len(digits) <= 15:
                return "[REDACTED_PHONE]"

            return match.group()

        value = re.sub(
            phone_pattern,
            mask_phone,
            value
        )

        value = re.sub(
            r"(?i)\b(api[_-]?key|password|secret|"
            r"access[_-]?token|refresh[_-]?token|"
            r"client[_-]?secret|authorization)"
            r"\s*[:=]\s*[^\s,;]+",
            r"\1=[REDACTED]",
            value
        )

        value = re.sub(
            r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+",
            "Bearer [REDACTED]",
            value
        )

    return value

def log_agent_step(
    run_id,
    event_type,
    summary,
    action=None,
    action_input=None,
    observation=None,
    tokens_used=0,
    status="completed"
):
    if not run_id:
        return

    safe_input = redact_sensitive_data(
        action_input if action_input is not None else {}
    )

    safe_observation = redact_sensitive_data(
        observation if observation is not None else {}
    )

    safe_summary = redact_sensitive_data(summary)

    try:
        safe_tokens = max(0, int(tokens_used or 0))
    except (TypeError, ValueError):
        safe_tokens = 0

    with closing(get_db_connection()) as conn:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agent_steps (
                        run_id,
                        event_type,
                        thought,
                        action,
                        action_input,
                        observation,
                        tokens_used,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        event_type,
                        safe_summary,
                        action,
                        Json(safe_input),
                        Json(safe_observation),
                        safe_tokens,
                        status
                    )
                )

    logger.info(
        "Audit event recorded | Run: %s | Event: %s | Status: %s",
        run_id,
        event_type,
        status
    )