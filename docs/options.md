# Options for each control

Andrew Baker names products in his posts and says: "Where I name products, they
are examples of the category rather than endorsements, and there are other
credible options in each" ([28 November, section 11][p28]). This page follows
the same rule. Nothing here is an endorsement, and nobody paid for a mention.
Check each vendor's current terms yourself.

Products he names are marked "(named by him)". The open-source links and
licences are as GitHub reported them on 30 November 2026. "NOASSERTION" means
GitHub could not classify the licence, so read the project's own licence file.

## 1. An edge in front of everything internet-facing

Commercial examples:

- Cloudflare and Akamai (named by him)
- Amazon CloudFront with AWS WAF
- Azure Front Door with Azure Web Application Firewall
- Google Cloud Armor
- Fastly and Imperva

Open-source examples:

- [OWASP ModSecurity](https://github.com/owasp-modsecurity/ModSecurity)
  (Apache-2.0), a web application firewall engine, with the
  [OWASP Core Rule Set](https://github.com/coreruleset/coreruleset)
  (Apache-2.0), which his 17 November appendix uses
- [OWASP Coraza](https://github.com/corazawaf/coraza) (Apache-2.0), a web
  application firewall library compatible with ModSecurity rules

An open-source firewall that you run yourself does not absorb a flood of
machine-shaped traffic the way a large edge network does. Treat it as a
filter, not as capacity.

## 2. All user and workload traffic through a security service edge

Commercial examples:

- Netskope and Zscaler (named by him)
- Palo Alto Networks Prisma Access
- Cloudflare One
- Cisco Secure Access
- Microsoft Entra Internet Access

Open-source building blocks for workload egress (they do not replace a full
security service edge for laptops):

- [Smokescreen](https://github.com/stripe/smokescreen) (MIT), an egress proxy
  that only lets traffic out to destinations you allow
- [Cilium](https://github.com/cilium/cilium) (Apache-2.0) and
  [Calico](https://github.com/projectcalico/calico) (Apache-2.0), Kubernetes
  networking with egress network policies

## 3. Patch daily

Commercial examples:

- Tanium and Automox (named by him)
- Microsoft Intune
- AWS Systems Manager Patch Manager

Free and open-source examples:

- Dependabot, built into GitHub
- [Renovate](https://github.com/renovatebot/renovate) (AGPL-3.0), automated
  dependency updates
- [osquery](https://github.com/osquery/osquery) (NOASSERTION), which turns
  hosts into a queryable inventory, so finding every host that runs a given
  version becomes, in his words, "a query rather than a meeting" ([21
  November, section 8](https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/))
- [Trivy](https://github.com/aquasecurity/trivy) (Apache-2.0),
  [Grype](https://github.com/anchore/grype) (Apache-2.0) and
  [OSV-Scanner](https://github.com/google/osv-scanner) (Apache-2.0), which find
  known-vulnerable packages in code, images and file systems
- The CISA [Known Exploited Vulnerabilities catalogue][kev], free data for
  triage by evidence

## 4. Shrink the blast radius

Commercial examples:

- Illumio and Akamai Guardicore Segmentation, for segmentation
- Cloud identity tools such as AWS IAM Access Analyzer, for unused and broad
  permissions

Open-source examples:

- [SPIRE](https://github.com/spiffe/spire) (Apache-2.0), workload identities
  instead of long-lived keys
- [OpenBao](https://github.com/openbao/openbao) (MPL-2.0), short-lived secrets
  issued on request
- [BloodHound Community Edition](https://github.com/SpecterOps/BloodHound)
  (Apache-2.0), which maps the attack paths a compromised account could follow
- [Prowler](https://github.com/prowler-cloud/prowler) (Apache-2.0) and
  [Checkov](https://github.com/bridgecrewio/checkov) (Apache-2.0), which check
  cloud accounts and infrastructure code for broad permissions and exposure
- [Gitleaks](https://github.com/gitleaks/gitleaks) (MIT), a fuller secret
  scanner than the one in this kit

His own [sg-tightener](https://github.com/andrewbakercloudscale/sg-tightener)
(MIT) replaces broad security-group ranges with the fewest IP ranges that cover
real traffic, using VPC flow logs. His
[aws-cli-zsp](https://github.com/andrewbakercloudscale/aws-cli-zsp) (MIT)
removes plaintext keys from `~/.aws` on macOS and unlocks short sessions with
Touch ID.

## 5. Shrink the response time

Commercial examples:

- Endpoint detection and response: CrowdStrike Falcon (used in his appendices),
  Microsoft Defender for Endpoint and SentinelOne
- Automation of the response: CrowdStrike Falcon Fusion (used in his
  appendices), Tines and Torq

Open-source examples:

- [Wazuh](https://github.com/wazuh/wazuh) (NOASSERTION), host security
  monitoring
- [Velociraptor](https://github.com/Velocidex/velociraptor) (NOASSERTION),
  endpoint investigation and response
- [OpenCanary](https://github.com/thinkst/opencanary) (BSD-3-Clause), decoy
  services that raise an alert when touched
- [Shuffle](https://github.com/Shuffle/Shuffle) (AGPL-3.0), workflow
  automation for security response

Whatever you choose, give defensive automation tightly limited permissions and a
full audit trail. He treats defensive AI as privileged infrastructure.

## 6. Immutable, isolated backups, and practised restores

Commercial examples:

- Rubrik and Cohesity (named by him)
- Veeam
- AWS Backup with Vault Lock, and Azure Backup with immutable vaults

Open-source examples, which need storage with object lock (such as Amazon S3
Object Lock) to make the copies immutable:

- [restic](https://github.com/restic/restic) (BSD-2-Clause)
- [BorgBackup](https://github.com/borgbackup/borg) (NOASSERTION)
- [Kopia](https://github.com/kopia/kopia) (Apache-2.0)

His own [pi2s3](https://github.com/andrewbakercloudscale/pi2s3) (MIT) backs a
Raspberry Pi up to Amazon S3 nightly and restores it to new hardware in one
command.

## Across all six

- [OpenSSF Scorecard](https://github.com/ossf/scorecard) (Apache-2.0) checks a
  repository's security practices.
- His [aws-org-level-risk-framework-reporting](https://github.com/andrewbakercloudscale/aws-org-level-risk-framework-reporting)
  (Apache-2.0) produces read-only organisational risk reports for an AWS
  Organization.

[p28]: https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/
[kev]: https://www.cisa.gov/known-exploited-vulnerabilities-catalog
