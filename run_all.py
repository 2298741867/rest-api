import importlib.util
import os
import sys
from pathlib import Path


def _load_module(module_name: str, file_path: Path):
    if not file_path.is_file():
        raise FileNotFoundError(f"Could not load {module_name} from {file_path}")
    module_dir = str(file_path.parent)
    if module_dir not in sys.path:
        sys.path.insert(0, module_dir)
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {module_name} from {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resolve_coroutines_dir() -> Path:
    candidates: list[Path] = []
    env_dir = os.getenv("COROUTINES_APP_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    rest_api_dir = Path(__file__).resolve().parent
    candidates.extend(
        [
            rest_api_dir.parent / "coroutines-app",
            rest_api_dir / "coroutines-app",
            Path.home() / "coroutines-app",
        ]
    )
    for candidate in candidates:
        if (candidate / "app.py").is_file():
            return candidate
    searched = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(
        "Could not find coroutines-app. Set COROUTINES_APP_DIR to the checkout "
        f"that contains app.py. Searched: {searched}"
    )


def create_app():
    import gradio as gr

    rest_api_dir = Path(__file__).resolve().parent
    coroutines_dir = resolve_coroutines_dir()
    fastapi_app = _load_module("rest_api_main", rest_api_dir / "main.py").app
    gradio_demo = _load_module("coroutines_gradio_app", coroutines_dir / "app.py").demo
    return gr.mount_gradio_app(fastapi_app, gradio_demo, path="/ui")


_app = None


def __getattr__(name: str):
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
