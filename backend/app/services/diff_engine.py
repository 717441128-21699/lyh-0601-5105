import re
import difflib
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field

from app.models.change import ChangeType, RiskLevel, ChangeModule
from app.core.config import settings
from app.core.logging import logger


@dataclass
class DiffLineDetail:
    change_type: ChangeType
    line_number_old: Optional[int] = None
    line_number_new: Optional[int] = None
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    context_before: List[str] = field(default_factory=list)
    context_after: List[str] = field(default_factory=list)
    module: ChangeModule = ChangeModule.OTHER
    risk_level: RiskLevel = RiskLevel.INFO
    risk_score: float = 0.0
    matched_patterns: List[str] = field(default_factory=list)


MODULE_PATTERNS = [
    (ChangeModule.INTERFACE, [r'^interface\s+', r'^ ip address\s+', r'^ duplex\s+', r'^ speed\s+', r'^ description\s+']),
    (ChangeModule.ROUTING, [r'^router\s+', r'^ network\s+', r'^ip route\s+', r'^router ospf', r'^router bgp', r'^router eigrp']),
    (ChangeModule.SECURITY, [r'^enable\s+(password|secret)', r'^username\s+.*password', r'^aaa\s+', r'^service password-encryption']),
    (ChangeModule.ACL, [r'^access-list\s+', r'^ip access-list\s+', r'^permit\s+', r'^deny\s+']),
    (ChangeModule.NAT, [r'^ip nat\s+', r'^ip nat inside', r'^ip nat outside']),
    (ChangeModule.VPN, [r'^crypto\s+', r'^tunnel\s+', r'^ipsec\s+', r'^isakmp\s+']),
    (ChangeModule.QOS, [r'^policy-map\s+', r'^class-map\s+', r'^service-policy\s+', r'^priority\s+', r'^bandwidth\s+']),
    (ChangeModule.SYSTEM, [r'^hostname\s+', r'^version\s+', r'^no ip http server', r'^ip http server', r'^clock timezone', r'^logging\s+']),
    (ChangeModule.USER, [r'^username\s+', r'^privilege\s+', r'^role\s+']),
    (ChangeModule.SNMP, [r'^snmp-server\s+']),
    (ChangeModule.LOGGING, [r'^logging\s+']),
    (ChangeModule.NTP, [r'^ntp\s+', r'^clock\s+']),
    (ChangeModule.DNS, [r'^ip name-server\s+', r'^ip domain-name\s+']),
]


RISK_PATTERNS = [
    (RiskLevel.CRITICAL, 100.0, r'permit\s+ip\s+any\s+any', "开放所有IP访问"),
    (RiskLevel.CRITICAL, 95.0, r'access-list.*permit.*any.*eq\s+(23|3389|445|135|139|4444)', "开放高危端口"),
    (RiskLevel.CRITICAL, 90.0, r'username.*password.*level\s+15', "创建管理员用户"),
    (RiskLevel.CRITICAL, 85.0, r'enable\s+password\s+(?!secret)', "明文enable密码"),
    (RiskLevel.HIGH, 80.0, r'ip\s+http\s+server', "启用HTTP服务"),
    (RiskLevel.HIGH, 75.0, r'line\s+vty\s+.*transport\s+input\s+telnet', "启用Telnet"),
    (RiskLevel.HIGH, 70.0, r'no\s+service\s+password\s+encryption', "关闭密码加密"),
    (RiskLevel.HIGH, 65.0, r'username.*secret.*0\s+', "明文用户密码"),
    (RiskLevel.MEDIUM, 50.0, r'interface.*no\s+shutdown', "启用接口"),
    (RiskLevel.MEDIUM, 45.0, r'ip\s+route\s+0\.0\.0\.0', "修改默认路由"),
    (RiskLevel.MEDIUM, 40.0, r'router\s+(ospf|bgp|eigrp)', "修改路由协议"),
    (RiskLevel.MEDIUM, 35.0, r'access-list.*permit', "添加访问控制规则"),
    (RiskLevel.LOW, 20.0, r'^description\s+', "修改描述"),
    (RiskLevel.LOW, 15.0, r'^hostname\s+', "修改主机名"),
    (RiskLevel.LOW, 10.0, r'^(speed|duplex)\s+', "修改接口速率/双工"),
    (RiskLevel.INFO, 5.0, r'^!', "注释变化"),
]


