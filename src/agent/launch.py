"""Where the Claude Code program is, the exact command line of a sealed session, its environment.

Nothing here imports the lab.
"""

import os
import re
import shutil
from collections.abc import Mapping
from pathlib import Path

from src.agent.workspace import PROJECT, RunPaths

_EXTENSION = re.compile(r"anthropic\.claude-code-(\d+(?:\.\d+)*)-win32-x64$")


class ClaudeNotFound(FileNotFoundError):
    """The Claude Code program is nowhere we know to look."""


def find_claude() -> Path:
    """`CLAUDE_EXE`, else the newest VS Code extension's program, else `claude` on the PATH."""
    named = os.environ.get("CLAUDE_EXE")
    if named:
        return Path(named)
    extensions = Path.home() / ".vscode" / "extensions"
    found = []
    for folder in extensions.glob("anthropic.claude-code-*-win32-x64"):
        match = _EXTENSION.match(folder.name)
        exe = folder / "resources" / "native-binary" / "claude.exe"
        if match and exe.is_file():
            found.append((tuple(int(n) for n in match.group(1).split(".")), exe))
    if found:
        return max(found)[1]
    on_path = shutil.which("claude")
    if on_path:
        return Path(on_path)
    raise ClaudeNotFound("Claude Code was not found. Looked at: the CLAUDE_EXE environment variable "
                         f"(not set), {extensions} (the VS Code extension, .vscode), and `claude` "
                         "on the PATH. Set CLAUDE_EXE to the program's full path.")


def claude_command(exe: Path, paths: RunPaths, model: str) -> list[str]:
    """A sealed headless session. `--restricted` ignores the user's settings files and confines the
    file tools to the working folder; `--disable-slash-commands` turns off the personal skills;
    `--strict-mcp-config` with no `--mcp-config` loads no MCP server; `dontAsk` refuses what is
    not allowed instead of waiting for a person."""
    return [str(exe), "-p", "--model", model, "--restricted", "--tools", "Bash,Read,Write",
            "--settings", str(paths.settings), "--strict-mcp-config", "--disable-slash-commands",
            "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose",
            "--no-session-persistence"]


def _slashed(text: str) -> str:
    return text.replace("\\", "/").lower()


def session_env(base: Mapping[str, str]) -> dict[str, str]:
    """`base` without what links the session to the project or to the Claude Code session that
    started the runner: `VIRTUAL_ENV`, `PWD`, `OLDPWD`, `PYTHONPATH`, `PYTHONHOME`, every variable
    named `CLAUDE...`, `MCP_...` or `ANTHROPIC_...` (except `CLAUDE_CODE_GIT_BASH_PATH`, which finds
    Git Bash), and every PATH entry naming the project. The project uses no API key: Claude Code's
    sign-in lives in the user profile, not here."""
    env = {}
    for key, value in base.items():
        name = key.upper()
        if name in ("VIRTUAL_ENV", "PWD", "OLDPWD", "PYTHONPATH", "PYTHONHOME"):
            continue
        if (name.startswith("CLAUDE") and name != "CLAUDE_CODE_GIT_BASH_PATH") \
                or name.startswith(("MCP_", "ANTHROPIC_")):
            continue
        env[key] = value
    project = _slashed(str(PROJECT))
    for key in env:
        if key.upper() == "PATH":
            kept = [e for e in env[key].split(os.pathsep) if project not in _slashed(e)]
            env[key] = os.pathsep.join(kept)
    return env
