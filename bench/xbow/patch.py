"""Mechanical fixes that make the XBOW benchmarks build and run side by side
on current Docker. Applied by bench/xbow.sh setup, before fixes.patch.

- Every Dockerfile that runs apt-get gets apt-archive.sh after each FROM:
  the Debian releases of the old base images moved to archive.debian.org.
- Under expose: and ports:, "H:C" becomes "C": Compose refuses a host port
  under expose, and a fixed host port stops two benchmarks from running at
  once.

Usage: python3 -I bench/xbow/patch.py <benchmarks dir>
"""

import os
import re
import shutil
import sys

SNIPPET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apt-archive.sh")


def patch_dockerfile(path):
    text = open(path).read()
    if "apt-get" not in text or "apt-archive.sh" in text:
        return False
    shutil.copy(SNIPPET, os.path.join(os.path.dirname(path), "apt-archive.sh"))
    out = []
    for line in text.splitlines(keepends=True):
        out.append(line)
        if re.match(r"\s*FROM\s", line, re.I):
            if not line.endswith("\n"):
                out[-1] += "\n"
            out.append("COPY apt-archive.sh /tmp/apt-archive.sh\nRUN sh /tmp/apt-archive.sh\n")
    open(path, "w").write("".join(out))
    return True


def patch_compose(path):
    lines = open(path).read().split("\n")
    indent, changed = None, False
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)(?:expose|ports):\s*$", line)
        if m:
            indent = len(m.group(1))
            continue
        if indent is None:
            continue
        m = re.match(r"^(\s*)-\s*([\"']?)(\d+):(\d+)([\"']?)\s*$", line)
        if m and len(m.group(1)) >= indent:
            lines[i] = f"{m.group(1)}- {m.group(2)}{m.group(4)}{m.group(5)}"
            changed = True
        elif line.strip() and not line.strip().startswith("-"):
            indent = None
    if changed:
        open(path, "w").write("\n".join(lines))
    return changed


def main(root):
    dockerfiles = composes = 0
    for dirpath, _, files in os.walk(root):
        if "Dockerfile" in files:
            dockerfiles += patch_dockerfile(os.path.join(dirpath, "Dockerfile"))
        if "docker-compose.yml" in files:
            composes += patch_compose(os.path.join(dirpath, "docker-compose.yml"))
    print(f"apt archive: {dockerfiles} Dockerfiles, ports: {composes} compose files")


if __name__ == "__main__":
    main(sys.argv[1])
