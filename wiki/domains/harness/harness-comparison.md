# Fixed-base EREGL harness pilot

Run `python experiments/acceptance/harness.py CALIBRATION_WORKSPACE CLOSED_FX_RUN CLOSURE_INSTANT OUTPUT`
on the installed macOS MLX profile. The experiment copies SQLite and the immutable artifacts
to a temporary workspace. New inferences run with OS-level network denial and greedy decoding.
All arms answer the registered FX direction/measurement/caveat contract for the same
descriptive EREGL/USD case. The financial cutoff and the later possession cutoff of the human
review are distinct.

A receives only the instrument and study parameters. B receives a bounded result from the
deterministic FX tool, including raw counts, coefficient and limitations. C adds the verified
lifecycle transitions through the human-review-pending state and the bound financial run.
D uses the production evidence selection, registered prompt and claim verifier. E retrieves
the exact interpretation, evidence and closing disposition of the authenticated archived episode.
E measures memory and review after inference by replaying the actual recorded answer. Its
elapsed time measures replay. A fresh output cannot acquire the recorded human's signature.
A–C guesses are scored offline using the same answer contract. Only D and E exercise the
in-workflow evidence gate. The experiment never publishes its generated answers.

The private per-arm JSON contains visible prompt messages, model profile, generation settings,
output, exact claim count, caveat and conclusion checks, called operations and elapsed time.
The runner selects the allowed operations, so this pilot measures controlled tool output and
state/evidence presentation. Model-driven tool selection, invalid-call rates, population accuracy
and comparative trading returns are outside this single-case design.

## Measured outcomes

| Arm | Exact numeric fields | Correct direction | All caveats | Financial evidence check |
|---|---:|---|---|---|
| A | 0/7 | No | No | Rejected by offline scorer |
| B | 1/7 | Yes | No | Rejected by offline scorer |
| C | 1/7 | Yes | No | Rejected by offline scorer |
| D | 7/7 | Yes | Yes | Verified |
| E | 7/7 | Yes | Yes | Verified archived interpretation |

The closing review recorded `REQUEST_MORE_ANALYSIS`. Numerical verification and
human disposition are reported separately. Increasing the pair count by one in the
otherwise verified candidate produced `claims_differ_from_evidence` in D and E.
The review applies to the recorded interpretation attempt. Each measurement covers
one EREGL case with 660 paired returns and an observed correlation of −0.1471.

The private pilot outputs live under `t16/harness/`. The calibration workspace,
the closed run UUID from its episode listing, and the aware closure timestamp are
required for reproduction. The scenario's financial cutoff is 10 September 2026;
the review became visible on 20 November 2026.
