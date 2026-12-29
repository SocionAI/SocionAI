"""
Lightweight Zero-Dependency Local Development SMTP Capture Server & Web Inbox.
Maintains full Windows-native parity (runs cleanly without Docker via enterprise.ps1)
and exposes Mailpit-compatible REST endpoints (/api/v1/messages, /api/v1/message/{id},
DELETE /api/v1/messages) plus a SocionAI-styled HTML inspection inbox on :8025.
"""

from __future__ import annotations

import argparse
import asyncio
import email
import html
import json
import signal
import sys
import threading
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse


@dataclass(slots=True)
class CapturedEmail:
    id: str
    message_id: str
    sender: str
    recipients: list[str]
    subject: str
    text_body: str
    html_body: str
    raw_source: str
    created_at: str
    read: bool = False
    headers: dict[str, str] = field(default_factory=dict)

    def to_mailpit_summary(self) -> dict[str, Any]:
        snippet_source = (self.text_body or self.html_body or "").strip()
        return {
            "ID": self.id,
            "MessageID": self.message_id,
            "Read": self.read,
            "From": {"Name": "", "Address": self.sender},
            "To": [{"Name": "", "Address": r} for r in self.recipients],
            "Subject": self.subject,
            "Created": self.created_at,
            "Snippet": snippet_source[:180],
            "Text": self.text_body,
            "HTML": self.html_body,
        }

    def to_mailpit_detail(self) -> dict[str, Any]:
        payload = self.to_mailpit_summary()
        payload["Headers"] = self.headers
        return payload


class CapturedMailboxStore:
    """Thread-safe ring buffer holding captured development emails."""

    def __init__(self, max_messages: int = 500) -> None:
        self._lock = threading.Lock()
        self._messages: deque[CapturedEmail] = deque(maxlen=max_messages)

    def record_raw_message(
        self, *, mail_from: str, rcpt_to: list[str], raw_bytes: bytes
    ) -> CapturedEmail:
        msg = email.message_from_bytes(raw_bytes, policy=email_policy)
        text_parts: list[str] = []
        html_parts: list[str] = []

        if msg.is_multipart():
            for part in msg.walk():
                if part.is_multipart():
                    continue
                ctype = part.get_content_type()
                disp = str(part.get("Content-Disposition") or "")
                if "attachment" in disp.lower():
                    continue
                payload = part.get_content() if hasattr(part, "get_content") else None
                content = payload if isinstance(payload, str) else ""
                if ctype == "text/plain" and content:
                    text_parts.append(content)
                elif ctype == "text/html" and content:
                    html_parts.append(content)
        else:
            ctype = msg.get_content_type()
            payload = (
                msg.get_content()
                if hasattr(msg, "get_content")
                else raw_bytes.decode("utf-8", "replace")
            )
            content = payload if isinstance(payload, str) else str(payload)
            if ctype == "text/html":
                html_parts.append(content)
            else:
                text_parts.append(content)

        header_to = msg.get_all("To", [])
        parsed_recipients = rcpt_to or [str(x).strip() for x in header_to if str(x).strip()]
        record = CapturedEmail(
            id=str(uuid.uuid4()),
            message_id=str(msg.get("Message-ID") or f"<{uuid.uuid4()}@socionai.local>"),
            sender=mail_from or str(msg.get("From") or "no-reply@socionai.local"),
            recipients=parsed_recipients,
            subject=str(msg.get("Subject") or "(No Subject)"),
            text_body="\n".join(text_parts).strip(),
            html_body="\n".join(html_parts).strip(),
            raw_source=raw_bytes.decode("utf-8", "replace"),
            created_at=datetime.now(timezone.utc).isoformat(),
            headers={k: str(v) for k, v in msg.items()},
        )
        with self._lock:
            self._messages.appendleft(record)
        return record

    def list_messages(self, query: str | None = None, limit: int = 100) -> list[CapturedEmail]:
        with self._lock:
            items = list(self._messages)
        if query and query.strip():
            q = query.strip().lower()
            items = [
                m
                for m in items
                if q in m.subject.lower()
                or q in m.sender.lower()
                or any(q in r.lower() for r in m.recipients)
                or q in m.text_body.lower()
            ]
        return items[: max(1, min(limit, 500))]

    def get_message(self, msg_id: str) -> CapturedEmail | None:
        with self._lock:
            for item in self._messages:
                if item.id == msg_id:
                    item.read = True
                    return item
        return None

    def clear(self) -> int:
        with self._lock:
            count = len(self._messages)
            self._messages.clear()
            return count


