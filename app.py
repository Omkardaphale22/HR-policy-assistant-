"""Optional Streamlit chat UI for the HR assistant.   Run:  streamlit run app.py

The chat history lives in st.session_state, so it is temporary: it is kept while the browser tab is open and is
cleared with the "Clear chat" button or when the page is reloaded. Nothing is saved to disk.
"""
import streamlit as st

from assistant import answer
from assistant.qa import handbook_path

st.set_page_config(page_title="HR Policy Assistant", page_icon="📘", layout="centered")

EXAMPLES = [
    "How many earned leaves do I get?",
    "How many days can I work from home?",
    "What is the notice period for a manager?",
    "What is the hotel limit per night for grade G2?",
    "How do I apply for leave?",
    "Does the company pay for my gym?",
]

if "history" not in st.session_state:
    st.session_state.history = []      # list of {"role", "content", "section"}

# ---- sidebar ----------------------------------------------------------------------------------------------------
with st.sidebar:
    st.header("📘 HR Policy Assistant")
    st.caption("Answers only from the Tarangini Softworks handbook, with the section it used. "
               "If the handbook does not cover it, you get \"Please ask HR\".")
    st.subheader("Try a question")
    clicked = None
    for i, ex in enumerate(EXAMPLES):
        if st.button(ex, key=f"ex{i}", use_container_width=True):
            clicked = ex
    st.divider()
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.caption(f"{len(st.session_state.history) // 2} question(s) in this chat (temporary).")

st.title("Ask the HR handbook")

if not handbook_path().exists():
    st.error("Handbook not found. Run:  python data/generate.py --me your.email@example.com")
    st.stop()

# ---- show earlier messages ---------------------------------------------------------------------------------------
for m in st.session_state.history:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("section"):
            st.caption(f"📌 Source: section {m['section']}")

if not st.session_state.history:
    st.info("Type a question below or pick an example from the sidebar.")

# ---- new question ------------------------------------------------------------------------------------------------
question = st.chat_input("Ask about leave, work from home, travel, notice period...") or clicked
if question:
    st.session_state.history.append({"role": "user", "content": question, "section": None})
    with st.chat_message("user"):
        st.markdown(question)
    result = answer(question)
    st.session_state.history.append({"role": "assistant", "content": result["answer"], "section": result["section"]})
    with st.chat_message("assistant"):
        if result["section"]:
            st.markdown(result["answer"])
            st.caption(f"📌 Source: section {result['section']}")
        else:
            st.warning(result["answer"])
