# Workflow security decisions

Console-mode zizmor checks fail on findings without requiring GitHub Code Security.
SARIF mode alone does not provide that failure behavior.

Each repository owns its scanner workflow. PRs, default-branch pushes, and merge
queues run offline audits. Weekly and manual runs also check online advisories.
Unfiltered PR triggers avoid pending required checks caused by path filters.

The official action is commit-pinned. Its checked-in wheel requirements also pin
and hash-check the scanner, so a separate scanner version would duplicate that pin.
The existing action updater owns future changes to the action commit.

Direct-main repositories remain observe-only. Existing required checks do not,
by themselves, prove that a repository requires pull requests. The rollout does
not add a PR requirement or grant a new bypass.

The local coverage checker uses the existing `gh` identity and GET requests only.
It includes accessible owned forks and private repositories. Archived repositories
and repositories without active workflows are reported separately. Administrative
credentials do not belong in CI to make this account-wide audit possible.

Coverage is a static configuration check, not proof of clean findings or successful
bot execution. Custom scanner integrations, effective Renovate policy, unreadable
API results, and app-bound required checks need review. The checker reports those
as unresolved rather than treating them as absent or safe. Repository discovery
is limited to what the current credential can see.

Sources: [zizmor integrations](https://docs.zizmor.sh/integrations/) and
[GitHub branch rules](https://docs.github.com/en/rest/repos/rules).
