import os
import streamlit as st
from supabase import create_client, Client

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY")


def get_client() -> Client:
    """Return a Supabase client scoped to the current browser session.

    This is deliberately NOT wrapped in st.cache_resource. Streamlit's cache
    is shared by every visitor hitting this server process, so caching an
    authenticated client there would leak one user's session/token into
    another user's requests. Instead each session keeps its own client in
    st.session_state, and we re-attach the saved JWTs on every rerun so
    Supabase's row-level security (auth.uid()) keeps working correctly.
    """
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        st.error("Missing SUPABASE_URL / SUPABASE_ANON_KEY. Check your .env file.")
        st.stop()

    if "supabase_client" not in st.session_state:
        st.session_state.supabase_client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

    client = st.session_state.supabase_client

    tokens = st.session_state.get("auth_tokens")
    if tokens:
        try:
            client.auth.set_session(tokens["access_token"], tokens["refresh_token"])
        except Exception:
            # Refresh token expired / invalid -> force a clean re-login
            sign_out()
            st.rerun()

    return client


def sign_up(email: str, password: str):
    client = get_client()
    result = client.auth.sign_up({"email": email, "password": password})
    return result


def sign_in(email: str, password: str):
    client = get_client()
    result = client.auth.sign_in_with_password({"email": email, "password": password})
    st.session_state.auth_tokens = {
        "access_token": result.session.access_token,
        "refresh_token": result.session.refresh_token,
    }
    st.session_state.user = {"id": result.user.id, "email": result.user.email}
    return result


def sign_out():
    try:
        get_client().auth.sign_out()
    except Exception:
        pass
    for key in ("auth_tokens", "user", "supabase_client", "active_session_id", "messages"):
        st.session_state.pop(key, None)


def current_user() -> dict | None:
    return st.session_state.get("user")


def is_authenticated() -> bool:
    return current_user() is not None
