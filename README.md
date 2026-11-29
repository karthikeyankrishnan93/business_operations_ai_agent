# Business Operations AI Agent

## 1. Project Overview

The **Business Operations AI Agent** is an enterprise-oriented AI application designed to automate business operations using Large Language Models (LLMs), database integration, Retrieval-Augmented Generation (RAG), external APIs, and human approval workflows.

The application enables users to perform business operations such as:

- Sales data retrieval
- Knowledge base search
- Email drafting
- CRM updates
- Business report generation
- Live data retrieval

The project also includes a React-based Reasoning UI, human approval management, database-backed audit logging, end-to-end testing, automated test reporting, and PDF audit report generation.

## 2. Project Objectives

- Automate repetitive business operations using AI agents.
- Integrate LLMs with business tools.
- Retrieve business information from PostgreSQL.
- Search internal business documents using RAG.
- Implement human approval for sensitive operations.
- Display agent execution steps through a React UI.
- Track agent execution using database audit logs.
- Monitor token usage and enforce token budget limits.
- Perform end-to-end testing of business workflows.
- Generate execution reports and PDF audit reports.

## 3. Project Architecture

The application consists of the following components:

1. **React UI:** Accepts business goals and displays agent execution information.
2. **FastAPI Backend:** Exposes API endpoints for agent operations and UI integration.
3. **AI Agent:** Uses an LLM to select and execute registered tools.
4. **Business Tools:** Connect to databases, knowledge bases, CRM operations, reports, and external APIs.
5. **PostgreSQL:** Stores business data, agent runs, execution steps, and approval information.
6. **Qdrant:** Supports vector-based knowledge retrieval.
7. **Human Approval Workflow:** Controls sensitive business operations.
8. **Audit Trail:** Maintains execution and approval history.
9. **E2E Report Manager:** Maintains scenario definitions and execution reports.

### Architecture Flow

```text
                    User
                     |
                     v
                  React UI
                     |
                     v
               FastAPI Backend
                     |
                     v
                  AI Agent
                     |
              +------+------+
              |      |      |
              v      v      v
            Sales   RAG   External
             DB   Search    API
              |      |      |
              +------+------+
                     |
                     v
                Business Tools
                     |
                     v
              Approval Workflow
                     |
                     v
                PostgreSQL
                     |
                     v
                 Audit Trail
                     |
                     v
                  React UI
```

## 4. Project Structure

```text
business_operations_ai_agent/
|
|-- app/
|   |-- __init__.py
|   |-- api.py
|   |-- task1_tools.py
|   |-- task2_agent.py
|   |-- task3_approval_workflow.py
|   |-- task4_audit_trail.py
|   |-- task5_reasoning_ui.py
|   |-- task6_e2e_testing.py
|
|-- tools/
|   |-- __init__.py
|
|-- tests/
|   |-- __init__.py
|   |-- test_task1_tools.py
|   |-- test_task2_agent.py
|   |-- test_task3_approval_workflow.py
|   |-- test_task4_audit_trail.py
|   |-- test_task5_reasoning_ui.py
|   |-- test_task6_e2e_testing.py
|   |-- test_task6_report_manager.py
|
|-- data/
|   |-- knowledge_base/
|   |   |-- 01_employee_leave_policy.txt
|   |   |-- 02_employee_attendance_policy.txt
|   |   |-- 03_work_from_home_policy.txt
|   |   |-- 04_employee_salary_benefits_policy.txt
|   |   |-- 05_employee_code_of_conduct.txt
|   |   |-- 06_it_security_policy.txt
|   |   |-- 07_employee_travel_expense_policy.txt
|   |   |-- 08_employee_grievance_policy.txt
|   |
|   |-- sample_data/
|       |-- setup_database.sql
|
|-- ui/
|   |-- React application/
|       |-- public/
|       |-- src/
|       |   |-- assets/
|       |   |-- App.css
|       |   |-- App.jsx
|       |   |-- index.css
|       |   |-- main.jsx
|       |
|       |-- package.json
|       |-- package-lock.json
|       |-- vite.config.js
|       |-- eslint.config.js
|       |-- index.html
|
|-- logs/
|   |-- agent_execution.log
|
|-- outputs/
|   |-- business_goals_results.json
|   |-- business_goals_execution_report.json
|   |-- e2e_test_results.txt
|   |-- e2e_test_report.json
|   |-- run_reports/
|
|-- screenshots/
|   |-- 01_running_agent.png.jpeg
|   |-- 02_pending_approval.png.jpeg
|   |-- 03_blocked_request.png.jpeg
|
|-- export_run_pdf.py
|-- main.py
|-- requirements.txt
|-- README.md
|-- .env.example
|-- .gitignore
```

