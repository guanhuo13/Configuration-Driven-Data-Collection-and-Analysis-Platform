import json
import shlex
from urllib.parse import parse_qsl, urlparse

from dcap.collection.models import CallConfig, CallInputMode


def parse_curl_command(command: str) -> CallConfig:
    tokens = shlex.split(command)
    if not tokens or tokens[0].lower() != "curl":
        raise ValueError("curl command must start with curl")

    method = "GET"
    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    body = None
    cookies: dict[str, str] = {}
    url: str | None = None

    idx = 1
    while idx < len(tokens):
        token = tokens[idx]
        if token in ("-X", "--request") and idx + 1 < len(tokens):
            method = tokens[idx + 1].upper()
            idx += 2
            continue
        if token in ("-H", "--header") and idx + 1 < len(tokens):
            header_line = tokens[idx + 1]
            if ":" in header_line:
                k, v = header_line.split(":", 1)
                headers[k.strip()] = v.strip()
            idx += 2
            continue
        if token in ("--data", "--data-raw", "--data-binary", "-d") and idx + 1 < len(tokens):
            raw = tokens[idx + 1]
            body = _try_parse_json(raw)
            if method == "GET":
                method = "POST"
            idx += 2
            continue
        if token in ("--cookie", "-b") and idx + 1 < len(tokens):
            cookie_line = tokens[idx + 1]
            for segment in cookie_line.split(";"):
                segment = segment.strip()
                if "=" in segment:
                    ck, cv = segment.split("=", 1)
                    cookies[ck.strip()] = cv.strip()
            idx += 2
            continue
        if token.startswith("http://") or token.startswith("https://"):
            url = token
            idx += 1
            continue
        idx += 1

    if not url:
        raise ValueError("curl command missing request url")

    parsed = urlparse(url)
    if parsed.query:
        params.update(dict(parse_qsl(parsed.query, keep_blank_values=True)))
        url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

    return CallConfig(
        input_mode=CallInputMode.CURL,
        url=url,
        method=method,
        headers=headers,
        params=params,
        body=body,
        cookies=cookies,
    )


def _try_parse_json(raw: str):
    raw = raw.strip()
    if not raw:
        return None
    if raw[0] in "[{":
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw
    return raw
