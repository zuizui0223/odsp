# BOP archived hourly-thinning composition sensitivity — retrospective design

## Purpose and source

Empirically calibrate the *scale* of the ambiguity parameters in #312/#313
against a known preprocessing operation, not an inferred true detection
process. The same Zenodo v3 BOP archive and original historical outcomes
have already been accessed in the closed BOP analysis. This is a distinct
retrospective descriptive reanalysis, not an untouched ecological test.
Do not modify the archived RF, any existing outcome, or real external
Dryad NOT_ADMITTED/HOLD. No new population content test, new train/test
split, causal or latent activity inference.

Use ONLY the three original public archive gzip files at
https://zenodo.org/records/10055071/files/ with the MD5s in the immutable
BOP_RODENT_STATE_PREDICTION_CONTRACT.json (blob
573a4db3f9100029d9c2d7bcdccb846a709f51cf). Pin the historical terminal receipt
(blob 3da6937a410ae73d0976cd1b80334d69685ea006) and original parser source
(blob 7bbf76da595c7996a7deac6da6e939ab6f593b58). Download to ephemeral
storage, hash-check before decompression, never export locations, timestamps,
individual IDs, event records, or per-individual histograms. Stop on provider
failure or mismatch, do not substitute a mirror or later version.
Reproduce the original full data-flow receipt including raw/eligible counts,
quality failure reasons, all thinned state counts and exact final admission
rule. Historical admitted cohort is fixed at 30 individual source ID strings
in the four admitted taxa. Do not change it to improve a result.

## Fixed contrast

A = all historically quality-admissible archived records before hourly
thinning. B = original earliest admissible record in each absolute UTC
hour for each individual, with original source order resolving exact ties.
Use the original parse_admissible_bop_row and build_admissions. Reproduce
historic B before applying the following extra context projection to BOTH
A and B: existing binary mean-solar-clock 06–18 context (NOT astronomical
daylight), with the common_input_transport boundary rule (12 seconds
around either boundary are excluded). Count ambiguous rows explicitly.
The analysis denominator is the original 30 eligible individuals.
For each animal/context, retain four native AMSL state counts from both
arms; B must be a subset of A by construction. If either context lacks
records in either arm, report incomplete support without silently dropping
the group from the complete-group denominator or imputing a state mean.

Let p be the raw-admissible empirical altitude-class distribution and q
the hourly-thinned empirical distribution in one observed context.
Compute exact rational descriptive quantities for each supported cell:
- Removed record mass = 1 - n_B/n_A (known deletion in preprocessing).
- Total variation = 1/2 sum |p-q|.
- Smallest missing-state/contaminating mass e required to reproduce p
  from a bounded-reweighted q, for fixed R=1,2,3.

Derivation: p = (1-e) q^w + e h, arbitrary h on the four modeled classes,
within-context max/min positive multiplier ratio <=R. Equivalently the
retained submass x_i <= p_i must satisfy s q_i <= x_i <= R s q_i for all
q_i>0, x_i=0 elsewhere. Choose s=max feasible s=min_{q_i>0} p_i/q_i.
Then x_i=min(p_i,R*s*q_i) is feasible and coordinatewise maximal over
all s. Hence the exact minimum is e_R=1-sum_i min(p_i,R*s*q_i). For
R=1 this is 1-s. Since q is a true subset of A, p_i>0 wherever q_i>0,
and e_R<=e_1<=removed record mass. For any R it cannot be smaller than
p-mass in classes with q=0. R is a distribution-reconstruction multiplier
ratio for existing classes, not a measured selection probability or
full-predictor density ratio. The reduction to class masses corresponds
to the categorical context learner's constant predictions within class
and context, not the historical covariate RF. No gain is estimated.

For each complete individual report its max across the two contexts
of TV, deletion mass, e_1/e_2/e_3; all public values are aggregate across
animals only. Report fixed summaries min/median/max and count of
individuals whose max e_R is <=5%, <=10% (not hypothesis tests).
Use equal-animal summaries overall and separately by species (all
original species denominators included; missing support explicit).
Report full archived and eligible A/B counts and context-boundary
exclusions. Output no individual rows even with hashed identifiers.

Tests: exact p=q with high deletion; absent state in q; extreme imbalance;
independent feasibility check with small discrete submass examples;
monotonicity and subset bounds; ambiguous context boundary; historical
flow/admission mismatch; no output of private IDs. New source execution
separate from tests. First source read occurs after this design and code
are committed. Source attempt only once on the designated PR's initial
implementation (then disable live PR access). If permission or network
failure, retain HOLD. No automatic downloading in scientific-core tests.
