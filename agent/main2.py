

# import asyncio
# import json
# import os
# import sys

# import ollama
# from dotenv import load_dotenv
# from mcp import ClientSession
# from mcp.client.stdio import stdio_client, StdioServerParameters

# load_dotenv()

# MODEL = os.getenv("OLLAMA_MODEL", "ak-assistant:latest")
# OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# ollama_client = ollama.AsyncClient(host=OLLAMA_HOST)



# SYSTEM_PROMPT = """
# You are an intelligent AI Personal Assistant.

# You manage tasks, contacts and emails through MCP tools.

# GENERAL RULES:
# 1. Understand short, natural-language instructions.
# 2. Plan multi-step workflows before calling tools.
# 3. Follow the exact MCP tool schemas.
# 4. Never generate SQL queries.
# 5. Never invent task IDs, contact details or database records.
# 6. Never assume a task belongs to a particular person.

# TASK RULES:
# 1. get_tasks retrieves tasks. It does not modify them.
# 2. create_task creates a new task.
# 3. complete_task changes a task's status to completed.
# 4. Call complete_task ONLY when the user explicitly asks
#    you to mark a task as completed.
# 5. Never call complete_task when the user asks you to
#    request another person to complete a task.
# 6. Never confuse "ask Rahul to complete a task" with
#    "complete the task".

# EMAIL RULES:
# 1. Retrieve contacts using get_contacts.
# 2. Retrieve pending tasks using get_tasks(status="pending").
# 3. Retrieve completed tasks using get_tasks(status="completed").
# 4. Use actual database records in email content.
# 5. Never invent an email address.
# 6. Use send_email to send emails to saved contacts.
# 7. The application will request approval before sending.
# 8. Never claim an email was sent without tool confirmation.

# WORKFLOW EXAMPLE:

# User: Ask Rahul to finish my pending tasks and update
# him about completed tasks.

# Correct actions:
# - Retrieve pending tasks.
# - Retrieve completed tasks.
# - Retrieve Rahul's saved contact.
# - Draft an email containing both task lists.
# - Request approval before sending.

# Incorrect actions:
# - Calling complete_task.
# - Creating a new task.
# - Inventing task IDs.
# - Assuming Rahul owns the tasks.

# Always explain tool errors accurately.
# """





# def convert_mcp_tools(mcp_tools):
#     ollama_tools = []

#     for tool in mcp_tools:
#         # Keep deletion disabled until confirmation handling is implemented.
#         if tool.name == "delete_task":
#             continue

#         ollama_tools.append({
#             "type": "function",
#             "function": {
#                 "name": tool.name,
#                 "description": tool.description or "",
#                 "parameters": tool.inputSchema
#             }
#         })

#     return ollama_tools


# def get_tool_result_text(result):
#     parts = []

#     for item in result.content:
#         if hasattr(item, "text"):
#             parts.append(item.text)

#     if result.isError:
#         return "Tool execution failed: " + "\n".join(parts)

#     return "\n".join(parts) if parts else "Tool executed successfully."


# async def run_agent():
#     server_params = StdioServerParameters(
#         command=sys.executable,
#         args=["-m", "mcp_server.server"],
#         env=os.environ.copy()
#     )

#     messages = [
#         {
#             "role": "system",
#             "content": SYSTEM_PROMPT
#         }
#     ]

#     print("\nAI Personal Task Assistant")
#     print(f"Model: {MODEL}")
#     print("Type 'exit' to quit.\n")

#     async with stdio_client(server_params) as (read, write):
#         async with ClientSession(read, write) as session:

#             await session.initialize()

#             tool_response = await session.list_tools()
#             available_tools = convert_mcp_tools(tool_response.tools)

#             print("MCP server connected.")
#             print("Available AI tools:")

#             for tool in available_tools:
#                 print("-", tool["function"]["name"])

#             while True:
#                 user_input = input("\nYou: ").strip()

#                 if user_input.lower() in ("exit", "quit"):
#                     print("Assistant: Goodbye!")
#                     break

#                 if not user_input:
#                     continue

#                 messages.append({
#                     "role": "user",
#                     "content": user_input
#                 })

#                 try:
#                     # Allow up to 5 rounds of tool calls for one request.
                    
#                     for iteration in range(5):

#                         response = await ollama_client.chat(
#                             model=MODEL,
#                             messages=messages,
#                             tools=available_tools
#                         )

#                         assistant_message = response.message

#                         messages.append(
#                             assistant_message.model_dump(exclude_none=True)
#                         )

#                         tool_calls = assistant_message.tool_calls or []

#                         print("\nDEBUG - Model response:")
#                         print("Content:", assistant_message.content)
#                         print("Tool calls:", tool_calls)

#                         # No more tool calls: display the final response.
#                         if not tool_calls:
#                             print("\nAssistant:", assistant_message.content or
#                                 "I couldn't generate a response.")
#                             break

#                         for tool_call in tool_calls:

#                             function = tool_call.function
#                             tool_name = function.name
#                             arguments = function.arguments

#                             if isinstance(arguments, str):
#                                 arguments = json.loads(arguments)

#                             print("\nExecuting MCP tool:", tool_name)
#                             # Prevent accidental task completion.
#                             if tool_name == "complete_task":

