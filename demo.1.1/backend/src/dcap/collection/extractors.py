from __future__ import annotations

from typing import Any

from dcap.collection.models import ExtractConfig, ExtractMode, ParseMethod


def extract_records(extract: ExtractConfig, payload: Any) -> list[dict[str, Any]]:
    if extract.mode == ExtractMode.API:
        return _extract_api_records(payload, extract)

    text = payload if isinstance(payload, str) else str(payload)
    return _extract_html_records(text, extract)


def _extract_api_records(payload: Any, extract: ExtractConfig) -> list[dict[str, Any]]:
    if not extract.rules:
        if isinstance(payload, list):
            return [item if isinstance(item, dict) else {"value": item} for item in payload]
        if isinstance(payload, dict):
            return [payload]
        return [{"value": payload}]

    fields: dict[str, list[Any]] = {}
    max_rows = 1

    for rule in extract.rules:
        path = rule.json_path or rule.selector or ""
        value = _read_json_path(payload, path)
        values = _to_list(value)
        fields[rule.field] = values
        max_rows = max(max_rows, len(values))

    rows: list[dict[str, Any]] = []
    for idx in range(max_rows):
        row: dict[str, Any] = {}
        for field_name, values in fields.items():
            if not values:
                row[field_name] = None
            elif idx < len(values):
                row[field_name] = values[idx]
            elif len(values) == 1:
                row[field_name] = values[0]
            else:
                row[field_name] = None
        rows.append(row)
    return rows


def _extract_html_records(content: str, extract: ExtractConfig) -> list[dict[str, Any]]:
    try:
        from parsel import Selector
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("static/dynamic html extraction requires parsel package") from exc

    if not extract.rules:
        return [{"content": content}]

    root = Selector(text=content)
    contexts = _select_contexts(root, extract)
    rows: list[dict[str, Any]] = []

    for context in contexts:
        row: dict[str, Any] = {}
        for rule in extract.rules:
            selector = rule.selector or ""
            if extract.parser == ParseMethod.XPATH:
                if rule.attr:
                    value = context.xpath(f"{selector}/@{rule.attr}").get()
                else:
                    value = context.xpath(selector).get()
            elif extract.parser == ParseMethod.CSS:
                if rule.attr:
                    value = context.css(f"{selector}::attr({rule.attr})").get()
                else:
                    value = context.css(selector).get()
            else:
                value = None

            row[rule.field] = _normalize_text(value)
        rows.append(row)

    return rows


def _select_contexts(root: Any, extract: ExtractConfig) -> list[Any]:
    if not extract.item_selector:
        return [root]

    if extract.parser == ParseMethod.XPATH:
        contexts = root.xpath(extract.item_selector)
    elif extract.parser == ParseMethod.CSS:
        contexts = root.css(extract.item_selector)
    else:
        contexts = [root]

    return list(contexts) if contexts else [root]


def _read_json_path(data: Any, path: str) -> Any:
    if not path or path in ("$", "@"):
        return data

    expr = path.strip()
    if expr.startswith("$."):
        expr = expr[2:]
    elif expr.startswith("$"):
        expr = expr[1:]

    if not expr:
        return data

    current = data
    for part in expr.split("."):
        current = _read_part(current, part)
        if current is None:
            return None
    return current


def _read_part(current: Any, part: str) -> Any:
    if "[" not in part:
        if isinstance(current, dict):
            return current.get(part)
        return None

    key, indexes = _split_indexes(part)
    if key:
        if not isinstance(current, dict):
            return None
        current = current.get(key)

    for idx in indexes:
        if not isinstance(current, list):
            return None
        if idx < 0 or idx >= len(current):
            return None
        current = current[idx]
    return current


def _split_indexes(part: str) -> tuple[str, list[int]]:
    key = part.split("[", 1)[0]
    rest = part[len(key) :]
    indexes: list[int] = []
    while rest.startswith("[") and "]" in rest:
        raw_idx = rest[1 : rest.index("]")]
        indexes.append(int(raw_idx))
        rest = rest[rest.index("]") + 1 :]
    return key, indexes


def _normalize_text(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    return value


def _to_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]
