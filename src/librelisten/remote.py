"""OpenAI-compatible speech endpoints and optional desktop credential storage."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from io import BytesIO
from ipaddress import ip_address, ip_network
import json
from pathlib import Path
import re
import shutil
from socket import SHUT_RDWR
import ssl
import subprocess
from threading import Timer
from time import monotonic
from urllib.parse import urlsplit
import wave


FORMATS = {
    "wav": {"audio/wav", "audio/x-wav", "audio/wave", "application/octet-stream"},
    "pcm": {"audio/pcm", "audio/x-pcm", "audio/raw", "application/octet-stream"},
}
PRIVATE_NETS = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))
AUDIO_LIMIT = 16 * 1024 ** 2
INPUT_LIMIT = 2400


class SpeechError(ValueError):
    """A message safe to display without including endpoint response data."""


@dataclass(frozen=True)
class Endpoint:
    id: str
    name: str
    base: str
    model: str
    voice: str
    format: str
    timeout: int
    private_http: bool = False
    credential: str = ""
    vault: bool = False

    @classmethod
    def from_form(cls, identity, values):
        name, base, model, voice = (str(values.get(key, "")).strip() for key in ("name", "base", "model", "voice"))
        audio_format = values.get("format")
        timeout = values.get("timeout")
        private_http = values.get("private_http") is True
        if not all(0 < len(value) <= 160 for value in (name, model, voice)):
            raise SpeechError("Enter a profile name, model ID, and voice ID (up to 160 characters each).")
        if len(base) > 512 or re.search(r"[\s\x00-\x1f\x7f\\]", base) or "?" in base or "#" in base:
            raise SpeechError("Enter an API base URL without a query, fragment, or credentials.")
        try:
            url = urlsplit(base)
            if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
                raise ValueError()
            host = url.hostname
            if not re.fullmatch(r"[A-Za-z0-9._:-]+", host) or url.port == 0:
                raise ValueError()
        except ValueError:
            raise SpeechError("Enter an HTTP or HTTPS API base URL without embedded credentials.") from None
        if audio_format not in FORMATS or type(timeout) is not int or not 2 <= timeout <= 60:
            raise SpeechError("Choose WAV or PCM and a timeout from 2 to 60 seconds.")
        endpoint = cls(identity, name, url._replace(netloc=url.netloc.lower(), path=url.path.rstrip("/")).geturl(),
                       model, voice, audio_format, timeout, private_http)
        endpoint.check_transport()
        return endpoint

    def check_transport(self, authenticated=False):
        url = urlsplit(self.base)
        if url.scheme == "https":
            return
        # Only literal private addresses are accepted, so a DNS change cannot bypass the HTTP opt-in.
        if url.hostname == "localhost":
            return
        try:
            address = ip_address(url.hostname)
        except ValueError:
            raise SpeechError("Use HTTPS for this endpoint, or enter a literal private-network address.") from None
        if address.is_loopback:
            return
        if authenticated or not self.private_http or not any(address in network for network in PRIVATE_NETS):
            raise SpeechError("Use HTTPS, or explicitly allow HTTP to a private address without an API key.")

    @property
    def identity(self):
        # The credential slot is random metadata. API keys never enter the cache identity.
        source = json.dumps([self.id, self.base, self.model, self.voice, self.format, self.credential])
        return "speech-api-" + sha256(source.encode()).hexdigest()

    def public(self):
        return {key: value for key, value in asdict(self).items() if key != "credential"} | {
            "has_key": bool(self.credential),
        }


class CredentialStore:
    """Keep secrets in memory or in the Linux desktop's Secret Service."""

    def __init__(self):
        self.session = {}

    @staticmethod
    def _call(action, slot, secret=None):
        executable = shutil.which("secret-tool")
        if not executable:
            return None
        label = ["--label=LibreListen speech API"] if action == "store" else []
        try:
            return subprocess.run(
                [executable, action, *label, "application", "LibreListen", "credential", slot],
                input=secret, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, timeout=4, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

    def remember(self, slot: str, secret: str, vault: bool) -> bool:
        if vault:
            result = self._call("store", slot, secret)
            if result and result.returncode == 0:
                return True
        self.session[slot] = secret
        return False

    def get(self, endpoint: Endpoint) -> str:
        if not endpoint.credential:
            return ""
        if endpoint.vault:
            result = self._call("lookup", endpoint.credential)
            secret = result.stdout.strip() if result and result.returncode == 0 else ""
        else:
            secret = self.session.get(endpoint.credential, "")
        if not secret:
            raise SpeechError("The API key is unavailable. Edit this profile to enter it again.")
        return secret

    def forget(self, endpoint: Endpoint):
        self.session.pop(endpoint.credential, None)
        if endpoint.credential and endpoint.vault:
            self._call("clear", endpoint.credential)


@dataclass(frozen=True)
class RemoteProvider:
    endpoint: Endpoint
    credentials: CredentialStore = field(repr=False)
    permitted: Callable[[], bool] = field(default=lambda: False, repr=False)

    @property
    def identity(self):
        return self.endpoint.identity

    def available(self) -> bool:
        return True

    def close(self):
        pass

    def _check(self):
        if not self.permitted():
            raise InterruptedError("Speech API request cancelled.")

    def render(self, text: str, voice: str, output: Path):
        self._check()
        secret = self.credentials.get(self.endpoint)
        self.endpoint.check_transport(bool(secret))
        result = bytearray()
        rate = 0
        for chunk in _split(text):
            audio, sample_rate = self._request(chunk, voice, secret)
            rate = rate or sample_rate
            if rate != sample_rate or len(result) + len(audio) > AUDIO_LIMIT:
                raise SpeechError("The endpoint returned inconsistent or oversized audio.")
            result.extend(audio)
        if not result:
            raise SpeechError("There is no text to narrate.")
        self._check()
        with wave.open(str(output), "wb") as target:
            target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            target.writeframes(result)
        return ()

    def _request(self, text: str, voice: str, secret: str):
        self._check()
        profile = self.endpoint
        url = urlsplit(profile.base)
        payload = json.dumps({"input": text, "model": profile.model, "voice": voice,
                              "response_format": profile.format}, ensure_ascii=False).encode()
        headers = {"Content-Type": "application/json", "Accept": "audio/*, application/octet-stream"}
        if secret:
            headers["Authorization"] = "Bearer " + secret
        factory = HTTPSConnection if url.scheme == "https" else HTTPConnection
        # Pin the special localhost name to loopback instead of relying on resolver configuration.
        host = "127.0.0.1" if url.scheme == "http" and url.hostname == "localhost" else url.hostname
        connection = factory(host, url.port, timeout=profile.timeout)
        deadline = monotonic() + profile.timeout
        watchdog = None
        try:
            self._check()
            connection.connect()
            sock = connection.sock

            def close_socket():
                try:
                    sock.shutdown(SHUT_RDWR)
                except OSError:
                    pass

            watchdog = Timer(max(0, deadline - monotonic()), close_socket)
            watchdog.daemon = True
            watchdog.start()
            self._check()
            connection.request("POST", url.path + "/audio/speech", body=payload, headers=headers)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise SpeechError({
                        401: "The endpoint rejected the API key.", 403: "The endpoint denied access.",
                        404: "The speech route or model was not found. Check the versioned base URL and model ID.",
                        429: "The endpoint is rate limited or out of quota. Try again later.",
                        400: "The endpoint rejected the request. Check the model, voice, and audio format.",
                        415: "The endpoint rejected the configured format.",
                    }.get(response.status, "The endpoint redirected the request." if 300 <= response.status < 400
                          else f"The endpoint returned HTTP {response.status}."))
                if response.headers.get_content_type() not in FORMATS[profile.format]:
                    raise SpeechError("The endpoint returned an unsupported audio type. Check the response format.")
                if response.length is not None and response.length > AUDIO_LIMIT:
                    raise SpeechError("The endpoint returned oversized audio.")
                body = bytearray()
                while True:
                    self._check()
                    if monotonic() >= deadline:
                        raise TimeoutError()
                    chunk = response.read1(64 * 1024)
                    if not chunk:
                        break
                    body.extend(chunk)
                    if len(body) > AUDIO_LIMIT:
                        raise SpeechError("The endpoint returned oversized audio.")
                if monotonic() >= deadline:
                    raise TimeoutError()
                if response.length:
                    raise SpeechError("The endpoint returned incomplete audio.")
        except (HTTPException, OSError, UnicodeError) as exc:
            if isinstance(exc, TimeoutError) or monotonic() >= deadline:
                raise SpeechError("The endpoint timed out. Check the server or raise the timeout.") from None
            if isinstance(exc, ssl.SSLError):
                raise SpeechError("The endpoint's secure connection could not be verified.") from None
            raise SpeechError("Could not connect to the speech endpoint or read its response.") from None
        finally:
            if watchdog:
                watchdog.cancel()
            connection.close()
        self._check()
        return _decode_audio(body, profile.format)


def _split(text):
    while len(text) > INPUT_LIMIT:
        offset = text.rfind(" ", 0, INPUT_LIMIT + 1)
        if offset <= 0:
            offset = INPUT_LIMIT
        yield text[:offset]
        text = text[offset:].lstrip()
    if text:
        yield text


def _decode_audio(raw, audio_format):
    if audio_format == "pcm":
        if len(raw) >= 2 and len(raw) % 2 == 0 and not raw.startswith(b"RIFF"):
            return raw, 24_000
    else:
        try:
            with wave.open(BytesIO(raw), "rb") as wav:
                rate, frames = wav.getframerate(), wav.getnframes()
                if wav.getnchannels() == 1 and wav.getsampwidth() == 2 and 8_000 <= rate <= 96_000:
                    audio = wav.readframes(frames)
                    if frames > 0 and len(audio) == frames * 2:
                        return audio, rate
        except (EOFError, wave.Error):
            pass
    raise SpeechError("The endpoint returned invalid audio. Use mono 16-bit WAV or 24 kHz raw PCM.")
