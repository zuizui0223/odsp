"""Known-truth radius, nested inversion and full managed integration checks."""
from collections.abc import Mapping
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import comb, log

import pytest

from odsp.common_input_transport import CLASSES, freeze_common_input_transport
from odsp.identity_checked_transport import freeze_identity_checked_transport
from odsp.context_mix_group_content import ROBUST_IID
from odsp.context_selection_radius import (
    RADIUS_IID, context_selection_radius, simultaneous_radius_bound,
    _maximum_failures, freeze_context_selection_radius, assess_context_selection_radius,
)


@pytest.mark.parametrize("ratio", [F(1), F(3,2), F(2), F(3), F(4)])
def test_radius_matches_all_corner_weights_and_context_mixtures(ratio):
    rows = [(0,2.,1.),(0,-1.,1.),(1,3.,1.),(1,-1.,1.)]
    expected = all(
        min(sum(F(d)*F(w)*m for (c,d,w),m in zip(rows,mults) if c==ctx)
            for ctx in (0,1)) > 0
        for mults in product((F(1),ratio),repeat=len(rows))
    )
    assert (context_selection_radius(rows)>ratio)==expected


def test_zero_ties_infinity_and_subnormal_weights():
    tiny = float.fromhex("0x0.0000000000001p-1022")
    assert context_selection_radius([(0,0.,1.),(1,1.,1.)]) == 0
    assert context_selection_radius([(0,1.,1.),(1,1.,1.)]) is None
    assert context_selection_radius([(0,1.,tiny),(0,-1.,tiny),(1,1.,tiny)]) == 1
    assert context_selection_radius([(0,-1.,1.),(1,1.,1.)]) == 0


@pytest.mark.parametrize("rows", [
    [(0,1.,1.)], [(0,1.,1.),(2,1.,1.)], [(True,1.,1.),(0,1.,1.)],
    [(0,float("nan"),1.),(1,1.,1.)], [(0,1.,0.),(1,1.,1.)],
])
def test_invalid_support_or_weights(rows):
    with pytest.raises(ValueError):
        context_selection_radius(rows)


@pytest.mark.parametrize("n,k", [(0,-1),(28,-1),(29,0),(45,0),(46,1),(89,4),(179,11)])
def test_exact_binomial_cutoff(n,k):
    assert _maximum_failures(n)==k
    def tail(j):
        return sum(F(comb(n,i)*9**(n-i),10**n) for i in range(j+1))
    assert tail(k)<=F(1,20)<tail(k+1)


def test_order_statistic_excludes_tied_finite_boundary_and_retains_infinity():
    b=simultaneous_radius_bound([F(1)]+[F(2)]*45)
    assert b.maximum_nonpositive_groups==1
    assert b.upper_exclusive==2
    assert b.supports_ratio(F(199,100))
    assert not b.supports_ratio(F(2))
    assert simultaneous_radius_bound([None]*29).as_public_dict()["all_finite_ratios_ge_1_supported"]
    assert not simultaneous_radius_bound([F(1)]+[None]*28).nonempty
    with pytest.raises(ValueError,match="insufficient|INSUFFICIENT"):
        simultaneous_radius_bound([None]*28)
    with pytest.raises(ValueError):
        simultaneous_radius_bound([F(-1)]*29)
    with pytest.raises(ValueError):
        b.supports_ratio(F(1,2))


@pytest.mark.parametrize("probs", [
    (F(1,20),F(1,20),F(9,10)),
    (F(1,10),F(3,10),F(3,5)),
    (F(1,100),F(4,100),F(95,100)),
    (F(1,5),F(1,5),F(3,5)),
])
@pytest.mark.parametrize("n", [29,46])
def test_exact_simultaneous_false_support_probability_with_atoms_and_infinity(probs,n):
    # All multinomial samples from the finite law {0,2,+infinity}.
    # Null thresholds begin at 1 or 2, or never begin at a finite ratio.
    f0,f2,_=probs
    null_start=F(1) if f0>=F(1,10) else F(2) if f0+f2>=F(1,10) else None
    false_support=F(0)
    total=F(0)
    for a in range(n+1):
        for b in range(n-a+1):
            c=n-a-b
            mass=comb(n,a)*comb(n-a,b)*probs[0]**a*probs[1]**b*probs[2]**c
            total+=mass
            bound=simultaneous_radius_bound([F(0)]*a+[F(2)]*b+[None]*c)
            # An interval of claimed ratios contains any false statement iff
            # it contains the first finite null threshold.
            if null_start is not None and bound.supports_ratio(null_start):
                false_support+=mass
    assert total==1
    assert false_support<=F(1,20)
    if null_start is not None:
        prob=f0 if null_start==1 else f0+f2
        k=_maximum_failures(n)
        assert false_support==sum(F(comb(n,i))*prob**i*(1-prob)**(n-i) for i in range(k+1))
    else:
        assert false_support==0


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
    return freeze_context_selection_radius(
        checked,stratum=SPECIES,minimum_rows_per_context=2,sampling_assumption=RADIUS_IID,
    )


