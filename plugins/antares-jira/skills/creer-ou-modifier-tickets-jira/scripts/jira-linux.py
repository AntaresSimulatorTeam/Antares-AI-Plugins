#!/usr/bin/env python3
"""Linux runtime helpers for the Antares Jira skills (Python standard library only)."""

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

KEYRING_SERVICE = "AntaresAI"
JIRA_ACCOUNT = "JiraDirectApi"
CONFLUENCE_ACCOUNT = "ConfluenceReviewSimu"


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def config_directory() -> Path:
    root = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(root) / "AntaresAI" / "JiraDirectApi"


def config_path() -> Path:
    return config_directory() / "config.json"


def validate_base_url(value: str, label: str) -> str:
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
        raise ValueError(
            f"{label} refusée : URL HTTPS d'un hôte rte-france.com attendue, sans chemin "
            "ni identifiants. Le PAT ne sera jamais envoyé hors de rte-france.com."
        )
    return f"https://{host}" + (f":{parsed.port}" if parsed.port else "")


def load_config() -> dict[str, str]:
    path = config_path()
    if not path.is_file():
        raise RuntimeError(
            "Configuration des URL absente. Configurer le PAT Jira avec "
            "jira-linux.py configure-jira --jira-url <URL> --confluence-url <URL>."
        )
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        return {
            "jiraBaseUrl": validate_base_url(str(config["jiraBaseUrl"]), "URL Jira de config.json"),
            "confluenceBaseUrl": validate_base_url(
                str(config["confluenceBaseUrl"]), "URL Confluence de config.json"
            ),
        }
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise RuntimeError("Configuration locale Jira invalide; la reconfigurer.") from error


def save_config(jira_url: str, confluence_url: str) -> None:
    directory = config_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    path = config_path()
    temporary = path.with_suffix(f".json.{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps({"jiraBaseUrl": jira_url, "confluenceBaseUrl": confluence_url}, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def secret_tool() -> str:
    from shutil import which

    executable = which("secret-tool")
    if not executable:
        raise RuntimeError(
            "Le stockage du PAT requiert secret-tool (libsecret-tools) et un trousseau "
            "Secret Service accessible. Aucun fichier en clair ne sera utilisé."
        )
    return executable


def read_secret(account: str, missing_ok: bool = False) -> str | None:
    result = subprocess.run(
        [secret_tool(), "lookup", "service", KEYRING_SERVICE, "account", account],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        if missing_ok and result.returncode == 1 and not result.stderr.strip():
            return None
        raise RuntimeError("PAT absent ou trousseau Secret Service inaccessible.")
    secret = result.stdout.rstrip("\r\n")
    if not secret:
        raise RuntimeError("Le trousseau Secret Service contient un PAT vide.")
    return secret


def store_secret(account: str, label: str, value: str) -> None:
    result = subprocess.run(
        [secret_tool(), "store", f"--label={label}", "service", KEYRING_SERVICE, "account", account],
        input=value + "\n",
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("Impossible de stocker le PAT dans le trousseau Secret Service.")
    if read_secret(account) != value:
        raise RuntimeError("La relecture de vérification du PAT depuis le trousseau a échoué.")


def request_json(base_url: str, token: str, method: str, path: str, body=None):
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ValueError("Le chemin API doit être relatif à l'hôte et commencer par un seul '/'.")
    if re.match(r"^/[A-Za-z][A-Za-z0-9+.-]*:", path):
        raise ValueError("Les URL absolues ne sont pas acceptées.")
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(base_url + path, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirectHandler())
    try:
        with opener.open(request, timeout=45) as response:
            payload = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"API {method} {path} : HTTP {error.code}: {detail}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"API {method} {path} : erreur réseau: {error.reason}") from None
    if not payload:
        return None
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError(f"API {method} {path} : réponse JSON invalide.") from None


def configure_jira(args) -> None:
    jira_url = validate_base_url(args.jira_url, "URL Jira")
    confluence_url = validate_base_url(args.confluence_url, "URL Confluence")
    token = getpass.getpass("Jira RTE PAT (saisie masquée; ne pas le coller dans le chat): ")
    if not token.strip():
        raise RuntimeError("Le PAT ne peut pas être vide.")
    user = request_json(jira_url, token, "GET", "/rest/api/2/myself")
    if not any(user.get(field) for field in ("name", "key", "accountId")):
        raise RuntimeError("Jira n'a pas retourné d'identifiant utilisateur.")
    store_secret(JIRA_ACCOUNT, "AntaresAI-Jira", token)
    save_config(jira_url, confluence_url)
    print(f"PAT Jira validé; URL Jira et Confluence enregistrées dans {config_path()}.")


def configure_confluence(args) -> None:
    config = load_config()
    existing = read_secret(CONFLUENCE_ACCOUNT, missing_ok=True)
    if existing and not args.expired_confirmed:
        raise RuntimeError("Un PAT Confluence existe déjà; remplacement refusé sans expiration confirmée.")
    if existing:
        if confluence_pat_is_usable(config["confluenceBaseUrl"], existing):
            raise RuntimeError("Le PAT Confluence existant fonctionne; aucun remplacement nécessaire.")
    elif args.expired_confirmed:
        raise RuntimeError("Aucun PAT Confluence existant; relancer sans --expired-confirmed.")
    token = getpass.getpass("PAT Confluence (saisie masquée; ne pas le coller dans le chat): ")
    if not token.strip():
        raise RuntimeError("Le PAT ne peut pas être vide.")
    identity = request_json(config["confluenceBaseUrl"], token, "GET", "/rest/api/user/current")
    if identity.get("type") != "known" or not (identity.get("username") or identity.get("userKey")):
        raise RuntimeError("Confluence ne reconnaît pas une identité utilisateur authentifiée.")
    store_secret(CONFLUENCE_ACCOUNT, "AntaresAI-ConfluenceReviewSimu", token)
    print("PAT Confluence authentifié et stocké dans le trousseau Secret Service.")


def confluence_pat_is_usable(base_url: str, token: str) -> bool:
    try:
        identity = request_json(base_url, token, "GET", "/rest/api/user/current")
    except RuntimeError as error:
        if "HTTP 401" in str(error):
            return False
        raise
    return bool(identity.get("type") == "known" and (identity.get("username") or identity.get("userKey")))


def api_request(args) -> None:
    config = load_config()
    if args.service == "jira":
        base_url = config["jiraBaseUrl"]
        account = JIRA_ACCOUNT
    else:
        base_url = config["confluenceBaseUrl"]
        account = CONFLUENCE_ACCOUNT
    token = read_secret(account)
    body = None
    if args.data_file:
        body = json.loads(Path(args.data_file).read_text(encoding="utf-8"))
    result = request_json(base_url, token, args.method.upper(), args.path, body)
    if result is not None:
        print(json.dumps(result, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    configure = commands.add_parser("configure-jira")
    configure.add_argument("--jira-url", required=True)
    configure.add_argument("--confluence-url", required=True)
    configure.set_defaults(run=configure_jira)
    configure_conf = commands.add_parser("configure-confluence")
    configure_conf.add_argument("--expired-confirmed", action="store_true")
    configure_conf.set_defaults(run=configure_confluence)
    request = commands.add_parser("request")
    request.add_argument("--service", choices=("jira", "confluence"), required=True)
    request.add_argument("--method", choices=("GET", "POST", "PUT"), default="GET")
    request.add_argument("--path", required=True)
    request.add_argument("--data-file")
    request.set_defaults(run=api_request)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())