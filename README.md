# Parking by Dean

Freie Parkplätze in der Schweiz: Parkhäuser live in Zürich, Basel, Bern, Genf, Luzern, St. Gallen und Zug, P+Rail an allen SBB-Bahnhöfen, Ladestationen schweizweit, Strassen- und Motorradparkplätze in der Stadt Zürich. Deutsch, Englisch, Französisch, Italienisch.

Live unter https://parkbydean.ch

## Daten
- Freie Plätze: Parkleitsystem Stadt Zürich (CC0), live im Browser abgefragt
- Strassenparkplätze, Parkuhren, Parkhäuser, Quartiere: Open Data Stadt Zürich (CC0)
- Basel, Bern, Genf, Luzern, St. Gallen, Zug: Parkleitsysteme bzw. Open Data der Städte, alle 15 Minuten über `scripts/cities.py` in `live_ch.json`
- Tarife, Höhe und Öffnungszeiten Basel, Bern, St. Gallen: nächtlich über `scripts/tarch.py` in `tar_ch.json`
- Motorrad-Plätze: Open Data Stadt Zürich «Zweiradparkierung» (`moto.js`)
- ÖV-Vergleich: transport.opendata.ch, direkt im Browser, nur auf Knopfdruck
- P+Rail: SBB «Bike and Car Parking» (opentransportdata.swiss), nächtlich über `scripts/prail.py` in `prail_t/` (Kacheln à 0.5°, Index `prail_idx.json`) und `prail.json`, inkl. Tarif und Stunden-Prognose
- Ladestationen: Bundesamt für Energie, ich-tanke-strom.ch (schweizweit)
- Anlässe: Hallenstadion und Swiss Life Arena (nächtlich)
- Feiertage: gesetzliche Ruhetage Kanton Zürich, in der App berechnet
- Parkhaustarife: Seiten des Parkleitsystems, Stand 2. Dezember 2026
- Karte: OpenFreeMap / OpenStreetMap, Ersatz swisstopo

## Dateien
- `index.html` App
- `core.js` Parkhäuser mit Tarifen, weitere Parkhäuser, Parkuhr-Tarife, Quartiere
- `street.js` Strassenparkplätze mit Zone, Zeitlimit und Tarif der nächsten Parkuhr (wird nachgeladen)
- `ev.js` Ladestationen (Status live vom BFE)
- `moto.js` Motorrad-Plätze Stadt Zürich (wird nachgeladen)
- `sw.js` Offline-Start
- `vendor/` Leaflet, MapLibre und Schriften, selbst gehostet (keine Google-Dienste)
- `datenschutz.html`, `impressum.html`
- `manifest.webmanifest`, `icon-*.png` Home-Bildschirm
- `scripts/` Datensammlung für die Prognose (inkl. Treffsicherheit), nächtlicher Tarifabgleich, Anlässe und monatliches Lebenszeichen, laufen über `.github/workflows/data.yml` und schreiben in den Zweig `data`

## Direkt-Link mit Ziel
`https://parkbydean.ch/?ziel=47.3712,8.5423&name=Paradeplatz` öffnet die App mit diesem Ziel.
Optional `&an=2026-12-05T19:30` für eine Ankunftszeit.

`https://parkbydean.ch/?p=zg:2176` öffnet direkt ein Parkhaus (Teilen-Link).

`?q=Bahnhofstrasse 50 Zürich` sucht eine Adresse als Ziel (für Kalender-Termine), `?hier` startet mit dem Standort (Siri-Kurzbefehl), `?auto=47.37,8.54&n=Parkhaus Urania&bis=<ms>` zeigt ein geteiltes Auto.

## Mitteilungs-Server (`worker/`)
Cloudflare Worker mit zwei Durable Objects: `Reminder` (Erinnerung vor Ablauf der Parkzeit) und `Watcher` (Plan B: Parkhaus bis zur Ankunft alle 2 Minuten prüfen, bei Knappheit Ausweichmöglichkeit melden). Veröffentlicht über `.github/workflows/push.yml` mit dem Secret `CLOUDFLARE_API_TOKEN`.

## Überwachung und Test
- `scripts/health.py` prüft nach jedem Lauf alle Quellen. Fällt eine Stadt länger als 2 Stunden aus oder ist eine nächtliche Datei veraltet, eröffnet der Ablauf ein Issue mit dem Label `datenquelle` und schliesst es wieder, sobald alles läuft.
- `.github/workflows/test.yml` startet bei jeder Änderung an der App `scripts/smoke.py`: Liste, Karte, Parkhaus-Ansicht, vier Sprachen, Bern.
