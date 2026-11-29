import pytest
from fastapi import HTTPException
from app import task3_approval_workflow as workflow

class FakeCursor:
    def __init__(self, action=None, run_exists=True):
        self.action = action
        self.run_exists = run_exists
        self.query = ""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params=None):
        self.query = query

    def fetchone(self):
        if "FROM pending_actions" in self.query:
            return self.action

        if "FROM agent_runs" in self.query:
            return {"run_id": "run-1"} if self.run_exists else None

        return None

    def fetchall(self):
        return []

class FakeConnection:
    def __init__(self, action=None, run_exists=True):
        self.action = action
        self.run_exists = run_exists

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def close(self):
        pass

    def cursor(self):
        return FakeCursor(self.action, self.run_exists)

def sample_action(status="pending"):
    return {
        "action_id": "action-1",
        "run_id": "run-1",
        "tool_name": "update_crm",
        "action_input": {
            "customer_id": "CUST002",
            "status": "active"
        },
        "status": status,
    }

def test_health_endpoint():
    assert workflow.health() == {"status": "healthy"}

def test_create_pending_action(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection()
    )

    action_id = workflow.create_pending_action(
        "run-1",
        "update_crm",
        {"customer_id": "CUST002", "status": "active"}
    )

    assert isinstance(action_id, str)
    assert len(action_id) > 0

def test_create_pending_action_rejects_unsupported_tool():
    with pytest.raises(ValueError, match="Unsupported approval action"):
        workflow.create_pending_action("run-1", "delete_record", {})

def test_email_send_requires_approval():
    with pytest.raises(ValueError, match="approval is not required"):
        workflow.create_pending_action(
            "run-1", "draft_email", {"send": False}
        )

def test_create_pending_action_invalid_input():
    with pytest.raises(ValueError, match="dictionary"):
        workflow.create_pending_action("run-1", "update_crm", "invalid")

def test_create_pending_action_run_not_found(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(run_exists=False)
    )

    with pytest.raises(ValueError, match="Agent run not found"):
        workflow.create_pending_action(
            "missing-run",
            "update_crm",
            {"customer_id": "CUST001"}
        )

def test_execute_approved_action_success(monkeypatch):
    monkeypatch.setattr(
        workflow.task1_tools,
        "update_crm",
        lambda **kwargs: {"success": True}
    )

    result = workflow.execute_approved_action(
        "update_crm",
        {"customer_id": "CUST001"}
    )

    assert result["success"] is True

def test_execute_approved_action_unsupported():
    with pytest.raises(ValueError, match="Unsupported action"):
        workflow.execute_approved_action("delete_record", {})

def test_continue_agent_run_not_found(monkeypatch):
    monkeypatch.setattr(workflow, "get_agent_run", lambda run_id: None)

    with pytest.raises(ValueError, match="Agent run not found"):
        workflow.continue_agent("missing-run", {"success": True})

def test_request_approval(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "save_agent_run",
        lambda *args: None
    )
    monkeypatch.setattr(
        workflow,
        "create_pending_action",
        lambda *args: "action-123"
    )

    result = workflow.request_approval(
        "run-1",
        "Update CRM",
        {"step": 1},
        "update_crm",
        {"customer_id": "CUST001"}
    )

    assert result == "action-123"

def test_approve_action(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action())
    )
    monkeypatch.setattr(
        workflow,
        "execute_approved_action",
        lambda tool, data: {"success": True}
    )
    monkeypatch.setattr(
        workflow,
        "continue_agent",
        lambda run_id, result: {
            "status": "completed",
            "response": "CRM update completed."
        }
    )

    result = workflow.approve_action(
        "action-1",
        workflow.ApprovalRequest(reviewer="Admin", comment="Approved")
    )

    assert result["action_status"] == "approved"
    assert result["run_status"] == "completed"

def test_approve_already_reviewed_action(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action("approved"))
    )

    with pytest.raises(HTTPException) as exc:
        workflow.approve_action(
            "action-1",
            workflow.ApprovalRequest(reviewer="Admin", comment="Approved")
        )

    assert exc.value.status_code == 409

def test_approve_action_not_found(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(None)
    )

    with pytest.raises(HTTPException) as exc:
        workflow.approve_action(
            "unknown",
            workflow.ApprovalRequest(reviewer="Admin", comment="Approved")
        )

    assert exc.value.status_code == 404

def test_approve_execution_failure(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action())
    )

    def fail_execution(*args, **kwargs):
        raise RuntimeError("Execution failed")

    monkeypatch.setattr(
        workflow,
        "execute_approved_action",
        fail_execution
    )

    result = workflow.approve_action(
        "action-1",
        workflow.ApprovalRequest(reviewer="Admin", comment="Approved")
    )

    assert result["action_status"] == "approved"
    assert result["run_status"] == "action_failed"

def test_reject_action(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action())
    )
    monkeypatch.setattr(
        workflow,
        "continue_agent",
        lambda run_id, result: {
            "status": "completed",
            "response": "Action rejected by reviewer."
        }
    )

    result = workflow.reject_action(
        "action-1",
        workflow.RejectionRequest(
            reviewer="Admin",
            comment="Not approved"
        )
    )

    assert result["action_status"] == "rejected"
    assert result["run_status"] == "completed"

def test_reject_action_not_found(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(None)
    )

    with pytest.raises(HTTPException) as exc:
        workflow.reject_action(
            "unknown-action",
            workflow.RejectionRequest(
                reviewer="Admin",
                comment="Rejected"
            )
        )

    assert exc.value.status_code == 404

def test_reject_already_reviewed_action(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action("rejected"))
    )

    with pytest.raises(HTTPException) as exc:
        workflow.reject_action(
            "action-1",
            workflow.RejectionRequest(
                reviewer="Admin",
                comment="Rejected"
            )
        )

    assert exc.value.status_code == 409

def test_reject_agent_resume_failure(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection(sample_action())
    )

    def fail_resume(*args, **kwargs):
        raise RuntimeError("Resume failed")

    monkeypatch.setattr(workflow, "continue_agent", fail_resume)

    result = workflow.reject_action(
        "action-1",
        workflow.RejectionRequest(
            reviewer="Admin",
            comment="Rejected"
        )
    )

    assert result["action_status"] == "rejected"
    assert result["run_status"] == "action_failed"

def test_list_pending_actions(monkeypatch):
    monkeypatch.setattr(
        workflow,
        "get_db_connection",
        lambda: FakeConnection()
    )

    assert workflow.list_pending_actions() == []

def test_get_run_not_found(monkeypatch):
    monkeypatch.setattr(workflow, "get_agent_run", lambda run_id: None)

    with pytest.raises(HTTPException) as exc:
        workflow.get_run("missing-run")

    assert exc.value.status_code == 404