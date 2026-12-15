# NexCrest Repair Service Desk

The first milestone implements the FastAPI and SQLite ticket workflow. See [the implementation plan](TICKET_API_PLAN.md) for the folder layout.

## Run locally

1. From the workspace root, run `cd ticket-app` and then `uv sync`. Run the remaining app commands from `ticket-app`.
2. Run `uv run python -m src.seed`. Choose passwords for `admin`, `staff1`, and `staff2`. Running the seed again preserves existing accounts.
3. Run `uv run nexcrest-machine-test` and open [Swagger UI](http://127.0.0.1:8000/docs).
4. Use **Authorize** and sign in as `admin`. Create a ticket with a complaint such as “My printer is offline.” Assign it to staff ID 2 on a fresh database. Switch to `staff1`, move the ticket to `in_progress`, then close it with a resolution note. Reuse the returned ticket ID each time.

SQLite creates `service_desk.sqlite3` in the working directory by default. Set `DATABASE_PATH` to another path if needed. Login issues an opaque bearer token valid for one hour. The database stores password hashes and token hashes.

## Study order

Start with `src/routes/tickets.py` for the HTTP layer, then follow a status update through `src/services/tickets.py` and `src/repositories/tickets.py`. See `src/dependencies.py` for how an authenticated user reaches a route.

Ticket creation currently uses basic rules for device classification, priority, and summary. The guidance endpoint is reserved for a later milestone.

## Device classifier notebook

Open [device_classifier.ipynb](../m-task/device_classifier.ipynb) to see the run with the supplied CSV. To rerun it with the project's Python 3.14 and scikit-learn version, run `uv run --with jupyterlab --with pandas --with matplotlib jupyter lab --ServerApp.root_dir=..` from `ticket-app`. Open `m-task/device_classifier.ipynb` in Jupyter and choose **Run All**.

The notebook saves the full pipeline to `m-task/device_classifier.joblib`. Start the API from `ticket-app`, authorize in Swagger, and send `{"complaint":"My printer shows a paper jam."}` to `POST /predict-device`. The endpoint loads the saved model and returns `predicted_device`. Set `MODEL_PATH` to use another trusted artifact. This endpoint is independent of ticket creation.

## Verify

Run `uv run python -m unittest discover -s tests -v`. The tests use an isolated temporary database and exercise login, role restrictions, validation, persistence, and the same-ID closure workflow.
