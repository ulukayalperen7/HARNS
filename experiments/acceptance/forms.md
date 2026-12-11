# Native study verification

Run with the desktop Python environment on a Mac with a graphical session, the
built frontend and the private T13 calibration workspace. Both commands take a
consistent database backup, verify artifact digests in a separate restored copy
and start the production pywebview launcher against that copy. Use a new
private output path for each run.

```sh
npm --prefix ui run build
desktop=ui/desktop/.venv/bin/python
workspace_root="$HOME/Library/Application Support/HARNS"
"$desktop" experiments/acceptance/forms.py "$workspace_root/t13/calibration-workspace" "$workspace_root/t16/forms"
"$desktop" experiments/acceptance/forms.py "$workspace_root/t13/calibration-workspace" "$workspace_root/t16/forms-variant" --variant
```

The driver selects the five retained T13 question configurations, fills their
rendered native-window controls and presses each form's submit button. It checks
the new durable operation's submitted request and History entry, captures the
SHA-256 of the report shown in the iframe, and reopens the operation through a
fresh desktop API instance. The reopened report must match the displayed bytes
and its source snapshot IDs must match the financial receipt. `forms.json`
records operation and financial identities, report digests and assessments
outside Git.

The macOS verification submitted technical, catch-up, weekday, disclosure and FX
forms, then submitted all five in reverse order in a separate workspace. The
changed-input run exchanged the technical and weekday stocks, used the
TUPRS/PETKM/SASA group for catch-up, exchanged the order of disclosure peers,
and used ASELS with a February 2024 start for FX. The technical, weekday,
catch-up and disclosure cutoffs moved to May 8, 2026. All ten displayed reports
matched their reopened copies and yielded `INCONCLUSIVE`. The disclosure
cutoff excluded three outcomes for a later filing and two incomplete horizons.
All five excluded outcomes retained null returns and differences.

## Native model interpretations

Use two separate copies of the completed first form run to exercise the same
five lifecycle IDs. Each arm opens History, inspects each run, commits the study
evidence and clicks **Generate local interpretation**. The production launcher
starts the selected local model. The fixture captures the status, attempt,
selected model and request digest from the rendered result panel, then checks
them against the reopened receipt and the saved response. Each private
`interpretations.json` records the model identity, accepted or rejected state,
reason, evidence and artifact digests. The paired check matches each run, its evidence
and the non-model request digest across arms, and writes `comparison.json`.

```sh
"$desktop" experiments/acceptance/forms_models.py "$workspace_root/t16/forms" "$workspace_root/t16/forms-base"
"$desktop" experiments/acceptance/forms_models.py "$workspace_root/t16/forms" "$workspace_root/t16/forms-adapted" \
  --study-adapter "$workspace_root/t14/kaggle-mlx/adapter" --base-results "$workspace_root/t16/forms-base"
```

On the five fresh native reports, the base and adapter each verified three
interpretations. Both verified catch-up and FX and rejected the disclosure
majority label. The adapter verified the technical conclusion and lost the
weekday holdout conclusion. In all ten attempts the displayed model identity,
attempt ID, request digest and verification outcome matched the reopened
record. For each pair, both arms used the same lifecycle ID, evidence digest
and request content after removal of the model profile. These five cases use
the current desktop prompts and newly submitted studies.
