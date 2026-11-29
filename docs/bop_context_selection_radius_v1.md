# From a fixed observation mixture to a simultaneous selection-ratio radius

**Synthetic method only; no real external source admission.** PR #311 holds
within-context relative weights fixed and permits all context mixtures.
Here we additionally allow arbitrary positive row multipliers separately
within each observed mean-solar-clock context, with maximum/minimum ratio
at most R, for any finite R>=1. This is a sensitivity set, not an estimated
detection model. The existing bounded reweighting utility uses multipliers
in [1/gamma,gamma]; its max/min ratio is gamma^2, not gamma.

For an animal and context, write P and N for sums of weighted positive
and absolute negative log-score deltas. Scaling the multipliers does not
change the mean, so they can be put in [1,R]. To minimize the numerator,
multiply positive deltas by 1 and negative ones by R. The denominator is
positive. The worst numerator is P-R*N, giving a sharp strict sign radius
P/N for N>0; +infinity when N=0 and P>0; zero when all deltas vanish.
Across arbitrary mixtures of two contexts the radius is the minimum
of their radii. A finite radius is an **exclusive** boundary, not a
supported value. Missing support is HOLD, never an infinite radius.

## One simultaneous confidence statement

For the fixed upstream predictor, reference, observation protocol and
prespecified stratum, suppose animal-level measured radii are IID.
Let F(R)=Pr(radius<=R). At every finite R>=1, test the null
F(R)>=0.1 with a lower-tail Bin(n,0.1) count, at one-sided alpha=.05.
For fixed n let k be the largest allowed failure count. The observed
(k+1)-st smallest radius T inverts these nested tests. The support range
is [1,T) if T>1, empty otherwise. If T=+infinity, all FINITE ratios
are supported; no claim about R=infinity itself is made.

Why simultaneous? If the set of false positivity claims is nonempty,
its first finite ratio R0 exists by monotonicity and right continuity
of F. Any false support anywhere in the range implies support at R0,
i.e. at most k observations at or below R0. That count has binomial
success probability F(R0)>=.1, so the probability of false support is
at most .05. This proof also handles atoms, equality and mass at
infinity. It is a one-sided nonparametric tolerance/order-statistic
argument, not a new theorem or permission to adapt n, choose a stratum
after outcomes, or tune other non-nested hypotheses.

## Example

The synthetic managed categorical fit uses the same training pattern
as #311. Within each context, 8 favorable and 1 adverse weight units
give log gains approximately +0.581921545450 and -2.190667176790.
The exact binary-delta radius is approximately 2.1250934021. With 29
synthetic calibration groups of this pattern, k=0, so the primary
support interval extends from 1 to that exclusive radius. A twofold
selection ratio is supported under the declared IID radius assumption;
threefold is not. The result says nothing about whether a twofold
selection ratio is plausible for real birds.

## API and boundaries

~~~python
from odsp.context_selection_radius import (
    RADIUS_IID, freeze_context_selection_radius, assess_context_selection_radius,
)
policy = freeze_context_selection_radius(
    identity_checked, stratum="Circus pygargus",
    minimum_rows_per_context=2, sampling_assumption=RADIUS_IID,
)
print(policy.as_public_dict())
report = assess_context_selection_radius(policy, calibration_states_by_native_row)
~~~

The existing #311 context/identity/managed forecast preflight is repeated
before labels. The new policy explicitly requires IID radii, stronger than
IID positivity at R=1. All calibration and reserved validation animals
must have the declared row support; the row threshold is structural,
not proof of independent events. Only exact calibration-role labels are
read once; no reserved validation labels or individual radii are exported.
Finite endpoints are encoded as exact rational strings of binary input
arithmetic, without claiming exact transcendental log evaluation. No
data source, model, old receipt, rank prediction or BOP/Dryad terminal
is changed. There is no correction for unseen rows, within-context
support failure, unbounded selection, dependence or arbitrary
distribution shift. Synthetic fixtures do not establish empirical
population content.

Reproduce with:
~~~bash
python -m pytest -q tests/test_context_selection_radius.py
~~~

Design: docs/superpowers/specs/2026-11-29-bop-selection-radius-content.md.
