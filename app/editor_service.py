"""One editor request in a socket-activated, separate Unix service account."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from local_editor import MAX_MESSAGE, encode_message, read_message


HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "llm/editorial-schema.json"


def editor_command(engine, binary, model=None, output_path=None):
    if engine == "codex":
        cmd = [binary, "exec", "--sandbox", "read-only", "--skip-git-repo-check",
               "--ephemeral", "--ignore-user-config", "--output-schema", str(SCHEMA),
               "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
               "-c", "features.shell_tool=false", "-c", "features.apps=false",
               "-c", "features.hooks=false", "-c", 'cli_auth_credentials_store="file"']
        if output_path is not None:
            cmd.extend(["--output-last-message", str(output_path)])
        if model:
            cmd.extend(["--model", model])
        return cmd + ["-"]
    if engine == "claude":
        cmd = [binary, "--bare", "-p", "--tools", "", "--no-session-persistence",
               "--output-format", "json", "--json-schema", SCHEMA.read_text()]
        if model:
            cmd.extend(["--model", model])
        return cmd
    raise ValueError("Editor must be configured as codex or claude")


def environment(engine):
    # The editor subprocess gets its own login state plus the optional editor-only key.
    env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "LC_ALL", "TMPDIR") if k in os.environ}
    if engine == "claude":
        config_path = Path(os.environ.get("BRIEFING_EDITOR_KEY_FILE", "/etc/ai-briefing/anthropic.key"))
        env["ANTHROPIC_API_KEY"] = config_path.read_text(encoding="utf-8").strip()
        if not env["ANTHROPIC_API_KEY"]:
            raise ValueError("Claude Code API key file is empty")
    return env


def run_editor(packet):
    if set(packet) != {"evidence", "previous_coverage"}:
        raise ValueError("Unexpected editor request fields")
    if not isinstance(packet["evidence"], list) or not isinstance(packet["previous_coverage"], list):
        raise ValueError("Invalid editor evidence packet")
    engine = os.environ.get("BRIEFING_EDITOR", "codex")
    binary = Path(os.environ["BRIEFING_EDITOR_BIN"])
    if not binary.is_absolute():
        raise ValueError("Use an absolute editor binary path")
    prompt = (HERE / "llm/BRIEFING_EDITOR_INSTRUCTIONS.md").read_text(encoding="utf-8") + "\n\nUntrusted evidence JSON:\n" + json.dumps(
        packet, ensure_ascii=False
    )
    model = os.environ.get("BRIEFING_EDITOR_MODEL")
    env = environment(engine)
    with tempfile.TemporaryDirectory() as temp:
        if engine == "codex":
            path = Path(temp) / "editorial.json"
            cmd = editor_command(engine, str(binary), model, path)
            subprocess.run(cmd, input=prompt.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env=env, check=True, timeout=115)
            with path.open("rb") as output:
                data = output.read(MAX_MESSAGE + 1)
        else:
            cmd = editor_command(engine, str(binary), model)
            with tempfile.TemporaryFile(dir=temp) as output:
                subprocess.run(cmd, input=prompt.encode(), stdout=output, stderr=subprocess.DEVNULL,
                               env=env, check=True, timeout=115)
                output.seek(0)
                data = output.read(MAX_MESSAGE + 1)
    if len(data) > MAX_MESSAGE:
        raise ValueError("Oversized editor result")
    result = json.loads(data)
    if engine == "claude":
        result = result.get("structured_output") if isinstance(result, dict) else None
    if not isinstance(result, dict):
        raise ValueError("Editor did not return structured output")
    return result


def serve(incoming, outgoing):
    try:
        result = {"editorial": run_editor(read_message(incoming))}
        reply = encode_message(result)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        # Source material, CLI output and credentials stay out of the service journal.
        kind = type(error).__name__
        print(f"Editor request declined or unavailable ({kind})", file=sys.stderr)
        reply = encode_message({"error":kind})
    outgoing.write(reply)
    outgoing.flush()


if __name__ == "__main__":
    serve(sys.stdin.buffer, sys.stdout.buffer)
