

from mcp.server.fastmcp import FastMCP

from database.task_operations import (
    create_task as db_create_task,
    get_tasks as db_get_tasks,
    complete_task as db_complete_task,
    delete_task as db_delete_task,
    get_contacts as db_get_contacts
)
from utils.email_service import send_email as smtp_send_email
# Initialize MCP server
mcp = FastMCP("AI Task Assistant")


@mcp.tool()
def create_task(
    title: str,
    description: str = "",
    due_date: str = ""
) -> dict:
    """
    Create a new task in PostgreSQL.

    Args:
        title: Task title.
        description: Details about the task.
        due_date: Optional date in YYYY-MM-DD HH:MM:SS format.
    """
    return db_create_task(
        title=title,
        description=description or None,
        due_date=due_date or None
    )


@mcp.tool()
def get_tasks(status: str = "") -> list:
    """
    Retrieve tasks from PostgreSQL.

    Args:
        status: Optional filter. Use pending or completed.
    """
    if status and status not in ("pending", "completed"):
        raise ValueError("Status must be pending or completed")

    return db_get_tasks(status=status or None)


@mcp.tool()
def complete_task(task_id: int) -> dict:
    """
    Mark a task as completed.

    Args:
        task_id: ID of the task to complete.
    """
    return db_complete_task(task_id)


@mcp.tool()
def delete_task(task_id: int) -> dict:
    """
    Delete a task from PostgreSQL.

    Args:
        task_id: ID of the task to delete.
    """
    return db_delete_task(task_id)


@mcp.tool()
def get_contacts() -> list:
    """
    Retrieve saved contacts and their email addresses.
    """
    return db_get_contacts()
    
@mcp.tool()
def send_email(contact_name: str, subject: str, body: str) -> dict:
    """
    Send an email to a saved contact.

    Args:
        contact_name: Exact name of the contact in PostgreSQL.
        subject: Email subject.
        body: Email message.
    """

    # Retrieve contacts from PostgreSQL
    contacts = db_get_contacts()

    # Find an exact, case-insensitive name match
    matches = [
        contact for contact in contacts
        if contact["name"].strip().casefold()
        == contact_name.strip().casefold()
    ]

    if not matches:
        return {
            "success": False,
            "message": f"Contact '{contact_name}' was not found."
        }

    if len(matches) > 1:
        return {
            "success": False,
            "message": f"Multiple contacts named '{contact_name}' were found."
        }

    recipient = matches[0]["email"]

    return smtp_send_email(
        recipient=recipient,
        subject=subject,
        body=body
    )

if __name__ == "__main__":
    # MCP communication uses standard input/output.
    mcp.run(transport="stdio")
