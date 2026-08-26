# Health Insights Agent

A Streamlit app where users sign up, log in, upload a blood test PDF, get an
AI-generated plain-language analysis (Groq + Llama 3.3), and then chat with
the AI about their specific results. Past sessions (report + analysis + chat
history) are saved per-user and browsable from the sidebar.

## Stack

- **UI:** Streamlit
- **Auth + Database:** Supabase (Auth for accounts, Postgres for sessions/chat, Row Level Security for isolation)
- **AI:** Groq API running Llama 3.3 70B (fast inference for both the report analysis and the chat)
- **PDF parsing:** pypdf (text-layer extraction)

## 1. Set up Supabase

1. Create a project at [supabase.com](https://supabase.com).
2. Go to **SQL Editor**, paste the contents of `supabase_schema.sql`, and run it.
   This creates the `sessions` and `chat_messages` tables and locks them down
   with Row Level Security so users can only ever see their own rows.
3. Go to **Project Settings -> API** and copy the **Project URL** and the
   **anon/public key** (not the service_role key — the app authenticates as
   the end user, and RLS does the access control).
4. Go to **Authentication -> Providers** and make sure **Email** is enabled.
   By default Supabase requires email confirmation on sign-up; you can turn
   that off in **Authentication -> Settings** for local testing if you'd
   rather skip the confirmation email step.

## 2. Get a Groq API key

Sign up at [console.groq.com](https://console.groq.com) and create an API
key. Groq's model lineup changes over time — `GROQ_MODEL` in your `.env`
lets you swap models (e.g. to a newer Llama release) without touching code.

## 3. Configure environment variables

```bash
cp .env.example .env
```

Fill in `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `GROQ_API_KEY`.

## 4. Install and run

```bash
git clone https://github.com/YOUR_USERNAME/health-insights-agent.git
cd health-insights-agent
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Pushing this to GitHub

This project already has a local git repo with an initial commit and a
`.gitignore` that keeps `.env` / `.streamlit/secrets.toml` out of version
control. To push it to your own GitHub repo:

```bash
gh repo create health-insights-agent --private --source=. --remote=origin
git push -u origin main
```

(No `gh` CLI? Create an empty repo on github.com first, then:)

```bash
git remote add origin https://github.com/YOUR_USERNAME/health-insights-agent.git
git branch -M main
git push -u origin main
```

Double-check `git status` shows `.env` as untracked/ignored before your
first push — it holds real credentials and should never be committed.

## Deploying on Streamlit Community Cloud

1. Push the repo to GitHub (above), then go to
   [share.streamlit.io](https://share.streamlit.io) and point it at
   `app.py` in your repo.
2. In the app's **Settings -> Secrets**, paste the contents of
   `.streamlit/secrets.toml.example` with your real values filled in.
   `utils/config.py` checks `st.secrets` automatically, so no code changes
   are needed — the same codebase runs locally off `.env` and in the cloud
   off `st.secrets`.

## How it fits together

- `app.py` — page routing: login/signup screen, sidebar of past sessions,
  the upload+analyze screen, and the analysis+chat screen.
- `utils/auth.py` — creates a Supabase client **per browser session**
  (important: not cached globally, so one user's login can't leak into
  another visitor's session on the same server) and wraps sign up / sign in
  / sign out.
- `utils/db.py` — reads/writes the `sessions` and `chat_messages` tables.
  Access control is enforced server-side by Supabase RLS policies, not by
  this code.
- `utils/pdf_utils.py` — extracts text from the uploaded PDF; raises a clear
  error if the PDF has no text layer (e.g. it's a scanned image).
- `utils/ai.py` — two Groq calls: `analyze_report()` (one-shot, structured
  markdown report) and `stream_chat_reply()` (streaming, with the report
  text + prior analysis injected as system-prompt context so follow-up
  questions stay grounded in the user's actual results).

## Notes & things to consider before shipping this for real

- **This is informational, not medical advice** — the system prompts and UI
  both say so, and the chat prompt is instructed to never suggest starting,
  stopping, or changing medication. Keep that framing if you extend it.
- **Scanned PDFs** (photos or image-only exports) won't work out of the box
  since `pypdf` only reads text layers. Adding OCR (e.g. `pytesseract`) is a
  natural next step if that's a common case for your users.
- **Very long reports**: extremely long PDFs could exceed the model's
  context window. For most single blood-panel PDFs this won't be an issue,
  but for large multi-report uploads consider chunking or summarizing before
  sending to Groq.
- **Rate limits / cost**: Groq's free tier has request-per-minute limits;
  keep that in mind for the chat's streaming calls under heavy usage.
