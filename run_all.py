import importlib.util
from pathlib import Path

import gradio as gr


def _load_module(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {module_name} from {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_REST_API_DIR = Path(__file__).resolve().parent
_COROUTINES_DIR = Path.home() / "coroutines-app"

fastapi_app = _load_module("rest_api_main", _REST_API_DIR / "main.py").app
gradio_demo = _load_module("coroutines_gradio_app", _COROUTINES_DIR / "app.py").demo

app = gr.mount_gradio_app(fastapi_app, gradio_demo, path="/ui")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
