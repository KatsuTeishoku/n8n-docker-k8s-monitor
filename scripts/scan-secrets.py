#!/usr/bin/env python3
"""Zero-hit secret scanner over all git-tracked files in the repository."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = [
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("GitHub PAT", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Hardcoded 32+ hex secret assignment", re.compile(r"(?i)(PASSWORD|SECRET|API_TOKEN|BEARER_TOKEN|ENCRYPTION_KEY)\s*=\s*[0-9a-f]{32,}")),
    ("Slack token", re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}")),
]


def main():
    files = subprocess.check_output(["git", "-C", str(ROOT), "ls-files"], text=True).splitlines()
    hits = []
    for rel in files:
        p = ROOT / rel
        if not p.is_file() or p.suffix.lower() in {".png", ".mp4", ".gif", ".pdf", ".pptx", ".zip"}:
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            for label, rx in PATTERNS:
                if rx.search(line):
                    hits.append(f"{rel}:{lineno}: {label}")
    report_lines = [f"Scanned {len(files)} tracked files.", f"Secret hits: {len(hits)}"] + hits
    report = "\n".join(report_lines) + "\n"
    (ROOT / "benchmarks/secret-scan.txt").write_text(report, encoding="utf-8")
    print(report.strip())
    if hits:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
