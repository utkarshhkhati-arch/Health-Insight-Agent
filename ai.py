import os
import streamlit as st
from groq import Groq

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

ANALYSIS_SYSTEM_PROMPT = """You are a knowledgeable health-information assistant helping a \
layperson understand their own blood test report. You are NOT a doctor, and your output must \
never be presented as a diagnosis or a treatment recommendation.

Given the raw extracted text of a blood test PDF, produce a clear, well-organized markdown \
report with exactly these sections:

## Summary
2-4 sentences in plain language describing the overall picture.

## Key Findings
A markdown table with columns: Marker | Result | Reference Range | Status. Status is one of \
Low / Normal / High / Unknown. Include every test value you can find in the report -- do not \
skip normal ones.

## What This Could Mean
For each out-of-range marker, 1-2 plain-language sentences on what it can commonly indicate. \
Use cautious, non-diagnostic language such as "can be associated with" or "may suggest", never \
definitive claims.

## Questions to Ask Your Doctor
A bullet list of 3-6 specific, useful questions the person could bring to a follow-up \
appointment.

## Disclaimer
A short reminder that this is educational information only, not a diagnosis, and that a \
licensed clinician should interpret these results in the context of their full health history.

Only report values that actually appear in the text -- never invent numbers."""

CHAT_SYSTEM_PROMPT_TEMPLATE = """You are a knowledgeable health-information assistant. The \
user previously uploaded a blood test report and already received the analysis shown below. \
Answer their follow-up questions using that context. Be specific and clear, but never provide \
a diagnosis and never tell them to start, stop, or change a medication or dosage -- always \
point decisions like that back to their doctor. If a question falls outside what this report \
can tell them, say so honestly instead of guessing.

--- REPORT TEXT (extracted from the uploaded PDF) ---
{report_text}

--- ANALYSIS ALREADY SHOWN TO THE USER ---
{analysis}
"""


def _client() -> Groq:
    if not GROQ_API_KEY:
        st.error("Missing GROQ_API_KEY. Check your .env file.")
        st.stop()
    return Groq(api_key=GROQ_API_KEY)


def analyze_report(report_text: str) -> str:
    client = _client()
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Here is the extracted report text:\n\n{report_text}",
            },
        ],
        temperature=0.3,
        max_tokens=2048,
    )
    return completion.choices[0].message.content


def stream_chat_reply(report_text: str, analysis: str, history: list, user_message: str):
    """Generator of text chunks, suitable for st.write_stream."""
    client = _client()
    system_prompt = CHAT_SYSTEM_PROMPT_TEMPLATE.format(
        report_text=report_text, analysis=analysis
    )
    messages = [{"role": "system", "content": system_prompt}]
    for m in history:
        messages.append({"role": m["role"], "content": m["content"]})
    messages.append({"role": "user", "content": user_message})

    stream = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.4,
        max_tokens=1024,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
