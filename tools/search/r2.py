#!/usr/bin/env python3
"""A minimal client for Cloudflare R2's S3-compatible API: PUT, GET and HEAD, signed with AWS
Signature Version 4, standard library only.

Credentials come from the environment (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY) or
from ~/.config/museum-companion/r2-data.env (KEY=value lines), which must be mode 600. Create the
key in the Cloudflare dashboard: R2 → Manage API tokens → Create API token, permission
"Object Read & Write", limited to the bucket museum-companion-data (see tools/search/README.md).

  python3 tools/search/r2.py --self-test     checks the signer against AWS's published example (no network)
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import http.client
import os
import re
import socket
import stat
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

CREDENTIALS_FILE = os.path.expanduser("~/.config/museum-companion/r2-data.env")
NEEDED = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")
EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()


class R2Error(Exception):
    """A request that failed. `retryable` is False when asking again can't help (HTTP 4xx other than
    429: a wrong key or bucket, a skewed clock, a refused request) or the client was stopped."""

    def __init__(self, message, retryable=True):
        super().__init__(message)
        self.retryable = retryable


def load_credentials(path=CREDENTIALS_FILE):
    """{R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY} from the environment when all three are
    set there, else from `path`, which is only read when it's a file of yours with mode 600."""
    if all(os.environ.get(name) for name in NEEDED):
        values = {name: os.environ[name].strip() for name in NEEDED}
    else:
        if not os.path.exists(path):
            raise R2Error(f"no R2 credentials: set {', '.join(NEEDED)} or create {path} (mode 600); "
                          f"see tools/search/README.md")
        info = os.stat(path)
        if not stat.S_ISREG(info.st_mode):
            raise R2Error(f"{path} isn't a plain file")
        if stat.S_IMODE(info.st_mode) != 0o600:
            raise R2Error(f"{path} has mode {stat.S_IMODE(info.st_mode):03o}; it holds a secret key, so it must be "
                          f"600 (chmod 600 {path})")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise R2Error(f"{path} belongs to another user")
        values = {}
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if key.startswith("export "):
                    key = key[len("export "):].strip()
                values[key] = value.strip().strip("'\"")
        missing = [name for name in NEEDED if not values.get(name)]
        if missing:
            raise R2Error(f"{path} lacks {', '.join(missing)}")
        values = {name: values[name] for name in NEEDED}
    if not re.fullmatch(r"[A-Za-z0-9]+", values["R2_ACCOUNT_ID"]):
        raise R2Error("R2_ACCOUNT_ID should be the account's ID (letters and digits only)")
    return values


def _hmac(key, text):
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).digest()


def sign_v4(method, host, path, query, headers, payload_sha256, access_key, secret_key, amz_date,
            region="auto", service="s3"):
    """The Authorization header for a request. `headers` are the headers to sign, without
    Authorization, and must include host, x-amz-date and x-amz-content-sha256. `path` is already
    URI-encoded; `query` is a list of (name, value) pairs."""
    names = sorted(name.lower() for name in headers)
    lowered = {name.lower(): " ".join(str(value).strip().split()) for name, value in headers.items()}
    canonical_query = "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}" for k, v in sorted(query))
    canonical = "\n".join([
        method, path, canonical_query,
        "".join(f"{name}:{lowered[name]}\n" for name in names),
        ";".join(names), payload_sha256])
    day = amz_date[:8]
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode("utf-8")).hexdigest()])
    key = ("AWS4" + secret_key).encode("utf-8")
    for part in (day, region, service, "aws4_request"):
        key = _hmac(key, part)
    signature = hmac.new(key, to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={';'.join(names)}, "
            f"Signature={signature}")


