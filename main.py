import json
import logging
import uuid
import time
from pathlib import Path
from datetime import datetime
from app import task1_tools
from app.task2_agent import BusinessOperationsAgent
from app.task3_approval_workflow import (
    save_agent_run,
    request_approval,
)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
LOG_DIR = BASE_DIR / "logs"

OUTPUT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

RESULT_FILE = OUTPUT_DIR / "business_goals_results.json"
LOG_FILE = LOG_DIR / "agent_execution.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

GOALS = [
    "Retrieve October 2026 sales by region and product, then generate a sales summary report. Do not assume any currency symbol.",

    "Find the employee leave policy and draft an email to hr@company.com explaining the leave application process. Do not send the email.",

    "Update customer CUST002 status to Active in the CRM and provide the updated customer record.",

    "Fetch the latest USD to INR exchange rate. Then use generate_report to create a short report containing the currency pair, exchange rate, and rate date.",

    "Retrieve October 2026 sales data for the South region and draft an email to manager@company.com summarizing the sales results. Do not send the email. Do not assume any currency symbol.",
]

def display_tool_details():
    tools = [
        {
            "name": "query_sales_db",
            "description": "Retrieve sales records from PostgreSQL.",
            "risk": task1_tools.QUERY_SALES_DB_RISK,
        },
        {
            "name": "search_knowledge_base",
            "description": "Search company knowledge base using RAG.",
            "risk": task1_tools.SEARCH_KNOWLEDGE_BASE_RISK,
        },
        {
            "name": "draft_email",
            "description": "Draft or mock-send business emails.",
            "risk": task1_tools.DRAFT_EMAIL_RISK,
        },
        {
            "name": "update_crm",
            "description": "Update customer records in mock CRM.",
            "risk": task1_tools.UPDATE_CRM_RISK,
        },
        {
            "name": "generate_report",
            "description": "Generate business summary reports.",
            "risk": task1_tools.GENERATE_REPORT_RISK,
        },
        {
            "name": "fetch_live_data",
            "description": "Fetch live currency exchange rates.",
            "risk": task1_tools.FETCH_LIVE_DATA_RISK,
        },
    ]

    print("\n========== BUSINESS OPERATIONS AI TOOLS ==========")

    for tool in tools:
        print(
            f"{tool['name']:<25} | "
            f"{tool['risk']:<12} | "
            f"{tool['description']}"
        )

    print(f"\nTotal tools: {len(tools)}")

def run_business_goals():
    results = []

    print("\n========== BUSINESS GOALS EXECUTION ==========")

    for number, goal in enumerate(GOALS, start=1):

        run_id = str(uuid.uuid4())
        start_time = time.perf_counter()

        print(f"\n========== GOAL {number} ==========")
        print(goal)
        print("Run ID:", run_id)

        initial_state = {
            "run_id": run_id,
            "user_input": goal,
            "messages": [],
            "steps": [],
            "status": "running",
        }

        try:
            # Save initial agent run.
            save_agent_run(
                run_id,
                goal,
                initial_state,
                status="running",
            )

            # Create a fresh agent for each goal.
            agent = BusinessOperationsAgent()

            # Execute with human approval callback.
            result = agent.run(
                goal,
                run_id=run_id,
                approval_callback=request_approval,
            )

            execution_time = round(
                time.perf_counter() - start_time,
                3,
            )

            final_state = result.get(
                "agent_state",
                initial_state,
            )

            final_status = result.get(
                "status",
                "completed" if result.get("success") else "failed",
            )

            save_agent_run(
                run_id,
                goal,
                final_state,
                status=final_status,
            )

            record = {
                "goal_number": number,
                "run_id": run_id,
                "goal": goal,
                "timestamp": datetime.now().astimezone().isoformat(),
                "status": final_status,
                "success": result.get("success", False),
                "response": result.get("response", ""),
                "steps": result.get("steps", []),
                "tokens_used": result.get("tokens_used", 0),
                "iterations": result.get("iterations", 0),
                "execution_time_seconds": execution_time,
            }

        except Exception as error:

            execution_time = round(
                time.perf_counter() - start_time,
                3,
            )

            logging.exception(
                "Goal %s execution failed | Run ID: %s",
                number,
                run_id,
            )

            record = {
                "goal_number": number,
                "run_id": run_id,
                "goal": goal,
                "timestamp": datetime.now().astimezone().isoformat(),
                "status": "failed",
                "success": False,
                "response": "Agent execution failed.",
                "error": str(error),
                "steps": [],
                "tokens_used": 0,
                "iterations": 0,
                "execution_time_seconds": execution_time,
            }

        results.append(record)

        logging.info(
            "Goal %s | Run ID: %s | Status: %s | "
            "Success: %s | Tokens: %s | Iterations: %s | Time: %s seconds",
            number,
            run_id,
            record["status"],
            record["success"],
            record["tokens_used"],
            record["iterations"],
            record["execution_time_seconds"],
        )

        with open(RESULT_FILE, "w", encoding="utf-8") as file:
            json.dump(
                results,
                file,
                indent=4,
                ensure_ascii=False,
                default=str,
            )

        print("\nStatus:", record["status"])
        print("Success:", record["success"])
        print("Tokens used:", record["tokens_used"])
        print("Iterations:", record["iterations"])
        print(
            "Execution time:",
            record["execution_time_seconds"],
            "seconds",
        )
        print("Response:", record["response"])

    passed = sum(
        1 for item in results
        if item["success"]
    )

    paused = sum(
        1 for item in results
        if item["status"] == "paused"
    )

    failed = sum(
        1 for item in results
        if item["status"] == "failed"
    )

    print("\n========== EXECUTION SUMMARY ==========")
    print(f"Total goals: {len(results)}")
    print(f"Successful goals: {passed}")
    print(f"Pending approval: {paused}")
    print(f"Failed goals: {failed}")

    print(f"\nResults saved to: {RESULT_FILE}")
    print(f"Logs saved to: {LOG_FILE}")

if __name__ == "__main__":
    display_tool_details()
    run_business_goals()