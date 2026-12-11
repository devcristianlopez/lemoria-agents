# Third-party skills

The skills in `.opencode/skills/` that are not written by Lemoria are vendored
from upstream repositories, unmodified. Each file keeps its upstream
`SKILL.md`. Pinned to the commits below.

| Skill | Source | Commit | License |
|---|---|---|---|
| `test-driven-development` | [obra/superpowers](https://github.com/obra/superpowers) | `22f0b46` | MIT |
| `systematic-debugging` | [obra/superpowers](https://github.com/obra/superpowers) | `22f0b46` | MIT |
| `verification-before-completion` | [obra/superpowers](https://github.com/obra/superpowers) | `22f0b46` | MIT |
| `api-and-interface-design` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `performance-optimization` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `git-workflow-and-versioning` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `security-and-hardening` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `code-review-and-quality` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `documentation-and-adrs` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `frontend-ui-engineering` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8` | MIT |
| `frontend-design` | [anthropics/skills](https://github.com/anthropics/skills) | `c82f95b` | Apache-2.0 |
| `supabase-postgres-best-practices` | [supabase/agent-skills](https://github.com/supabase/agent-skills) | `c9be0e9` | MIT |

To update a vendored skill: replace its `SKILL.md` with the upstream file at a
new commit, update the row above, and rerun the tests.

`supabase-postgres-best-practices` is written for Postgres in general but was
maintained by Supabase; if a rule is Supabase-specific we trim it locally and
note the change here.
