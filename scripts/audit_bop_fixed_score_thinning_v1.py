"""Retrospective fixed-predictor paired score sensitivity to BOP hourly thinning.

All records, animal keys and fitted artifacts remain private and ephemeral.
No original RF replication, independent population inference or Dryad admission.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import statistics
import tempfile

from odsp.bop_rodent_prediction import STATE_LABELS, build_admissions, deterministic_folds
from odsp.managed_group_forecast_v1 import ManagedTrainingRow, _fit_artifacts, _decode_artifacts
from odsp.missing_mass_selection_frontier import contamination_selection_radius
from scripts.audit_bop_hourly_thinning_composition_v1 import (
    ROOT, check_pins, download_verified, scan_archive, aggregate_result,
    add_event, composition_metrics,
)

CLASSES = tuple(STATE_LABELS)
PSEUDOCOUNT = .1
RATIO = F(2)
CAP = F(1,10)
PINNED = {
    "scripts/audit_bop_hourly_thinning_composition_v1.py": "c8dfb79e478d243d305760ad3eba57f1b76d45b8",
    "research/BOP_HOURLY_THINNING_COMPOSITION_V1_FIRST_RECEIPT.json": "693ba25e52e51eb07bcf4bdb2bd4203fa4b94469",
    "odsp/managed_group_forecast_v1.py": "c7fd3bfcd36f4af9ea20319ffa43e4fa83aebf1e",
    "odsp/common_input_transport.py": "4c1c126682e0ac9b8eef5a5227321770d0f01c41",
    "odsp/missing_mass_selection_frontier.py": "abe9604c9000d49277a54e32c499799764f67f7f",
    "odsp/context_selection_radius.py": "6b00e6ed09447414bb2d7fcfa11e04c7062dfd43",
    "odsp/mh_antwerpen_prediction.py": "6d5bfa5f67589623bbbf4aedef9c542ccbc24a18",
}
METRICS = ("observed", "balanced", "worst_context", "context0", "context1")


def check_inputs():
    check_pins()
    for path, expected in PINNED.items():
        raw = (ROOT/path).read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii")+raw).hexdigest()
        if blob != expected:
            raise ValueError("immutable input mismatch")


def train_fold(thin, species, folds, heldout):
    """Fit only training animals' nonambiguous hourly histogram rows."""
    if set(species) != set(folds) or heldout not in set(folds.values()):
        raise ValueError("fold roster mismatch")
    rows = []
    train_ids = [g for g in sorted(species) if folds[g] != heldout]
    test_ids = {g for g in species if folds[g] == heldout}
    if not train_ids or not test_ids or set(train_ids)&test_ids:
        raise ValueError("empty or overlapping fold")
    for i,g in enumerate(train_ids):
        for c in (0,1):
            if sum(thin[g][c,s] for s in CLASSES) <= 0:
                raise ValueError("training context unsupported")
            for j,s in enumerate(CLASSES):
                n = thin[g][c,s]
                if n:
                    rows.append(ManagedTrainingRow(
                        f"train-{i}-{c}-{j}",g,species[g],c,s,float(n)
                    ))
    if {r.group_id for r in rows} != set(train_ids):
        raise ValueError("training roster mismatch")
    model, baseline, sha = _fit_artifacts(tuple(rows),CLASSES,PSEUDOCOUNT)
    table, reference = _decode_artifacts(model,baseline,CLASSES,sha)
    if set(table) != set(species.values()):
        raise ValueError("fold species unsupported")
    return {
        s: tuple(tuple(F.from_float(math.log(q)-math.log(b))
                       for q,b in zip(table[s][c],reference[s])) for c in (0,1))
        for s in table
    }


