# Reversible containment templates

Andrew Baker's fifth control is automatic containment that you can undo,
starting in month one. Start with actions that are cheap to reverse, because
that is where you build the confidence to automate more ([28 November, section
11][p28]). His comparison of the risks is blunt: "a reversible isolation of one
server is a far smaller risk than a human response that starts after the
attacker has already moved on" ([21 November, section 12][p21]).

Every template below is a pair: a **contain** step and the **undo** step that
reverses it, followed by a **verify** step that proves which state you are in.

> **Warning.** These commands change live systems. The exposure-window kit never
> runs them. Run them yourself, first on a pilot group that the system owners
> have approved, and rehearse the undo step before you need it.

Values in angle brackets, such as `<USER>`, are placeholders. Replace them with
your own values. The templates use the AWS CLI, `kubectl` and Microsoft Graph
PowerShell because their commands are public and stable. Other platforms have
equivalent actions.

## Before you automate anything

1. **Choose a pilot group** and get its owners to approve it.
2. **Write the rule for automation.** His rule sets automation by two things
   together: how confident the detection is, and how much business impact the
   isolation would cause ([21 November, section 12][p21]).

   | | Cheap to isolate | Isolation hurts a critical service |
   |---|---|---|
   | **High-confidence detection** | Contain automatically; an on-duty engineer confirms or reverses within minutes | A person decides first, fast |
   | **Lower-confidence detection** | A person decides first | A person decides first |

3. **Record every action** with who or what took it, when, and the undo command.
4. **Measure the time** from alert to containment in a tabletop exercise, and
   record the result with `exposure-window drill` (see below).

## 1. Deactivate a leaked AWS access key

Contain:

```bash
aws iam update-access-key --user-name <USER> --access-key-id <ACCESS_KEY_ID> --status Inactive
```

Undo:

```bash
aws iam update-access-key --user-name <USER> --access-key-id <ACCESS_KEY_ID> --status Active
```

Verify:

```bash
aws iam list-access-keys --user-name <USER>
```

The key's `Status` shows `Inactive` or `Active`. Deactivating is reversible.
Deleting the key is not, so delete it only after the incident is over and you
have replaced it.

## 2. Revoke the active sessions of an AWS IAM role

Credentials already issued to a role stay valid until they expire. This inline
policy denies every request made with credentials issued before the time you
write into it, which is the same mechanism as the "Revoke active sessions"
button in the IAM console.

Save this as `revoke-sessions.json`, with the current time in UTC:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "*",
      "Resource": "*",
      "Condition": {"DateLessThan": {"aws:TokenIssueTime": "<NOW_UTC_ISO8601>"}}
    }
  ]
}
```

First check that the role has no policy with this name already, so the undo
step cannot delete something it did not create:

```bash
aws iam get-role-policy --role-name <ROLE> --policy-name exposure-window-revoke-sessions
```

That command must fail with `NoSuchEntity`. If it succeeds, choose another
policy name and use it in all three steps.

Contain:

```bash
aws iam put-role-policy --role-name <ROLE> --policy-name exposure-window-revoke-sessions --policy-document file://revoke-sessions.json
```

Undo:

```bash
aws iam delete-role-policy --role-name <ROLE> --policy-name exposure-window-revoke-sessions
```

Verify:

```bash
aws iam list-role-policies --role-name <ROLE>
```

## 3. Isolate an Amazon EC2 instance

This template swaps the instance's security groups for an isolation group that
allows no traffic, and saves the old groups so the undo step can restore them.
Create the isolation group, with no inbound and no outbound rules, before you
need it.

Contain:

```bash
aws ec2 describe-instances --instance-ids <INSTANCE_ID> --query 'Reservations[].Instances[].SecurityGroups[].GroupId' --output text > sg-before-<INSTANCE_ID>.txt
test -s sg-before-<INSTANCE_ID>.txt && aws ec2 modify-instance-attribute --instance-id <INSTANCE_ID> --groups <ISOLATION_SG_ID>
```

The `test -s` guard stops the swap when the first command saved nothing,
because a swap without the saved groups could not be undone.

Undo:

```bash
aws ec2 modify-instance-attribute --instance-id <INSTANCE_ID> --groups $(cat sg-before-<INSTANCE_ID>.txt)
```

Verify:

```bash
aws ec2 describe-instances --instance-ids <INSTANCE_ID> --query 'Reservations[].Instances[].SecurityGroups[].GroupId' --output text
```

> **Caution.** Security groups track connections. A connection that was already
> open may survive the swap. If that matters, also block the traffic with a
> network ACL on the subnet, or take a snapshot and stop the instance.

## 4. Quarantine a Kubernetes pod

Apply this policy once, in each namespace you want to protect. It selects any
pod labelled `quarantine=true` and allows that pod no traffic. It works only if
your cluster's network plugin enforces network policies.

> **Caution.** Kubernetes network policies only ever add permission. If another
> policy already allows traffic to or from the pod, this policy does not take
> that permission away. Before you rely on this template, list the policies in
> the namespace with `kubectl -n <NAMESPACE> get networkpolicy` and check which
> of them select the pod. If any other policy selects it, use your network
> plugin's explicit deny rules instead. Calico and Cilium both support deny
> rules that can override allow rules; read your plugin's documentation on how
> it orders them.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: exposure-window-quarantine
  namespace: <NAMESPACE>
spec:
  podSelector:
    matchLabels:
      quarantine: "true"
  policyTypes:
    - Ingress
    - Egress
```

