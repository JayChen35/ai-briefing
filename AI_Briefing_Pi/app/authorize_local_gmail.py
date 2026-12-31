"""Authorize send-only Gmail on a computer with a browser and save privately."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from gmail_delivery import SEND_SCOPE, USERINFO_URL, request_json, verify_identity


def save_new(path, data):
    if path.exists():
        raise FileExistsError("The output already exists. Choose a new output file.")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            temporary.write(json.dumps(data).encode("utf-8"))
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary.close()
            # Same-directory hard link provides atomic creation without replacing a token.
            os.link(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop_client", type=Path)
    parser.add_argument("--gmail", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.gmail.casefold().endswith("@gmail.com"):
        parser.error("Use your personal Gmail address.")
    path = args.out.expanduser()
    if path.exists():
        parser.error("The output already exists. Choose a new output file.")
    if not path.parent.is_dir():
        parser.error("The output's parent directory must already exist.")
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(
        str(args.desktop_client),
        [SEND_SCOPE, "openid", "https://www.googleapis.com/auth/userinfo.email"],
        autogenerate_code_verifier=True,
    )
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, access_type="offline", prompt="consent select_account",
    )
    if credentials.granted_scopes is not None and SEND_SCOPE not in credentials.granted_scopes:
        raise RuntimeError("Grant Gmail send permission in the browser.")
    if not credentials.refresh_token:
        raise RuntimeError("Google did not return an offline refresh token.")
    verify_identity(request_json(USERINFO_URL, credentials.token), args.gmail)
    data = json.loads(credentials.to_json())
    data.pop("token", None)
    data.pop("expiry", None)
    save_new(path, data)
    print("Personal sender verified. The refresh credential was saved to the requested file.")


if __name__ == "__main__":
    main()
