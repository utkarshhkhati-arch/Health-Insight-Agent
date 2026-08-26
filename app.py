import datetime as dt

import streamlit as st
from dotenv import load_dotenv

from utils import auth, db, ai
from utils.pdf_utils import extract_text_from_pdf, EmptyPdfTextError

load_dotenv()

st.set_page_config(page_title="Health Insights Agent", page_icon="🩺", layout="wide")


# --------------------------------------------------------------------------
# Auth screen
# --------------------------------------------------------------------------
def render_login():
    st.title("🩺 Health Insights Agent")
    st.caption("Upload a blood test PDF, get a plain-language breakdown, and ask follow-up questions.")

    tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", use_container_width=True)
        if submitted:
            try:
                auth.sign_in(email, password)
                st.rerun()
            except Exception as e:
                st.error(f"Couldn't log in: {e}")

    with tab_signup:
        with st.form("signup_form"):
            email = st.text_input("Email", key="signup_email")
            password = st.text_input("Password", type="password", key="signup_password")
            password2 = st.text_input("Confirm password", type="password", key="signup_password2")
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            if password != password2:
                st.error("Passwords don't match.")
            elif len(password) < 6:
                st.error("Password must be at least 6 characters.")
            else:
                try:
                    result = auth.sign_up(email, password)
                    if result.session is None:
                        st.success("Account created! Check your email to confirm, then log in.")
                    else:
                        st.success("Account created! You can log in now.")
                except Exception as e:
                    st.error(f"Couldn't sign up: {e}")

    st.info(
        "This tool provides general educational information about lab results. "
        "It is not medical advice and does not replace a licensed clinician.",
        icon="ℹ️",
    )


# --------------------------------------------------------------------------
# Sidebar: past sessions + account controls
# --------------------------------------------------------------------------
def render_sidebar(client, user_id: str):
    with st.sidebar:
        st.markdown(f"**Signed in as**\n\n{auth.current_user()['email']}")

        if st.button("➕ New session", use_container_width=True):
            st.session_state.active_session_id = None
            st.session_state.pop("messages", None)
            st.rerun()

        st.divider()
        st.caption("Past sessions")

        sessions = db.list_sessions(client, user_id)
        if not sessions:
            st.caption("No sessions yet -- upload a report to get started.")

        for s in sessions:
            created = s.get("created_at", "")[:10]
            label = f"{s['title']}"
            is_active = st.session_state.get("active_session_id") == s["id"]
            cols = st.columns([5, 1])
            with cols[0]:
                if st.button(
                    ("📄 " if not is_active else "👉 ") + label,
                    key=f"open_{s['id']}",
                    help=created,
                    use_container_width=True,
                ):
                    st.session_state.active_session_id = s["id"]
                    st.session_state.pop("messages", None)
                    st.rerun()
            with cols[1]:
                if st.button("🗑️", key=f"del_{s['id']}", help="Delete session"):
                    db.delete_session(client, s["id"])
                    if is_active:
                        st.session_state.active_session_id = None
                        st.session_state.pop("messages", None)
                    st.rerun()

        st.divider()
        if st.button("Log out", use_container_width=True):
            auth.sign_out()
            st.rerun()


# --------------------------------------------------------------------------
# Upload + analyze flow (no active session yet)
# --------------------------------------------------------------------------
def render_upload(client, user_id: str):
    st.title("🩺 New health check-in")
    st.write("Upload a PDF of your blood test results to get a plain-language summary.")

    uploaded = st.file_uploader("Blood test report (PDF)", type=["pdf"])

    if uploaded is not None:
        if st.button("Analyze report", type="primary"):
            with st.status("Reading your report...", expanded=True) as status:
                try:
                    report_text = extract_text_from_pdf(uploaded.read())
                except EmptyPdfTextError as e:
                    status.update(label="Couldn't read this PDF", state="error")
                    st.error(str(e))
                    return
                except ValueError as e:
                    status.update(label="Couldn't read this PDF", state="error")
                    st.error(str(e))
                    return

                status.write("Extracted text from PDF ✅")
                status.write("Creating session...")
                title = f"{uploaded.name.rsplit('.', 1)[0]} - {dt.date.today().isoformat()}"
                session_row = db.create_session(
                    client, user_id, title, uploaded.name, report_text
                )

                status.write("Analyzing with Llama 3.3 on Groq...")
                try:
                    analysis = ai.analyze_report(report_text)
                except Exception as e:
                    status.update(label="Analysis failed", state="error")
                    st.error(f"The AI analysis failed: {e}")
                    return

                db.save_analysis(client, session_row["id"], analysis)
                status.update(label="Done!", state="complete")

            st.session_state.active_session_id = session_row["id"]
            st.session_state.pop("messages", None)
            st.rerun()

    st.info(
        "This tool provides general educational information about lab results. "
        "It is not medical advice and does not replace a licensed clinician.",
        icon="ℹ️",
    )


# --------------------------------------------------------------------------
# Analysis + chat flow (active session selected)
# --------------------------------------------------------------------------
def render_session(client, session_id: str):
    session = db.get_session(client, session_id)
    if session is None:
        st.error("That session couldn't be found.")
        st.session_state.active_session_id = None
        return

    st.title(session["title"])
    st.caption(f"Report file: {session.get('report_filename', 'unknown')}")

    with st.expander("📋 Full analysis", expanded=True):
        st.markdown(session.get("analysis") or "_Analysis not available._")

    st.divider()
    st.subheader("💬 Ask about your results")

    if "messages" not in st.session_state:
        st.session_state.messages = db.list_messages(client, session_id)

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    prompt = st.chat_input("Ask a follow-up question about this report...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        db.add_message(client, session_id, "user", prompt)
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                reply = st.write_stream(
                    ai.stream_chat_reply(
                        session.get("report_text", ""),
                        session.get("analysis", ""),
                        st.session_state.messages[:-1],
                        prompt,
                    )
                )
            except Exception as e:
                reply = f"Sorry, something went wrong reaching the AI: {e}"
                st.markdown(reply)

        st.session_state.messages.append({"role": "assistant", "content": reply})
        db.add_message(client, session_id, "assistant", reply)

    st.caption(
        "This tool provides general educational information, not medical advice. "
        "Always confirm important decisions with a licensed clinician."
    )


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def main():
    if not auth.is_authenticated():
        render_login()
        return

    client = auth.get_client()
    user_id = auth.current_user()["id"]

    render_sidebar(client, user_id)

    active_session_id = st.session_state.get("active_session_id")
    if active_session_id:
        render_session(client, active_session_id)
    else:
        render_upload(client, user_id)


if __name__ == "__main__":
    main()
