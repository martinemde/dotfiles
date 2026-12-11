#!/usr/bin/env bats

@test "workflow security coverage reports policy through read-only GitHub boundary" {
  command -v python3 >/dev/null 2>&1 || skip "Python 3 is not installed"
  if [ -z "${BUN:-}" ]; then
    command -v bun >/dev/null 2>&1 || skip "Bun is not installed"
  fi
  run python3 "$BATS_TEST_DIRNAME/workflow_security_coverage.py"
  printf '%s\n' "$output"
  [ "$status" -eq 0 ]
}
