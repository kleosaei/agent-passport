#!/usr/bin/env bash
# 30-second migration demo: validate -> export for a new agent -> quota routing -> acceptance quiz
set -e
cd "$(dirname "$0")/.."

echo "== 1. Validate the passport (structure + privacy scan) =="
python3 -m agent_passport validate examples/example.passport.json

echo
echo "== 2. Export a prompt pack for the receiving agent =="
python3 -m agent_passport export examples/example.passport.json --to codex --output /tmp/AGENTS.md
head -n 12 /tmp/AGENTS.md

echo
echo "== 3. Who should take the next coding task? (quota routing) =="
python3 -m agent_passport quota examples/example.passport.json --task "coding"

echo
echo "== 4. Acceptance quiz for the receiving agent =="
python3 -m agent_passport verify examples/example.passport.json --quiz /tmp/quiz.json
python3 -c "import json; q=json.load(open('/tmp/quiz.json')); print(q['questions'][0]['question'])"

echo
echo "Done. The new agent now knows the user, the rules, the open tasks - and proved it."
