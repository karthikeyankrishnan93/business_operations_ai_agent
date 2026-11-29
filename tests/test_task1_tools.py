import pytest
import psycopg2
from types import SimpleNamespace
from app import task1_tools

class FakeCursor:
    def __init__(self):
        self.rows = []
        self.query = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params):
        self.query = query
        self.params = params

    def fetchall(self):
        return self.rows

class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.closed = False

    def cursor(self, cursor_factory=None):
        return self.fake_cursor

    def close(self):
        self.closed = True

def test_query_sales_db_success(monkeypatch):
    cursor = FakeCursor()
    cursor.rows = [{
        "region": "South",
        "product": "Laptop",
        "total_sales": 75000,
        "transaction_count": 1
    }]

    connection = FakeConnection(cursor)

    monkeypatch.setattr(
        task1_tools.psycopg2,
        "connect",
        lambda **kwargs: connection
    )

    result = task1_tools.query_sales_db(
        "2026-10-01", "2026-10-31", "South"
    )

    assert result["success"] is True
    assert result["count"] == 1
    assert result["data"][0]["region"] == "South"
    assert result["data"][0]["total_sales"] == 75000.0
    assert "SELECT" in cursor.query
    assert cursor.params == (
        task1_tools.date(2026, 10, 1),
        task1_tools.date(2026, 10, 31),
        "South"
    )
    assert connection.closed is True

def test_query_sales_db_invalid_date():
    result = task1_tools.query_sales_db("invalid-date", "2026-10-31")

    assert result["success"] is False
    assert "Invalid date" in result["error"]

def test_query_sales_db_start_date_after_end_date():
    result = task1_tools.query_sales_db("2026-10-31", "2026-10-01")

    assert result["success"] is False
    assert "Start date cannot be after end date" in result["error"]

def test_query_sales_db_database_error(monkeypatch):
    def raise_database_error(**kwargs):
        raise psycopg2.OperationalError("Database unavailable")

    monkeypatch.setattr(
        task1_tools.psycopg2,
        "connect",
        raise_database_error
    )

    result = task1_tools.query_sales_db("2026-10-01", "2026-10-31")

    assert result["success"] is False
    assert result["error"] == "Unable to retrieve sales data."

class FakeVector:
    def tolist(self):
        return [0.1, 0.2, 0.3]

class FakeModel:
    def get_sentence_embedding_dimension(self):
        return 3

    def encode(self, texts, normalize_embeddings=True):
        if isinstance(texts, str):
            return FakeVector()
        return [FakeVector() for _ in texts]

class FakeQdrant:
    def __init__(self, exists=False):
        self.exists = exists
        self.points = []

    def collection_exists(self, name):
        return self.exists

    def create_collection(self, **kwargs):
        self.exists = True

    def upsert(self, collection_name, points, wait=True):
        self.points = points

    def query_points(self, **kwargs):
        point = SimpleNamespace(
            payload={
                "source": "01_employee_leave_policy.txt",
                "content": "Employees can apply for leave."
            },
            score=0.95
        )
        return SimpleNamespace(points=[point])

def test_index_knowledge_base_success(monkeypatch, tmp_path):
    policy = tmp_path / "leave_policy.txt"
    policy.write_text(
        "Leave policy details.\n\nEmployees can apply for leave.",
        encoding="utf-8"
    )

    client = FakeQdrant()

    monkeypatch.setattr(task1_tools, "KNOWLEDGE_PATH", tmp_path)
    monkeypatch.setattr(task1_tools, "get_model", lambda: FakeModel())
    monkeypatch.setattr(task1_tools, "get_qdrant", lambda: client)

    result = task1_tools.index_knowledge_base()

    assert result["success"] is True
    assert result["indexed_chunks"] == 2
    assert len(client.points) == 2

def test_index_knowledge_base_no_documents(monkeypatch, tmp_path):
    monkeypatch.setattr(task1_tools, "KNOWLEDGE_PATH", tmp_path)

    result = task1_tools.index_knowledge_base()

    assert result["success"] is False
    assert "No knowledge base documents found" in result["error"]

def test_search_knowledge_base_success(monkeypatch):
    monkeypatch.setattr(
        task1_tools, "get_qdrant", lambda: FakeQdrant(exists=True)
    )
    monkeypatch.setattr(task1_tools, "get_model", lambda: FakeModel())

    result = task1_tools.search_knowledge_base("What is the leave policy?")

    assert result["success"] is True
    assert result["count"] == 1
    assert result["results"][0]["source"] == "01_employee_leave_policy.txt"
    assert result["results"][0]["relevance_score"] == 0.95

