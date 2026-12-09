# BOP: observed class-composition loss from archived hourly thinning

**Retrospective empirical preprocessing audit, not a new ecological
prediction or independent external validation result.**

## Source and fixed comparison

Original Zenodo v3 DOI 10.5281/zenodo.10055071, the same three public
MD5-pinned compressed files and original parser used in the historical
BOP endpoint. The design was committed before this specific analysis
at bb1fa49487ad6c1e607bbbb46d82867e30ee2b4a. Historical outcomes had
already been accessed. All original data-flow counts reproduced exactly:
1,988,907 raw records; 1,983,483 quality-admissible records; 158,586
earliest-UTC-hour retained records; 154,655 retained in 30 historically
admitted source individual IDs. No original prediction was rerun.

Among those same 30 birds, 1,972,311 quality-admissible archival records
preceded thinning. Both mean-solar-clock contexts (06–18 versus
complement, NOT astronomical daylight) are represented in both arms for
all 30. The additional symmetric boundary rule marks 1,221 archived
admissible and 80 retained records as ambiguous; those rows are excluded
from the context-specific distribution contrasts. The retained subset
preserves all 30 original admitted groups, whose admission originally
used observed altitude states.

| Context | Archived admissible | Hourly retained | Pooled record retention |
|---|---:|---:|---:|
| 06–18 | 1,718,033 | 94,172 | 5.48% |
| Complement | 253,057 | 60,403 | 23.87% |

These fractions describe deterministic preprocessing of archived records,
not a detection probability, attempted GPS fix success rate, or relative
biological activity. The context clock and hourly selection use distinct
time definitions (mean solar clock and UTC).

## Exact distribution reconstruction

For one individual/context, let p be the full quality-admissible empirical
four-state altitude distribution and q its hourly-retained distribution.
Given a within-context max/min reweighting ratio R, find the smallest
contaminating mass e such that p=(1-e)q^w+e h for arbitrary class
distribution h. If s=min_{q_i>0}p_i/q_i, the optimum is

    e_R = 1 - sum_i min(p_i, R*s*q_i).

Proof: unnormalized retained submass x_i is bounded by p_i and
s' q_i <= x_i <= R s' q_i. The maximum possible s' is s; choosing
x_i=min(p_i,R s q_i) attains the componentwise largest feasible
retained submass, hence maximizes its total. The actual retained subset
ensures p_i>0 wherever q_i>0, and e_R is no greater than the known
deleted record fraction. Absent-class mass is a lower bound on e_R.
All calculations use exact rational class counts; public summaries
are floating-point display values. The state-level ratio is exact for
the categorical context learner's distribution space, not the
covariate RF's full feature distribution or actual sampling propensity.

For each animal, take the maximum across the two contexts separately
for each quantity; report median across animals, never the maximum of
pooled contexts or event-weighted species mean.

| Worst-context metric (30 birds) | Median | Maximum |
|---|---:|---:|
| Actual deleted record mass | 92.63% | 98.25% |
| Total variation | 12.78% | 38.62% |
| Minimum added mass at R=1 | 45.71% | 91.28% |
| Minimum added mass at R=2 | 29.55% | 82.58% |
| Minimum added mass at R=3 | 2.11% | 73.88% |
| Entirely absent class mass | 0% | 0.168% |

The added mass is a mixture/reconstruction parameter and not a
replacement name for the total variation or deleted record fraction.
A rare state overrepresented after thinning can require a large minimum
added mass even when total variation is much smaller.

| Maximum allowed added mass | R=1 | R=2 | R=3 |
|---|---:|---:|---:|
| 5% | 1/30 | 10/30 | 16/30 |
| 10% | 2/30 | 11/30 | 16/30 |

These counts describe exact empirical inclusion of the archived
composition in the specified ambiguity set; they are not positive-gain
counts, estimated sampling probabilities, or population content tests.

## Taxon heterogeneity

| Species | n | Median worst-context TV | Median minimum mass at R=2 | R=2, <=10% | R=3, <=10% |
|---|---:|---:|---:|---:|---:|
| Buteo buteo | 5 | 12.44% | 56.50% | 0/5 | 1/5 |
| Circus aeruginosus | 8 | 4.13% | 35.94% | 3/8 | 4/8 |
| Circus cyaneus | 8 | 7.42% | 0.082% | 8/8 | 8/8 |
| Circus pygargus | 9 | 30.98% | 30.69% | 0/9 | 3/9 |

The selected archival preprocessing changes observed class proportions
heterogeneously. This does not identify biological species differences
in detection, true altitude use or causal sampling effects; no group
independence, significance test or between-species causal model was used.
In particular, an R=2/e=10% set cannot reproduce most animals' full
archived distributions, and it cannot reproduce any of the nine
C. pygargus distributions in both contexts. This is relevant when
choosing a sensitivity scale for a new reduced categorical model, not
a direct failure of the historical RF or evidence about the unknown
actual missing-fix process.

## Provenance and stop

- Original first source run:
  https://github.com/zuizui0223/odsp/actions/runs/46390266904
- First source job 141750856200; artifact 15363965112 (GitHub reported
  ZIP SHA256 fc6ca05c68e3b52493bc851536fe60eb21e5a2e38335174a1954f2cf525cad6a).
- Aggregate receipt: research/BOP_HOURLY_THINNING_COMPOSITION_V1_FIRST_RECEIPT.json,
  parsed from the unique successful source job's printed JSON.
  The ZIP/member bytes were not independently re-downloaded and compared.
- Three original checksum-pinned files read transiently; no individual
  rows, identifiers, track coordinates or timestamps were exported.
- First-source access is now closed in CI; subsequent tests use the
  archived aggregate receipt and synthetic fixtures, never the GPS.
- Original empirical_state_prediction_mixed and external Dryad
  NOT_ADMITTED remain unchanged.

Next empirical question, in a separate retrospective protocol: does
the same fixed source-trained categorical predictor's actual held-out
gain change under this known thinning contrast? The present audit
does not estimate that gain and does not justify choosing outcome-adaptive
ambiguity budgets for a future confirmatory study.
