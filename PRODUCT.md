# exposure-window

- **Status:** infrastructure, since 2026-11-30. The kit is free and MIT-licensed,
  so nobody pays for it.
- **Users:** IT and security leads who must show a board how fast they close exposures.
- **Pitch:** Andrew Baker's six defence controls, as a read-only check any AI
  coding tool can run.
- **Already ships:** each check exists in OpenSSF Scorecard, Prowler, Checkov,
  Trivy, gitleaks or osv-scanner, and CIS CSAT scores controls by interview.
  The new part is his six-month programme and exposure window as one skill for
  every tool. Searched GitHub, agent-skill registries and the web on 2026-11-30.
- **Proof:** it never prints a secret it finds. Check: this prints `0` (grep
  then exits 1, which here means no secret was found).

  ```bash
  python3 -m exposure_window check tests/fixtures/insecure --no-host --format json | grep -c -F -f tests/fixtures/planted-secrets.txt
  ```

  That covers the three secrets planted there, in one output format. The unit
  tests cover all four formats and a private key generated at run time.
- **First minute:** ask your AI tool to check this repository against the six
  controls, or run `python3 -m exposure_window check .`.
- **Cut:** an MCP server, running installed scanners, JSON Schema files and an
  explainer page went to issues labelled `idea`.
- **Package:** one install line per tool in the README, and the release's skill
  zip for any other tool.
- **Store text:** Andrew Baker argues that the time an organisation takes to
  act is its main weakness. exposure-window checks a repository against his six
  controls, asks what no scan can see, and writes his nine monthly measures and
  a six-month plan. Read-only, free and MIT-licensed. Not endorsed by Andrew
  Baker or Capitec.
- **Price:** free (MIT). A paid service around it is a separate decision for the maintainers.
- **Stranger test:** five people outside CodeTonight, each on a different AI
  tool, get only the repository link. Pass: at least four install it and get a
  check and a scorecard with no help by 2027-01-31, each by their own report.
  Kill: two or fewer. Registered as H1091 in the maintainers' hypothesis ledger.
- **Not claimed:** that a pass proves a control works; that it finds every
  secret or weakness; that it replaces the scanners above; any review or
  endorsement by Andrew Baker or Capitec.
