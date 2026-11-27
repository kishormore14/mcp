import asyncio
import json
import os
import re
import sys
from contextlib import AsyncExitStack

import ollama
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters


load_dotenv()

MODEL = os.getenv("OLLAMA_MODEL", "ak-assistant:latest")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
MCP_CONFIG_PATH = os.getenv("MCP_CONFIG_PATH", "mcp_servers.json")
MAX_TOOL_ROUNDS = 8

ollama_client = ollama.AsyncClient(host=OLLAMA_HOST)


SYSTEM_PROMPT = """
You are an intelligent AI Personal Assistant.

You manage tasks, contacts and emails through MCP tools. You can also
search the web through an available DuckDuckGo MCP tool.

GENERAL RULES:
1. Understand short, natural-language instructions.
2. Plan multi-step workflows before calling tools.
3. Follow the exact MCP tool schemas.
4. Never generate SQL queries.
5. Never invent task IDs, contact details, database records, search results or URLs.
6. Never assume a task belongs to a particular person.
7. Use the available web search tool for current, recent, or online information.
8. Do not use web search for ordinary task management.
9. When reporting web search results, include the source URLs returned by the tool.
10. Explain search-provider errors accurately; never pretend a search succeeded.

TASK RULES:
1. get_tasks retrieves tasks. It does not modify them.
2. create_task creates a new task.
3. complete_task changes a task's status to completed.
4. Call complete_task ONLY when the user explicitly asks you to mark a task
   as completed.
5. Never call complete_task when the user asks you to request another person
   to complete a task.
6. Never confuse "ask Rahul to complete a task" with "complete the task".
7. Do not call delete_task.

EMAIL RULES:
1. Retrieve contacts using get_contacts.
2. Retrieve pending tasks using get_tasks(status="pending").
3. Retrieve completed tasks using get_tasks(status="completed").
4. Use actual database records in email content.
5. Never invent an email address.
6. Use send_email to send emails to saved contacts.
7. The application will request approval before sending.
8. Never claim an email was sent without tool confirmation.

WORKFLOW EXAMPLE:
User: Ask Rahul to finish my pending tasks and update him about completed tasks.

Correct actions:
- Retrieve pending tasks.
- Retrieve completed tasks.
- Retrieve Rahul's saved contact.
- Draft an email containing both task lists.
- Request approval before sending.

Incorrect actions:
- Calling complete_task.
- Creating a new task.
- Inventing task IDs.
- Assuming Rahul owns the tasks.

Always explain tool errors accurately.
"""


