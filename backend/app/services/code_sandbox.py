"""PRD 13장 Verification Agent 도구: "규칙+LLM+샌드박스" 중 샌드박스 실행 검사.

교재에서 추출한 Python 코드 블록의 실제 실행 가능성과 출력 결과를 검증하기 위해
격리된 서브프로세스에서 코드를 실행한다. 데모/MVP 수준의 경량 샌드박스이며,
프로덕션에서는 컨테이너 기반 격리(gVisor/Firecracker 등)로 교체해야 한다.
"""
import subprocess
import sys
import tempfile
from dataclasses import dataclass

_BLOCKED_TOKENS = (
    "import os",
    "import sys",
    "import subprocess",
    "import socket",
    "import shutil",
    "import requests",
    "__import__",
    "open(",
    "eval(",
    "exec(",
    "input(",
    "os.system",
    "compile(",
)
_TIMEOUT_SEC = 3


@dataclass
class ExecResult:
    runnable: bool
    stdout: str
    error: str | None


def is_safe_snippet(code: str) -> bool:
    lowered = code.lower()
    return not any(token in lowered for token in _BLOCKED_TOKENS)


def try_execute(code: str) -> ExecResult:
    if not code.strip():
        return ExecResult(runnable=False, stdout="", error="empty")
    if not is_safe_snippet(code):
        return ExecResult(runnable=False, stdout="", error="blocked_token")
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            path = f.name
        proc = subprocess.run(
            [sys.executable, "-I", "-S", path],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT_SEC,
        )
        if proc.returncode != 0:
            return ExecResult(runnable=False, stdout=proc.stdout, error=proc.stderr[-500:])
        return ExecResult(runnable=True, stdout=proc.stdout.strip(), error=None)
    except subprocess.TimeoutExpired:
        return ExecResult(runnable=False, stdout="", error="timeout")
    except Exception as exc:  # pragma: no cover - defensive
        return ExecResult(runnable=False, stdout="", error=str(exc))
