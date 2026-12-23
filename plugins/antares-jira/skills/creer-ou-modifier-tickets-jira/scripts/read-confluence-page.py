#!/usr/bin/env python3
"""Read one configured Confluence page and save its plain-text content."""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

_HELPER_SPEC = importlib.util.spec_from_file_location(
    "jira_linux", Path(__file__).with_name("jira-linux.py")
)
jira_linux = importlib.util.module_from_spec(_HELPER_SPEC)
_HELPER_SPEC.loader.exec_module(jira_linux)


class StorageTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "br":
            self.parts.append("\n")
        elif tag.lower() == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag.lower() in {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "div", "ul", "ol", "table"}:
            self.parts.append("\n")
        elif tag.lower() in {"td", "th"}:
            self.parts.append(" | ")

    def handle_data(self, data):
        self.parts.append(data)


def page_selector(url: str, configured_host: str) -> tuple[str, str]:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != configured_host:
        raise ValueError(f"URL refusée: seules les pages https://{configured_host} sont lues.")
    query = parse_qs(parsed.query)
    page_id = (query.get("pageId") or [None])[0]
    if not page_id:
        match = re.search(r"/pages/(\d+)", parsed.path)
        page_id = match.group(1) if match else None
    if page_id:
        return f"/rest/api/content/{quote(page_id, safe='')}?expand=body.storage,version", page_id
    match = re.fullmatch(r"/display/([^/]+)/([^/]+)", parsed.path)
    if not match:
        raise ValueError("URL Confluence non reconnue: attendu pageId, /pages/<id>/... ou /display/<ESPACE>/<Titre>.")
    space_key = match.group(1)
    title = unescape(match.group(2).replace("+", " "))
    params = urlencode({
        "spaceKey": space_key,
        "title": title,
        "expand": "body.storage,version",
        "limit": "2",
    })
    return f"/rest/api/content?{params}", f"{space_key}/{title}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-path", required=True)
    args = parser.parse_args()
    try:
        config = jira_linux.load_config()
        token = jira_linux.read_secret(jira_linux.JIRA_ACCOUNT)
        base_url = config["confluenceBaseUrl"]
        host = urlsplit(base_url).hostname
        api_path, selector = page_selector(args.url, host)
        result = jira_linux.request_json(base_url, token, "GET", api_path)
        if api_path.startswith("/rest/api/content?"):
            results = result.get("results", [])
            if len(results) != 1:
                raise ValueError(f"Page introuvable ou ambiguë pour '{selector}' ({len(results)} résultat(s)).")
            page = results[0]
        else:
            page = result
        parser = StorageTextParser()
        parser.feed(str(page.get("body", {}).get("storage", {}).get("value", "")))
        text = "".join(parser.parts)
        lines = [line.strip() for line in text.splitlines()]
        text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        content = (
            f"Titre : {page.get('title', '')}\nSource : {args.url}\n"
            f"Version : {page.get('version', {}).get('number', '')}\n\n{text}"
        )
        output = Path(args.output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8")
        print(
            f"CONFLUENCE PAGE OK: {page.get('title', '')} | id={page.get('id', '')} | "
            f"version={page.get('version', {}).get('number', '')} | sortie={output} | caractères={len(content)}"
        )
    except (OSError, ValueError, RuntimeError, AttributeError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())