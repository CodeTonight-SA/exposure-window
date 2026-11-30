# Security

## Report a vulnerability

Report it privately through GitHub: open this repository's **Security** tab
and choose **Report a vulnerability**. Please do not open a public issue for a
security problem. Say what you did, what happened, and which version you used
(`exposure-window --version`).

## What counts as a vulnerability

The kit makes a short list of promises. A way to break any of them is a
vulnerability, and we treat it as one:

- **The checks change nothing.** No check edits, blocks or isolates anything.
  Only two commands write files, and only when asked: `drill add` appends to the
  drill log, and the installers, run with `--apply`, copy the skill into AI tool
  folders and keep any replaced copy in `~/.exposure-window/backups/`. The
  GitHub Action also writes its SARIF report, to the path its `sarif-file`
  input names, and the job summary.
- **The network is used in two places only.** `edge` resolves each host you
  name (at most 20) and sends one HTTPS request for `/` to each. With
  `--origin`, it also sends one request for `/` to the address you give, on
  ports 443 and 80. `window --github` reads alerts through your own `gh`
  command. Nothing else opens a connection, and a test enforces it.
- **A secret is never printed.** A secret found in code is shown only as
  `sha256:` and the first 12 hex digits of its hash, with its file and line.
- **The installers do nothing without `--apply`** (`-Apply` on Windows).
- **The GitHub Action never pastes an input into its script.** Inputs reach
  the script only as environment variables.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |

## Check a release before you trust it

Each release carries `SHA256SUMS` and a build provenance attestation. In the
folder where you downloaded the files:

```bash
shasum -a 256 -c SHA256SUMS      # on Linux, sha256sum -c SHA256SUMS
gh attestation verify exposure-window-skill-0.1.0.zip --repo CodeTonight-SA/exposure-window
```

A good attestation proves the file was built from this repository's tagged
commit by its release workflow. It does not prove the code is free of defects.
