# Nutzung durch KI-Assistenten und Mitarbeitende

Drei Wege, je nach System. Für alle gelten die [Antwortregeln](ANTWORTREGELN.md).

## 1. MCP-Server (empfohlen)

Für Assistenten mit Model Context Protocol. Der Server läuft lokal über stdio, nur mit der Python-Standardbibliothek, und liest die Daten aus `ausgabe/<Quartal>/` (wird bei Bedarf erzeugt).

```bash
python3 -I werkzeuge/ek.py mcp
```

Im Repository liegt `.mcp.json`; Werkzeuge, die diese Datei lesen, binden den Server beim Öffnen des Ordners ein. Für andere Clients denselben Befehl mit dem Repository als Arbeitsverzeichnis eintragen.

| Werkzeug | Wofür |
|---|---|
| `ebm_suche` | Volltext über EBM, Anhang 2 und BMV-Ä-Pauschalen (auch deren DiGA-Listen); GOP-Treffer mit Punktzahl, Wortanfänge vor Wortteilen (`hinweis_wortteil`), Hinweise zu Themen außerhalb des Katalogs (`ausserhalb_des_katalogs`, z. B. Impfungen). Ohne Treffer wird mit hinterlegten Fachbegriffen erneut gesucht (`umformuliert_zu`, `auch_unter`), enthält keine GOP alle Wörter, kommen `teiltreffer` |
| `ebm_gop` | eine oder mehrere GOP (Komma, höchstens 20): Bewertung mit Altersstufen, Merkmale, Leistungsinhalte, Abrechnungsbestimmung, Anmerkungen, Ausschlüsse, Arztgruppen, Zeiten aus Anhang 3, Zuschläge und Zusatzpauschalen, die die GOP erwähnen, Bedingungen aus Präambeln (`bedingungen_aus_praeambeln`, gleichlautende Sätze zusammengefasst), Bezüge zum BMV-Ä; `umfang=kompakt` ohne Anmerkungen und Rückverweise; ohne Treffer `aehnlich` |
| `ebm_abschnitt` | Präambeln, Allgemeine Bestimmungen, Kapitel- und Anhangtexte; mehrdeutige Nummern mit Pfad, eindeutig mit „Anhang 2.1“ oder „AB 4.3.1“. Lange Texte gekürzt, mit `filter` nur die Sätze rund um einen Begriff (bei Tabellen mit `tabellenkopf`) |
| `ebm_nebeneinander` | eingetragene Ausschlüsse, beide Richtungen, mit Bezug; Ausschlüsse ganzer Abschnitte aufgelöst (`ueber_abschnitt`); `b` als Liste für eine Sammelprüfung (höchstens 100) |
| `ebm_arztgruppe` | Arztgruppenfilter: Gruppen (als Auswahlliste im Schema), Umfang, Sichtbarkeit einer GOP |
| `ebm_ops` | Anhang 2: OPS → GOP und GOP → OPS, mit Felderklärung |
| `ebm_bmv` | Pauschalen außerhalb des EBM mit Betrag oder „regional“, Leistungsinhalt, Geltungsbereich (z. B. DiGA-Liste und berechtigte Gruppen der 86700) und Fundstelle; ohne Treffer Vorschläge, nicht erfasste Regelungen und Hinweise zu Themen außerhalb des Katalogs |
| `ebm_verweise` | wer eine Nummer erwähnt, in welchen Anhangtabellen (2, 3) sie steht und welche Knoten übergeordnete Abschnitte oder das Kapitel nennen (`ueber_bereich`) — für Folgenabschätzungen |
| `ebm_felder` | Bedeutung der Felder; was die Online-Ansicht nicht erläutert, ist so gekennzeichnet |
| `ebm_begriff` | Begriffsbestimmung aus den Allgemeinen Bestimmungen (Behandlungsfall, Krankheitsfall, Behandlungstag …) |
| `bmv_text` | Volltext des BMV-Ä und seiner 52 Anlagen und Begleitdokumente: Suche oder Paragraf (z. B. 29a), mit Dokument, Paragraf bzw. Abschnitt, Seite und Link. Liest die eingecheckten Textauszüge in `rohdaten/bmv/` |

Jede Antwort enthält Belege (Quartal, Nummer, Knotenkennung, Pfad bzw. Anlage mit Seite) und den Hinweis „KI-gebaut und nicht amtlich“. Ohne Treffer sagt das Werkzeug das ausdrücklich. Die Fachbegriffe für die Suche stehen in `quellen/synonyme.json` (von Hand, nur Einträge, deren Zielbegriff im Katalog vorkommt).

Weitere MCP-Funktionen:

