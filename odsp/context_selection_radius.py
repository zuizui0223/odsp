"""Exact sign radii and simultaneous positive-content range over reweightings.

Synthetic identity-checked BOP only. The radius concerns a measured group
score on its observed rows, not identified latent activity/detection bias.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math

from .context_mix_group_content import (
    ALPHA, CONTENT, ROBUST_IID, FrozenContextMixContentPlan,
    freeze_context_mix_content,
)
from .group_gain_content import _binomial_lower_tail, _upper_float

RADIUS_IID = "iid_context_selection_radii_within_prespecified_observation_protocol"
# None denotes +infinity, never missing support.
Radius = Fraction | None
DIAGNOSTICS = (Fraction(1), Fraction(3, 2), Fraction(2), Fraction(3), Fraction(4))


def _radius_key(r: Radius):
    return (r is None, Fraction(0) if r is None else r)


def _above(r: Radius, ratio: Fraction) -> bool:
    return r is None or r > ratio


def context_selection_radius(rows) -> Radius:
    """Smaller context radius, with exact accumulation of binary floats.

    Each context must have positive observed base weight. Adversarial
    multipliers have max/min ratio <= R separately within each context.
    An arbitrary context mixture is then allowed. No new row is invented.
    """
    positive = [Fraction(0), Fraction(0)]
    negative = [Fraction(0), Fraction(0)]
    count = [0, 0]
    for context, delta, weight in rows:
        if type(context) is not int or context not in (0, 1):
            raise ValueError("context must be exact integer 0 or 1")
        if (
            isinstance(delta, bool) or isinstance(weight, bool)
            or not math.isfinite(delta) or not math.isfinite(weight) or weight <= 0
        ):
            raise ValueError("finite log deltas and positive finite weights required")
        count[context] += 1
        term = Fraction.from_float(float(delta)) * Fraction.from_float(float(weight))
        if term > 0:
            positive[context] += term
        else:
            negative[context] -= term
    if not all(count):
        raise ValueError("both contexts must have observed support")
    radii = []
    for p, n in zip(positive, negative):
        if n:
            radii.append(p / n)
        else:
            radii.append(None if p else Fraction(0))
    return min(radii, key=_radius_key)


def _maximum_failures(n: int) -> int:
    """Exact largest k with null nonpositive tail <= alpha, or -1."""
    if type(n) is not int or n < 0:
        raise ValueError("group count must be a nonnegative integer")
    lo, hi = -1, n
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _binomial_lower_tail(n, mid, CONTENT) <= ALPHA:
            lo = mid
        else:
            hi = mid
    return lo


@dataclass(frozen=True)
class SelectionRadiusBound:
    group_count: int
    maximum_nonpositive_groups: int
    upper_exclusive: Radius

    @property
    def nonempty(self) -> bool:
        return _above(self.upper_exclusive, Fraction(1))

    def supports_ratio(self, ratio: Fraction) -> bool:
        """Only finite rational R>=1. The finite endpoint is excluded."""
        if not isinstance(ratio, Fraction) or ratio < 1:
            raise ValueError("finite exact ratio >= 1 required")
        return _above(self.upper_exclusive, ratio)

    def as_public_dict(self) -> dict[str, object]:
        return {
            "calibration_groups": self.group_count,
            "maximum_nonpositive_groups": self.maximum_nonpositive_groups,
            "order_statistic_one_based": self.maximum_nonpositive_groups + 1,
            "support_range_nonempty": self.nonempty,
            "lower_inclusive": "1" if self.nonempty else None,
            "upper_exclusive_exact": (
                str(self.upper_exclusive) if self.nonempty and self.upper_exclusive is not None else None
            ),
            "all_finite_ratios_ge_1_supported": self.upper_exclusive is None,
            "infinite_ratio_itself_claimed": False,
            "null_tail_at_failure_cutoff_upper_bound": _upper_float(
                _binomial_lower_tail(self.group_count, self.maximum_nonpositive_groups, CONTENT)
            ),
        }


def simultaneous_radius_bound(radii) -> SelectionRadiusBound:
    """Invert the nested one-sided binomial tests over every finite R>=1.

    Requires IID radius draws under the specified protocol, conditional on
    a fixed upstream predictor/reference. This API cannot verify IID or
    chronology. A finite endpoint is never included, including tied radii.
    """
    values = tuple(radii)
    if any(r is not None and (not isinstance(r, Fraction) or r < 0) for r in values):
        raise ValueError("nonnegative exact radii or positive infinity required")
    n = len(values)
    k = _maximum_failures(n)
    if k < 0:
        raise ValueError("HOLD_INSUFFICIENT_GROUPS_FOR_CONTENT")
    return SelectionRadiusBound(n, k, sorted(values, key=_radius_key)[k])


def _digest(context_plan, assumption):
    return hashlib.sha256(json.dumps({
        "schema_version": 1,
        "context_plan_sha256": context_plan.digest,
        "radius_iid_assumption": assumption,
        "content_fraction": str(CONTENT),
        "alpha": str(ALPHA),
        "ratio_domain": "all_finite_R_ge_1",
        "within_context_multiplier_max_min_ratio": "R",
        "context_mixture": "arbitrary",
        "finite_upper_endpoint_included": False,
        "gain_threshold": 0,
    }, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class FrozenContextSelectionRadius:
    context_plan: FrozenContextMixContentPlan
    sampling_assumption: str
    digest: str

    def assert_replayed(self):
        if (
            not isinstance(self.context_plan, FrozenContextMixContentPlan)
            or self.sampling_assumption != RADIUS_IID
        ):
            raise ValueError("explicit IID radius policy required")
        self.context_plan.assert_replayed()
        if self.digest != _digest(self.context_plan, self.sampling_assumption):
            raise ValueError("frozen selection radius policy changed")

    def _summary(self):
        return {
            **self.context_plan._summary(),
            "stage": "synthetic_context_selection_ratio_radius",
            "sampling_assumption": self.sampling_assumption,
            "ratio_definition": "within_each_context_maximum_over_minimum_row_multiplier",
            "context_mixture": "arbitrary",
            "finite_ratio_domain_lower": 1,
            "simultaneous_nested_tests_not_optional_stopping": True,
            "latent_activity_or_detection_bias_identified": False,
            "unobserved_support_recovered": False,
        }

    def as_public_dict(self):
        self.assert_replayed()
        return {
            **self._summary(),
            "calibration_labels_accessed_by_preflight": False,
            "validation_labels_accessed": False,
        }


def freeze_context_selection_radius(
    identity_checked, *, stratum: str, minimum_rows_per_context: int,
    sampling_assumption: str,
) -> FrozenContextSelectionRadius:
    """Bind a new stronger IID radius assumption to the #311 support gate."""
    if sampling_assumption != RADIUS_IID:
        raise ValueError("explicit IID radius assumption required")
    cp = freeze_context_mix_content(
        identity_checked, stratum=stratum,
        minimum_rows_per_context=minimum_rows_per_context,
        sampling_assumption=ROBUST_IID,
    )
    return FrozenContextSelectionRadius(cp, sampling_assumption, _digest(cp, sampling_assumption))


