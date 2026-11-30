# Sources

This kit is an independent reading of Andrew Baker's public writing. Andrew
Baker, Group CIO of Capitec, has not reviewed or endorsed it, and neither has
Capitec. Read his posts in full: they carry far more context, evidence and
nuance than this kit can.

## His posts

| Date | Post | What this kit takes from it |
|---|---|---|
| 17 November 2026 | [ARTEX AI Cyber Attacks: What's Happening and How to Defend Against Them][p17] | "If you can't see it, prove that you could"; the 11-row checklist with a "Done when" test on every row; policies in report-only mode before enforcement |
| 21 November 2026 | [South Africa's Cyber Hack Wave: AI Attackers Move in Minutes, Defenders Take Weeks][p21] | The three board tests with a clock; Eliminate, Isolate, Automate, Verify; patch targets by exploitability; the pre-built seal-off; the nine monthly measures |
| 28 November 2026 | [ARTEX Is Just the Beginning: The Next 6 to 12 Months of Autonomous Cyber Attacks][p28] | The forecast with confidence levels; the defensive time budget; the exposure window; the six-month programme in four workstreams; organisational latency as a vulnerability |
| Late November 2026 | His LinkedIn summary of the 28 November post | The six controls in six lines |

## How we quote him

We quote only short passages, each in quotation marks and linked to the post it
comes from. Every other sentence in this repository is our own paraphrase, and
any error in it is ours. If our reading and his words disagree, his words win.
Please open an issue so we can fix ours.

You can check every quotation yourself. This command fetches his three posts
and compares each quotation in this repository with them, word for word:

```bash
python3 scripts/verify_quotes.py
```

It checks each quotation against the post that the quotation links to, not
against all three, and prints OK, MISSING, NO LINK or OTHER for each one. NO
LINK means the quotation links to no source at all. OTHER means it links to a
source other than his posts, so it is listed but not checked. The script exits
1 if any quotation is MISSING or has NO LINK. It checks quotations of five or more words;
shorter quoted phrases and paraphrase are not checked.

## The primary reports he cites

His posts cite a long list of primary reports and press coverage. These are the
ones behind the parts of his advice that this kit uses, with the links as he
gave them:

- FBI, 13 November 2026: [Threat Overview of ARTEX Autonomous Penetration
  Testing Framework, FLASH-20261113-001](https://www.ic3.gov/csa/2026/261113.pdf)
  (TLP:CLEAR). He notes that the FBI asks for the time to detection and the time
  from detection to containment: the two halves of the exposure window.
- CISA: [Known Exploited Vulnerabilities
  catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), which
  his patch triage relies on.
- CrowdStrike: [VAPOR PANDA Uses AI Driven ARTEX to Scale a Global Espionage
  Campaign](https://www.crowdstrike.com/en-us/blog/vapor-panda-uses-artex-to-scale-global-campaign/),
  the source of his point that attackers hunt for hosts with no EDR sensor.
- Microsoft: [Storm-0940 uses ARTEX agentic AI in ConnectWise supply chain
  compromise](https://www.microsoft.com/en-us/security/blog/2026/10/21/storm-0940-uses-artex-agentic-ai-connectwise-supply-chain-compromise/).
- Check Point Research: [Hacking on Autopilot, Inside ARTEX Cybercrime
  Campaigns](https://research.checkpoint.com/2026/hacking-on-autopilot-inside-artex-cybercrime-campaigns/).
- Google Cloud: [M-Trends 2026](https://cloud.google.com/blog/topics/threat-intelligence/m-trends-2026?hl=en).
- OWASP Core Rule Set: [migrating CRS 3 to 4, configuration](https://coreruleset.org/20260406/migrating-crs-3-to-4-part-2-configuration/),
  behind his web application firewall checks.
- Microsoft Learn: [Revoke user access in Microsoft Entra
  ID](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access),
  behind his account containment step.

The full lists are at the end of each post.

## His own open-source tools

His public repositories are at
[github.com/andrewbakercloudscale](https://github.com/andrewbakercloudscale).
These four are the ones the kit refers to:

| Tool | Licence | What it does, in its own words |
|---|---|---|
| [sg-tightener](https://github.com/andrewbakercloudscale/sg-tightener) | MIT | Least-privilege AWS security groups from VPC flow logs |
| [aws-cli-zsp](https://github.com/andrewbakercloudscale/aws-cli-zsp) | MIT | Zero standing permissions for AWS on macOS: removes plaintext keys from `~/.aws` |
| [aws-org-level-risk-framework-reporting](https://github.com/andrewbakercloudscale/aws-org-level-risk-framework-reporting) | Apache-2.0 | Read-only organisational risk reports across an AWS Organization |
| [pi2s3](https://github.com/andrewbakercloudscale/pi2s3) | MIT | Block-level nightly backup of a Raspberry Pi to Amazon S3 |

This kit does not copy or bundle any of them. It links to them as examples.

## How the posts were read

The three posts were fetched on 30 November 2026. Claude Opus 5.5, the AI
model that drafted this kit with V>>, read the sections this kit relies on.
Every quotation can be checked against his posts with `scripts/verify_quotes.py`,
as described above. Six
short excerpts were also read by four outside AI models (DeepSeek V4 Pro, Grok
4.6, Gemini 4 Carbon and Qwen 3.7 Plus) as a cross-check. On the points we
compared, no reading contradicted the source. The machine readings are not
published here, and they are no substitute for reading his posts.

[p17]: https://andrewbaker.ninja/2026/11/17/artex-ai-cyber-attacks-whats-happening-and-how-to-defend-against-them/
[p21]: https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/
[p28]: https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/
