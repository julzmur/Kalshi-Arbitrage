#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Ensure the Graphify knowledge-graph skill is available for this Claude Code
# session. Graphify turns the repo (code, docs, diagrams) into a queryable
# knowledge graph so the agent understands structure & rationale instead of
# re-reading files every session.
#
#   Project: https://github.com/safishamsi/graphify
#   Skill trigger (in Claude Code):  /graphify .
#
# This script is invoked by the SessionStart hook in .claude/settings.json.
# It is idempotent and intentionally quiet/non-fatal: a failure here must never
# block a session from starting.
# ---------------------------------------------------------------------------
set -u

# Already installed? Nothing to do.
if command -v graphify >/dev/null 2>&1; then
  exit 0
fi

# The PyPI package is temporarily named "graphifyy"; the CLI stays "graphify".
if command -v pipx >/dev/null 2>&1; then
  pipx install graphifyy >/dev/null 2>&1 || true
fi

if ! command -v graphify >/dev/null 2>&1; then
  python3 -m pip install --quiet --user graphifyy >/dev/null 2>&1 \
    || python3 -m pip install --quiet graphifyy >/dev/null 2>&1 \
    || true
fi

# Register the skill into ~/.claude/skills/graphify so /graphify is available.
if command -v graphify >/dev/null 2>&1; then
  graphify install >/dev/null 2>&1 || true
fi

exit 0
