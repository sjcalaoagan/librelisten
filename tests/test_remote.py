from contextlib import contextmanager
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from librelisten.remote import CredentialStore, Endpoint, RemoteProvider, SpeechError
from librelisten.speech import SAMPLE


def wav_sample():
    sink = BytesIO()
    with wave.open(sink, "wb") as audio:
        audio.setparams((1, 2, 24_000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\0\0" * 4800)
    return sink.getvalue()


def profile_form(base, **options):
    return {"name": "Test narrator", "base": base, "model": "fixture-model", "voice": "fixture-voice",
            "format": "wav", "timeout": 2} | options


@contextmanager
def speech_fixture(tls=None):
    received = []
    reference = wav_sample()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers.get("Authorization"), request))
            mode = self.path.split("/")[1]
            if mode == "timeout":
                sleep(2.2)
            if mode == "trickle":
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(reference)))
                self.end_headers()
                try:
                    for byte in reference[:12]:
                        self.wfile.write(bytes([byte]))
                        sleep(0.3)
                except (OSError, ssl.SSLError):
                    pass
                return
            if mode == "redirect":
                self.send_response(307)
                self.send_header("Location", "/v1/audio/speech")
                self.end_headers()
                return
            if mode == "auth" and self.headers.get("Authorization") != "Bearer fixture-key":
                self.send_error(401)
                return
            if mode == "bad":
                body, mime = b"Received private request", "application/json"
            elif mode == "truncated":
                body, mime = reference[:-20], "audio/wav"
            elif request["response_format"] == "pcm":
                body, mime = reference[44:], "application/octet-stream"
            else:
                body, mime = reference, "audio/wav"
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        if tls:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.025}, daemon=True)
        thread.start()
        scheme = "https" if tls else "http"
        try:
            yield f"{scheme}://127.0.0.1:{server.server_port}", received
        finally:
            server.shutdown()
            thread.join()


class EndpointTests(unittest.TestCase):
    def test_validate_target_and_transport(self):
        for base in ("file:///tmp/sample", "https://user:pass@example.com/v1", "https://example.com/v1?key=secret",
                     "http://example.com/v1", "http://8.8.8.8/v1", "https://example.com:0/v1"):
            with self.subTest(base=base), self.assertRaises(SpeechError):
                Endpoint.from_form("provider", profile_form(base))
        private = Endpoint.from_form("provider", profile_form("http://192.168.1.20/v1", private_http=True))
        with self.assertRaisesRegex(SpeechError, "without an API key"):
            private.check_transport(authenticated=True)
        self.assertEqual(Endpoint.from_form("provider", profile_form("https://EXAMPLE.com/v1/")).base,
                         "https://example.com/v1")

    def test_session_key_and_synthesis_gate(self):
        credentials = CredentialStore()
        endpoint = Endpoint.from_form("provider", profile_form("http://127.0.0.1:2/auth"))
        endpoint = replace(endpoint, credential="random-slot")
        credentials.remember(endpoint.credential, "fixture-key", False)
        self.assertEqual(credentials.get(endpoint), "fixture-key")
        with self.assertRaises(InterruptedError):
            RemoteProvider(endpoint, credentials).render(SAMPLE, endpoint.voice, Path("/unused.wav"))
        credentials.forget(endpoint)
        with self.assertRaisesRegex(SpeechError, "API key is unavailable"):
            credentials.get(endpoint)

    def test_desktop_key_storage_and_session_fallback(self):
        credentials = CredentialStore()
        endpoint = replace(Endpoint.from_form("provider", profile_form("https://example.com/v1")),
                           credential="vault-slot", vault=True)
        with patch.object(credentials, "_call", side_effect=[
            SimpleNamespace(returncode=0), SimpleNamespace(returncode=0, stdout="fixture-key\n"),
            SimpleNamespace(returncode=0), None,
        ]) as vault:
            self.assertTrue(credentials.remember(endpoint.credential, "fixture-key", True))
            self.assertNotIn(endpoint.credential, credentials.session)
            self.assertEqual(credentials.get(endpoint), "fixture-key")
            credentials.forget(endpoint)
            vault.assert_called_with("clear", endpoint.credential)
            self.assertFalse(credentials.remember(endpoint.credential, "session-key", True))
            self.assertEqual(credentials.get(replace(endpoint, vault=False)), "session-key")

    def test_self_hosted_formats_and_error_handling(self):
        with speech_fixture() as (origin, requests), TemporaryDirectory() as directory:
            target = Path(directory) / "audio.wav"
            credentials = CredentialStore()

            def render(route, text=SAMPLE, **options):
                config = Endpoint.from_form("provider", profile_form(origin + route, **options))
                return RemoteProvider(config, credentials, permitted=lambda: True).render(text, config.voice, target)

            render("/v1")
            self.assertEqual(requests[-1][0], "/v1/audio/speech")
            self.assertEqual(requests[-1][2]["input"], SAMPLE)
            render("/v1", " ".join(["word"] * 800), format="pcm")
            self.assertEqual(len(requests), 3)
            self.assertTrue(all(len(payload["input"]) <= 2400 for _, _, payload in requests))
            with wave.open(str(target), "rb") as audio:
                self.assertEqual((audio.getnchannels(), audio.getsampwidth(), audio.getframerate()), (1, 2, 24_000))
            for route, error in (("/redirect", "redirected"), ("/auth", "rejected the API key"),
                                 ("/bad", "unsupported audio type"), ("/truncated", "invalid audio"),
                                 ("/timeout", "timed out"), ("/trickle", "timed out")):
                with self.subTest(route=route), self.assertRaisesRegex(SpeechError, error):
                    before = len(requests)
                    try:
                        render(route)
                    finally:
                        self.assertEqual(len(requests), before + 1)

    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL CLI is needed for the local TLS fixture")
    def test_hosted_compatible_tls_with_bearer_auth(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-days", "1", "-keyout", str(key), "-out", str(cert)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            with speech_fixture(tls) as (origin, requests):
                credentials = CredentialStore()
                endpoint = Endpoint.from_form("hosted", profile_form(origin + "/auth"))
                endpoint = replace(endpoint, credential="fixture-slot")
                credentials.remember(endpoint.credential, "fixture-key", False)
                provider = RemoteProvider(endpoint, credentials, permitted=lambda: True)
                with self.assertRaisesRegex(SpeechError, "could not be verified"):
                    provider.render(SAMPLE, endpoint.voice, root / "sample.wav")
                self.assertFalse(requests)
                with patch.dict(os.environ, {"SSL_CERT_FILE": str(cert)}):
                    provider.render(SAMPLE, endpoint.voice, root / "sample.wav")
                self.assertEqual(requests, [("/auth/audio/speech", "Bearer fixture-key", {
                    "input": SAMPLE, "voice": endpoint.voice, "model": endpoint.model, "response_format": "wav",
                })])
