# Run the check in GitHub Actions

The repository is also a GitHub Action. It runs `check` without the machine
checks, writes a summary to the job page, and writes a SARIF report. It is
report-only by default: the job never fails on a finding, so you can see the
results before you decide to enforce them, as Andrew Baker advises.

```yaml
name: exposure-window
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
  security-events: write
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      - id: exposure
        uses: CodeTonight-SA/exposure-window@v0.1.0
      - uses: github/codeql-action/upload-sarif@915412ff23e8b7659517e607487dbeae018f2934 # v4.39.5
        with:
          sarif_file: ${{ steps.exposure.outputs.sarif-file }}
```

The two outside actions are pinned to a full commit, so a tag moved later
cannot change what runs. Pin this one the same way once you have read the
release you want; this prints the commit behind a tag:

```bash
gh api repos/CodeTonight-SA/exposure-window/commits/v0.1.0 --jq .sha
```

`fetch-depth: 0` gives the check the git history it needs to see how long each
lockfile has gone unchanged. Uploading SARIF puts the findings in the
repository's Security tab; drop that step if you only want the summary.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `path` | `.` | The folder to check |
| `report-only` | `true` | `false` fails the job when a finding needs action |
| `sarif-file` | `exposure-window.sarif` | Where the SARIF report goes |

The runner needs Python 3.9 or later, which GitHub's hosted runners have.
