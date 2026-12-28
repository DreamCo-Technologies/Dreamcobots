"""Optional paired-device HTTPS challenge responder; owner must start it manually.

It only signs short-lived challenges, never executes commands or returns device
data. Private TLS/device key files must be supplied by the paired owner device.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import ssl
import sys
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

if __package__:
    from .write_runtime_connection_probe import (
        ROOT,
        ProbeError,
        instant,
        load_signing_key,
        private_file,
        sign_device_challenge,
    )
else:
    from write_runtime_connection_probe import (
        ROOT,
        ProbeError,
        instant,
        load_signing_key,
        private_file,
        sign_device_challenge,
    )


class DeviceChallengeResponder:
    def __init__(self, key, token: str, environment: str):
        if (
            not 16 <= len(token) <= 4096
            or any(ord(c) < 33 or ord(c) > 126 for c in token)
            or environment not in {"sandbox", "production"}
        ):
            raise ProbeError("device_configuration_invalid")
        self.key = key
        self.token = token
        self.environment = environment
        self.used: dict[str, datetime] = {}

    def respond(
        self, authorization: str, target: str, now: datetime
    ) -> tuple[int, dict]:
        if not hmac.compare_digest(
            authorization.encode(), f"Bearer {self.token}".encode()
        ):
            return 401, {}
        try:
            p = urlsplit(target)
            values = parse_qs(p.query, strict_parsing=True, max_num_fields=4)
            if (
                p.path != "/runtime-probe"
                or p.scheme
                or p.netloc
                or p.fragment
                or set(values) != {"nonce", "commit_sha", "environment", "expires_at"}
                or any(len(v) != 1 for v in values.values())
            ):
                raise ProbeError("invalid_device_challenge")
            challenge = {k: v[0] for k, v in values.items()}
            if challenge["environment"] != self.environment:
                raise ProbeError("device_environment_mismatch")
            self.used = {
                nonce: expiry for nonce, expiry in self.used.items() if expiry > now
            }
            if challenge["nonce"] in self.used:
                return 409, {}
            if len(self.used) >= 1024:
                return 429, {}
            result = sign_device_challenge(challenge, self.key, now)
            self.used[challenge["nonce"]] = instant(challenge["expires_at"])
            return 200, result
        except (ProbeError, ValueError, TypeError):
            return 400, {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    try:
        config = json.loads(private_file(args.config, ROOT))
        if (
            config.get("schema") != "dreamco.runtime_device_probe_host.v1"
            or config.get("owner_approved") is not True
            or not sys.stdin.isatty()
        ):
            raise ProbeError("device_owner_approval_required")
        token = os.environ.get("BUDDY_DEVICE_PROBE_TOKEN", "")
        responder = DeviceChallengeResponder(
            load_signing_key(Path(config["device_key_file"]), ROOT),
            token,
            config["environment"],
        )
        host = config.get("bind_host", "127.0.0.1")
        port = config.get("port", 9443)
        if (
            not isinstance(host, str)
            or not isinstance(port, int)
            or isinstance(port, bool)
            or not 1024 <= port <= 65535
        ):
            raise ProbeError("device_bind_invalid")
        # TLS key must also be an owner-only host file, never a repo artifact.
        private_file(Path(config["tls_key_file"]), ROOT)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(config["tls_cert_file"], config["tls_key_file"])
        print(
            f"Device challenge endpoint listens on {host}:{port}; only signed health challenges, no command access."
        )
        if input("Type APPROVE DEVICE SERVER to start: ") != "APPROVE DEVICE SERVER":
            raise ProbeError("device_owner_did_not_approve")

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(8)

            def log_message(self, *_args):
                # No request path, authorization headers or response contents are logged.
                return

            def do_GET(self):
                if (
                    self.headers.get("Transfer-Encoding")
                    or self.headers.get("Content-Length", "0") != "0"
                ):
                    status, payload = 400, {}
                elif len(self.path) > 1024:
                    status, payload = 414, {}
                else:
                    status, payload = responder.respond(
                        self.headers.get("Authorization", ""),
                        self.path,
                        datetime.now(UTC),
                    )
                raw = json.dumps(payload, separators=(",", ":")).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        class BoundedTLSServer(HTTPServer):
            def get_request(self):
                connection, address = super().get_request()
                connection.settimeout(5)
                try:
                    return context.wrap_socket(connection, server_side=True), address
                except OSError:
                    connection.close()
                    raise

        with BoundedTLSServer((host, port), Handler) as server:
            server.serve_forever()
        return 0
    except KeyboardInterrupt:
        return 0
    except ProbeError as exc:
        print(f"Device server blocked: {exc}", file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError):
        print(
            "Device server blocked: invalid private configuration or TLS setup",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
