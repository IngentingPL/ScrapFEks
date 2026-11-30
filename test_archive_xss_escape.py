"""Test, że złośliwe nazwy w danych archiwum nie trafiają do HTML-u surowo."""

import os
import tempfile
import unittest

# archive.py wymaga SEASON_NAME już przy imporcie (sys.exit przy braku).
os.environ.setdefault("SEASON_NAME", "test-xss")

from archive import generate_archive_html  # noqa: E402

PAYLOAD_A = '</script>"><img src=x onerror="window.__x=1">'
PAYLOAD_B = '</script><img src=x onerror=window.__x=1>'


class ArchiveXssEscapeTests(unittest.TestCase):
    def _build(self, payload: str) -> str:
        players = [
            {"player_id": 1, "name": payload, "team": "Drużyna A",
             "position": "Napastnik", "total_points": 10, "price": 5.0,
             "rounds": []},
            {"player_id": 2, "name": "O'Brien", "team": "A & B",
             "position": "Pomocnik", "total_points": 8, "price": 4.0,
             "rounds": []},
        ]
        teams = [
            {"slug": "druzyna-a", "display_name": payload,
             "players": [{"pid": "1", "name": payload, "pos": "NAP", "pts": 10}]},
            {"slug": "druzyna-b", "display_name": "A & B", "players": []},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "archive.html")
            generate_archive_html(
                season_name="2026-Wiosna",
                players=players,
                league_teams_detail=teams,
                league_history={"rounds": []},
                duets_data=[],
                timestamp="2026-11-30 00:00:00",
                filename=out,
            )
            return open(out, encoding="utf-8").read()

    def test_payload_a_nie_jest_surowy(self):
        html = self._build(PAYLOAD_A)
        self.assertNotIn("<img src=x onerror", html)
        # Tylko dwa legalne zamknięcia skryptów z szablonu.
        self.assertEqual(html.count("</script>"), 2)

    def test_payload_b_nie_jest_surowy(self):
        html = self._build(PAYLOAD_B)
        self.assertNotIn("<img src=x onerror", html)
        self.assertEqual(html.count("</script>"), 2)


if __name__ == "__main__":
    unittest.main()
