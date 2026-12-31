"""Private local request/reply transport for the optional briefing editor."""

import json
import socket


MAX_MESSAGE = 128 * 1024
TIMEOUT = 150


def read_message(stream):
    line = stream.readline(MAX_MESSAGE + 1)
    if not line.endswith(b"\n") or len(line) > MAX_MESSAGE:
        raise ValueError("Editor message is incomplete or too large")
    data = json.loads(line)
    if not isinstance(data, dict):
        raise ValueError("Expected an editor JSON object")
    return data


def encode_message(message):
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(body) > MAX_MESSAGE:
        raise ValueError("Editor message is too large")
    return body


def request(path, packet):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(TIMEOUT)
        connection.connect(path)
        connection.sendall(encode_message(packet))
        with connection.makefile("rb") as incoming:
            result = read_message(incoming)
    if not isinstance(result.get("editorial"), dict):
        raise ValueError("The optional editor did not return an editorial")
    return result["editorial"]
