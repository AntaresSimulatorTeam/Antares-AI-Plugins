#!/usr/bin/env python3
"""Linux authentication and REST helpers for the Simu sprint-review skill."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

SERVICE = "AntaresAI"
JIRA_ACCOUNT = "JiraDirectApi"
CONFLUENCE_ACCOUNT = "ConfluenceReviewSimu"


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def config_root() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "AntaresAI"


def jira_config_path() -> Path:
    return config_root() / "JiraDirectApi" / "config.json"


def review_config_path() -> Path:
    return config_root() / "ConfluenceReviewSimu" / "scope.json"


def base_url(value: str, label: str) -> str:
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    if (
        parsed.scheme != "https"
        or not (host == "rte-france.com" or host.endswith(".rte-france.com"))
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"{label} refusée; un hôte HTTPS rte-france.com sans chemin est requis.")
    return f"https://{host}" + (f":{parsed.port}" if parsed.port else "")


def load_jira_config() -> dict[str, str]:
    path = jira_config_path()
    if not path.is_file():
        raise RuntimeError("Configuration Jira absente; lancer jira-linux.py configure-jira.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            "jiraBaseUrl": base_url(str(data["jiraBaseUrl"]), "URL Jira configurée"),
            "confluenceBaseUrl": base_url(str(data["confluenceBaseUrl"]), "URL Confluence configurée"),
        }
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise RuntimeError("Configuration Jira invalide; la reconfigurer.") from error


def get_secret_tool() -> str:
    from shutil import which

    tool = which("secret-tool")
    if not tool:
        raise RuntimeError(
            "secret-tool (libsecret-tools) et un trousseau Secret Service accessible sont requis; "
            "aucun PAT ne sera écrit dans un fichier."
        )
    return tool


def get_secret(account: str, missing_ok: bool = False) -> str | None:
    result = subprocess.run(
        [get_secret_tool(), "lookup", "service", SERVICE, "account", account],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        if missing_ok and result.returncode == 1 and not result.stderr.strip():
            return None
        raise RuntimeError("PAT absent ou trousseau Secret Service inaccessible.")
    token = result.stdout.rstrip("\r\n")
    if not token:
        raise RuntimeError("Le PAT du trousseau est vide.")
    return token


def store_secret(account: str, label: str, token: str) -> None:
    result = subprocess.run(
        [get_secret_tool(), "store", f"--label={label}", "service", SERVICE, "account", account],
        input=token + "\n",
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or get_secret(account) != token:
        raise RuntimeError("Le stockage du PAT dans Secret Service ou sa vérification a échoué.")


def request_json(base: str, token: str, method: str, path: str, body=None):
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ValueError("Le chemin API doit être relatif et commencer par un unique '/'.")
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirectHandler())
        with opener.open(request, timeout=45) as response:
            payload = response.read()
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"API {method} {path} (HTTP {error.code}): {details}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"API {method} {path} (erreur réseau): {error.reason}") from None
    if not payload:
        return None
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError(f"API {method} {path}: réponse JSON invalide.") from None


def configure_jira(args) -> None:
    jira = base_url(args.jira_url, "URL Jira")
    confluence = base_url(args.confluence_url, "URL Confluence")
    token = getpass.getpass("Jira RTE PAT (saisie masquée; ne pas le coller dans le chat): ")
    if not token.strip():
        raise RuntimeError("Le PAT Jira ne peut pas être vide.")
    user = request_json(jira, token, "GET", "/rest/api/2/myself")
    if not isinstance(user, dict) or not any(user.get(key) for key in ("name", "key", "accountId")):
        raise RuntimeError("Jira n'a pas retourné d'identité authentifiée.")
    store_secret(JIRA_ACCOUNT, "AntaresAI-Jira", token)
    directory = jira_config_path().parent
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    path = jira_config_path()
    temporary = path.with_suffix(f".json.{os.getpid()}.tmp")
    temporary.write_text(json.dumps({"jiraBaseUrl": jira, "confluenceBaseUrl": confluence}, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    print(f"PAT validé; configuration enregistrée dans {path}.")


def configure_confluence(args) -> None:
    config = load_jira_config()
    existing = get_secret(CONFLUENCE_ACCOUNT, missing_ok=True)
    if existing and not args.expired_confirmed:
        raise RuntimeError("Un PAT Confluence existe déjà; remplacement refusé sans expiration confirmée.")
    if existing:
        if confluence_pat_is_usable(config["confluenceBaseUrl"], existing):
            raise RuntimeError("Le PAT existant fonctionne; aucun remplacement nécessaire.")
    elif args.expired_confirmed:
        raise RuntimeError("Aucun PAT Confluence existant; relancer sans --expired-confirmed.")
    token = getpass.getpass("PAT Confluence (saisie masquée; ne pas le coller dans le chat): ")
    if not token.strip():
        raise RuntimeError("Le PAT Confluence ne peut pas être vide.")
    identity = request_json(config["confluenceBaseUrl"], token, "GET", "/rest/api/user/current")
    if identity.get("type") != "known" or not (identity.get("username") or identity.get("userKey")):
        raise RuntimeError("Confluence ne reconnaît pas une identité utilisateur authentifiée.")
    store_secret(CONFLUENCE_ACCOUNT, "AntaresAI-ConfluenceReviewSimu", token)
    print("PAT Confluence authentifié et stocké dans Secret Service.")


def confluence_pat_is_usable(base: str, token: str) -> bool:
    try:
        identity = request_json(base, token, "GET", "/rest/api/user/current")
    except RuntimeError as error:
        if "HTTP 401" in str(error):
            return False
        raise
    return bool(identity.get("type") == "known" and (identity.get("username") or identity.get("userKey")))


def review_config(args) -> None:
    path = review_config_path()
    if args.action == "get":
        if not path.is_file():
            raise RuntimeError("Configuration de la revue absente : demander le board Simu et la page parente.")
        data = json.loads(path.read_text(encoding="utf-8"))
        validate_scope(data.get("boardId"), data.get("parentPageId"), data.get("spaceKey"))
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    data = {"boardId": args.board_id, "parentPageId": args.parent_page_id, "spaceKey": args.space_key}
    validate_scope(data["boardId"], data["parentPageId"], data["spaceKey"])
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temporary = path.with_suffix(f".json.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    print(f"Configuration de revue enregistrée dans {path}.")


def validate_scope(board_id, parent_page_id, space_key) -> None:
    if (
        not re.fullmatch(r"[1-9]\d*", str(board_id or ""))
        or not re.fullmatch(r"[1-9]\d*", str(parent_page_id or ""))
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", str(space_key or ""))
    ):
        raise ValueError("Board, page parente ou espace invalide.")


def api_command(args) -> None:
    config = load_jira_config()
    base, account = (
        (config["jiraBaseUrl"], JIRA_ACCOUNT)
        if args.service == "jira"
        else (config["confluenceBaseUrl"], CONFLUENCE_ACCOUNT)
    )
    token = get_secret(account)
    body = json.loads(Path(args.data_file).read_text(encoding="utf-8")) if args.data_file else None
    result = request_json(base, token, args.method, args.path, body)
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    jira = commands.add_parser("configure-jira")
    jira.add_argument("--jira-url", required=True)
    jira.add_argument("--confluence-url", required=True)
    jira.set_defaults(run=configure_jira)
    confluence = commands.add_parser("configure-confluence")
    confluence.add_argument("--expired-confirmed", action="store_true")
    confluence.set_defaults(run=configure_confluence)
    scope = commands.add_parser("review-config")
    scope.add_argument("action", choices=("get", "save"))
    scope.add_argument("--board-id")
    scope.add_argument("--parent-page-id")
    scope.add_argument("--space-key")
    scope.set_defaults(run=review_config)
    request = commands.add_parser("request")
    request.add_argument("--service", choices=("jira", "confluence"), required=True)
    request.add_argument("--method", choices=("GET", "POST", "PUT"), default="GET")
    request.add_argument("--path", required=True)
    request.add_argument("--data-file")
    request.set_defaults(run=api_command)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())