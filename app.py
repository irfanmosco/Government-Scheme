"""Streamlit frontend for the Government Scheme & Eligibility Assistant."""
import os
import uuid

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Scheme & Eligibility Assistant", page_icon="🏛️", layout="wide")

# ---- Session handling: each browser session gets its own ID -> its own memory on the backend
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.messages = []  # list of {"role", "content", "sources"}
sid = st.session_state.session_id


def api(method: str, path: str, **kw):
    try:
        r = requests.request(method, f"{API_URL}{path}", timeout=120, **kw)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        st.error(f"Backend error: {e}")
        return None


# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("📄 Knowledge Base")
    st.caption("Upload scheme guidelines (PDF / TXT / DOCX), e.g. Kerala or Central scholarship schemes.")
    files = st.file_uploader("Upload documents", type=["pdf", "txt", "docx"], accept_multiple_files=True)
    if st.button("Process documents", disabled=not files, use_container_width=True):
        with st.spinner("Reading, chunking and embedding..."):
            payload = [("files", (f.name, f.getvalue(), f.type)) for f in files]
            res = api("POST", "/upload", files=payload)
        if res:
            for r in res["results"]:
                (st.success if r["status"] == "indexed" else st.error)(
                    f"{r['file']}: {r['status']} ({r['chunks']} chunks)")
            st.info(f"Total chunks in knowledge base: {res['total_chunks_in_kb']}")

    st.divider()
    st.header("💬 Chat")
    if st.button("🗑️ Clear chat / Reset", use_container_width=True):
        api("POST", "/reset", json={"session_id": sid})
        st.session_state.messages = []
        st.rerun()
    st.caption(f"Session ID: `{sid[:8]}`")

    if st.button("📜 Reload history from server", use_container_width=True):
        data = api("GET", f"/history/{sid}")
        if data:
            st.session_state.messages = [
                {"role": m["role"], "content": m["content"], "sources": []} for m in data["messages"]]
            st.rerun()

    st.divider()
    st.caption("ℹ️ Information assistant only. Always verify final eligibility with the official department.")

# ---------------- Main chat area ----------------
st.title("🏛️ Government Scheme & Eligibility Assistant")
st.caption("Ask about eligibility, required documents and how to apply — answers come from your uploaded guidelines.")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            with st.expander("📎 Sources"):
                for s in m["sources"]:
                    st.write(f"- {s['file']}" + (f" (page {s['page']})" if s.get("page") else ""))

# Suggested prompts for an empty chat (matches the demo flow)
if not st.session_state.messages:
    st.markdown("**Try:**")
    c1, c2, c3 = st.columns(3)
    quick = None
    if c1.button("Am I eligible for this scheme?"):
        quick = "I am a 19-year-old OBC student from Kerala with family income of ₹2 lakh. Am I eligible for this scheme?"
    if c2.button("What documents do I need?"):
        quick = "What documents do I need to apply?"
    if c3.button("Where do I apply?"):
        quick = "Where and how do I apply?"
else:
    quick = None

prompt = st.chat_input("Ask about a scheme, e.g. 'Am I eligible for the post-matric scholarship?'") or quick
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt, "sources": []})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Searching documents..."):
            res = api("POST", "/chat", json={"session_id": sid, "question": prompt})
        if res:
            st.markdown(res["answer"])
            if res["sources"]:
                with st.expander("📎 Sources"):
                    for s in res["sources"]:
                        st.write(f"- {s['file']}" + (f" (page {s['page']})" if s.get("page") else ""))
            st.session_state.messages.append(
                {"role": "assistant", "content": res["answer"], "sources": res["sources"]})
