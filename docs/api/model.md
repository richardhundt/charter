# `charter.model`

Immutable core protocol model, type definitions, value validation, canonical JSON serialization, and content hashing (Specification Part I, sections 5 and 6).

## Protocol (`charter.model.protocol`)

::: charter.model.protocol
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
      members:
        - Protocol

## Component models (`charter.model.models`)

::: charter.model.models
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
      members:
        - Adornment
        - Scalar
        - ScalarType
        - OptionalType
        - ListType
        - RefType
        - EnumType
        - StructField
        - StructType
        - RoleTypeDefinition
        - RoleDefinition
        - ParameterDefinition
        - MessageParameter
        - MessageDefinition
        - RuleBroken
        - Subject
        - SubjectKind
        - BUILTIN_ANNOTATIONS

## Value checking & normalization

::: charter.model.check
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3

::: charter.model.normal_form
    options:
      show_submodules: false
      show_root_heading: false
      heading_level: 3