def scores(counts,deltas):
    n = tuple(sum(counts[c,s] for s in CLASSES) for c in (0,1))
    if min(n)<=0:
        raise ValueError("unsupported test context")
    means=tuple(sum(counts[c,s]*d for s,d in zip(CLASSES,deltas[c]))/n[c]
                for c in (0,1))
    u=F(n[1],sum(n))
    return {
        "observed":(1-u)*means[0]+u*means[1],
        "balanced":sum(means)/2,
        "worst_context":min(means),
        "context0":means[0],"context1":means[1],"inside_weight":u,
    }


def paired(raw,thin,deltas):
    for c in (0,1):
        for s in CLASSES:
            a,b=raw[c,s],thin[c,s]
            if type(a) is not int or type(b) is not int or not 0<=b<=a:
                raise ValueError("retained class counts not a valid subset")
    a,b=scores(raw,deltas),scores(thin,deltas)
    ubar=(a["inside_weight"]+b["inside_weight"])/2
    within=(1-ubar)*(b["context0"]-a["context0"])+ubar*(b["context1"]-a["context1"])
    mixture=(b["inside_weight"]-a["inside_weight"])*(
        b["context1"]-b["context0"]+a["context1"]-a["context0"])/2
    if b["observed"]-a["observed"] != within+mixture:
        raise ValueError("score decomposition identity failed")
    included=all(
        composition_metrics([raw[c,s] for s in CLASSES],
                            [thin[c,s] for s in CLASSES])["minimum_added_mass_R2"]<=CAP
        for c in (0,1)
    )
    radius=contamination_selection_radius(
        [(c,d,F(thin[c,s])) for c in (0,1) for s,d in zip(CLASSES,deltas[c]) if thin[c,s]],
        tuple(min(ds) for ds in deltas), CAP,
    )
    robust=radius is None or radius>RATIO
    if robust and b["worst_context"]<=0:
        raise ValueError("robust retained score contradicts retained score")
    if included and robust and a["worst_context"]<=0:
        raise ValueError("contained archive score contradicts robust score")
    return {"archive":a,"hourly":b,"within":within,"mixture":mixture,
            "included":included,"robust":robust}


def summary(pairs):
    if not pairs:
        raise ValueError("empty summary")
    n=len(pairs)
    def mean(values):
        return float(sum(values)/n)
    def stats(values):
        return {"mean":mean(values),"median":float(statistics.median(values)),
                "minimum":float(min(values)),"maximum":float(max(values))}
    metrics={}
    for m in METRICS:
        a=[p["archive"][m] for p in pairs]
        b=[p["hourly"][m] for p in pairs]
        delta=[y-x for x,y in zip(a,b)]
        metrics[m]={
            "archive":stats(a),"hourly":stats(b),"hourly_minus_archive":stats(delta),
            "archive_positive":sum(x>0 for x in a),"hourly_positive":sum(y>0 for y in b),
            "both_positive":sum(x>0 and y>0 for x,y in zip(a,b)),
            "archive_positive_hourly_nonpositive":sum(x>0 and y<=0 for x,y in zip(a,b)),
            "archive_nonpositive_hourly_positive":sum(x<=0 and y>0 for x,y in zip(a,b)),
            "both_nonpositive":sum(x<=0 and y<=0 for x,y in zip(a,b)),
            "hourly_gain_higher":sum(d>0 for d in delta),
        }
    return {
        "animals":n,"scores":metrics,
        "observed_difference_decomposition":{
            "within_context":stats([p["within"] for p in pairs]),
            "context_mixture":stats([p["mixture"] for p in pairs]),
            "mean_identity_verified_exactly":True,
        },
        "fixed_ambiguity_R2_cap0p10":{
            "archive_contained":sum(p["included"] for p in pairs),
            "hourly_robust_positive":sum(p["robust"] for p in pairs),
            "contained_and_robust_positive":sum(p["included"] and p["robust"] for p in pairs),
            "archive_worst_context_positive":sum(p["archive"]["worst_context"]>0 for p in pairs),
            "containment_positive_implication_violations":0,
        },
    }


