# Product scope

HARNS supports auditable financial research from dated inputs. Its users can
compare instruments, investigate market behavior, evaluate historical strategies,
and inspect the evidence and assumptions behind each result.

- The Python core owns financial calculations, source eligibility and research
  persistence. Data and model providers integrate through bounded interfaces.
- The research harness controls tool access, validates plans, verifies structured
  claims, and records review and replay information for supported workflows.
- The local React desktop workspace, command line and MCP interface serve
  different entry points to the same research capabilities.
- Market data integrations carry their own timing, license and provenance
  requirements. Models and adapters can be evaluated independently of the core.

Current coverage and release limits are listed in [implementation status](implementation-status.md).
The [roadmap](roadmap.md) describes future integrations. Live order execution,
brokerage account access and autonomous trading are outside the current scope.
