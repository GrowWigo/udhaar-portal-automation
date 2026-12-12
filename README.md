# Udhaar Portal – Collection Reminder Automation

Daily MIS padhta hai → har loan ka T (Repayment Date) nikalta hai → rules ke hisaab se
WhatsApp (AiSensy) / SMS (PRPSMS) / Email bhejta hai. Cadence `config/rules.yaml` me hai (naya day/message = ek row).

## Quick start (mock = koi real message nahi jaata)
```bash
pip install -r requirements.txt
cp .env.example .env
python run.py run --dry-run --date 2026-12-12   # plan dekho
python run.py run --date 2026-12-12             # mock send -> output/outbox.jsonl
python run.py followup --date 2026-12-12        # call/tracing lists -> output/followup_*/
python -m pytest
```
## Flow
cleaning → status map (OPEN / PART_PAYMENT / SKIP) → d = run_date − T → message select → variables → channel validity → duplicate guard (send log) → send + 3 retries → summary + WhatsApp alert.
Preflight fail (MIS/columns/templates/keys/time-window 8-19 IST) → run block + alert + exit 1.

## Go-live checklist
1. `.env` (ya GitHub Secrets) me AiSensy / PRPSMS / SMTP / alert number daalo.
2. `config/templates.yaml` me approved templates/campaign names + param order daalo. PRPSMS adapter (`channels/sms.py`) docs se confirm karo.
3. Pehle `MODE=live` + `TEST_ALLOWLIST=<apna number>` se test karo.
4. SOURCE=gsheet + service account; send log ko Sheet/DB me shift karo (GitHub Actions me har run fresh hota hai, csv persist nahi hota).
5. Dummy data: `tools/make_dummy_data.py` real MIS ke mobile/email fake kar deta hai.
