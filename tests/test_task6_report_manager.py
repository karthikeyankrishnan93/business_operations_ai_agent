import json
import pytest
from app.task6_e2e_testing import E2ETestReportManager, E2E_SCENARIOS

@pytest.fixture
def report_manager(tmp_path):
    report_path = tmp_path / "e2e_test_report.json"
    return E2ETestReportManager(report_path=report_path)

def test_get_scenarios_returns_eight_scenarios(report_manager):
    scenarios = report_manager.get_scenarios()

    assert len(scenarios) == 8
    assert scenarios[0]["scenario_id"] == "E2E-01"

def test_get_scenarios_returns_independent_data(report_manager):
    scenarios = report_manager.get_scenarios()
    scenarios[0]["name"] = "Modified"

    assert E2E_SCENARIOS[0]["name"] != "Modified"

def test_record_pass_result(report_manager):
    result = report_manager.record_result(
        scenario_id="E2E-01",
        status="PASS",
        steps=3,
        tokens=3319,
        execution_time_seconds=2.5,
        details="Sales retrieval completed.",
    )

    assert result["status"] == "PASS"
    assert result["tokens"] == 3319
    assert len(report_manager.results) == 1

def test_record_result_rejects_unknown_scenario(report_manager):
    with pytest.raises(ValueError, match="Unknown scenario"):
        report_manager.record_result("E2E-99", "PASS")

@pytest.mark.parametrize("status", ["INVALID", "UNKNOWN"])
def test_record_result_rejects_invalid_status(report_manager, status):
    with pytest.raises(ValueError, match="Invalid test status"):
        report_manager.record_result("E2E-01", status)

@pytest.mark.parametrize(
    "kwargs",
    [
        {"steps": -1},
        {"tokens": -1},
        {"execution_time_seconds": -1.0},
    ],
)
def test_record_result_rejects_negative_metrics(report_manager, kwargs):
    with pytest.raises(ValueError):
        report_manager.record_result(
            scenario_id="E2E-01",
            status="PASS",
            **kwargs,
        )

def test_record_result_replaces_previous_scenario_result(report_manager):
    report_manager.record_result("E2E-01", "FAIL")
    report_manager.record_result("E2E-01", "PASS")

    assert len(report_manager.results) == 1
    assert report_manager.results[0]["status"] == "PASS"

def test_generate_summary(report_manager):
    report_manager.record_result(
        "E2E-01", "PASS", tokens=100, execution_time_seconds=2.0
    )
    report_manager.record_result(
        "E2E-02", "FAIL", tokens=50, execution_time_seconds=1.5
    )
    report_manager.record_result("E2E-03", "SKIPPED")

    summary = report_manager.generate_summary()

    assert summary["total_scenarios"] == 8
    assert summary["recorded_scenarios"] == 3
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["skipped"] == 1
    assert summary["not_recorded"] == 5
    assert summary["total_tokens"] == 150
    assert summary["total_execution_time_seconds"] == 3.5

def test_save_report_creates_json_file(report_manager):
    report_manager.record_result("E2E-01", "PASS", tokens=100)

    report_path = report_manager.save_report()

    assert report_path.exists()

    with report_path.open(encoding="utf-8") as file:
        report = json.load(file)

    assert report["project"] == "Business Operations AI Agent"
    assert report["summary"]["passed"] == 1
    assert len(report["results"]) == 1

def test_load_report(report_manager):
    report_manager.record_result("E2E-01", "PASS", tokens=100)
    report_manager.save_report()

    report = report_manager.load_report()

    assert report["results"][0]["scenario_id"] == "E2E-01"

def test_load_report_file_not_found(report_manager):
    with pytest.raises(FileNotFoundError):
        report_manager.load_report()