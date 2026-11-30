"""Sharp sign bounds and familywise population-content tests."""
from collections.abc import Mapping
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import comb, log

import pytest

from odsp.common_input_transport import CLASSES, freeze_common_input_transport
from odsp.identity_checked_transport import freeze_identity_checked_transport
from odsp.context_selection_radius import context_selection_radius
from odsp.missing_mass_selection_frontier import (
    BUDGETS, FRONTIER_IID, FAMILY_ALPHA, PER_BUDGET_ALPHA,
    _bounds, _family_failure_cutoff, contamination_selection_radius,
    freeze_missing_mass_frontier, assess_missing_mass_frontier,
)


@pytest.mark.parametrize("cap", [F(0), F(1,20), F(1,10), F(1,4)])
@pytest.mark.parametrize("ratio", [F(1), F(3,2), F(2), F(3)])
def test_exact_corner_sign_matches_reweighting_and_missing_state_extrema(cap,ratio):
    rows=[(0,F(2),F(1)),(0,F(-1),F(1)),(1,F(3),F(1)),(1,F(-1),F(1))]
    state_gains=((-4,-1,2),(-3,-1,3))
    minima=tuple(F(min(s)) for s in state_gains)
    radius=contamination_selection_radius(rows,minima,cap)
    for ctx in (0,1):
        assert minima[ctx]<min(d for c,d,w in rows if c==ctx)  # worst class unobserved
    expected=True
    for multipliers in product((F(1),ratio),repeat=4):
        for eta in (F(0),cap):
            for ctx in (0,1):
                weighted=[(d,w*m) for (c,d,w),m in zip(rows,multipliers) if c==ctx]
                mean=sum(d*w for d,w in weighted)/sum(w for d,w in weighted)
                for missing in state_gains[ctx]:
                    expected &= (1-eta)*mean+eta*missing>0
    assert (radius is None or radius>ratio)==expected


def test_zero_budget_reproduces_existing_selection_radius_and_monotonicity():
    rows=[(0,2.,.3),(0,-1.,.1),(1,3.,.5),(1,-.5,.2)]
    exact=[(c,F.from_float(d),F.from_float(w)) for c,d,w in rows]
    minima=(F(-4),F(-3))
    radii=[contamination_selection_radius(exact,minima,e) for e in BUDGETS]
    assert radii[0]==context_selection_radius(rows)
    assert radii[0]>=radii[1]>=radii[2]


def test_entirely_positive_observed_rows_can_lose_robustness_from_unseen_class():
    rows=[(0,F(1),F(1)),(1,F(1),F(1))]
    assert contamination_selection_radius(rows,(F(-9),F(-9)),F(0)) is None
    assert contamination_selection_radius(rows,(F(-9),F(-9)),F(1,10))==0
    assert contamination_selection_radius(rows,(F(-9),F(-9)),F(1,20)) is None


@pytest.mark.parametrize("n", [0,29,38,39,46,80,100,179])
def test_familywise_cutoff_against_direct_exact_tail(n):
    k=_family_failure_cutoff(n)
    def tail(j):
        return sum(F(comb(n,i)*9**(n-i),10**n) for i in range(j+1))
    assert tail(k)<=PER_BUDGET_ALPHA<tail(k+1)
    assert 3*tail(k)<=FAMILY_ALPHA
    assert (k>=0)==(n>=39)


def test_exclusive_rectangles_and_ties():
    bounds=_bounds([(F(3),F(2),F(1))]*39)
    assert [b.upper_exclusive for b in bounds]==[3,2,1]
    assert bounds[0].supports_ratio(F(2))
    assert not bounds[1].supports_ratio(F(2))
    assert not bounds[2].nonempty
    assert _bounds([(None,None,None)]*39)[2].nonempty
    with pytest.raises(ValueError,match="INSUFFICIENT"):
        _bounds([(None,None,None)]*38)
    with pytest.raises(ValueError,match="nonincreasing"):
        _bounds([(F(1),F(2),F(3))]*39)


@pytest.mark.parametrize("rows,minima,cap", [
    ([(0,F(1),F(1))],(F(-1),F(-1)),F(0)),
    ([(0,F(-2),F(1)),(1,F(1),F(1))],(F(-1),F(-1)),F(0)),
    ([(0,F(1),F(0)),(1,F(1),F(1))],(F(-1),F(-1)),F(0)),
    ([(0,F(1),F(1)),(1,F(1),F(1))],(F(-1),F(-1)),F(1)),
])
def test_invalid_ambiguity_set_refused(rows,minima,cap):
    with pytest.raises(ValueError):
        contamination_selection_radius(rows,minima,cap)


SPECIES="Circus pygargus"


