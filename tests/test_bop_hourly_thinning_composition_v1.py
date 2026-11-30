"""Exact composition reconstruction checks, no provider access."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
from itertools import product
import json
from types import SimpleNamespace

import pytest

from odsp.bop_rodent_prediction import BOPEvent, STATE_LABELS
from scripts.audit_bop_hourly_thinning_composition_v1 import (
    check_pins, composition_metrics, context, _count_summary, verify_flow,
    reproduce_flow,
)
from odsp.common_input_transport import _solar_clock_context


def test_pinned_sources():
    check_pins()


def test_known_reconstruction_and_absent_state():
    r=composition_metrics([60,30,10,0],[6,4,0,0])
    assert r["deletion_mass"]==F(9,10)
    assert r["total_variation"]==F(1,10)
    assert r["minimum_added_mass_R1"]==F(1,4)
    assert r["minimum_added_mass_R2"]==r["minimum_added_mass_R3"]==F(1,10)
    assert r["absent_class_mass"]==F(1,10)


def test_large_deletion_does_not_imply_composition_shift():
    r=composition_metrics([900,100,0,0],[9,1,0,0])
    assert r["deletion_mass"]==F(99,100)
    assert all(r[k]==0 for k in r if k!="deletion_mass")


@pytest.mark.parametrize("ratio",[1,2,3])
@pytest.mark.parametrize("raw,thin",[
    ([6,3,1,0],[1,2,0,0]),
    ([4,4,2,0],[2,1,0,0]),
    ([6,4,0,0],[2,2,0,0]),
])
def test_independent_submass_feasibility_integer_grid(ratio,raw,thin):
    # Independently enumerate feasible retained submasses on a sufficiently
    # fine rational grid (units 1/120 for these fixtures). Formula optima
    # are representable on this grid. Check positivity and pairwise ratios.
    denominator=120
    p=[F(x,sum(raw)) for x in raw]
    q=[F(x,sum(thin)) for x in thin]
    best=0
    for u,v in product(range(int(p[0]*denominator)+1),range(int(p[1]*denominator)+1)):
        if not u or not v:
            continue
        if F(u)/q[0]<=ratio*F(v)/q[1] and F(v)/q[1]<=ratio*F(u)/q[0]:
            best=max(best,u+v)
    expected=1-F(best,denominator)
    assert composition_metrics(raw,thin)[f"minimum_added_mass_R{ratio}"]==expected


@pytest.mark.parametrize("raw,thin",[
    ([0,0,0,0],[0,0,0,0]),([1,0,0,0],[0,0,0,0]),
    ([1,0,0,0],[2,0,0,0]),([1,2,3],[1,1,1]),
    ([1,-1,0,0],[1,0,0,0]),([True,2,0,0],[1,1,0,0]),
])
def test_invalid_counts_fail(raw,thin):
    with pytest.raises(ValueError):
        composition_metrics(raw,thin)


@pytest.mark.parametrize("hour,minute,second,lon",[
    (6,0,0,0.),(6,0,12,0.),(6,0,13,0.),(18,0,0,0.),
    (12,0,0,4.3),(0,0,0,4.3),(23,59,59,-179.),
])
def test_context_matches_existing_projection(hour,minute,second,lon):
    d=datetime(2021,6,1,hour,minute,second,tzinfo=timezone.utc)
    event=SimpleNamespace(timestamp_utc=d,longitude=lon)
    try:
        expected=_solar_clock_context(d.isoformat(),lon,rounded=False)
    except ValueError:
        expected=None
    assert context(event)==expected


def test_aggregate_incomplete_roster_and_no_identifiers():
    raw=defaultdict(Counter)
    thin=defaultdict(Counter)
    ids=("PRIVATE-a","PRIVATE-b")
    s0,s1,*_=STATE_LABELS
    raw[ids[0]].update({(0,s0):10,(1,s0):8,(1,s1):2,(None,s1):1})
    thin[ids[0]].update({(0,s0):1,(1,s0):1,(None,s1):1})
    raw[ids[1]].update({(0,s0):10,(1,s1):1})
    thin[ids[1]].update({(0,s0):1})
    out=_count_summary(ids,raw,thin)
    assert out["historical_admitted_individuals"]==2
    assert out["both_contexts_supported_individuals"]==1
    assert out["incomplete_individuals"]==1
    assert out["archived_admissible_counts"]["total"]==32
    assert out["hourly_retained_counts"]["total"]==4
    assert out["unsupported_individual_context_counts"]=={"0":0,"1":1}
    assert out["equal_animal_worst_context_summaries"]["minimum_added_mass_R2"]["median"]==.2
    assert "PRIVATE" not in json.dumps(out)


def test_replay_mismatch_refuses_output():
    with pytest.raises(ValueError,match="historical data-flow"):
        verify_flow({"eligible_individual_count":29},{"eligible_individual_count":30})


def test_first_archive_aggregate_receipt_replay_without_download():
    from pathlib import Path
    from scripts.audit_bop_hourly_thinning_composition_v1 import ROOT
    receipt=json.loads((ROOT/"research/BOP_HOURLY_THINNING_COMPOSITION_V1_FIRST_RECEIPT.json").read_text())
    historical=json.loads((ROOT/"BOP_RODENT_STATE_PREDICTION_TERMINAL_RECEIPT.json").read_text())
    assert receipt["workflow_run_id"]==46390266904
    assert receipt["source_job_id"]==141750856200
    assert receipt["artifact_id"]==15363965112
    assert receipt["artifact_zip_digest_reported_by_github"]=="sha256:fc6ca05c68e3b52493bc851536fe60eb21e5a2e38335174a1954f2cf525cad6a"
    assert receipt["independent_zip_byte_verification_performed"] is False
    r=receipt["result"]
    assert r["historical_data_flow_reproduced"]==historical["data_flow"]
    a=r["all_admitted"]
    assert a["historical_admitted_individuals"]==a["both_contexts_supported_individuals"]==30
    assert a["incomplete_individuals"]==0
    assert a["archived_admissible_counts"]["total"]==1972311
    assert a["hourly_retained_counts"]["total"]==154655
    caps=a["individuals_with_worst_context_minimum_added_mass_within_caps"]
    assert [caps[str(i)]["at_most_0p05"] for i in (1,2,3)]==[1,10,16]
    assert [caps[str(i)]["at_most_0p10"] for i in (1,2,3)]==[2,11,16]
    summary=a["equal_animal_worst_context_summaries"]
    assert [summary[f"minimum_added_mass_R{i}"]["median"] for i in (1,2,3)]==pytest.approx(
        [.4571465432720361,.29547367924112555,.021117533872848565])
    species=r["by_species"]
    assert sorted(x["historical_admitted_individuals"] for x in species.values())==[5,8,8,9]
    for arm in ("archived_admissible_counts","hourly_retained_counts"):
        assert sum(x[arm]["total"] for x in species.values())==a[arm]["total"]
        for ctx,n in a[arm]["by_context"].items():
            assert sum(x[arm]["by_context"][ctx] for x in species.values())==n
    for i in (1,2,3):
        for cap in ("at_most_0p05","at_most_0p10"):
            assert sum(x["individuals_with_worst_context_minimum_added_mass_within_caps"][str(i)][cap]
                       for x in species.values())==caps[str(i)][cap]
    assert [species[s]["individuals_with_worst_context_minimum_added_mass_within_caps"]["2"]["at_most_0p10"]
            for s in ("Buteo buteo","Circus aeruginosus","Circus cyaneus","Circus pygargus")]==[0,3,8,0]
    assert r["individual_data_exported"] is False
    assert r["actual_missing_fix_probability_estimated"] is False
    assert r["new_model_or_gain_test_performed"] is False
    assert r["external_dryad_status"]=="NOT_ADMITTED"
    assert r["historical_bop_terminal"]=="empirical_state_prediction_mixed"