- **Annotations:** Alle Werkzeuge sind als nur lesend, wiederholbar und ohne Außenwirkung gekennzeichnet (`readOnlyHint`, `idempotentHint`, `openWorldHint: false`); Clients können sie ohne Rückfrage zulassen.
- **Strukturierte Ausgabe:** Jedes Ergebnis kommt zusätzlich als `structuredContent` (JSON); der Textteil ist auf 60.000 Zeichen begrenzt.
- **Resources:** `ebm://regeln`, `ebm://felder`, `ebm://bmv` und die Vorlagen `ebm://<Quartal>/gop/{nr}`, `ebm://<Quartal>/abschnitt/{nr}`, `ebm://<Quartal>/ops/{code}` als Markdown. GOP-Ergebnisse verweisen per `resource_link` darauf.
- **Vorlagen:** `ebm_frage`, `ebm_fallpruefung` (GOP-Liste, Alter, Arztgruppe), `ebm_folgenabschaetzung` (GOP) mit Regeln und Abfragefolge.
- **Completions:** GOP-Nummern, Abschnittsnummern, Arztgruppen und OPS-Codes für die Argumente der Resource-Vorlagen und Vorlagen.

Zum Ausprobieren ohne Assistent:

```bash
python3 -I werkzeuge/ek.py frage ebm_nebeneinander '{"a":"03000","b":"01436"}'
```

## 2. Ohne MCP: verlinkte Texte für Webabruf und Upload

Für Assistenten, die nur Links abrufen (Chat mit Webzugriff) oder Dateien in einen Wissensspeicher laden. `python3 -I werkzeuge/ek.py texte` schreibt nach `ausgabe/site/` und prüft alle internen Links:

- **Absolute Adressen:** In der CI (`GITHUB_REPOSITORY` gesetzt) oder mit `EK_BASIS_URL` werden alle internen Links absolut geschrieben, z. B. `https://<konto>.github.io/<repo>/texte/gop/03000.md`. Abrufwerkzeuge, die nur bereits gesehene Adressen öffnen, kommen so von `llms.txt` aus an jede Seite. Lokal bleiben die Links relativ.
- **`.txt`-Spiegel:** Jede Seite gibt es zusätzlich als `.txt` mit Links auf die `.txt`-Fassungen. Manche Chat-Browser zeigen `.md` nicht an.
- **`.html`-Spiegel:** Jede Seite gibt es außerdem als statisches HTML ohne JavaScript, mit Titel, Beschreibung, kanonischer Adresse und Links auf die `.html`-Fassungen. Suchmaschinen erfassen `.md` und `.txt` kaum; Assistenten, die nur über einen Suchindex arbeiten (z. B. Microsoft 365 Copilot mit Bing), finden die Texte erst über HTML. Nummerierte EBM-Punkte bleiben Absätze mit ihrer Nummer im Text, damit keine Neuzählung entsteht.
- **`sitemap.xml` und IndexNow:** Mit Basisadresse entsteht eine `sitemap.xml` mit allen HTML-Seiten. `ek.py indexnow` meldet diese Adressen per IndexNow an Bing; die Schlüsseldatei `<Schlüssel>.txt` liegt im Wurzelordner der Seite und ist öffentlich vorgesehen. Weil die Seite unter einem Unterpfad liegt, nimmt IndexNow nur Adressen darunter an. Gemeldet wird nur von Hand (Workflow „Bei Bing melden“), nach einer geänderten Fassung — nicht bei jedem Push. Eine `robots.txt` wirkt unter einem Unterpfad nicht; die Sitemap wird deshalb zusätzlich in den Bing Webmaster Tools und in der Google Search Console eingereicht; die Startseite trägt die Bestätigungs-Tags beider Dienste, eine Beschreibung und — mit Basisadresse — ihre kanonische Adresse. Google nimmt keine IndexNow-Meldungen an und liest die eingereichte Sitemap selbst erneut. Ob und wann die Seiten aufgenommen werden, entscheiden die Suchmaschinen.
- **„Auf einen Blick“:** Oben auf jeder GOP-Seite stehen Altersgrenzen mit Umrechnung in Jahre, Häufigkeit, die wichtigsten Bedingungen aus Präambeln, die Zahl der Ausschlüsse beider Richtungen, Zuschläge zur GOP und Anhang 3. Die Kurzfassung ist maschinell zusammengestellt.
- **Listennummern:** Nummerierte Punkte der Präambeln und Bestimmungen tragen ihre Nummer aus dem EBM („10. Relevant für die Fallzählung …“), damit Verweise wie „Nr. 10 der Präambel 3.1“ zitierbar sind; Spiegelstriche bleiben Spiegelstriche. Gilt auch für die Werkzeugergebnisse des MCP-Servers.
- **Lesehilfe Altersgrenzen:** Neben jedem Wortlaut wie „ab Beginn des 19. bis zum vollendeten 66. Lebensjahr“ steht „= Alter 18 bis 65 Jahre“, gekennzeichnet als Lesehilfe des Katalogs. Grund: In Tests haben Modelle diese Grenzen falsch umgerechnet.