def load_mcp_config(path):
    """Load the MCP server definitions from the JSON configuration file."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"MCP configuration file not found: {path}"
        )

    with open(path, "r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    servers = config.get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        raise ValueError(
            "mcp_servers.json must contain a non-empty 'mcpServers' object."
        )

    return servers


def get_tool_result_text(result):
    parts = []

    for item in (result.content or []):
        if hasattr(item, "text"):
            parts.append(item.text)

    output = "\n".join(parts) if parts else "Tool executed successfully."

    if result.isError:
        return "Tool execution failed: " + output

    return output


def make_ollama_tool(tool_name, tool):
    return {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": tool.description or "",
            "parameters": tool.inputSchema or {
                "type": "object",
                "properties": {}
            }
        }
    }


def register_tools(server_name, session, server_tools, tool_routes,
                   tool_definitions, available_tools):
    """
    Register tools from one MCP server.

    The original MCP tool name is retained for routing. If two servers expose
    the same name, the Ollama-facing name is prefixed with the server name.
    """
    for tool in server_tools:
        original_name = tool.name

        # Keep deletion disabled until explicit delete confirmation is built.
        if original_name == "delete_task":
            print(f"Skipping disabled tool: {server_name}.{original_name}")
            continue

        ollama_name = original_name

        if ollama_name in tool_routes:
            safe_server_name = re.sub(
                r"[^a-zA-Z0-9_]", "_", server_name
            )
            ollama_name = f"{safe_server_name}__{original_name}"

            suffix = 2
            while ollama_name in tool_routes:
                ollama_name = (
                    f"{safe_server_name}_{suffix}__{original_name}"
                )
                suffix += 1

        tool_routes[ollama_name] = {
            "session": session,
            "original_name": original_name,
            "server_name": server_name
        }
        tool_definitions[ollama_name] = tool
        available_tools.append(make_ollama_tool(ollama_name, tool))


async def connect_mcp_servers(exit_stack, server_configs):
    """
    Start and connect to every configured MCP server.

    A server that fails to start is reported, but does not prevent other
    configured servers from being used.
    """
    tool_routes = {}
    tool_definitions = {}
    available_tools = []
    connected_servers = []

    for server_name, server_config in server_configs.items():
        command = server_config.get("command")
        args = server_config.get("args", [])
        env = os.environ.copy()
        env.update(server_config.get("env", {}))

        if not command:
            print(f"[MCP] Skipping '{server_name}': command is missing.")
            continue

        print(f"\n[MCP] Starting server: {server_name}")
        print(f"[MCP] Command: {command} {' '.join(args)}")

        try:
            server_params = StdioServerParameters(
                command=command,
                args=args,
                env=env
            )

            read_stream, write_stream = await exit_stack.enter_async_context(
                stdio_client(server_params)
            )

            session = await exit_stack.enter_async_context(
                ClientSession(read_stream, write_stream)
            )

            await session.initialize()
            tool_response = await session.list_tools()

            register_tools(
                server_name=server_name,
                session=session,
                server_tools=tool_response.tools,
                tool_routes=tool_routes,
                tool_definitions=tool_definitions,
                available_tools=available_tools
            )

            connected_servers.append(server_name)
            print(
                f"[MCP] Connected: {server_name} "
                f"({len(tool_response.tools)} tools discovered)"
            )

        except Exception as error:
            print(
                f"[MCP] Could not connect to '{server_name}': "
                f"{type(error).__name__}: {error}"
            )

    return connected_servers, available_tools, tool_routes, tool_definitions


def validate_tool_arguments(arguments, tool_definition):
    if not isinstance(arguments, dict):
        return "Tool arguments must be a JSON object."

    schema = tool_definition.inputSchema or {}
    required_args = schema.get("required", [])
    allowed_args = schema.get("properties", {})

    invalid_args = set(arguments) - set(allowed_args)
    missing_args = set(required_args) - set(arguments)

    if invalid_args or missing_args:
        return (
            f"Invalid arguments. Allowed arguments: {list(allowed_args)}. "
            f"Invalid arguments: {sorted(invalid_args)}. "
            f"Missing arguments: {sorted(missing_args)}."
        )

    return None


def user_explicitly_requested_completion(user_input):
    """
    Basic intent guard. This is deliberately conservative, but phrase matching
    is not a substitute for a proper authorization/confirmation policy.
    """
    text = re.sub(r"\s+", " ", user_input.lower()).strip()

    explicit_phrases = (
        "mark task",
        "mark it completed",
        "mark it as completed",
        "mark as completed",
        "complete task",
        "set task as completed",
        "mark the task completed",
        "mark the task as completed",
    )

    return any(phrase in text for phrase in explicit_phrases)


async def execute_tool_call(tool_name, arguments, user_input,
                            tool_routes, tool_definitions):
    route = tool_routes.get(tool_name)

    if route is None:
        return f"Unknown MCP tool: {tool_name}"

    original_name = route["original_name"]
    tool_definition = tool_definitions[tool_name]
    session = route["session"]

    # Prevent the model from changing task status when the user only asked
    # another person to complete the task.
    if (
        original_name == "complete_task"
        and not user_explicitly_requested_completion(user_input)
    ):
        return (
            "ACTION BLOCKED: The user did not explicitly request a task "
            "status change. Do not call complete_task. Continue with the "
            "user's original request."
        )

    validation_error = validate_tool_arguments(
        arguments, tool_definition
    )
    if validation_error:
        return validation_error

    # Require interactive approval before sending an email.
    if original_name == "send_email":
        print("\n========== EMAIL DRAFT ==========")
        print("Contact:", arguments.get("contact_name"))
        print("Subject:", arguments.get("subject"))
        print("\nMessage:")
        print(arguments.get("body"))
        print("=================================")

        approval = input(
            "Approve sending this email? (yes/no): "
        ).strip().lower()

        if approval not in ("yes", "y"):
            return "User declined. No email was sent."

    print(
        f"\nExecuting MCP tool: {route['server_name']}."
        f"{original_name}"
    )
    print("Arguments:", arguments)

    result = await session.call_tool(
        original_name,
        arguments=arguments
    )

    return get_tool_result_text(result)


async def run_agent():
    server_configs = load_mcp_config(MCP_CONFIG_PATH)

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    print("\nAI Personal Assistant")
    print(f"Model: {MODEL}")
    print("Type 'exit' to quit.\n")

    async with AsyncExitStack() as exit_stack:
        (
            connected_servers,
            available_tools,
            tool_routes,
            tool_definitions
        ) = await connect_mcp_servers(exit_stack, server_configs)

        if not connected_servers:
            print(
                "\nNo MCP servers connected. Check mcp_servers.json "
                "and the server startup errors."
            )
            return

        print("\nConnected MCP servers:")
        for server_name in connected_servers:
            print("-", server_name)

        print("\nAvailable AI tools:")
        for tool in available_tools:
            print("-", tool["function"]["name"])

        while True:
            user_input = input("\nYou: ").strip()

            if user_input.lower() in ("exit", "quit"):
                print("Assistant: Goodbye!")
                break

            if not user_input:
                continue

            messages.append({
                "role": "user",
                "content": user_input
            })

            try:
                for iteration in range(MAX_TOOL_ROUNDS):
                    response = await ollama_client.chat(
                        model=MODEL,
                        messages=messages,
                        tools=available_tools if available_tools else None
                    )

                    assistant_message = response.message

                    messages.append(
                        assistant_message.model_dump(exclude_none=True)
                    )

                    tool_calls = assistant_message.tool_calls or []

                    print("\nDEBUG - Model response:")
                    print("Content:", assistant_message.content)
                    print("Tool calls:", tool_calls)

                    if not tool_calls:
                        print(
                            "\nAssistant:",
                            assistant_message.content
                            or "I couldn't generate a response."
                        )
                        break

                    for tool_call in tool_calls:
                        function = tool_call.function
                        tool_name = function.name
                        arguments = function.arguments

                        if isinstance(arguments, str):
                            try:
                                arguments = json.loads(arguments)
                            except json.JSONDecodeError:
                                arguments = {}

                        if isinstance(arguments, dict):
                            arguments.pop("ctx", None)

                        print("\nRequested tool:", tool_name)

                        tool_output = await execute_tool_call(
                            tool_name=tool_name,
                            arguments=arguments,
                            user_input=user_input,
                            tool_routes=tool_routes,
                            tool_definitions=tool_definitions
                        )

                        print("DEBUG - Tool result:", tool_output)

                        messages.append({
                            "role": "tool",
                            "tool_name": tool_name,
                            "content": tool_output
                        })

                else:
                    print(
                        "\nAssistant: Maximum tool-call rounds reached. "
                        "Please try a simpler request."
                    )

            except Exception as error:
                print(
                    f"\nError: {type(error).__name__}: {error}"
                )
                # Reset conversation history after an incomplete tool turn.
                messages = messages[:1]


if __name__ == "__main__":
    try:
        asyncio.run(run_agent())
    except KeyboardInterrupt:
        print("\nAssistant stopped.")
