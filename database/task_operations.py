
from database.connection import get_connection


def create_task(title: str, description: str = None, due_date: str = None):
    """Create a new task."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO tasks (title, description, due_date)
                VALUES (%s, %s, %s)
                RETURNING id, title, description, due_date, status;
                """,
                (title, description, due_date)
            )

            row = cursor.fetchone()

            return {
                "id": row[0],
                "title": row[1],
                "description": row[2],
                "due_date": str(row[3]) if row[3] else None,
                "status": row[4]
            }


def get_tasks(status: str = None):
    """Retrieve all tasks or filter by status."""

    with get_connection() as conn:
        with conn.cursor() as cursor:

            if status:
                cursor.execute(
                    """
                    SELECT id, title, description, due_date, status
                    FROM tasks
                    WHERE status = %s
                    ORDER BY id DESC;
                    """,
                    (status,)
                )
            else:
                cursor.execute(
                    """
                    SELECT id, title, description, due_date, status
                    FROM tasks
                    ORDER BY id DESC;
                    """
                )

            rows = cursor.fetchall()

            return [
                {
                    "id": row[0],
                    "title": row[1],
                    "description": row[2],
                    "due_date": str(row[3]) if row[3] else None,
                    "status": row[4]
                }
                for row in rows
            ]


def complete_task(task_id: int):
    """Mark a task as completed."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE tasks
                SET status = 'completed'
                WHERE id = %s
                RETURNING id, title, status;
                """,
                (task_id,)
            )

            row = cursor.fetchone()

            if row is None:
                return {"error": f"Task {task_id} not found"}

            return {
                "id": row[0],
                "title": row[1],
                "status": row[2]
            }


def delete_task(task_id: int):
    """Delete a task."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM tasks
                WHERE id = %s
                RETURNING id, title;
                """,
                (task_id,)
            )

            row = cursor.fetchone()

            if row is None:
                return {"error": f"Task {task_id} not found"}

            return {
                "message": "Task deleted successfully",
                "id": row[0],
                "title": row[1]
            }


def get_contacts():
    """Retrieve saved contacts."""

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name, email
                FROM contacts
                ORDER BY id;
                """
            )

            rows = cursor.fetchall()

            return [
                {
                    "id": row[0],
                    "name": row[1],
                    "email": row[2]
                }
                for row in rows
            ]
