#!/usr/bin/env python3
"""Lint the mandatory structure of a form_fwk log audit report.

This script intentionally does not decide C++ business semantics. It catches
missing gates, malformed inventories, inconsistent LOG ownership, and invalid
confidence claims before a report is delivered.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


TABLE_COLUMNS = {
    "FAST_PATH_CHECK": ["GATE", "RESULT", "EVIDENCE"],
    "SOURCE_INVENTORY": ["INV_ID", "SCOPE", "LOCATION", "HILOG", "MEMBERSHIP", "LOG_ID", "REASON"],
    "INVENTORY_RECONCILIATION": ["SCOPE", "FOUND", "CLASSIFIED", "GATE"],
    "FACT_CARDS": [
        "LOG_ID", "EVENT_ROLE", "OBSERVED_FACT", "OBLIGATION", "OBLIGATION_BASIS", "BASIS_EVIDENCE",
        "ABSENCE_CONSEQUENCE", "DEBUG_VALUE", "CURRENT_COVERAGE",
    ],
    "SCOPE_LEDGER": ["QUESTION", "LOCATION", "CLASSIFICATION", "EVIDENCE", "EFFECT"],
    "IPC_MATRIX": [
        "SAMPLE_ID", "CONDITION", "REPLY_DATA", "WIRE_BRANCH", "HANDLER_RETURN", "RAW_TRANSACTION_RETURN",
        "WRAPPER_RETURN", "PROXY_READS_REPLY", "PROXY_FINAL_RESULT", "ACTUAL_HILOG", "SOURCE_EVIDENCE",
    ],
    "PATH_REACHABILITY": [
        "PATH_ID", "FUNCTION", "CONDITION", "RETURN_VALUE", "REACHED_LOGS", "BYPASSES_CANDIDATE",
        "CALLER_OBSERVES", "SOURCE_EVIDENCE",
    ],
    "FACT_OWNERSHIP": [
        "FACT_ID", "FACT", "OBLIGATION", "CURRENT_PRODUCERS", "FIELD_SOURCE", "FINAL_PRODUCERS",
        "POST_CHANGE_COVERAGE", "ACTION",
    ],
    "ACTION_TABLE": ["LOG_ID", "ACTION", "FINAL_LEVEL", "FACT_IDS", "DEPENDS_ON", "DELETE_GATES", "RATIONALE"],
    "CONFIDENCE_GATES": ["GATE", "RESULT", "EVIDENCE", "FAILURE_EFFECT"],
}

BASE_HEADINGS = {
    "FAST_PATH_CHECK", "SOURCE_INVENTORY", "INVENTORY_RECONCILIATION", "FACT_CARDS", "ACTION_TABLE",
    "POST_CHANGE_CHECK", "CONFIDENCE_GATES", "FINAL",
}

SCOPES = {"TARGET_FUNCTION", "DIRECT_RETURN_HELPER", "DIRECT_CALLER", "IPC_ACTUAL_PATH", "OTHER_REQUIRED"}
MEMBERSHIPS = {"MUST_INCLUDE", "EVIDENCE_ONLY", "EXCLUDE"}
OBLIGATIONS = {"PRODUCTION_REQUIRED", "DEBUG_ONLY", "NO_LOG_REQUIRED", "UNKNOWN"}
PRODUCTION_BASES = {
    "FIRST_FAILURE_STAGE", "RAW_ERROR", "FAILURE_KEY_OBJECT", "IMPORTANT_STATE_CHANGE", "SECURITY_AUDIT",
    "IRREVERSIBLE_ACTION", "USER_VISIBLE_FAILURE", "DATA_INTEGRITY", "RECOVERY_OR_RETRY_OUTCOME",
    "BOUNDARY_RESULT",
}
DEBUG_VALUES = {"CONTROL_INPUT", "INTERNAL_STAGE", "STATE_MACHINE_CONTEXT", "CORRELATION_CONTEXT"}
COVERAGES = {"GUARANTEED_COVERAGE", "CONDITIONAL_COVERAGE", "NO_COVERAGE", "UNKNOWN_COVERAGE"}
ACTIONS = {
    "DELETE", "SHORTEN", "DEMOTE_TO_DEBUG", "RATE_LIMIT_OR_AGGREGATE", "KEEP",
    "NO_DECISION_INSUFFICIENT_EVIDENCE", "MERGE", "MOVE_OR_ADD",
}
CONFIDENCE_GATE_NAMES = {
    "INVENTORY_RECONCILED", "FACT_BASIS_VALID", "ACTION_TABLE_COMPLETE", "DELETE_GATES_PASS",
    "POST_CHANGE_PATHS_CLOSED", "IPC_MATRIX_COMPLETE", "WIRE_BRANCH_PROVEN", "ENDPOINT_BINDING_CLOSED",
    "ASYNC_RESULT_CLOSED", "ANALYSIS_BOUND_NOT_REACHED",
}
INVALID_REPORT_GATES = {
    "INVENTORY_RECONCILED", "FACT_BASIS_VALID", "ACTION_TABLE_COMPLETE", "DELETE_GATES_PASS",
    "POST_CHANGE_PATHS_CLOSED",
}
FAST_GATES = {
    "TARGET_FUNCTION_RECONCILED", "NO_HIGH_RISK_FACT_OR_UNKNOWN",
    "NO_CROSS_FUNCTION_OR_BOUNDARY_DEPENDENCY", "ONLY_NO_LOG_OR_DEBUG_FACTS",
}
DELETE_GATE_PATTERN = re.compile(
    r"^FACT=PASS;\s*OBLIGATION=PASS;\s*FIELD=PASS;\s*COVERAGE=PASS;\s*JOINT=PASS$"
)
LOG_PATTERN = re.compile(r"\bLOG-(\d+)\b")
PLACEHOLDER_PATTERN = re.compile(r"<[^>]+>")


class ReportLint:
    def __init__(self, text: str, repo_root: Path | None) -> None:
        self.text = text
        self.lines = text.splitlines()
        self.repo_root = repo_root
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.headings: dict[str, int] = {}
        self.tables: dict[str, tuple[list[str], list[dict[str, str]]]] = {}

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    @staticmethod
    def split_row(line: str) -> list[str]:
        stripped = line.strip()
        if stripped.startswith("|"):
            stripped = stripped[1:]
        if stripped.endswith("|"):
            stripped = stripped[:-1]
        return [cell.strip() for cell in stripped.split("|")]

    @staticmethod
    def is_separator(cells: list[str]) -> bool:
        return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)

    def parse(self) -> None:
        for index, line in enumerate(self.lines):
            match = re.match(r"^##\s+([A-Z][A-Z0-9_]*)\b", line.strip())
            if match:
                name = match.group(1)
                if name in self.headings:
                    self.error(f"duplicate heading: {name}")
                self.headings[name] = index

        for name, index in self.headings.items():
            cursor = index + 1
            while cursor < len(self.lines) and not self.lines[cursor].strip():
                cursor += 1
            if cursor >= len(self.lines) or not self.lines[cursor].lstrip().startswith("|"):
                continue
            header = self.split_row(self.lines[cursor])
            if cursor + 1 >= len(self.lines):
                continue
            separator = self.split_row(self.lines[cursor + 1])
            if len(separator) != len(header) or not self.is_separator(separator):
                self.error(f"{name}: malformed markdown table separator")
                continue
            rows: list[dict[str, str]] = []
            cursor += 2
            while cursor < len(self.lines) and self.lines[cursor].lstrip().startswith("|"):
                cells = self.split_row(self.lines[cursor])
                if len(cells) != len(header):
                    self.error(f"{name}: row {cursor + 1} has {len(cells)} cells, expected {len(header)}")
                else:
                    rows.append(dict(zip(header, cells)))
                cursor += 1
            self.tables[name] = (header, rows)

    def require_structure(self, mode: str, ipc_triggered: str) -> None:
        missing = sorted(BASE_HEADINGS - self.headings.keys())
        for name in missing:
            self.error(f"missing heading: {name}")
        if mode == "FULL":
            for name in ("SCOPE_LEDGER", "FACT_OWNERSHIP"):
                if name not in self.headings:
                    self.error(f"FULL mode requires heading: {name}")
        if ipc_triggered == "YES" and "IPC_MATRIX" not in self.headings:
            self.error("IPC_TRIGGERED=YES requires IPC_MATRIX")
        if ipc_triggered == "NO" and "IPC_MATRIX" in self.headings:
            self.warn("IPC_TRIGGERED=NO but IPC_MATRIX is present")

        for name, expected in TABLE_COLUMNS.items():
            if name not in self.headings:
                continue
            if name not in self.tables:
                self.error(f"{name}: missing table directly below heading")
                continue
            actual, rows = self.tables[name]
            if actual != expected:
                self.error(f"{name}: columns must be exactly {expected}, got {actual}")
            if not rows:
                self.error(f"{name}: table has no data rows")

    def check_placeholders(self) -> None:
        for index, line in enumerate(self.lines, start=1):
            if PLACEHOLDER_PATTERN.search(line):
                self.error(f"line {index}: unresolved placeholder")

    def check_fast_path(self, mode: str, ipc_triggered: str) -> None:
        table = self.tables.get("FAST_PATH_CHECK")
        if not table:
            return
        rows = {row["GATE"]: row for row in table[1]}
        missing = FAST_GATES - rows.keys()
        for gate in sorted(missing):
            self.error(f"FAST_PATH_CHECK: missing gate {gate}")
        results = {gate: rows[gate]["RESULT"] for gate in FAST_GATES if gate in rows}
        if any(value not in {"PASS", "FAIL"} for value in results.values()):
            self.error("FAST_PATH_CHECK: RESULT must be PASS or FAIL")
        if mode == "FAST_PATH":
            if any(value != "PASS" for value in results.values()) or len(results) != len(FAST_GATES):
                self.error("FAST_PATH requires all four FAST_PATH_CHECK gates to PASS")
            if ipc_triggered != "NO":
                self.error("FAST_PATH requires IPC_TRIGGERED=NO")
        elif results and all(value == "PASS" for value in results.values()):
            self.warn("FULL mode selected although all FAST_PATH_CHECK gates PASS")

    def source_path(self, location: str) -> tuple[Path, int] | None:
        match = re.search(r"\]\(<?(.+?):(\d+)>?\)", location)
        if not match:
            return None
        raw_path, raw_line = match.groups()
        path = Path(raw_path)
        if not path.is_absolute() and self.repo_root is not None:
            path = self.repo_root / path
        return path, int(raw_line)

    def check_inventory(self) -> tuple[set[str], dict[str, int]]:
        table = self.tables.get("SOURCE_INVENTORY")
        if not table:
            return set(), {}
        inv_ids: set[str] = set()
        log_ids: set[str] = set()
        scope_counts = {scope: 0 for scope in SCOPES}
        for row in table[1]:
            inv_id = row["INV_ID"]
            if inv_id in inv_ids:
                self.error(f"SOURCE_INVENTORY: duplicate INV_ID {inv_id}")
            inv_ids.add(inv_id)
            scope = row["SCOPE"]
            if scope not in SCOPES:
                self.error(f"{inv_id}: invalid SCOPE {scope}")
            else:
                scope_counts[scope] += 1
            membership = row["MEMBERSHIP"]
            if membership not in MEMBERSHIPS:
                self.error(f"{inv_id}: invalid MEMBERSHIP {membership}")
            log_id = row["LOG_ID"]
            if membership == "MUST_INCLUDE":
                if not re.fullmatch(r"LOG-\d+", log_id):
                    self.error(f"{inv_id}: MUST_INCLUDE requires one LOG-n")
                elif log_id in log_ids:
                    self.error(f"SOURCE_INVENTORY: duplicate LOG_ID {log_id}")
                else:
                    log_ids.add(log_id)
            elif log_id not in {"-", "NONE", "N/A"}:
                self.error(f"{inv_id}: non-MUST_INCLUDE row must not receive LOG_ID {log_id}")
            if "HILOG_" not in row["HILOG"]:
                self.error(f"{inv_id}: HILOG column must contain one HILOG_* macro")
            if re.search(r"\d+\s*[-–]\s*\d+", row["LOCATION"]):
                self.error(f"{inv_id}: LOCATION must not contain a line range")
            resolved = self.source_path(row["LOCATION"])
            if resolved is None:
                self.error(f"{inv_id}: LOCATION must be a markdown source link ending in :line")
            elif self.repo_root is not None or resolved[0].is_absolute():
                path, line_number = resolved
                if not path.is_file():
                    self.error(f"{inv_id}: source file does not exist: {path}")
                else:
                    source_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                    if line_number < 1 or line_number > len(source_lines):
                        self.error(f"{inv_id}: source line out of range: {path}:{line_number}")
                    elif "HILOG_" not in source_lines[line_number - 1]:
                        self.error(f"{inv_id}: source link does not point to HILOG_*: {path}:{line_number}")

        numbers = sorted(int(LOG_PATTERN.fullmatch(log_id).group(1)) for log_id in log_ids)
        if numbers and numbers != list(range(1, len(numbers) + 1)):
            self.error(f"SOURCE_INVENTORY: LOG IDs must be continuous from LOG-1, got {numbers}")
        return log_ids, scope_counts

    def check_reconciliation(self, scope_counts: dict[str, int]) -> None:
        table = self.tables.get("INVENTORY_RECONCILIATION")
        if not table:
            return
        rows = {row["SCOPE"]: row for row in table[1]}
        for scope in SCOPES:
            if scope not in rows:
                self.error(f"INVENTORY_RECONCILIATION: missing scope {scope}")
                continue
            row = rows[scope]
            values = (row["FOUND"], row["CLASSIFIED"], row["GATE"])
            if values == ("N/A", "N/A", "N/A"):
                if scope == "TARGET_FUNCTION" or scope_counts.get(scope, 0) > 0:
                    self.error(f"INVENTORY_RECONCILIATION: {scope} cannot be N/A")
                continue
            if not row["FOUND"].isdigit() or not row["CLASSIFIED"].isdigit():
                self.error(f"INVENTORY_RECONCILIATION: {scope} counts must be integers or all N/A")
                continue
            found = int(row["FOUND"])
            classified = int(row["CLASSIFIED"])
            if found != scope_counts.get(scope, 0):
                self.error(f"INVENTORY_RECONCILIATION: {scope} FOUND={found}, inventory has {scope_counts.get(scope, 0)}")
            if classified != found:
                self.error(f"INVENTORY_RECONCILIATION: {scope} FOUND != CLASSIFIED")
            if row["GATE"] != ("PASS" if found == classified else "FAIL"):
                self.error(f"INVENTORY_RECONCILIATION: {scope} GATE inconsistent with counts")

    @staticmethod
    def empty_value(value: str) -> bool:
        return value.strip() in {"", "-", "NONE", "N/A", "UNKNOWN"}

    def check_fact_cards(self, log_ids: set[str]) -> dict[str, str]:
        table = self.tables.get("FACT_CARDS")
        if not table:
            return {}
        rows: dict[str, dict[str, str]] = {}
        for row in table[1]:
            log_id = row["LOG_ID"]
            if log_id in rows:
                self.error(f"FACT_CARDS: duplicate {log_id}")
            rows[log_id] = row
            obligation = row["OBLIGATION"]
            basis = row["OBLIGATION_BASIS"]
            debug_value = row["DEBUG_VALUE"]
            if obligation not in OBLIGATIONS:
                self.error(f"FACT_CARDS {log_id}: invalid OBLIGATION {obligation}")
            elif obligation == "PRODUCTION_REQUIRED":
                if basis not in PRODUCTION_BASES:
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED needs an allowed OBLIGATION_BASIS")
                if self.empty_value(row["BASIS_EVIDENCE"]):
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED needs BASIS_EVIDENCE")
                if self.empty_value(row["ABSENCE_CONSEQUENCE"]):
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED needs ABSENCE_CONSEQUENCE")
                if debug_value != "NONE":
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED requires DEBUG_VALUE=NONE")
            elif obligation == "DEBUG_ONLY":
                if basis != "NONE" or debug_value not in DEBUG_VALUES:
                    self.error(f"FACT_CARDS {log_id}: DEBUG_ONLY requires basis NONE and an allowed DEBUG_VALUE")
            elif obligation == "NO_LOG_REQUIRED":
                if basis != "NONE" or debug_value != "NONE":
                    self.error(f"FACT_CARDS {log_id}: NO_LOG_REQUIRED requires basis NONE and DEBUG_VALUE NONE")
            elif obligation == "UNKNOWN" and basis != "UNKNOWN":
                self.error(f"FACT_CARDS {log_id}: UNKNOWN requires OBLIGATION_BASIS=UNKNOWN")
            if row["CURRENT_COVERAGE"] not in COVERAGES:
                self.error(f"FACT_CARDS {log_id}: invalid CURRENT_COVERAGE {row['CURRENT_COVERAGE']}")
        if set(rows) != log_ids:
            self.error(f"FACT_CARDS LOG set differs from inventory: facts={sorted(rows)}, inventory={sorted(log_ids)}")
        return {log_id: row["OBLIGATION"] for log_id, row in rows.items()}

    def check_actions(self, log_ids: set[str]) -> dict[str, str]:
        table = self.tables.get("ACTION_TABLE")
        if not table:
            return {}
        rows: dict[str, dict[str, str]] = {}
        actions: dict[str, str] = {}
        for row in table[1]:
            log_id = row["LOG_ID"]
            if log_id in rows:
                self.error(f"ACTION_TABLE: duplicate {log_id}")
            rows[log_id] = row
            action = row["ACTION"]
            actions[log_id] = action
            if action not in ACTIONS:
                self.error(f"ACTION_TABLE {log_id}: invalid ACTION {action}")
            gates = row["DELETE_GATES"]
            if action == "DELETE":
                if not DELETE_GATE_PATTERN.fullmatch(gates):
                    self.error(f"ACTION_TABLE {log_id}: DELETE requires all five gates PASS in fixed format")
            elif gates != "N/A":
                self.error(f"ACTION_TABLE {log_id}: non-DELETE requires DELETE_GATES=N/A")
        if set(rows) != log_ids:
            self.error(f"ACTION_TABLE LOG set differs from inventory: actions={sorted(rows)}, inventory={sorted(log_ids)}")
        return actions

    def check_ownership(self, mode: str, actions: dict[str, str]) -> None:
        table = self.tables.get("FACT_OWNERSHIP")
        if not table:
            return
        fact_ids: set[str] = set()
        for row in table[1]:
            fact_id = row["FACT_ID"]
            if fact_id in fact_ids:
                self.error(f"FACT_OWNERSHIP: duplicate {fact_id}")
            fact_ids.add(fact_id)
            obligation = row["OBLIGATION"]
            if obligation not in OBLIGATIONS:
                self.error(f"FACT_OWNERSHIP {fact_id}: invalid OBLIGATION {obligation}")
            if row["POST_CHANGE_COVERAGE"] not in COVERAGES:
                self.error(f"FACT_OWNERSHIP {fact_id}: invalid POST_CHANGE_COVERAGE")
            if obligation == "PRODUCTION_REQUIRED":
                if self.empty_value(row["FINAL_PRODUCERS"]):
                    self.error(f"FACT_OWNERSHIP {fact_id}: production fact has no final producer")
                for log_id in LOG_PATTERN.findall(row["FINAL_PRODUCERS"]):
                    normalized = f"LOG-{log_id}"
                    if actions.get(normalized) in {"DELETE", "DEMOTE_TO_DEBUG"}:
                        self.error(f"FACT_OWNERSHIP {fact_id}: final producer {normalized} is {actions[normalized]}")
        if mode == "FULL" and not fact_ids:
            self.error("FULL mode requires at least one FACT_OWNERSHIP row")

    def check_ipc(self, ipc_triggered: str, log_ids: set[str]) -> bool:
        table = self.tables.get("IPC_MATRIX")
        has_unknown = False
        if not table:
            return False
        for row in table[1]:
            if any("UNKNOWN" in value for value in row.values()):
                has_unknown = True
            actual = row["ACTUAL_HILOG"]
            if actual not in {"NONE", "UNKNOWN"}:
                referenced = {f"LOG-{number}" for number in LOG_PATTERN.findall(actual)}
                if not referenced:
                    self.error(f"IPC_MATRIX {row['SAMPLE_ID']}: ACTUAL_HILOG must reference LOG-n, NONE, or UNKNOWN")
                missing = referenced - log_ids
                if missing:
                    self.error(f"IPC_MATRIX {row['SAMPLE_ID']}: unknown ACTUAL_HILOG {sorted(missing)}")
        return has_unknown

    def check_confidence(self, ipc_triggered: str, has_ipc_unknown: bool) -> None:
        table = self.tables.get("CONFIDENCE_GATES")
        if not table:
            return
        rows = {row["GATE"]: row for row in table[1]}
        for gate in sorted(CONFIDENCE_GATE_NAMES - rows.keys()):
            self.error(f"CONFIDENCE_GATES: missing gate {gate}")
        for gate, row in rows.items():
            if gate not in CONFIDENCE_GATE_NAMES:
                self.error(f"CONFIDENCE_GATES: unknown gate {gate}")
            if row["RESULT"] not in {"PASS", "FAIL", "N/A"}:
                self.error(f"CONFIDENCE_GATES {gate}: invalid RESULT {row['RESULT']}")
            if gate in INVALID_REPORT_GATES and row["RESULT"] == "FAIL":
                self.error(f"CONFIDENCE_GATES {gate}: INVALID_REPORT gate cannot remain FAIL")
        if ipc_triggered == "YES":
            for gate in ("IPC_MATRIX_COMPLETE", "WIRE_BRANCH_PROVEN"):
                if rows.get(gate, {}).get("RESULT") == "N/A":
                    self.error(f"CONFIDENCE_GATES {gate}: cannot be N/A when IPC is triggered")
            if has_ipc_unknown and rows.get("IPC_MATRIX_COMPLETE", {}).get("RESULT") != "FAIL":
                self.error("CONFIDENCE_GATES IPC_MATRIX_COMPLETE must FAIL when IPC_MATRIX contains UNKNOWN")

        confidence_match = re.search(r"^- `confidence`:\s*(HIGH|MEDIUM|LOW)\s*$", self.text, re.MULTILINE)
        if not confidence_match:
            self.error("FINAL: missing exact confidence line")
            return
        confidence = confidence_match.group(1)
        if confidence == "HIGH":
            failed = [gate for gate, row in rows.items() if row["RESULT"] == "FAIL"]
            if failed:
                self.error(f"confidence HIGH with failed applicable gates: {failed}")
            if has_ipc_unknown:
                self.error("confidence HIGH with UNKNOWN in IPC_MATRIX")

    def run(self) -> int:
        mode_match = re.search(r"^EXECUTION_MODE:\s*(FAST_PATH|FULL)\s*$", self.text, re.MULTILINE)
        ipc_match = re.search(r"^IPC_TRIGGERED:\s*(YES|NO)\s*$", self.text, re.MULTILINE)
        if not mode_match:
            self.error("missing exact EXECUTION_MODE line")
            mode = "FULL"
        else:
            mode = mode_match.group(1)
        if not ipc_match:
            self.error("missing exact IPC_TRIGGERED line")
            ipc_triggered = "NO"
        else:
            ipc_triggered = ipc_match.group(1)

        self.parse()
        self.require_structure(mode, ipc_triggered)
        self.check_placeholders()
        self.check_fast_path(mode, ipc_triggered)
        log_ids, scope_counts = self.check_inventory()
        self.check_reconciliation(scope_counts)
        obligations = self.check_fact_cards(log_ids)
        actions = self.check_actions(log_ids)
        if mode == "FAST_PATH":
            high_risk = {log_id: value for log_id, value in obligations.items()
                         if value in {"PRODUCTION_REQUIRED", "UNKNOWN"}}
            if high_risk:
                self.error(f"FAST_PATH cannot contain production or unknown facts: {high_risk}")
            disallowed_actions = {log_id: value for log_id, value in actions.items()
                                  if value in {"MERGE", "MOVE_OR_ADD", "RATE_LIMIT_OR_AGGREGATE"}}
            if disallowed_actions:
                self.error(f"FAST_PATH contains actions that require FULL mode: {disallowed_actions}")
            external_rows = {scope: count for scope, count in scope_counts.items()
                             if scope != "TARGET_FUNCTION" and count > 0}
            if external_rows:
                self.error(f"FAST_PATH contains cross-function or boundary inventory: {external_rows}")
        self.check_ownership(mode, actions)
        has_ipc_unknown = self.check_ipc(ipc_triggered, log_ids)
        self.check_confidence(ipc_triggered, has_ipc_unknown)

        for warning in self.warnings:
            print(f"WARNING: {warning}")
        for error in self.errors:
            print(f"ERROR: {error}")
        if self.errors:
            print(f"FAIL: {len(self.errors)} error(s), {len(self.warnings)} warning(s)")
            return 1
        print(f"PASS: 0 errors, {len(self.warnings)} warning(s)")
        return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Markdown report path, or - for stdin")
    parser.add_argument("--repo-root", type=Path, help="Resolve relative source links and verify HILOG lines")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.report == "-":
        text = sys.stdin.read()
    else:
        text = Path(args.report).read_text(encoding="utf-8")
    repo_root = args.repo_root.resolve() if args.repo_root else None
    return ReportLint(text, repo_root).run()


if __name__ == "__main__":
    raise SystemExit(main())