def test_search_knowledge_base_empty_query():
    result = task1_tools.search_knowledge_base("")

    assert result["success"] is False
    assert "Query cannot be empty" in result["error"]

def test_search_knowledge_base_invalid_top_k():
    result = task1_tools.search_knowledge_base("Leave policy", top_k=20)

    assert result["success"] is False
    assert "top_k must be between 1 and 10" in result["error"]

def test_search_knowledge_base_not_indexed(monkeypatch):
    monkeypatch.setattr(
        task1_tools, "get_qdrant", lambda: FakeQdrant(exists=False)
    )

    result = task1_tools.search_knowledge_base("Leave policy")

    assert result["success"] is False
    assert "Knowledge base is not indexed" in result["error"]

def test_draft_email_success():
    result = task1_tools.draft_email(
        "manager@example.com",
        "Sales Report",
        "Please find the sales report attached."
    )

    assert result["success"] is True
    assert result["status"] == "drafted"
    assert result["email"]["recipient"] == "manager@example.com"

def test_draft_email_mock_send():
    result = task1_tools.draft_email(
        "manager@example.com",
        "Sales Report",
        "Please review the report.",
        send=True
    )

    assert result["success"] is True
    assert result["status"] == "mock_sent"

def test_draft_email_invalid_recipient():
    result = task1_tools.draft_email(
        "invalid-email",
        "Test",
        "Test message"
    )

    assert result["success"] is False
    assert "Invalid email recipient" in result["error"]

def test_draft_email_empty_body():
    result = task1_tools.draft_email(
        "manager@example.com",
        "Test",
        ""
    )

    assert result["success"] is False
    assert "Email body cannot be empty" in result["error"]

def test_update_crm_success():
    task1_tools.MOCK_CRM_RECORDS["CUST001"]["status"] = "Active"

    result = task1_tools.update_crm(
        "CUST001",
        {"status": "Follow-up"}
    )

    assert result["success"] is True
    assert result["updated_record"]["status"] == "Follow-up"

def test_update_crm_customer_not_found():
    result = task1_tools.update_crm(
        "UNKNOWN",
        {"status": "Active"}
    )

    assert result["success"] is False
    assert result["error"] == "Customer not found."

def test_update_crm_invalid_field():
    result = task1_tools.update_crm(
        "CUST001",
        {"password": "12345"}
    )

    assert result["success"] is False
    assert "Invalid CRM update fields" in result["error"]

def test_update_crm_empty_updates():
    result = task1_tools.update_crm("CUST001", {})

    assert result["success"] is False
    assert "Updates cannot be empty" in result["error"]

def test_generate_report_success():
    data = [
        {"region": "South", "total_sales": 75000},
        {"region": "North", "total_sales": 80000}
    ]

    result = task1_tools.generate_report("Monthly Sales", data)

    assert result["success"] is True
    assert result["report"]["total_records"] == 2
    assert result["report"]["total_sales"] == 155000.0

def test_generate_report_empty_title():
    result = task1_tools.generate_report("", [{"total_sales": 1000}])

    assert result["success"] is False
    assert "Report title cannot be empty" in result["error"]

def test_generate_report_empty_data():
    result = task1_tools.generate_report("Monthly Sales", [])

    assert result["success"] is False
    assert "Report data cannot be empty" in result["error"]

def test_fetch_live_data_success(mocker):
    mock_response = mocker.Mock()
    mock_response.json.return_value = {
        "base": "USD",
        "quote": "INR",
        "rate": 88.5,
        "date": "2026-11-26"
    }
    mock_response.raise_for_status.return_value = None

    mocker.patch("app.task1_tools.requests.get", return_value=mock_response)

    result = task1_tools.fetch_live_data("USD", "INR")

    assert result["success"] is True
    assert result["base"] == "USD"
    assert result["target"] == "INR"
    assert result["rate"] == 88.5

def test_fetch_live_data_empty_currency():
    result = task1_tools.fetch_live_data("", "INR")

    assert result["success"] is False
    assert "cannot be empty" in result["error"]

def test_fetch_live_data_invalid_currency():
    result = task1_tools.fetch_live_data("US", "INR")

    assert result["success"] is False
    assert "3 letters" in result["error"]

def test_fetch_live_data_api_error(mocker):
    mocker.patch(
        "app.task1_tools.requests.get",
        side_effect=task1_tools.requests.RequestException("API error")
    )

    result = task1_tools.fetch_live_data("USD", "INR")

    assert result["success"] is False
    assert "Unable to fetch" in result["error"]