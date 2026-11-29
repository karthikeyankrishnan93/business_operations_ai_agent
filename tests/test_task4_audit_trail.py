import pytest
from unittest.mock import MagicMock, patch
from app.task4_audit_trail import (
    redact_sensitive_data,
    log_agent_step,
)

def test_redact_sensitive_keys():
    data = {
        "email": "test@gmail.com",
        "password": "secret123",
        "customer_id": "CUST001",
    }

    result = redact_sensitive_data(data)

    assert result["email"] == "[REDACTED]"
    assert result["password"] == "[REDACTED]"
    assert result["customer_id"] == "CUST001"

def test_redact_email_and_phone():
    text = "Contact test@gmail.com or call 9876543210"

    result = redact_sensitive_data(text)

    assert "test@gmail.com" not in result
    assert "9876543210" not in result

def test_redact_nested_data():
    data = {
        "customer": {
            "mobile": "9876543210",
            "status": "active",
        }
    }

    result = redact_sensitive_data(data)

    assert result["customer"]["mobile"] == "[REDACTED]"
    assert result["customer"]["status"] == "active"

def test_log_agent_step_without_run_id():
    with patch(
        "app.task4_audit_trail.get_db_connection"
    ) as mock_connection:
        log_agent_step(
            run_id=None,
            event_type="agent_step",
            summary="Test event",
        )

        mock_connection.assert_not_called()

def test_log_agent_step_saves_to_database():
    mock_connection = MagicMock()
    mock_cursor = MagicMock()

    mock_connection.cursor.return_value.__enter__.return_value = (
        mock_cursor
    )

    with patch(
        "app.task4_audit_trail.get_db_connection",
        return_value=mock_connection,
    ):
        log_agent_step(
            run_id="test-run-001",
            event_type="agent_step",
            summary="Agent executed a test step",
            action="query_sales_db",
            action_input={"query": "sales"},
            observation={"result": "success"},
            tokens_used=100,
            status="completed",
        )

    mock_cursor.execute.assert_called_once()
    mock_connection.close.assert_called_once()