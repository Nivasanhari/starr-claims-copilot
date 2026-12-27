"""Only connect to a validated public IP. Keep the original host for HTTPS and SNI."""
from ipaddress import ip_address
from pathlib import Path
import re
import socket
import time
from urllib.parse import urlsplit

import urllib3

MAX_FILES = 12
MAX_FILE = 12 * 1024 * 1024
MAX_CLAIM = 48 * 1024 * 1024


def destination(url):
    if len(url) > 4096 or "\\" in url or any(ord(c) <= 32 for c in url):
        raise ValueError("Invalid URL")
    parts = urlsplit(url)
    if (parts.scheme not in ("http", "https") or not parts.hostname
            or parts.username is not None or "%" in parts.netloc or parts.fragment):
        raise ValueError("Unsupported URL")
    port = 443 if parts.scheme == "https" else 80
    if parts.port is not None and parts.port != port:
        raise ValueError("Unsupported port")
    host = parts.hostname.encode("idna").decode("ascii")
    if re.fullmatch(r"[0-9.]+", host):
        ip_address(host)  # reject abbreviated, integer and octal forms
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    for answer in addresses:
        address = ip_address(answer[4][0])
        if (not address.is_global or address.is_multicast or address.is_reserved
                or getattr(address, "ipv4_mapped", None) or getattr(address, "sixtofour", None)
                or getattr(address, "teredo", None) or getattr(address, "is_site_local", False)):
            raise ValueError("Non-public address")
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    return host, addresses[0][4][0], port, target


def download(url, limit):
    host, address, port, target = destination(url)
    if port == 443:
        pool = urllib3.HTTPSConnectionPool(address, port, server_hostname=host,
                                           assert_hostname=host, cert_reqs="CERT_REQUIRED")
    else:
        pool = urllib3.HTTPConnectionPool(address, port)
    authority = f"[{host}]" if ":" in host else host
    with pool, pool.urlopen("GET", target, headers={"Host": authority, "Accept-Encoding": "identity"},
                            timeout=urllib3.Timeout(connect=5, read=10), preload_content=False,
                            decode_content=False, redirect=False, retries=False) as response:
        if response.status in (429, 500, 502, 503, 504):
            raise OSError("Temporary upstream error")
        if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
            raise ValueError("Download rejected")
        if int(response.headers.get("Content-Length", 0)) > limit:
            raise ValueError("File too large")
        data = bytearray()
        deadline = time.monotonic() + 45
        while chunk := response.read1(65536, decode_content=False):
            if len(data) + len(chunk) > limit or time.monotonic() > deadline:
                raise ValueError("Download limit reached")
            data.extend(chunk)
        return data


def save_document(folder, index, data, remaining):
    if len(data) > min(remaining, MAX_FILE):
        raise ValueError("Upload limit exceeded")
    for signature, suffix in ((b"%PDF-", ".pdf"), (b"\xff\xd8\xff", ".jpg"),
                              (b"\x89PNG\r\n\x1a\n", ".png")):
        if data.startswith(signature):
            path = Path(folder) / f"{index:02}{suffix}"
            path.write_bytes(data)
            return path
    raise ValueError("Expected PDF, JPEG or PNG")


def fetch_files(folder, urls, progress):
    paths = []
    remaining = MAX_CLAIM
    for index, url in enumerate(urls):
        data = download(url, min(MAX_FILE, remaining))
        path = save_document(folder, index, data, remaining)
        paths.append((path, path.name))
        remaining -= len(data)
        progress(index + 1, len(urls))
    return paths
