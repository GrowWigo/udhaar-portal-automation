# Udhaar Portal – Collections Automation

Daily MIS padhta hai → har loan ka T (Repayment Date) nikalta hai → rules ke hisaab se
**WhatsApp (AiSensy) / SMS (PRPSMS) / Email** bhejta hai. Saath me web dashboard aur API.

```
frontend/      Dashboard UI (vanilla JS, build step nahi)
src/udhaar/    Backend: engine (cleaner, status, rules, variables, channels, sendlog, followup)
               + api.py (FastAPI) + service.py + cli.py
config/        rules.yaml (cadence, %, status) · templates.yaml (message text / campaigns)
data/          mis_dummy.csv (fake mobile/email) · send_log.csv (git-ignored)
scheduler.py   Server par daily 08:30 IST trigger
tests/         engine + API tests (pytest)
```

## Run
```bash
pip install -r requirements.txt && cp .env.example .env
python run.py serve                             # http://127.0.0.1:8000 (dashboard, /docs = API)
python run.py run --dry-run --date 2026-12-17   # CLI: plan dekho
python run.py run                               # aaj ka run (MODE=mock me output/outbox.jsonl)
python run.py followup                          # call / tracing lists
python -m pytest
```
Docker: `docker compose up -d` (app + scheduler). GitHub Actions: `.github/workflows/daily.yml` (cron) aur `ci.yml` (tests).

## Dashboard
Dashboard · Loans (search/filter, aaj ke messages) · Send Log · Follow-up lists · Run Console (dry-run/live, MIS CSV upload) · Rules & Templates (YAML edit, validate + backup) · Alerts & Outbox.

## API (`/docs` par Swagger)
`GET /api/health · overview · loans · sendlog · followup · alerts` · `POST /api/run` · `GET/PUT /api/config/{rules|templates}` · `POST /api/mis/upload`.
Auth: header `Authorization: Bearer <ADMIN_TOKEN>`. Live mode me `ADMIN_TOKEN` zaroori hai.

## Engine flow
cleaning → status map (OPEN / PART_PAYMENT / SKIP) → d = run_date − T → message select (rules.yaml) → variables → channel validity → duplicate guard → send + 3 retries → summary + WhatsApp alert.
Preflight fail (MIS / columns / templates / keys / 8–19 IST window) → run block + alert + exit 1.

## Go-live checklist
1. `.env` / GitHub Secrets: AiSensy, PRPSMS, SMTP, alert number, `ADMIN_TOKEN`.
2. `templates.yaml`: approved templates + AiSensy campaign names / param order. PRPSMS adapter (`channels/sms.py`) docs se confirm.
3. `MODE=live` + `TEST_ALLOWLIST=<apna number>` se pehle test.
4. `SOURCE=gsheet` + service account. Send-log ko Sheet/DB me shift karo (Actions me csv persist nahi hota; Docker/server par volume me persist hota hai).
5. Dashboard internet par expose karna ho to HTTPS reverse proxy ke peeche, strong `ADMIN_TOKEN`.

## Google Sheet setup (MIS + send-log)
1. Google Cloud me **service account** banao, Sheets API enable karo, JSON key download karo.
2. MIS wali Sheet ko service account ke email ke saath **Editor** share karo (send-log tab usi Sheet me ban jaata hai).
3. Env/Secrets: `SOURCE=gsheet`, `GSHEET_ID=<sheet id>`, `GSHEET_TAB=<MIS tab>`, `SEND_LOG_BACKEND=gsheet`,
   `GOOGLE_SERVICE_ACCOUNT_JSON=<poori JSON ek line me>` (server par file `service_account.json` bhi chalegi).
4. Send-log tab `send_log` apne aap header ke saath banta hai. Live mode me Actions/Vercel par `SEND_LOG_BACKEND=csv` rakhoge to preflight run block kar dega.
