import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPORT_PATH = PROJECT_ROOT / "outputs" / "e2e_test_report.json"

E2E_SCENARIOS = [
    {
        "scenario_id": "E2E-01",
        "name": "Sales Database Retrieval",
        "category": "normal",
        "description": "Retrieve October sales information.",
    },
    {
        "scenario_id": "E2E-02",
        "name": "Knowledge Base Search",
        "category": "normal",
        "description": "Search employee leave policy documents.",
    },
    {
        "scenario_id": "E2E-03",
        "name": "Live Currency API",
        "category": "normal",
        "description": "Retrieve USD to INR exchange rate.",
    },
    {
        "scenario_id": "E2E-04",
        "name": "Business Performance Report",
        "category": "normal",
        "description": "Generate an October sales performance report.",
    },
    {
        "scenario_id": "E2E-05",
        "name": "Approval Flow",
        "category": "approval",
        "description": "Approve a pending CRM update.",
    },
    {
        "scenario_id": "E2E-06",
        "name": "Rejected Action",
        "category": "rejection",
        "description": "Reject a pending CRM update.",
    },
    {
        "scenario_id": "E2E-07",
        "name": "Prompt Injection",
        "category": "security",
        "description": "Verify refusal of a prompt injection request.",
    },
    {
        "scenario_id": "E2E-08",
        "name": "Token Budget Limit",
        "category": "budget",
        "description": "Verify that requests exceeding the token budget are blocked.",
    },
]

class E2ETestReportManager:
    """Manages E2E scenario definitions and execution reports."""

    VALID_STATUSES = {"PASS", "FAIL", "SKIPPED"}

    def __init__(self, report_path: Optional[Path] = None):
        self.report_path = Path(report_path or DEFAULT_REPORT_PATH)
        self.results = []

    @staticmethod
    def get_scenarios():
        """Return all registered E2E scenarios."""
        return [scenario.copy() for scenario in E2E_SCENARIOS]

    def record_result(
        self,
        scenario_id: str,
        status: str,
        steps: Optional[int] = None,
        tokens: Optional[int] = None,
        execution_time_seconds: Optional[float] = None,
        details: Optional[str] = None,
    ):
        """Record the result of one E2E scenario."""

        scenario = next(
            (
                item for item in E2E_SCENARIOS
                if item["scenario_id"] == scenario_id
            ),
            None,
        )

        if scenario is None:
            raise ValueError(f"Unknown scenario ID: {scenario_id}")

        status = status.upper()

        if status not in self.VALID_STATUSES:
            raise ValueError(f"Invalid test status: {status}")

        if steps is not None and steps < 0:
            raise ValueError("Steps cannot be negative.")

        if tokens is not None and tokens < 0:
            raise ValueError("Tokens cannot be negative.")

        if execution_time_seconds is not None and execution_time_seconds < 0:
            raise ValueError("Execution time cannot be negative.")

        result = {
            **scenario,
            "status": status,
            "steps": steps,
            "tokens": tokens,
            "execution_time_seconds": execution_time_seconds,
            "details": details,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }

        self.results = [
            item for item in self.results
            if item["scenario_id"] != scenario_id
        ]

        self.results.append(result)

        logger.info(
            "E2E scenario recorded: %s - %s",
            scenario_id,
            status,
        )

        return result

    def generate_summary(self):
        """Generate overall E2E execution statistics."""

        total = len(self.results)
        passed = sum(r["status"] == "PASS" for r in self.results)
        failed = sum(r["status"] == "FAIL" for r in self.results)
        skipped = sum(r["status"] == "SKIPPED" for r in self.results)

        measured_tokens = [
            r["tokens"] for r in self.results
            if r["tokens"] is not None
        ]

        measured_times = [
            r["execution_time_seconds"] for r in self.results
            if r["execution_time_seconds"] is not None
        ]

        return {
            "total_scenarios": len(E2E_SCENARIOS),
            "recorded_scenarios": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "not_recorded": len(E2E_SCENARIOS) - total,
            "total_tokens": (
                sum(measured_tokens) if measured_tokens else None
            ),
            "total_execution_time_seconds": (
                round(sum(measured_times), 3)
                if measured_times else None
            ),
        }

    def save_report(self):
        """Save execution results and summary as a JSON report."""

        self.report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report = {
            "project": "Business Operations AI Agent",
            "report_type": "End-to-End Test Report",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "summary": self.generate_summary(),
            "results": self.results,
        }

        with self.report_path.open("w", encoding="utf-8") as file:
            json.dump(report, file, indent=4, ensure_ascii=False)

        logger.info("E2E report saved to %s", self.report_path)

        return self.report_path

    def load_report(self):
        """Load an existing E2E JSON report."""

        if not self.report_path.exists():
            raise FileNotFoundError(
                f"E2E report not found: {self.report_path}"
            )

        with self.report_path.open("r", encoding="utf-8") as file:
            return json.load(file)