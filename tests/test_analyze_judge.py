"""S11 analysis: reproducible agreement numbers from committed CSVs. No API, no images."""
import csv
import json
from pathlib import Path

import pytest

from vioreg import analyze_judge as aj

LAB = Path(__file__).resolve().parents[1] / "labels"
SEQS = ["S1", "S2", "S3", "S4"]
SRC = ["injected", "control", "natural"]
CYC = ["motion_blur", "illumination", "no_visual_cause", "low_texture"]


def make(tmp_path, judge_of=None, n=24, repeats=3, split_of=None, conf=0.6):
    """n windows, window i in sequence S{i%4}, source cycling, human label cycling CYC.
    judge_of(i, human_label, run) -> label (default: agrees with the human)."""
    ids = [f"{i:010x}" for i in range(n)]
    human = {w: CYC[i % 4] for i, w in enumerate(ids)}
    d = tmp_path / "labels"
    d.mkdir()
    with open(d / "human_v1.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["window_id", "label", "labeled_at_utc", "notes"])
        for k, v in human.items():
            w.writerow([k, v, "t", ""])
    with open(d / "windows.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["window_id", "sequence", "run_id", "source", "t0", "t1",
                                       "peak_err_m", "sheet"])
        for i, k in enumerate(ids):
            w.writerow([k, SEQS[i % 4], "r", SRC[i % 3], 0, 1, 0.1, f"sheets/{k}.png"])
    with open(d / "split.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["window_id", "split"])
        for i, k in enumerate(ids):
            w.writerow([k, (split_of(i) if split_of else "test")])
    judge_of = judge_of or (lambda i, h, r: h)
    with open(d / "judge.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["window_id", "split", "run", "label", "confidence", "evidence", "model",
                    "prompt_version", "settings", "cached", "ok"])
        for i, k in enumerate(ids):
            for r in range(repeats):
                w.writerow([k, "test", r, judge_of(i, human[k], r), conf, f"ev {k}", "m", "v2", "s",
                            False, True])
    return d, ids, human


def run(d, split="test", **kw):
    judge = aj.load_judge(d / "judge.csv", split)
    human = {r["window_id"]: r["label"] for r in aj._rows(d / "human_v1.csv")}
    windows = {r["window_id"]: r for r in aj._rows(d / "windows.csv")}
    ids = {r["window_id"] for r in aj._rows(d / "split.csv") if r["split"] == split}
    return aj.analyse(judge, human, windows, ids), judge, human


def test_majority_and_tie_rule():
    assert aj.majority([(0, "a"), (1, "b"), (2, "a")]) == ("a", 2)
    assert aj.majority([(2, "c"), (0, "x"), (1, "y")]) == ("x", 1)   # 3-way tie: lowest run
    assert aj.majority([(0, "a"), (1, "a"), (2, "a")]) == ("a", 3)


def test_perfect_judge_has_kappa_one_and_full_agreement(tmp_path):
    d, _, _ = make(tmp_path)
    res, _, _ = run(d)
    assert res["kappa"] == pytest.approx(1.0) and res["raw_agreement"] == 1.0
    assert res["n"] == 24 and res["n_sequences"] == 4 and res["windows_not_unanimous"] == 0
    assert all(v["raw_agreement"] == 1.0 for v in res["by_source"].values())


def test_one_dissenting_repeat_is_outvoted_and_counted(tmp_path):
    d, _, _ = make(tmp_path, judge_of=lambda i, h, r: "unclear" if (i == 0 and r == 1) else h)
    res, judge, _ = run(d)
    assert res["raw_agreement"] == 1.0 and res["windows_not_unanimous"] == 1
    assert judge[f"{0:010x}"]["votes"] == 2


def test_systematic_error_lowers_kappa_and_shows_in_the_confusion(tmp_path):
    d, _, _ = make(tmp_path, judge_of=lambda i, h, r: "no_visual_cause" if h == "illumination" else h)
    res, _, _ = run(d)
    assert res["raw_agreement"] == pytest.approx(18 / 24) and res["kappa"] < 1
    lab = res["labels"]
    row = res["confusion_human_rows_judge_cols"][lab.index("illumination")]
    assert row[lab.index("no_visual_cause")] == 6 and row[lab.index("illumination")] == 0


def test_by_source_and_per_sequence_counts(tmp_path):
    d, ids, human = make(tmp_path, judge_of=lambda i, h, r: h if i % 3 != 0 else "unclear")
    res, _, _ = run(d)
    assert res["by_source"]["injected"]["raw_agreement"] == 0.0       # i % 3 == 0 is injected
    assert res["by_source"]["control"]["raw_agreement"] == 1.0
    assert sum(v["n"] for v in res["per_sequence"].values()) == 24
    assert sum(v["agree"] for v in res["per_sequence"].values()) == 16


