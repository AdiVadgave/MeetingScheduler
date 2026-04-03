# AI Meeting Scheduler Agent (Mock Teams Calendar)

A small FastAPI + LangChain agent that schedules meetings from natural language using **Azure OpenAI** and a **mock in-memory calendar**.

## Features

- `POST /schedule` takes `{ "text": "..." }`.
- LangChain agent (OpenAI Functions style) calls deterministic tools:
  - get availability from mock calendar
  - compute best slot
  - create meeting
- No database. In-memory only.

## Setup

1) Create a Python 3.11+ virtualenv.

2) Install dependencies:

```powershell
pip install -r requirements.txt
```

3) Configure environment variables (PowerShell):

```powershell
$env:AZURE_OPENAI_KEY = "..."
$env:AZURE_OPENAI_ENDPOINT = "https://<your-resource>.openai.azure.com"
$env:AZURE_OPENAI_DEPLOYMENT = "gpt-4o"  # your deployment name
$env:AZURE_OPENAI_API_VERSION = "2024-02-15-preview"
```

## Run

```powershell
uvicorn app:app --reload
```

Then open: `http://127.0.0.1:8000/docs`

## Example request

```json
{
  "text": "Schedule a 45 minute meeting with Abhishek and Ganesh tomorrow afternoon"
}
```

## Notes

- Working hours enforced: 09:00–18:00 (local time).
- Time increments: 30 minutes.
- Default meeting duration: 30 minutes.
- The mock calendar is preloaded with some busy slots for `abhishek`, `ganesh`, `chinmay`.

## Tests (optional)

```powershell
pytest -q
```
