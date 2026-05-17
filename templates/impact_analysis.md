You are analyzing a CRD (Custom Resource Definition) change to determine if it requires updates to an integration repository that deploys and tests a Kubernetes operator.

## CRD Diff

{{CRD_DIFF}}

## Instructions

Analyze the diff above. Determine whether this CRD change is **impactful** — meaning it would require updates to deployment manifests, test fixtures, or configuration in an integration repository.

**Impactful changes** (require updates):
- Schema field additions, removals, or type changes
- Enum value additions or removals
- Validation rule changes (min/max, pattern, format)
- Required field additions or removals
- API version changes
- Default value changes
- Structural changes (new nested objects, changed array items)

**Non-impactful changes** (do NOT require updates):
- Description or comment-only updates
- Formatting or whitespace changes
- Internal annotation changes
- Documentation field updates

Return your analysis as a single JSON object (no markdown fences, no extra text):

{"impact": true, "reason": "Brief explanation of what changed", "changed_fields": ["spec.fieldA", "spec.fieldB"]}

If no impact: {"impact": false, "reason": "Only description updates", "changed_fields": []}
