"""Joint observed selection and missing-state mass sensitivity, synthetic only.

The ambiguity set mixes a normalized reweighted empirical context distribution
with arbitrary contamination over the existing modeled classes. It does not
identify the missing mass or recover new classes/covariates/contexts.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import math

from .context_mix_group_content import (
    ROBUST_IID, FrozenContextMixContentPlan, freeze_context_mix_content,
)
from .context_selection_radius import Radius, SelectionRadiusBound, _above, _radius_key
from .group_gain_content import _binomial_lower_tail
from .managed_group_forecast_v1 import _decode_artifacts

BUDGETS = (F(0), F(1, 20), F(1, 10))
CONTENT = F(9, 10)
FAMILY_ALPHA = F(1, 20)
PER_BUDGET_ALPHA = FAMILY_ALPHA / len(BUDGETS)
FRONTIER_IID = "iid_joint_missing_mass_selection_radius_vectors_under_fixed_protocol"


def contamination_selection_radius(rows, minima: tuple[F, F], cap: F) -> Radius:
    """Exact sign radius for rational (context, binary log delta, weight) rows.

    The minima must bound the whole modeled class domain, not just observed
    labels. All context mixing and within-context ratios <=R are allowed.
    """
    if not isinstance(cap, F) or not 0 <= cap < 1:
        raise ValueError("missing mass cap must be an exact fraction in [0,1)")
    if len(minima) != 2 or any(not isinstance(a, F) for a in minima):
        raise ValueError("two exact class-domain minima required")
    p = [F(0), F(0)]
    n = [F(0), F(0)]
    support = [0, 0]
    for c, d, w in rows:
        if (
            type(c) is not int or c not in (0, 1)
            or not isinstance(d, F) or not isinstance(w, F) or w <= 0
            or d < minima[c]
        ):
            raise ValueError("invalid context, exact log gain, weight or class-domain floor")
        support[c] += 1
        term = w * ((1 - cap) * d + cap * minima[c])
        if term > 0:
            p[c] += term
        else:
            n[c] -= term
    if not all(support):
        raise ValueError("both contexts must have observed support")
    radii = [pp / nn if nn else (None if pp else F(0)) for pp, nn in zip(p, n)]
    return min(radii, key=_radius_key)


def _family_failure_cutoff(n: int) -> int:
    """Fixed n exact binomial cutoff after dividing alpha over three budgets."""
    if type(n) is not int or n < 0:
        raise ValueError("nonnegative integer group count required")
    lo, hi = -1, n
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _binomial_lower_tail(n, mid, CONTENT) <= PER_BUDGET_ALPHA:
            lo = mid
        else:
            hi = mid
    return lo


def _bounds(vectors) -> tuple[SelectionRadiusBound, ...]:
    vectors = tuple(tuple(v) for v in vectors)
    for v in vectors:
        if len(v) != len(BUDGETS) or any(
            x is not None and (not isinstance(x, F) or x < 0) for x in v
        ):
            raise ValueError("invalid radius vector")
        if any(_radius_key(a) < _radius_key(b) for a, b in zip(v, v[1:])):
            raise ValueError("radii must be nonincreasing in missing mass budget")
    n = len(vectors)
    k = _family_failure_cutoff(n)
    if k < 0:
        raise ValueError("HOLD_INSUFFICIENT_GROUPS_FOR_FAMILYWISE_CONTENT")
    return tuple(
        SelectionRadiusBound(n, k, sorted((v[j] for v in vectors), key=_radius_key)[k])
        for j in range(len(BUDGETS))
    )


def _policy_digest(cp, assumption, minima):
    return hashlib.sha256(json.dumps({
        "schema_version": 1,
        "context_plan_sha256": cp.digest,
        "sampling_assumption": assumption,
        "class_domain_minimum_binary_log_deltas": [str(a) for a in minima],
        "missing_mass_caps": [str(e) for e in BUDGETS],
        "family_alpha": str(FAMILY_ALPHA),
        "per_budget_alpha": str(PER_BUDGET_ALPHA),
        "content": str(CONTENT),
        "ratio_domain": "all_finite_R_ge_1",
        "context_mixture": "arbitrary",
        "missing_mass_scope": "within_context_post_reweighting_mixture_existing_classes",
        "strict_gain_threshold": 0,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class FrozenMissingMassFrontier:
    context_plan: FrozenContextMixContentPlan
    sampling_assumption: str
    minima: tuple[F, F]
    digest: str

    @property
    def structural_status(self):
        status = self.context_plan.structural_status
        if status not in ("COUNT_AND_CONTEXT_FEASIBLE_ONLY",
                          "HOLD_INSUFFICIENT_GROUPS_FOR_CONTENT"):
            return status
        if _family_failure_cutoff(self.context_plan.calibration_groups) < 0:
            return "HOLD_INSUFFICIENT_GROUPS_FOR_FAMILYWISE_CONTENT"
        return "COUNT_AND_CONTEXT_FEASIBLE_ONLY"

    def assert_replayed(self):
        if not isinstance(self.context_plan, FrozenContextMixContentPlan):
            raise ValueError("frozen context plan required")
        cp = self.context_plan
        rebuilt = freeze_missing_mass_frontier(
            cp.identity_checked, stratum=cp.stratum,
            minimum_rows_per_context=cp.minimum_rows_per_context,
            sampling_assumption=self.sampling_assumption,
        )
        if rebuilt != self:
            raise ValueError("frozen missing mass frontier policy changed")

    def _summary(self):
        return {
            **self.context_plan._summary(),
            "stage": "synthetic_joint_missing_mass_selection_frontier",
            "status": self.structural_status,
            "sampling_assumption": self.sampling_assumption,
            "minimum_calibration_groups_best_case": 39,
            "missing_mass_caps_exact": [str(e) for e in BUDGETS],
            "familywise_one_sided_alpha_exact": str(FAMILY_ALPHA),
            "per_budget_alpha_exact": str(PER_BUDGET_ALPHA),
            "class_domain_minimum_log_gain_by_context": [float(a) for a in self.minima],
            "missing_mass_scope": "within_each_context_after_normalizing_reweighted_observed_mass",
            "missing_mass_is_not_an_estimated_missing_record_fraction": True,
            "selection_ratio_scope": "within_each_context_maximum_over_minimum_row_multiplier",
            "unmodeled_classes_or_contexts_recovered": False,
            "actual_detection_bias_identified": False,
        }

    def as_public_dict(self):
        self.assert_replayed()
        return {
            **self._summary(),
            "calibration_labels_accessed_by_preflight": False,
            "validation_labels_accessed": False,
        }


def freeze_missing_mass_frontier(identity_checked, *, stratum: str,
                                 minimum_rows_per_context: int,
                                 sampling_assumption: str) -> FrozenMissingMassFrontier:
    """Replay synthetic source/identity/model and derive floors BEFORE labels."""
    if sampling_assumption != FRONTIER_IID:
        raise ValueError("explicit IID joint radius-vector assumption required")
    cp = freeze_context_mix_content(
        identity_checked, stratum=stratum,
        minimum_rows_per_context=minimum_rows_per_context,
        sampling_assumption=ROBUST_IID,
    )
    model = identity_checked.transport.forecast
    table, reference = _decode_artifacts(
        model.model_artifact, model.reference_artifact, model.classes,
        model.plan.training_source_sha256,
    )
    # The categorical learner is constant within stratum/context; all classes
    # are available even if their realized target labels are never observed.
    minima = tuple(min(
        F.from_float(math.log(q) - math.log(b))
        for q, b in zip(table[stratum][c], reference[stratum])
    ) for c in (0, 1))
    return FrozenMissingMassFrontier(cp, sampling_assumption, minima,
                                     _policy_digest(cp, sampling_assumption, minima))


def assess_missing_mass_frontier(policy: FrozenMissingMassFrontier,
                                 calibration_states_by_native_row: Mapping[str, str]) -> dict:
    """One familywise support region; no validation outcomes or per-animal exports."""
    if not isinstance(policy, FrozenMissingMassFrontier):
        raise ValueError("frozen missing mass frontier required")
    policy.assert_replayed()
    if policy.structural_status != "COUNT_AND_CONTEXT_FEASIBLE_ONLY":
        raise ValueError(policy.structural_status)
    if not isinstance(calibration_states_by_native_row, Mapping):
        raise ValueError("calibration outcomes must be a mapping")
    cp = policy.context_plan
    model = cp.identity_checked.transport.forecast
    features = {r.row_id: r for r in model.calibration_features}
    rows = model.plan.calibration_rows
    ids = []
    for row in rows:
        prefix, sep, native = row.row_id.partition(":")
        if prefix != "DRYAD" or sep != ":" or not native:
            raise ValueError("invalid frozen native row namespace")
        ids.append(native)
    if len(set(ids)) != len(ids) or set(calibration_states_by_native_row) != set(ids):
        raise ValueError("exact frozen native calibration row IDs required before label access")
    values = {key: calibration_states_by_native_row[key] for key in ids}
    index = {label: i for i, label in enumerate(model.plan.classes)}
    groups = {}
    for row, native in zip(rows, ids):
        label = values[native]
        if not isinstance(label, str) or label not in index:
            raise ValueError("observed state absent from frozen classes")
        j = index[label]
        d = F.from_float(math.log(row.conditional[j]) - math.log(row.reference[j]))
        groups.setdefault(row.group_id, []).append(
            (features[row.row_id].context, d, F.from_float(row.weight))
        )
    vectors = tuple(tuple(
        contamination_selection_radius(local, policy.minima, cap) for cap in BUDGETS
    ) for local in groups.values())
    if len(vectors) != cp.calibration_groups:
        raise ValueError("scored group count differs from frozen roster")
    bounds = _bounds(vectors)
    rectangles = [
        {"missing_mass_cap_inclusive_exact": str(cap),
         **bound.as_public_dict(),
         "diagnostic_positive_groups_at_ratio_one": sum(_above(v[j], F(1)) for v in vectors)}
        for j, (cap, bound) in enumerate(zip(BUDGETS, bounds))
    ]
    return {
        **policy._summary(),
        "status": "SIMULTANEOUS_REGION_SUPPORTED_IF_JOINT_IID" if any(
            b.nonempty for b in bounds
        ) else "NOT_SUPPORTED",
        "support_rectangles": rectangles,
        "support_rule": "union_over_nonempty_rectangles: 0<=missing_mass<=cap, 1<=finite_R<upper",
        "confidence_scope": "familywise_false_support_control_over_fixed_caps_and_nested_ratios",
        "exact_binary_delta_accumulation_and_binomial_cutoffs": True,
        "exact_transcendental_logarithms_claimed": False,
        "calibration_labels_accessed": True,
        "validation_labels_accessed": False,
        "individual_radius_values_exported": False,
        "rank_bound_claimed": False,
    }
