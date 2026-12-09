# Retrospective BOP fixed-predictor gain sensitivity to hourly thinning (v1)

## Question and frozen scope
After PR #314, test whether the observed class-composition changes matter
for prediction gain, separating a context mixture change from changes of
state frequencies within context. Same historical BOP Zenodo v3 source,
35 original reference IDs / 34 IDs before admission / 30 admitted source
IDs; same original five deterministic individual-group folds. This source,
the admission labels, and prior prediction and composition results are
already known. New retrospective method comparison, NOT an untouched
validation, population confidence test, real Dryad admission or original
RF replication. Do not alter prior results or tune after this run.

Pin the #314 archive scanner, its first aggregate receipt, the historic
contract/receipt/parser and the existing managed categorical learner.
Use only the three original MD5-verified gzip files, transiently. Before
training, reproduce #314's complete aggregate result and original data
flow. Same eligibility and context-boundary exclusions. All 30 animals
and both contexts required; any mismatch stops. No provider substitution.

## One model and reference per historical fold
Fit ONLY on the training-fold hourly-retained, context-unambiguous
records. Use the actual managed stratum x binary context categorical
learner and species-marginal reference, pseudocount 0.1, equal mass per
training animal (compressed count-weighted equivalent rows). For every
held-out animal, use exactly the same trained probability vectors in
both arms. No outcome from the held-out animal used in fit. Historical
label-dependent cohort admission remains a limitation. Context is mean
solar clock 06--18, NOT astronomical daylight. Four original AMSL states.

A: full quality-admissible archival records; B: original hourly-retained
subset. Exclude the same ambiguous context boundary rows in both arms.
Compute all log score deltas log q(y|species,context)-log b(y|species)
once from the fixed model. Use rational accumulation of the binary deltas
with exact integer counts for both arms, not an exact-logarithm claim.
Report equal-individual mean and median, positive counts and paired
positive/nonpositive transitions for (1) observed record mixture (primary),
(2) 50:50 standardized context mean, (3) minimum of the two context means.
Report within-context score means separately.

For observed mean G=(1-u)m0+u*m1, decompose B-A exactly with midpoint
weights: within=(1-ubar)*(mB0-mA0)+ubar*(mB1-mA1);
mix=(uB-uA)*[(mA1-mA0)+(mB1-mB0)]/2. No causal interpretation.
Report overall and fixed four species aggregate summaries; no pooling to
override negative individuals, no individual IDs, histograms or scores.

## Connection to the prior uncertainty set
Use one existing sensitivity condition R=2, e=0.10 (not a new fit/choice).
Check exact class reconstruction inclusion in both contexts (#314), and
strict robust positivity of the B gain for the same fixed learner under
all context mixtures, within-context multiplier ratio <=2, and <=10%
class contamination (#313). If inclusion and robust positivity hold,
the observed A minimum-context gain must be >0. Report counts of
inclusion, robust positivity, their intersection and A worst-context
positive groups; a logical violation stops. Neither inclusion nor robust
positivity alone guarantees the other. This is a deterministic check on
observed records, not an estimate of actual missing fix probabilities.

## Execution and verification
Precommit method and code before this distinct source attempt. Tests of
compressed learner agreement, score and decomposition identities,
subset/fold separation, strict sign/ambiguity checks, aggregate-only
output, and immutable input pins. First public archive execution on the
opening of the designated PR after offline tests pass. Preserve its
success/failure receipt; close live access in CI after the attempt.
No raw coordinates, exact times, labels or animal keys exported.
No p-values or new independent biological sampling claim; existing
BOP mixed and external Dryad NOT_ADMITTED/HOLD unchanged.
