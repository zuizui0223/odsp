# Joint bounded selection and missing-state mass (2026-11-30)

## Scope and estimand
Extend PR #312 for the SAME frozen synthetic managed categorical predictor,
reference, one stratum, two binary mean-solar-clock contexts and canonical
animal roster. No new biological data, real-source admission or RF refit.
Observation context support is required for all calibration and reserved
validation groups as in #311.

Within each context, observed rows can be reweighted by arbitrary positive
multipliers with max/min ratio <= R. After normalizing this distribution,
an arbitrary distribution on the model's EXISTING outcome classes may
replace a fraction eta of the total mass, 0 <= eta <= e. This is a
contamination/partial-identification sensitivity model; e is not the observed
missing-record fraction, and the method cannot cover unmodeled states,
predictors, entirely unsupported contexts, or latent sampling bias.
The missing distribution can put all mass on the least favorable state.
The same limits hold independently in each context, and the context mix
can be arbitrary.

For fixed context and class y let d_y=log q_y-log b_y (binary floats).
The floor a=min_y d_y is derived from all classes of the replayed managed
model and reference BEFORE accessing calibration outcomes, not from the
minimum observed gain. The model has constant conditional forecasts
within each stratum/context. Since a<=d for every observed row, the
worst eta is e. Positivity of (1-e)*weighted_mean(d)+e*a equals positivity
of the weighted sum of shifted deltas d'=(1-e)d+e*a. For each context,
split these shifted weighted terms into positive P_e and absolute negative
N_e. All admissible row reweightings are strictly positive iff
R<P_e/N_e (infinity if N_e=0 and P_e>0, zero for all-zero terms).
The animal radius is the smaller context radius. This is a sharp sign
boundary in the stated ambiguity set. Compute exactly on the existing
binary deltas and weights using rational arithmetic; log itself is not exact.

## Familywise population content
Fix the missing-mass budget grid e=(0,1/20,1/10), one-sided familywise
alpha=.05, content >.9, equal Bonferroni allocation alpha_j=1/60.
Do not allow data-dependent budgets, strata, n or alpha allocation.
For each budget invert the nested exact binomial tests over every finite
R>=1 as in #312, with the adjusted alpha_j. The (k+1)-th smallest radius
gives T_j, an exclusive upper limit. No support if T_j<=1; infinity means
all finite R only. A fixed n must make .9^n<=1/60, hence n>=39, plus a
separate reserved validation group. The alpha is divided over budgets,
not over R values. Assume IID vectors of measured animal radii under the
fixed observation protocol conditional on fixed training/model/reference.
The entire union of rectangles 0<=e<=e_j, 1<=R<T_j has simultaneous
false-support probability <=.05 by union bound and monotonicity in e.
This is not arbitrary two-dimensional test inversion or a conditional
guarantee on an arbitrary realized selected roster. No independence
between budget tests is needed. No support for e>0.10 is issued.

## Verification
Analytic known-truth example: #312's 8:1 favorable/adverse observations,
model deltas approximately +.58192154545 and -2.19066717679.
At e=0/.05/.10 radii are 2.1250934/1.6188387/1.1125841. For 39
identical synthetic group patterns the familywise method supports
each corresponding interval (all 39 positive below each boundary).
Missing-state floor must include classes absent in observations.
Use exact corner enumeration (row multipliers and contamination endpoints,
class distributions); strict equality, ties, no adverse observations,
missing support, 38/39 count boundary, equality of zero-budget radii
with #312, Bonferroni exact null tails, and preaccess replay/role tests.
All mathematical examples were known before this design. This is
a new synthetic method qualification, not a prospective ecological test.