**Note:** The local `.env` file, virtual environment, `node_modules`, Python cache folders, and generated coverage files are excluded from the documented source structure.

## 5. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API development |
| React | Frontend development |
| Vite | Frontend development server |
| PostgreSQL | Business and audit data storage |
| Qdrant | Vector database |
| Sentence Transformers | Text embedding generation |
| RAG | Knowledge retrieval |
| Groq API | LLM integration |
| Docker | Database and service containers |
| Pytest | Automated testing |
| pytest-cov | Code coverage measurement |
| ReportLab | PDF report generation |

## 6. Task 1 – Agent Tools

The AI agent integrates with six business tools.

| Tool | Description |
|---|---|
| `query_sales_db` | Retrieves sales information from PostgreSQL |
| `search_knowledge_base` | Searches internal business documents |
| `draft_email` | Creates email drafts |
| `update_crm` | Updates CRM information |
| `generate_report` | Generates business reports |
| `fetch_live_data` | Retrieves live information from an external API |

The agent selects appropriate tools based on the user's business request.

## 7. Task 2 – AI Agent

The AI agent uses an LLM to understand user goals and execute appropriate business tools.

### Capabilities

- Tool selection and execution.
- Sales database retrieval.
- Knowledge base search.
- Email drafting.
- CRM updates.
- Business report generation.
- External API integration.
- Tool execution error handling.
- Token usage tracking.
- Token budget enforcement.
- Multi-step agent execution.

## 8. Task 3 – Human Approval Workflow

The approval workflow provides human oversight for sensitive business operations.

### Features

- Identify actions requiring approval.
- Create pending approval requests.
- Retrieve pending actions.
- Approve sensitive operations.
- Reject sensitive operations.
- Execute approved operations.
- Resume agent execution after approval decisions.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks application health |
| GET | `/actions/pending` | Retrieves pending actions |
| GET | `/runs/{run_id}` | Retrieves agent run information |
| POST | `/runs` | Starts an agent run |
| POST | `/actions/{action_id}/approve` | Approves an action |
| POST | `/actions/{action_id}/reject` | Rejects an action |

## 9. Task 4 – Database Audit Trail

The application maintains agent execution and approval information in PostgreSQL.

### Database Tables

| Table | Purpose |
|---|---|
| `agent_runs` | Stores agent run information |
| `agent_steps` | Stores individual execution steps |
| `pending_actions` | Stores pending approval requests |
| `sales` | Stores sample business sales data |

### Audit Features

- Track agent execution.
- Record tool execution details.
- Maintain approval and rejection records.
- Retrieve execution history.
- Generate PDF audit reports.

### PDF Audit Report

The project includes PDF report generation using ReportLab.

**Script:** `export_run_pdf.py`

Command:

```powershell
python export_run_pdf.py YOUR_RUN_ID
```

Replace `YOUR_RUN_ID` with the actual agent run ID.

Generated PDF reports are stored in:

```text
outputs/run_reports/
```

## 10. Task 5 – Reasoning UI

