from datetime import date, datetime, time, timezone
import unittest
from unittest.mock import patch

import generate_calendar as g


def block(heading, home, away, stamp, place, featured=False):
    row = f'''<table class="fss-comp-fixtures"><tbody><tr class="fss-comp-match">
      <td class="fss-comp-match__date"><time>{stamp}</time></td>
      <td class="fss-comp-match__place">{place}</td>
      <td class="fss-comp-match__teams"><div class="fss-match-teams">
        <span class="fss-match-team-row"><span class="fss-match-team-name">{home}</span><span class="fss-match-team-score">–</span></span>
        <span class="fss-match-team-row"><span class="fss-match-team-name">{away}</span><span class="fss-match-team-score">–</span></span>
      </div></td></tr></tbody></table>'''
    if featured:
        return f'<section class="fss-comp-featured-round"><h3>{heading}</h3>{row}</section>'
    return f'<details class="fss-comp-accordion"><summary><span>{heading}</span></summary>{row}</details>'


class FSSRedesignTests(unittest.TestCase):
    def test_redesigned_bilingual_round_and_legacy_uid(self):
        cyr = block("19. коло", "ЧУКАРИЧКИ ДОО", "ЦРВЕНА ЗВЕЗДА", "06.02.2027.<span>00:00</span>", "Београд")
        lat = block("19. kolo", "ČUKARIČKI DOO", "CRVENA ZVEZDA", "06.02.2027.<span>00:00</span>", "Beograd")
        now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        a, b = [g.parse_fss(html, "2026-27") for html in (lat, cyr)]
        self.assertEqual(a, b)
        self.assertEqual(b[0].match_id, "2026-27-superligasrbije-19-cukaricki-crvenazvezda")
        self.assertIsNone(b[0].kickoff)
        first = g.build_calendar(a, now=now)
        second = g.validate_calendar(g.build_calendar(b, previous=first, now=now).to_ical())
        self.assertEqual(first.to_ical(), second.to_ical())
        self.assertEqual(second.walk("VEVENT")[0].decoded("DTSTART"), date(2027, 2, 6))
        self.assertEqual(str(second.walk("VEVENT")[0]["STATUS"]), "TENTATIVE")

    def test_featured_duplicate_and_real_kickoff(self):
        html = block("22. коло", "ЦРВЕНА ЗВЕЗДА", "ИМТ МрБит", "27.02.2027.<span>19:30</span>", "Београд", True)
        html += block("22. коло", "ЦРВЕНА ЗВЕЗДА", "ИМТ МрБит", "27.02.2027.<span>19:30</span>", "Београд")
        html += block("23. коло", "РАДНИЧКИ", "ЦРВЕНА ЗВЕЗДА", "07.03.2027.<span>00:00</span>", "Ниш")
        f = g.parse_fss(html, "2026-27")
        self.assertEqual(len(f), 3)
        self.assertEqual(len(g.unique(f)), 2)
        self.assertEqual(f[0].away, "IMT")
        self.assertEqual(f[0].kickoff, time(19, 30))
        self.assertEqual(f[2].home, "Radnički Niš")
        self.assertIsNone(f[2].kickoff)

    def test_malformed_redesigned_page_fails_closed(self):
        html = block("19. коло", "ЧУКАРИЧКИ ДОО", "ЦРВЕНА ЗВЕЗДА", "06.02.2027.<span>00:00</span>", "Београд")
        with self.assertRaisesRegex(ValueError, "exactly two teams"):
            g.parse_fss(html.replace('class="fss-match-team-name"', 'class="wrong"', 1), "2026-27")
        with self.assertRaisesRegex(ValueError, "empty"):
            g.parse_fss('<details class="fss-comp-accordion"></details>', "2026-27")

    def test_canonical_fallback_after_empty_response(self):
        html = block("19. коло", "ЧУКАРИЧКИ ДОО", "ЦРВЕНА ЗВЕЗДА", "06.02.2027.<span>00:00</span>", "Београд")
        expected = g.parse_fss(html, "2026-27")
        with patch.object(g, "fetch_html", side_effect=["<html>Empty</html>", html]) as fetch:
            self.assertEqual(g.fetch_fss("2026-27", expected), expected)
        self.assertEqual(fetch.call_args_list[1].args, (g.fss_url("2026-27").split("?")[0],))

    def test_partial_fss_is_rejected(self):
        one = block("19. коло", "ЧУКАРИЧКИ ДОО", "ЦРВЕНА ЗВЕЗДА", "06.02.2027.<span>00:00</span>", "Београд")
        two = block("20. коло", "ЦРВЕНА ЗВЕЗДА", "ЗЕМУН", "13.02.2027.<span>00:00</span>", "Београд")
        expected = g.parse_fss(one + two, "2026-27")
        with patch.object(g, "fetch_html", side_effect=[one, one + two]):
            self.assertEqual(g.fetch_fss("2026-27", expected), expected)
        with patch.object(g, "fetch_html", return_value=one):
            with self.assertRaisesRegex(ValueError, "No complete FSS schedule"):
                g.fetch_fss("2026-27", expected)
