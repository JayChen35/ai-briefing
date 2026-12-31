#!/usr/bin/env python3
"""Authorize a personal Gmail sender and save directly into personal Secret Manager."""

import argparse
import json
import subprocess

from gmail_delivery import SEND_SCOPE, USERINFO_URL, request_json, verify_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop_client_json")
    parser.add_argument("--project", required=True)
    parser.add_argument("--gmail", required=True)
    args = parser.parse_args()
    if not args.gmail.casefold().endswith("@gmail.com"):
        parser.error("Use your personal Gmail address")
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(
        args.desktop_client_json,
        [SEND_SCOPE, "openid", "https://www.googleapis.com/auth/userinfo.email"],
        autogenerate_code_verifier=True,
    )
    credentials = flow.run_local_server(host="127.0.0.1", port=0,
                                        access_type="offline", prompt="consent select_account")
    verify_identity(request_json(USERINFO_URL, credentials.token), args.gmail)
    if credentials.granted_scopes is not None and SEND_SCOPE not in credentials.granted_scopes:
        raise RuntimeError("Grant Gmail send permission on the Google consent screen")
    if not credentials.refresh_token:
        raise RuntimeError("Google did not return an offline refresh token")
    data = json.loads(credentials.to_json())
    data.pop("token", None)
    data.pop("expiry", None)
    subprocess.run(
        ["gcloud","secrets","versions","add","briefing-gmail-auth",f"--project={args.project}","--data-file=-"],
        input=json.dumps(data).encode(), check=True,
    )
    print("Saved the authorization in your personal project. Use the returned secret version for deployment.")


if __name__ == "__main__":
    main()
