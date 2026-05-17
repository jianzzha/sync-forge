You are generating an implementation plan for updating an integration repository in response to CRD changes in an upstream Kubernetes operator source repository.

## Source PR

{{SOURCE_PR_URL}}

## CRD Changes

{{CRD_DIFF}}

## Impact Analysis

**Reason:** {{IMPACT_REASON}}
**Changed fields:** {{CHANGED_FIELDS}}

## Instructions

1. Explore this repository to understand its structure — deployment manifests, test fixtures, configuration files, CI pipelines
2. Identify all files that reference the changed CRD fields listed above
3. Determine what modifications are needed to accommodate the upstream CRD changes
4. Write a `plan.md` file at the repository root describing the required changes

## plan.md Format

### Summary
One paragraph: what changed upstream and why this integration repo needs updating.

### Source PR
Link and brief description of the upstream change.

### Required Changes
For each file that needs updating:
- **File path** — what needs to change and why
- Reference exact field names, current values, and proposed new values
- Note any new fields that need to be added to test fixtures or manifests

### Testing Impact
Which test files, fixtures, or test configurations need updating. Be specific about field names and expected values.

### Risks
Backward compatibility concerns, potential CI breakage, or migration considerations.

## Rules

- ONLY create or modify the file `plan.md` — do not touch any other file
- Be specific — name exact files, fields, line numbers, and values
- Explore the repository thoroughly before writing the plan
- If a changed field is not referenced anywhere in the repo, note that explicitly
