"""License inventory of locked dependencies, from public PyPI metadata (P2 task 1).

Export the locked runtime sets first (reads uv.lock only, installs nothing):
  DeerFlow backend/: uv export --frozen --all-packages --extra postgres --no-dev
      --no-hashes --no-annotate --no-header --no-emit-workspace -o deerflow.txt
  MIS:               uv export --frozen --no-dev --no-hashes --no-annotate
      --no-header --no-emit-project -o mis.txt
Then: python license_inventory.py deerflow.txt mis.txt out.csv
"""

import concurrent.futures as cf
import csv
import json
import re
import sys
import urllib.request

# Not declared on PyPI; read from the LICENSE of the repository each package names.
FROM_REPOSITORY = {
    "agent-client-protocol": "Apache-2.0",
    "azure-core": "MIT",
    "azure-identity": "MIT",
    "dotenv": "MIT",
    "psycopg-pool": "LGPL-3.0",
}
REVIEW = re.compile(r"GPL|Elastic|SSPL|BUSL|MISSING", re.IGNORECASE)


def packages(path):
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        match = re.match(r"([A-Za-z0-9._-]+)(?:\[[^\]]*\])?==([^ ;]+)(?:\s*;\s*(.*))?$", line)
        if match:
            yield match[1], match[2], match[3] or ""
        elif line:
            raise SystemExit(f"unparsed requirement: {line}")


def lookup(key):
    name, version = key
    request = urllib.request.Request(
        f"https://pypi.org/pypi/{name}/{version}/json", headers={"User-Agent": "license-inventory"}
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                info = json.load(response)["info"]
            break
        except OSError:
            if attempt == 3:
                raise
    names = [
        c.split(" :: ")[-1]
        for c in info.get("classifiers") or []
        if c.startswith("License ::") and c != "License :: OSI Approved"
    ]
    text = (info.get("license") or "").strip().splitlines()
    for value, source in (
        (info.get("license_expression"), "pypi license_expression"),
        ("; ".join(names), "pypi classifier"),
        (text[0][:80] if text else "", "pypi license"),
        (FROM_REPOSITORY.get(name), "repository LICENSE"),
    ):
        if value:
            return key, (value, source)
    return key, ("MISSING", "")


def main(deerflow, mis, output):
    rows = [("deerflow-backend", *p) for p in packages(deerflow)]
    rows += [("mis-backend", *p) for p in packages(mis)]
    with cf.ThreadPoolExecutor(16) as pool:
        found = dict(pool.map(lookup, {(r[1], r[2]) for r in rows}))
    with open(output, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["component", "package", "version", "marker", "license", "source", "review"]
        )
        for component, name, version, marker in sorted(rows):
            value, source = found[(name, version)]
            review = "yes" if REVIEW.search(value) else ""
            writer.writerow([component, name, version, marker, value, source, review])
    print(f"{len(rows)} rows, {sum(bool(REVIEW.search(v)) for v, _ in found.values())} to review")


if __name__ == "__main__":
    main(*sys.argv[1:])
