#!/usr/bin/env python3
"""
fetch_data.py — repeatable fetch for the US 311 Rat Complaint Map (POIDH bounty 584).

Pulls rat-related complaints from public municipal 311 open-data APIs,
standardizes them into one schema, and writes:
  data/rats_sample.json  — standardized records bundled with the web app
  data/coverage.json     — per-city coverage, date ranges, and limitations

Standardized record:
  {city, date (ISO yyyy-mm-dd), lat, lng, original_type, standardized_type, source}

Run it again any time to refresh the sample:  python3 fetch_data.py
No API keys required (public Socrata / CKAN endpoints). Per-city failures are
logged into coverage.json instead of aborting the run.
"""
import json, subprocess, sys, os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "data", "rats_sample.json")
OUT_COV = os.path.join(HERE, "data", "coverage.json")
PER_CITY_CAP = 4000
STD_TYPE = "Rat-related complaint"

def curl_json(url, timeout=60):
    out = subprocess.run(["curl", "-sL", "--max-time", str(timeout), url],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"curl rc={out.returncode} for {url[:90]}")
    return json.loads(out.stdout)

def pick(cols, *needles):
    """Return the first column whose name contains any needle (case-insensitive)."""
    low = {c.lower(): c for c in cols}
    for n in needles:
        for lc, orig in low.items():
            if n in lc:
                return orig
    return None

def socrata_city(city, domain, dataset, where_fn, source_name, note="", type_field=None):
    meta = curl_json(f"https://{domain}/api/views/{dataset}")
    cols = [c["fieldName"] for c in meta["columns"]]
    f_date = pick(cols, "created_date", "creation_date", "requested_datetime", "date")
    f_lat = pick(cols, "latitude", "lat")
    f_lng = pick(cols, "longitude", "lng", "long")
    f_type = type_field or pick(cols, "complaint_type", "sr_type", "service_name",
                                 "type_of_service_request", "type")
    fields = {"date": f_date, "lat": f_lat, "lng": f_lng, "type": f_type}
    sel = ",".join(x for x in [f_date, f_lat, f_lng, f_type] if x)
    q = (f"https://{domain}/resource/{dataset}.json?$select={sel}"
         f"&$where={where_fn(fields)}&$order={f_date}%20DESC&$limit={PER_CITY_CAP}")
    rows = curl_json(q, timeout=120)
    if not isinstance(rows, list):
        raise RuntimeError(f"Socrata error: {str(rows)[:200]}")
    recs, types = [], set()
    for r in rows:
        try:
            lat, lng = float(r[f_lat]), float(r[f_lng])
        except (TypeError, ValueError, KeyError):
            continue
        d = str(r.get(f_date, ""))[:10]
        t = str(r.get(f_type, "") or "")
        types.add(t)
        recs.append({"city": city, "date": d, "lat": lat, "lng": lng,
                     "original_type": t, "standardized_type": STD_TYPE,
                     "source": source_name})
    return recs, {"dataset": dataset, "endpoint": f"https://{domain}/resource/{dataset}.json",
                  "original_types": sorted(types), "note": note}

def boston():
    """Boston 311 via CKAN (data.boston.gov). Case type 'Rodent Activity'."""
    import re
    pkg = curl_json("https://data.boston.gov/api/3/action/package_show?id=311-service-requests")
    assert pkg.get("success"), f"package_show failed: {str(pkg)[:200]}"
    yearly = []
    for r in pkg["result"]["resources"]:
        m = re.search(r"(20\d{2})", r.get("name") or "")
        if r.get("datastore_active") and m:
            yearly.append((int(m.group(1)), r["id"]))
    assert yearly, "no yearly datastore resources in Boston 311 package"
    rid = max(yearly)[1]
    sql = (f"SELECT open_dt, latitude, longitude, type from \"{rid}\" "
           f"WHERE type ILIKE '%rodent%' ORDER BY open_dt DESC LIMIT {PER_CITY_CAP}")
    url = "https://data.boston.gov/api/3/action/datastore_search_sql?sql=" + \
          subprocess.run(["python3", "-c", "import urllib.parse,sys;print(urllib.parse.quote(sys.argv[1]))", sql],
                         capture_output=True, text=True).stdout.strip()
    resp = curl_json(url, timeout=120)
    assert resp.get("success"), f"datastore_search_sql failed: {str(resp)[:200]}"
    rows = resp["result"]["records"]
    recs, types = [], set()
    for r in rows:
        try:
            lat, lng = float(r["latitude"]), float(r["longitude"])
        except (TypeError, ValueError, KeyError):
            continue
        t = str(r.get("type", "") or "")
        types.add(t)
        recs.append({"city": "Boston", "date": str(r.get("open_dt", ""))[:10],
                     "lat": lat, "lng": lng, "original_type": t,
                     "standardized_type": STD_TYPE, "source": "Boston 311 (data.boston.gov)"})
    return recs, {"dataset": rid, "endpoint": "https://data.boston.gov (CKAN datastore)",
                  "original_types": sorted(types),
                  "note": "Most recent yearly resource file only."}

CITIES = [
    ("New York City", lambda: socrata_city(
        "New York City", "data.cityofnewyork.us", "erm2-nwe9",
        lambda f: f"{f['type']}%20in(%27Rodent%27)", "NYC 311 (data.cityofnewyork.us)",
        "complaint_type = 'Rodent' (sightings, conditions, inspections).")),
    ("Chicago", lambda: socrata_city(
        "Chicago", "data.cityofchicago.org", "97t6-zrhs",
        lambda f: f"{f['type']}%20in(%27Rodent%20Baiting%2FRat%20Complaint%27)",
        "Chicago 311 (data.cityofchicago.org)",
        "Dedicated Rodent Baiting service-request dataset (historical file).")),
    ("San Francisco", lambda: socrata_city(
        "San Francisco", "data.sf.gov", "vw6y-z8j6",
        lambda f: "upper(service_subtype)%20like%20%27%25RODENT%25%27",
        "SF 311 (data.sf.gov)",
        "311 Cases: rodent reports are filed under service_subtype "
        "(*Infestation_Rodent_Insect*), not service_name.",
        type_field="service_subtype")),
    ("Boston", boston),
]

def main():
    all_recs, coverage = [], {"generated_at": datetime.now(timezone.utc).isoformat(),
                              "standardized_type": STD_TYPE, "cities": {}}
    for name, fn in CITIES:
        try:
            recs, info = fn()
            dates = [r["date"] for r in recs if r["date"]]
            coverage["cities"][name] = {
                "status": "ok", "records_with_coords": len(recs),
                "date_min": min(dates) if dates else None,
                "date_max": max(dates) if dates else None, **info}
            all_recs.extend(recs)
            print(f"{name}: {len(recs)} records ({coverage['cities'][name]['date_min']}..{coverage['cities'][name]['date_max']})")
        except Exception as e:
            coverage["cities"][name] = {"status": "failed", "error": str(e)[:300]}
            print(f"{name}: FAILED — {e}")
    all_recs.sort(key=lambda r: r["date"], reverse=True)
    with open(OUT_JSON, "w") as f:
        json.dump(all_recs, f)
    with open(OUT_COV, "w") as f:
        json.dump(coverage, f, indent=1)
    print(f"TOTAL {len(all_recs)} records -> {OUT_JSON}")

if __name__ == "__main__":
    main()