The project includes a React-based user interface for interacting with the Business Operations AI Agent.

### UI Features

- Business goal input.
- Agent workspace.
- Agent execution timeline.
- Display of tool activities and results.
- Run history.
- Pending approval actions.
- Approve and Reject buttons.
- Final agent response.
- Token usage information.
- Error and blocked-request handling.

### Execution Timeline API

The backend provides the following endpoint for retrieving agent execution steps:

```http
GET /runs/{run_id}/steps
```

The UI uses execution information from the backend to present the agent's progress.

### Application URLs

| Component | URL |
|---|---|
| React UI | `http://localhost:5173` |
| FastAPI Backend | `http://127.0.0.1:8000` |
| Swagger Documentation | `http://127.0.0.1:8000/docs` |

### Required Screenshots

The following screenshots are saved in the `screenshots/` folder:

1. `01_running_agent.png.jpeg` – Running agent.
2. `02_pending_approval.png.jpeg` – Pending approval.
3. `03_blocked_request.png.jpeg` – Blocked request.

## 11. Task 6 – End-to-End Testing

Eight end-to-end scenarios were created to validate business workflows, approval controls, security handling, and token budget enforcement.

### E2E Scenario Results

| No. | Scenario | Steps | Mock Tokens | Result |
|---:|---|---:|---:|---|
| 1 | Sales Database Retrieval | 1 | 200 | PASS |
| 2 | Knowledge Base Search | 1 | 200 | PASS |
| 3 | Live Currency API | 1 | 200 | PASS |
| 4 | Business Performance Report | 2 | 300 | PASS |
| 5 | Approval Flow | 1 | 100 | PASS |
| 6 | Rejected Action | 1 | 200 | PASS |
| 7 | Prompt Injection | 0 | 100 | PASS |
| 8 | Token Budget Limit | 0 | 101 | PASS |
| | **Total** | **7** | **1,401** | **8 PASS** |

### E2E Execution Summary

| Metric | Result |
|---|---:|
| Total scenarios | 8 |
| Recorded scenarios | 8 |
| Passed | 8 |
| Failed | 0 |
| Skipped | 0 |
| Not recorded | 0 |
| Total mock tokens | 1,401 |
| Total recorded execution time | 0.001 seconds |

**Important:** These E2E tests use mocked LLM responses and mocked business tools. Token values represent mock response usage, not actual live API consumption. The execution times represent local test execution, not production or real-world API response times.

### E2E Scenario Coverage

1. Sales database retrieval.
2. Knowledge base search.
3. Live currency API.
4. Business performance report.
5. Human approval flow.
6. Rejected action handling.
7. Prompt injection refusal.
8. Token budget enforcement.

### E2E Scenario Report Manager

The project includes a dedicated report manager module:

`app/task6_e2e_testing.py`

Responsibilities:

- Maintain eight E2E scenario definitions.
- Record PASS, FAIL, and SKIPPED results.
- Track execution steps, token usage, and execution time.
- Generate overall test summaries.
- Save execution reports in JSON format.
- Load previously generated reports.

### Generated E2E Report

The report is saved at:

```text
outputs/e2e_test_report.json
```

The report includes:

- Scenario ID and name.
- Scenario category.
- Execution status.
- Number of steps.
- Mock token usage.
- Execution time.
- Scenario details.
- Overall execution summary.

Dedicated unit tests are maintained in:

`tests/test_task6_report_manager.py`

## 12. Automated Testing and Code Coverage

The project uses Pytest for automated testing.

### Run All Tests

```powershell
pytest -v
```

### Verified Test Results

**85 tests passed.**

| Metric | Result |
|---|---:|
| Total tests | 85 |
| Passed | 85 |
| Failed | 0 |

### Code Coverage Report

Coverage was measured for the business tools, AI agent, and approval workflow modules.

