#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Compare the inputs and outputs of two fresh Swift CodeQL device builds."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote
import zipfile


SOURCE_DIRS = ("TeachingTimer", "TeachingTimerComplications", "PhoneSupport")
WATCH_MODULES = ("TeachingTimer", "TeachingTimerComplications")
PHONE_MODULE = "TeachingTimerDistribution"
VARIANTS = ("universal", "arm64")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], timeout=30)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def hash_record(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def field(metadata, key, indent=""):
    values = re.findall(rf"^{indent}{key}: ([^\n]+)$", metadata, re.MULTILINE)
    require(len(values) == 1, f"Missing or ambiguous {key} in database metadata")
    return values[0].strip()


def source_evidence(database, revision):
    metadata = (database / "codeql-database.yml").read_text()
    require(field(metadata, "primaryLanguage") == "swift", "Expected Swift database")
    require(field(metadata, "finalised") == "true", "Expected finalized database")
    require(field(metadata, "buildMode") in ("manual", "autobuild"), "Expected traced build")
    require(field(metadata, "sha", "  ") == revision, "Database revision differs from checkout")
    prefix = field(metadata, "sourceLocationPrefix").strip("/") + "/"
    tracked = {path.decode() for path in git("ls-tree", "-rz", "--name-only", revision,
                                             "--", *SOURCE_DIRS).split(b"\0") if path.endswith(b".swift")}
    require(all(any(p.startswith(d + "/") for p in tracked) for d in SOURCE_DIRS),
            "Missing a production Swift target in Git")
    with zipfile.ZipFile(database / "src.zip") as archive:
        sources = [name[len(prefix):] for name in archive.namelist()
                   if name.startswith(prefix) and name.endswith(".swift")]
        require(len(sources) == len(set(sources)), "Duplicate Swift path in CodeQL sources")
        compiled = {p for p in sources if not p.startswith("build/")}
        require(compiled == tracked, "CodeQL source set differs from Git: " +
                ", ".join(sorted(compiled ^ tracked)))
        digests = {}
        for name in sorted(tracked):
            data = archive.read(prefix + name)
            require(data == git("show", f"{revision}:{name}"), f"Different extracted source: {name}")
            digests[name] = sha256(data)
        generated = {p: sha256(archive.read(prefix + p)) for p in sorted(set(sources) - tracked)}
    return prefix, {"cliVersion": field(metadata, "cliVersion", "  "), "sources": digests,
                    "generatedSources": generated}


def normalized_targets(log, variant):
    modules = set()
    for line in log.splitlines():
        # One match per actual swiftc command, even when Xcode echoes it twice.
        command = re.search(r"(?:^|\s)\S*/swiftc\s+(.*)", line)
        if not command:
            continue
        module = re.search(r"(?:^|\s)-module-name (\w+)(?:\s|$)", command[1])
        target = re.search(r"(?:^|\s)-target ([\w.-]+)(?:\s|$)", command[1])
        if module and target:
            modules.add((module[1], target[1]))
    expected = {(module, arch, "watchos") for module in WATCH_MODULES
                for arch in (("arm64", "arm64_32") if variant == "universal" else ("arm64",))}
    expected.add((PHONE_MODULE, "arm64", "ios"))
    identities = set()
    for module, triple in modules:
        match = re.fullmatch(r"(arm64(?:_32)?)-apple-(watchos|ios)(\d+(?:\.\d+)*)", triple)
        require(match, f"Unexpected compiler target {module} {triple}")
        identities.add((module, match[1], match[2]))
    require(identities == expected, f"Unexpected {variant} compiler targets: {sorted(modules)}")
    return sorted(f"{module} {triple}" for module, triple in modules)


def finding_keys(result, run, prefix):
    def project_text(value):
        return value.replace("file:///" + prefix, "").replace("/" + prefix, "")

    locations = []
    for entry in result.get("locations", []):
        physical = entry.get("physicalLocation", {})
        artifact = physical.get("artifactLocation", {})
        if "uri" not in artifact and "index" in artifact:
            artifact = run["artifacts"][artifact["index"]]["location"]
        uri = project_text(unquote(artifact.get("uri", "")))
        region = physical.get("region", {})
        locations.append([uri, {key: region[key] for key in
                                ("startLine", "endLine", "startColumn", "endColumn") if key in region}])
    message = result["message"]
    identity = {
        "rule": result["ruleId"],
        "level": result.get("level"),
        "kind": result.get("kind"),
        "locations": locations,
        "message": project_text(message.get("text", message.get("markdown", ""))),
        "fingerprints": result.get("fingerprints", {}),
        "partialFingerprints": result.get("partialFingerprints", {}),
    }
    # The comparison artifact can be shared without publishing alert text or file locations.
    return hash_record(identity)


def sarif_evidence(path, prefix, revision, cli):
    document = json.loads(path.read_text())
    require(len(document["runs"]) == 1, "Expected exactly one Swift SARIF run")
    run = document["runs"][0]
    driver = run["tool"]["driver"]
    require(driver["name"] == "CodeQL" and driver["semanticVersion"] == cli,
            "SARIF tool does not match database CLI")
    for source in run.get("versionControlProvenance", []):
        if source.get("revisionId"):
            require(source["revisionId"] == revision, "SARIF identifies different revision")
    components = [driver, *run["tool"].get("extensions", [])]
    rules = sorted({rule["id"] for part in components for rule in part.get("rules", [])})
    require("swift/sql-injection" in rules and "swift/path-injection" in rules,
            "Expected default Swift security rules")
    findings = sorted(finding_keys(result, run, prefix) for result in run["results"])
    diagnostics = Counter()
    for invocation in run.get("invocations", []):
        require(invocation.get("executionSuccessful") is not False, "SARIF says analysis failed")
        for item in invocation.get("toolExecutionNotifications", []):
            if item.get("level", "warning") in ("warning", "error"):
                diagnostics[hash_record([item.get("descriptor", {}).get("id"), item.get("level", "warning"),
                                         item.get("message", {}).get("text", "").replace("/" + prefix, "")])] += 1
    return {"rules": rules, "findings": findings, "warningDiagnostics": dict(diagnostics),
            "queryPacks": {part["name"]: part.get("semanticVersion") for part in components}}


def ast_evidence(path, sources):
    columns = ["swiftModule", "file", "nodeKind", "startLine", "startColumn", "endLine", "endColumn"]
    modules = {*WATCH_MODULES, PHONE_MODULE}
    spans = set()
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == columns, "Unexpected Swift AST CSV columns")
        for row in reader:
            module, name, kind = (row[key] for key in columns[:3])
            require(module in modules and name in sources and kind and None not in row,
                    "Invalid module, file or node kind in Swift AST coverage")
            location = tuple(int(row[key]) for key in columns[3:])
            require(all(n >= 0 for n in location) and location[:2] <= location[2:],
                    "Invalid Swift AST location")
            spans.add((module, name, kind, *location))
    require({s[0] for s in spans} == modules, "AST query omitted a production module")
    require({s[1] for s in spans} == set(sources), "AST query omitted a production Swift file")
    return {"uniqueRows": len(spans), "perModule": dict(Counter(s[0] for s in spans)),
            "sha256": hash_record(sorted(spans))}


