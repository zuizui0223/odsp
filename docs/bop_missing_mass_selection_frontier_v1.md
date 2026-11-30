# Joint missing-state mass and selection-ratio sensitivity (v1)

**Synthetic method qualification only.** PR #312 allows arbitrary observation
context mixtures and bounded relative row reweighting. That cannot add a state
which was never observed. This extension covers a declared missing-state mass
within the existing model domain without pretending to estimate that mass.

## Ambiguity set and sharp individual boundary

Within each of the two observed mean-solar-clock contexts, reweight the
observed distribution by any positive row multipliers with max/min ratio
at most R. Normalize it. Allow its replacement by an arbitrary distribution
on the fixed modeled classes with mixture weight eta between zero and a fixed
budget e. The budget is the fraction of the **final within-context mass**,
not a known proportion of missing GPS records. Then allow arbitrary mixing
of the two contexts. Entirely unsupported contexts are still structural HOLD.

The replayed managed categorical predictor/reference give a gain d(y) for
each possible modeled state in a context. Let a=min_y d(y), computed before
opening calibration labels, even for classes absent from observed outcomes.
For any admissible reweighting, the minimum contaminated mean is
(1-e)*mean(d)+e*a. Equality is attainable by putting the contaminating mass
on a minimizing class; the worst eta is e since every observed gain is >=a.

Its strict sign is the sign of the weighted numerator of shifted gains
d'=(1-e)d+e*a. Use the same sign-radius formula as #312 on these shifted
terms: P_e/N_e, the ratio of positive weighted sum to absolute negative
weighted sum (infinity if N_e=0 and P_e>0, zero if all terms vanish).
Take the smaller context radius. This gives the sharp strict sign boundary
for finite R. Shift and accumulation use exact rational representations
of the existing binary log deltas and weights, not exact transcendental logs.

## Population support region

Three predeclared missing mass budgets 0, 5%, 10% share familywise one-sided
alpha=.05 equally (each alpha=1/60). For one fixed n, let k be the greatest
failure count whose Bin(n,.1) lower tail is <=1/60. At least 39 calibration
animals plus a separate reserved validation animal are necessary for this
familywise route, rather than 29 for a single test. Both contexts must meet
the predeclared row count in every frozen calibration/validation group.

Within each budget the (k+1)-st smallest radius is the exclusive upper
endpoint T, as in #312. With IID vectors of measured group radii under the
fixed observation protocol and fixed upstream predictor/reference, the
same nested-test argument controls false support at each budget across all
finite ratios R>=1. Bonferroni gives <=.05 probability of any false support
across the three budgets, regardless of their dependence. Monotonicity in
missing mass extends each nonempty supported interval to a rectangle
0<=e<=budget, 1<=R<T. Their union is the reported region. If T is infinity
the rectangle includes all finite R only. If T<=1 the rectangle is empty.
There is no support issued for e>10%, no arbitrary two-dimensional
post-outcome tuning, and no optional stopping. The older single-budget
confidence statements remain separate, not jointly included for free.

## Fabricated example

With #312's fitted categorical probabilities and favorable/adverse
within-context weight units 8:1, the sharp radii are:

| Missing mass budget | Exclusive ratio endpoint (approx.) |
|---|---:|
| 0% | 2.1250934 |
| 5% | 1.6188387 |
| 10% | 1.1125841 |

For 39 identical fabricated calibration patterns, all three exact
familywise cutoff intervals are supported under the declared IID assumption.
The exact null tail for all-positive 39/39 is .9^39=0.0164232, below 1/60.
These examples are deterministic execution fixtures, not observations or
a claim of empirical sampling error or biological robustness.

The class-domain floor matters: if all observed gains are +1 and an
unobserved modeled class has gain -9, ordinary reweighting alone never
destroys positivity, but at missing mass .10 the worst mean is zero.

## API and limitations

Use freeze_missing_mass_frontier(identity_checked, stratum=...,
minimum_rows_per_context=..., sampling_assumption=FRONTIER_IID) from
odsp.missing_mass_selection_frontier, then assess_missing_mass_frontier
with the exact native calibration outcome mapping only.
Public results contain aggregate support rectangles with exact rational
endpoints; no individual radii or identity information is exported.
The minima are derived from the replayed model/reference class domain.

The IID vector assumption, true missing mass bound and true selection ratio
must be justified externally. No correction or inference for unmodeled
covariates/classes, missing entire contexts, arbitrary ecological shift,
unknown observation opportunity, or dependence is possible. This route
does not read reserved validation outcomes or claim rank coverage. Original
BOP mixed and real Dryad NOT_ADMITTED remain unchanged.

Run python -m pytest -q tests/test_missing_mass_selection_frontier.py.
Design: docs/superpowers/specs/2026-11-30-bop-missing-mass-selection-frontier.md.
