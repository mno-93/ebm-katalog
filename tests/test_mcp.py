"""Protokolltests des MCP-Servers (ohne Katalogdaten)."""
import json, sys, unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "werkzeuge"))
from ek import bmvtext, katalog, mcp  # noqa: E402


class Protokoll(unittest.TestCase):
    def setUp(self):
        self.s = mcp.Server()

    def test_initialize_mit_regeln(self):
        r = self.s.behandeln({"method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        self.assertEqual(r["protocolVersion"], "2025-03-26")
        self.assertIn("Nur aus Werkzeugergebnissen", r["instructions"])
        r = self.s.behandeln({"method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(r["protocolVersion"], mcp.VERSIONEN[0])

    def test_werkzeuge_mit_schema(self):
        tools = self.s.behandeln({"method": "tools/list"})["tools"]
        self.assertEqual({t["name"] for t in tools}, set(katalog.WERKZEUGE))
        gop = next(t for t in tools if t["name"] == "ebm_gop")
        self.assertEqual(gop["inputSchema"]["required"], ["nr"])

    def test_fehler_als_werkzeugergebnis(self):
        r = self.s.behandeln({"method": "tools/call", "params": {"name": "gibtsnicht", "arguments": {}}})
        self.assertTrue(r["isError"])
        r = self.s.behandeln({"method": "tools/call", "params": {"name": "ebm_gop", "arguments": {}}})
        self.assertTrue(r["isError"])

    def test_unbekannte_methode(self):
        with self.assertRaises(LookupError):
            self.s.behandeln({"method": "gibts/nicht"})

    def test_annotations_und_ausgabeschema(self):
        for t in self.s.behandeln({"method": "tools/list"})["tools"]:
            self.assertTrue(t["annotations"]["readOnlyHint"])
            self.assertFalse(t["annotations"]["openWorldHint"])
            self.assertEqual(t["outputSchema"]["type"], "object")
            self.assertTrue(t["title"])

    def test_faehigkeiten(self):
        caps = self.s.behandeln({"method": "initialize", "params": {}})["capabilities"]
        self.assertEqual(set(caps), {"tools", "prompts", "resources", "completions"})

    def test_resources_und_vorlagen(self):
        uris = [r["uri"] for r in self.s.behandeln({"method": "resources/list"})["resources"]]
        self.assertIn("ebm://regeln", uris)
        r = self.s.behandeln({"method": "resources/read", "params": {"uri": "ebm://regeln"}})
        self.assertIn("Nur aus Werkzeugergebnissen", r["contents"][0]["text"])
        tpl = [r["uriTemplate"] for r in self.s.behandeln({"method": "resources/templates/list"})["resourceTemplates"]]
        self.assertTrue(any(u.endswith("/gop/{nr}") for u in tpl))

    def test_vorlagen_liste(self):
        namen = {p["name"] for p in self.s.behandeln({"method": "prompts/list"})["prompts"]}
        self.assertEqual(namen, {"ebm_frage", "ebm_fallpruefung", "ebm_folgenabschaetzung"})
        r = self.s.behandeln({"method": "prompts/get", "params": {"name": "ebm_fallpruefung", "arguments": {"gops": "03000, 03230", "alter": "60"}}})
        self.assertIn("Alter 60", r["messages"][0]["content"]["text"])

    def test_schema_mit_auswahl(self):
        s = mcp.schema({"x": ("string", "d", True, ["a", "b"]), "y": ("integer", "e", False)})
        self.assertEqual(s["properties"]["x"]["enum"], ["a", "b"])
        self.assertEqual(s["required"], ["x"])

    def test_vorlage(self):
        r = self.s.behandeln({"method": "prompts/get", "params": {"name": "ebm_frage", "arguments": {"frage": "Was ist 03000?"}}})
        self.assertIn("Was ist 03000?", r["messages"][0]["content"]["text"])


class Hilfen(unittest.TestCase):
    def test_liste(self):
        self.assertEqual(katalog.liste("03000, 03040;01436 x"), ["03000", "03040", "01436", "X"])
        self.assertEqual(katalog.liste(["03000", " "]), ["03000"])

    def test_auszuege(self):
        t = "a" * 1000 + " 03230 | x " + "b" * 1000 + " 03230 " + "c" * 50
        st = katalog.auszuege(t, "03230", fenster=20)
        self.assertEqual(len(st), 2)
        self.assertTrue(all("03230" in s for s in st))


class Regeln(unittest.TestCase):
    def test_nennt_nummer_und_bereich(self):
        n = katalog.Katalog._nennt
        self.assertTrue(n("Die Gebührenordnungspositionen 01474 und 01479 können", "01474"))
        self.assertTrue(n("die GOP 01470 bis 01483 sind", "01474"))
        self.assertFalse(n("die GOP 014741 oder 01475", "01474"))
        self.assertFalse(n("die GOP 03470 bis 03483", "01474"))

    def test_saetze_ohne_abkuerzungsbruch(self):
        s = list(katalog.Katalog._saetze("Von Vertragsärzten bzw. -psychotherapeuten berechnet. Weiter gilt Nr. 3 der Präambel. Neuer Satz."))
        self.assertEqual(s[0], "Von Vertragsärzten bzw. -psychotherapeuten berechnet.")
        self.assertEqual(len(s), 3)

    def test_einleitung_bei_listenpunkt(self):
        t = "Vorher.\nFinden nur Videokontakte statt, gilt:\n- erster Punkt\nZwischensatz.\n- Die GOP 01630 ist nicht berechnungsfähig."
        self.assertEqual(katalog.einleitung(t, t.find("01630")), "Finden nur Videokontakte statt, gilt:")
        self.assertIsNone(katalog.einleitung(t, t.find("Vorher")))

    def test_tabellenkopf(self):
        self.assertEqual(katalog.tabellenkopf("Text | GOP1) | Kurzlegende | Prüfzeit in Minuten | 01100 | x |"), "GOP1) | Kurzlegende | Prüfzeit in Minuten | 01100 | x")

    def test_auszug_auf_satzgrenzen(self):
        t = "Erster Satz ohne Treffer. " * 20 + "Hier steht 03230 im Satz. " + "Letzter Satz. " * 20
        st = katalog.auszuege(t, "03230", fenster=40)
        self.assertTrue(st[0].lstrip("…").startswith("Hier steht 03230"))


class Vertragstext(unittest.TestCase):
    def test_ueberschriften(self):
        u = bmvtext._ueberschrift
        self.assertEqual(u("§ 29a ", "Medikationsplan"), "§ 29a Medikationsplan")
        self.assertEqual(u("§ 3 Abrechnung und Vergütung", ""), "§ 3 Abrechnung und Vergütung")
        self.assertIsNone(u("§ 139e Absatz 1 SGB V aufgenommenen digitalen", ""))
        self.assertIsNone(u("§ 1 Grundsätze ............................ 3", ""))
        self.assertIsNone(u("§ 27 Abs. 1 Buchst. a))", ""))
        self.assertEqual(u("Abschnitt 1.1: Digitale Gesundheitsanwendungen", ""), "Abschnitt 1.1: Digitale Gesundheitsanwendungen")
        self.assertIsNone(u("Anlage 2a BMV-Ä Nr. 1.1.3 erfüllen. Dieser Barcode", ""))

    def test_ohne_texte(self):
        import tempfile, pathlib
        b = bmvtext.BmvText(pathlib.Path(tempfile.mkdtemp()))
        self.assertFalse(b.verfuegbar)


class Klartext(unittest.TestCase):
    def test_listen(self):
        self.assertEqual(katalog.klartext("<ul><li><p>eins,</p></li><li><p>zwei</p></li></ul>"), "- eins,\n- zwei")


if __name__ == "__main__":
    unittest.main()


class StatischeTexte(unittest.TestCase):
    def test_defekte_links(self):
        import tempfile, pathlib
        from ek.texte import defekte_links
        with tempfile.TemporaryDirectory() as d:
            site = pathlib.Path(d)
            (site / "texte" / "gop").mkdir(parents=True)
            (site / "texte" / "gop" / "03000.md").write_text("[gut](03000.md) [fehlt](../abschnitt/I-3.1.md) [extern](https://ebm.kbv.de/)", encoding="utf-8")
            (site / "llms.txt").write_text("[GOP](texte/gop/03000.md)", encoding="utf-8")
            self.assertEqual(defekte_links(site), ["texte/gop/03000.md -> ../abschnitt/I-3.1.md"])


class VertragstextGepackt(unittest.TestCase):
    def test_liest_txt_gz(self):
        import gzip, tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bmv-aerzte.txt.gz"
            p.write_bytes(gzip.compress("=====SEITE 45=====\n§ 29a\nMedikationsplan\n(1) Vertragsärzte haben auf Verlangen einen Medikationsplan zu erstellen.\n".encode("utf-8")))
            b = bmvtext.BmvText(Path(d))
            self.assertTrue(b.verfuegbar)
            bl = [x for x in b.bloecke if x["ueberschrift"]]
            self.assertEqual(bl[0]["ueberschrift"], "§ 29a Medikationsplan")
            self.assertEqual(bl[0]["seite"], 45)


class StatischeHilfen(unittest.TestCase):
    def test_startseite_kanonisch(self):
        from ek.texte import startseite_kanonisch
        seite = "<head>\n<title>T</title>\n<style></style>"
        b = "https://beispiel.github.io/ebm-katalog/"
        mit = startseite_kanonisch(seite, b)
        self.assertIn(f'<title>T</title>\n<link rel="canonical" href="{b}">\n<style>', mit)
        self.assertEqual(startseite_kanonisch(mit, b), mit)
        self.assertEqual(startseite_kanonisch(seite, None), seite)

    def test_altersgrenzen(self):
        from ek.texte import altersgrenzen
        self.assertEqual(altersgrenzen("ab Beginn des 19. bis zum vollendeten 66. Lebensjahr")[0][1], "Alter 18 bis 65 Jahre")
        self.assertEqual(altersgrenzen("bis zum vollendeten 4. Lebensjahr")[0][1], "Alter 0 bis 3 Jahre (unter 4)")
        self.assertEqual(altersgrenzen("ab Beginn des 76. Lebensjahres")[0][1], "ab Alter 75 Jahre")
        self.assertEqual(altersgrenzen("nach Vollendung des 18. Lebensjahres")[0][1], "ab Alter 18 Jahre")
        self.assertEqual(len(altersgrenzen("ab Beginn des 55. bis zum vollendeten 75. Lebensjahr")), 1)

    def test_absolut_und_txt(self):
        from ek.texte import absolut, als_txt
        b = "https://beispiel.github.io/ebm-katalog/"
        t = absolut("[x](../abschnitt/I-3.1.md) [y](https://ebm.kbv.de/) [z](03000.md#Bewertung)", "texte/gop/01474.md", b)
        self.assertEqual(t, f"[x]({b}texte/abschnitt/I-3.1.md) [y](https://ebm.kbv.de/) [z]({b}texte/gop/03000.md#Bewertung)")
        self.assertEqual(absolut("[x](a.md)", "texte/b.md", None), "[x](a.md)")
        self.assertEqual(als_txt(t, b), f"[x]({b}texte/abschnitt/I-3.1.txt) [y](https://ebm.kbv.de/) [z]({b}texte/gop/03000.txt#Bewertung)")
        self.assertEqual(als_txt("[g](ebm-2026-4.md)", None), "[g](ebm-2026-4.md)")


class HtmlSpiegel(unittest.TestCase):
    def test_bausteine(self):
        from ek.texte import md_html
        h = md_html("# GOP 01226 — Zuschlag\n\nZeile **fett** `code` [a](x.md) & <b>\nzweite Zeile\n\n"
                    "| A | B |\n|---|---|\n| 1 | [z](y.md) |\n\n- eins\n  „Fortsetzung“\n  - innen\n- zwei\n\n10. Relevant für die Fallzählung\n- a\n\n---\n*kursiv ganz*")
        self.assertIn("<h1>GOP 01226 — Zuschlag</h1>", h)
        self.assertIn('<p>Zeile <strong>fett</strong> <code>code</code> <a href="x.md">a</a> &amp; &lt;b&gt;<br>\nzweite Zeile</p>', h)
        self.assertIn('<table><thead><tr><th>A</th><th>B</th></tr></thead><tbody><tr><td>1</td><td><a href="y.md">z</a></td></tr></tbody></table>', h.replace("\n", ""))
        self.assertIn("<li>eins<br>\n„Fortsetzung“", h)
        self.assertIn("<ul><li>innen", h)
        self.assertEqual(h.count("<ul>"), h.count("</ul>"))
        self.assertIn("<p>10. Relevant für die Fallzählung</p>", h)
        self.assertEqual(md_html("Text\n8. Acht\n9. Neun").count("<p>"), 3)  # EBM-Nummer bleibt Text, keine Neuzählung
        self.assertIn("<hr>", h)
        self.assertIn("<em>kursiv ganz</em>", h)

    def test_seite_und_sitemap(self):
        from ek.texte import als_html, sitemap
        b = "https://beispiel.github.io/ebm-katalog/"
        s = als_html(f"# GOP 03000 — Versichertenpauschale\n\n[x]({b}texte/abschnitt/III-3.1.md) [g]({b}texte/ebm-2026-4.md)", "texte/gop/03000.md", b, "2026-4")
        self.assertTrue(s.startswith("<!doctype html>"))
        self.assertIn("<title>GOP 03000 — Versichertenpauschale · Offener EBM-Katalog</title>", s)
        self.assertIn(f'<link rel="canonical" href="{b}texte/gop/03000.html">', s)
        self.assertIn(f'<a href="{b}texte/abschnitt/III-3.1.html">x</a>', s)
        self.assertIn(f'<a href="{b}texte/ebm-2026-4.md">g</a>', s)  # Gesamtdatei nur als .md
        self.assertIn("KI-gebaut", s)
        self.assertNotIn("<script", s)
        lokal = als_html("# T\n\n[x](../inhalt.md)", "texte/gop/03000.md", None, "2026-4")
        self.assertIn('<a href="../../index.html">', lokal)
        self.assertIn('<a href="../inhalt.html">x</a>', lokal)
        k = sitemap(b, ["texte/gop/03000.html"])
        self.assertIn(f"<url><loc>{b}texte/gop/03000.html</loc></url>", k)
        self.assertIn(f"<url><loc>{b}</loc></url>", k)

    def test_defekte_links_html(self):
        import tempfile, pathlib
        from ek.texte import defekte_links
        with tempfile.TemporaryDirectory() as d:
            site = pathlib.Path(d)
            (site / "texte").mkdir()
            (site / "texte" / "a.html").write_text('<a href="a.html">gut</a> <a href="b.html">fehlt</a> <a href="https://ebm.kbv.de/">x</a>', encoding="utf-8")
            self.assertEqual(defekte_links(site), ["texte/a.html -> b.html"])


class IndexNow(unittest.TestCase):
    def test_pakete_und_nutzlast(self):
        from ek import indexnow
        b = "https://beispiel.github.io/ebm-katalog/"
        self.assertEqual(indexnow.adressen(f"<url><loc>{b}</loc></url><url><loc>{b}texte/a.html</loc></url>"), [b, f"{b}texte/a.html"])
        self.assertEqual([len(p) for p in indexnow.pakete(list(range(25001)))], [10000, 10000, 5001])
        n = indexnow.nutzlast(b, [b])
        self.assertEqual(n["host"], "beispiel.github.io")
        self.assertEqual(n["keyLocation"], f"{b}{indexnow.SCHLUESSEL}.txt")
        self.assertRegex(indexnow.SCHLUESSEL, r"^[a-zA-Z0-9-]{8,128}$")


class Listennummern(unittest.TestCase):
    def test_ol_nummeriert_ul_spiegelstrich(self):
        self.assertEqual(katalog.klartext("<ol><li><p>Eins:</p><ul><li><p>a</p></li></ul></li><li><p>Zwei</p></li></ol>"), "1. Eins:\n- a\n2. Zwei")

    def test_einleitung_bei_nummer(self):
        text = "Finden nur Videokontakte statt, gilt:\n1. Abschlag 20 %\n2. Die Zuschläge 01630 sind nicht berechnungsfähig."
        self.assertEqual(katalog.einleitung(text, text.find("01630")), "Finden nur Videokontakte statt, gilt:")
