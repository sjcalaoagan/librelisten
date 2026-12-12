"""Check the official GitHub release feed without blocking the desktop UI."""

from importlib.metadata import version
import json
import logging
import os
import re
import sqlite3
from time import time

from packaging.version import Version
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


LOG = logging.getLogger(__name__)
REPOSITORY = "sjcalaoagan/librelisten"
RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASE_PAGES = f"https://github.com/{REPOSITORY}/releases"
CHECK_INTERVAL = 24 * 60 * 60
MAX_RESPONSE = 512 * 1024
TAG = re.compile(r"v?(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
TOKEN = re.compile(r"[\x21-\x7e]{1,512}")


def newer_release(tag, installed):
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        return ""
    return tag if Version(tag) > installed else ""


def release_from_response(payload, installed):
    release = json.loads(payload)
    if not isinstance(release, dict) or not isinstance(release.get("tag_name"), str):
        raise ValueError("Invalid release response")
    if release.get("draft") or release.get("prerelease"):
        return ""
    tag = release["tag_name"]
    if not TAG.fullmatch(tag):
        raise ValueError("Unsupported release tag")
    return newer_release(tag, installed)


class ReleaseUpdates(QObject):
    changed = Signal()

    def __init__(self, library, saved, parent=None):
        super().__init__(parent)
        self.library = library
        self.installed = Version(version("librelisten"))
        self.preferences = {"automatic": True, "lastAttempt": 0, "available": "", "dismissed": ""} | saved
        self.result = ""
        configured_token = os.environ.get("LIBRELISTEN_GITHUB_TOKEN", "").strip()
        self.token = configured_token if TOKEN.fullmatch(configured_token) else ""
        self.reply = None
        self.network = QNetworkAccessManager(self)
        self.daily = QTimer(self, interval=60 * 60 * 1000)
        self.daily.timeout.connect(self.check_automatically)
        self.startup = QTimer(self, interval=1500, singleShot=True)
        self.startup.timeout.connect(self.check_automatically)
        self.deadline = QTimer(self, interval=10_000, singleShot=True)
        self.deadline.timeout.connect(self._abort)

    @Property("QVariantMap", notify=changed)
    def state(self):
        tag = newer_release(self.preferences["available"], self.installed)
        available = str(Version(tag)) if tag else ""
        return {
            "version": str(self.installed),
            "automatic": self.preferences["automatic"],
            "checking": self.reply is not None,
            "result": self.result,
            "available": available,
            "releaseUrl": f"{RELEASE_PAGES}/tag/{tag}" if tag else "",
            "showNotice": bool(available and available != self.preferences["dismissed"]),
            "hasToken": bool(self.token),
        }

    def _save(self, **changes):
        self.preferences.update(changes)
        try:
            self.library.set_setting("appUpdates", self.preferences)
        except sqlite3.Error:
            LOG.warning("Could not save release update preferences.")

    def start(self):
        if self.preferences["automatic"]:
            self.daily.start()
            self.startup.start()

    @Slot(bool)
    def setAutomatic(self, enabled):
        self._save(automatic=enabled)
        if enabled:
            self.start()
        else:
            self.daily.stop()
            self.startup.stop()
        self.changed.emit()

    @Slot()
    def dismissNotice(self):
        available = self.state["available"]
        if available:
            self._save(dismissed=available)
            self.changed.emit()

    @Slot(str, result=bool)
    def setSessionToken(self, token):
        token = token.strip()
        if token and not TOKEN.fullmatch(token):
            return False
        self.token = token
        self.changed.emit()
        return True

    def check_automatically(self):
        elapsed = int(time()) - self.preferences["lastAttempt"]
        if self.preferences["automatic"] and not 0 <= elapsed < CHECK_INTERVAL:
            self.checkNow()

    @Slot()
    def checkNow(self):
        if self.reply is not None:
            return
        self._save(lastAttempt=int(time()))
        request = QNetworkRequest(QUrl(RELEASE_API))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", b"LibreListen")
        request.setRawHeader(b"X-GitHub-Api-Version", b"2026-03-10")
        if self.token:
            request.setRawHeader(b"Authorization", b"Bearer " + self.token.encode("ascii"))
        self.reply = self.network.get(request)
        self.reply.setReadBufferSize(MAX_RESPONSE + 1)
        self.reply.readyRead.connect(self._limit_response)
        self.reply.finished.connect(self._complete)
        self.deadline.start()
        self.changed.emit()

    def _limit_response(self):
        if self.reply is not None and self.reply.bytesAvailable() > MAX_RESPONSE:
            self._abort()

    def _abort(self):
        if self.reply is not None:
            self.reply.abort()

    def _complete(self):
        reply = self.reply
        if reply is None:
            return
        self.reply = None
        self.deadline.stop()
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if status == 429 or (status == 403 and reply.rawHeader("X-RateLimit-Remaining") == b"0"):
            self.result = "limited"
        elif status == 404:
            self.result = "unavailable"
        elif status in {401, 403}:
            self.result = "denied"
        elif status != 200 or reply.error() != QNetworkReply.NetworkError.NoError:
            self.result = "failed"
        else:
            try:
                if reply.bytesAvailable() > MAX_RESPONSE:
                    raise ValueError("Release response too large")
                tag = release_from_response(bytes(reply.readAll()), self.installed)
            except ValueError:
                self.result = "invalid"
            else:
                self._save(available=tag)
                self.result = "available" if tag else "current"
        reply.deleteLater()
        self.changed.emit()

    def close(self):
        self.daily.stop()
        self.startup.stop()
        self.deadline.stop()
        reply, self.reply = self.reply, None
        if reply is not None:
            reply.abort()
            reply.deleteLater()
