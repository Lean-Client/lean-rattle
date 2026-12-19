#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C

# Check the inventory of public definitions and results. Correspondence of
# meanings is for human review. Each checker proves its own statements.
diff -u <(awk '/^(def|theorem) / {print $2}' Settlement.lean | sort) \
        <(awk '/^pub / {print $2}' src/Lib.antt | sort)

# Treat incomplete terms as errors. Inspect every theorem's dependencies.
{
  cat Settlement.lean
  awk '/^theorem / {print "#print axioms Settlement."$2}' Settlement.lean
} | elan run leanprover/lean4:v4.36.0 lean -DwarningAsError=true --stdin | awk '
  { print }
  /^.Settlement\.[a-zA-Z]+. does not depend on any axioms$/ { count++; next }
  /^.Settlement\.[a-zA-Z]+. depends on axioms: \[/ {
    sub(/^.*\[/, ""); sub(/\]$/, "")
    n = split($0, deps, ", ")
    for (i = 1; i <= n; i++)
      if (deps[i] !~ /^(propext|Classical\.choice|Quot\.sound)$/) bad = 1
    count++
  }
  END { if (bad || count != 19) exit 1 }
'

"${ANTT:-antt}" check --no-cache --process-memory 4GiB -j 2 src
