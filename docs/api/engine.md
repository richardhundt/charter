# `charter.engine`

Pure, store-free peer-model protocol execution engine (`Engine`), outcome constants, typed data structures, and contract exceptions.

::: charter.engine
    options:
      show_submodules: false
      show_root_heading: false
      members:
        - Engine
        - EngineError
        - InvalidRecord
        - InvalidSeed
        - InvalidTemplate
        - InvalidValues
        - InvalidOutcome
        - UnknownRole
        - ACCEPTED
        - DUPLICATE
        - REFUSED
        - MALFORMED
        - CONFLICT
        - OUTCOMES
        - REASONS
        - PROBLEMS

## Engine data shapes (`charter.engine.types`)

::: charter.engine.types
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
      members:
        - Record
        - Cell
        - Template
        - Transaction
        - SentMessage
        - Accepted
        - Duplicate
        - Refused
        - Malformed
        - Conflict
        - StepResult
        - Reason
        - Problem
        - Collision
