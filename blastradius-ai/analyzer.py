"""Static analysis engine for BlastRadius AI (stdlib only, no LLM calls)."""
from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass


@dataclass
class FunctionInfo:
    name: str          # qualified name, e.g. "Cart.add"
    dump: str          # normalized AST (ignores comments/formatting/line numbers)
    source: str
    calls: list[str]   # last-segment names of everything it calls

    @property
    def short_name(self) -> str:
        return self.name.split(".")[-1]


@dataclass
class ChangeSet:
    added: list[str]
    deleted: list[str]
    modified: list[str]


def _call_name(node: ast.Call) -> str | None:
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


class _Collector(ast.NodeVisitor):
    def __init__(self, src: str):
        self.src = src
        self.stack: list[str] = []
        self.funcs: dict[str, FunctionInfo] = {}

    def visit_ClassDef(self, node: ast.ClassDef):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def _visit_func(self, node):
        qname = ".".join(self.stack + [node.name])
        calls = sorted({n for c in ast.walk(node)
                        if isinstance(c, ast.Call) and (n := _call_name(c))})
        self.funcs[qname] = FunctionInfo(
            qname,
            ast.dump(node, include_attributes=False),
            ast.get_source_segment(self.src, node) or "",
            calls,
        )
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func


def extract_functions(source: str) -> dict[str, FunctionInfo]:
    """Parse source and return every function/method keyed by qualified name."""
    tree = ast.parse(source)
    c = _Collector(source)
    c.visit(tree)
    return c.funcs


def compare(old: dict[str, FunctionInfo], new: dict[str, FunctionInfo]) -> ChangeSet:
    return ChangeSet(
        added=sorted(new.keys() - old.keys()),
        deleted=sorted(old.keys() - new.keys()),
        modified=sorted(k for k in old.keys() & new.keys() if old[k].dump != new[k].dump),
    )


def _reverse_index(funcs: dict[str, FunctionInfo]) -> dict[str, set[str]]:
    """Map a called name -> set of functions that call it (built once, O(total calls))."""
    index: dict[str, set[str]] = {}
    for f in funcs.values():
        for called in f.calls:
            index.setdefault(called, set()).add(f.name)
    return index


def find_direct_callers(changes: ChangeSet,
                        old: dict[str, FunctionInfo],
                        new: dict[str, FunctionInfo]) -> dict[str, list[str]]:
    """Map each changed function to the functions that call it directly.
    Deleted functions are searched in the OLD code (those callers may now be broken)."""
    old_idx, new_idx = _reverse_index(old), _reverse_index(new)
    result: dict[str, list[str]] = {}
    for group, idx in ((changes.added, new_idx), (changes.modified, new_idx), (changes.deleted, old_idx)):
        for name in group:
            short = name.split(".")[-1]
            result[name] = sorted(idx.get(short, set()) - {name})
    return result


def analyze(old_src: str, new_src: str) -> dict:
    """Run the full static analysis. Returns a JSON-serializable dict."""
    try:
        old = extract_functions(old_src)
    except SyntaxError as e:
        return {"error": f"Previous version has a syntax error (line {e.lineno}): {e.msg}"}
    try:
        new = extract_functions(new_src)
    except SyntaxError as e:
        return {"error": f"Updated version has a syntax error (line {e.lineno}): {e.msg}"}

    changes = compare(old, new)
    callers = find_direct_callers(changes, old, new)
    deleted_set = set(changes.deleted)
    broken = sorted({c for d in deleted_set for c in callers[d] if c in new})

    diffs = {
        name: "\n".join(difflib.unified_diff(
            old[name].source.splitlines(), new[name].source.splitlines(),
            "previous", "updated", lineterm=""))
        for name in changes.modified
    }
    return {
        "error": None,
        "changes": {"added": changes.added, "deleted": changes.deleted, "modified": changes.modified},
        "callers": callers,
        "possibly_broken_callers": broken,
        "diffs": diffs,
    }
