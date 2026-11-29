import os
import json
import logging
from typing import Any, Callable
from dotenv import load_dotenv
from openai import OpenAI
from app import task1_tools
from app.task4_audit_trail import log_agent_step

load_dotenv()

logger = logging.getLogger(__name__)

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "10"))
MAX_TOKEN_BUDGET = int(os.getenv("MAX_TOKEN_BUDGET", "10000"))

INPUT_PRICE_PER_MILLION = float(
    os.getenv("GROQ_INPUT_PRICE_PER_MILLION", "0.075")
)
OUTPUT_PRICE_PER_MILLION = float(
    os.getenv("GROQ_OUTPUT_PRICE_PER_MILLION", "0.30")
)
USD_TO_INR = float(os.getenv("USD_TO_INR", "92.45"))

def calculate_execution_cost(input_tokens: int, output_tokens: int) -> dict:
    """Calculate estimated model cost using configured per-million token rates."""
    input_cost_usd = (
        input_tokens * INPUT_PRICE_PER_MILLION / 1_000_000
    )
    output_cost_usd = (
        output_tokens * OUTPUT_PRICE_PER_MILLION / 1_000_000
    )
    total_cost_usd = input_cost_usd + output_cost_usd
    total_cost_inr = total_cost_usd * USD_TO_INR

    return {
        "execution_cost_usd": round(total_cost_usd, 8),
        "execution_cost_inr": round(total_cost_inr, 6),
    }

SYSTEM_PROMPT = """
You are a Business Operations AI Agent.

Use available tools to perform business operations.
Never invent business data or policy information.

IMPORTANT APPROVAL RULES:
1. For CRM updates, always call the update_crm tool.
2. For emails with send=true, always call the draft_email tool.
3. Never ask the user for approval through conversation.
4. The backend automatically pauses execution and requests human approval.
5. Never execute approval-required actions directly.
6. Never claim an action was submitted unless the tool call was made.
7. After an approval result, accurately report whether the action
   was approved, rejected, or failed.

Explain clearly when information is unavailable.
"""

TOOL_REGISTRY = {
    name: getattr(task1_tools, name)
    for name in (
        "query_sales_db",
        "search_knowledge_base",
        "draft_email",
        "update_crm",
        "generate_report",
        "fetch_live_data",
    )
}

def normalize_tool_name(raw_name: str) -> str:
    """Remove provider-added channel metadata from a tool name safely."""
    if raw_name in TOOL_REGISTRY:
        return raw_name

    for registered_name in TOOL_REGISTRY:
        suffix = raw_name[len(registered_name):] if raw_name.startswith(registered_name) else None
        if suffix is not None and suffix.startswith("<|"):
            logger.warning(
                "Normalized provider-formatted tool name %r to %r",
                raw_name,
                registered_name,
            )
            return registered_name

    return raw_name

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": getattr(task1_tools, schema),
        },
    }
    for name, description, schema in [
        ("query_sales_db", "Retrieve sales records.", "QUERY_SALES_DB_SCHEMA"),
        ("search_knowledge_base", "Search company knowledge.", "SEARCH_KNOWLEDGE_BASE_SCHEMA"),
        ("draft_email", "Draft or mock-send an email.", "DRAFT_EMAIL_SCHEMA"),
        ("update_crm", "Update a customer record.", "UPDATE_CRM_SCHEMA"),
        ("generate_report", "Generate a business report.", "GENERATE_REPORT_SCHEMA"),
        ("fetch_live_data", "Fetch live currency rates.", "FETCH_LIVE_DATA_SCHEMA"),
    ]
]

def validate_input(value: str):
    if not isinstance(value, str) or not value.strip():
        return False, "Input cannot be empty."

    if len(value) > 4000:
        return False, "Input is too long. Maximum length is 4000 characters."

    return True, value.strip()

def validate_output(value: str):
    if not isinstance(value, str) or not value.strip():
        return "The agent could not generate a valid response."

    return value[:5000].strip()

def requires_approval(tool_name: str, arguments: dict) -> bool:
    return (
        tool_name == "update_crm"
        or (
            tool_name == "draft_email"
            and arguments.get("send") is True
        )
    )

