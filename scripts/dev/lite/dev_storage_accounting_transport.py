"""Authenticated local transport for independently administered P4 authorities.

The wire protocol is a bounded length-prefixed JSON message over a protected
Unix-domain socket.  Every request is signed by the reviewed executor key and
every response is signed by the authority key.  Socket reachability is never
treated as trust: the client verifies the configured authority identity and
the server verifies the configured executor identity before dispatching a
command.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import stat
import struct
import time
import re

import dev_storage_policy as p
from dev_storage_accounting_journal import Journal, JournalError


PROTOCOL_VERSION = "pocketlab-lite.p4-accounting-transport/v1"
MAX_MESSAGE = 64 * 1024
MAX_FRAME = MAX_MESSAGE + 4
MAX_TIMEOUT = 10.0
MAX_CONNECTIONS = 4
HEX64 = re.compile(r"^[a-f0-9]{64}$")


class TransportError(p.PolicyError):
    """Sanitized transport or peer-authentication failure."""


def _fail(reason):
    raise TransportError("P4_ACCOUNTING_TRANSPORT_" + reason)


def _key_bytes(value, *, private=False):
    expected = 32 if private else 32
    if not isinstance(value, (bytes, bytearray)) or len(value) != expected:
        _fail("KEY_INVALID")
    return bytes(value)


def _sign(private_key, body):
    try:
        return private_key.sign(p.canonical(body)).hex()
    except (AttributeError, TypeError, ValueError) as exc:
        raise TransportError("P4_ACCOUNTING_TRANSPORT_SIGN_FAILED") from exc


def _verify(public_key, signature, body):
    if not isinstance(signature, str) or len(signature) != 128:
        _fail("SIGNATURE_INVALID")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(
            bytes.fromhex(signature), p.canonical(body))
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise TransportError("P4_ACCOUNTING_TRANSPORT_SIGNATURE_INVALID") from exc


def _frame(value):
    raw = p.canonical(value)
    if len(raw) > MAX_MESSAGE:
        _fail("MESSAGE_TOO_LARGE")
    return struct.pack("!I", len(raw)) + raw


def _read_exact(stream, size):
    if size < 0 or size > MAX_FRAME:
        _fail("FRAME_INVALID")
    chunks = []
    remaining = size
    while remaining:
        chunk = stream.recv(min(65536, remaining))
        if not chunk:
            _fail("DISCONNECTED")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _receive(stream):
    header = _read_exact(stream, 4)
    length = struct.unpack("!I", header)[0]
    if length == 0 or length > MAX_MESSAGE:
        _fail("FRAME_INVALID")
    try:
        value = p.decode(_read_exact(stream, length).decode("utf-8"))
    except (UnicodeError, ValueError, TypeError) as exc:
        raise TransportError("P4_ACCOUNTING_TRANSPORT_MESSAGE_INVALID") from exc
    if not isinstance(value, dict):
        _fail("MESSAGE_INVALID")
    return value


def _send(stream, value):
    data = _frame(value)
    stream.sendall(data)


def _private_socket_parent(path):
    path = Path(path)
    if not path.is_absolute() or len(str(path).encode()) >= 104:
        _fail("ENDPOINT_INVALID")
    parent = path.parent
    if parent.is_symlink() or not parent.is_dir():
        _fail("ENDPOINT_PARENT_INVALID")
    mode = parent.stat().st_mode
    if mode & 0o077:
        _fail("ENDPOINT_PARENT_NOT_PRIVATE")
    return path


def _validate_socket(path):
    try:
        info = path.lstat()
    except OSError as exc:
        raise TransportError("P4_ACCOUNTING_TRANSPORT_ENDPOINT_UNAVAILABLE") from exc
    if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & 0o077):
        _fail("ENDPOINT_IDENTITY_INVALID")


def _time_window(issued_at, expires_at, now=None):
    now = p.instant(now or p.utc(datetime.now(timezone.utc).isoformat()))
    issued, expires = p.instant(issued_at), p.instant(expires_at)
    if not issued <= now < expires or expires - issued > timedelta(minutes=5):
        _fail("MESSAGE_STALE")


def _validate_request(value, executor):
    required = {"protocol_version", "request_id", "nonce", "executor_id",
                "issued_at", "expires_at", "command", "payload", "signature"}
    if set(value) != required or value["protocol_version"] != PROTOCOL_VERSION:
        _fail("REQUEST_INVALID")
    if not all(isinstance(value.get(key), str) for key in
               ("request_id", "nonce", "executor_id", "issued_at", "expires_at", "command", "signature")):
        _fail("REQUEST_INVALID")
    if (not HEX64.fullmatch(value["request_id"])
            or not HEX64.fullmatch(value["nonce"])
            or value["executor_id"] != executor["key_id"]):
        _fail("REQUEST_IDENTITY_INVALID")
    if not isinstance(value["payload"], dict) or len(p.canonical(value["payload"])) > MAX_MESSAGE // 2:
        _fail("REQUEST_PAYLOAD_INVALID")
    _time_window(value["issued_at"], value["expires_at"])
    body = {key: value[key] for key in required if key != "signature"}
    _verify(executor["public_key"], value["signature"], body)
    return body


def _validate_response(value, authority, request):
    required = {"protocol_version", "request_id", "nonce", "authority_id",
                "authority_type", "key_id", "issued_at", "expires_at",
                "ok", "result", "error", "signature"}
    if set(value) != required or value["protocol_version"] != PROTOCOL_VERSION:
        _fail("RESPONSE_INVALID")
    if (value["request_id"] != request["request_id"] or value["nonce"] != request["nonce"]
            or value["authority_id"] != authority["authority_id"]
            or value["authority_type"] != authority["authority_type"]
            or value["key_id"] != authority["key_id"]):
        _fail("RESPONSE_IDENTITY_INVALID")
    if type(value["ok"]) is not bool or not isinstance(value["result"], dict):
        _fail("RESPONSE_INVALID")
    if value["error"] is not None and not isinstance(value["error"], str):
        _fail("RESPONSE_INVALID")
    _time_window(value["issued_at"], value["expires_at"])
    body = {key: value[key] for key in required if key != "signature"}
    _verify(authority["public_key"], value["signature"], body)
    return body


class AuthorityServer:
    """Bounded one-request-per-connection Unix socket server."""

    def __init__(self, *, endpoint, authority, executor, private_key, journal,
                 handler, once=False):
        self.endpoint = _private_socket_parent(endpoint)
        self.authority = dict(authority)
        self.executor = dict(executor)
        self.private_key = private_key
        self.journal = journal
        self.handler = handler
        self.once = once
        self._socket = None
        self._stop = False
        if self.authority.get("authority_id") is None or self.authority.get("authority_type") not in {
                "physical_backing", "service_resource"}:
            _fail("AUTHORITY_INVALID")
        if (not HEX64.fullmatch(self.executor.get("key_id", ""))
                or not isinstance(self.executor.get("public_key"), str)):
            _fail("EXECUTOR_INVALID")

    def bind(self):
        if self.endpoint.exists():
            info = self.endpoint.lstat()
            if (not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077):
                _fail("ENDPOINT_OCCUPIED")
            self.endpoint.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            server.bind(str(self.endpoint))
            os.chmod(self.endpoint, 0o600)
            server.listen(MAX_CONNECTIONS)
            server.settimeout(0.5)
        except OSError as exc:
            server.close()
            raise TransportError("P4_ACCOUNTING_TRANSPORT_BIND_FAILED") from exc
        self._socket = server
        return self

    def close(self):
        self._stop = True
        if self._socket is not None:
            self._socket.close()
            self._socket = None
        try:
            if self.endpoint.exists() and stat.S_ISSOCK(self.endpoint.lstat().st_mode):
                self.endpoint.unlink()
        except OSError:
            pass

    def _response(self, request, *, ok, result=None, error=None):
        now = p.utc(datetime.now(timezone.utc).isoformat())
        body = {"protocol_version": PROTOCOL_VERSION,
                "request_id": request["request_id"], "nonce": request["nonce"],
                "authority_id": self.authority["authority_id"],
                "authority_type": self.authority["authority_type"],
                "key_id": self.authority["key_id"], "issued_at": now,
                "expires_at": p.utc((p.instant(now) + timedelta(minutes=5)).isoformat()),
                "ok": ok, "result": result if isinstance(result, dict) else {},
                "error": error if isinstance(error, str) else None}
        return {**body, "signature": _sign(self.private_key, body)}

    def _handle(self, stream):
        stream.settimeout(MAX_TIMEOUT)
        request = _receive(stream)
        body = _validate_request(request, self.executor)
        cached = self.journal.lookup_request(body["request_id"], body["nonce"], body)
        if cached is not None:
            _send(stream, cached)
            return
        try:
            result = self.handler(body)
            response = self._response(body, ok=True, result=result)
        except (TransportError, JournalError, p.PolicyError) as exc:
            code = str(exc)
            response = self._response(body, ok=False, result={},
                                      error=code if code.startswith("P4_") else "P4_ACCOUNTING_TRANSPORT_PEER_ERROR")
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            response = self._response(body, ok=False, result={}, error="P4_ACCOUNTING_TRANSPORT_PEER_ERROR")
        response = self.journal.record_request(body["request_id"], body["nonce"],
                                               body, response)
        _send(stream, response)

    def serve_once(self, timeout=MAX_TIMEOUT):
        if self._socket is None:
            self.bind()
        self._socket.settimeout(min(float(timeout), MAX_TIMEOUT))
        try:
            stream, _ = self._socket.accept()
        except socket.timeout:
            return False
        try:
            with stream:
                self._handle(stream)
        except (TransportError, OSError, ValueError, TypeError):
            try:
                stream.close()
            except OSError:
                pass
        return True

    def serve(self, *, timeout=MAX_TIMEOUT):
        if self._socket is None:
            self.bind()
        try:
            while not self._stop:
                self.serve_once(timeout=timeout)
                if self.once:
                    break
        finally:
            self.close()


class AuthorityClient:
    """Signed request client with exact idempotent retries."""

    def __init__(self, *, endpoint, authority, executor_id, private_key,
                 timeout=MAX_TIMEOUT):
        self.endpoint = _private_socket_parent(endpoint)
        self.authority = dict(authority)
        self.executor_id = executor_id
        self.private_key = private_key
        self.timeout = min(float(timeout), MAX_TIMEOUT)
        self._request_cache = {}
        if self.authority.get("authority_id") is None or self.authority.get("public_key") is None:
            _fail("AUTHORITY_INVALID")

    def request(self, command, payload, *, request_id=None, nonce=None, retries=1):
        if not isinstance(command, str) or not command or len(command) > 64:
            _fail("COMMAND_INVALID")
        if not isinstance(payload, dict):
            _fail("PAYLOAD_INVALID")
        request_id = request_id or secrets.token_hex(32)
        nonce = nonce or secrets.token_hex(32)
        cache_key = (request_id, nonce)
        cached = self._request_cache.get(cache_key)
        if cached is not None:
            if cached["command"] != command or cached["payload"] != payload:
                _fail("REQUEST_CONFLICT")
            request = cached["request"]
            body = cached["body"]
        else:
            now = p.utc(datetime.now(timezone.utc).isoformat())
            body = {"protocol_version": PROTOCOL_VERSION, "request_id": request_id,
                    "nonce": nonce, "executor_id": self.executor_id, "issued_at": now,
                    "expires_at": p.utc((p.instant(now) + timedelta(minutes=5)).isoformat()),
                    "command": command, "payload": payload}
            request = {**body, "signature": _sign(self.private_key, body)}
            if len(self._request_cache) >= 32:
                self._request_cache.pop(next(iter(self._request_cache)))
            self._request_cache[cache_key] = {"command": command, "payload": payload,
                                              "body": body, "request": request}
        last = None
        for _ in range(max(0, min(retries, 2)) + 1):
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
                    stream.settimeout(self.timeout)
                    _validate_socket(self.endpoint)
                    stream.connect(str(self.endpoint))
                    _send(stream, request)
                    response = _receive(stream)
                verified = _validate_response(response, self.authority, body)
                if not verified["ok"]:
                    raise TransportError(verified["error"] or "P4_ACCOUNTING_TRANSPORT_PEER_ERROR")
                return verified["result"]
            except TransportError as exc:
                if str(exc).startswith("P4_ACCOUNTING_TRANSPORT_PEER_"):
                    raise
                last = exc
            except (OSError, ValueError, TypeError) as exc:
                last = TransportError("P4_ACCOUNTING_TRANSPORT_UNAVAILABLE")
            time.sleep(0.02)
        if last is not None:
            raise last
        _fail("UNAVAILABLE")
