"""Check the catalog and the health endpoint of a running lab container."""

import os
from pathlib import Path
import unittest

from rollback import check_site, probe

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8080"


class ContainerTests(unittest.TestCase):
    def test_static_files_match_sources(self):
        for route, path in (("/", "index.html"), ("/estilos/style.css", "estilos/style.css")):
            with self.subTest(route=route):
                status, body = probe(URL + route)
                self.assertEqual(status, 200)
                self.assertEqual(body, (ROOT / path).read_bytes())

    def test_health_contract(self):
        variant = os.environ["HEALTH"]
        if variant == "healthy":
            check_site(URL)
        else:
            self.assertEqual(variant, "unhealthy")
            self.assertEqual(probe(URL + "/health")[0], 503)