Contain:

```bash
kubectl -n <NAMESPACE> label pod <POD> quarantine=true
```

Undo:

```bash
kubectl -n <NAMESPACE> label pod <POD> quarantine-
```

Verify:

```bash
kubectl -n <NAMESPACE> get pod <POD> --show-labels
```

The label stays on the running pod. If the pod is replaced, the new pod does
not carry the label, so investigate the original before you delete it.

## 5. Disable a Microsoft Entra ID account and revoke its sessions

He links Microsoft's guidance, [Revoke user access in Microsoft Entra
ID](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access),
from his 17 November post. With Microsoft Graph PowerShell:

Contain:

```powershell
Update-MgUser -UserId <USER_PRINCIPAL_NAME> -AccountEnabled:$false
Revoke-MgUserSignInSession -UserId <USER_PRINCIPAL_NAME>
```

Undo:

```powershell
Update-MgUser -UserId <USER_PRINCIPAL_NAME> -AccountEnabled:$true
```

Verify:

```powershell
Get-MgUser -UserId <USER_PRINCIPAL_NAME> -Property AccountEnabled | Select-Object AccountEnabled
```

The undo step re-enables the account. Revoked sessions stay revoked, so the
user signs in again.

## 6. Isolate a laptop or server with your EDR

Most endpoint detection and response tools can cut a device off the network
while keeping its connection to the EDR console, so you can still investigate.
The action names differ by product:

| Product | Contain | Undo |
|---|---|---|
| CrowdStrike Falcon | Network contain | Lift containment |
| Microsoft Defender for Endpoint | Isolate device | Release from isolation |
| SentinelOne | Disconnect from network | Reconnect to network |

Verify from the console that the device shows as isolated, then try to reach it
from another machine.

## 7. Block a malicious domain at DNS or at the proxy

His checklist ends the hunt for attack-tool markers with "domains blocked at
DNS or proxy" ([17 November, section 7][p17]).

- **Contain:** add the domain to the block list of your DNS resolver or
  security service edge.
- **Undo:** remove the domain from the block list.
- **Verify:** from a managed device, look the domain up and confirm that you get
  the block response.

## Seal-off levels

He recommends a seal-off pre-built at five levels, each applied in one step and
reversed in one step, so that you can stop a breach without stopping the
business ([21 November, section 12][p21]):

1. a single server,
2. a group of servers,
3. one application,
4. a partner connection, and
5. a whole business area.

His target is to seal off the affected area within 15 minutes of detection. That
only works if each level was proven on test systems and then rehearsed in
regular breach drills, at least one of which starts from a compromised
engineer's laptop.

## Record your drills

Record each containment or restore drill so that the kit can measure drill age
instead of asking:

```bash
exposure-window drill add --kind containment --system "payments seal-off" --minutes 12 --result pass
```

The drill log is a small CSV file in your repository. The `check` command warns
when the last containment drill is older than 90 days, and fails when the last
restore drill is older than 183 days, which is his target of at least two
restores a year. When there is no drill log at all, `check` reports "not
measured" for both, never a pass or a fail, because it cannot see drills that
nobody recorded.

[p17]: https://andrewbaker.ninja/2026/11/17/artex-ai-cyber-attacks-whats-happening-and-how-to-defend-against-them/
[p21]: https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/
[p28]: https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/