def assess_context_selection_radius(
    policy: FrozenContextSelectionRadius,
    calibration_states_by_native_row: Mapping[str, str],
) -> dict[str, object]:
    """Compute one aggregate simultaneous tolerance bound, calibration only."""
    if not isinstance(policy, FrozenContextSelectionRadius):
        raise ValueError("frozen selection radius policy required")
    policy.assert_replayed()
    cp = policy.context_plan
    if cp.structural_status != "COUNT_AND_CONTEXT_FEASIBLE_ONLY":
        raise ValueError(cp.structural_status)
    if not isinstance(calibration_states_by_native_row, Mapping):
        raise ValueError("calibration outcomes must be a mapping")
    model = cp.identity_checked.transport.forecast
    features = {r.row_id: r for r in model.calibration_features}
    rows = model.plan.calibration_rows
    ids = []
    for row in rows:
        prefix, separator, native = row.row_id.partition(":")
        if prefix != "DRYAD" or separator != ":" or not native:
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
        delta = math.log(row.conditional[j]) - math.log(row.reference[j])
        groups.setdefault(row.group_id, []).append(
            (features[row.row_id].context, delta, row.weight)
        )
    radii = tuple(context_selection_radius(local) for local in groups.values())
    if len(radii) != cp.calibration_groups:
        raise ValueError("scored group count differs from frozen roster")
    bound = simultaneous_radius_bound(radii)
    return {
        **policy._summary(),
        **bound.as_public_dict(),
        "status": "SIMULTANEOUS_RANGE_SUPPORTED_IF_RADIUS_IID" if bound.nonempty else "NOT_SUPPORTED",
        "diagnostics": [
            {"ratio_exact": str(r), "positive_groups": sum(_above(x, r) for x in radii),
             "inside_simultaneous_support_range": bound.supports_ratio(r)}
            for r in DIAGNOSTICS
        ],
        "decision_uses_exact_binary_weight_and_log_delta_accumulation": True,
        "exact_logarithms_claimed": False,
        "simultaneous_false_support_control_under_iid": str(ALPHA),
        "population_content_target_strictly_greater_than": str(CONTENT),
        "calibration_labels_accessed": True,
        "validation_labels_accessed": False,
        "rank_bound_claimed": False,
        "individual_radius_values_exported": False,
    }
