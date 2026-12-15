# NexCrest Repair Service Desk

FastAPI and SQLite service desk for mobile, laptop, and printer repair tickets. It supports staff assignment, status changes, Gemini extraction, Pinecone repair guidance, and local device classification.

## Run locally

Use Python 3.14. From the workspace root, run these PowerShell commands with `uv`.

```powershell
cd ticket-app
uv sync --locked
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uv run --locked python -m src.seed
uv run --locked nexcrest-machine-test
```

For a pip installation, run these commands from `ticket-app` instead. The [requirements file](requirements.txt) contains the API and test dependencies exported from `uv.lock`.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m src.seed
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

For live AI, set `GEMINI_API_KEY` and `PINECONE_API_KEY` in `.env` before starting the app. [.env.example](.env.example) leaves both keys blank. Exclude `.env` and local SQLite files from the submission.

### Database and seed accounts

Seeding and API startup create the `users`, `sessions`, and `tickets` tables in `service_desk.sqlite3` if needed. Set `DATABASE_PATH` to a different filename for a fresh demo database.

| Username | Role |
|---|---|
| `admin` | Admin |
| `staff1` | Staff |
| `staff2` | Staff |

The seed command prompts for passwords and skips existing accounts. Passwords and one-hour bearer tokens are stored as hashes.

### Try the ticket workflow

In [Swagger UI](http://127.0.0.1:8000/docs), authorize as `admin`, create a ticket, use `GET /staff` to find a staff member, and assign the ticket with `{"staff_username":"staff1"}`. Sign in as that staff member, request a suggestion, and use the status dropdown to move the same ticket to `in_progress`, then `closed`. Closing requires a resolution note.

## Model and retrieval settings

| Setting | Default |
|---|---|
| Gemini LLM | `gemini-3.5-flash-lite` for extraction and guidance |
| Embeddings | `gemini-embedding-2`, 3,072 dimensions |
| Index | Pinecone cosine index `support-guides`, namespace `support_docs` |
| Chunking | 24 titled sections from five supplied files, split at blank lines. Each chunk is 167–416 characters, with zero overlap. |
| Retrieval | Top 5. A chunk needs a cosine score of at least 0.35, an approved filename, and a topic that shares a normalized issue term with the query. |
| Timeout | 15 seconds per provider request, set through `RAG_TIMEOUT_SECONDS` |

Ticket extraction validates Gemini's JSON and retries malformed output once. Missing credentials, provider failures, or a second invalid response fall back to local rules with `ai_mode="rules_only"` and a warning. Unsupported or unclear complaints return `422` before a ticket is saved.

RAG saves guidance and supporting filenames to the ticket. Generation failure with relevant chunks returns excerpts in `retrieval_only` mode. Insufficient evidence returns `No answer found in knowledge base` and an empty source list. Retrieval failure returns `503`. See [the RAG notes](rag/README.md).

## Device classifier notebook

From `ticket-app`, run `uv run --with jupyterlab --with pandas --with matplotlib jupyter lab --ServerApp.root_dir=..`. Open [device_classifier.ipynb](../ml-training/device_classifier.ipynb) and choose **Run All**. The notebook trains TF-IDF and logistic regression on the supplied CSV, evaluates an 80/20 stratified split, and saves the pipeline to `ml-training/device_classifier.joblib`.

The notebook checks prediction parity after a `joblib.load` round trip. The authenticated `POST /predict-device` endpoint reloads the trusted artifact when its file changes. Set `MODEL_PATH` in `.env` to use a different file.

## Verify

Run from `ticket-app` after installing the dependencies.

```powershell
uv run --locked python -B -m unittest discover -s tests -v
```

The 19 tests use temporary SQLite and mocked Gemini and Pinecone calls. Prediction tests use the saved classifier. Add `-p "test_ticket_status.py"` to run only that file.

## Assumptions and limitations

- **Assumptions.** The app runs as a local assessment demo with one admin and two staff. Live guidance assumes the supplied five files are already indexed in Pinecone.
- **AI-tool use.** Codex assisted with planning, implementation, the ML notebook, the tests, and documentation.
- **Known limitations.** The classifier learns from 90 synthetic complaints and must choose one of three labels. Mixed-language and unfamiliar inputs can be misclassified. The RAG term check can miss paraphrases, and checking quotations does not guarantee every generated step follows from its citation. Automated tests mock the live providers.
- **With one more day.** Evaluate on labelled real and mixed-language complaints, tune the relevance threshold against answerable and unanswerable cases, and add a separate live-provider smoke test.