class Poison(Mapping):
    def __init__(self,keys):
        self.keys_only=tuple(keys)
        self.reads=0
    def __iter__(self): return iter(self.keys_only)
    def __len__(self): return len(self.keys_only)
    def __getitem__(self,key):
        self.reads+=1
        raise AssertionError("premature outcome read")


def test_managed_example_supports_twofold_but_not_threefold():
    checked,labels=fixture()
    policy=freeze(checked)
    assert policy.as_public_dict()["calibration_labels_accessed_by_preflight"] is False
    result=assess_context_selection_radius(policy,labels)
    radius=F(result["upper_exclusive_exact"])
    # Recompute directly from known training counts, independent of radius helper.
    favorable=log((1.5+.1)/(1.5+.4))-log((1.5+.1)/(3+.4))
    adverse=log(.1/(1.5+.4))-log((1.5+.1)/(3+.4))
    assert float(radius)==pytest.approx(8*favorable/(-adverse))
    assert F(2)<radius<F(3)
    assert result["maximum_nonpositive_groups"]==0
    assert result["order_statistic_one_based"]==1
    assert result["status"]=="SIMULTANEOUS_RANGE_SUPPORTED_IF_RADIUS_IID"
    by_ratio={x["ratio_exact"]:x for x in result["diagnostics"]}
    assert by_ratio["2"]["positive_groups"]==29
    assert by_ratio["2"]["inside_simultaneous_support_range"]
    assert by_ratio["3"]["positive_groups"]==0
    assert not by_ratio["3"]["inside_simultaneous_support_range"]
    assert result["validation_labels_accessed"] is False
    assert result["real_dryad_admitted"] is False
    assert "PRIVATE/" not in str(result) and "cal_0_0" not in str(result)


@pytest.mark.parametrize("n,missing,status",[
    (9,False,"HOLD_INSUFFICIENT_GROUPS_FOR_CONTENT"),
    (29,True,"HOLD_INCOMPLETE_CONTEXT_SUPPORT"),
])
def test_structural_hold_before_label_read(n,missing,status):
    checked,labels=fixture(n,missing)
    poison=Poison(labels)
    with pytest.raises(ValueError,match=status):
        assess_context_selection_radius(freeze(checked),poison)
    assert poison.reads==0


def test_wrong_role_and_modified_policy_stop_before_value_access():
    checked,labels=fixture()
    p=freeze(checked)
    poison=Poison([*labels,"val_0_0_0"])
    with pytest.raises(ValueError,match="exact frozen native"):
        assess_context_selection_radius(p,poison)
    assert poison.reads==0
    poison=Poison(labels)
    with pytest.raises(ValueError,match="policy changed"):
        assess_context_selection_radius(replace(p,digest="0"*64),poison)
    assert poison.reads==0
    with pytest.raises(ValueError,match="IID radius"):
        freeze_context_selection_radius(
            checked,stratum=SPECIES,minimum_rows_per_context=2,sampling_assumption=ROBUST_IID,
        )


def test_replay_rejects_changed_forecast_and_reads_each_admitted_label_once():
    checked,labels=fixture()
    p=freeze(checked)
    changed=replace(checked,transport=replace(
        checked.transport,forecast=replace(checked.transport.forecast,model_artifact=b"changed"),
    ))
    poison=Poison(labels)
    with pytest.raises(ValueError):
        assess_context_selection_radius(replace(p,context_plan=replace(p.context_plan,identity_checked=changed)),poison)
    assert poison.reads==0
    read=set()
    class Once(Mapping):
        def __iter__(self): return iter(labels)
        def __len__(self): return len(labels)
        def __getitem__(self,key):
            assert key not in read
            read.add(key)
            return labels[key]
    out=assess_context_selection_radius(p,Once())
    assert read==set(labels)
    assert out["support_range_nonempty"]
