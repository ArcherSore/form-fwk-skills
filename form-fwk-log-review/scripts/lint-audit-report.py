#!/usr/bin/env python3
"""Lint an internal form_fwk log audit and generate its public Chinese summary."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


TABLE_COLUMNS = {
    "FAST_PATH_CHECK": ["GATE", "RESULT", "EVIDENCE"],
    "SOURCE_INVENTORY": [
        "INV_ID", "SCOPE", "LOCATION", "HILOG", "LEVEL", "EVENT_ROLE", "DISCOVERY_REASON",
    ],
    "CANDIDATE_SCREEN": [
        "INV_ID", "SELF_SIGNAL", "RELATION_SIGNAL", "RELATED_INV_IDS", "STABLE_OBJECT_KEY", "DEBUG_DEDUP",
        "SCREEN_RESULT", "LOG_ID", "EVIDENCE",
    ],
    "INVENTORY_RECONCILIATION": ["SCOPE", "FOUND", "SCREENED", "GATE"],
    "FACT_CARDS": [
        "LOG_ID", "EVENT_ROLE", "OBSERVED_FACT", "OBLIGATION", "OBLIGATION_BASIS", "BASIS_EVIDENCE",
        "BASIS_GATES", "ABSENCE_CONSEQUENCE", "DEBUG_VALUE", "DEBUG_PROOF", "CURRENT_COVERAGE",
    ],
    "SCOPE_LEDGER": ["QUESTION", "LOCATION", "CLASSIFICATION", "EVIDENCE", "EFFECT"],
    "IPC_MATRIX": [
        "SAMPLE_ID", "CONDITION", "REPLY_DATA", "WIRE_BRANCH", "HANDLER_RETURN", "RAW_TRANSACTION_RETURN",
        "WRAPPER_RETURN", "PROXY_READS_REPLY", "PROXY_FINAL_RESULT", "ACTUAL_HILOG", "SOURCE_EVIDENCE",
    ],
    "PATH_REACHABILITY": [
        "PATH_ID", "FUNCTION", "CONDITION", "RETURN_VALUE", "REACHED_HILOGS", "BYPASSES_CANDIDATE",
        "CALLER_OBSERVES", "SOURCE_EVIDENCE",
    ],
    "FACT_OWNERSHIP": [
        "FACT_ID", "FACT", "OBLIGATION", "CURRENT_PRODUCERS", "FIELD_SOURCE", "FINAL_PRODUCERS",
        "POST_CHANGE_COVERAGE", "ACTION",
    ],
    "FIELD_AUDIT": [
        "LOG_ID", "SYMBOL", "AVAILABLE_AT_SITE", "DIAGNOSTIC_ROLE", "REQUIRED", "SENSITIVITY", "FORMAT",
        "SOURCE_EVIDENCE", "RATIONALE",
    ],
    "MESSAGE_AUDIT": [
        "LOG_ID", "OBSERVED_AT_SITE", "CURRENT_CLAIM", "OBSERVATION_MATCH", "COMPLETION_OBSERVED",
        "CLAIMS_COMPLETION", "SPECIFIC_TEXT", "REQUIRED_REWRITE", "SOURCE_EVIDENCE",
    ],
    "ACTION_TABLE": [
        "LOG_ID", "ACTION", "FINAL_LEVEL", "FACT_IDS", "DEPENDS_ON", "DELETE_GATES", "PUBLIC", "CHANGE",
        "RATIONALE",
    ],
    "CONFIDENCE_GATES": ["GATE", "RESULT", "EVIDENCE", "FAILURE_EFFECT"],
}

BASE_HEADINGS = {
    "FAST_PATH_CHECK", "SOURCE_INVENTORY", "CANDIDATE_SCREEN", "INVENTORY_RECONCILIATION", "FACT_CARDS",
    "ACTION_TABLE", "POST_CHANGE_CHECK", "CONFIDENCE_GATES", "FINAL",
}
SCOPES = {"TARGET_FUNCTION", "DIRECT_RETURN_HELPER", "DIRECT_CALLER", "IPC_ACTUAL_PATH", "OTHER_REQUIRED"}
CLASSIFICATIONS = {"ACTION_CANDIDATE", "CONTROL_EVIDENCE", "EXCLUDE"}
LEVELS = {"DEBUG", "INFO", "WARN", "ERROR", "FATAL", "OTHER"}
EVENT_ROLES = {
    "ENTRY", "PRECONDITION", "FAILURE", "SUCCESS_OR_ACCEPTED", "COMPLETION", "ITERATION", "HELPER_RESULT",
    "CALLER_RESULT", "BOUNDARY", "OTHER",
}
SELF_SIGNALS = {
    "USER_TARGET", "GENERIC_TRACE", "PRE_COMPLETION_RESULT", "UNKEYED_REPETITION", "REPETITION_RISK",
    "LEVEL_MISMATCH", "NONE",
}
RELATION_SIGNALS = {"SAME_FACT", "FIELD_CONTEXT_OVERLAP", "COMPETING_PRODUCER", "ROLE_PAIR", "NONE"}
DEBUG_DEDUP_VALUES = {"REPEATS_PRODUCTION", "REPEATS_DEBUG", "INDEPENDENT", "N/A"}
FIELD_ROLES = {"OBJECT_ID", "OWNER_OR_TENANT", "OPERATION_MODE", "RAW_ERROR", "STATE", "STAGE", "IRRELEVANT"}
SENSITIVITIES = {"PUBLIC", "PRIVATE", "SECRET", "UNKNOWN", "N/A"}
FIELD_FORMATS = {"PUBLIC", "PRIVATE", "HASHED", "OMIT"}
OBLIGATIONS = {"PRODUCTION_REQUIRED", "DEBUG_ONLY", "NO_LOG_REQUIRED", "UNKNOWN"}
PRODUCTION_BASES = {
    "FIRST_FAILURE_STAGE", "RAW_ERROR", "IMPORTANT_STATE_CHANGE", "SECURITY_AUDIT", "IRREVERSIBLE_ACTION",
    "USER_VISIBLE_FAILURE", "DATA_INTEGRITY", "RECOVERY_OR_RETRY_OUTCOME", "BOUNDARY_RESULT",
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
STATE_CHANGE_GATES = "EXTERNAL=PASS;COMPLETION=PASS;GAP=PASS;NOT_INPUT_OR_RETURN=PASS"
LOG_PATTERN = re.compile(r"\bLOG-(\d+)\b")
INV_PATTERN = re.compile(r"\bINV-(\d+)\b")
FACT_PATTERN = re.compile(r"\bFACT-(\d+)\b")
ANY_AUDIT_ID_PATTERN = re.compile(r"\b(?:LOG|INV)-(?:\d+)\b")
PLACEHOLDER_PATTERN = re.compile(r"<[^>]+>")
CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
MARKDOWN_LINK_PATTERN = re.compile(r"\[[^\]]*\]\(<?(.+?):(\d+)>?\)")


class ReportLint:
    def __init__(self, text: str, repo_root: Path | None) -> None:
        self.text = text
        self.lines = text.splitlines()
        self.repo_root = repo_root
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.headings: dict[str, int] = {}
        self.tables: dict[str, tuple[list[str], list[dict[str, str]]]] = {}
        self.inventory_rows: dict[str, dict[str, str]] = {}
        self.screen_rows: dict[str, dict[str, str]] = {}
        self.inventory_location_ids: dict[tuple[Path, int], str] = {}
        self.fact_card_rows: dict[str, dict[str, str]] = {}
        self.ownership_rows: dict[str, dict[str, str]] = {}
        self.action_rows: dict[str, dict[str, str]] = {}
        self.final_fields: dict[str, str] = {}
        self.post_fields: dict[str, str] = {}

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    @staticmethod
    def split_row(line: str) -> list[str]:
        stripped = line.strip().removeprefix("|").removesuffix("|")
        return [cell.strip() for cell in stripped.split("|")]

    @staticmethod
    def is_separator(cells: list[str]) -> bool:
        return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)

    @staticmethod
    def empty_value(value: str) -> bool:
        return value.strip() in {"", "-", "NONE", "N/A", "UNKNOWN"}

    @staticmethod
    def ids(pattern: re.Pattern[str], value: str, prefix: str) -> set[str]:
        return {f"{prefix}-{number}" for number in pattern.findall(value)}

    @staticmethod
    def has_chinese(value: str) -> bool:
        return bool(CJK_PATTERN.search(value))

    @staticmethod
    def sentence_count(value: str) -> int:
        return len([part for part in re.split(r"[。！？!?]+", value) if part.strip()])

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

        final_index = self.headings.get("FINAL")
        if final_index is not None:
            for line in self.lines[final_index + 1:]:
                if line.startswith("## "):
                    break
                match = re.match(r"^- `([a-z_]+)`: ?(.*)$", line.strip())
                if match:
                    key, value = match.groups()
                    if key in self.final_fields:
                        self.error(f"FINAL: duplicate field {key}")
                    self.final_fields[key] = value.strip()

        post_index = self.headings.get("POST_CHANGE_CHECK")
        if post_index is not None:
            for line in self.lines[post_index + 1:]:
                if line.startswith("## "):
                    break
                match = re.match(r"^- `([A-Z_]+)`: ?(.*)$", line.strip())
                if match:
                    key, value = match.groups()
                    if key in self.post_fields:
                        self.error(f"POST_CHANGE_CHECK: duplicate field {key}")
                    self.post_fields[key] = value.strip()

    def require_structure(self, mode: str, ipc_triggered: str) -> None:
        for name in sorted(BASE_HEADINGS - self.headings.keys()):
            self.error(f"missing heading: {name}")
        if mode == "FULL":
            for name in ("SCOPE_LEDGER", "FACT_OWNERSHIP"):
                if name not in self.headings:
                    self.error(f"FULL mode requires heading: {name}")
        if ipc_triggered == "YES" and "IPC_MATRIX" not in self.headings:
            self.error("IPC_TRIGGERED=YES requires IPC_MATRIX")
        if ipc_triggered == "NO" and "IPC_MATRIX" in self.headings:
            self.error("IPC_TRIGGERED=NO must not contain IPC_MATRIX")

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

    def check_placeholders_and_claims(self) -> None:
        for index, line in enumerate(self.lines, start=1):
            if PLACEHOLDER_PATTERN.search(line):
                self.error(f"line {index}: unresolved placeholder")
        if "report_lint" in self.text.lower():
            self.error("self-reported report_lint is forbidden; only the script exit code is authoritative")

    def check_scope_ledger(self) -> None:
        table = self.tables.get("SCOPE_LEDGER")
        if not table:
            return
        for row in table[1]:
            if row["CLASSIFICATION"] not in CLASSIFICATIONS:
                self.error(f"SCOPE_LEDGER: invalid CLASSIFICATION {row['CLASSIFICATION']}")

    def check_fast_path(self, mode: str, ipc_triggered: str) -> None:
        table = self.tables.get("FAST_PATH_CHECK")
        if not table:
            return
        rows = {row["GATE"]: row for row in table[1]}
        for gate in sorted(FAST_GATES - rows.keys()):
            self.error(f"FAST_PATH_CHECK: missing gate {gate}")
        results = {gate: rows[gate]["RESULT"] for gate in FAST_GATES if gate in rows}
        if any(value not in {"PASS", "FAIL"} for value in results.values()):
            self.error("FAST_PATH_CHECK: RESULT must be PASS or FAIL")
        if mode == "FAST_PATH":
            if len(results) != len(FAST_GATES) or any(value != "PASS" for value in results.values()):
                self.error("FAST_PATH requires all four gates to PASS")
            if ipc_triggered != "NO":
                self.error("FAST_PATH requires IPC_TRIGGERED=NO")
        elif results and all(value == "PASS" for value in results.values()):
            self.warn("FULL mode selected although all FAST_PATH_CHECK gates PASS")

    def resolve_path_line(self, raw_path: str, raw_line: str) -> tuple[Path, int]:
        path = Path(raw_path)
        if not path.is_absolute() and self.repo_root is not None:
            path = self.repo_root / path
        return path.resolve(), int(raw_line)

    def source_path(self, location: str) -> tuple[Path, int] | None:
        match = MARKDOWN_LINK_PATTERN.search(location)
        return self.resolve_path_line(*match.groups()) if match else None

    def source_links(self, value: str) -> list[tuple[Path, int]]:
        return [self.resolve_path_line(path, line) for path, line in MARKDOWN_LINK_PATTERN.findall(value)]

    def check_inventory(self) -> tuple[set[str], dict[str, int]]:
        table = self.tables.get("SOURCE_INVENTORY")
        if not table:
            return set(), {}
        inv_ids: set[str] = set()
        scope_counts = {scope: 0 for scope in SCOPES}
        seen_locations: set[tuple[Path, int]] = set()
        for row in table[1]:
            inv_id = row["INV_ID"]
            if not re.fullmatch(r"INV-\d+", inv_id):
                self.error(f"SOURCE_INVENTORY: invalid INV_ID {inv_id}")
            if inv_id in inv_ids:
                self.error(f"SOURCE_INVENTORY: duplicate INV_ID {inv_id}")
            inv_ids.add(inv_id)
            self.inventory_rows[inv_id] = row
            scope = row["SCOPE"]
            if scope not in SCOPES:
                self.error(f"{inv_id}: invalid SCOPE {scope}")
            else:
                scope_counts[scope] += 1
            if row["LEVEL"] not in LEVELS:
                self.error(f"{inv_id}: invalid LEVEL {row['LEVEL']}")
            if row["EVENT_ROLE"] not in EVENT_ROLES:
                self.error(f"{inv_id}: invalid EVENT_ROLE {row['EVENT_ROLE']}")
            if "HILOG_" not in row["HILOG"]:
                self.error(f"{inv_id}: HILOG column must contain one HILOG_* macro")
            macro_level = re.search(r"HILOG_(DEBUG|INFO|WARN|ERROR|FATAL)\b", row["HILOG"])
            if macro_level and row["LEVEL"] != macro_level.group(1):
                self.error(f"{inv_id}: LEVEL differs from HILOG macro")
            if re.search(r"\d+\s*[-–]\s*\d+", row["LOCATION"]):
                self.error(f"{inv_id}: LOCATION must not contain a line range")
            resolved = self.source_path(row["LOCATION"])
            if resolved is None:
                self.error(f"{inv_id}: LOCATION must be a markdown source link ending in :line")
                continue
            if resolved in seen_locations:
                self.error(f"SOURCE_INVENTORY: duplicate source location {resolved[0]}:{resolved[1]}")
            seen_locations.add(resolved)
            self.inventory_location_ids[resolved] = inv_id
            path, line_number = resolved
            if self.repo_root is not None or path.is_absolute():
                if not path.is_file():
                    self.error(f"{inv_id}: source file does not exist: {path}")
                else:
                    source_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                    if line_number < 1 or line_number > len(source_lines):
                        self.error(f"{inv_id}: source line out of range: {path}:{line_number}")
                    elif "HILOG_" not in source_lines[line_number - 1]:
                        self.error(f"{inv_id}: source link does not point to HILOG_*: {path}:{line_number}")
                    else:
                        source_level = re.search(r"HILOG_(DEBUG|INFO|WARN|ERROR|FATAL)\b", source_lines[line_number - 1])
                        if source_level and row["LEVEL"] != source_level.group(1):
                            self.error(f"{inv_id}: LEVEL differs from source macro at {path}:{line_number}")

        inv_numbers = sorted(int(INV_PATTERN.fullmatch(inv_id).group(1)) for inv_id in inv_ids if INV_PATTERN.fullmatch(inv_id))
        if inv_numbers and inv_numbers != list(range(1, len(inv_numbers) + 1)):
            self.error(f"SOURCE_INVENTORY: INV IDs must be continuous from INV-1, got {inv_numbers}")
        return inv_ids, scope_counts

    def check_candidate_screen(self, inv_ids: set[str]) -> tuple[set[str], dict[str, int]]:
        table = self.tables.get("CANDIDATE_SCREEN")
        screened_scope_counts = {scope: 0 for scope in SCOPES}
        if not table:
            return set(), screened_scope_counts
        log_ids: set[str] = set()
        target_rows: list[str] = []
        for row in table[1]:
            inv_id = row["INV_ID"]
            if inv_id in self.screen_rows:
                self.error(f"CANDIDATE_SCREEN: duplicate {inv_id}")
            self.screen_rows[inv_id] = row
            inventory = self.inventory_rows.get(inv_id)
            if inventory is None:
                self.error(f"CANDIDATE_SCREEN: unknown INV_ID {inv_id}")
                continue
            screened_scope_counts[inventory["SCOPE"]] += 1
            self_signal, relation_signal = row["SELF_SIGNAL"], row["RELATION_SIGNAL"]
            if self_signal not in SELF_SIGNALS:
                self.error(f"CANDIDATE_SCREEN {inv_id}: invalid SELF_SIGNAL {self_signal}")
            if relation_signal not in RELATION_SIGNALS:
                self.error(f"CANDIDATE_SCREEN {inv_id}: invalid RELATION_SIGNAL {relation_signal}")
            related = self.ids(INV_PATTERN, row["RELATED_INV_IDS"], "INV")
            if relation_signal == "NONE":
                if row["RELATED_INV_IDS"] != "NONE":
                    self.error(f"CANDIDATE_SCREEN {inv_id}: RELATION_SIGNAL=NONE requires RELATED_INV_IDS=NONE")
            else:
                if not related or not related <= inv_ids or inv_id in related:
                    self.error(f"CANDIDATE_SCREEN {inv_id}: relation requires valid other RELATED_INV_IDS")

            role, level = inventory["EVENT_ROLE"], inventory["LEVEL"]
            stable_key = row["STABLE_OBJECT_KEY"]
            if role == "ITERATION":
                if stable_key not in {"YES", "NO"}:
                    self.error(f"CANDIDATE_SCREEN {inv_id}: ITERATION requires STABLE_OBJECT_KEY=YES/NO")
                if stable_key == "NO" and self_signal != "UNKEYED_REPETITION":
                    self.error(f"CANDIDATE_SCREEN {inv_id}: unkeyed iteration requires UNKEYED_REPETITION")
            elif stable_key != "N/A":
                self.error(f"CANDIDATE_SCREEN {inv_id}: non-iteration requires STABLE_OBJECT_KEY=N/A")

            debug_dedup = row["DEBUG_DEDUP"]
            if debug_dedup not in DEBUG_DEDUP_VALUES:
                self.error(f"CANDIDATE_SCREEN {inv_id}: invalid DEBUG_DEDUP {debug_dedup}")
            if level == "DEBUG":
                if debug_dedup == "N/A":
                    self.error(f"CANDIDATE_SCREEN {inv_id}: DEBUG requires an explicit de-dup result")
                if debug_dedup in {"REPEATS_PRODUCTION", "REPEATS_DEBUG"}:
                    if relation_signal != "SAME_FACT" or not related:
                        self.error(f"CANDIDATE_SCREEN {inv_id}: repeated DEBUG requires SAME_FACT and related inventory")
            elif debug_dedup != "N/A":
                self.error(f"CANDIDATE_SCREEN {inv_id}: non-DEBUG requires DEBUG_DEDUP=N/A")

            result, log_id = row["SCREEN_RESULT"], row["LOG_ID"]
            if result not in CLASSIFICATIONS:
                self.error(f"CANDIDATE_SCREEN {inv_id}: invalid SCREEN_RESULT {result}")
            has_signal = self_signal != "NONE" or relation_signal != "NONE"
            if has_signal and result != "ACTION_CANDIDATE":
                self.error(f"CANDIDATE_SCREEN {inv_id}: non-NONE signal requires ACTION_CANDIDATE")
            if not has_signal and result == "ACTION_CANDIDATE":
                self.error(f"CANDIDATE_SCREEN {inv_id}: ACTION_CANDIDATE requires an observable signal")
            if result == "ACTION_CANDIDATE":
                if not re.fullmatch(r"LOG-\d+", log_id):
                    self.error(f"CANDIDATE_SCREEN {inv_id}: ACTION_CANDIDATE requires one LOG-n")
                elif log_id in log_ids:
                    self.error(f"CANDIDATE_SCREEN: duplicate LOG_ID {log_id}")
                else:
                    log_ids.add(log_id)
                    self.inventory_rows[log_id] = inventory
                    self.screen_rows[log_id] = row
                    location = self.source_path(inventory["LOCATION"])
                    if location:
                        self.inventory_location_ids[location] = log_id
            elif log_id not in {"-", "NONE", "N/A"}:
                self.error(f"CANDIDATE_SCREEN {inv_id}: non-candidate must not receive LOG_ID {log_id}")
            if self_signal == "USER_TARGET":
                target_rows.append(inv_id)
                if result != "ACTION_CANDIDATE" or log_id != "LOG-1":
                    self.error(f"CANDIDATE_SCREEN {inv_id}: USER_TARGET must be ACTION_CANDIDATE LOG-1")

        if set(self.screen_rows) & inv_ids != inv_ids or len(set(self.screen_rows) & inv_ids) != len(inv_ids):
            screened = set(self.screen_rows) & inv_ids
            self.error(f"CANDIDATE_SCREEN INV set differs from inventory: screened={sorted(screened)}, inventory={sorted(inv_ids)}")
        if len(target_rows) != 1:
            self.error(f"CANDIDATE_SCREEN requires exactly one USER_TARGET, got {target_rows}")
        log_numbers = sorted(int(LOG_PATTERN.fullmatch(log_id).group(1)) for log_id in log_ids)
        if log_numbers and log_numbers != list(range(1, len(log_numbers) + 1)):
            self.error(f"CANDIDATE_SCREEN: LOG IDs must be continuous from LOG-1, got {log_numbers}")
        if "LOG-1" not in log_ids:
            self.error("CANDIDATE_SCREEN: user target LOG-1 is missing")
        return log_ids, screened_scope_counts

    def check_reconciliation(self, scope_counts: dict[str, int], screened_scope_counts: dict[str, int]) -> None:
        table = self.tables.get("INVENTORY_RECONCILIATION")
        if not table:
            return
        rows = {row["SCOPE"]: row for row in table[1]}
        for scope in SCOPES:
            if scope not in rows:
                self.error(f"INVENTORY_RECONCILIATION: missing scope {scope}")
                continue
            row = rows[scope]
            values = (row["FOUND"], row["SCREENED"], row["GATE"])
            if values == ("N/A", "N/A", "N/A"):
                if scope == "TARGET_FUNCTION" or scope_counts.get(scope, 0) > 0:
                    self.error(f"INVENTORY_RECONCILIATION: {scope} cannot be N/A")
                continue
            if not row["FOUND"].isdigit() or not row["SCREENED"].isdigit():
                self.error(f"INVENTORY_RECONCILIATION: {scope} counts must be integers or all N/A")
                continue
            found, screened = int(row["FOUND"]), int(row["SCREENED"])
            if found != scope_counts.get(scope, 0):
                self.error(f"INVENTORY_RECONCILIATION: {scope} FOUND={found}, inventory has {scope_counts.get(scope, 0)}")
            if screened != screened_scope_counts.get(scope, 0) or screened != found:
                self.error(f"INVENTORY_RECONCILIATION: {scope} FOUND != SCREENED")
            if row["GATE"] != ("PASS" if found == screened else "FAIL"):
                self.error(f"INVENTORY_RECONCILIATION: {scope} GATE inconsistent with counts")

    def check_debug_proof(self, log_id: str, event_role: str, debug_value: str, proof: str, log_ids: set[str]) -> None:
        if debug_value == "CONTROL_INPUT":
            if (not re.fullmatch(r"BRANCH=.+", proof) or self.empty_value(proof.removeprefix("BRANCH="))
                    or not self.source_links(proof)):
                self.error(f"FACT_CARDS {log_id}: CONTROL_INPUT requires BRANCH=<source location>")
        elif debug_value == "INTERNAL_STAGE":
            match = re.fullmatch(r"DISTINGUISHES=(.+)", proof)
            generic = {"call", "entry", "success", "code", "flags", "调用", "入口", "成功"}
            if not match or match.group(1).strip().lower() in generic:
                self.error(f"FACT_CARDS {log_id}: INTERNAL_STAGE requires a specific non-generic stage")
        elif debug_value == "STATE_MACHINE_CONTEXT":
            match = re.fullmatch(r"TRANSITION=(.+);\s*OBJECT_ID=(.+)", proof)
            if not match or any(self.empty_value(value) for value in match.groups()):
                self.error(f"FACT_CARDS {log_id}: STATE_MACHINE_CONTEXT requires transition and stable object ID")
        elif debug_value == "CORRELATION_CONTEXT":
            match = re.fullmatch(r"KEY=(.+);\s*KEY_KIND=(OBJECT_ID|REQUEST_ID|TRACE_ID);\s*PEERS=(.+)", proof)
            if not match:
                self.error(f"FACT_CARDS {log_id}: CORRELATION_CONTEXT requires KEY, stable KEY_KIND, and PEERS")
            else:
                key, _, peers = match.groups()
                if self.empty_value(key):
                    self.error(f"FACT_CARDS {log_id}: correlation key is empty")
                peer_ids = self.ids(LOG_PATTERN, peers, "LOG")
                if len(peer_ids) < 2 or not peer_ids <= log_ids:
                    self.error(f"FACT_CARDS {log_id}: CORRELATION_CONTEXT needs at least two valid candidate peers")
        if event_role == "ITERATION" and not re.search(r"(?:OBJECT_ID|KEY)=[^;]+", proof):
            self.error(f"FACT_CARDS {log_id}: loop DEBUG requires a stable object key")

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
            inventory = self.inventory_rows.get(log_id)
            if inventory and row["EVENT_ROLE"] != inventory["EVENT_ROLE"]:
                self.error(f"FACT_CARDS {log_id}: EVENT_ROLE differs from SOURCE_INVENTORY")
            obligation, basis = row["OBLIGATION"], row["OBLIGATION_BASIS"]
            basis_gates, debug_value, debug_proof = row["BASIS_GATES"], row["DEBUG_VALUE"], row["DEBUG_PROOF"]
            if obligation not in OBLIGATIONS:
                self.error(f"FACT_CARDS {log_id}: invalid OBLIGATION {obligation}")
            elif obligation == "PRODUCTION_REQUIRED":
                if basis not in PRODUCTION_BASES:
                    self.error(f"FACT_CARDS {log_id}: invalid production basis {basis}")
                if basis == "FAILURE_KEY_OBJECT":
                    self.error(f"FACT_CARDS {log_id}: request/object fields cannot be an independent production obligation")
                if self.empty_value(row["BASIS_EVIDENCE"]):
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED needs BASIS_EVIDENCE")
                elif not self.source_links(row["BASIS_EVIDENCE"]):
                    self.error(f"FACT_CARDS {log_id}: BASIS_EVIDENCE must contain a source link")
                if self.empty_value(row["ABSENCE_CONSEQUENCE"]):
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED needs ABSENCE_CONSEQUENCE")
                if basis == "IMPORTANT_STATE_CHANGE" and basis_gates != STATE_CHANGE_GATES:
                    self.error(f"FACT_CARDS {log_id}: IMPORTANT_STATE_CHANGE requires all four fixed gates PASS")
                if basis != "IMPORTANT_STATE_CHANGE" and basis_gates != "N/A":
                    self.error(f"FACT_CARDS {log_id}: non-state production basis requires BASIS_GATES=N/A")
                if debug_value != "NONE" or debug_proof != "NONE":
                    self.error(f"FACT_CARDS {log_id}: PRODUCTION_REQUIRED requires DEBUG_VALUE/DEBUG_PROOF=NONE")
            elif obligation == "DEBUG_ONLY":
                if basis != "NONE" or basis_gates != "N/A":
                    self.error(f"FACT_CARDS {log_id}: DEBUG_ONLY requires basis NONE and BASIS_GATES=N/A")
                if debug_value not in DEBUG_VALUES or self.empty_value(debug_proof):
                    self.error(f"FACT_CARDS {log_id}: DEBUG_ONLY requires a valid DEBUG_VALUE and non-NONE DEBUG_PROOF")
                else:
                    self.check_debug_proof(log_id, row["EVENT_ROLE"], debug_value, debug_proof, log_ids)
            elif obligation == "NO_LOG_REQUIRED":
                if basis != "NONE" or basis_gates != "N/A" or debug_value != "NONE" or debug_proof != "NONE":
                    self.error(f"FACT_CARDS {log_id}: NO_LOG_REQUIRED requires NONE/N/A/NONE/NONE")
            elif obligation == "UNKNOWN":
                if basis != "UNKNOWN":
                    self.error(f"FACT_CARDS {log_id}: UNKNOWN requires OBLIGATION_BASIS=UNKNOWN")
                if basis_gates != "N/A":
                    self.error(f"FACT_CARDS {log_id}: UNKNOWN requires BASIS_GATES=N/A")
            if row["CURRENT_COVERAGE"] not in COVERAGES:
                self.error(f"FACT_CARDS {log_id}: invalid CURRENT_COVERAGE {row['CURRENT_COVERAGE']}")
        self.fact_card_rows = rows
        if set(rows) != log_ids:
            self.error(f"FACT_CARDS LOG set differs from candidates: facts={sorted(rows)}, candidates={sorted(log_ids)}")
        return {log_id: row["OBLIGATION"] for log_id, row in rows.items()}

    def check_actions(self, log_ids: set[str]) -> dict[str, str]:
        table = self.tables.get("ACTION_TABLE")
        if not table:
            return {}
        actions: dict[str, str] = {}
        public_non_target_keep = 0
        for row in table[1]:
            log_id, action = row["LOG_ID"], row["ACTION"]
            if log_id in self.action_rows:
                self.error(f"ACTION_TABLE: duplicate {log_id}")
            self.action_rows[log_id] = row
            actions[log_id] = action
            if action not in ACTIONS:
                self.error(f"ACTION_TABLE {log_id}: invalid ACTION {action}")
            public = row["PUBLIC"]
            if public not in {"YES", "NO"}:
                self.error(f"ACTION_TABLE {log_id}: PUBLIC must be YES or NO")
            if log_id == "LOG-1" and public != "YES":
                self.error("ACTION_TABLE LOG-1: user target requires PUBLIC=YES")
            if action != "KEEP" and public != "YES":
                self.error(f"ACTION_TABLE {log_id}: non-KEEP action requires PUBLIC=YES")
            if action == "KEEP" and log_id != "LOG-1" and public == "YES":
                public_non_target_keep += 1
            gates = row["DELETE_GATES"]
            if action == "DELETE":
                if not DELETE_GATE_PATTERN.fullmatch(gates):
                    self.error(f"ACTION_TABLE {log_id}: DELETE requires all five gates PASS in fixed format")
            elif gates != "N/A":
                self.error(f"ACTION_TABLE {log_id}: non-DELETE requires DELETE_GATES=N/A")
            dependencies = self.ids(LOG_PATTERN, row["DEPENDS_ON"], "LOG")
            if not dependencies <= log_ids:
                self.error(f"ACTION_TABLE {log_id}: DEPENDS_ON references unknown LOG IDs {sorted(dependencies - log_ids)}")
            if not self.has_chinese(row["CHANGE"]):
                self.error(f"ACTION_TABLE {log_id}: CHANGE must contain simplified Chinese instructions")
            if not self.has_chinese(row["RATIONALE"]):
                self.error(f"ACTION_TABLE {log_id}: RATIONALE must contain Chinese source reasoning")
            if self.sentence_count(row["RATIONALE"]) > 2:
                self.error(f"ACTION_TABLE {log_id}: RATIONALE exceeds two sentences")
        if set(self.action_rows) != log_ids:
            self.error(f"ACTION_TABLE LOG set differs from candidates: actions={sorted(self.action_rows)}, candidates={sorted(log_ids)}")
        if public_non_target_keep > 1:
            self.error("ACTION_TABLE: at most one non-target KEEP may use PUBLIC=YES")
        return actions

    def check_field_audit(self, log_ids: set[str], actions: dict[str, str]) -> None:
        required_logs = {log_id for log_id, action in actions.items() if action in {"MOVE_OR_ADD", "MERGE"}}
        table = self.tables.get("FIELD_AUDIT")
        if required_logs and not table:
            self.error(f"FIELD_AUDIT is required for {sorted(required_logs)}")
            return
        if not required_logs:
            if "FIELD_AUDIT" in self.headings:
                self.error("FIELD_AUDIT is present without MOVE_OR_ADD/MERGE")
            return
        assert table is not None
        grouped: dict[str, list[dict[str, str]]] = {}
        seen_symbols: set[tuple[str, str]] = set()
        for row in table[1]:
            log_id, symbol = row["LOG_ID"], row["SYMBOL"]
            grouped.setdefault(log_id, []).append(row)
            if log_id not in log_ids:
                self.error(f"FIELD_AUDIT: unknown LOG_ID {log_id}")
            elif actions.get(log_id) not in {"MOVE_OR_ADD", "MERGE"}:
                self.error(f"FIELD_AUDIT {log_id}: action does not transfer or merge fields")
            key = (log_id, symbol)
            if key in seen_symbols:
                self.error(f"FIELD_AUDIT {log_id}: duplicate SYMBOL {symbol}")
            seen_symbols.add(key)
            available, required = row["AVAILABLE_AT_SITE"], row["REQUIRED"]
            role, sensitivity, field_format = row["DIAGNOSTIC_ROLE"], row["SENSITIVITY"], row["FORMAT"]
            if role not in FIELD_ROLES:
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: invalid DIAGNOSTIC_ROLE {role}")
            if required not in {"YES", "NO"}:
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: REQUIRED must be YES or NO")
            if sensitivity not in SENSITIVITIES:
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: invalid SENSITIVITY {sensitivity}")
            if field_format not in FIELD_FORMATS:
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: invalid FORMAT {field_format}")
            if symbol == "NONE":
                if (available, role, required, sensitivity, field_format) != ("N/A", "IRRELEVANT", "NO", "N/A", "OMIT"):
                    self.error(f"FIELD_AUDIT {log_id}: SYMBOL=NONE requires N/A/IRRELEVANT/NO/N/A/OMIT")
                continue
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.\[\]-]*", symbol):
                self.error(f"FIELD_AUDIT {log_id}: invalid source identifier {symbol}")
            if available not in {"YES", "NO"}:
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: AVAILABLE_AT_SITE must be YES or NO")
            if not self.source_links(row["SOURCE_EVIDENCE"]):
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: SOURCE_EVIDENCE must contain a source link")
            if required == "YES":
                if available != "YES" or role == "IRRELEVANT":
                    self.error(f"FIELD_AUDIT {log_id}/{symbol}: required field must be available and diagnostic")
                if sensitivity in {"SECRET", "UNKNOWN", "N/A"} or field_format == "OMIT":
                    self.error(f"FIELD_AUDIT {log_id}/{symbol}: required field has unsafe or unknown sensitivity/format")
                if sensitivity == "PRIVATE" and field_format == "PUBLIC":
                    self.error(f"FIELD_AUDIT {log_id}/{symbol}: private field cannot use PUBLIC format")
                if symbol not in self.action_rows.get(log_id, {}).get("CHANGE", ""):
                    self.error(f"FIELD_AUDIT {log_id}/{symbol}: required field is absent from ACTION_TABLE CHANGE")
            if sensitivity in {"SECRET", "UNKNOWN"} and (required != "NO" or field_format != "OMIT"):
                self.error(f"FIELD_AUDIT {log_id}/{symbol}: SECRET/UNKNOWN fields must be omitted")

        if set(grouped) != required_logs:
            self.error(f"FIELD_AUDIT LOG set differs from MOVE/MERGE actions: fields={sorted(grouped)}, required={sorted(required_logs)}")
        for log_id in required_logs:
            rows = grouped.get(log_id, [])
            required_fields = [row for row in rows if row["REQUIRED"] == "YES"]
            if actions[log_id] == "MOVE_OR_ADD" and not required_fields:
                self.error(f"FIELD_AUDIT {log_id}: MOVE_OR_ADD requires at least one required field")
            if actions[log_id] == "MERGE" and not required_fields and not any(row["SYMBOL"] == "NONE" for row in rows):
                self.error(f"FIELD_AUDIT {log_id}: fieldless MERGE requires an explicit SYMBOL=NONE row")

    def check_message_audit(self, log_ids: set[str], actions: dict[str, str]) -> None:
        surviving = {
            log_id for log_id, action in actions.items()
            if action not in {"DELETE", "NO_DECISION_INSUFFICIENT_EVIDENCE"}
            and self.action_rows.get(log_id, {}).get("FINAL_LEVEL") != "NONE"
        }
        table = self.tables.get("MESSAGE_AUDIT")
        if surviving and not table:
            self.error(f"MESSAGE_AUDIT is required for surviving logs {sorted(surviving)}")
            return
        if not surviving:
            if "MESSAGE_AUDIT" in self.headings:
                self.error("MESSAGE_AUDIT is present although no candidate survives")
            return
        assert table is not None
        rows: dict[str, dict[str, str]] = {}
        for row in table[1]:
            log_id = row["LOG_ID"]
            if log_id in rows:
                self.error(f"MESSAGE_AUDIT: duplicate {log_id}")
            rows[log_id] = row
            if log_id not in log_ids:
                self.error(f"MESSAGE_AUDIT: unknown LOG_ID {log_id}")
            if row["OBSERVATION_MATCH"] not in {"PASS", "FAIL"}:
                self.error(f"MESSAGE_AUDIT {log_id}: invalid OBSERVATION_MATCH")
            if row["COMPLETION_OBSERVED"] not in {"YES", "NO", "UNKNOWN"}:
                self.error(f"MESSAGE_AUDIT {log_id}: invalid COMPLETION_OBSERVED")
            if row["CLAIMS_COMPLETION"] not in {"YES", "NO"}:
                self.error(f"MESSAGE_AUDIT {log_id}: invalid CLAIMS_COMPLETION")
            if row["SPECIFIC_TEXT"] not in {"PASS", "FAIL"}:
                self.error(f"MESSAGE_AUDIT {log_id}: invalid SPECIFIC_TEXT")
            if row["REQUIRED_REWRITE"] not in {"YES", "NO"}:
                self.error(f"MESSAGE_AUDIT {log_id}: invalid REQUIRED_REWRITE")
            if self.empty_value(row["OBSERVED_AT_SITE"]) or self.empty_value(row["CURRENT_CLAIM"]):
                self.error(f"MESSAGE_AUDIT {log_id}: observation and current claim are required")
            if not self.source_links(row["SOURCE_EVIDENCE"]):
                self.error(f"MESSAGE_AUDIT {log_id}: SOURCE_EVIDENCE must contain a source link")
            has_issue = (
                row["OBSERVATION_MATCH"] == "FAIL"
                or row["SPECIFIC_TEXT"] == "FAIL"
                or (row["CLAIMS_COMPLETION"] == "YES" and row["COMPLETION_OBSERVED"] != "YES")
            )
            expected_rewrite = "YES" if has_issue else "NO"
            if row["REQUIRED_REWRITE"] != expected_rewrite:
                self.error(f"MESSAGE_AUDIT {log_id}: REQUIRED_REWRITE inconsistent with message gates")
            if has_issue and actions.get(log_id) not in {"MOVE_OR_ADD", "MERGE"}:
                self.error(f"MESSAGE_AUDIT {log_id}: inaccurate surviving message requires MOVE_OR_ADD/MERGE")
        if set(rows) != surviving:
            self.error(f"MESSAGE_AUDIT LOG set differs from surviving logs: messages={sorted(rows)}, surviving={sorted(surviving)}")

    def check_debug_retention(self, actions: dict[str, str]) -> None:
        for log_id, row in self.fact_card_rows.items():
            if row["OBLIGATION"] != "DEBUG_ONLY" or row["DEBUG_VALUE"] != "CORRELATION_CONTEXT":
                continue
            match = re.fullmatch(r"KEY=(.+);\s*KEY_KIND=(OBJECT_ID|REQUEST_ID|TRACE_ID);\s*PEERS=(.+)", row["DEBUG_PROOF"])
            if not match:
                continue
            peers = self.ids(LOG_PATTERN, match.group(3), "LOG")
            retained = {peer for peer in peers if actions.get(peer) not in {"DELETE", "NO_DECISION_INSUFFICIENT_EVIDENCE"}}
            if len(retained) < 2:
                self.error(f"FACT_CARDS {log_id}: correlation context has fewer than two retained stages")

    def check_ownership(self, mode: str, log_ids: set[str], actions: dict[str, str]) -> set[str]:
        table = self.tables.get("FACT_OWNERSHIP")
        if not table:
            return set()
        fact_ids: set[str] = set()
        for row in table[1]:
            fact_id = row["FACT_ID"]
            if not re.fullmatch(r"FACT-\d+", fact_id):
                self.error(f"FACT_OWNERSHIP: invalid FACT_ID {fact_id}")
            if fact_id in fact_ids:
                self.error(f"FACT_OWNERSHIP: duplicate {fact_id}")
            fact_ids.add(fact_id)
            self.ownership_rows[fact_id] = row
            obligation = row["OBLIGATION"]
            if obligation not in OBLIGATIONS:
                self.error(f"FACT_OWNERSHIP {fact_id}: invalid OBLIGATION {obligation}")
            if row["POST_CHANGE_COVERAGE"] not in COVERAGES:
                self.error(f"FACT_OWNERSHIP {fact_id}: invalid POST_CHANGE_COVERAGE")
            for column in ("CURRENT_PRODUCERS", "FINAL_PRODUCERS"):
                references = self.ids(LOG_PATTERN, row[column], "LOG")
                if not references <= log_ids:
                    self.error(f"FACT_OWNERSHIP {fact_id}: {column} references unknown LOG IDs {sorted(references - log_ids)}")
                inv_references = self.ids(INV_PATTERN, row[column], "INV")
                if inv_references:
                    self.error(f"FACT_OWNERSHIP {fact_id}: {column} cannot use CONTROL_EVIDENCE {sorted(inv_references)}")
            if obligation == "PRODUCTION_REQUIRED":
                if self.empty_value(row["FINAL_PRODUCERS"]):
                    self.error(f"FACT_OWNERSHIP {fact_id}: production fact has no final producer")
                for final_log in self.ids(LOG_PATTERN, row["FINAL_PRODUCERS"], "LOG"):
                    if actions.get(final_log) in {"DELETE", "DEMOTE_TO_DEBUG"}:
                        self.error(f"FACT_OWNERSHIP {fact_id}: final producer {final_log} is {actions[final_log]}")
        fact_numbers = sorted(int(FACT_PATTERN.fullmatch(fact_id).group(1)) for fact_id in fact_ids if FACT_PATTERN.fullmatch(fact_id))
        if fact_numbers and fact_numbers != list(range(1, len(fact_numbers) + 1)):
            self.error(f"FACT_OWNERSHIP: FACT IDs must be continuous from FACT-1, got {fact_numbers}")
        if mode == "FULL" and not fact_ids:
            self.error("FULL mode requires at least one FACT_OWNERSHIP row")
        return fact_ids

    def check_action_fact_refs(self, mode: str, fact_ids: set[str]) -> None:
        for log_id, row in self.action_rows.items():
            refs = self.ids(FACT_PATTERN, row["FACT_IDS"], "FACT")
            if not refs <= fact_ids:
                self.error(f"ACTION_TABLE {log_id}: FACT_IDS references unknown facts {sorted(refs - fact_ids)}")
            if mode == "FULL" and row["FACT_IDS"] not in {"NONE", "N/A", "-"} and not refs:
                self.error(f"ACTION_TABLE {log_id}: malformed FACT_IDS")

    def check_post_change(self, log_ids: set[str], inv_ids: set[str], actions: dict[str, str]) -> None:
        required = {
            "PRODUCTION_FACTS", "DEBUG_FACTS", "NO_LOG_FACTS", "NON_LOG_CHANNELS", "ACTUAL_PRINT_CHAINS",
            "INVALIDATED_COVERAGE_OR_DELETE_CYCLE", "RUNTIME_DEPENDENCIES",
        }
        for key in sorted(required - self.post_fields.keys()):
            self.error(f"POST_CHANGE_CHECK: missing field {key}")
        valid_ids = log_ids | inv_ids
        for key, value in self.post_fields.items():
            refs = set(ANY_AUDIT_ID_PATTERN.findall(value))
            if not refs <= valid_ids:
                self.error(f"POST_CHANGE_CHECK {key}: unknown inventory IDs {sorted(refs - valid_ids)}")
        actual_chain = self.post_fields.get("ACTUAL_PRINT_CHAINS", "")
        actual_logs = self.ids(LOG_PATTERN, actual_chain, "LOG")
        invisible = {log_id for log_id in actual_logs if actions.get(log_id) in {"DELETE", "DEMOTE_TO_DEBUG"}}
        if invisible:
            self.error(f"POST_CHANGE_CHECK: production print chain contains deleted/debug-only logs {sorted(invisible)}")
        production_text = self.post_fields.get("PRODUCTION_FACTS", "")
        for fact_id, row in self.ownership_rows.items():
            if row["OBLIGATION"] != "PRODUCTION_REQUIRED":
                continue
            if fact_id not in production_text:
                self.error(f"POST_CHANGE_CHECK: production fact {fact_id} is missing from PRODUCTION_FACTS")
            for final_log in self.ids(LOG_PATTERN, row["FINAL_PRODUCERS"], "LOG"):
                if final_log not in production_text:
                    self.error(f"POST_CHANGE_CHECK: final producer {final_log} is missing from PRODUCTION_FACTS")

    def check_audit_ids(self, context: str, value: str, log_ids: set[str], inv_ids: set[str], allow_unknown: bool) -> set[str]:
        if value in {"NONE", "N/A"} or (allow_unknown and value == "UNKNOWN"):
            return set()
        refs = set(ANY_AUDIT_ID_PATTERN.findall(value))
        if not refs:
            self.error(f"{context}: must reference LOG-n/INV-n or an allowed empty value")
            return set()
        valid = log_ids | inv_ids
        if not refs <= valid:
            self.error(f"{context}: unknown inventory IDs {sorted(refs - valid)}")
        for ref in refs & inv_ids:
            screen = self.screen_rows.get(ref)
            if screen and screen["SCREEN_RESULT"] == "ACTION_CANDIDATE":
                self.error(f"{context}: candidate must be referenced by {screen['LOG_ID']}, not {ref}")
            if screen and screen["SCREEN_RESULT"] == "EXCLUDE":
                self.error(f"{context}: excluded HILOG {ref} cannot be on an actual path")
        return refs

    def check_evidence_hilog_links(self, context: str, evidence: str, reached_ids: set[str]) -> None:
        for location in self.source_links(evidence):
            path, line = location
            if not path.is_file():
                continue
            source_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            if 1 <= line <= len(source_lines) and "HILOG_" in source_lines[line - 1]:
                inventory_id = self.inventory_location_ids.get(location)
                if inventory_id is None:
                    self.error(f"{context}: HILOG source evidence is absent from inventory: {path}:{line}")
                elif inventory_id not in reached_ids:
                    self.error(f"{context}: HILOG source evidence {inventory_id} is absent from reached/actual IDs")

    def check_ipc(self, log_ids: set[str], inv_ids: set[str]) -> bool:
        table = self.tables.get("IPC_MATRIX")
        has_unknown = False
        if not table:
            return False
        for row in table[1]:
            if any("UNKNOWN" in value for value in row.values()):
                has_unknown = True
            context = f"IPC_MATRIX {row['SAMPLE_ID']} ACTUAL_HILOG"
            refs = self.check_audit_ids(context, row["ACTUAL_HILOG"], log_ids, inv_ids, allow_unknown=True)
            self.check_evidence_hilog_links(f"IPC_MATRIX {row['SAMPLE_ID']}", row["SOURCE_EVIDENCE"], refs)
        return has_unknown

    def check_paths(self, log_ids: set[str], inv_ids: set[str]) -> None:
        table = self.tables.get("PATH_REACHABILITY")
        if not table:
            return
        for row in table[1]:
            context = f"PATH_REACHABILITY {row['PATH_ID']} REACHED_HILOGS"
            refs = self.check_audit_ids(context, row["REACHED_HILOGS"], log_ids, inv_ids, allow_unknown=False)
            self.check_evidence_hilog_links(f"PATH_REACHABILITY {row['PATH_ID']}", row["SOURCE_EVIDENCE"], refs)

    def check_path_trigger(self) -> None:
        needs_path = False
        for row in self.action_rows.values():
            if row["ACTION"] not in {"DELETE", "DEMOTE_TO_DEBUG", "MERGE"}:
                continue
            for dependency in self.ids(LOG_PATTERN, row["DEPENDS_ON"], "LOG"):
                source = self.inventory_rows.get(dependency)
                if source and source["SCOPE"] in {"DIRECT_CALLER", "IPC_ACTUAL_PATH"}:
                    needs_path = True
        has_path = "PATH_REACHABILITY" in self.headings
        if needs_path and not has_path:
            self.error("PATH_REACHABILITY is required because an action depends on caller/boundary HILOG coverage")
        if has_path and not needs_path:
            self.error("PATH_REACHABILITY is present without a caller/boundary HILOG coverage dependency")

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
        invalidated = self.post_fields.get("INVALIDATED_COVERAGE_OR_DELETE_CYCLE", "NONE")
        if invalidated != "NONE" and rows.get("POST_CHANGE_PATHS_CLOSED", {}).get("RESULT") == "PASS":
            self.error("CONFIDENCE_GATES POST_CHANGE_PATHS_CLOSED cannot PASS with an unresolved post-change issue")
        confidence = self.final_fields.get("confidence")
        if confidence not in {"HIGH", "MEDIUM", "LOW"}:
            self.error("FINAL: confidence must be HIGH, MEDIUM, or LOW")
        elif confidence == "HIGH":
            failed = [gate for gate, row in rows.items() if row["RESULT"] == "FAIL"]
            if failed:
                self.error(f"confidence HIGH with failed applicable gates: {failed}")
            if has_ipc_unknown:
                self.error("confidence HIGH with UNKNOWN in IPC_MATRIX")

    def check_final(self) -> None:
        required = {
            "preferred_plan", "acceptable_alternatives", "confidence", "requires_human_confirmation",
            "public_conclusion", "public_impact", "public_risks",
        }
        for key in sorted(required - self.final_fields.keys()):
            self.error(f"FINAL: missing field {key}")
        if self.final_fields.get("preferred_plan") != "ACTION_TABLE":
            self.error("FINAL: preferred_plan must be ACTION_TABLE")
        for key in ("public_conclusion", "public_impact"):
            value = self.final_fields.get(key, "")
            if not self.has_chinese(value):
                self.error(f"FINAL: {key} must contain simplified Chinese")
        if self.sentence_count(self.final_fields.get("public_conclusion", "")) != 1:
            self.error("FINAL: public_conclusion must be exactly one sentence")
        if self.sentence_count(self.final_fields.get("public_impact", "")) > 2:
            self.error("FINAL: public_impact exceeds two sentences")
        risks = self.final_fields.get("public_risks", "")
        if risks != "NONE" and not self.has_chinese(risks):
            self.error("FINAL: public_risks must be NONE or simplified Chinese")

    def public_report(self) -> str:
        rows: list[str] = []
        for log_id in sorted(self.action_rows, key=lambda item: int(LOG_PATTERN.fullmatch(item).group(1))):
            row = self.action_rows[log_id]
            if row["PUBLIC"] != "YES":
                continue
            inventory = self.inventory_rows[log_id]
            rows.append(f"| {inventory['LOCATION']} | {row['CHANGE']} | {row['RATIONALE']} |")
        parts = [
            "## 审查结论", "", self.final_fields.get("public_conclusion", ""), "",
            "## 修改方案", "", "| 位置 | 建议 | 理由 |", "| --- | --- | --- |", *rows, "",
            "## 影响", "", self.final_fields.get("public_impact", ""),
        ]
        risks = self.final_fields.get("public_risks", "NONE")
        if risks != "NONE":
            parts.extend(["", "## 风险或待确认项", "", risks])
        return "\n".join(parts).rstrip() + "\n"

    def check_public_report(self, public_text: str) -> None:
        expected = self.public_report()
        if public_text.rstrip() + "\n" != expected:
            self.error("public report differs from the linted internal ACTION_TABLE/FINAL projection")
        if not all(heading in public_text for heading in ("## 审查结论", "## 修改方案", "## 影响")):
            self.error("public report is missing required Chinese headings")
        forbidden = {
            "EXECUTION_MODE", "FAST_PATH_CHECK", "SOURCE_INVENTORY", "CANDIDATE_SCREEN", "FACT_CARDS",
            "SCOPE_LEDGER", "IPC_MATRIX", "PATH_REACHABILITY", "FIELD_AUDIT", "MESSAGE_AUDIT",
            "CONFIDENCE_GATES", "report_lint",
        }
        for token in sorted(forbidden):
            if token in public_text:
                self.error(f"public report leaks internal audit content: {token}")
        chinese_chars = len(CJK_PATTERN.findall(public_text))
        if chinese_chars > 800:
            self.error(f"public report is too long: {chinese_chars} Chinese characters (max 800)")
        elif chinese_chars < 120:
            self.warn(f"public report is very short: {chinese_chars} Chinese characters")

    def emit_result(self) -> None:
        for warning in self.warnings:
            print(f"WARNING: {warning}")
        for error in self.errors:
            print(f"ERROR: {error}")
        if self.errors:
            print(f"FAIL: {len(self.errors)} error(s), {len(self.warnings)} warning(s)")
        else:
            print(f"PASS: 0 errors, {len(self.warnings)} warning(s)")

    def run(self, public_report: str | None = None, emit: bool = True) -> int:
        artifact_match = re.search(r"^ARTIFACT:\s*INTERNAL_AUDIT\s*$", self.text, re.MULTILINE)
        mode_match = re.search(r"^EXECUTION_MODE:\s*(FAST_PATH|FULL)\s*$", self.text, re.MULTILINE)
        ipc_match = re.search(r"^IPC_TRIGGERED:\s*(YES|NO)\s*$", self.text, re.MULTILINE)
        if not artifact_match:
            self.error("missing exact ARTIFACT: INTERNAL_AUDIT line")
        mode = mode_match.group(1) if mode_match else "FULL"
        ipc_triggered = ipc_match.group(1) if ipc_match else "NO"
        if not mode_match:
            self.error("missing exact EXECUTION_MODE line")
        if not ipc_match:
            self.error("missing exact IPC_TRIGGERED line")

        self.parse()
        self.require_structure(mode, ipc_triggered)
        self.check_placeholders_and_claims()
        self.check_fast_path(mode, ipc_triggered)
        self.check_scope_ledger()
        inv_ids, scope_counts = self.check_inventory()
        log_ids, screened_scope_counts = self.check_candidate_screen(inv_ids)
        self.check_reconciliation(scope_counts, screened_scope_counts)
        obligations = self.check_fact_cards(log_ids)
        actions = self.check_actions(log_ids)
        self.check_field_audit(log_ids, actions)
        self.check_message_audit(log_ids, actions)
        self.check_debug_retention(actions)
        if mode == "FAST_PATH":
            high_risk = {key: value for key, value in obligations.items() if value in {"PRODUCTION_REQUIRED", "UNKNOWN"}}
            if high_risk:
                self.error(f"FAST_PATH cannot contain production or unknown facts: {high_risk}")
            disallowed = {key: value for key, value in actions.items()
                          if value in {"MERGE", "MOVE_OR_ADD", "RATE_LIMIT_OR_AGGREGATE"}}
            if disallowed:
                self.error(f"FAST_PATH contains actions that require FULL mode: {disallowed}")
            external = {scope: count for scope, count in scope_counts.items() if scope != "TARGET_FUNCTION" and count > 0}
            if external:
                self.error(f"FAST_PATH contains cross-function or boundary inventory: {external}")
        fact_ids = self.check_ownership(mode, log_ids, actions)
        self.check_action_fact_refs(mode, fact_ids)
        self.check_post_change(log_ids, inv_ids, actions)
        has_ipc_unknown = self.check_ipc(log_ids, inv_ids)
        self.check_paths(log_ids, inv_ids)
        self.check_path_trigger()
        self.check_final()
        self.check_confidence(ipc_triggered, has_ipc_unknown)
        if public_report is not None:
            self.check_public_report(public_report)

        if emit:
            self.emit_result()
        return 1 if self.errors else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Internal Markdown audit path, or - for stdin")
    parser.add_argument("--repo-root", type=Path, help="Resolve relative source links and verify HILOG lines")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--generate-public", type=Path, help="Write the validated public Chinese report")
    output.add_argument("--public-report", type=Path, help="Validate an existing public report against the internal audit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    text = sys.stdin.read() if args.report == "-" else Path(args.report).read_text(encoding="utf-8")
    repo_root = args.repo_root.resolve() if args.repo_root else None
    lint = ReportLint(text, repo_root)
    public_text = args.public_report.read_text(encoding="utf-8") if args.public_report else None
    result = lint.run(public_text, emit=not bool(args.generate_public))
    if args.generate_public and result == 0:
        if not args.generate_public.parent.is_dir():
            print(f"ERROR: public output parent does not exist: {args.generate_public.parent}")
            return 1
        generated = lint.public_report()
        lint.check_public_report(generated)
        if lint.errors:
            lint.emit_result()
            return 1
        args.generate_public.write_text(generated, encoding="utf-8")
        lint.emit_result()
        print(f"WROTE: {args.generate_public}")
    elif args.generate_public:
        lint.emit_result()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
