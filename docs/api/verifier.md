# `charter.verifier`

Reference static verifier for LoST safety and completion under asynchronous, out-of-order message delivery (Specification Part I, section 8).

## Verdict construction (`charter.verifier.verdict`)

::: charter.verifier.verdict
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
      members:
        - verdict
        - completes
        - RunNotReplayed
        - VERIFIER
        - TRANSFER
        - FIRST_RECORD

## State-space & constraint search (`charter.verifier.search`)

::: charter.verifier.search
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
      members:
        - verdicts
        - Safety
        - Liveness
        - Verdict
        - Life
        - LivenessBy
        - Reason
        - NoVerdict
