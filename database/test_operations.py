
from database.task_operations import (
    create_task,
    get_tasks,
    complete_task,
    get_contacts
)


if __name__ == "__main__":

    print("\n--- CREATE TASK ---")

    task = create_task(
        title="Learn MCP Server",
        description="Build a Python MCP server connected to Qwen",
        due_date="2026-11-27 10:00:00"
    )

    print(task)

    print("\n--- GET TASKS ---")

    tasks = get_tasks()

    for item in tasks:
        print(item)

    print("\n--- GET CONTACTS ---")

    contacts = get_contacts()

    for contact in contacts:
        print(contact)

    print("\n--- COMPLETE TASK ---")

    result = complete_task(task["id"])
    print(result)