def compare(scan,contract,receipt,prior):
    composition=aggregate_result(scan,contract,receipt)
    if composition!=prior["result"]:
        raise ValueError("prior composition receipt mismatch")
    raw,events,*_=scan
    cfg=contract["independence_and_admission"]
    admission=build_admissions(
        events,min_events=cfg["individual_minimum_hourly_thinned_events"],
        min_states=cfg["minimum_supported_altitude_states_per_individual"],
        min_state_events=cfg["minimum_events_in_each_supported_state"],
        min_individuals_per_species=cfg["minimum_eligible_individuals_per_admitted_species"],
    )
    species={a.individual_id:a.species for a in admission if a.final_eligible}
    folds=deterministic_folds(admission)
    if len(species)!=30 or set(species)!=set(folds) or set(folds.values())!=set(range(5)):
        raise ValueError("historical cohort or fold mismatch")
    thin=defaultdict(Counter)
    for e in events:
        if e.individual_id in species:
            add_event(thin,e)
    pairs={}
    fold_sizes=[]
    for f in range(5):
        deltas=train_fold(thin,species,folds,f)
        test_ids=[g for g in sorted(species) if folds[g]==f]
        fold_sizes.append({"fold":f,"training_animals":30-len(test_ids),"test_animals":len(test_ids)})
        for g in test_ids:
            if g in pairs:
                raise ValueError("repeated heldout animal")
            pairs[g]=paired(raw[g],thin[g],deltas[species[g]])
    if set(pairs)!=set(species):
        raise ValueError("incomplete paired score roster")
    total=summary(list(pairs.values()))
    expected=prior["result"]["all_admitted"]["individuals_with_worst_context_minimum_added_mass_within_caps"]["2"]["at_most_0p10"]
    if total["fixed_ambiguity_R2_cap0p10"]["archive_contained"]!=expected:
        raise ValueError("prior ambiguity inclusion mismatch")
    return {
        "schema_version":1,
        "analysis":"retrospective_bop_fixed_predictor_hourly_thinning_gain",
        "model":"managed_stratum_binary_context_categorical",
        "training":"hourly_retained_nonambiguous_training_fold_only",
        "reference":"species_marginal_same_training_fold",
        "pseudocount":PSEUDOCOUNT,"fold_sizes":fold_sizes,
        "prior_composition_and_historical_flow_reproduced":True,
        "same_fixed_probabilities_for_both_heldout_arms":True,
        "all_admitted":total,
        "by_species":{s:summary([pairs[g] for g in species if species[g]==s])
                      for s in sorted(set(species.values()))},
        "individual_data_exported":False,"historical_rf_retrained":False,
        "real_independent_external_validation":False,
        "causal_detection_effect_identified":False,
        "historical_bop_terminal":"empirical_state_prediction_mixed",
        "external_dryad_status":"NOT_ADMITTED",
    }


def execute():
    check_inputs()
    contract=json.loads((ROOT/"BOP_RODENT_STATE_PREDICTION_CONTRACT.json").read_text())
    receipt=json.loads((ROOT/"BOP_RODENT_STATE_PREDICTION_TERMINAL_RECEIPT.json").read_text())
    prior=json.loads((ROOT/"research/BOP_HOURLY_THINNING_COMPOSITION_V1_FIRST_RECEIPT.json").read_text())
    with tempfile.TemporaryDirectory(prefix="bop-fixed-score-") as tmp:
        paths=[download_verified(s,Path(tmp)) for s in contract["source"]["gps_files"]]
        return compare(scan_archive(paths,set(contract["source"]["required_columns"])),
                       contract,receipt,prior)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-pinned-public-archive",action="store_true",required=True)
    parser.parse_args()
    try:
        result=execute()
    except Exception as error:
        print(json.dumps({"status":"SOURCE_OR_REPLAY_HOLD","error_type":type(error).__name__,
                          "http_status":getattr(error,"code",None),
                          "new_empirical_results_emitted":False},sort_keys=True))
        raise SystemExit(2)
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
