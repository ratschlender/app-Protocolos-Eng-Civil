import importlib.util
import sys
from pathlib import Path


def test_server_imports_without_emergentintegrations():
    module_path = Path(__file__).resolve().parents[1] / "server.py"
    for name in [
        "emergentintegrations",
        "emergentintegrations.llm",
        "emergentintegrations.llm.chat",
        "emergentintegrations.llm.openai",
        "emergentintegrations.llm.openai.speech_to_text",
    ]:
        sys.modules.pop(name, None)

    spec = importlib.util.spec_from_file_location("server_under_test", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    assert hasattr(module, "LlmChat")
    assert hasattr(module, "UserMessage")
