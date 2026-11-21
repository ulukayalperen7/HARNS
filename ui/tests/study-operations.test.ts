import test from "node:test"
import assert from "node:assert/strict"
import type { CatchUpRequest, StudyOperationView, WeekdayRequest } from "../src/lib/desktop.ts"
import { createStudySubmission, acceptStudyOperation, operationReport, operationLabel, canResumeOperation, sameMountOrigin, mergeStudyOperation } from "../src/lib/study-operations.ts"
const request: WeekdayRequest = { snapshot_id: "source", parameters: { start: "2024-01-01", split: "2024-03-01", as_of: "2024-06-01", per_side_cost_bps: "0" }, descriptive: true }
function view(): StudyOperationView { return { operation: { operation_id: "operation", submission_id: "submission", attempt_id: "server-attempt", kind: "weekday", request: structuredClone(request), origin: null, configuration: { key: "config", digest: "digest", size: 20 }, created_at: "2026-01-01" }, signal: null, status: "PREPARED", run: null, financial_receipt: null, error: null, report: null } }
test("lost registration acknowledgement retries the immutable submission, then resumes only its server operation", () => {
 const editable = structuredClone(request)
 const submission = createStudySubmission("submission", "weekday", editable, null)
 editable.parameters.as_of = "2026-01-01"
 assert.equal(submission.request.parameters.as_of, "2024-06-01")
 assert.equal(submission.operation_id, null)
 const accepted = acceptStudyOperation(submission, view())
 assert.equal(accepted.submission_id, "submission")
 assert.equal(accepted.operation_id, "operation")
 assert.deepEqual(acceptStudyOperation(accepted, view()), accepted)
})
test("changed request, origin, submission or operation receipts cannot rebind a pending action", () => {
 const submission = createStudySubmission("submission", "weekday", request, null)
 for (const mutate of [(v: StudyOperationView) => {v.operation.request.descriptive = false}, (v: StudyOperationView) => {v.operation.submission_id = "other"}, (v: StudyOperationView) => {v.operation.origin = {conversation_id:"old",turn_id:"old",handoff_id:"old"}}]) {
  const changed=view(); mutate(changed); assert.throws(() => acceptStudyOperation(submission, changed))
 }
 const accepted=acceptStudyOperation(submission,view());const replaced=view();replaced.operation.operation_id="other";assert.throws(()=>acceptStudyOperation(accepted,replaced))
})
test("recovered old conversation origins are never attached to fresh local conversations", () => {
 const operation=view();operation.operation.origin={conversation_id:"old",turn_id:"turn",handoff_id:"handoff"}
 assert.equal(sameMountOrigin(null,operation),false)
 const original=createStudySubmission("submission","weekday",request,operation.operation.origin)
 assert.equal(sameMountOrigin(original,operation),true)
 const changed=view();changed.operation.origin={...operation.operation.origin,conversation_id:"new"}
 assert.equal(sameMountOrigin(original,changed),false)
})
test("dispatch records uncertainty rather than live progress; terminal and unverified records never resume", () => {
 const operation=view();operation.signal={operation_id:"operation",action:"dispatch",at:"now"};operation.status="NEEDS_RECONCILIATION"
 assert.match(operationLabel(operation),/reconciliation/i);assert.doesNotMatch(operationLabel(operation),/running/i);assert.equal(canResumeOperation(operation),true)
 operation.run={run_id:"run",state:"FAILED"};assert.equal(canResumeOperation(operation),false)
 operation.status="UNVERIFIED";assert.equal(canResumeOperation(operation),false)
 operation.status="CANCELLED_BEFORE_DISPATCH";assert.equal(canResumeOperation(operation),false)
})
test("financial publication stays visible when its lifecycle report is unavailable", () => {
 const operation=view();operation.status="RETAINED";operation.financial_receipt={run_id:"run",attempt_id:"server-attempt",snapshot_ids:["source"],report:{key:"report",digest:"digest",size:20}}
 assert.equal(operationReport(operation),null);assert.match(operationLabel(operation),/financial result retained/i);assert.equal(canResumeOperation(operation),false)
 operation.run={run_id:"harness",state:"FAILED"};assert.equal(operationReport(operation),null);assert.doesNotMatch(operationLabel(operation),/mismatch/i)
})
test("only matching retained lifecycle reports can become conversation results, with failed/blocked status preserved", () => {
 const operation=view();operation.status="RETAINED";operation.run={run_id:"run",state:"FAILED",assessment:"BLOCKED_BY_DATA_QUALITY"};operation.report={view:{run:operation.run,result:null,analytical_state:null},report_html:"report",events:[]}
 assert.strictEqual(operationReport(operation),operation.report)
 operation.financial_receipt={run_id:"financial-calculation",attempt_id:"derived-financial-attempt",snapshot_ids:["source"],report:{key:"report",digest:"digest",size:20}}
 assert.strictEqual(operationReport(operation),operation.report)
 operation.report.view.run={run_id:"mismatched-harness",state:"FAILED"};assert.equal(operationReport(operation),null)
})

