# Manifest reference — version 1

Required fields: `schema_version` (integer 1), `project` (object with `name`, `version`, optional `owner`), `summary` (text).

Optional fields: `architecture`, `deployment`, `operations`, `limitations`, `next_steps` (arrays of text); `checks` (array of objects with `name`, `status`, optional `evidence`). PASS requires nonempty evidence text. Text values are single-line, nonempty, at most 4000 characters; arrays support at most 250 entries. UTF-8 JSON up to 1 MiB; duplicate keys and unknown fields are rejected.

Summary precedence: FAIL if any FAIL; PARTIAL if any PARTIAL or PENDING and no FAIL; PASS if at least one PASS and no FAIL/PARTIAL/PENDING; otherwise NOT_ASSESSED. NOT_APPLICABLE does not count as passing. These results reflect author declarations, not independent evidence verification.

The normalized JSON report adds a `check_summary` field. It is output, not an input manifest. Human-readable reports mark missing sections, owner and evidence as not provided. Errors return exit code 2; successful rendering or validation returns 0 regardless of declared check status. Do not use the CLI exit code as a deployment acceptance gate.
