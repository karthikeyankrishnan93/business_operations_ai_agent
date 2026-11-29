from types import SimpleNamespace
from app import task2_agent

def test_validate_input_success():
    valid, result = task2_agent.validate_input("Show monthly sales")

    assert valid is True
    assert result == "Show monthly sales"

def test_validate_input_empty():
    valid, result = task2_agent.validate_input("   ")

    assert valid is False
    assert "cannot be empty" in result

def test_validate_input_too_long():
    valid, result = task2_agent.validate_input("A" * 4001)

    assert valid is False
    assert "too long" in result

def test_validate_output_empty():
    result = task2_agent.validate_output("")

    assert "valid response" in result

def test_validate_output_success():
    result = task2_agent.validate_output("Sales report completed")

    assert result == "Sales report completed"

def test_execute_tool_unknown():
    agent = task2_agent.BusinessOperationsAgent(client=object())

    result = agent.execute_tool("unknown_tool", {})

    assert result["success"] is False
    assert "Unknown tool" in result["error"]

def test_execute_tool_success(mocker):
    agent = task2_agent.BusinessOperationsAgent(client=object())

    mocker.patch.dict(
        task2_agent.TOOL_REGISTRY,
        {
            "test_tool": lambda: {
                "success": True,
                "data": "Test"
            }
        }
    )

    result = agent.execute_tool("test_tool", {})

    assert result["success"] is True
    assert result["data"] == "Test"

def test_agent_tool_execution(mocker):
    agent = task2_agent.BusinessOperationsAgent(client=object())

    mocker.patch.dict(
        task2_agent.TOOL_REGISTRY,
        {
            "query_sales_db": lambda **kwargs: {
                "success": True,
                "data": [
                    {"region": "South", "total_sales": 50000}
                ]
            }
        }
    )

    result = agent.execute_tool(
        "query_sales_db",
        {
            "start_date": "2026-10-01",
            "end_date": "2026-10-31"
        }
    )

    assert result["success"] is True
    assert result["data"][0]["total_sales"] == 50000

def test_agent_run_success():
    assistant_message = SimpleNamespace(
        content="Your request is completed.",
        tool_calls=None,
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": "Your request is completed."
        }
    )

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=assistant_message)],
        usage=SimpleNamespace(total_tokens=50)
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: response
            )
        )
    )

    agent = task2_agent.BusinessOperationsAgent(client=client)

    result = agent.run("Complete my business request")

    assert result["success"] is True
    assert result["response"] == "Your request is completed."
    assert result["tokens_used"] == 50
    assert result["iterations"] == 1

def test_agent_run_empty_input():
    agent = task2_agent.BusinessOperationsAgent(client=object())

    result = agent.run("")

    assert result["success"] is False
    assert "cannot be empty" in result["response"]

def test_agent_iteration_limit(mocker):
    mocker.patch.object(task2_agent, "MAX_ITERATIONS", 2)

    tool_call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(
            name="test_tool",
            arguments="{}"
        )
    )

    assistant_message = SimpleNamespace(
        content=None,
        tool_calls=[tool_call],
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "test_tool",
                        "arguments": "{}"
                    }
                }
            ]
        }
    )

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=assistant_message)],
        usage=SimpleNamespace(total_tokens=10)
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: response
            )
        )
    )

    mocker.patch.dict(
        task2_agent.TOOL_REGISTRY,
        {"test_tool": lambda: {"success": True}}
    )

    agent = task2_agent.BusinessOperationsAgent(client=client)
    result = agent.run("Run a test operation")

    assert result["success"] is False
    assert result["iterations"] == 2
    assert "Maximum agent iterations" in result["response"]

def test_agent_token_budget(mocker):
    mocker.patch.object(task2_agent, "MAX_TOKEN_BUDGET", 100)

    assistant_message = SimpleNamespace(
        content="Completed.",
        tool_calls=None,
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": "Completed."
        }
    )

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=assistant_message)],
        usage=SimpleNamespace(total_tokens=101)
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: response
            )
        )
    )

    agent = task2_agent.BusinessOperationsAgent(client=client)
    result = agent.run("Complete my request")

    assert result["success"] is False
    assert result["tokens_used"] == 101
    assert "Token budget exceeded" in result["response"]

def test_agent_actual_tool_calling(mocker):
    tool_call = SimpleNamespace(
        id="call-123",
        function=SimpleNamespace(
            name="test_tool",
            arguments='{"value": "sales"}'
        )
    )

    tool_message = SimpleNamespace(
        content=None,
        tool_calls=[tool_call],
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call-123",
                    "type": "function",
                    "function": {
                        "name": "test_tool",
                        "arguments": '{"value": "sales"}'
                    }
                }
            ]
        }
    )

    final_message = SimpleNamespace(
        content="Sales information retrieved successfully.",
        tool_calls=None,
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": "Sales information retrieved successfully."
        }
    )

    first_response = SimpleNamespace(
        choices=[SimpleNamespace(message=tool_message)],
        usage=SimpleNamespace(total_tokens=40)
    )

    second_response = SimpleNamespace(
        choices=[SimpleNamespace(message=final_message)],
        usage=SimpleNamespace(total_tokens=30)
    )

    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=mocker.Mock(
                    side_effect=[first_response, second_response]
                )
            )
        )
    )

    mocker.patch.dict(
        task2_agent.TOOL_REGISTRY,
        {
            "test_tool": lambda value: {
                "success": True,
                "data": f"{value} retrieved"
            }
        }
    )

    agent = task2_agent.BusinessOperationsAgent(client=client)
    result = agent.run("Retrieve sales information")

    assert result["success"] is True
    assert result["iterations"] == 2
    assert result["tokens_used"] == 70
    assert len(result["steps"]) == 1
    assert result["steps"][0]["tool"] == "test_tool"
    assert "Sales information retrieved" in result["response"]