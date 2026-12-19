# Changelog

All notable changes to PatchPilot are documented here.

## Unreleased

### Added
- Add an opt-in local Python AST consequence analyzer with reverse import/call impact propagation and evidence-linked causal paths.
- Discover downstream test files and compare graph candidates with optional coverage.py per-test changed-line selection.
- Add a `patchpilot consequence` CLI command and document the prototype's language, confidence, and execution boundaries.
- Decode Git C-quoted paths with escaped UTF-8 bytes and strip quoted `a/` and `b/` prefixes correctly.
- Enforce a 4 MB request-body limit for analysis requests, including streamed bodies without Content-Length.\n- Expose an explicit completeness flag and warn that risk scores from malformed or incomplete diffs are partial.
- Include source file and new-line locations separately from evidence text for risky added-line findings.
- Expose malformed and incomplete diff hunk counts for each changed file.
- Include report-level analysis warnings when diff sections are malformed or incomplete.
- Display parser-integrity warnings in the web workbench, CLI, and GitHub Actions summary.
- Display risky finding source locations in CLI and GitHub Actions summaries.
- Avoid interpolating pull-request numbers and base SHAs directly into workflow shell commands.
- Add regression coverage for incomplete hunk reporting.

### Notes
- The warning is informational and does not reconstruct missing diff content.
- Results from malformed or incomplete hunks may contain partial statistics and findings.