def fixture(n=29, missing=False):
    train=[]
    for g in range(3):
        for ctx in (0,1):
            for j in range(4):
                train.append({
                    "row_id":f"t{g}_{ctx}_{j}",
                    "individual-local-identifier":f"t{g}",
                    "individual-taxon-canonical-name":SPECIES,
                    "timestamp":"2025-06-08T11:00:00Z" if ctx else "2025-06-08T23:00:00Z",
                    "location-long":4.35,"height-above-msl":10. if ctx else 750.,
                })
    cal,val,labels=[],[],{}
    for role,ng,rows in (("cal",n,cal),("val",1,val)):
        for g in range(ng):
            for ctx in (0,1):
                if missing and role=="cal" and g==0 and ctx==0:
                    continue
                for favorable in (True,False):
                    rid=f"{role}_{g}_{ctx}_{int(favorable)}"
                    rows.append({
                        "row_id":rid,"individual.global.identifier":f"{role}_{g}",
                        "individual.taxon.canonical.name":SPECIES,
                        "timestamp":"2025-06-08T11:00:00Z" if ctx else "2025-06-08T23:00:00Z",
                        "location.long.rnd":4.3,"weight":8. if favorable else 1.,
                    })
                    if role=="cal":
                        labels[rid]=CLASSES[0] if bool(ctx)==favorable else CLASSES[-1]
    transport=freeze_common_input_transport(
        training_BOP_rows=train,calibration_Dryad_features=cal,
        validation_Dryad_features=val,evidence_role="known_truth_synthetic_only",
    )
    model=transport.forecast
    meta={}
    for role,rows in (("training",model.training_rows),
                      ("calibration",model.plan.calibration_rows),("validation",model.plan.validation_rows)):
        meta[role]=[
            {"group_id":g,"entity_key":f"PRIVATE/{role}/{g}","stratum":SPECIES,
             "source":"BOP" if role=="training" else "DRYAD","study_cluster":role}
            for g in sorted({r.group_id for r in rows})
        ]
    checked=freeze_identity_checked_transport(
        transport,training_metadata=meta["training"],
        calibration_metadata=meta["calibration"],validation_metadata=meta["validation"],
        evidence_role="known_truth_synthetic_only",
    )
    return checked,labels



def freeze(checked):
    return freeze_missing_mass_frontier(
        checked,stratum=SPECIES,minimum_rows_per_context=2,sampling_assumption=FRONTIER_IID,
    )


class Poison(Mapping):
    def __init__(self, keys):
        self.keys_only=tuple(keys)
        self.reads=0
    def __iter__(self): return iter(self.keys_only)
    def __len__(self): return len(self.keys_only)
    def __getitem__(self,key):
        self.reads+=1
        raise AssertionError("premature outcome read")


def test_full_managed_frontier_and_class_domain_floors():
    checked,labels=fixture(n=39)
    p=freeze(checked)
    assert p.as_public_dict()["status"]=="COUNT_AND_CONTEXT_FEASIBLE_ONLY"
    result=assess_missing_mass_frontier(p,labels)
    favorable=log(1.6/1.9)-log(1.6/3.4)
    adverse=log(.1/1.9)-log(1.6/3.4)
    assert result["class_domain_minimum_log_gain_by_context"]==pytest.approx([adverse,adverse])
    assert result["status"]=="SIMULTANEOUS_REGION_SUPPORTED_IF_JOINT_IID"
    assert result["validation_labels_accessed"] is False
    assert result["real_dryad_admitted"] is False
    for cap,b in zip(BUDGETS,result["support_rectangles"]):
        radius=F(b["upper_exclusive_exact"])
        assert float(radius)==pytest.approx(8*((1-float(cap))*favorable+float(cap)*adverse)/-adverse)
        assert b["maximum_nonpositive_groups"]==0
        assert b["diagnostic_positive_groups_at_ratio_one"]==39
    assert "PRIVATE/" not in str(result) and "cal_0_0" not in str(result)


def test_all_class_floors_even_if_every_observed_label_favorable():
    checked,labels=fixture(n=39)
    labels={k: CLASSES[0] if k.split("_")[2]=="1" else CLASSES[-1] for k in labels}
    report=assess_missing_mass_frontier(freeze(checked),labels)
    assert all(x<0 for x in report["class_domain_minimum_log_gain_by_context"])
    assert all(x["all_finite_ratios_ge_1_supported"] for x in report["support_rectangles"])


@pytest.mark.parametrize("n,missing,status",[
    (38,False,"HOLD_INSUFFICIENT_GROUPS_FOR_FAMILYWISE_CONTENT"),
    (39,True,"HOLD_INCOMPLETE_CONTEXT_SUPPORT"),
])
def test_structural_holds_before_labels(n,missing,status):
    checked,labels=fixture(n,missing)
    poison=Poison(labels)
    with pytest.raises(ValueError,match=status):
        assess_missing_mass_frontier(freeze(checked),poison)
    assert poison.reads==0


def test_modified_policy_wrong_roles_and_single_snapshot():
    checked,labels=fixture(39)
    p=freeze(checked)
    poison=Poison(labels)
    with pytest.raises(ValueError,match="policy changed"):
        assess_missing_mass_frontier(replace(p,minima=(F(-1),F(-1))),poison)
    assert poison.reads==0
    poison=Poison([*labels,"val_0_0_0"])
    with pytest.raises(ValueError,match="exact frozen native"):
        assess_missing_mass_frontier(p,poison)
    assert poison.reads==0
    read=set()
    class Once(Mapping):
        def __iter__(self): return iter(labels)
        def __len__(self): return len(labels)
        def __getitem__(self,key):
            assert key not in read
            read.add(key)
            return labels[key]
    assert assess_missing_mass_frontier(p,Once())["support_rectangles"][0]["support_range_nonempty"]
    assert read==set(labels)
