"""Adressen der veröffentlichten Seite per IndexNow an Bing melden (Aufnahme in den Suchindex, damit auch Copilot sie findet).

  python3 -I werkzeuge/ek.py indexnow [SITEMAP-URL] [--probe]

Liest die veröffentlichte sitemap.xml (Standard: <Basisadresse>sitemap.xml) und meldet alle Adressen in Paketen an den
IndexNow-Endpunkt von Bing. Die Schlüsseldatei <SCHLUESSEL>.txt liegt im Wurzelordner der Seite; sie darf öffentlich sein.
Weil sie nicht an der Wurzel des Hosts liegt, nimmt IndexNow nur Adressen unterhalb dieses Ordners an — das ist gewollt.
--probe zeigt nur, was gemeldet würde. Gedacht für den Workflow „Bei Bing melden“ (nur workflow_dispatch), nicht für jeden Push:
IndexNow erwartet Meldungen bei geänderten Inhalten.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

SCHLUESSEL = "e3252595ba244bad9848c7e026ea6c97"
ENDPUNKT = "https://www.bing.com/indexnow"
PAKET = 10000


def adressen(sitemap_text):
    return re.findall(r"<loc>([^<]+)</loc>", sitemap_text)


def pakete(urls, groesse=PAKET):
    return [urls[i:i + groesse] for i in range(0, len(urls), groesse)]


def nutzlast(basis, urls):
    return {"host": urllib.parse.urlsplit(basis).hostname, "key": SCHLUESSEL, "keyLocation": f"{basis}{SCHLUESSEL}.txt", "urlList": urls}


def main(argv):
    from .texte import basis_url
    probe = "--probe" in argv
    argv = [a for a in argv if a != "--probe"]
    basis = basis_url()
    if not basis:
        print("Basisadresse fehlt: EK_BASIS_URL setzen oder in der CI laufen lassen."); return 2
    quelle = argv[0] if argv else f"{basis}sitemap.xml"
    with urllib.request.urlopen(quelle, timeout=60) as r:
        urls = adressen(r.read().decode("utf-8"))
    fremd = [u for u in urls if not u.startswith(basis)]
    if fremd:
        print(f"{len(fremd)} Adressen außerhalb von {basis}, z. B. {fremd[0]}"); return 1
    with urllib.request.urlopen(f"{basis}{SCHLUESSEL}.txt", timeout=60) as r:
        if r.read().decode("utf-8").strip() != SCHLUESSEL:
            print("Schlüsseldatei auf der Seite stimmt nicht."); return 1
    print(f"{len(urls)} Adressen aus {quelle}, {len(pakete(urls))} Paket(e) an {ENDPUNKT}")
    if probe:
        return 0
    for p in pakete(urls):
        anfrage = urllib.request.Request(ENDPUNKT, data=json.dumps(nutzlast(basis, p)).encode("utf-8"),
                                         headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
        try:
            with urllib.request.urlopen(anfrage, timeout=120) as r:
                print(f"  {len(p)} Adressen: HTTP {r.status}")
        except urllib.error.HTTPError as f:
            print(f"  {len(p)} Adressen: HTTP {f.code} {f.read()[:300].decode('utf-8', 'replace')}"); return 1
    return 0
