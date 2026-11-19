# Event-study arithmetic isolation

Catch-up, weekday and reversal studies must keep the existing 28-digit half-even results
independent of ambient and mutable DefaultContext rounding, exponent bounds, flags and
traps. Context(prec=28) alone inherits unspecified DefaultContext fields and fails this
contract. Use one explicit arithmetic context manager at these three numeric boundaries.
Unsupported Decimal ranges raise controlled ValueError rather than raw Decimal exceptions.
Do not change formulas, event selection, source eligibility, output schemas or stored normal
results. Reproduce retained actual studies to prove compatibility.