def capture(args):
    revision = git("rev-parse", "HEAD").decode().strip()
    prefix, db = source_evidence(args.database, revision)
    report = {"schema": 1, "variant": args.variant, "revision": revision, **db,
              "compilerTargets": normalized_targets(args.build_log.read_text(), args.variant),
              **sarif_evidence(args.sarif, prefix, revision, db["cliVersion"])}
    if args.ast_csv:
        report["productionAST"] = ast_evidence(args.ast_csv, db["sources"])
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"{args.variant}: {len(report['sources'])} Git-matched Swift files, "
          f"{len(report['rules'])} rules, {len(report['findings'])} findings")


def compare(universal, arm64):
    require(universal["variant"] == "universal" and arm64["variant"] == "arm64", "Incorrect variant pair")
    require(universal.get("productionAST") and arm64.get("productionAST"),
            "Both variants require extracted production AST coverage for comparison")
    for key in ("schema", "revision", "productionAST", "cliVersion", "sources", "generatedSources", "queryPacks",
                "rules", "findings", "warningDiagnostics"):
        require(universal[key] == arm64[key], f"Evidence differs: {key}")
    common_targets = [t for t in universal["compilerTargets"] if " arm64_32-" not in t]
    require(common_targets == arm64["compilerTargets"], "Device target triples differ beyond arm64_32")
    print(f"Compared {universal['revision']} with CodeQL {universal['cliVersion']}: "
          f"{len(universal['sources'])} tracked Swift sources, {len(universal['rules'])} rules, "
          f"{universal['productionAST']['uniqueRows']} unique declaration/call rows, "
          f"{len(universal['findings'])} finding fingerprints. Device targets differ only by arm64_32.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    capture_parser = actions.add_parser("capture")
    capture_parser.add_argument("--variant", choices=VARIANTS, required=True)
    capture_parser.add_argument("--ast-csv", type=Path, help="production-ast.ql CSV, required for a paired comparison")
    for name in ("database", "sarif", "build-log", "output"):
        capture_parser.add_argument("--" + name, type=Path, required=True)
    compare_parser = actions.add_parser("compare")
    for name in VARIANTS:
        compare_parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.action == "capture":
        capture(args)
    else:
        compare(json.loads(args.universal.read_text()), json.loads(args.arm64.read_text()))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        sys.exit(f"Evidence check failed: {error}")
