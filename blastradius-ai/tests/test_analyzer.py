import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from analyzer import analyze

S = pathlib.Path(__file__).resolve().parents[1] / "samples"
OLD, NEW = (S / "old.py").read_text(), (S / "new.py").read_text()


def test_sample_changes():
    r = analyze(OLD, NEW)
    assert r["changes"]["modified"] == ["calculate_discount"]
    assert r["changes"]["added"] == ["refund_order"]
    assert r["changes"]["deleted"] == ["calculate_tax"]


def test_sample_callers():
    r = analyze(OLD, NEW)
    assert r["callers"]["calculate_discount"] == ["apply_loyalty_points", "generate_invoice", "refund_order"]
    assert r["callers"]["calculate_tax"] == ["place_order"]
    assert r["possibly_broken_callers"] == ["place_order"]
    assert "calculate_discount" in r["diffs"]


def test_formatting_only_not_modified():
    a = "def f(x):\n    return x+1\n"
    b = "# note\ndef f( x ):\n    return  x + 1   # comment\n"
    assert analyze(a, b)["changes"]["modified"] == []


def test_class_methods_and_async():
    a = "class A:\n    def m(self):\n        return 1\nasync def g():\n    pass\n"
    b = "class A:\n    def m(self):\n        return 2\n    def n(self):\n        return self.m()\nasync def g():\n    pass\n"
    r = analyze(a, b)
    assert r["changes"]["modified"] == ["A.m"]
    assert r["changes"]["added"] == ["A.n"]
    assert r["callers"]["A.m"] == ["A.n"]


def test_syntax_error():
    r = analyze("def f(:\n", "def f(): pass\n")
    assert "syntax error" in r["error"]
