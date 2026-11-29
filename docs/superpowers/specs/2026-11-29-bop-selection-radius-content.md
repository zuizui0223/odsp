# Selection-ratio radius for context-robust animal gain

## Estimand and planned extension

PR #311 tests robustness to arbitrary mixing of two observed mean-solar-clock
contexts, holding within-context weights fixed. Extend the ambiguity set:
within each observed context allow every positive row multiplier with
maximum/minimum ratio at most R >= 1, independently between contexts.
Allow arbitrary context mixture as before. No unobserved states or rows can
be imputed. The existing bounded row reweighting module uses a supplied
gamma (multiplier ratio gamma^2); this new route computes exact sign
breakpoints and a population tolerance bound, not another numerical grid.

For one animal/context let P=sum(w*d) over d>0 and N=sum(-w*d) over d<0.
After rescaling admissible multipliers to [1,R], the smallest numerator
is P-R*N. The denominator is strictly positive. Thus strict positivity
for all context-specific perturbations is equivalent to R < P/N if N>0.
If N=0,P>0 the radius is +infinity (all finite ratios); if P=N=0 the
radius is zero. Use the smaller radius of the two contexts. At equality
the worst-case gain is zero, not an improvement. Preserve fractional
binary log deltas and weights exactly; log computations are still floating.

## One simultaneous content statement

Declare IID animal-level radii under the prespecified observation protocol,
conditional on fixed upstream training/model/reference. This is stronger
than merely IID indicators at R=1. Use fixed n calibration animals,
one-sided alpha=0.05, target content=0.9, no optional stopping.
For any finite R>=1, the null is F(R)=Pr(radius<=R)>=0.1.
Let k be largest integer with Pr(Bin(n,0.1)<=k)<=0.05. If none,
structural count HOLD. Invert the nested family: T = (k+1)-st smallest
observed radius, using the extended real line. The supported set is
[1,T) when T>1; empty otherwise; all finite R>=1 when T=+infinity.
Do not include T when finite. A statement about infinite ratio itself
is never made. For proof: if any null threshold exists in [1,infinity),
its first finite threshold R0 exists by monotonicity and right continuity.
Any false support implies rejection at R0, whose false-rejection
probability is <=alpha by stochastic ordering. Thus the entire supported
interval has simultaneous false-support control, not a collection of
unadjusted post hoc tests. For arbitrary non-nested tuning this proof
does not apply. No latent true ecological selection distribution or
sampling conditional on the realized selected feature roster is claimed.

## Integration and evidence boundaries

Add a separate frozen policy around the synthetic-only identity-checked
context plan. Reuse #311 whole-roster support/count gates, fixed forecast
rows and identity replay. Require explicit radius-IID declaration before
outcomes. Read only exact native calibration role values once; no reserved
validation outcomes. Publish aggregate radius endpoint, exact binomial
cutoff and selected fixed diagnostics, not group IDs or per-animal radii.
No empirical Dryad admission or historical endpoint changes.

Known-truth checks: 8 favorable versus 1 adverse weight unit in BOTH
contexts gives a finite critical ratio near 2.125 using #311's fitted
categorical probabilities; 29 such groups support all finite ratios
1<=R<critical, not equality. Verify corner-weight enumeration, all-positive
and zero cases, strict equality and ties, n=28/29 and 45/46, exact
simultaneous false-support probability for discrete IID radius laws
with ties/atoms/infinity, support/role and policy tampering. Analytic
examples are known before implementation; no ecological results.