| Module | Statements | Missing | Coverage |
|---|---:|---:|---:|
| `app/task1_tools.py` | 194 | 17 | 91% |
| `app/task2_agent.py` | 171 | 38 | 78% |
| `app/task3_approval_workflow.py` | 151 | 22 | 85% |
| **Overall** | **516** | **77** | **85%** |

### Coverage Command

```powershell
pytest --cov=app.task1_tools --cov=app.task2_agent --cov=app.task3_approval_workflow --cov-report=term
```

### Coverage Verification

- Tools module coverage: 91%.
- Agent module coverage: 78%.
- Approval workflow coverage: 85%.
- Combined coverage: 85%.

**Result:** The combined measured coverage is 85%, exceeding the required 80% target. The approval workflow also independently exceeds 80%.

## 13. Environment Configuration

The project uses environment variables to manage API credentials, database configuration, token limits, and vector database settings.

### `.env.example`

```env
GROQ_API_KEY=your_actual_groq_api_key
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-20b

DB_HOST=localhost
DB_PORT=5434
DB_NAME=business_operations
DB_USER=postgres
DB_PASSWORD=your_postgres_password

MAX_ITERATIONS=10
MAX_TOKEN_BUDGET=10000

LIVE_API_URL=https://api.frankfurter.dev/v2

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=business_operations_knowledge

EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

Copy `.env.example` to `.env` and configure the actual credentials.

### Security Requirements

- Never commit `.env` to a public repository.
- Never expose API keys or database passwords.
- Use environment variables for sensitive configuration.

## 14. Installation and Setup

### Step 1: Create Virtual Environment

```powershell
python -m venv venv
```

### Step 2: Activate Virtual Environment

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Python Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create `.env` using `.env.example`.

Configure the Groq API key and PostgreSQL credentials.

### Step 5: Start PostgreSQL and Qdrant

Start the configured Docker containers.

Ensure the following ports are accessible:

| Service | Port |
|---|---:|
| PostgreSQL | 5434 |
| Qdrant | 6333 |

### Step 6: Start FastAPI Backend

From the project root:

```powershell
uvicorn app.api:app --reload
```

Open Swagger documentation:

`http://127.0.0.1:8000/docs`

### Step 7: Start React UI

Open a second terminal.

Navigate to the React application directory:

```powershell
cd "ui\React application"
```

Install frontend dependencies:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

Open the React UI:

`http://localhost:5173`

### Step 8: Run Automated Tests

From the project root:

```powershell
pytest -v
```

### Step 9: Generate Coverage Report

```powershell
pytest --cov=app.task1_tools --cov=app.task2_agent --cov=app.task3_approval_workflow --cov-report=term-missing
```

### Step 10: Build React Application

From the React application directory:

```powershell
npm run build
```

## 15. Safety and Limitations

- Sensitive operations require human approval.
- Database queries should use parameterized SQL.
- API credentials must be stored securely.
- Audit records support execution tracking.
- External API availability can affect live data retrieval.
- AI-generated outputs should be reviewed before important business decisions.
- Prompt injection handling should be tested against additional security cases.
- Mock-based E2E test results do not establish live API reliability or production performance.

## 16. Conclusion

The Business Operations AI Agent demonstrates an enterprise-oriented AI application integrating LLMs, business tools, PostgreSQL, Qdrant, RAG, external APIs, human approval workflows, and database audit logging.

The project also includes:

- A React-based Reasoning UI.
- Human approval and rejection workflows.
- Database-backed audit trail.
- Eight E2E testing scenarios.
- Automated test reporting.
- 85 passing automated tests.
- 85% combined coverage across the measured modules.
- PDF audit report generation.
- Project setup and environment documentation.

This project provides practical experience in building AI agent applications with business workflow automation, monitoring, safety controls, testing, and documentation.

## GitHub Repository

Source code, project documentation, tests, and implementation details are available in this repository.

Repository: https://github.com/karthikeyankrishnan93/business_operations_ai_agent