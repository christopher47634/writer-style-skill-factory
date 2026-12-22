import json
import os
import sys

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import compare_eval_runs as cmp  # noqa: E402


def _make_report(entries):
    return {
        "generator": "demo-gen",
        "judge": "demo-judge",
        "skills": entries,
    }


def test_compare_reports_detects_improvement_and_regression():
    base = _make_report({
        "demo-skill": [
            {"id": 1, "variant": "with_skill", "verdict": "pass", "overall": 4.2, "checks_passed": 3, "prose_warnings_total": 0},
            {"id": 2, "variant": "with_skill", "verdict": "fail", "overall": 3.0, "checks_passed": 2, "prose_warnings_total": 2},
        ]
    })
    cand = _make_report({
        "demo-skill": [
            {"id": 1, "variant": "with_skill", "verdict": "fail", "overall": 3.5, "checks_passed": 2, "prose_warnings_total": 1},
            {"id": 2, "variant": "with_skill", "verdict": "pass", "overall": 4.1, "checks_passed": 3, "prose_warnings_total": 0},
        ]
    })
    diff = cmp.compare_reports(base, cand, tolerance=0.05)
    assert diff["improved"] == 1
    assert diff["regressions"] == 1
    assert diff["unchanged"] == 0
    statuses = {r["case"]: r["status"] for r in diff["rows"]}
    assert statuses["1"] == "REGRESSION"
    assert statuses["2"] == "IMPROVED"
    md = cmp.render_markdown(diff)
    assert "REGRESSION" in md
    assert "IMPROVED" in md


def test_cli_fail_on_regression_exit_code(tmp_path):
    base_path = tmp_path / "base.json"
    cand_path = tmp_path / "cand.json"
    base_path.write_text(json.dumps(_make_report({
        "s": [{"id": 1, "variant": "with_skill", "verdict": "pass", "overall": 4.5, "checks_passed": 1, "prose_warnings_total": 0}]
    })), encoding="utf-8")
    cand_path.write_text(json.dumps(_make_report({
        "s": [{"id": 1, "variant": "with_skill", "verdict": "pass", "overall": 4.0, "checks_passed": 1, "prose_warnings_total": 0}]
    })), encoding="utf-8")

    assert cmp.main([str(base_path), str(cand_path), "--fail-on-regression", "--tolerance", "0.1"]) == 1
    assert cmp.main([str(base_path), str(cand_path), "--fail-on-regression", "--tolerance", "0.6"]) == 0


def _entry(verdict, overall=None, checks=3):
    return {"id": 1, "variant": "with_skill", "verdict": verdict, "overall": overall, "checks_passed": checks}


def test_verdict_drop_is_a_regression_even_when_overall_does_not_move():
    # evaluate.py writes lowercase pass / fail / error; --no-judge runs have no overall at all.
    for before, after in [
        (_entry("pass", 4.0), _entry("fail", 4.0)),
        (_entry("pass"), _entry("fail", checks=0)),
        (_entry("pass", 4.0), _entry("error")),
    ]:
        diff = cmp.compare_reports(_make_report({"s": [before]}), _make_report({"s": [after]}))
        assert diff["regressions"] == 1, (before, after)


def test_fail_on_regression_rejects_a_candidate_with_missing_cases(tmp_path):
    base_path, cand_path = tmp_path / "base.json", tmp_path / "cand.json"
    base_path.write_text(json.dumps(_make_report({"s": [_entry("pass", 4.0)]})), encoding="utf-8")
    cand_path.write_text(json.dumps(_make_report({})), encoding="utf-8")
    assert cmp.main([str(base_path), str(cand_path), "--fail-on-regression"]) == 1
    assert cmp.main([str(base_path), str(cand_path)]) == 0
