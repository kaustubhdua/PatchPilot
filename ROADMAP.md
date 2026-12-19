# Roadmap

PatchPilot is built in incremental, testable milestones. A checked item means the capability or artifact exists in the repository; it does not imply that the latest CI run is green or that production readiness has been independently verified.

## M0 — Reliable foundation
- [x] FastAPI API and Pydantic input limits
- [x] Enforce a 4 MB streamed request-body limit before JSON parsing
- [x] Deterministic baseline rules and evidence
- [x] Unit/API tests and CI workflow
- [x] Non-root container and health check
- [x] Architecture, threat-model and benchmark-methodology documents
- [x] Starter benchmark corpus and metric script
- [x] Additional parser regression tests
- [x] Manual GitHub Actions diff-analysis workflow
- [x] Scheduled dependency audit and basic secret-pattern check
- [x] Run CI and verify latest result (latest main commit passed CI and security checks)
- [x] Expand the starter corpus to 12 versioned synthetic rule-regression cases (does not establish production detection quality)
- [x] Expand real Git-generated diff fixture corpus with Unicode/space and tab/backslash path outputs
- [ ] Validate full hunk counts and truncation across the full Git diff grammar
- [x] Decode Git C-quoted UTF-8 paths and quoted file-header prefixes
- [x] Surface malformed and incomplete hunk counts as explicit per-file and report-level warnings
- [x] Expose explicit analysis completeness so partial diffs cannot masquerade as complete low-risk reports
- [x] Show parser-integrity warnings in CLI output and GitHub Actions summaries
- [x] Show risky finding source locations in CLI and GitHub Actions summaries
- [x] Pass PR numbers and base revisions through workflow environment variables rather than shell interpolation
- [x] Attach changed-file line locations to configured risky-pattern findings
- [ ] Review dependency-audit and secret-check workflows for false positives and operational fit

## M1 — Better diff intelligence
- [ ] Separate parser, rule interface, scoring and recommendation modules where useful
- [ ] Add language-aware and syntax-aware analysis
- [ ] Add rule configuration, stable metadata and severity/score explanations
- [ ] Add positive and negative fixtures for every rule
- [ ] Measure precision, recall, false-positive rate and latency on a labeled dataset
- [ ] Add suppressions with documented rationale and duplicate finding handling

## M2 — GitHub integration
- [x] Manual GitHub Actions workflow to analyze a selected diff and upload a report artifact
- [x] Automatically run on pull requests and publish a concise summary (implemented; end-to-end verification pending)
- [ ] Map findings to changed lines when supported by reliable evidence
- [ ] Validate fork permissions, oversized diffs and no-diff cases end to end
- [ ] GitHub App with minimum permissions and short-lived installation tokens, if needed
- [ ] Verify webhook signatures and make delivery handling idempotent if webhooks are used
- [ ] Handle pagination, rate limits, retries and unavailable patches

## M3 — Codebase context
- [x] Initial local Python AST module/symbol index and evidence-bearing import/call edges (prototype; limitations documented)
- [x] Initial reverse-dependency impact propagation with causal file paths and import-reachable test discovery (prototype)
- [ ] Resolve symbols and calls with lexical scope, aliases, relative imports, and framework-aware semantics
- [ ] Add TypeScript/JavaScript and additional language indexes
- [ ] Add API contracts, database lineage, route and user-journey relationships
- [ ] Versioned snapshots with retention and deletion controls

## M4 — Product experience
- [ ] Dashboard for repositories, pull requests and past analyses
- [ ] Evidence viewer with changed-line context
- [ ] Background jobs, progress states and retry visibility
- [ ] Authentication, authorization and audit events

## M5 — Assisted debugging
- [ ] Pluggable model-provider interface
- [ ] Retrieval-grounded diagnosis with file/line evidence
- [ ] Proposed patches and regression tests, always marked as suggestions
- [ ] Prompt-injection defenses and strict tool allowlists
- [ ] No automatic commit or merge without explicit approval

## M6 — Safe validation and release
- [ ] Disposable, isolated runners with CPU, memory, time and disk limits
- [ ] Compare changed-line test selection against consequence-graph test selection on historical regressions
- [ ] No ambient secrets; deny network access by default
- [ ] Representative benchmark dataset, baselines and reproducible evaluation
- [ ] Threat model, dependency scanning, observability and incident runbooks
- [ ] Staging deployment, backup/restore test if persistence is added, and documented limitations
- [ ] Public demo and short end-to-end walkthrough

## Release gate

A credible first public release should analyze a real authorized pull request, provide reproducible evidence for each finding, suggest relevant tests, pass CI, document known limitations, and never execute submitted code in the API process.