class R2Client:
    """PUT, GET and HEAD objects in one bucket, path-style, with retries on 429/5xx and network
    errors. Thread-safe; setting `stop` makes every request give up at its next retry."""

    def __init__(self, credentials, bucket, timeout=300, attempts=5):
        self.access_key = credentials["R2_ACCESS_KEY_ID"]
        self.secret_key = credentials["R2_SECRET_ACCESS_KEY"]
        self.account = credentials["R2_ACCOUNT_ID"]
        self.host = f"{self.account}.r2.cloudflarestorage.com"
        self.bucket = bucket
        self.timeout = timeout
        self.attempts = attempts
        self.stop = threading.Event()

    def _path(self, key):
        if not key or key.startswith("/") or "\0" in key:
            raise R2Error(f"bad key {key!r}", retryable=False)
        return "/" + urllib.parse.quote(self.bucket, safe="") + "/" + urllib.parse.quote(key, safe="/-_.~")

    def _request(self, method, key, body=b"", extra_headers=None):
        """(status, lower-cased headers, body); 404 is returned, not raised, for GET and HEAD."""
        path = self._path(key)
        payload = hashlib.sha256(body).hexdigest() if body else EMPTY_SHA256
        delay = 1.0
        for attempt in range(1, self.attempts + 1):
            if self.stop.is_set():
                raise R2Error(f"{method} {key}: stopped", retryable=False)
            amz_date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            headers = {"host": self.host, "x-amz-date": amz_date, "x-amz-content-sha256": payload}
            headers.update(extra_headers or {})
            headers["Authorization"] = sign_v4(method, self.host, path, [], headers, payload,
                                               self.access_key, self.secret_key, amz_date)
            request = urllib.request.Request(f"https://{self.host}{path}", data=body if method == "PUT" else None,
                                             method=method, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = response.read()
                    return response.status, {k.lower(): v for k, v in response.headers.items()}, data
            except urllib.error.HTTPError as error:
                if method in ("GET", "HEAD") and error.code == 404:
                    return 404, {}, b""
                detail = error.read()[:300].decode("utf-8", "replace") if method != "HEAD" else ""
                retryable = error.code in (429, 500, 502, 503, 504)
                if not retryable or attempt == self.attempts:
                    raise R2Error(f"{method} {key}: HTTP {error.code} {detail}".strip(), retryable) from error
                problem = f"HTTP {error.code}"
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError,
                    http.client.HTTPException, OSError) as error:
                if attempt == self.attempts:
                    raise R2Error(f"{method} {key}: {error}") from error
                problem = str(error)
            if self.stop.wait(delay):  # sleeps, unless stopped meanwhile
                raise R2Error(f"{method} {key}: stopped ({problem})", retryable=False)
            delay = min(delay * 2, 30)
        raise R2Error(f"{method} {key}: gave up ({problem})")

    def put_object(self, key, body, content_type, cache_control=None):
        """Uploads `body` (bytes) to `key`; returns the response headers (with the ETag)."""
        headers = {"content-type": content_type, "content-length": str(len(body))}
        if cache_control:
            headers["cache-control"] = cache_control
        status, response_headers, _ = self._request("PUT", key, body, headers)
        return response_headers

    def put_file(self, key, path, content_type, cache_control=None):
        with open(path, "rb") as f:
            return self.put_object(key, f.read(), content_type, cache_control)

    def get_object(self, key):
        """The object's bytes, or None if absent."""
        status, _, data = self._request("GET", key)
        return None if status == 404 else data

    def head_object(self, key):
        """The object's headers (content-length, etag, content-type, cache-control, …), or None if absent."""
        status, headers, _ = self._request("HEAD", key)
        return None if status == 404 else headers


def self_test():
    """AWS's documented example, "GET Object" in "Signature Calculations for the Authorization Header"."""
    headers = {"Host": "examplebucket.s3.amazonaws.com", "Range": "bytes=0-9",
               "x-amz-content-sha256": EMPTY_SHA256, "x-amz-date": "20130524T000000Z"}
    authorization = sign_v4("GET", "examplebucket.s3.amazonaws.com", "/test.txt", [], headers, EMPTY_SHA256,
                            "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "20130524T000000Z",
                            region="us-east-1", service="s3")
    expected = ("AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/s3/aws4_request, "
                "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date, "
                "Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
    if authorization != expected:
        raise R2Error(f"SigV4 self-test failed:\n  got      {authorization}\n  expected {expected}")
    print("SigV4 self-test passed (AWS's GET Object example)")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        sys.exit(__doc__)
