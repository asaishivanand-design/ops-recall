# OpsRecall — Incident Response Agent

An incident-response prototype that pairs **Hindsight** memory (`retain` / `recall`) with **Groq** LLMs inside a Streamlit UI so on-call engineers can compare stateless guesses (**Memory OFF**) against prior post-mortem recall (**Memory ON**).

## Setup
1. Install dependencies:
   ```bash
   pip install streamlit groq python-dotenv requests hindsight-client
   ```
2. Create `.env` (excluded via `.gitignore`):
   ```env
   HINDSIGHT_API_KEY=your_hindsight_key
   HINDSIGHT_BANK=ops-recall
   HINDSIGHT_BASE_URL=[https://api.hindsight.ai](https://api.hindsight.ai)
   GROQ_API_KEY=your_groq_key
   ```
3. Run:
   ```bash
   python -m streamlit run app.py
   ```

## Verified Before / After (Payment Worker OOM + Redis Retry Storm)
- **Memory OFF (Before):** Generic triage (`REDIS_POOL_SIZE=20`, `REDIS_MAX_RETRIES=3`, `kubectl rollout restart`) without recalling the prior `systemd` restart or commit `a4f91b`.
- **Memory ON (After):** Recalled `INC-101` memories (`payment-worker`, PID `4812`, Redis connection pool exhaustion during retry storm), anchored remediation on rolling back `a4f91b`, `max_connections=120`, and jittered backoff (`tenacity`).