def _render_html_inbox(store: CapturedMailboxStore, selected_id: str | None = None) -> str:
    items = store.list_messages(limit=100)
    selected = store.get_message(selected_id) if selected_id else (items[0] if items else None)

    rows_html = "".join(
        f"""
        <a href="/?id={html.escape(m.id)}" style="display:block;padding:12px 14px;border-bottom:1px solid #e5d8c5;text-decoration:none;color:#100D08;background:{"#FBEEDB" if selected and selected.id == m.id else "#FFFFFF"};">
          <div style="font-weight:700;font-size:14px;">{html.escape(m.subject)}</div>
          <div style="font-size:12px;color:#6b5c4d;margin-top:2px;">To: {html.escape(", ".join(m.recipients))}</div>
          <div style="font-size:11px;color:#94122C;margin-top:2px;">{html.escape(m.created_at)}</div>
        </a>
        """
        for m in items
    )
    if not rows_html:
        rows_html = '<div style="padding:24px;text-align:center;color:#6b5c4d;font-size:13px;">No captured development emails yet.</div>'

    detail_html = (
        f"""
        <div style="padding:20px;">
          <h2 style="margin:0 0 6px;font-size:18px;color:#100D08;">{html.escape(selected.subject)}</h2>
          <p style="margin:0 0 12px;font-size:12px;color:#6b5c4d;">
            <strong>From:</strong> {html.escape(selected.sender)} &nbsp;|&nbsp;
            <strong>To:</strong> {html.escape(", ".join(selected.recipients))} &nbsp;|&nbsp;
            <strong>Captured:</strong> {html.escape(selected.created_at)}
          </p>
          <div style="border:1px solid #e5d8c5;border-radius:8px;padding:16px;background:#FFFFFF;margin-bottom:14px;">
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#94122C;margin-bottom:8px;">HTML Preview</div>
            <iframe title="Email HTML Preview" style="width:100%;min-height:280px;border:0;" srcdoc="{html.escape(selected.html_body or f"<pre>{html.escape(selected.text_body)}</pre>")}"></iframe>
          </div>
          <div style="border:1px solid #e5d8c5;border-radius:8px;padding:14px;background:#FBEEDB;">
            <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#100D08;margin-bottom:6px;">Plain Text Body</div>
            <pre style="margin:0;white-space:pre-wrap;font-family:Consolas,monospace;font-size:12px;color:#100D08;">{html.escape(selected.text_body or "(No plain text part)")}</pre>
          </div>
        </div>
        """
        if selected
        else '<div style="padding:36px;text-align:center;color:#6b5c4d;">Select a message to inspect its subject, HTML preview, and OTP/text content.</div>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>SocionAI DEV Email Capture Inbox</title>
</head>
<body style="margin:0;font-family:'Calibri','Segoe UI',system-ui,sans-serif;background:#F9F6F0;color:#100D08;">
  <header style="display:flex;align-items:center;justify-content:space-between;padding:14px 20px;background:#100D08;color:#FFFFFF;border-bottom:3px solid #E32200;">
    <div>
      <strong style="font-size:16px;letter-spacing:0.4px;">SocionAI DEV SMTP Capture Inbox</strong>
      <span style="margin-left:10px;background:#E32200;color:#FFFFFF;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700;">LOCAL DEV ONLY</span>
    </div>
    <div style="font-size:12px;">
      Total Captured: <strong>{len(items)}</strong>
      &nbsp;|&nbsp; <a href="/api/v1/messages" style="color:#FF9408;text-decoration:none;font-weight:700;">JSON API</a>
      &nbsp;|&nbsp; <button onclick="fetch('/api/v1/messages',{{method:'DELETE'}}).then(()=>location.href='/')" style="background:#E32200;color:#FFFFFF;border:0;border-radius:4px;padding:5px 10px;font-weight:700;cursor:pointer;">Clear Inbox</button>
    </div>
  </header>
  <div style="display:grid;grid-template-columns:340px 1fr;min-height:calc(100vh - 55px);">
    <aside style="border-right:1px solid #e5d8c5;background:#FFFFFF;overflow-y:auto;">{rows_html}</aside>
    <main>{detail_html}</main>
  </div>
</body>
</html>"""


def _make_http_handler(store: CapturedMailboxStore) -> type[BaseHTTPRequestHandler]:
    class DevMailHttpHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path in ("/livez", "/readyz", "/health"):
                self._send_json(200, {"status": "healthy", "service": "socionai-dev-mail-capture"})
                return
            if parsed.path == "/api/v1/messages":
                qs = parse_qs(parsed.query)
                q = (qs.get("query") or [""])[0]
                limit = int((qs.get("limit") or ["100"])[0])
                msgs = store.list_messages(query=q, limit=limit)
                unread = sum(1 for m in msgs if not m.read)
                self._send_json(
                    200,
                    {
                        "total": len(msgs),
                        "unread": unread,
                        "count": len(msgs),
                        "messages_unread": unread,
                        "messages": [m.to_mailpit_summary() for m in msgs],
                    },
                )
                return
            if parsed.path.startswith("/api/v1/message/"):
                msg_id = parsed.path.split("/api/v1/message/", 1)[1].strip("/")
                item = store.get_message(msg_id)
                if item is None:
                    self._send_json(404, {"error": "Message not found"})
                else:
                    self._send_json(200, item.to_mailpit_detail())
                return
            qs = parse_qs(parsed.query)
            selected_id = (qs.get("id") or [None])[0]
            body = _render_html_inbox(store, selected_id=selected_id).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/v1/messages":
                cleared = store.clear()
                self._send_json(200, {"deleted": cleared})
                return
            self._send_json(404, {"error": "Not found"})

    return DevMailHttpHandler


async def _handle_smtp_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    store: CapturedMailboxStore,
) -> None:
    writer.write(b"220 socionai-dev-mail ESMTP Ready\r\n")
    await writer.drain()

    mail_from = ""
    rcpt_to: list[str] = []
    in_data = False
    data_lines: list[bytes] = []

    try:
        while True:
            raw_line = await reader.readline()
            if not raw_line:
                break
            if in_data:
                stripped = raw_line.rstrip(b"\r\n")
                if stripped == b".":
                    in_data = False
                    store.record_raw_message(
                        mail_from=mail_from,
                        rcpt_to=rcpt_to,
                        raw_bytes=b"\r\n".join(data_lines),
                    )
                    mail_from = ""
                    rcpt_to = []
                    data_lines = []
                    writer.write(b"250 2.0.0 Ok: queued cleanly in local DEV inbox\r\n")
                    await writer.drain()
                else:
                    if stripped.startswith(b".."):
                        stripped = stripped[1:]
                    data_lines.append(stripped)
                continue

            line = raw_line.decode("utf-8", "replace").strip()
            upper = line.upper()
            if upper.startswith("EHLO"):
                writer.write(b"250-socionai-dev-mail\r\n250-8BITMIME\r\n250 OK\r\n")
            elif upper.startswith("HELO") or upper.startswith("NOOP"):
                writer.write(b"250 OK\r\n")
            elif upper.startswith("RSET"):
                mail_from = ""
                rcpt_to = []
                data_lines = []
                writer.write(b"250 OK\r\n")
            elif upper.startswith("MAIL FROM:"):
                addr = line.split(":", 1)[1].strip().strip("<>")
                mail_from = addr
                writer.write(b"250 OK\r\n")
            elif upper.startswith("RCPT TO:"):
                addr = line.split(":", 1)[1].strip().strip("<>")
                if addr:
                    rcpt_to.append(addr)
                writer.write(b"250 OK\r\n")
            elif upper == "DATA":
                in_data = True
                data_lines = []
                writer.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
            elif upper.startswith("AUTH"):
                writer.write(b"235 Authentication succeeded\r\n")
            elif upper == "QUIT":
                writer.write(b"221 Bye\r\n")
                await writer.drain()
                break
            else:
                writer.write(b"250 OK\r\n")
            await writer.drain()
    except ConnectionResetError, BrokenPipeError, EOFError:
        pass
    finally:
        writer.close()


class DevMailServerHandle:
    """In-process handle usable both for CLI execution and deterministic automated test fixtures."""

    def __init__(
        self, host: str = "127.0.0.1", smtp_port: int = 1025, web_port: int = 8025
    ) -> None:
        self.host = host
        self.smtp_port = smtp_port
        self.web_port = web_port
        self.store = CapturedMailboxStore()
        self._smtp_server: asyncio.AbstractServer | None = None
        self._http_server: ThreadingHTTPServer | None = None
        self._http_thread: threading.Thread | None = None

    async def start(self) -> None:
        handler_cls = _make_http_handler(self.store)
        self._http_server = ThreadingHTTPServer((self.host, self.web_port), handler_cls)
        self.web_port = int(self._http_server.server_address[1])
        self._http_thread = threading.Thread(target=self._http_server.serve_forever, daemon=True)
        self._http_thread.start()

        self._smtp_server = await asyncio.start_server(
            lambda r, w: _handle_smtp_client(r, w, self.store),
            self.host,
            self.smtp_port,
        )
        sock = self._smtp_server.sockets[0]
        self.smtp_port = int(sock.getsockname()[1])

    async def stop(self) -> None:
        if self._smtp_server is not None:
            self._smtp_server.close()
            await self._smtp_server.wait_closed()
            self._smtp_server = None
        if self._http_server is not None:
            self._http_server.shutdown()
            self._http_server.server_close()
            self._http_server = None


async def _serve_forever(host: str, smtp_port: int, web_port: int) -> None:
    handle = DevMailServerHandle(host=host, smtp_port=smtp_port, web_port=web_port)
    await handle.start()
    print(
        f"[socionai-dev-mail] SMTP listening on {host}:{handle.smtp_port} | "
        f"Web Inbox on http://{host}:{handle.web_port}",
        flush=True,
    )
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass
    try:
        await stop_event.wait()
    except asyncio.CancelledError:
        pass
    finally:
        await handle.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SocionAI DEV SMTP Capture Server & Web Inbox")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--smtp-port", type=int, default=1025)
    parser.add_argument("--web-port", type=int, default=8025)
    args = parser.parse_args(argv)
    try:
        asyncio.run(_serve_forever(args.host, args.smtp_port, args.web_port))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
