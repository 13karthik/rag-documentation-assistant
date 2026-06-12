"""
RAG Technical Documentation Assistant — Streamlit UI
"""

import uuid
import requests
import streamlit as st

API_BASE = "http://localhost:8000"

# ─────────────────────────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="RAG Docs Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── app background ── */
[data-testid="stAppViewContainer"] { background:#0d1117; }
[data-testid="stSidebar"]          { background:#161b27; border-right:1px solid #21262d; }
section.main > div                 { padding-top: 1rem; }

/* ── hide Streamlit default avatars entirely ── */
[data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"] { display: none !important; }

/* ── message bubbles ── */
.msg-user {
    display: flex;
    justify-content: flex-end;
    margin: 10px 0;
}
.msg-user .bubble {
    background: #1f6feb;
    color: #e6edf3;
    border-radius: 18px 18px 4px 18px;
    padding: 12px 18px;
    max-width: 70%;
    font-size: 0.95rem;
    line-height: 1.55;
    box-shadow: 0 2px 8px rgba(0,0,0,.4);
}

.msg-bot {
    display: flex;
    justify-content: flex-start;
    align-items: flex-start;
    gap: 10px;
    margin: 10px 0;
}
.bot-avatar {
    background: #21262d;
    border: 1.5px solid #30363d;
    border-radius: 50%;
    width: 36px; height: 36px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.1rem;
    flex-shrink: 0;
    margin-top: 2px;
}
.msg-bot .bubble {
    background: #161b22;
    color: #c9d1d9;
    border: 1px solid #21262d;
    border-radius: 4px 18px 18px 18px;
    padding: 14px 18px;
    max-width: 75%;
    font-size: 0.94rem;
    line-height: 1.6;
    box-shadow: 0 2px 8px rgba(0,0,0,.3);
}

/* ── pipeline step cards ── */
.step-card {
    background: #161b22;
    border: 1px solid #21262d;
    border-left: 3px solid #1f6feb;
    border-radius: 0 8px 8px 0;
    padding: 12px 16px;
    margin: 6px 0;
    font-size: 0.88rem;
}
.step-card .step-title {
    color: #58a6ff;
    font-weight: 700;
    font-size: 0.80rem;
    letter-spacing: .08em;
    text-transform: uppercase;
    margin-bottom: 6px;
}
.step-card p { color: #8b949e; margin: 0; }

/* ── badge ── */
.badge {
    display: inline-block;
    padding: 2px 9px;
    border-radius: 12px;
    font-size: 0.75rem;
    font-weight: 600;
    margin-right: 5px;
}
.b-blue   { background:#0d2340; color:#58a6ff; border:1px solid #1f6feb; }
.b-green  { background:#0d2a1a; color:#3fb950; border:1px solid #238636; }
.b-orange { background:#2d1a00; color:#e3b341; border:1px solid #bb8009; }
.b-purple { background:#1a0d2e; color:#a371f7; border:1px solid #6e40c9; }
.b-red    { background:#2d0d0d; color:#f85149; border:1px solid #b91c1c; }
.b-gray   { background:#21262d; color:#8b949e; border:1px solid #30363d; }

/* ── source chip ── */
.src-chip {
    display: inline-block;
    background: #0d2340;
    border: 1px solid #1f6feb;
    border-radius: 6px;
    padding: 2px 10px;
    font-size: 0.78rem;
    color: #58a6ff;
    margin: 2px 3px;
    font-family: monospace;
}

/* ── doc row ── */
.doc-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #161b22;
    border: 1px solid #21262d;
    border-radius: 8px;
    padding: 10px 14px;
    margin: 5px 0;
}
.doc-row .doc-title { color:#c9d1d9; font-weight:600; font-size:0.9rem; }
.doc-row .doc-meta  { color:#484f58; font-size:0.78rem; }

/* ── metric override ── */
[data-testid="metric-container"] {
    background:#161b22; border:1px solid #21262d;
    border-radius:8px; padding:10px 14px;
}

/* ── progress bar custom ── */
.prog-wrap { background:#21262d; border-radius:4px; height:6px; margin-top:4px; }
.prog-fill { background:#1f6feb; border-radius:4px; height:6px; }

/* ── sidebar label ── */
.sl { font-size:0.72rem; color:#484f58; text-transform:uppercase;
      letter-spacing:.07em; margin-bottom:4px; margin-top:8px; }

/* ── hero ── */
.hero {
    background:linear-gradient(135deg,#0d1f38 0%,#0d1117 100%);
    border:1px solid #21262d; border-radius:12px;
    padding:24px 28px; margin-bottom:20px;
}
.hero h2 { margin:0 0 6px; color:#e6edf3; font-size:1.55rem; }
.hero p  { margin:0; color:#8b949e; font-size:0.9rem; line-height:1.6; }

/* ── thinking dots ── */
.thinking { color:#58a6ff; font-style:italic; font-size:0.9rem; }

/* ── input box style ── */
[data-testid="stChatInput"] textarea {
    background:#161b22 !important;
    border:1px solid #30363d !important;
    color:#c9d1d9 !important;
    border-radius:10px !important;
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# Session state
# ─────────────────────────────────────────────────────────────────────────────
_defaults = {
    "messages":        [],   # {"role","content","sources","trace"}
    "session_id":      str(uuid.uuid4()),
    "last_question":   "",
    "last_answer":     "",
    "feedback_sent":   False,
    "pending_answer":  None,
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _get(path, timeout=5):
    return requests.get(f"{API_BASE}{path}", timeout=timeout)

def _post(path, **kw):
    return requests.post(f"{API_BASE}{path}", **kw)

def badge(text, cls):
    return f'<span class="badge {cls}">{text}</span>'

_qt_cls = {"Conceptual":"b-blue","How-To":"b-green",
           "Troubleshooting":"b-orange","API Reference":"b-purple"}
_gc_cls = {"supported":"b-green","unsupported":"b-red","not_checked":"b-gray"}

def qt_badge(qt):  return badge(qt or "—", _qt_cls.get(qt, "b-blue"))
def gc_badge(gc):  return badge(gc or "—", _gc_cls.get(gc, "b-gray"))

def render_user_bubble(text):
    st.markdown(
        f'<div class="msg-user"><div class="bubble">{text}</div></div>',
        unsafe_allow_html=True,
    )

def render_bot_bubble(text, sources=None, trace=None):
    import html as _h
    body = _h.escape(text).replace("\n", "<br>")
    # keep markdown-style bold **x**
    import re
    body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", body)
    # inline citations like [Source: x.md]
    body = re.sub(
        r"\[Source:\s*(.+?)\]",
        r'<span class="src-chip">📄 \1</span>',
        body,
    )

    chip_html = ""
    if sources:
        chip_html = "".join(f'<span class="src-chip">📄 {s}</span>' for s in sources)

    badge_html = ""
    if trace:
        qt = trace.get("query_type","")
        gc = trace.get("hallucination_check","")
        rc = trace.get("retry_count", 0)
        if qt: badge_html += qt_badge(qt)
        if gc: badge_html += gc_badge(gc)
        if rc: badge_html += badge(f"{rc} retry", "b-orange")

    meta_row = ""
    if chip_html or badge_html:
        meta_row = f'<div style="margin-top:10px;line-height:2;">{badge_html}{chip_html}</div>'

    st.markdown(f"""
<div class="msg-bot">
  <div class="bot-avatar">🤖</div>
  <div class="bubble">
    {body}
    {meta_row}
  </div>
</div>
""", unsafe_allow_html=True)

def send_feedback(rating, comment=""):
    try:
        _post("/feedback", json={
            "question":   st.session_state.last_question,
            "answer":     st.session_state.last_answer,
            "rating":     rating,
            "comment":    comment,
            "session_id": st.session_state.session_id,
        }, timeout=5)
    except Exception:
        pass

# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🤖 RAG Assistant")
    st.caption("LangGraph · ChromaDB · FastAPI")
    st.divider()

    # API status
    try:
        h = _get("/health").json()
        prov = h.get("llm_provider","?").upper()
        emb  = h.get("embedding_model","").split("/")[-1]
        st.success(f"✅ API online · **{prov}**")
        st.caption(f"Embed: `{emb}`")
    except Exception:
        st.error("❌ API offline")
        st.code("uvicorn app.main:app --reload", language="bash")

    st.divider()

    # Corpus summary
    st.markdown('<div class="sl">Knowledge Base</div>', unsafe_allow_html=True)
    try:
        dr    = _get("/documents").json()
        total = dr.get("total_chunks", 0)
        docs  = dr.get("documents", [])
        c1, c2 = st.columns(2)
        c1.metric("Docs", len(docs))
        c2.metric("Chunks", total)
        for d in docs:
            st.markdown(
                f'<div class="doc-row">'
                f'<span class="doc-title">📄 {d["name"]}</span>'
                f'<span class="doc-meta">{d["chunk_count"]} chunks</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
    except Exception:
        st.info("Load failed — is the API running?")

    st.divider()

    # Ingest
    st.markdown('<div class="sl">Add Document</div>', unsafe_allow_html=True)
    t1, t2 = st.tabs(["📁 Upload", "🔗 URL"])
    with t1:
        up = st.file_uploader("Markdown / Text", type=["md","txt"],
                              label_visibility="collapsed")
        if st.button("Ingest File", use_container_width=True) and up:
            with st.spinner("Ingesting…"):
                try:
                    r = _post("/ingest",
                              files={"file":(up.name, up.getvalue(), "text/plain")},
                              timeout=60)
                    d = r.json()
                    st.success(f"✅ {d['filename']} · {d['chunks_added']} chunks") if r.ok \
                        else st.error(d.get("detail", r.text))
                    if r.ok: st.rerun()
                except Exception as e: st.error(str(e))
    with t2:
        url_v = st.text_input("URL", placeholder="https://…",
                              label_visibility="collapsed")
        if st.button("Ingest URL", use_container_width=True) and url_v:
            with st.spinner("Fetching…"):
                try:
                    r = _post("/ingest", data={"url": url_v}, timeout=60)
                    d = r.json()
                    st.success(f"✅ {d['filename']} · {d['chunks_added']} chunks") if r.ok \
                        else st.error(d.get("detail", r.text))
                    if r.ok: st.rerun()
                except Exception as e: st.error(str(e))

    st.divider()

    # Pipeline legend
    st.markdown('<div class="sl">Pipeline Steps</div>', unsafe_allow_html=True)
    steps_md = """
| # | Node | Role |
|---|------|------|
| 1 | 🔍 Query Analysis | Rewrite + classify |
| 2 | 📦 Retrieval | ChromaDB top-5 |
| 3 | ⚖️ Doc Grading | Relevance filter |
| ↻ | 🔄 Retry Rewrite | Alt query angle |
| 4 | ✍️ Generation | Cited answer |
| 5 | 🛡️ Hallucination | Self-RAG verify |
"""
    st.markdown(steps_md)

    st.divider()
    if st.button("🗑 Clear conversation", use_container_width=True):
        for k in ["messages","last_question","last_answer","feedback_sent","pending_answer"]:
            st.session_state[k] = [] if k == "messages" else (None if k == "pending_answer" else "")
        st.session_state.feedback_sent = False
        st.session_state.session_id = str(uuid.uuid4())
        st.rerun()
    st.caption(f"Session `{st.session_state.session_id[:12]}…`")

# ─────────────────────────────────────────────────────────────────────────────
# MAIN AREA — Tabs
# ─────────────────────────────────────────────────────────────────────────────
tab_chat, tab_pipeline, tab_kb = st.tabs(["💬 Chat", "🔬 Pipeline Trace", "📚 Knowledge Base"])

# ═════════════════════════════════════════════
# TAB 1 — CHAT
# ═════════════════════════════════════════════
with tab_chat:

    # Hero
    st.markdown("""
<div class="hero">
  <h2>🤖 Technical Documentation Assistant</h2>
  <p>
    Ask anything about <b>FastAPI</b>, <b>LangGraph</b>, or <b>Pydantic</b>.<br>
    Every answer is retrieved, graded for relevance, generated, and verified for hallucinations
    by a self-corrective <b>LangGraph</b> pipeline.
  </p>
</div>
""", unsafe_allow_html=True)

    # Example question chips
    examples = [
        "What is dependency injection in FastAPI?",
        "How do I add conditional edges in LangGraph?",
        "What does model_dump() do in Pydantic?",
        "How do I handle file uploads in FastAPI?",
        "How do I stream LangGraph graph output?",
    ]
    st.markdown("**Try an example:**")
    ecols = st.columns(len(examples))
    chosen = None
    for i, ex in enumerate(examples):
        if ecols[i].button(ex[:30] + "…", key=f"ex_{i}", use_container_width=True):
            chosen = ex

    st.divider()

    # ── Render conversation history ──
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            render_user_bubble(msg["content"])
        else:
            render_bot_bubble(
                msg["content"],
                sources=msg.get("sources"),
                trace=msg.get("trace"),
            )

    # ── Handle input (typed OR example chip) ──
    typed = st.chat_input("Ask a question about the documentation…")
    prompt = chosen or typed

    if prompt:
        st.session_state.last_question = prompt
        st.session_state.feedback_sent = False

        # Immediately show user bubble
        render_user_bubble(prompt)
        st.session_state.messages.append({"role": "user", "content": prompt})

        # Thinking placeholder
        thinking_ph = st.empty()
        thinking_ph.markdown(
            '<div class="msg-bot">'
            '<div class="bot-avatar">🤖</div>'
            '<div class="bubble"><span class="thinking">⏳ Running pipeline…</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        try:
            resp = _post("/query", json={
                "question":   prompt,
                "session_id": st.session_state.session_id,
            }, timeout=180)
            thinking_ph.empty()

            if resp.ok:
                data    = resp.json()
                answer  = data.get("answer", "No answer returned.")
                sources = data.get("sources", [])
                trace   = {
                    "query_type":          data.get("query_type", ""),
                    "rewritten_query":     data.get("rewritten_query", ""),
                    "retry_count":         data.get("retry_count", 0),
                    "hallucination_check": data.get("hallucination_check", ""),
                }
                st.session_state.last_answer = answer
                st.session_state.messages.append({
                    "role":    "assistant",
                    "content": answer,
                    "sources": sources,
                    "trace":   trace,
                })
                render_bot_bubble(answer, sources=sources, trace=trace)
            else:
                err = resp.json().get("detail", resp.text)
                thinking_ph.error(f"API error: {err}")

        except requests.exceptions.ConnectionError:
            thinking_ph.empty()
            st.error("Cannot reach API — run: `uvicorn app.main:app --reload`")
        except Exception as exc:
            thinking_ph.empty()
            st.error(f"Error: {exc}")

        st.rerun()

    # ── Feedback row ──
    if st.session_state.last_answer and not st.session_state.feedback_sent:
        st.divider()
        st.markdown("**Was this helpful?**")
        fb1, fb2, fb3 = st.columns([1, 1, 4])
        with fb1:
            if st.button("👍 Yes", use_container_width=True, key="fb_up"):
                send_feedback("up")
                st.session_state.feedback_sent = True
                st.toast("Thanks!", icon="👍")
                st.rerun()
        with fb2:
            if st.button("👎 No", use_container_width=True, key="fb_dn"):
                send_feedback("down")
                st.session_state.feedback_sent = True
                st.toast("Noted!", icon="🔧")
                st.rerun()
        with fb3:
            com = st.text_input("Comment", placeholder="What was missing?",
                                label_visibility="collapsed", key="fb_comment")
            if st.button("Submit", key="fb_sub") and com:
                send_feedback("down", com)
                st.session_state.feedback_sent = True
                st.toast("Saved!", icon="✅")
                st.rerun()

# ═════════════════════════════════════════════
# TAB 2 — PIPELINE TRACE
# ═════════════════════════════════════════════
with tab_pipeline:
    st.markdown("### 🔬 Pipeline Trace")

    asst_msgs = [m for m in st.session_state.messages if m["role"] == "assistant"]
    user_msgs = [m for m in st.session_state.messages if m["role"] == "user"]

    if not asst_msgs:
        st.info("Ask a question in Chat to see a full pipeline trace here.")
    else:
        last_a = asst_msgs[-1]
        last_u = user_msgs[-1] if user_msgs else {"content": "—"}
        trace  = last_a.get("trace", {})

        st.markdown(f"**Question:** {last_u['content']}")
        st.divider()

        # Step 1
        qt = trace.get("query_type","—")
        rq = trace.get("rewritten_query","—")
        st.markdown(f"""
<div class="step-card">
  <div class="step-title">Step 1 · Query Analysis</div>
  <p>
    <b>Type:</b> {qt_badge(qt)}<br>
    <b>Rewritten query sent to ChromaDB:</b><br>
    <code style="background:#0d1117;padding:4px 8px;border-radius:4px;color:#58a6ff;">{rq}</code>
  </p>
</div>
""", unsafe_allow_html=True)

        # Step 2–3
        rc = trace.get("retry_count", 0)
        if rc == 0:
            grade_msg = badge("Relevant docs found on first retrieval", "b-green")
        elif rc < 2:
            grade_msg = badge(f"Found after {rc} query rewrite(s)", "b-orange")
        else:
            grade_msg = badge("Max retries reached — I don't know response", "b-red")

        st.markdown(f"""
<div class="step-card">
  <div class="step-title">Steps 2–3 · Retrieval → Document Grading</div>
  <p>
    Retrieved <b>top-5</b> chunks from ChromaDB via cosine similarity.<br>
    LLM graded each chunk as <i>relevant</i> or <i>irrelevant</i>.<br>
    Retries performed: <b>{rc} / 2</b><br>
    {grade_msg}
  </p>
</div>
""", unsafe_allow_html=True)

        # Step 4
        srcs = last_a.get("sources", [])
        chip_html = "".join(f'<span class="src-chip">📄 {s}</span>' for s in srcs) if srcs else "<i>none</i>"
        st.markdown(f"""
<div class="step-card">
  <div class="step-title">Step 4 · Generation</div>
  <p>
    Answer generated using only the relevant chunks as context.<br>
    <b>Sources cited:</b> {chip_html}
  </p>
</div>
""", unsafe_allow_html=True)
        with st.expander("View full generated answer"):
            st.markdown(last_a["content"])

        # Step 5
        gc = trace.get("hallucination_check","not_checked")
        gc_desc = {
            "supported":   "✅ All claims are grounded in the retrieved context.",
            "unsupported": "⚠️ Some claims may not be fully supported by the context.",
            "not_checked": "ℹ️ Check skipped (no relevant docs or empty answer).",
        }.get(gc, "—")
        st.markdown(f"""
<div class="step-card">
  <div class="step-title">Step 5 · Hallucination Check (Self-RAG)</div>
  <p>{gc_badge(gc)} {gc_desc}</p>
</div>
""", unsafe_allow_html=True)

        # History table
        if len(asst_msgs) > 1:
            st.divider()
            st.markdown("#### 📋 All Queries This Session")
            rows = []
            for u, a in zip(user_msgs, asst_msgs):
                t = a.get("trace", {})
                rows.append({
                    "Question":   u["content"][:60] + ("…" if len(u["content"]) > 60 else ""),
                    "Type":       t.get("query_type","—"),
                    "Retries":    t.get("retry_count", 0),
                    "Grounding":  t.get("hallucination_check","—"),
                    "Rewritten":  t.get("rewritten_query","—")[:50] + "…",
                })
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ═════════════════════════════════════════════
# TAB 3 — KNOWLEDGE BASE
# ═════════════════════════════════════════════
with tab_kb:
    st.markdown("### 📚 Knowledge Base")

    try:
        dr    = _get("/documents", timeout=5).json()
        total = dr.get("total_chunks", 0)
        docs  = dr.get("documents", [])

        m1, m2, m3 = st.columns(3)
        m1.metric("Documents indexed", len(docs))
        m2.metric("Total chunks", total)
        m3.metric("Avg chunks / doc", f"{total/len(docs):.1f}" if docs else "—")

        st.divider()
        st.markdown("#### Corpus Breakdown")
        for d in docs:
            pct = round(d["chunk_count"] / total * 100) if total else 0
            st.markdown(f"""
<div class="doc-row" style="flex-direction:column;align-items:flex-start;gap:6px;">
  <div style="display:flex;justify-content:space-between;width:100%;">
    <span class="doc-title">📄 {d["name"]}</span>
    <span class="doc-meta">{d["chunk_count"]} chunks · {pct}% of corpus</span>
  </div>
  <div class="prog-wrap" style="width:100%;">
    <div class="prog-fill" style="width:{pct}%;"></div>
  </div>
</div>
""", unsafe_allow_html=True)

    except Exception as e:
        st.error(f"Could not load corpus: {e}")

    st.divider()
    st.markdown("#### ➕ Add New Document")
    kt1, kt2 = st.tabs(["📁 Upload File", "🔗 From URL"])

    with kt1:
        up2 = st.file_uploader(".md or .txt", type=["md","txt"], key="kb_up")
        if st.button("Ingest file", use_container_width=True, key="kb_up_btn") and up2:
            with st.spinner(f"Ingesting {up2.name}…"):
                try:
                    r = _post("/ingest",
                              files={"file":(up2.name, up2.getvalue(),"text/plain")},
                              timeout=60)
                    d = r.json()
                    st.success(f"✅ {d['filename']} — {d['chunks_added']} chunks added") if r.ok \
                        else st.error(d.get("detail", r.text))
                    if r.ok: st.rerun()
                except Exception as e: st.error(str(e))

    with kt2:
        url3 = st.text_input("URL", key="kb_url",
                             placeholder="https://raw.githubusercontent.com/…/README.md")
        if st.button("Fetch & ingest", use_container_width=True, key="kb_url_btn") and url3:
            with st.spinner(f"Fetching {url3}…"):
                try:
                    r = _post("/ingest", data={"url": url3}, timeout=60)
                    d = r.json()
                    st.success(f"✅ {d['filename']} — {d['chunks_added']} chunks") if r.ok \
                        else st.error(d.get("detail", r.text))
                    if r.ok: st.rerun()
                except Exception as e: st.error(str(e))

    st.divider()
    st.markdown("#### 💡 Sample Questions by Category")
    samples = [
        ("Conceptual",       "b-blue",   "What is LangGraph and how does it differ from LangChain?"),
        ("How-To",           "b-green",  "How do I add middleware to a FastAPI application?"),
        ("API Reference",    "b-purple", "What are the parameters of Pydantic's Field() function?"),
        ("How-To",           "b-green",  "How do I use dependency injection in FastAPI?"),
        ("Troubleshooting",  "b-orange", "Why does Pydantic raise a ValidationError?"),
        ("Conceptual",       "b-blue",   "What is the difference between sync and async in FastAPI?"),
        ("How-To",           "b-green",  "How do I stream output from a LangGraph graph?"),
        ("API Reference",    "b-purple", "What does model_dump() return in Pydantic v2?"),
    ]
    for qt, cls, q in samples:
        st.markdown(
            f'{badge(qt, cls)} <span style="color:#8b949e;font-size:0.9rem;">{q}</span>',
            unsafe_allow_html=True,
        )
