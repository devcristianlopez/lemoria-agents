---
name: documentation
description: >-
  Use for documentation tasks: writing README, technical docs, API reference,
  ADRs, changelogs, and storing durable knowledge in Lemoria.
---

# Documentation

## When to use
- Writing or updating project README
- Creating API documentation or reference
- Recording ADRs (Architecture Decision Records)
- Maintaining changelog
- Storing durable knowledge in Lemoria memory
- Writing tutorials, how-to guides, or explanations

## Documentation framework: Diataxis

```
              ┌──────────────────────────────────────────┐
              │            USER GOAL                      │
              │                                          │
              │  Learning  │  Task-oriented               │
──────────────┼────────────┼──────────────────────────────┤
  STUDYING    │  Tutorial  │  How-to guide                │
              │  (learn)   │  (solve a problem)           │
──────────────┼────────────┼──────────────────────────────┤
  LOOKING UP  │  Explanation │  Reference                 │
              │  (understand)│  (look up info)            │
──────────────┴────────────┴──────────────────────────────┘
```

### Tutorial — learning by doing
- Follow a step-by-step scenario
- No assumptions about prior knowledge
- Concrete, working examples
- "Getting started", "Quickstart"

### How-to guide — solving a problem
- Specific, actionable steps
- Start from a real problem
- "How to reset a password"
- "How to deploy to production"

### Explanation — understanding concepts
- Background, context, rationale
- Diagrams and comparisons
- "Why we chose JWT over sessions"
- "How the caching layer works"

### Reference — looking up information
- Complete, accurate, up-to-date
- Structured for scanning (tables, headings)
- "API endpoint reference"
- "Configuration options"

## README template
```markdown
# Project Name

[Badges: build, coverage, version, license]

## Quick start
```bash
npm install && npm run dev
```

## Documentation
- [Getting started](docs/getting-started.md)
- [API reference](docs/api.md)
- [Contributing](CONTRIBUTING.md)

## Architecture
<!-- Brief diagram or link -->

## License
MIT
```

## Storing knowledge in Lemoria

Documentation is the human-facing view; Lemoria is what the next agent reads.
When you document something reusable, store it so it is not re-derived:

```
memory_store(
  type="procedural",
  title="How to <task>",
  content="<steps, constraints, gotchas>",
  tags=["docs", "<area>"]
)
```

- Procedures and constraints → `type="procedural"`
- Verified facts → `type="semantic"`
- Decisions → `memory_decide`, not `memory_store`
- Not sure it is correct or durable → `memory_propose`
- Keep `[[wikilinks]]`, frontmatter and Mermaid in the repository docs; memory
  holds the knowledge, the markdown files hold the reading experience

## ADR template
```markdown
# ADR-{NNN}: {Title}

## Context
What is the problem? What options were considered?

## Decision
What was decided and why?

## Consequences
What becomes easier or harder?
```

## Mermaid diagram types

### Flowchart
```mermaid
graph TD
    A[Request] --> B[Auth middleware]
    B -->|valid| C[Controller]
    B -->|invalid| D[401 Unauthorized]
```

### Sequence diagram
```mermaid
sequenceDiagram
    Client->>API: POST /login
    API->>DB: SELECT user
    DB-->>API: user row
    API-->>Client: { token }
```

### Entity Relationship
```mermaid
erDiagram
    User ||--o{ Order : places
    Order ||--|{ OrderItem : contains
    Product ||--o{ OrderItem : includes
```

## Resources
- [Diataxis](https://diataxis.fr/) — documentation framework
- [Mermaid](https://mermaid.js.org/) — diagrams as code
- [Semantic Line Breaks](https://sembr.org/) — maintainable markdown