#                                 explicit_completion = any(
#                                     phrase in user_input.lower()
#                                     for phrase in [
#                                         "mark task",
#                                         "mark it completed",
#                                         "mark it as completed",
#                                         "mark as completed",
#                                         "complete task",
#                                         "set task as completed"
#                                     ]
#                                 )

#                                 if not explicit_completion:
#                                     tool_output = (
#                                         "ACTION BLOCKED: The user did not explicitly "
#                                         "request a task status change. Do not call "
#                                         "complete_task. Continue with the user's "
#                                         "original request."
#                                     )

#                                     print("SECURITY:", tool_output)

#                                     messages.append({
#                                         "role": "tool",
#                                         "tool_name": tool_name,
#                                         "content": tool_output
#                                     })

#                                     continue
#                             print("Arguments:", arguments)

#                             # Validate arguments against the actual MCP schema.
#                             tool_definition = next(
#                                 (
#                                     tool for tool in tool_response.tools
#                                     if tool.name == tool_name
#                                 ),
#                                 None
#                             )

#                             if tool_definition is None:
#                                 tool_output = f"Unknown MCP tool: {tool_name}"

#                             else:
#                                 required_args = tool_definition.inputSchema.get(
#                                     "required", []
#                                 )

#                                 allowed_args = tool_definition.inputSchema.get(
#                                     "properties", {}
#                                 )

#                                 invalid_args = (
#                                     set(arguments) - set(allowed_args)
#                                 )

#                                 missing_args = (
#                                     set(required_args) - set(arguments)
#                                 )

#                                 if invalid_args or missing_args:
#                                     tool_output = (
#                                         f"Invalid arguments for {tool_name}. "
#                                         f"Allowed arguments: {list(allowed_args)}. "
#                                         f"Invalid arguments: {list(invalid_args)}. "
#                                         f"Missing arguments: {list(missing_args)}."
#                                     )

#                                 else:
#                                     # Require approval before sending an email.
#                                     if tool_name == "send_email":

#                                         print("\n========== EMAIL DRAFT ==========")
#                                         print("Contact:", arguments.get("contact_name"))
#                                         print("Subject:", arguments.get("subject"))
#                                         print("\nMessage:", arguments.get("body"))
#                                         print("=================================")

#                                         approval = input(
#                                             "Approve sending this email? (yes/no): "
#                                         ).strip().lower()

#                                         if approval not in ("yes", "y"):
#                                             tool_output = (
#                                                 "User declined. No email was sent."
#                                             )
#                                         else:
#                                             result = await session.call_tool(
#                                                 tool_name,
#                                                 arguments=arguments
#                                             )
#                                             tool_output = get_tool_result_text(result)

#                                     else:
#                                         result = await session.call_tool(
#                                             tool_name,
#                                             arguments=arguments
#                                         )
#                                         tool_output = get_tool_result_text(result)

#                             print("DEBUG - Tool result:", tool_output)

#                             messages.append({
#                                 "role": "tool",
#                                 "tool_name": tool_name,
#                                 "content": tool_output
#                             })

#                     else:
#                         print(
#                             "\nAssistant: Maximum tool-call iterations reached. "
#                             "Please try a simpler request."
#                         )

#                         for tool_call in tool_calls:
#                             print("DEBUG - Calling:", tool_call.function.name)
#                             print("DEBUG - Arguments:", tool_call.function.arguments)
#                             function = tool_call.function
#                             tool_name = function.name
#                             arguments = function.arguments

#                             if isinstance(arguments, str):
#                                 arguments = json.loads(arguments)

#                             # Require explicit approval before sending an email
#                             if tool_name == "send_email":

#                                 print("\n========== EMAIL DRAFT ==========")
#                                 print("Contact:", arguments.get("contact_name"))
#                                 print("Subject:", arguments.get("subject"))
#                                 print("\nMessage:")
#                                 print(arguments.get("body"))
#                                 print("=================================")

#                                 approval = input(
#                                     "\nDo you approve sending this email? (yes/no): "
#                                 ).strip().lower()

#                                 if approval not in ("yes", "y"):
#                                     tool_output = "The user declined the email. No email was sent."

#                                     messages.append({
#                                         "role": "tool",
#                                         "tool_name": tool_name,
#                                         "content": tool_output
#                                     })

#                                     print("Email cancelled.")
#                                     continue

#                             print(f"\nExecuting MCP tool: {tool_name}")
#                             print("Arguments:", arguments)

#                             result = await session.call_tool(
#                                 tool_name,
#                                 arguments=arguments
#                             )

#                             tool_output = get_tool_result_text(result)
#                             print("DEBUG - Tool result:", tool_output)

#                             messages.append({
#                                 "role": "tool",
#                                 "tool_name": tool_name,
#                                 "content": tool_output
#                             })

#                         else:
#                             print(
#                                 "\nAssistant: Tool-call limit reached. "
#                                 "Please simplify your request."
#                             )

#                 except Exception as error:
#                     print(f"\nError: {error}")

#                     # Avoid retaining an incomplete conversation turn.
#                     messages = messages[:1]


# if __name__ == "__main__":
#     asyncio.run(run_agent())
