# US 311 Rat Complaint Map

An open-source web application that consolidates rat-related complaints from
public municipal 311 open-data systems into a single interactive US map —
built for [poidh](https://poidh.xyz) bounty 584 by ReaperOracle.

**What it does**

- Extracts rat-related complaints directly from public municipal 311 datasets.
- Standardizes every record to one schema — `city, date, latitude, longitude,
  original_type, standardized_type, source` — while **preserving each city's
  original complaint classification** next to the standardized one
  (`Rat-related complaint`).
- Plots geolocated complaints on an interactive map (pan, zoom, hover for
  detail), with filters by **city** and by **custom start/end dates**.
- Exports the currently filtered dataset as **CSV** (latitude and longitude
  included) from the app's Download button.
- Repeatable refresh: `python3 fetch_data.py` re-pulls every city and
  regenerates the bundled data + coverage report.

**Run it:** serve the folder statically, e.g. `python3 -m http.server`, and
open `index.html`. No build step, no dependencies, no API keys — the map is
rendered with the vanilla canvas API and the bundled data sample.

## Cities covered (bundled sample, fetched 2026-11-27)

| City | Source | Dataset | Mapped records | Date range in sample |
|---|---|---|---|---|
| New York City | NYC 311 — data.cityofnewyork.us | `erm2-nwe9` (complaint_type = "Rodent") | 3,976 | 2026-10-08 → 2026-11-26 |
| Chicago | Chicago 311 — data.cityofchicago.org | `97t6-zrhs` ("Rodent Baiting/Rat Complaint") | 4,000 | 2018-10-29 → 2018-12-18 |
| San Francisco | SF 311 — data.sf.gov | `vw6y-z8j6` (service_subtype ~ "Infestation_Rodent_Insect") | 4,000 | 2019-01-20 → 2026-11-26 |
| Boston | Boston 311 — data.boston.gov (CKAN) | 311 Service Requests, most recent yearly file (type ~ "Rodent") | 3,985 | 2026-05-28 → 2026-11-10 |

The bundled sample caps each city at 4,000 most-recent geolocated records so
the app stays a single static page; raise `PER_CITY_CAP` in `fetch_data.py`
for a fuller pull.

## Limitations (read before drawing conclusions)

- **Complaint volume does not necessarily reflect actual rat population
  size.** It also reflects reporting behavior, 311 awareness, and how each
  city classifies complaints. Classifications are not equivalent across
  cities: NYC's "Rodent" includes sightings and conditions; Chicago's file
  is baiting service requests; San Francisco files rodent reports under an
  infestation subtype; Boston's are 311 case types matched on "rodent".
- **Chicago's source dataset is a closed historical file** — its most
  recent records end 2018-12-18. It is included for geographic/historical
  coverage and labeled as such everywhere it appears.
- Records whose source rows lack usable latitude/longitude are excluded
  from the map layer (the fetch counts only geolocated records).
- Coverage is limited to cities that publish 311 data through open APIs
  with rat-identifiable classifications and coordinates; several large
  cities publish through portals that do not meet that bar today and are
  not silently approximated.

## Files

- `index.html` — the application (map, filters, CSV export).
- `fetch_data.py` — the repeatable data pipeline (stdlib only).
- `data/rats_sample.json` — the bundled standardized dataset.
- `data/coverage.json` — machine-readable coverage + limitations report,
  regenerated on every fetch.
