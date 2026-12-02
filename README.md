# Parking by Dean

Freie Parkplätze in der Schweiz: Parkhäuser live in Zürich, Basel, Bern, St. Gallen und Zug, P+Rail an allen SBB-Bahnhöfen, Ladestationen schweizweit, Strassenparkplätze mit Zone und Tarif in der Stadt Zürich. Deutsch und Englisch.

Live unter https://parkbydean.ch

## Daten
- Freie Plätze: Parkleitsystem Stadt Zürich (CC0), live im Browser abgefragt
- Strassenparkplätze, Parkuhren, Parkhäuser, Quartiere: Open Data Stadt Zürich (CC0)
- Basel, Bern, St. Gallen, Zug: Parkleitsysteme bzw. Open Data der Städte, alle 15 Minuten über `scripts/cities.py` in `live_ch.json`
- P+Rail: SBB «Bike and Car Parking» (opentransportdata.swiss), nächtlich über `scripts/prail.py` in `prail.json`, inkl. Tarif und Stunden-Prognose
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
- `sw.js` Offline-Start
- `vendor/` Leaflet, MapLibre und Schriften, selbst gehostet (keine Google-Dienste)
- `datenschutz.html`, `impressum.html`
- `manifest.webmanifest`, `icon-*.png` Home-Bildschirm
- `scripts/` Datensammlung für die Prognose (inkl. Treffsicherheit), nächtlicher Tarifabgleich, Anlässe und monatliches Lebenszeichen, laufen über `.github/workflows/data.yml` und schreiben in den Zweig `data`

## Direkt-Link mit Ziel
`https://parkbydean.ch/?ziel=47.3712,8.5423&name=Paradeplatz` öffnet die App mit diesem Ziel.
Optional `&an=2026-12-05T19:30` für eine Ankunftszeit.

`https://parkbydean.ch/?p=zg:2176` öffnet direkt ein Parkhaus (Teilen-Link).
