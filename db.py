"""Thin wrappers around the Supabase tables defined in supabase_schema.sql.

Every call relies on the caller passing an authenticated client (see
utils/auth.py) -- Row Level Security on the Supabase side is what actually
keeps one user's rows invisible to another user, not application logic here.
"""


def create_session(client, user_id: str, title: str, filename: str, report_text: str) -> dict:
    resp = (
        client.table("sessions")
        .insert(
            {
                "user_id": user_id,
                "title": title,
                "report_filename": filename,
                "report_text": report_text,
            }
        )
        .execute()
    )
    return resp.data[0]


def save_analysis(client, session_id: str, analysis: str) -> None:
    client.table("sessions").update({"analysis": analysis}).eq("id", session_id).execute()


def list_sessions(client, user_id: str) -> list:
    resp = (
        client.table("sessions")
        .select("id, title, report_filename, created_at, analysis")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return resp.data or []


def get_session(client, session_id: str) -> dict | None:
    resp = client.table("sessions").select("*").eq("id", session_id).single().execute()
    return resp.data


def delete_session(client, session_id: str) -> None:
    client.table("sessions").delete().eq("id", session_id).execute()


def add_message(client, session_id: str, role: str, content: str) -> None:
    client.table("chat_messages").insert(
        {"session_id": session_id, "role": role, "content": content}
    ).execute()


def list_messages(client, session_id: str) -> list:
    resp = (
        client.table("chat_messages")
        .select("*")
        .eq("session_id", session_id)
        .order("created_at")
        .execute()
    )
    return resp.data or []
