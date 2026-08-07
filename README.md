# LinkedIn Outreach Assistant

A local/manual outreach helper for contact scoring, classification, draft preparation, status tracking, and CSV/XLSX export.

## Run

Use Python 3.11+:

```powershell
python app.py
```

Then open:

```text
http://127.0.0.1:8501
```

In this Codex workspace, Python is available at:

```powershell
& 'C:\Users\alide\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' app.py
```

## Import Columns

CSV/XLSX imports work best with these columns:

```text
first_name,last_name,title,company,linkedin_url,email,location,source,notes
```

## Manual-Only Guardrails

This app does not:

- auto-send messages
- auto-connect
- scrape LinkedIn
- automate browser actions against LinkedIn
- store LinkedIn credentials

All LinkedIn activity remains manual.

## Later OpenAI Upgrade

The current message generation is template-based. Later, `messages.py` can be extended to use the OpenAI API with an optional local API key while still keeping all sending/copying manual.
