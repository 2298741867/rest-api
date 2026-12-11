# rest-api

Minimal Python REST API examples combining:
- `app.py`: Flask CRUD `/articles` API
- `main.py`: FastAPI bearer-token authentication API (`/health`, `/login`, `/me`, `/logout`) with TTL token lifecycle
- `run_all.py`: Mounts the Gradio UI from `coroutines-app` alongside the FastAPI backend on `/ui`

## Environment Variables
- `AUTH_USERNAME` (default: `admin`)
- `AUTH_PASSWORD` (required for static dev credentials; generates an ephemeral password if unset unless `ALLOW_DEFAULT_DEV_CREDENTIALS=true`)
- `AUTH_TOKEN_TTL_SECONDS` (default: `3600`)

## Run Tests
```bash
python -m unittest test_rest_api.py -v
```