test("a discovery refresh without HTML preserves known receipts; unverified reads never expose a stale verified report", () => {
 const prior=view();prior.status="RETAINED";prior.run={run_id:"run",state:"FAILED"};prior.report={view:{run:prior.run,result:null,analytical_state:null},report_html:"retained",events:[]};prior.financial_receipt={run_id:"run",attempt_id:"server-attempt",snapshot_ids:["source"],report:{key:"report",digest:"digest",size:20}}
 const listed={...prior,report:null};const merged=mergeStudyOperation(prior,listed)
 assert.strictEqual(merged.report,prior.report);assert.strictEqual(merged.financial_receipt,prior.financial_receipt)
 const unverified=mergeStudyOperation(prior,{...listed,status:"UNVERIFIED",financial_receipt:null})
 const refreshed=mergeStudyOperation(unverified,{...listed,metadata_only:true})
 assert.equal(refreshed.status,"UNVERIFIED");assert.equal(mergeStudyOperation(refreshed,prior).status,"RETAINED")
 assert.equal(operationReport(unverified),null);assert.equal(unverified.financial_receipt?.run_id,"run");assert.equal(canResumeOperation(unverified),false)
})
test("a changed server creation attempt cannot replace an acknowledged operation", () => {
 const prepared=acceptStudyOperation(createStudySubmission("submission","weekday",request,null),view())
 const changed=view();changed.operation.attempt_id="replacement"
 assert.throws(()=>acceptStudyOperation(prepared,changed))
})

test("financial publication before lifecycle acknowledgement can reconcile without conflating identities", () => {
 const operation=view();operation.status="NEEDS_RECONCILIATION";operation.signal={operation_id:"operation",action:"dispatch",at:"now"}
 operation.run={run_id:"harness-run",state:"DATA_QUALITY_CHECKED"}
 operation.financial_receipt={run_id:"different-financial-run",attempt_id:"different-financial-attempt",snapshot_ids:["source"],report:{key:"report",digest:"digest",size:20}}
 assert.equal(canResumeOperation(operation),true)
 assert.match(operationLabel(operation),/financial result retained/i)
 assert.equal(operationReport(operation),null)
 operation.run={...operation.run,state:"FAILED"};assert.equal(canResumeOperation(operation),false)
 operation.financial_receipt.snapshot_ids=["wrong-source"];assert.match(operationLabel(operation),/mismatch/i)
})

test("a partial lifecycle report does not complete a dispatched operation or prevent explicit reconciliation", () => {
 const operation=view();operation.status="NEEDS_RECONCILIATION";operation.run={run_id:"harness",state:"DATA_QUALITY_CHECKED"}
 operation.report={view:{run:operation.run,result:null,analytical_state:null},report_html:"partial lifecycle",events:[]}
 assert.equal(operationReport(operation),null)
 assert.equal(canResumeOperation(operation),true)
 operation.run={...operation.run,state:"FAILED"};operation.report.view.run=operation.run
 assert.equal(canResumeOperation(operation),false)
 assert.equal(operationReport(operation),null)
})

test("changed lifecycle state or assessment invalidates a cached report on discovery", () => {
 const prior=view();prior.status="RETAINED";prior.run={run_id:"harness",state:"HUMAN_REVIEW_PENDING",assessment:"INCONCLUSIVE"}
 prior.report={view:{run:structuredClone(prior.run),result:{measurement:"retained"},analytical_state:"INVESTIGATE"},report_html:"prior report",events:[]}
 for (const run of [{...prior.run,state:"CANCELLED"},{...prior.run,assessment:"BLOCKED_BY_DATA_QUALITY"}]) {
  const updated=mergeStudyOperation(prior,{...prior,run,report:null})
  assert.equal(updated.report,null)
  assert.equal(operationReport(updated),null)
  assert.equal(operationReport({...prior,run}),null)
 }
})

test("a paged completed receipt without loaded HTML does not claim its report is unavailable", () => {
 const operation=view();operation.status="RETAINED";operation.run={run_id:"harness",state:"HUMAN_REVIEW_PENDING",assessment:"INCONCLUSIVE"}
 operation.financial_receipt={run_id:"financial",attempt_id:"derived",snapshot_ids:["source"],report:{key:"report",digest:"digest",size:20}}
 assert.match(operationLabel(operation),/human review pending/i)
 assert.doesNotMatch(operationLabel(operation),/unavailable/i)
})

test("catch-up recovery requires the exact ordered request and full financial source receipt", () => {
 const request: CatchUpRequest = { snapshot_ids:["source-b", "source-a", "source-c"], parameters:{start:"2024-01-01",as_of:"2026-01-01",split:null,lag_threshold:"0.05",reference:"selected_group"}, descriptive:false }
 const operation=view();operation.operation={...operation.operation,kind:"catch-up",request:structuredClone(request)}
 const submission=createStudySubmission("submission","catch-up",request,null)
 const prepared=acceptStudyOperation(submission,operation)
 const reordered=structuredClone(operation);reordered.operation.request={...request,snapshot_ids:[...request.snapshot_ids].reverse()}
 assert.throws(()=>acceptStudyOperation(prepared,reordered),/receipt does not match/i)
 operation.status="NEEDS_RECONCILIATION"
 operation.financial_receipt={run_id:"financial",attempt_id:"derived",snapshot_ids:[...request.snapshot_ids],report:{key:"report",digest:"digest",size:20}}
 assert.equal(canResumeOperation(operation),true)
 operation.run={run_id:"lifecycle",state:"HUMAN_REVIEW_PENDING",assessment:"INCONCLUSIVE"}
 operation.report={view:{run:operation.run,result:null,analytical_state:"INVESTIGATE"},report_html:"retained",events:[]}
 operation.status="RETAINED"
 assert.strictEqual(operationReport(operation),operation.report)
 for (const ids of [["source-a","source-b","source-c"],["source-b","source-a"],["source-b","source-a","another"]]) {
  operation.financial_receipt.snapshot_ids=ids
  assert.equal(operationReport(operation),null)
  assert.match(operationLabel(operation),/receipt mismatch/i)
 }
})
