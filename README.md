# rest-api

Minimal Python REST API examples combining:
- `app.py`: Flask CRUD `/articles` API
- `main.py`: FastAPI bearer-token authentication API (`/health`, `/login`, `/me`, `/logout`) with TTL token lifecycle
- `run_all.py`: Mounts the Gradio UI from `coroutines-app` alongside the FastAPI backend on `/ui`

## Setup
```bash
python -m pip install -r requirements.txt
```

## Environment Variables
- `AUTH_USERNAME` (default: `admin`)
- `AUTH_PASSWORD` (required; startup fails with a clear error if it is missing or empty)
- `AUTH_TOKEN_TTL_SECONDS` (default: `3600`)
- `ALLOW_DEFAULT_DEV_CREDENTIALS` (set to `true` to use the local password `password` when `AUTH_PASSWORD` is unset; intended only for local development)
- `COROUTINES_APP_DIR` (optional path to the `coroutines-app` checkout used by `run_all.py`)

## Run
```bash
python app.py
AUTH_PASSWORD=change-me python main.py
AUTH_PASSWORD=change-me COROUTINES_APP_DIR=/path/to/coroutines-app python run_all.py
```

`run_all.py` also looks for `coroutines-app` next to this repository and in `~/coroutines-app`.

## Run Tests
```bash
python -m unittest test_rest_api.py -v
```