def approval_response(outcome: dict) -> str:
    tool_name = outcome.get("tool_name")
    arguments = outcome.get("arguments", {})
    result = outcome.get("tool_result", {})

    if result.get("rejected") or (
        result.get("error") == "Action rejected by the reviewer."
    ):
        if tool_name == "update_crm":
            customer_id = arguments.get("customer_id", "the customer")
            return (
                f"The CRM update request for {customer_id} "
                "was rejected by the reviewer. No CRM update was executed."
            )

        if tool_name == "draft_email":
            return (
                "The email send request was rejected by the reviewer. "
                "The email was not sent."
            )

        return "The requested action was rejected by the reviewer."

    if not result.get("success"):
        return (
            "The approved action could not be executed successfully. "
            "Please check the action details and try again."
        )

    if tool_name == "update_crm":
        customer_id = arguments.get("customer_id", "the customer")
        return (
            f"The CRM update for {customer_id} "
            "was approved and executed successfully."
        )

    if tool_name == "draft_email":
        return "The email send request was approved and executed successfully."

    return "The action was approved and executed successfully."

class BusinessOperationsAgent:

    def __init__(self, client=None):
        self.client = client or OpenAI(
            api_key=os.getenv("GROQ_API_KEY"),
            base_url=os.getenv("GROQ_BASE_URL"),
        )

        self.state = {}

    def _record_audit(
        self,
        event_type,
        summary,
        action=None,
        action_input=None,
        observation=None,
        status="completed",
    ):
        run_id = self.state.get("run_id")

        if not run_id:
            return

        try:
            log_agent_step(
                run_id=run_id,
                event_type=event_type,
                summary=summary,
                action=action,
                action_input=action_input,
                observation=observation,
                tokens_used=self.state.get("tokens_used", 0),
                status=status,
            )
        except Exception:
            logger.exception("Audit logging failed for run: %s", run_id)

    def execute_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ):
        function = TOOL_REGISTRY.get(tool_name)

        if not function:
            return {
                "success": False,
                "error": "Unknown tool requested.",
            }

        try:
            result = function(**arguments)

            if isinstance(result, dict):
                return result

            return {
                "success": True,
                "data": result,
            }

        except Exception:
            logger.exception("Tool execution failed: %s", tool_name)

            return {
                "success": False,
                "error": "Tool execution failed.",
            }

    def run(
        self,
        user_input: str,
        run_id: str | None = None,
        approval_callback: Callable | None = None,
    ):
        valid, message = validate_input(user_input)

        if not valid:
            return self._finish(message, "failed")

        self.state = {
            "run_id": run_id,
            "user_input": message,
            "messages": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": message,
                },
            ],
            "steps": [],
            "tokens_used": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_available": True,
            "iterations": 0,
            "success": False,
            "status": "running",
        }

        return self._run_loop(approval_callback)

    def resume(
        self,
        agent_state: dict,
        tool_result: dict,
        approval_callback: Callable | None = None,
    ):
        self.state = agent_state

        pending = self.state.pop("pending_tool", None)

        if not pending:
            raise ValueError(
                "No pending tool found for this agent run."
            )

        self.state.pop("pending_action_id", None)

        rejected = (
            tool_result.get("rejected")
            or tool_result.get("error") == "Action rejected by the reviewer."
        )

        self._record_audit(
            event_type="approval_reviewed",
            summary="Human approval decision recorded.",
            action=pending["tool_name"],
            action_input=pending["arguments"],
            observation={
                "decision": "rejected" if rejected else "approved",
                "reviewer": tool_result.get("reviewer", "unknown"),
                "result": tool_result,
            },
            status="rejected" if rejected else "approved",
        )

        self.state["messages"].append(
            {
                "role": "tool",
                "tool_call_id": pending["tool_call_id"],
                "content": json.dumps(tool_result, default=str),
            }
        )

        self.state["steps"].append(
            {
                "iteration": self.state["iterations"],
                "tool": pending["tool_name"],
                "arguments": pending["arguments"],
                "result": tool_result,
            }
        )

        self.state["approval_outcome"] = {
            "tool_name": pending["tool_name"],
            "arguments": pending["arguments"],
            "tool_result": tool_result,
        }

        return self._run_loop(approval_callback)

    def _run_loop(self, approval_callback=None):

        while self.state["iterations"] < MAX_ITERATIONS:

            try:
                response = self.client.chat.completions.create(
                    model=MODEL,
                    messages=self.state["messages"],
                    tools=TOOL_DEFINITIONS,
                    tool_choice="auto",
                    extra_body={"disable_tool_validation": True},
                    max_completion_tokens=1500,
                )

                self.state["iterations"] += 1

                if response.usage:
                    usage = response.usage

                    prompt_tokens = getattr(usage, "prompt_tokens", None)
                    completion_tokens = getattr(
                        usage, "completion_tokens", None
                    )
                    total_tokens = getattr(usage, "total_tokens", None)

                    if prompt_tokens is None or completion_tokens is None:
                        self.state["cost_available"] = False
                    else:
                        self.state["input_tokens"] += int(prompt_tokens)
                        self.state["output_tokens"] += int(completion_tokens)

                    if total_tokens is not None:
                        self.state["tokens_used"] += int(total_tokens)
                    elif prompt_tokens is not None and completion_tokens is not None:
                        self.state["tokens_used"] += (
                            int(prompt_tokens) + int(completion_tokens)
                        )


                if self.state["tokens_used"] > MAX_TOKEN_BUDGET:
                    return self._finish(
                        "Token budget exceeded.",
                        "failed",
                    )

                message = response.choices[0].message

                assistant_message = {
                    "role": "assistant",
                    "content": message.content,
                }

                if message.tool_calls:
                    assistant_message["tool_calls"] = [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": normalize_tool_name(call.function.name),
                                "arguments": call.function.arguments,
                            },
                        }
                        for call in message.tool_calls
                    ]

                self.state["messages"].append(assistant_message)

                if not message.tool_calls:

                    self.state["success"] = True

                    final_response = message.content or ""

                    outcome = self.state.get("approval_outcome")

                    if outcome:
                        final_response = approval_response(outcome)

                    return self._finish(
                        validate_output(final_response),
                        "completed",
                    )

                for call in message.tool_calls:

                    name = normalize_tool_name(call.function.name)

                    try:
                        arguments = json.loads(
                            call.function.arguments
                        )

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be a JSON object."
                            )

                    except (json.JSONDecodeError, TypeError, ValueError):

                        arguments = {}

                        result = {
                            "success": False,
                            "error": "Invalid tool arguments.",
                        }

                    else:

                        if requires_approval(name, arguments):

                            if not approval_callback:

                                result = {
                                    "success": False,
                                    "error": (
                                        "Approval workflow is unavailable."
                                    ),
                                }

                            else:

                                self.state["pending_tool"] = {
                                    "tool_name": name,
                                    "arguments": arguments,
                                    "tool_call_id": call.id,
                                }

                                action_id = approval_callback(
                                    self.state["run_id"],
                                    self.state["user_input"],
                                    self.state,
                                    name,
                                    arguments,
                                )

                                self.state["pending_action_id"] = action_id

                                self._record_audit(
                                    event_type="approval_requested",
                                    summary="Action is waiting for human approval.",
                                    action=name,
                                    action_input=arguments,
                                    observation={
                                        "message": "Awaiting reviewer decision."
                                    },
                                    status="paused",
                                )

                                return self._finish(
                                    "Action submitted for approval.",
                                    "paused",
                                )

                        else:

                            result = self.execute_tool(
                                name,
                                arguments,
                            )

                    self.state["steps"].append(
                        {
                            "iteration": self.state["iterations"],
                            "tool": name,
                            "arguments": arguments,
                            "result": result,
                        }
                    )

                    self._record_audit(
                        event_type="agent_step",
                        summary="Agent tool execution recorded.",
                        action=name,
                        action_input=arguments,
                        observation=result,
                        status=(
                            "completed"
                            if result.get("success")
                            else "failed"
                        ),
                    )

                    self.state["messages"].append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": json.dumps(
                                result,
                                default=str,
                            ),
                        }
                    )

            except Exception:

                logger.exception("Agent execution failed")

                return self._finish(
                    "Agent execution failed.",
                    "failed",
                )

        return self._finish(
            "Maximum agent iterations reached.",
            "failed",
        )

    def _finish(self, response: str, status: str):

        self.state["status"] = status

        self._record_audit(
            event_type="run_status",
            summary="Agent run status updated.",
            observation={
                "status": status,
                "success": self.state.get("success", False),
                "iterations": self.state.get("iterations", 0),
            },
            status=status,
        )

        cost_data = None
        if self.state.get("cost_available", True):
            cost_data = calculate_execution_cost(
                self.state.get("input_tokens", 0),
                self.state.get("output_tokens", 0),
            )

        return {
            "success": self.state.get("success", False),
            "status": status,
            "response": validate_output(response),
            "steps": self.state.get("steps", []),
            "tokens_used": self.state.get("tokens_used", 0),
            "input_tokens": self.state.get("input_tokens", 0),
            "output_tokens": self.state.get("output_tokens", 0),
            "execution_cost_usd": (
                cost_data["execution_cost_usd"] if cost_data else None
            ),
            "execution_cost_inr": (
                cost_data["execution_cost_inr"] if cost_data else None
            ),
            "iterations": self.state.get("iterations", 0),
            "agent_state": self.state,
            "action_id": self.state.get("pending_action_id"),
        }