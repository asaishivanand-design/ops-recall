import json, os, requests, streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
HS_KEY = os.getenv("HINDSIGHT_API_KEY", "")
HS_BANK = os.getenv("HINDSIGHT_BANK", "ops-recall")
HS_BASE = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai").rstrip("/")
GROQ_KEY = os.getenv("GROQ_API_KEY", "")

st.set_page_config(page_title="OpsRecall — Incident Agent", layout="wide")
st.title("OpsRecall: Incident Response Agent")

def get_hs_client():
    try:
        from hindsight_client import Hindsight
        return Hindsight(base_url=HS_BASE, api_key=HS_KEY)
    except Exception:
        return None

def hs_headers():
    return {"Authorization": f"Bearer {HS_KEY}", "Content-Type": "application/json"}

def retain_incident(inc: dict):
    text = (
        f"[{inc['id']}] service={inc['service']} error={inc['error']} "
        f"failed_attempt={inc['bad_attempt']} root_cause={inc['root_cause']} fix={inc['fix']}"
    )
    client = get_hs_client()
    if client is not None:
        for method_name in ("retain", "retain_batch"):
            fn = getattr(client, method_name, None)
            if callable(fn):
                try:
                    res = fn(bank_id=HS_BANK, content=text) if method_name == "retain" else fn(bank_id=HS_BANK, items=[{"content": text}])
                    return True, str(res)
                except Exception as e:
                    last_err = str(e)
    payload = {"items": [{"content": text, "metadata": {"incident_id": inc["id"], "service": inc["service"]}}]}
    r = None
    for path in (
        f"/v1/default/banks/{HS_BANK}/memories/retain",
        f"/v1/default/banks/{HS_BANK}/memories",
        f"/v1/banks/{HS_BANK}/retain",
    ):
        r = requests.post(f"{HS_BASE}{path}", headers=hs_headers(), json=payload, timeout=20)
        if r.ok:
            return True, r.text
    return False, f"{r.status_code}: {r.text}" if r is not None else "No response"

def recall_memories(query: str):
    client = get_hs_client()
    if client is not None and callable(getattr(client, "recall", None)):
        try:
            res = client.recall(bank_id=HS_BANK, query=query)
            return res if isinstance(res, dict) else {"results": [getattr(m, "text", str(m)) for m in getattr(res, "results", [res])]}
        except Exception as e:
            sdk_err = str(e)
    else:
        sdk_err = None
    payload = {"query": query, "top_k": 3}
    r = None
    for path in (
        f"/v1/default/banks/{HS_BANK}/memories/recall",
        f"/v1/default/banks/{HS_BANK}/recall",
    ):
        r = requests.post(f"{HS_BASE}{path}", headers=hs_headers(), json=payload, timeout=20)
        if r.ok:
            return r.json()
    return {"error": f"{r.status_code}: {r.text}" if r is not None else sdk_err or "No response"}

with open("incidents.json") as f:
    incidents = json.load(f)

col_left, col_right = st.columns([1, 2])
with col_left:
    st.subheader("1. Memory Bank")
    if st.button("Retain Seed Incidents into Hindsight"):
        for inc in incidents:
            ok, msg = retain_incident(inc)
            st.write(f"{inc['id']}: {'OK' if ok else msg}")
    use_memory = st.toggle("Hindsight Memory (Before / After)", value=True)
    model = st.selectbox("Groq Model", ["openai/gpt-oss-120b", "qwen/qwen3-32b"])

with col_right:
    st.subheader("2. Incoming Outage Log")
    log_input = st.text_area(
        "Paste alert / kernel log",
        value="payment-worker: oom-killer invoked; sudden spike in retries against redis-primary",
        height=110,
    )
    if st.button("Diagnose Incident", type="primary"):
        recalled = recall_memories(log_input) if use_memory else None
        context_block = f"\nRecalled past incidents:\n{json.dumps(recalled, indent=2)}" if use_memory else "\nMemory disabled."
        client = Groq(api_key=GROQ_KEY)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a concise SRE incident commander. Cite exact prior fixes when provided."},
                {"role": "user", "content": f"Diagnose and give exact remediation steps:\n{log_input}{context_block}"},
            ],
        )
        if use_memory:
            with st.expander("Recalled Hindsight Memories", expanded=True):
                st.json(recalled)
        st.markdown("### Diagnosis")
        st.write(resp.choices[0].message.content)