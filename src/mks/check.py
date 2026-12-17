# -*- coding: utf-8 -*-

import logging
import json
import socket
import ssl
import requests
import idna

from datetime import datetime, timezone


def _der_read(data: bytes, pos: int):
    """Read one DER TLV at pos; return (tag, value_start, value_end)."""
    tag = data[pos]
    length = data[pos + 1]
    pos += 2
    if length & 0x80:
        n = length & 0x7F
        length = int.from_bytes(data[pos:pos + n], "big")
        pos += n
    return tag, pos, pos + length


def _cert_not_after(der: bytes) -> datetime:
    """Extract notAfter from a DER-encoded X.509 certificate."""
    _, pos, _ = _der_read(der, 0)            # Certificate SEQUENCE
    _, pos, _ = _der_read(der, pos)          # TBSCertificate SEQUENCE
    if der[pos] == 0xA0:                     # optional [0] version
        pos = _der_read(der, pos)[2]
    for _ in range(3):                       # serial, signature alg, issuer
        pos = _der_read(der, pos)[2]
    _, pos, _ = _der_read(der, pos)          # Validity SEQUENCE
    pos = _der_read(der, pos)[2]             # skip notBefore
    tag, start, end = _der_read(der, pos)    # notAfter
    value = der[start:end].decode("ascii")
    fmt = "%y%m%d%H%M%SZ" if tag == 0x17 else "%Y%m%d%H%M%SZ"
    return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)


def get_tls_days_left(host: str, port: int = 443, timeout: int = 10) -> float:
    """Days until the server certificate expires (negative if already expired).

    Verification is disabled so that expired/invalid certificates can still be read.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as tls:
            der = tls.getpeercert(binary_form=True)

    delta = _cert_not_after(der) - datetime.now(timezone.utc)
    return delta.total_seconds() / 86400


TLS_UNTRUSTED_MARK = " (!)"


def format_tls_days(days: float, trusted: bool = True) -> str:
    return f"{days:.1f} дн." + ("" if trusted else TLS_UNTRUSTED_MARK)


def get_latest_version(github_token: str) -> str:
    try:
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {github_token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        resp = requests.get("https://api.github.com/repos/nochlezhka/mks/tags", headers=headers)
        resp.raise_for_status()

    except requests.exceptions.RequestException as ex:
        logging.error(f"Failed to fetch tags page: {ex}")
        return None

    try:
        content = json.loads(resp.content.decode("utf-8"))
        return content[0].get("name").replace("/", "-") if len(content) != 0 else None

    except UnicodeDecodeError as ex:
        logging.error(f"Failed to decode response content: {ex}")
        return None

    except json.JSONDecodeError as ex:
        logging.error(f"Failed to parse JSON: {ex}")
        return None


def get_short_status(clients, default_version_endpoint):
    header = ['клиент', 'версия', 'статус']
    data = []

    for client in clients:
        try:
            response = requests.get(
                url=f"https://{client['url']}/",
                timeout=10
            )
            response.raise_for_status()
            status = "ok"
        except Exception as ex:
            logging.error(ex)
            status = "fail"

        endpoint = client['endpoint'] if client.get('endpoint') else default_version_endpoint

        try:
            response = requests.get(
                url=f"https://{client['url']}/{endpoint}",
                timeout=10,
                verify=False
            )
            response.raise_for_status()
            version = response.text.strip()

            version = (version[:12] + '..') if len(version) > 12 else version
        except Exception as ex:
            logging.error(ex)
            version = "?"

        data.append([client['name'], version, status])

    return header, data


def get_long_status(clients, default_version_endpoint):
    header = ['клиент', 'версия', 'статус', 'TLS', 'облако', 'URL']
    data = []

    for client in clients:
        try:
            response = requests.get(
                url=f"https://{client['url']}/",
                timeout=10
            )
            response.raise_for_status()
            status = "ok"
            tls_trusted = True
        except requests.exceptions.SSLError as ex:
            logging.error(f"SSL certificate error: {ex}")
            status = "ok"
            tls_trusted = False
        except Exception as ex:
            logging.error(ex)
            status = "fail"
            tls_trusted = True

        try:
            ssl_status = format_tls_days(get_tls_days_left(client['url']), tls_trusted)
        except Exception as ex:
            logging.error(f"Failed to read TLS certificate of {client['url']}: {ex}")
            ssl_status = "fail"

        endpoint = client['endpoint'] if client.get('endpoint') else default_version_endpoint

        try:
            response = requests.get(
                url=f"https://{client['url']}/{endpoint}",
                timeout=10,
                verify=False
            )
            response.raise_for_status()
            version = response.text.strip()

            version = (version[:12] + '..') if len(version) > 12 else version
        except Exception as ex:
            logging.error(ex)
            version = "?"

        data.append([client['name'], version, status, ssl_status, client['type'], idna.decode(client['url'])])

    return header, data
