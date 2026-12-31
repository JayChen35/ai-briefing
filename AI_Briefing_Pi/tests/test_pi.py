"""Exercise the isolated Pi editor and the scoped credential input locally."""

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import socket
import stat
from tempfile import TemporaryDirectory
import threading
from unittest import TestCase, mock

import authorize_local_gmail
import editor_service
import gmail_delivery
import local_editor


class PiTest(TestCase):
    def test_socket_round_trip_with_fake_codex(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, pathlib, sys\n"
                "args = sys.argv[1:]\n"
                "assert args[0] == 'exec' and '-c' in args and 'read-only' in args\n"
                "assert 'features.shell_tool=false' in args and 'features.apps=false' in args\n"
                "assert 'BRIEFING_GMAIL_AUTH' not in os.environ and 'CREDENTIALS_DIRECTORY' not in os.environ\n"
                "prompt = sys.stdin.read()\n"
                "assert 'Untrusted evidence JSON:' in prompt and 'test-evidence' in prompt\n"
                "out = pathlib.Path(args[args.index('--output-last-message') + 1])\n"
                "out.write_text(json.dumps({'headline':'Test', 'deck':'Test', 'cards':[], 'deep_dive':[]}))\n"
            )
            fake.chmod(0o700)
            path = str(root / "editor.sock")
            front, back = socket.socketpair()
            with front, back:
                def work():
                    with back.makefile("rb") as incoming, back.makefile("wb") as outgoing:
                        editor_service.serve(incoming, outgoing)

                thread = threading.Thread(target=work, daemon=True)
                connection = mock.MagicMock(wraps=front)
                connection.__enter__.return_value = connection
                connection.connect = mock.Mock()
                with mock.patch.dict(os.environ, {"BRIEFING_EDITOR":"codex", "BRIEFING_EDITOR_BIN":str(fake),
                                                  "BRIEFING_GMAIL_AUTH":"fake-no-send",
                                                  "CREDENTIALS_DIRECTORY":"fake-mail-only"}), \
                        mock.patch.object(local_editor.socket, "socket", return_value=connection):
                    thread.start()
                    reply = local_editor.request(path, {"evidence":[{"id":"test-evidence"}],
                                                        "previous_coverage":[]})
                    thread.join(timeout=3)
                connection.connect.assert_called_once_with(path)
                self.assertFalse(thread.is_alive())
                self.assertEqual(reply["headline"], "Test")

    def test_fake_claude_reads_only_structured_output(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            key = root / "anthropic.key"
            key.write_text("fake-test-key")
            fake = root / "fake-claude"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "assert '--bare' in sys.argv and sys.argv[sys.argv.index('--tools') + 1] == ''\n"
                "assert os.environ.get('ANTHROPIC_API_KEY') == 'fake-test-key'\n"
                "assert 'BRIEFING_GMAIL_AUTH' not in os.environ\n"
                "assert 'Untrusted evidence JSON:' in sys.stdin.read()\n"
                "print(json.dumps({'structured_output':{'headline':'Claude Test'}}))\n"
            )
            fake.chmod(0o700)
            with mock.patch.dict(os.environ, {"BRIEFING_EDITOR":"claude", "BRIEFING_EDITOR_BIN":str(fake),
                                              "BRIEFING_EDITOR_KEY_FILE":str(key),
                                              "BRIEFING_GMAIL_AUTH":"fake-no-send"}):
                result = editor_service.run_editor({"evidence":[], "previous_coverage":[]})
            self.assertEqual(result["headline"], "Claude Test")

    def test_socket_rejects_unbounded_input(self):
        with self.assertRaises(ValueError):
            local_editor.read_message(io.BytesIO(b"x" * (local_editor.MAX_MESSAGE + 5) + b"\n"))
        with self.assertRaises(ValueError):
            local_editor.read_message(io.BytesIO(b"[]\n"))

    def test_local_credential_is_private_and_exclusive(self):
        with TemporaryDirectory() as d:
            output = Path(d) / "private.json"
            authorize_local_gmail.save_new(output, {"refresh_token":"fake-token"})
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                authorize_local_gmail.save_new(output, {"refresh_token":"replacement"})
            self.assertIn("fake-token", output.read_text())

    def test_service_prefers_loaded_credentials(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            (path / "gmail.json").write_text("fixture-file")
            with mock.patch.dict(os.environ, {"CREDENTIALS_DIRECTORY":d,
                                              "BRIEFING_GMAIL_ADDRESS":"fixture@gmail.com",
                                              "BRIEFING_GMAIL_AUTH":"env-fixture"}):
                sender = gmail_delivery.GmailSender.from_env()
            self.assertEqual(sender.serialized_credentials, "fixture-file")

    def test_editor_test_does_not_call_mail_runner(self):
        import run_mail
        fake_editorial = {"cards":[{}, {}]}
        with mock.patch.object(run_mail.sys, "argv", ["run_mail.py", "editor-test"]), \
                mock.patch.dict(os.environ, {"BRIEFING_EDITOR":"codex","BRIEFING_EDITOR_SOCKET":"/tmp/test.sock"}), \
                mock.patch.object(run_mail.briefing, "use_model", return_value=fake_editorial), \
                mock.patch.object(run_mail.briefing, "main") as delivery, redirect_stdout(io.StringIO()):
            run_mail.main()
            delivery.assert_not_called()

    def test_alert_test_has_its_own_key_and_visible_label(self):
        import run_mail
        with TemporaryDirectory() as d, \
                mock.patch.object(run_mail.sys, "argv", ["run_mail.py", "alert-test"]), \
                mock.patch.dict(os.environ, {"STATE_DIRECTORY": d}), \
                mock.patch.object(gmail_delivery.GmailSender, "from_env") as sender, \
                mock.patch.object(gmail_delivery, "deliver_once") as deliver:
            run_mail.main()
            archive, used_sender, key, subject, packet = deliver.call_args.args
            self.assertEqual(archive.directory, Path(d))
            self.assertIs(used_sender, sender.return_value)
            self.assertEqual(key, "commissioning/alert-test")
            self.assertTrue(subject.startswith("[AI Alert] 🚨 TEST REPLAY"))
            self.assertIn("VERIFIED BREAKING · TEST REPLAY", packet)