class ConfigDiffEngine:
    def __init__(self):
        self.high_risk_patterns = [re.compile(p, re.IGNORECASE) for p in settings.HIGH_RISK_PATTERNS]

    def detect_module(self, line: str) -> ChangeModule:
        for module, patterns in MODULE_PATTERNS:
            for pattern in patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    return module
        return ChangeModule.OTHER

    def evaluate_risk(self, line: str, change_type: ChangeType) -> Tuple[RiskLevel, float, List[str]]:
        max_risk_level = RiskLevel.INFO
        max_risk_score = 0.0
        matched = []

        for risk_level, score, pattern, desc in RISK_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                matched.append(desc)
                if score > max_risk_score:
                    max_risk_level = risk_level
                    max_risk_score = score

        if change_type == ChangeType.DELETED:
            max_risk_score = max_risk_score * 0.7

        return max_risk_level, max_risk_score, matched

    def compute_diff(self, old_config: Optional[str], new_config: str) -> List[DiffLineDetail]:
        diffs: List[DiffLineDetail] = []

        old_lines = old_config.split('\n') if old_config else []
        new_lines = new_config.split('\n')

        old_context = self._get_line_context(old_lines)
        new_context = self._get_line_context(new_lines)

        differ = difflib.SequenceMatcher(a=old_lines, b=new_lines)

        for tag, i1, i2, j1, j2 in differ.get_opcodes():
            if tag == 'equal':
                continue
            elif tag == 'delete':
                for idx in range(i1, i2):
                    line = old_lines[idx]
                    risk_level, risk_score, patterns = self.evaluate_risk(line, ChangeType.DELETED)
                    module = self.detect_module(line)
                    diffs.append(DiffLineDetail(
                        change_type=ChangeType.DELETED,
                        line_number_old=idx + 1,
                        old_content=line,
                        context_before=old_context.get(idx - 2, [])[:2],
                        context_after=old_context.get(idx + 1, [])[:2],
                        module=module,
                        risk_level=risk_level,
                        risk_score=risk_score,
                        matched_patterns=patterns
                    ))
            elif tag == 'insert':
                for idx in range(j1, j2):
                    line = new_lines[idx]
                    risk_level, risk_score, patterns = self.evaluate_risk(line, ChangeType.ADDED)
                    module = self.detect_module(line)
                    diffs.append(DiffLineDetail(
                        change_type=ChangeType.ADDED,
                        line_number_new=idx + 1,
                        new_content=line,
                        context_before=new_context.get(idx - 2, [])[:2],
                        context_after=new_context.get(idx + 1, [])[:2],
                        module=module,
                        risk_level=risk_level,
                        risk_score=risk_score,
                        matched_patterns=patterns
                    ))
            elif tag == 'replace':
                old_range = list(range(i1, i2))
                new_range = list(range(j1, j2))
                max_len = max(len(old_range), len(new_range))

                for i in range(max_len):
                    if i < len(old_range) and i < len(new_range):
                        old_line = old_lines[old_range[i]]
                        new_line = new_lines[new_range[i]]
                        risk_level, risk_score, patterns = self.evaluate_risk(
                            new_line, ChangeType.MODIFIED
                        )
                        module = self.detect_module(new_line)
                        if module == ChangeModule.OTHER:
                            module = self.detect_module(old_line)
                        diffs.append(DiffLineDetail(
                            change_type=ChangeType.MODIFIED,
                            line_number_old=old_range[i] + 1,
                            line_number_new=new_range[i] + 1,
                            old_content=old_line,
                            new_content=new_line,
                            context_before=old_context.get(old_range[i] - 2, [])[:2],
                            context_after=new_context.get(new_range[i] + 1, [])[:2],
                            module=module,
                            risk_level=risk_level,
                            risk_score=risk_score,
                            matched_patterns=patterns
                        ))
                    elif i < len(old_range):
                        line = old_lines[old_range[i]]
                        risk_level, risk_score, patterns = self.evaluate_risk(line, ChangeType.DELETED)
                        module = self.detect_module(line)
                        diffs.append(DiffLineDetail(
                            change_type=ChangeType.DELETED,
                            line_number_old=old_range[i] + 1,
                            old_content=line,
                            module=module,
                            risk_level=risk_level,
                            risk_score=risk_score,
                            matched_patterns=patterns
                        ))
                    else:
                        line = new_lines[new_range[i]]
                        risk_level, risk_score, patterns = self.evaluate_risk(line, ChangeType.ADDED)
                        module = self.detect_module(line)
                        diffs.append(DiffLineDetail(
                            change_type=ChangeType.ADDED,
                            line_number_new=new_range[i] + 1,
                            new_content=line,
                            module=module,
                            risk_level=risk_level,
                            risk_score=risk_score,
                            matched_patterns=patterns
                        ))

        return diffs

    def _get_line_context(self, lines: List[str]) -> Dict[int, List[str]]:
        context = {}
        for i, line in enumerate(lines):
            context[i] = lines[max(0, i - 5):i]
        return context

    def summarize_diff(self, diffs: List[DiffLineDetail]) -> Dict:
        added = sum(1 for d in diffs if d.change_type == ChangeType.ADDED)
        modified = sum(1 for d in diffs if d.change_type == ChangeType.MODIFIED)
        deleted = sum(1 for d in diffs if d.change_type == ChangeType.DELETED)

        risk_counts = {}
        module_counts = {}
        max_risk = RiskLevel.INFO
        max_risk_score = 0.0

        for d in diffs:
            risk_counts[d.risk_level.value] = risk_counts.get(d.risk_level.value, 0) + 1
            module_counts[d.module.value] = module_counts.get(d.module.value, 0) + 1
            if d.risk_score > max_risk_score:
                max_risk_score = d.risk_score
                max_risk = d.risk_level

        return {
            "total": len(diffs),
            "added": added,
            "modified": modified,
            "deleted": deleted,
            "by_risk": risk_counts,
            "by_module": module_counts,
            "max_risk_level": max_risk.value,
            "max_risk_score": max_risk_score,
            "has_critical": RiskLevel.CRITICAL.value in risk_counts,
            "has_high": RiskLevel.HIGH.value in risk_counts
        }
