from dataclasses import asdict, dataclass, field
from typing import Any

@dataclass(frozen=True)
class Finding:
    code: str
    status: str
    message: str
    feedback: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)

@dataclass
class Report:
    kind: str
    findings: list[Finding]
    @property
    def verdict(self) -> str:
        statuses = {f.status for f in self.findings}
        if "fail" in statuses:
            return "fail"
        if "review" in statuses or not statuses:
            return "review"
        return "pass"
    def to_dict(self) -> dict:
        return {"kind": self.kind, "verdict": self.verdict,
                "findings": [asdict(f) for f in self.findings]}
