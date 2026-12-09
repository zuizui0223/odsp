"""Retrospective aggregate-only audit of BOP v3 archived hourly thinning.

No model refit, individual-level export, biological independence or actual
missed-fix inference. Only the historically accessed, checksum-pinned archive.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import tempfile

from odsp.bop_rodent_prediction import (
    STATE_LABELS, admitted_species, build_admissions, parse_admissible_bop_row,
)
from odsp.common_input_transport import CLOCK_BOUNDARY_MARGIN_HOURS

ROOT = Path(__file__).resolve().parents[1]
PINNED = {
    "BOP_RODENT_STATE_PREDICTION_CONTRACT.json": "573a4db3f9100029d9c2d7bcdccb846a709f51cf",
    "BOP_RODENT_STATE_PREDICTION_TERMINAL_RECEIPT.json": "3da6937a410ae73d0976cd1b80334d69685ea006",
    "odsp/bop_rodent_prediction.py": "7bbf76da595c7996a7deac6da6e939ab6f593b58",
}
RATIOS = (1, 2, 3)
SOURCE_URL = "https://zenodo.org/records/10055071/files/"
METRICS = ("deletion_mass", "total_variation", "minimum_added_mass_R1",
           "minimum_added_mass_R2", "minimum_added_mass_R3", "absent_class_mass")


def check_pins(root=ROOT):
    for name, expected in PINNED.items():
        data = (root / name).read_bytes()
        actual = hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()
        if actual != expected:
            raise ValueError(f"pinned input changed: {name}")


def composition_metrics(raw_counts, thinned_counts):
    """Exact class-mass reconstruction for an actual retained subset."""
    a, b = tuple(raw_counts), tuple(thinned_counts)
    if len(a) != len(STATE_LABELS) or len(b) != len(a):
        raise ValueError("exact four-state count vectors required")
    if any(type(x) is not int or x < 0 for x in a + b):
        raise ValueError("nonnegative integer counts required")
    if any(y > x for x, y in zip(a, b)):
        raise ValueError("thinned count is not a subset")
    if not sum(a) or not sum(b):
        raise ValueError("unsupported observed context")
    p = tuple(F(x, sum(a)) for x in a)
    q = tuple(F(x, sum(b)) for x in b)
    s = min(x / y for x, y in zip(p, q) if y)
    deletion = 1 - F(sum(b), sum(a))
    missing = sum((x for x, y in zip(p, q) if not y), F(0))
    result = {
        "deletion_mass": deletion,
        "total_variation": sum(abs(x - y) for x, y in zip(p, q)) / 2,
        "absent_class_mass": missing,
    }
    for ratio in RATIOS:
        e = 1 - sum(min(x, ratio * s * y) for x, y in zip(p, q))
        result[f"minimum_added_mass_R{ratio}"] = e
    e1, e2, e3 = (result[f"minimum_added_mass_R{r}"] for r in RATIOS)
    if not 0 <= missing <= e3 <= e2 <= e1 <= deletion <= 1:
        raise ValueError("subset ambiguity bound violated")
    if result["total_variation"] > e1:
        raise ValueError("total variation bound violated")
    return result


def context(event):
    """Same binary mean-solar-clock geometry and boundary guard as common input."""
    dt = event.timestamp_utc
    utc = dt.hour + dt.minute / 60 + dt.second / 3600 + dt.microsecond / 3.6e9
    local = (utc + event.longitude / 15) % 24
    distance = min(min(abs(local-b), 24-abs(local-b)) for b in (6.,18.))
    if distance <= CLOCK_BOUNDARY_MARGIN_HOURS + 1e-12:
        return None
    return int(6 < local < 18)


def add_event(counts, event):
    counts[event.individual_id][context(event), event.altitude_state] += 1


def scan_archive(paths, required):
    """Private in-memory individual histograms and original hourly selection."""
    chosen = {}
    raw = defaultdict(Counter)
    species = {}
    failures = Counter()
    n_raw = n_admissible = 0
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = reader.fieldnames or ()
            if len(set(columns)) != len(columns) or not required.issubset(columns):
                raise ValueError("source required columns absent or duplicate")
            for row in reader:
                n_raw += 1
                event, reason = parse_admissible_bop_row(row, source_file=path.name)
                if event is None:
                    failures[reason or "unknown_filter_failure"] += 1
                    continue
                n_admissible += 1
                if species.setdefault(event.individual_id, event.species) != event.species:
                    raise ValueError("one source animal ID maps to multiple taxa")
                add_event(raw, event)
                key = (event.individual_id, int(event.timestamp_utc.timestamp() // 3600))
                if key not in chosen or event.timestamp_utc < chosen[key].timestamp_utc:
                    chosen[key] = event
    if n_raw != n_admissible + sum(failures.values()):
        raise ValueError("archive count conservation failed")
    thinned = tuple(sorted(chosen.values(), key=lambda e: (e.individual_id, e.timestamp_utc)))
    return raw, thinned, n_raw, n_admissible, failures


def reproduce_flow(scan, cfg):
    raw, thinned, n_raw, n_admissible, failures = scan
    admissions = build_admissions(
        thinned,
        min_events=cfg["individual_minimum_hourly_thinned_events"],
        min_states=cfg["minimum_supported_altitude_states_per_individual"],
        min_state_events=cfg["minimum_events_in_each_supported_state"],
        min_individuals_per_species=cfg["minimum_eligible_individuals_per_admitted_species"],
    )
    ids = {a.individual_id: a.species for a in admissions if a.final_eligible}
    species = admitted_species(admissions)
    states = Counter(e.altitude_state for e in thinned)
    flow = {
        "raw_row_count": n_raw,
        "admissible_before_thinning": n_admissible,
        "hourly_thinned_event_count": len(thinned),
        "eligible_event_count": sum(e.individual_id in ids for e in thinned),
        "filter_failures": dict(sorted(failures.items())),
        "all_thinned_state_counts": {s: states[s] for s in STATE_LABELS},
        "individual_count_before_admission": len(admissions),
        "eligible_individual_count": len(ids),
        "admitted_species": list(species),
        "admitted_species_count": len(species),
    }
    return flow, ids


def verify_flow(actual, historical):
    if actual != historical:
        raise ValueError("historical data-flow receipt mismatch; no new results emitted")


def _count_summary(ids, raw, thin):
    a, b = Counter(), Counter()
    complete = []
    unsupported = Counter()
    for g in ids:
        ca, cb = raw[g], thin[g]
        if any(n > ca[k] for k,n in cb.items()):
            raise ValueError("retained context/state counts are not a subset")
        a.update(ca)
        b.update(cb)
        cell_metrics = []
        for c in (0,1):
            x = [ca[c,s] for s in STATE_LABELS]
            y = [cb[c,s] for s in STATE_LABELS]
            if not sum(x) or not sum(y):
                unsupported[str(c)] += 1
            else:
                cell_metrics.append(composition_metrics(x,y))
        if len(cell_metrics)==2:
            complete.append({m:max(z[m] for z in cell_metrics) for m in METRICS})
    summaries={}
    for m in METRICS:
        v = [x[m] for x in complete]
        summaries[m] = (
            {"minimum":float(min(v)), "median":float(statistics.median(v)),
             "maximum":float(max(v)), "mean":float(sum(v)/len(v))}
            if v else None
        )
    cap_counts = {
        str(r): {
            "at_most_0p05":sum(x[f"minimum_added_mass_R{r}"]<=F(1,20) for x in complete),
            "at_most_0p10":sum(x[f"minimum_added_mass_R{r}"]<=F(1,10) for x in complete),
        } for r in RATIOS
    }
    return {
        "historical_admitted_individuals":len(ids),
        "both_contexts_supported_individuals":len(complete),
        "incomplete_individuals":len(ids)-len(complete),
        "unsupported_individual_context_counts":{str(c):unsupported[str(c)] for c in (0,1)},
        "archived_admissible_counts": {
            "total":sum(a.values()),
            "by_context":{k:sum(a[c,s] for s in STATE_LABELS) for k,c in
                          (("outside_window",0),("inside_window",1),("ambiguous",None))},
        },
        "hourly_retained_counts": {
            "total":sum(b.values()),
            "by_context":{k:sum(b[c,s] for s in STATE_LABELS) for k,c in
                          (("outside_window",0),("inside_window",1),("ambiguous",None))},
        },
        "equal_animal_worst_context_summaries":summaries,
        "individuals_with_worst_context_minimum_added_mass_within_caps":cap_counts,
        "cap_count_denominator_complete_individuals":len(complete),
        "cap_count_denominator_all_historical_individuals":len(ids),
    }


def aggregate_result(scan, contract, receipt):
    flow, ids = reproduce_flow(scan, contract["independence_and_admission"])
    verify_flow(flow, receipt["data_flow"])
    raw, thinned, *_ = scan
    thin = defaultdict(Counter)
    for event in thinned:
        if event.individual_id in ids:
            add_event(thin,event)
    return {
        "schema_version":1,
        "analysis":"retrospective_archived_hourly_thinning_class_composition",
        "historical_data_flow_reproduced":flow,
        "context":"binary_mean_solar_clock_06_18_excluding_12_second_boundaries",
        "ratios":list(RATIOS),
        "all_admitted":_count_summary(tuple(ids),raw,thin),
        "by_species":{s:_count_summary(tuple(g for g,v in ids.items() if v==s),raw,thin)
                      for s in sorted(set(ids.values()))},
        "actual_missing_fix_probability_estimated":False,
        "new_model_or_gain_test_performed":False,
        "true_selection_ratio_identified":False,
        "individual_data_exported":False,
        "historical_bop_terminal":"empirical_state_prediction_mixed",
        "external_dryad_status":"NOT_ADMITTED",
    }


def download_verified(spec, directory):
    from urllib.request import Request, urlopen
    name = spec["name"]
    if name not in tuple(f"BOP_RODENT-gps-{year}.csv.gz" for year in (2020,2021,2022)):
        raise ValueError("unexpected archived filename")
    path = directory / name
    req = Request(SOURCE_URL+name,headers={"User-Agent":"odsp-archived-composition-audit/1"})
    md5=hashlib.md5()
    size=0
    with urlopen(req,timeout=180) as response, path.open("wb") as out:
        for chunk in iter(lambda:response.read(1024*1024),b""):
            size+=len(chunk)
            if size>200_000_000:
                raise ValueError("archive byte limit exceeded")
            md5.update(chunk)
            out.write(chunk)
    if md5.hexdigest()!=spec["md5"]:
        raise ValueError("source compressed MD5 mismatch")
    return path


def execute():
    check_pins()
    contract=json.loads((ROOT/"BOP_RODENT_STATE_PREDICTION_CONTRACT.json").read_text())
    receipt=json.loads((ROOT/"BOP_RODENT_STATE_PREDICTION_TERMINAL_RECEIPT.json").read_text())
    with tempfile.TemporaryDirectory(prefix="bop-archive-composition-") as tmp:
        paths=[download_verified(s,Path(tmp)) for s in contract["source"]["gps_files"]]
        scan=scan_archive(paths,set(contract["source"]["required_columns"]))
        return aggregate_result(scan,contract,receipt)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-pinned-public-archive",action="store_true",required=True)
    args=parser.parse_args()
    try:
        result=execute()
    except Exception as error:
        # No source row contents or IDs in error logs.
        print(json.dumps({"status":"SOURCE_OR_REPLAY_HOLD","error_type":type(error).__name__,
                          "http_status":getattr(error,"code",None),
                          "new_empirical_results_emitted":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