| Datei | Inhalt |
|---|---|
| `llms.txt` | Einstieg: Wegweiser, Einstiegsseiten und Vertragsdokumente mit Adresse, Antwortregeln ohne Werkzeuge |
| `texte/gop/<Nr>.md` | je GOP alles, was `ebm_gop` liefert, vorberechnet: Bewertung, Texte, **Regeln außerhalb der GOP** (Bedingungssätze aus Präambeln und Allgemeinen Bestimmungen mit Listeneinleitung, Links auf die Präambeln), Ausschlüsse in beiden Richtungen mit aufgelösten Abschnittsausschlüssen, Zeiten aus Anhang 3, Zuschläge, Rückverweise, Arztgruppen |
| `texte/abschnitt/<Teil>-<Nr>.md` | je Abschnitt, Präambel, Allgemeine Bestimmung und Anhang; Teil als römische Zahl, z. B. `I-4.3.1.md` (Allgemeine Bestimmungen), `III-3.1.md` (Präambel Kapitel 3) |
| `texte/register.md`, `texte/register/<KK>.md` | alle GOP je Kapitel mit Titel und Punkten — Ersatz für die Suche |
| `texte/inhalt.md` | Gliederung mit Links auf alle Abschnitte |
| `texte/stichworte.md` | Alltagsbegriffe, Begriffsbestimmungen, Themen außerhalb des Katalogs |
| `texte/ops.md`, `texte/ops/<Gruppe>.md` | Anhang 2: OPS-Code → GOP |
| `texte/bmv.md` | Pauschalen aus dem BMV-Ä mit Geltungsbereich und Leistungsinhalt |
| `texte/bmv-gliederung.md` | Überschriften des Vertragstexts mit Link auf den Wortlaut und auf die PDF-Seite |
| `texte/vertrag/<Datei>.md` | Wortlaut des BMV-Ä und seiner Anlagen (Textauszug), lange Dokumente in Teilen, jeder Absatz mit PDF-Seite |
| `texte/ebm-<Quartal>.md` | alles in einer Datei, für Wissensspeicher |

Grenzen gegenüber MCP: keine Volltextsuche (Register und Stichworte ersetzen sie nur teilweise), keine Sammelprüfung beliebiger Paare. Die Katalogseite selbst wird per JavaScript aufgebaut; Abrufwerkzeuge ohne Skriptausführung sehen dort nur den Hinweis auf `llms.txt`.

## 3. Daten direkt

JSON nach [DATENMODELL.md](DATENMODELL.md), für eigene Auswertungen.

## Fragenkatalog

`fragen/fragenkatalog.json` enthält typische Fragen mit Sollantwort, Fundstelle und maschinenprüfbaren Erwartungen. `ek.py fragenkatalog` ruft je Frage das passende Werkzeug auf und prüft, ob es die belegten Fakten liefert; die CI bricht ab, wenn eine Prüfung fehlschlägt (Bericht: `ausgabe/fragenkatalog-bericht.md`).

- **Status:** Alle Sollantworten sind Entwürfe. Freigeben müssen sie Fachleute für EBM und BMV-Ä; danach `status` auf `freigegeben` setzen.
- **Erweitern:** neue Frage mit `werkzeug`, `argumente`, `pruefungen` (`gleich`, `enthaelt`, `min`, `laenge`, `nicht_leer`) und `sollantwort` anlegen. Gute Quellen sind echte Anfragen an Service-Stellen.
- **Grenze:** Geprüft wird die Faktenlieferung der Werkzeuge, nicht die Formulierung einer KI-Antwort. Für Letzteres die Sollantworten mit Antworten eines Assistenten vergleichen lassen, wenn ein Modellzugang zur Verfügung steht.

## Beispielantworten

`fragen/beispielantworten.json` zeigt an Alltagsfragen, wie ein Assistent mit den Werkzeugen antworten könnte; die Katalogseite stellt sie unter „Beispielantworten“ dar. Je Beispiel:

- `frage` und `fuer` (Praxis oder KBV-Fachabteilung),
- `schritte`: Werkzeugaufrufe in der Reihenfolge, in der ein Assistent sie stellen würde, mit Kurzbefund und `pruefungen` wie im Fragenkatalog,
- `antwort` (Absätze, Listen mit `- `, `**fett**`, Links auf Seitenadressen wie `#gop-03230`), `belege`, `einordnung` (was gelingt, wo die Grenzen liegen, was abgeleitet ist).

`ek.py fragenkatalog` führt die Schritte aus und prüft ihre Kernaussagen. Der Antworttext ist von Hand formuliert und KI-gebaut; er wird nicht automatisch geprüft und ist fachlich nicht freigegeben. Die Einordnungen benennen auch Grenzen, etwa dass Begrenzungen in Präambeln stehen und eigens abgerufen werden müssen.

## Einsatz in der Fachabteilung

| Aufgabe | Werkzeuge |
|---|---|
| Anfragen beantworten | `ebm_suche`, `ebm_gop`, `ebm_nebeneinander`, `ebm_bmv` |
| Folgenabschätzung vor Beschlüssen | `ebm_verweise`, `ebm_nebeneinander`, `ebm_ops` |
| Konsistenz prüfen | `ek.py pruefen` (Verweise ins Leere, Anhang-2-GOP außerhalb des Baums), einseitige Ausschlüsse über `ebm_nebeneinander` |
| Quartalswechsel | neuer Abzug, `ek.py pruefen`, `ek.py fragenkatalog` — abweichende Antworten zeigen Änderungen |
