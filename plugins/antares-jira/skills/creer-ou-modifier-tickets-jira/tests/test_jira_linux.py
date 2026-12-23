import importlib.util
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).parents[1] / "scripts"


def load_script(name, module_name):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPT_DIR / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


jira_linux = load_script("jira-linux.py", "jira_linux_test")
ticket_script = load_script("create-jira-stories.py", "create_jira_stories_test")
confluence_script = load_script("read-confluence-page.py", "read_confluence_page_test")


class RedirectHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", "https://attacker.invalid/collect")
        self.end_headers()

    def log_message(self, *_args):
        pass


class JsonHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        payload = json.dumps({"ok": True}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        pass


class LinuxJiraTests(unittest.TestCase):
    def test_base_url_only_accepts_rte_https_hosts(self):
        self.assertEqual(
            jira_linux.validate_base_url("https://jira.rte-france.com/", "Jira"),
            "https://jira.rte-france.com",
        )
        for url in (
            "http://jira.rte-france.com",
            "https://rte-france.com.attacker.invalid",
            "https://user@jira.rte-france.com",
            "https://jira.rte-france.com/path",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                jira_linux.validate_base_url(url, "Jira")

    def test_api_rejects_absolute_and_protocol_relative_paths(self):
        for path in ("https://attacker.invalid/", "//attacker.invalid/", "/\\attacker.invalid"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                jira_linux.request_json("https://jira.rte-france.com", "unused", "GET", path)

    def test_api_does_not_follow_redirects(self):
        server = HTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
                jira_linux.request_json(
                    f"http://127.0.0.1:{server.server_port}", "unused", "GET", "/api"
                )
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_api_ignores_environment_proxy(self):
        server = HTTPServer(("127.0.0.1", 0), JsonHandler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        proxy_env = {
            "http_proxy": "http://127.0.0.1:1",
            "https_proxy": "http://127.0.0.1:1",
            "HTTP_PROXY": "http://127.0.0.1:1",
            "HTTPS_PROXY": "http://127.0.0.1:1",
        }
        try:
            with patch.dict(os.environ, proxy_env):
                result = jira_linux.request_json(
                    f"http://127.0.0.1:{server.server_port}", "unused", "GET", "/api"
                )
            self.assertEqual(result, {"ok": True})
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_confluence_page_selector_stays_on_configured_host(self):
        path, page_id = confluence_script.page_selector(
            "https://conf.rte-france.com/pages/42/title", "conf.rte-france.com"
        )
        self.assertEqual(path, "/rest/api/content/42?expand=body.storage,version")
        self.assertEqual(page_id, "42")
        with self.assertRaises(ValueError):
            confluence_script.page_selector(
                "https://attacker.invalid/pages/42/title", "conf.rte-france.com"
            )

    def test_ticket_description_keeps_objective_and_criteria(self):
        def api(_method, path, _body=None):
            if path == "/rest/api/2/project/ANT/components":
                return [{"id": "100", "name": "Simulateur"}]
            if path.startswith("/rest/api/2/issue/ANT-10?"):
                return {"fields": {"project": {"key": "ANT"}, "issuetype": {"name": "Epic"}}}
            raise AssertionError(f"Unexpected API path: {path}")

        plans = ticket_script.prepare_plans(
            api,
            {
                "epicKey": "ANT-10",
                "stories": [{
                    "issueType": "User Story",
                    "summary": "Afficher l'état",
                    "component": "Simulateur",
                    "objective": "Présenter l'état à l'utilisateur.",
                    "acceptanceCriteria": ["L'état est visible."],
                    "labels": [],
                }],
            },
            {"User Story": {"id": "3", "epic_field_id": "customfield_10001"}},
            False,
        )
        self.assertIn("Présenter l'état à l'utilisateur.", plans[0]["description"])
        self.assertIn("- L'état est visible.", plans[0]["description"])


if __name__ == "__main__":
    unittest.main()