def test_ci_is_deterministic_and_resamples_sequences(tmp_path):
    d, _, _ = make(tmp_path, judge_of=lambda i, h, r: "no_visual_cause" if i % 5 == 0 else h)
    r1, _, _ = run(d)
    r2, _, _ = run(d)
    assert r1["kappa_ci95_by_sequence"] == r2["kappa_ci95_by_sequence"]
    lo, hi = r1["kappa_ci95_by_sequence"]
    assert lo <= hi <= 1.0


def test_incomplete_or_foreign_coverage_is_an_error(tmp_path):
    d, ids, human = make(tmp_path, split_of=lambda i: "test" if i < 20 else "dev")
    judge = aj.load_judge(d / "judge.csv", "test")
    windows = {r["window_id"]: r for r in aj._rows(d / "windows.csv")}
    with pytest.raises(ValueError, match="outside the split"):
        aj.analyse(judge, human, windows, set(ids[:20]))
    with pytest.raises(ValueError, match="missing"):
        aj.analyse({k: v for k, v in judge.items() if k != ids[0]}, human, windows, set(ids))


def test_wrong_split_or_failed_rows_are_refused(tmp_path):
    d, _, _ = make(tmp_path)
    with pytest.raises(ValueError, match="expected only dev"):
        aj.load_judge(d / "judge.csv", "dev")
    rows = aj._rows(d / "judge.csv")
    rows[0]["ok"] = "False"
    with open(d / "bad.csv", "w", newline="") as f:
        w = __import__("csv").DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError, match="not ok"):
        aj.load_judge(d / "bad.csv", "test")


def test_uneven_repeats_are_refused(tmp_path):
    d, _, _ = make(tmp_path)
    rows = aj._rows(d / "judge.csv")[:-1]
    with open(d / "short.csv", "w", newline="") as f:
        w = __import__("csv").DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError, match="different numbers of repeats"):
        aj.load_judge(d / "short.csv", "test")


def test_informative_disagreements_are_unanimous_confident_and_varied(tmp_path):
    d, _, _ = make(tmp_path, n=40,
                   judge_of=lambda i, h, r: ("unclear" if i == 1 and r == 0 else
                                             "no_visual_cause" if h == "illumination" else h))
    _, judge, human = run(d)
    dis = aj.informative_disagreements(judge, human, k=8)
    assert 0 < len(dis) <= 8
    assert all(x["human"] != x["judge"] for x in dis)
    pairs = [(x["human"], x["judge"]) for x in dis]
    assert max(pairs.count(p) for p in set(pairs)) <= 3                # at most 3 per kind of error
    assert all(judge[x["window_id"]]["votes"] == 3 for x in dis)


def test_markdown_and_cli_end_to_end(tmp_path):
    d, _, _ = make(tmp_path, judge_of=lambda i, h, r: "no_visual_cause" if i % 4 == 1 else h)
    out_j, out_m = tmp_path / "o" / "r.json", tmp_path / "o" / "r.md"
    assert aj.main(["--judge", str(d / "judge.csv"), "--split", "test", "--labels-dir", str(d),
                    "--out-json", str(out_j), "--out-md", str(out_m)]) == 0
    j = json.loads(out_j.read_text())
    assert j["n"] == 24 and "disagreements" in j and "by_source" in j
    md = out_m.read_text()
    assert "kappa" in md and "| injected |" in md and "not for tuning" in md


def test_analysis_never_needs_images_or_the_prompt(tmp_path):
    d, _, _ = make(tmp_path)
    assert not (d / "sheets").exists()
    run(d)                                                           # works with no sheets folder


# ---- the committed test-split result is pinned (frozen run, 2026-12-02) -------------------------
TEST_CSV = LAB / "vlm_claude-sonnet-5-5_2026-12-02_test_v2.csv"


@pytest.mark.skipif(not TEST_CSV.exists(), reason="test-split judge CSV not committed here")
def test_committed_test_result_is_pinned():
    human = {r["window_id"]: r["label"] for r in aj._rows(LAB / "human_v1.csv")}
    windows = {r["window_id"]: r for r in aj._rows(LAB / "windows.csv")}
    ids = {r["window_id"] for r in aj._rows(LAB / "split.csv") if r["split"] == "test"}
    res = aj.analyse(aj.load_judge(TEST_CSV, "test"), human, windows, ids)
    assert res["n"] == 128 and res["n_sequences"] == 11 and res["windows_not_unanimous"] == 8
    assert res["raw_agreement"] == pytest.approx(60 / 128)
    assert res["kappa"] == pytest.approx(0.281, abs=0.001)
    lo, hi = res["kappa_ci95_by_sequence"]
    assert lo == pytest.approx(0.153, abs=0.01) and hi == pytest.approx(0.408, abs=0.01)
    assert res["by_source"]["injected"]["kappa"] == pytest.approx(0.618, abs=0.001)
    assert res["by_source"]["natural"]["kappa"] == pytest.approx(0.033, abs=0.001)
