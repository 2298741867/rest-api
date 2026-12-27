import os
import secrets
import sys
import threading
import time

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

app = FastAPI(title="Auth API")
bearer_scheme = HTTPBearer(auto_error=False)

MAX_ACTIVE_TOKENS = 1000
_TOKEN_LOCK = threading.RLock()
_DUMMY_PASSWORD = "0" * 32


def _load_token_ttl_seconds() -> int:
    raw = os.getenv("AUTH_TOKEN_TTL_SECONDS", "3600")
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError("AUTH_TOKEN_TTL_SECONDS must be an integer") from exc
    if value <= 0:
        raise RuntimeError("AUTH_TOKEN_TTL_SECONDS must be a positive integer")
    return value


TOKEN_TTL_SECONDS = _load_token_ttl_seconds()


# Configure credentials via AUTH_USERNAME and AUTH_PASSWORD environment variables.
# Falls back to a local-dev ephemeral password if AUTH_PASSWORD is not set and
# ALLOW_DEFAULT_DEV_CREDENTIALS=true is not enabled.
def _load_valid_users() -> dict[str, str]:
    username = os.getenv("AUTH_USERNAME", "admin")
    password = os.getenv("AUTH_PASSWORD")
    if password is None or password == "":
        if os.getenv("ALLOW_DEFAULT_DEV_CREDENTIALS", "false").lower() == "true":
            password = "password"
        else:
            password = secrets.token_urlsafe(18)
            print(
                "WARNING: AUTH_PASSWORD is unset; generated a process-local "
                "ephemeral password for local development.",
                file=sys.stderr,
            )
            print(f"Ephemeral AUTH_PASSWORD: {password}", file=sys.stderr)
    return {username: password}


VALID_USERS: dict[str, str] = _load_valid_users()
ACTIVE_TOKENS: dict[str, tuple[str, float]] = {}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class LoginResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_in: int = TOKEN_TTL_SECONDS


class HealthResponse(BaseModel):
    status: str


class MeResponse(BaseModel):
    username: str


def _passwords_match(provided: str, expected: str) -> bool:
    return secrets.compare_digest(
        provided.encode("utf-8"),
        expected.encode("utf-8"),
    )


def _prune_expired_tokens(now: float) -> None:
    with _TOKEN_LOCK:
        expired = [tok for tok, (_, exp) in ACTIVE_TOKENS.items() if exp <= now]
        for tok in expired:
            ACTIVE_TOKENS.pop(tok, None)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    now = time.time()
    with _TOKEN_LOCK:
        _prune_expired_tokens(now)
        record = ACTIVE_TOKENS.get(credentials.credentials)
        if record is None or record[1] <= now:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return record[0]


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    expected_password = VALID_USERS.get(payload.username)
    password_to_check = (
        expected_password if expected_password is not None else _DUMMY_PASSWORD
    )
    password_ok = _passwords_match(payload.password, password_to_check)
    if expected_password is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    now = time.time()
    with _TOKEN_LOCK:
        _prune_expired_tokens(now)
        if len(ACTIVE_TOKENS) >= MAX_ACTIVE_TOKENS:
            oldest = next(iter(ACTIVE_TOKENS))
            ACTIVE_TOKENS.pop(oldest, None)

        token = secrets.token_urlsafe(32)
        ACTIVE_TOKENS[token] = (payload.username, now + TOKEN_TTL_SECONDS)
    return LoginResponse(token=token, expires_in=TOKEN_TTL_SECONDS)


@app.get("/me", response_model=MeResponse)
def me(username: str = Depends(get_current_user)) -> MeResponse:
    return MeResponse(username=username)


@app.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> None:
    if credentials is not None:
        with _TOKEN_LOCK:
            ACTIVE_TOKENS.pop(credentials.credentials, None)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
