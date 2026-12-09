"""Source-free score, fit, decomposition and strict sensitivity tests."""
from collections import Counter
from fractions import Fraction as F
import json
import math

import pytest

from odsp.managed_group_forecast_v1 import ManagedTrainingRow, _fit_artifacts, _decode_artifacts
from scripts.audit_bop_fixed_score_thinning_v1 import (
    CLASSES, check_inputs, paired, scores, summary, train_fold,
)


def hist(a,b):
    return Counter({(c,s):n for c,ns in enumerate((a,b)) for s,n in zip(CLASSES,ns) if n})


def test_pins():
    check_inputs()


def test_compressed_fit_agrees_with_expanded_rows_and_excludes_heldout():
    sp={g:"species" for g in ("PRIVATE-a","PRIVATE-b","PRIVATE-c")}
    folds={"PRIVATE-a":0,"PRIVATE-b":1,"PRIVATE-c":2}
    thin={
        "PRIVATE-a":hist((1,2,0,0),(1,0,3,0)),
        "PRIVATE-b":hist((3,0,1,0),(0,1,0,1)),
        "PRIVATE-c":hist((0,2,0,1),(1,0,0,2)),
    }
    compressed=train_fold(thin,sp,folds,0)
    rows=[]
    for g in ("PRIVATE-b","PRIVATE-c"):
        for (c,s),n in sorted(thin[g].items()):
            for _ in range(n):
                rows.append(ManagedTrainingRow(str(len(rows)),g,sp[g],c,s,1.0))
    m,b,h=_fit_artifacts(tuple(rows),CLASSES,.1)
    table,reference=_decode_artifacts(m,b,CLASSES,h)
    for c in (0,1):
        expected=[math.log(q)-math.log(r) for q,r in zip(table["species"][c],reference["species"])]
        assert [float(x) for x in compressed["species"][c]]==pytest.approx(expected,abs=1e-14)
    thin["PRIVATE-a"]=hist((100,0,0,0),(0,100,0,0))
    assert train_fold(thin,sp,folds,0)==compressed


def test_score_and_exact_decomposition_for_mixture_only():
    a=hist((9,0,0,0),(1,0,0,0))
    b=hist((1,0,0,0),(1,0,0,0))
    d=((F(-1),F(0),F(0),F(0)),(F(1),F(0),F(0),F(0)))
    p=paired(a,b,d)
    assert p["archive"]["observed"]==F(-4,5)
    assert p["hourly"]["observed"]==0
    assert p["within"]==0
    assert p["mixture"]==F(4,5)
    assert p["included"]
    assert not p["robust"]


def test_within_only_decomposition_and_sign_flip():
    a=hist((9,1,0,0),(9,1,0,0))
    b=hist((1,1,0,0),(1,1,0,0))
    d=((F(1),F(-2),F(0),F(0)),)*2
    p=paired(a,b,d)
    assert p["archive"]["observed"]==F(7,10)
    assert p["hourly"]["observed"]==F(-1,2)
    assert p["within"]==F(-6,5)
    assert p["mixture"]==0
    out=summary([p])
    assert out["scores"]["observed"]["archive_positive_hourly_nonpositive"]==1
    assert out["scores"]["observed"]["hourly_positive"]==0


def test_both_components_and_exact_identity():
    a=hist((8,2,0,0),(1,9,0,0))
    b=hist((2,2,0,0),(1,1,0,0))
    d=((F(2),F(-1),F(0),F(0)),(F(-1),F(3),F(0),F(0)))
    p=paired(a,b,d)
    assert p["within"]!=0 and p["mixture"]!=0
    assert p["within"]+p["mixture"]==p["hourly"]["observed"]-p["archive"]["observed"]


def test_containment_and_robust_positive():
    d=((F(1),F(-1),F(0),F(0)),)*2
    p=paired(hist((9,1,0,0),(9,1,0,0)),hist((8,1,0,0),(8,1,0,0)),d)
    assert p["included"] and p["robust"]
    assert p["archive"]["worst_context"]>0
    out=summary([p])
    assert out["fixed_ambiguity_R2_cap0p10"]["contained_and_robust_positive"]==1
    assert out["fixed_ambiguity_R2_cap0p10"]["containment_positive_implication_violations"]==0


def test_unobserved_bad_class_and_exact_zero_exclude_certificate():
    d=((F(1),F(-9),F(0),F(0)),)*2
    p=paired(hist((9,1,0,0),(9,1,0,0)),hist((1,0,0,0),(1,0,0,0)),d)
    assert p["included"] and not p["robust"]
    assert p["archive"]["worst_context"]==0


@pytest.mark.parametrize("a,b", [
    (hist((1,0,0,0),(1,0,0,0)),hist((2,0,0,0),(1,0,0,0))),
    (hist((1,0,0,0),(1,0,0,0)),hist((0,0,0,0),(1,0,0,0))),
])
def test_bad_subset_or_missing_context_stops(a,b):
    d=((F(1),F(-1),F(0),F(0)),)*2
    with pytest.raises(ValueError):
        paired(a,b,d)


def test_empty_or_invalid_fold_stops():
    with pytest.raises(ValueError):
        train_fold({},{"a":"x"},{"a":0},0)
    with pytest.raises(ValueError):
        train_fold({},{"a":"x"},{"b":0},0)


def test_aggregate_transitions_conserve_count_and_are_json_safe():
    d=((F(1),F(-1),F(0),F(0)),)*2
    pairs=[paired(hist((9,1,0,0),(9,1,0,0)),hist((1,1,0,0),(1,1,0,0)),d),
           paired(hist((1,9,0,0),(1,9,0,0)),hist((1,1,0,0),(1,1,0,0)),d)]
    out=summary(pairs)
    for m in out["scores"].values():
        assert sum(m[k] for k in ("both_positive","both_nonpositive",
                   "archive_positive_hourly_nonpositive","archive_nonpositive_hourly_positive"))==2
    assert "PRIVATE" not in json.dumps(out,allow_nan=False)
