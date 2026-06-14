# Graphify — Knowledge Graph for AI Coding Agents

[Graphify](https://github.com/safishamsi/graphify) is an open-source knowledge-graph skill
for Claude Code (and other AI coding agents). It parses this repository's **code, docs, and
diagrams** into a queryable knowledge graph using Tree-sitter, NetworkX, and Leiden
clustering. Instead of temporarily reading files each session, the agent gets a long-lived,
structured memory layer that shows which modules matter, which concepts are tightly
connected, which docs explain design rationale, and which parts of the system a change may
affect.

This is especially useful here, where the trading logic, strategy docs (`strategy.md`,
`RISK_MANAGEMENT.md`, `MARKET_MATCHING.md`, …) and the `kalshi-dashboard` app are tightly
interrelated — Graphify links the *why* in the docs to the *what* in the code.

## How it's wired into this repo

- **`.claude/settings.json`** registers a `SessionStart` hook.
- The hook runs **`.claude/setup-graphify.sh`**, which installs the `graphify` CLI + skill at
  the start of every Claude Code session — including web sessions, where the container is
  ephemeral and re-cloned fresh each time. The script is idempotent and non-fatal.
- **`graphify-out/`** (the generated graph) is git-ignored.

## Manual install (if you're not using the hook)

```bash
pip install graphifyy && graphify install
```

Notes from upstream:
- The PyPI package is temporarily named `graphifyy`; the CLI/skill stays `graphify`.
- On managed Python environments (e.g. macOS), prefer `pipx install graphifyy`.
- On Windows, ensure Python's `Scripts` dir is on `PATH`, or use `pipx`.
- Requires **Python 3.10+**.

## Usage (in Claude Code)

| Command | What it does |
|---------|--------------|
| `/graphify .` | Build / refresh the graph for the whole repo |
| `/graphify ./kalshi-dashboard` | Target a specific folder |
| `/graphify ./kalshi-dashboard --mode deep` | Aggressive edge extraction |
| `/graphify . --update` | Merge recent changes into the existing graph |
| `/graphify . --watch` | Auto-sync as files change |
| `/graphify . --wiki` | Generate an agent-navigable wiki |

## Output

Runs produce a `graphify-out/` directory:

- `graph.html` — interactive visualization
- `graph.json` — persistent graph data
- `GRAPH_REPORT.md` — analysis (key modules, clusters, hotspots)

## Suggested workflow

1. First time in a repo: `/graphify .` to build the baseline graph.
2. After significant changes: `/graphify . --update`.
3. Before a large refactor or review: open `graphify-out/GRAPH_REPORT.md` to see which
   communities/modules a change is likely to touch.
