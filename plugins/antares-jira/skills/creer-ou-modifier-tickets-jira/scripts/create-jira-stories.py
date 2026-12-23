#!/usr/bin/env python3
"""Create, validate, repair, or update Jira stories on Linux."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

_HELPER_SPEC = importlib.util.spec_from_file_location(
    "jira_linux", Path(__file__).with_name("jira-linux.py")
)
jira_linux = importlib.util.module_from_spec(_HELPER_SPEC)
_HELPER_SPEC.loader.exec_module(jira_linux)

PROJECT_KEY = "ANT"
ISSUE_TYPES = ("Anomalie", "User Story", "Technical Stories")
USER_STORY = "User Story"
EPIC_LINK_SCHEMA = "com.pyxis.greenhopper.jira:gh-epic-link"
ISSUE_KEY_PATTERN = r"[A-Z][A-Z0-9_]*-\d+"


def jira_request(base_url, token, method, path, body=None):
    return jira_linux.request_json(base_url, token, method, path, body)


def text_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def get_baseline(issue: dict) -> dict[str, str]:
    fields = issue["fields"]
    labels = sorted(str(label) for label in (fields.get("labels") or []))
    updated = str(fields["updated"])
    return {
        "IssueKey": str(issue["key"]),
        "UpdatedSha256": text_hash(updated),
        "SummarySha256": text_hash(str(fields.get("summary") or "")),
        "DescriptionSha256": text_hash(str(fields.get("description") or "")),
        "LabelsSha256": text_hash(json.dumps(labels, ensure_ascii=False, separators=(",", ":"))),
    }


def matches_baseline(issue: dict, baseline: dict) -> bool:
    return get_baseline(issue) == {key: str(value) for key, value in baseline.items()}


def get_issue(api, key: str, fields: list[str]) -> dict:
    query = quote(",".join(fields), safe=",")
    return api("GET", f"/rest/api/2/issue/{quote(key, safe='')}?fields={query}")


def verify_existing(api, plan: dict, current_user_ids: set[str], require_own_reporter=True) -> dict:
    field_names = ["project", "issuetype", "summary", "description", "components", "labels", "reporter", "updated"]
    field_names.append(plan["epic_field_id"])
    issue = get_issue(api, plan["issue_key"], field_names)
    fields = issue.get("fields", {})
    epic_mismatch = plan["epic_key"] and str(fields.get(plan["epic_field_id"]) or "") != plan["epic_key"]
    type_mismatch = plan["issue_type"] and fields.get("issuetype", {}).get("name") != plan["issue_type"]
    if (
        issue.get("key") != plan["issue_key"]
        or fields.get("project", {}).get("key") != PROJECT_KEY
        or epic_mismatch
        or type_mismatch
    ):
        raise ValueError(f"Le ticket {plan['issue_key']} ne correspond pas au projet, type ou Epic attendu.")
    components = [component.get("name") for component in fields.get("components", [])]
    if components != [plan["component"]]:
        raise ValueError(f"Le ticket {plan['issue_key']} ne correspond pas au composant attendu.")
    reporter = fields.get("reporter") or {}
    reporter_ids = {str(reporter[field]) for field in ("name", "key", "accountId") if reporter.get(field)}
    if require_own_reporter and not (current_user_ids & reporter_ids):
        raise ValueError(f"Le ticket {plan['issue_key']} n'a pas le reporter associé au PAT.")
    return issue


def resolve_create_metadata(api, issue_type_names: set[str]) -> dict:
    available = api(
        "GET", f"/rest/api/2/issue/createmeta/{PROJECT_KEY}/issuetypes?startAt=0&maxResults=100"
    )
    result = {}
    all_fields = None
    for name in sorted(issue_type_names):
        matches = [item for item in available.get("values", []) if item.get("name") == name]
        if len(matches) != 1:
            raise ValueError(f"Le type '{name}' n'est pas disponible sans ambiguïté dans {PROJECT_KEY}.")
        type_id = str(matches[0]["id"])
        metadata = api(
            "GET",
            f"/rest/api/2/issue/createmeta/{PROJECT_KEY}/issuetypes/{quote(type_id, safe='')}?startAt=0&maxResults=100",
        )
        fields = {}
        for field in metadata.get("values", []):
            field_id = field.get("fieldId")
            if not field_id:
                raise ValueError(f"Métadonnée de champ Jira sans identifiant pour '{name}'.")
            fields[field_id] = field
        expected = ("project", "issuetype", "summary", "description", "components", "labels", "reporter")
        for field in expected:
            if field not in fields:
                raise ValueError(f"Le champ Jira attendu '{field}' n'est pas exposé pour '{name}'.")
        candidates = [
            field for field in metadata.get("values", [])
            if (field.get("schema") or {}).get("custom") == "com.pyxis.greenhopper.jira:gh-epic-link"
        ]
        if not candidates:
            candidates = [field for field in metadata.get("values", []) if field.get("name") == "Epic Link"]
        epic_field_id = candidates[0].get("fieldId") if len(candidates) == 1 else None
        if not epic_field_id:
            if all_fields is None:
                all_fields = api("GET", "/rest/api/2/field")
            candidates = [
                field for field in all_fields
                if (field.get("schema") or {}).get("custom") == "com.pyxis.greenhopper.jira:gh-epic-link"
            ]
            if not candidates:
                candidates = [field for field in all_fields if field.get("name") == "Epic Link"]
            epic_field_id = candidates[0].get("id") if len(candidates) == 1 else None
        if not epic_field_id:
            raise ValueError(f"Impossible d'identifier un champ Epic Link Jira unique pour '{name}'.")
        if epic_field_id not in fields:
            raise ValueError(f"Le champ Epic Link ({epic_field_id}) n'est pas disponible pour '{name}'.")
        known_fields = set(expected) | {epic_field_id}
        unsupported = [key for key, field in fields.items() if key not in known_fields and field.get("required")]
        if unsupported:
            raise ValueError(f"Champs requis non pris en charge pour '{name}': {', '.join(unsupported)}.")
        result[name] = {"id": type_id, "fields": fields, "epic_field_id": str(epic_field_id)}
    return result


def resolve_epic_field(api) -> str:
    candidates = [
        field for field in api("GET", "/rest/api/2/field")
        if (field.get("schema") or {}).get("custom") == "com.pyxis.greenhopper.jira:gh-epic-link"
    ]
    if len(candidates) != 1:
        raise ValueError("Impossible d'identifier un champ Epic Link Jira unique.")
    return str(candidates[0]["id"])


def prepare_plans(api, data: dict, metadata: dict, update_existing: bool) -> list[dict]:
    components = api("GET", f"/rest/api/2/project/{PROJECT_KEY}/components")
    epic_default = str(data.get("epicKey") or "")
    plans = []
    for story in data["stories"]:
        issue_type = str(story.get("issueType") or "")
        if not issue_type and not update_existing and story.get("issueKey"):
            issue_type = "User Story"
        if not update_existing and issue_type not in ISSUE_TYPES:
            raise ValueError(f"Type Jira non pris en charge '{issue_type}'. Valeurs acceptées: {', '.join(ISSUE_TYPES)}.")
        for prop in (("component", "objective") if update_existing else ("summary", "component", "objective")):
            if not str(story.get(prop) or "").strip():
                raise ValueError(f"Chaque story doit avoir une valeur non vide pour '{prop}'.")
        criteria = [str(item).strip() for item in (story.get("acceptanceCriteria") or []) if str(item).strip()]
        if not criteria:
            raise ValueError(f"La story '{story.get('summary', '')}' doit avoir au moins un critère d'acceptation.")
        epic_key = str(story.get("epicKey") or epic_default)
        if not epic_key and not update_existing:
            raise ValueError(f"Epic obligatoire manquante pour '{story.get('summary', '')}'.")
        if epic_key and not __import__("re").fullmatch(r"[A-Z][A-Z0-9_]*-\d+", epic_key):
            raise ValueError(f"Clé Epic invalide: '{epic_key}'.")
        component_matches = [item for item in components if item.get("name") == story["component"]]
        if len(component_matches) != 1:
            raise ValueError(f"Composant '{story['component']}' introuvable ou ambigu dans {PROJECT_KEY}.")
        if epic_key:
            epic = api("GET", f"/rest/api/2/issue/{quote(epic_key, safe='')}?fields=project,issuetype,summary")
            if epic.get("fields", {}).get("project", {}).get("key") != PROJECT_KEY or epic.get("fields", {}).get("issuetype", {}).get("name") != "Epic":
                raise ValueError(f"'{epic_key}' n'est pas une Epic du projet {PROJECT_KEY}.")
        labels_provided = "labels" in story
        labels = list(dict.fromkeys(str(label) for label in (story.get("labels") or []) if str(label).strip()))
        type_metadata = metadata.get(issue_type, {})
        description = (
            f"**Objectif / pourquoi**\n{str(story['objective']).strip()}\n\n"
            f"**Critères d'acceptation**\n" + "\n".join(f"- {criterion}" for criterion in criteria)
        )
        plans.append({
            "issue_key": str(story.get("issueKey") or ""),
            "issue_type": issue_type,
            "issue_type_id": type_metadata.get("id"),
            "epic_field_id": type_metadata.get("epic_field_id") or metadata.get("epic_field_id"),
            "summary": str(story.get("summary") or "").strip() or None,
            "component": str(component_matches[0]["name"]),
            "component_id": str(component_matches[0]["id"]),
            "epic_key": epic_key,
            "labels_provided": labels_provided,
            "labels": labels,
            "objective": str(story["objective"]).strip(),
            "description": description,
            "criteria": criteria,
        })
    if not update_existing:
        summaries = [plan["summary"] for plan in plans]
        if len(set(summaries)) != len(summaries):
            raise ValueError("Le lot contient des résumés en doublon.")
    return plans


def write_approved_preview(path: Path, input_hash: str, issues: list[dict]) -> None:
    target = Path(str(path.resolve()) + ".approved-preview.json")
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps({"InputSha256": input_hash, "Issues": issues}, indent=2), encoding="utf-8")
    temporary.replace(target)


def run(args) -> None:
    config = jira_linux.load_config()
    token = jira_linux.read_secret(jira_linux.JIRA_ACCOUNT)
    base_url = config["jiraBaseUrl"]
    api = lambda method, path, body=None: jira_request(base_url, token, method, path, body)
    current_user = api("GET", "/rest/api/2/myself")
    current_user_ids = {str(current_user[key]) for key in ("name", "key", "accountId") if current_user.get(key)}
    if not current_user_ids:
        raise ValueError("Jira n'a pas retourné d'identifiant pour l'utilisateur du PAT.")
    reporter_field = "name" if current_user.get("name") else "key" if current_user.get("key") else None
    if args.test_connection:
        print("JIRA CONNECTION OK: PAT accepté par Jira; aucun ticket créé.")
        return
    if not reporter_field:
        raise ValueError("Jira ne retourne pas de name/key utilisable pour définir le reporter avec son API v2.")

    input_path = Path(args.input_path)
    raw = input_path.read_bytes()
    input_hash = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw.decode("utf-8"))
    stories = data.get("stories")
    if not isinstance(stories, list) or not stories:
        raise ValueError("Le JSON doit contenir au moins une story dans la propriété stories.")
    update = args.update_existing
    requested_types = set()
    if not update:
        for story in stories:
            issue_type = str(story.get("issueType") or ("User Story" if args.repair_existing else ""))
            if issue_type not in ISSUE_TYPES:
                raise ValueError("Chaque ticket doit préciser issueType: Anomalie, User Story ou Technical Stories.")
            requested_types.add(issue_type)
    metadata = resolve_create_metadata(api, requested_types) if requested_types else {}
    if update:
        metadata["epic_field_id"] = resolve_epic_field(api)
    plans = prepare_plans(api, data, metadata, update)

    approved_path = Path(str(input_path.resolve()) + ".approved-preview.json")
    approved = None
    if update and not args.validate_only:
        if not approved_path.is_file():
            raise ValueError("Aucun aperçu approuvé. Relancer --update-existing --validate-only, présenter l'aperçu et demander confirmation.")
        approved = json.loads(approved_path.read_text(encoding="utf-8"))
        if approved.get("InputSha256") != input_hash:
            raise ValueError("La proposition a changé depuis l'aperçu approuvé; relancer le précheck et demander confirmation.")

    updates = []
    if update:
        issue_keys = [plan["issue_key"] for plan in plans]
        if any(not __import__("re").fullmatch(r"[A-Z][A-Z0-9_]*-\d+", key) for key in issue_keys):
            raise ValueError("En mode --update-existing, chaque story doit contenir une issueKey Jira valide.")
        if len(set(issue_keys)) != len(issue_keys):
            raise ValueError("Le lot contient des issueKey en doublon.")
        for plan in plans:
            issue = verify_existing(api, plan, current_user_ids, require_own_reporter=False)
            plan["issue_type"] = issue["fields"]["issuetype"]["name"]
            fields = issue["fields"]
            current_labels = sorted(str(value) for value in (fields.get("labels") or []))
            new_labels = sorted(plan["labels"] if plan["labels_provided"] else current_labels)
            updates.append({
                "plan": plan,
                "issue": issue,
                "baseline": get_baseline(issue),
                "summary": str(fields.get("summary") or ""),
                "new_summary": plan["summary"] or str(fields.get("summary") or ""),
                "description": str(fields.get("description") or ""),
                "labels": current_labels,
                "new_labels": new_labels,
            })
        if approved is not None:
            approved_issues = {item["IssueKey"]: item for item in approved.get("Issues", [])}
            if len(approved_issues) != len(updates) or any(
                not matches_baseline(item["issue"], approved_issues.get(item["plan"]["issue_key"], {}))
                for item in updates
            ):
                raise ValueError("Un ticket a changé depuis l'aperçu approuvé; relancer le précheck et demander une nouvelle confirmation.")

    if args.validate_only:
        if update:
            changed = 0
            for item in updates:
                plan = item["plan"]
                changes = []
                if item["new_summary"] != item["summary"]:
                    changes.append("résumé")
                if plan["description"] != item["description"]:
                    changes.append("description")
                if item["new_labels"] != item["labels"]:
                    changes.append("labels")
                changed += bool(changes)
                print(f"=== {plan['issue_key']} | {plan['issue_type']} | composant {plan['component']} | epic {plan['epic_key']} | modifications: {', '.join(changes) or 'aucun changement'}")
                print(f"Résumé actuel : {item['summary']}\nRésumé proposé : {item['new_summary']}")
                print("--- Description actuelle ---\n" + item["description"])
                print("--- Description proposée ---\n" + plan["description"])
            write_approved_preview(input_path, input_hash, [item["baseline"] for item in updates])
            print(f"PRECHECK OK (mise à jour): {len(updates)} ticket(s) contrôlés, {changed} à modifier; projet {PROJECT_KEY}; compte PAT valide. Aucune écriture effectuée.")
            print(f"Aperçu approuvé enregistré : {approved_path}")
        else:
            type_summary = ", ".join(f"{name} ({sum(plan['issue_type'] == name for plan in plans)})" for name in sorted(requested_types))
            epic_fields = ", ".join(sorted({plan["epic_field_id"] for plan in plans}))
            print(f"PRECHECK OK: {len(plans)} tickets; projet {PROJECT_KEY}; types {type_summary}; champ(s) Epic Link {epic_fields}; compte PAT valide.")
        return

    if args.update_existing:
        for item in updates:
            plan = item["plan"]
            changes = {}
            if item["new_summary"] != item["summary"]:
                changes["summary"] = item["new_summary"]
            if plan["description"] != item["description"]:
                changes["description"] = plan["description"]
            if item["new_labels"] != item["labels"]:
                changes["labels"] = item["new_labels"]
            if not changes:
                print(f"UNCHANGED: {plan['issue_key']} | aucun champ à modifier")
                continue
            path = f"/rest/api/2/issue/{quote(plan['issue_key'], safe='')}"
            fresh = get_issue(api, plan["issue_key"], ["summary", "description", "labels", "updated"])
            if not matches_baseline(fresh, item["baseline"]):
                raise ValueError(f"Conflit Jira pour {plan['issue_key']} depuis l'aperçu; aucune mise à jour effectuée.")
            api("PUT", path, {"fields": changes})
            verified = get_issue(api, plan["issue_key"], ["summary", "description", "labels", "issuetype"])
            fields = verified["fields"]
            if fields.get("summary") != item["new_summary"] or fields.get("description") != plan["description"] or sorted(fields.get("labels") or []) != item["new_labels"]:
                raise ValueError(f"Vérification en échec pour {plan['issue_key']}; ne pas relancer sans vérification.")
            print(f"UPDATED AND VERIFIED: {plan['issue_key']} | {plan['issue_type']} | modifié(s): {', '.join(changes)}")
        return

    if args.repair_existing:
        issue_keys = [plan["issue_key"] for plan in plans]
        if any(not __import__("re").fullmatch(r"[A-Z][A-Z0-9_]*-\d+", key) for key in issue_keys) or len(set(issue_keys)) != len(issue_keys):
            raise ValueError("Chaque correction doit contenir une issueKey Jira valide et unique.")
        markers = ("Ã", "Â", "�")
        repairs = []
        for plan in plans:
            issue = verify_existing(api, plan, current_user_ids)
            fields = issue["fields"]
            old_summary = str(fields.get("summary") or "")
            old_description = str(fields.get("description") or "")
            bad_summary = any(marker in old_summary for marker in markers)
            bad_description = any(marker in old_description for marker in markers)
            if not bad_summary and not bad_description and (old_summary != plan["summary"] or old_description != plan["description"]):
                raise ValueError(f"Le texte du ticket {plan['issue_key']} ne contient pas de mojibake détecté.")
            repairs.append((plan, bad_summary and old_summary != plan["summary"], bad_description and old_description != plan["description"]))
        for plan, fix_summary, fix_description in repairs:
            changes = {}
            if fix_summary:
                changes["summary"] = plan["summary"]
            if fix_description:
                changes["description"] = plan["description"]
            if changes:
                path = f"/rest/api/2/issue/{quote(plan['issue_key'], safe='')}"
                api("PUT", path, {"fields": changes})
                verified = get_issue(api, plan["issue_key"], ["issuetype", "summary", "description"])
                fields = verified["fields"]
                if fields["issuetype"]["name"] != plan["issue_type"] or (fix_summary and fields["summary"] != plan["summary"]) or (fix_description and fields["description"] != plan["description"]):
                    raise ValueError(f"Le texte du ticket {plan['issue_key']} a été mis à jour mais la vérification a échoué.")
            print(f"UPDATED AND VERIFIED: {plan['issue_key']} | {plan['issue_type']} | {plan['summary']}")
        return

    created = []
    for plan in plans:
        fields = {
            "project": {"key": PROJECT_KEY},
            "issuetype": {"id": plan["issue_type_id"]},
            "summary": plan["summary"],
            "description": plan["description"],
            "components": [{"id": plan["component_id"]}],
            "labels": plan["labels"],
            "reporter": {reporter_field: current_user[reporter_field]},
            plan["epic_field_id"]: plan["epic_key"],
        }
        try:
            response = api("POST", "/rest/api/2/issue", {"fields": fields})
        except Exception as error:
            raise RuntimeError(f"Échec ou résultat incertain pour '{plan['summary']}': {error}. Ne pas relancer avant réconciliation. Tickets déjà confirmés: {', '.join(created) or 'aucun'}.") from error
        key = str((response or {}).get("key") or "")
        if not key:
            raise RuntimeError(f"Jira n'a pas retourné de clé pour '{plan['summary']}'; vérifier le résultat avant toute nouvelle tentative.")
        created.append(key)
        fields_to_check = ["project", "issuetype", "summary", "description", "components", "labels", "reporter", plan["epic_field_id"]]
        issue = get_issue(api, key, fields_to_check)
        actual = issue["fields"]
        if issue.get("key") != key or actual["project"]["key"] != PROJECT_KEY or actual["issuetype"]["name"] != plan["issue_type"] or actual["summary"] != plan["summary"]:
            raise RuntimeError(f"Ticket {key} créé mais vérification projet/type/résumé en échec. Ne pas relancer.")
        if [component["name"] for component in actual.get("components", [])] != [plan["component"]]:
            raise RuntimeError(f"Ticket {key} créé mais vérification du composant en échec. Ne pas relancer.")
        if sorted(actual.get("labels") or []) != sorted(plan["labels"]):
            raise RuntimeError(f"Ticket {key} créé mais vérification des labels en échec. Ne pas relancer.")
        if str(actual.get(plan["epic_field_id"]) or "") != plan["epic_key"]:
            raise RuntimeError(f"Ticket {key} créé mais vérification de l'Epic en échec. Ne pas relancer.")
        description = str(actual.get("description") or "")
        if plan["objective"] not in description or any(item not in description for item in plan["criteria"]):
            raise RuntimeError(f"Ticket {key} créé mais vérification de la description en échec. Ne pas relancer.")
        reporter = actual.get("reporter") or {}
        if reporter.get(reporter_field) != current_user.get(reporter_field):
            raise RuntimeError(f"Ticket {key} créé mais vérification du reporter en échec. Ne pas relancer.")
        reporter_ids = {str(reporter[field]) for field in ("name", "key", "accountId") if reporter.get(field)}
        if not (current_user_ids & reporter_ids):
            raise RuntimeError(f"Ticket {key} créé mais le reporter ne correspond pas au compte du PAT. Ne pas relancer.")
        print(f"CREATED AND VERIFIED: {key} | {plan['issue_type']} | {plan['summary']} | component={plan['component']} | epic={plan['epic_key']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-path")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--test-connection", action="store_true")
    parser.add_argument("--repair-existing", action="store_true")
    parser.add_argument("--update-existing", action="store_true")
    args = parser.parse_args()
    try:
        if args.test_connection:
            if args.input_path or args.validate_only or args.repair_existing or args.update_existing:
                raise ValueError("--test-connection ne se combine pas aux autres options.")
        elif not args.input_path:
            raise ValueError("--input-path est requis sauf avec --test-connection.")
        if args.repair_existing and args.update_existing:
            raise ValueError("--repair-existing et --update-existing ne peuvent pas être combinés.")
        if args.validate_only and args.repair_existing:
            raise ValueError("--validate-only et --repair-existing ne peuvent pas être combinés.")
        run(args)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())