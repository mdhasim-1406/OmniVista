# Investigation Pipeline

The pipeline executes sequential stages with trace recording per stage.

## Stage Contracts

- Every stage implements `should_execute`, `execute`, and `rollback`.
- Stages mutate `StageContext` and append trace steps via `TraceBuilder`.
- `PipelineAbortError` stops gracefully (e.g., cache hit in memory lookup).
- For critical incidents, stage failures raise `PipelineStageError`.

## Inputs and Outputs

- Input: incident data (`raw_error`, repo/branch, metadata).
- Intermediate: classification, similar incidents, commit context, hypotheses.
- Output: root cause, fix suggestion, confidence, and persisted trace/hypotheses.
