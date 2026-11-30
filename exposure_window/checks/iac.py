"""Checks on infrastructure code: Terraform, Kubernetes manifests, Compose files,
Dockerfiles and CloudFormation.

These are pattern checks, not a full parser for any of these languages. They
look for well-known shapes, report the file and line, and use "check" rather
than "fail" wherever the code alone cannot settle the question.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import chain
from typing import Dict, Iterable, List, Optional, Tuple

from ..files import Repo, line_of
from ..model import CHECK, FAIL, NOT_MEASURED, PASS, Finding

RESOURCE_RE = re.compile(r'^[ \t]*resource\s+"([A-Za-z0-9_]+)"\s+"([^"]+)"\s*\{', re.M)
WORLD = frozenset({"0.0.0.0/0", "::/0", "*", "internet", "any"})
WEB_PORTS = (80, 443)
ADMIN_PORTS = {
    22: "SSH", 23: "Telnet", 3389: "RDP", 5900: "VNC", 2375: "Docker API", 2376: "Docker API",
    6443: "Kubernetes API", 10250: "kubelet", 3306: "MySQL", 5432: "PostgreSQL", 1433: "SQL Server",
    1521: "Oracle", 27017: "MongoDB", 6379: "Redis", 9200: "Elasticsearch", 5601: "Kibana",
    11211: "Memcached", 5984: "CouchDB", 9042: "Cassandra",
}
EDGE_PREFIXES = (
    "aws_cloudfront_distribution", "aws_wafv2_web_acl", "aws_waf_", "aws_wafregional_", "aws_shield_protection",
    "cloudflare_", "akamai_", "fastly_", "azurerm_cdn_frontdoor_", "azurerm_frontdoor",
    "azurerm_web_application_firewall_policy", "google_compute_security_policy", "incapsula_",
)
PUBLIC_LB_TYPES = frozenset({"aws_lb", "aws_alb", "aws_elb"})
LONG_LIVED_KEY_TYPES = frozenset({
    "aws_iam_access_key", "google_service_account_key",
    "azuread_application_password", "azuread_service_principal_password",
})
INSTANCE_TYPES = frozenset({"aws_instance", "aws_launch_template", "aws_launch_configuration",
                            "aws_spot_instance_request"})
DETECTION_TYPES = {
    "aws_": ("aws_guardduty_detector", "aws_guardduty_organization_configuration", "aws_securityhub_account"),
    "azurerm_": ("azurerm_security_center_subscription_pricing", "azurerm_sentinel_"),
    "google_": ("google_scc_",),
}
BACKUP_TYPES = frozenset({"aws_backup_vault", "azurerm_recovery_services_vault",
                          "azurerm_data_protection_backup_vault", "google_backup_dr_backup_vault"})
LOCK_TYPES = frozenset({"aws_backup_vault_lock_configuration", "aws_s3_bucket_object_lock_configuration"})
LOCK_BODY_RE = re.compile(r'object_lock_enabled\s*=\s*true|immutability\s*=\s*"Locked"'
                          r"|backup_minimum_enforced_retention_duration|is_locked\s*=\s*true")
ACTION_KEY = r'''(?:"Action"|\bAction|\bactions)\s*[:=]\s*(?:\[\s*)?'''
WILDCARD_ACTION_RE = re.compile(ACTION_KEY + r'''["']\*["']''')
SERVICE_WILDCARD_RE = re.compile(ACTION_KEY + r'''["'][a-z0-9-]+:\*["']''')
RESOURCE_STAR_RE = re.compile(r'''(?:"Resource"|\bResource|\bresources)\s*[:=]\s*(?:\[\s*)?["']\*["']''')
CFN_IMDS_RE = re.compile(r'''HttpTokens"?\s*:\s*["']?optional''')
PRIVILEGED_RE = re.compile(r"^\s*(privileged|hostNetwork|hostPID|hostIPC)\s*:\s*true\b", re.M)
COMPOSE_HOST_NET_RE = re.compile(r'''^\s*network_mode\s*:\s*["']?host["']?\s*$''', re.M)
IMAGE_RE = re.compile(r'''^\s*(?:-\s*)?image\s*:\s*["']?([^"'\s#]+)''', re.M)
FROM_RE = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", re.M | re.I)
DOCKERFILE_RE = re.compile(r"(^|/)(Dockerfile(\.[\w.-]+)?|[\w.-]+\.[Dd]ockerfile)$")
WORKLOAD_KINDS = frozenset({"Deployment", "StatefulSet", "DaemonSet", "Pod", "Job", "CronJob", "ReplicaSet"})
YAML_SUFFIXES = (".yaml", ".yml")
POLICY_SUFFIXES = (".tf", ".json", ".yaml", ".yml", ".template")
Ports = Optional[Tuple[Tuple[int, int], ...]]


@dataclass(frozen=True)
class Block:
    """One Terraform resource block."""

    path: str
    line: int
    rtype: str
    name: str
    body: str

    @property
    def where(self) -> str:
        return f"{self.path}:{self.line}"

    @property
    def label(self) -> str:
        return f"{self.rtype}.{self.name}"


@dataclass(frozen=True)
class Rule:
    """One network rule: its direction, whether it is open to the whole internet, and its ports.

    `ports` is None when the rule covers every port.
    """

    where: str
    label: str
    direction: str
    world: bool
    ports: Ports

    def covers(self, port: int) -> bool:
        return self.ports is None or any(lo <= port <= hi for lo, hi in self.ports)


# ---------------------------------------------------------------- Terraform reading

def block_end(text: str, open_index: int) -> int:
    """The index just after the brace that closes the one at open_index. Quoted strings are skipped."""
    depth, i, in_string = 0, open_index, False
    while i < len(text):
        ch = text[i]
        if in_string:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "{}":
            depth += 1 if ch == "{" else -1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def _block_at(path: str, text: str, m: re.Match) -> Block:
    start = m.end() - 1
    return Block(path, line_of(text, m.start()), m.group(1), m.group(2), text[start:block_end(text, start)])


def terraform_blocks(repo: Repo) -> List[Block]:
    texts = ((path, repo.text(path) or "") for path in repo.with_suffix(".tf"))
    return [_block_at(path, text, m) for path, text in texts for m in RESOURCE_RE.finditer(text)]


def nested_blocks(body: str, keyword: str) -> List[str]:
    pattern = re.compile(r"\b" + keyword + r"\s*\{")
    return [body[m.end() - 1:block_end(body, m.end() - 1)] for m in pattern.finditer(body)]


def attr(body: str, name: str) -> str:
    """The raw value of the first `name = value` line, or "" when there is none."""
    m = re.search(r"^\s*" + name + r"\s*=\s*(.+?)\s*$", body, re.M)
    return m.group(1) if m else ""


def strings_in(raw: str) -> List[str]:
    return re.findall(r'"([^"]*)"', raw)


def scalar(raw: str) -> str:
    return raw.strip().strip('"').strip().lower()


def number(body: str, name: str) -> Optional[int]:
    value = scalar(attr(body, name))
    return int(value) if value.lstrip("-").isdigit() else None


def _attr_values(body: str, name: str) -> List[str]:
    raw = attr(body, name)
    return [v.strip().lower() for v in strings_in(raw)] or [scalar(raw)]


def is_world(body: str, names: Iterable[str]) -> bool:
    return any(v in WORLD for v in chain.from_iterable(_attr_values(body, n) for n in names))


def port_spec(spec: str) -> Optional[Tuple[int, int]]:
    """'22' -> (22, 22); '80-443' -> (80, 443); '*' -> None (every port)."""
    spec = spec.strip()
    lo, _, hi = spec.partition("-")
    if lo.isdigit() and (not hi or hi.isdigit()):
        return int(lo), int(hi or lo)
    return None


def specs_to_ports(specs: List[str]) -> Ports:
    ranges = [port_spec(s) for s in specs]
    if not specs or any(r is None for r in ranges):
        return None
    return tuple(r for r in ranges if r is not None)


# ---------------------------------------------------------------- network rules

def _aws_ports(body: str) -> Ports:
    protocol = scalar(attr(body, "protocol") or attr(body, "ip_protocol"))
    low, high = number(body, "from_port"), number(body, "to_port")
    if protocol in ("-1", "all") or low is None:
        return None
    return ((low, high if high is not None else low),)


def _direction_rules(block: Block, direction: str) -> List[Rule]:
    cidrs = ("cidr_blocks", "ipv6_cidr_blocks")
    return [Rule(block.where, block.label, direction, is_world(nb, cidrs), _aws_ports(nb))
            for nb in nested_blocks(block.body, direction)]


def _aws_group_rules(block: Block) -> List[Rule]:
    return _direction_rules(block, "ingress") + _direction_rules(block, "egress")


def _aws_single_rule(block: Block) -> List[Rule]:
    if block.rtype == "aws_security_group_rule":
        direction = scalar(attr(block.body, "type"))
    else:
        direction = "ingress" if block.rtype.endswith("ingress_rule") else "egress"
    world = is_world(block.body, ("cidr_blocks", "ipv6_cidr_blocks", "cidr_ipv4", "cidr_ipv6"))
    return [Rule(block.where, block.label, direction, world, _aws_ports(block.body))]


def _gcp_rules(block: Block) -> List[Rule]:
    direction = "egress" if scalar(attr(block.body, "direction")) == "egress" else "ingress"
    ranges = "destination_ranges" if direction == "egress" else "source_ranges"
    allows = nested_blocks(block.body, "allow")
    ports = [specs_to_ports(strings_in(attr(a, "ports"))) for a in allows]
    merged = None if (not allows or any(p is None for p in ports)) else tuple(chain.from_iterable(ports))
    return [Rule(block.where, block.label, direction, is_world(block.body, (ranges,)), merged)]


def _azure_rule(where: str, label: str, body: str) -> List[Rule]:
    if scalar(attr(body, "access")) != "allow":
        return []
    direction = "egress" if scalar(attr(body, "direction")) == "outbound" else "ingress"
    prefix = "destination_address_prefix" if direction == "egress" else "source_address_prefix"
    specs = strings_in(attr(body, "destination_port_ranges")) or strings_in(attr(body, "destination_port_range"))
    return [Rule(where, label, direction, is_world(body, (prefix, prefix + "es")), specs_to_ports(specs))]


def _azure_rules(block: Block) -> List[Rule]:
    if block.rtype == "azurerm_network_security_rule":
        return _azure_rule(block.where, block.label, block.body)
    bodies = nested_blocks(block.body, "security_rule")
    return list(chain.from_iterable(_azure_rule(block.where, block.label, nb) for nb in bodies))


RULE_READERS = {
    "aws_security_group": _aws_group_rules,
    "aws_security_group_rule": _aws_single_rule,
    "aws_vpc_security_group_ingress_rule": _aws_single_rule,
    "aws_vpc_security_group_egress_rule": _aws_single_rule,
    "google_compute_firewall": _gcp_rules,
    "azurerm_network_security_rule": _azure_rules,
    "azurerm_network_security_group": _azure_rules,
}


def network_rules(blocks: List[Block]) -> List[Rule]:
    readers = (RULE_READERS[b.rtype](b) for b in blocks if b.rtype in RULE_READERS)
    return list(chain.from_iterable(readers))


def _admin_finding(rule: Rule) -> Optional[Finding]:
    if rule.ports is None:
        return Finding("blast.admin-port-open", FAIL, f"Every port open to the internet ({rule.label})", rule.where)
    names = sorted(f"{port} ({name})" for port, name in ADMIN_PORTS.items() if rule.covers(port))
    if not names:
        return None
    return Finding("blast.admin-port-open", FAIL,
                   f"Administrative port open to the internet: {', '.join(names)} ({rule.label})", rule.where)


def _serves_web(rule: Rule) -> bool:
    return rule.direction == "ingress" and rule.world and any(rule.covers(p) for p in WEB_PORTS)


def _public_web(rules: List[Rule], blocks: List[Block]) -> List[Tuple[str, str]]:
    """(where, label) for every rule or load balancer that serves the web to the whole internet."""
    web = [(r.where, r.label) for r in rules if _serves_web(r)]
    lbs = [(b.where, b.label) for b in blocks
           if b.rtype in PUBLIC_LB_TYPES and scalar(attr(b.body, "internal")) != "true"]
    return web + lbs


def has_edge(blocks: List[Block]) -> bool:
    return any(b.rtype.startswith(EDGE_PREFIXES) for b in blocks)


def _edge_findings(rules: List[Rule], blocks: List[Block]) -> List[Finding]:
    if has_edge(blocks):
        return [Finding("edge.edge-in-code", NOT_MEASURED,
                        "Edge resources found; whether each origin also answers direct requests is not measured")]
    return [Finding("edge.public-ingress-no-edge", CHECK,
                    f"Public web traffic reaches {label} with no edge or web application firewall in this code",
                    where) for where, label in _public_web(rules, blocks)]


def network_findings(blocks: List[Block]) -> List[Finding]:
    rules = network_rules(blocks)
    admin = [f for f in (_admin_finding(r) for r in rules if r.direction == "ingress" and r.world) if f]
    egress = [Finding("egress.open-egress", CHECK, f"All outbound traffic allowed to the internet ({r.label})",
                      r.where) for r in rules if r.direction == "egress" and r.world and r.ports is None]
    return _edge_findings(rules, blocks) + admin + egress


# ---------------------------------------------------------------- identity and instances

def _wildcard_resource_near(text: str, index: int) -> bool:
    return bool(RESOURCE_STAR_RE.search(text, max(0, index - 600), index + 600))


def _policy_findings(path: str, text: str) -> List[Finding]:
    wild = [Finding("blast.wildcard-action", FAIL, "A policy allows every action",
                    f"{path}:{line_of(text, m.start())}") for m in WILDCARD_ACTION_RE.finditer(text)]
    service = [Finding("blast.service-wildcard", CHECK, "A policy allows every action of a service on every resource",
                       f"{path}:{line_of(text, m.start())}")
               for m in SERVICE_WILDCARD_RE.finditer(text) if _wildcard_resource_near(text, m.start())]
    return wild + service


def _texts(repo: Repo, paths: List[str]) -> List[Tuple[str, str]]:
    return [(p, t) for p, t in ((p, repo.text(p)) for p in paths) if t]


def policy_findings(repo: Repo) -> List[Finding]:
    per_file = (_policy_findings(p, t) for p, t in _texts(repo, repo.with_suffix(*POLICY_SUFFIXES)))
    return list(chain.from_iterable(per_file))


def key_findings(blocks: List[Block]) -> List[Finding]:
    return [Finding("blast.long-lived-key", CHECK, f"Long-lived key created in code ({b.label})", b.where)
            for b in blocks if b.rtype in LONG_LIVED_KEY_TYPES]


def _imds_finding(block: Block) -> Optional[Finding]:
    tokens = scalar(attr(block.body, "http_tokens"))
    if tokens == "optional":
        return Finding("blast.imdsv1-allowed", FAIL,
                       f"Instance metadata service version 1 allowed ({block.label})", block.where)
    if not tokens:
        return Finding("blast.imds-unset", CHECK, f"Instance metadata version not set ({block.label})", block.where)
    return None


def _cfn_imds(path: str, text: str) -> List[Finding]:
    return [Finding("blast.imdsv1-allowed", FAIL, "Instance metadata service version 1 allowed",
                    f"{path}:{line_of(text, m.start())}") for m in CFN_IMDS_RE.finditer(text)]


def imds_findings(blocks: List[Block], repo: Repo) -> List[Finding]:
    tf = [f for f in (_imds_finding(b) for b in blocks if b.rtype in INSTANCE_TYPES) if f]
    files = _texts(repo, repo.with_suffix(".yaml", ".yml", ".json", ".template"))
    return tf + list(chain.from_iterable(_cfn_imds(p, t) for p, t in files))


# ---------------------------------------------------------------- containers and Kubernetes

def is_compose(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return name.endswith(YAML_SUFFIXES) and "compose" in name


def is_k8s(text: str) -> bool:
    return bool(re.search(r"^apiVersion\s*:", text, re.M) and re.search(r"^kind\s*:", text, re.M))


def container_files(repo: Repo) -> List[Tuple[str, str]]:
    """(path, text) for every Kubernetes manifest or Compose file."""
    return [(p, t) for p, t in _texts(repo, repo.with_suffix(*YAML_SUFFIXES)) if is_compose(p) or is_k8s(t)]


def _privileged_in(path: str, text: str) -> List[Finding]:
    flags = [Finding("blast.privileged-container", FAIL, f"Container setting `{m.group(1)}: true`",
                     f"{path}:{line_of(text, m.start())}") for m in PRIVILEGED_RE.finditer(text)]
    host = COMPOSE_HOST_NET_RE.finditer(text) if is_compose(path) else ()
    nets = [Finding("blast.privileged-container", FAIL, "Container on the host network (`network_mode: host`)",
                    f"{path}:{line_of(text, m.start())}") for m in host]
    return flags + nets


def privileged_findings(files: List[Tuple[str, str]]) -> List[Finding]:
    return list(chain.from_iterable(_privileged_in(p, t) for p, t in files))


def _kind(doc: str) -> str:
    m = re.search(r"^kind\s*:\s*(\w+)", doc, re.M)
    return m.group(1) if m else ""


def is_default_deny_egress(doc: str) -> bool:
    """A NetworkPolicy that selects every pod, covers Egress and allows no egress at all."""
    selects_all = re.search(r"podSelector\s*:\s*\{\s*\}", doc)
    covers_egress = re.search(r"policyTypes\s*:", doc) and re.search(r"\bEgress\b", doc)
    allows_some = re.search(r"^\s*egress\s*:\s*\n\s*-", doc, re.M)
    return bool(_kind(doc) == "NetworkPolicy" and selects_all and covers_egress and not allows_some)


def _documents(path: str, text: str) -> List[Tuple[str, str]]:
    return [(path, doc) for doc in re.split(r"^---\s*$", text, flags=re.M)]


def k8s_documents(files: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    return list(chain.from_iterable(_documents(p, t) for p, t in files if is_k8s(t)))


def k8s_egress_findings(docs: List[Tuple[str, str]]) -> List[Finding]:
    workloads = [path for path, doc in docs if _kind(doc) in WORKLOAD_KINDS]
    if not workloads:
        return []
    if any(is_default_deny_egress(doc) for _, doc in docs):
        return [Finding("egress.k8s-default-deny", PASS, "Kubernetes default-deny egress policy found")]
    return [Finding("egress.k8s-no-default-deny", CHECK,
                    "Kubernetes workloads with no default-deny egress policy in this code", workloads[0])]


def is_unpinned(ref: str) -> Optional[bool]:
    """True when an image names no version or digest, or uses `latest`; None when it cannot tell."""
    if "$" in ref or "{{" in ref:
        return None
    if "@sha256:" in ref:
        return False
    slash, colon = ref.rfind("/"), ref.rfind(":")
    if colon <= slash:
        return True
    return ref[colon + 1:].lower() == "latest"


def _dockerfile_refs(path: str, text: str) -> List[Tuple[str, str]]:
    """(where, image) for each FROM line that names an image rather than an earlier build stage."""
    stages, refs = set(), []
    for m in FROM_RE.finditer(text):
        image = m.group(1)
        if image.lower() != "scratch" and image not in stages:
            refs.append((f"{path}:{line_of(text, m.start())}", image))
        if m.group(2):
            stages.add(m.group(2))
    return refs


def _yaml_refs(path: str, text: str) -> List[Tuple[str, str]]:
    return [(f"{path}:{line_of(text, m.start())}", m.group(1)) for m in IMAGE_RE.finditer(text)]


def image_findings(repo: Repo, files: List[Tuple[str, str]]) -> List[Finding]:
    dockerfiles = _texts(repo, [f for f in repo.files if DOCKERFILE_RE.search(f)])
    refs = chain(chain.from_iterable(_dockerfile_refs(p, t) for p, t in dockerfiles),
                 chain.from_iterable(_yaml_refs(p, t) for p, t in files))
    return [Finding("patch.image-unpinned", CHECK, f"Image `{image}` has no fixed version or digest", where)
            for where, image in refs if is_unpinned(image)]


# ---------------------------------------------------------------- detection and backups

def _provider(rtype: str) -> str:
    return rtype.split("_", 1)[0] + "_"


PROVIDER_NAMES = {"aws_": "AWS", "azurerm_": "Azure", "google_": "Google Cloud"}


def _detection_finding(provider: str, uses: List[Block]) -> Finding:
    name = PROVIDER_NAMES[provider]
    if any(b.rtype.startswith(DETECTION_TYPES[provider]) for b in uses):
        return Finding("response.detection-in-code", PASS, f"Threat detection is defined for {name}")
    return Finding("response.no-detection-in-code", CHECK,
                   f"No threat detection defined for the {name} resources here", uses[0].where)


def detection_findings(blocks: List[Block]) -> List[Finding]:
    groups: Dict[str, List[Block]] = {}
    for block in blocks:
        groups.setdefault(_provider(block.rtype), []).append(block)
    return [_detection_finding(p, groups[p]) for p in DETECTION_TYPES if p in groups]


def _is_backup(block: Block) -> bool:
    named_backup = block.rtype == "aws_s3_bucket" and "backup" in (block.name + block.body).lower()
    return block.rtype in BACKUP_TYPES or named_backup


def backup_findings(blocks: List[Block]) -> List[Finding]:
    backups = [b for b in blocks if _is_backup(b)]
    if not backups:
        clouds = any(_provider(b.rtype) in DETECTION_TYPES for b in blocks)
        return [Finding("recovery.no-backups-in-code", NOT_MEASURED, "No backup resources in this code")] if clouds else []
    if any(b.rtype in LOCK_TYPES or LOCK_BODY_RE.search(b.body) for b in blocks):
        return [Finding("recovery.backups-immutable", PASS, "Backups have object lock or vault lock in this code")]
    return [Finding("recovery.backups-mutable", CHECK, f"Backups without object lock or vault lock ({b.label})",
                    b.where) for b in backups]


# ---------------------------------------------------------------- entry point

def check_iac(repo: Repo) -> List[Finding]:
    """Every infrastructure-code finding for one repository."""
    blocks = terraform_blocks(repo)
    files = container_files(repo)
    docs = k8s_documents(files)
    findings = (network_findings(blocks) + policy_findings(repo) + key_findings(blocks) + imds_findings(blocks, repo)
                + privileged_findings(files) + k8s_egress_findings(docs) + image_findings(repo, files)
                + detection_findings(blocks) + backup_findings(blocks))
    if not blocks and not files:
        findings.append(Finding("edge.no-iac", NOT_MEASURED, "No Terraform or Kubernetes code found"))
    return findings
