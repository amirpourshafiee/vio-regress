"""S11: agreement of the VLM judge with the human labels, from committed CSVs only.

    python -m vioreg.analyze_judge --judge labels/vlm_<...>_test_v2.csv --split test \
        --out-json docs/judge/judge_test_v2.json --out-md docs/judge/judge_test_v2.md

Reads: the judge CSV (one row per window and repeat), labels/human_v1.csv, labels/split.csv and
labels/windows.csv (for sequence and source; only THIS analysis may open windows.csv, the judge
runner never does). Read-only error analysis: it changes no label and no prompt.

Rules fixed here, so the numbers are reproducible:
  * the judge label of a window is the majority of its repeats; a 3-way tie takes the label of
    the lowest run number;
  * every window of the requested split must be judged, with the same number of repeats, all ok;
  * the confidence interval resamples whole sequences (windows of one sequence are correlated);
  * the human ceiling is NOT computed here: it is pass-2 self-agreement (labels/human_v1_pass2.csv).
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from .kappa import agreement_report, kappa

LABELS = ["motion_blur", "low_texture", "illumination", "handling_event", "no_visual_cause",
          "unclear"]
SOURCES = ("injected", "control", "natural")


def _rows(path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def majority(labels_by_run: list[tuple[int, str]]) -> tuple[str, int]:
    """(label, number of repeats that chose it). Tie: the label of the lowest run number."""
    ordered = [lab for _, lab in sorted(labels_by_run)]
    counts = Counter(ordered)
    top = max(counts.values())
    for lab in ordered:                      # first in run order among the tied leaders
        if counts[lab] == top:
            return lab, top
    raise ValueError("no labels")


def load_judge(path, split: str) -> dict[str, dict]:
    """{window_id: {label, votes, repeats, confidence (mean), evidence (of the first run)}}."""
    rows = _rows(path)
    if not rows:
        raise ValueError(f"{path}: empty")
    bad = [r for r in rows if r["ok"] != "True"]
    if bad:
        raise ValueError(f"{path}: {len(bad)} rows are not ok (parse failures); not analysed")
    wrong = {r["split"] for r in rows} - {split}
    if wrong:
        raise ValueError(f"{path}: rows from split(s) {sorted(wrong)}, expected only {split}")
    by = defaultdict(list)
    for r in rows:
        by[r["window_id"]].append(r)
    reps = {len(v) for v in by.values()}
    if len(reps) != 1:
        raise ValueError(f"{path}: windows have different numbers of repeats {sorted(reps)}")
    out = {}
    for wid, rs in by.items():
        label, votes = majority([(int(r["run"]), r["label"]) for r in rs])
        first = min(rs, key=lambda r: int(r["run"]))
        out[wid] = {"label": label, "votes": votes, "repeats": len(rs),
                    "confidence": sum(float(r["confidence"]) for r in rs) / len(rs),
                    "evidence": first["evidence"]}
    return out


def analyse(judge: dict[str, dict], human: dict[str, str], windows: dict[str, dict],
            split_ids: set[str], n_boot: int = 2000) -> dict:
    missing = sorted(split_ids - set(judge))
    extra = sorted(set(judge) - split_ids)
    if missing or extra:
        raise ValueError(f"judge covers the split wrongly: {len(missing)} missing, "
                         f"{len(extra)} outside the split")
    ids = sorted(split_ids)
    a = [human[w] for w in ids]
    b = [judge[w]["label"] for w in ids]
    seq = [windows[w]["sequence"] for w in ids]
    src = [windows[w]["source"] for w in ids]
    rep = agreement_report(a, b, LABELS, groups=seq)
    out = {"n": len(ids), "n_sequences": len(set(seq)), "kappa": rep["kappa"],
           "kappa_ci95_by_sequence": rep["kappa_ci95"], "raw_agreement": rep["accuracy"],
           "majority_baseline_accuracy": rep["majority_baseline_accuracy"],
           "macro_f1": rep["macro_f1"], "labels": LABELS, "confusion_human_rows_judge_cols":
           rep["confusion"], "per_class": rep["per_class"],
           "judge_label_counts": dict(Counter(b)), "human_label_counts": dict(Counter(a)),
           "windows_not_unanimous": sum(judge[w]["votes"] < judge[w]["repeats"] for w in ids),
           "repeats": next(iter(judge.values()))["repeats"]}
    by_src = {}
    for s in SOURCES:
        idx = [i for i, x in enumerate(src) if x == s]
        if not idx:
            continue
        aa, bb = [a[i] for i in idx], [b[i] for i in idx]
        by_src[s] = {"n": len(idx), "kappa": kappa(aa, bb, LABELS),
                     "raw_agreement": sum(x == y for x, y in zip(aa, bb)) / len(idx)}
    out["by_source"] = by_src
    per_seq = {}
    for s in sorted(set(seq)):
        idx = [i for i, x in enumerate(seq) if x == s]
        per_seq[s] = {"n": len(idx), "agree": sum(a[i] == b[i] for i in idx)}
    out["per_sequence"] = per_seq
    return out


def informative_disagreements(judge: dict[str, dict], human: dict[str, str], k: int = 8) -> list[dict]:
    """Read-only error analysis: disagreements where the judge was unanimous (so it is not
    sampling noise), most confident first, at most 3 per (human label, judge label) pair so the
    list shows different kinds of error. Selection uses no image and no prompt."""
    cand = [(w, j) for w, j in judge.items() if j["label"] != human[w] and j["votes"] == j["repeats"]]
    cand.sort(key=lambda t: (-t[1]["confidence"], t[0]))
    seen, out = Counter(), []
    for w, j in cand:
        pair = (human[w], j["label"])
        if seen[pair] >= 3:
            continue
        seen[pair] += 1
        out.append({"window_id": w, "human": human[w], "judge": j["label"],
                    "confidence": round(j["confidence"], 3), "evidence": j["evidence"]})
        if len(out) == k:
            break
    return out


def to_markdown(res: dict, dis: list[dict], title: str) -> str:
    L = [f"# {title}", "",
         f"n = {res['n']} windows from {res['n_sequences']} sequences, {res['repeats']} repeats, "
         f"judge label = majority of repeats ({res['windows_not_unanimous']} windows not unanimous).",
         "", f"- kappa {res['kappa']:.3f} (95 % CI resampling sequences "
         f"{res['kappa_ci95_by_sequence'][0]:.3f} to {res['kappa_ci95_by_sequence'][1]:.3f})",
         f"- raw agreement {res['raw_agreement']:.3f}; always-the-most-common-human-label baseline "
         f"{res['majority_baseline_accuracy']:.3f}", "", "| source | n | kappa | raw |", "|---|---|---|---|"]
    for s, v in res["by_source"].items():
        L.append(f"| {s} | {v['n']} | {v['kappa']:.3f} | {v['raw_agreement']:.3f} |")
    L += ["", "| label | human n | judge n | precision | recall |", "|---|---|---|---|---|"]
    for lab in res["labels"]:
        pc = res["per_class"][lab]
        L.append(f"| {lab} | {res['human_label_counts'].get(lab, 0)} | "
                 f"{res['judge_label_counts'].get(lab, 0)} | {pc['precision']:.2f} | {pc['recall']:.2f} |")
    L += ["", "Confusion (rows human, columns judge): " + ", ".join(res["labels"]), ""]
    L += ["    " + " ".join(f"{v:3d}" for v in row) for row in res["confusion_human_rows_judge_cols"]]
    L += ["", "| sequence | n | agree |", "|---|---|---|"]
    L += [f"| {s} | {v['n']} | {v['agree']} |" for s, v in res["per_sequence"].items()]
    L += ["", "## Unanimous disagreements for reading (not for tuning)", ""]
    L += [f"- `{d['window_id']}` human {d['human']}, judge {d['judge']} (conf {d['confidence']}): "
          f"{d['evidence']}" for d in dis]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--judge", required=True)
    ap.add_argument("--split", required=True, choices=["dev", "test"])
    ap.add_argument("--labels-dir", default="labels")
    ap.add_argument("--out-json")
    ap.add_argument("--out-md")
    ap.add_argument("--title", default=None)
    a = ap.parse_args(argv)
    d = Path(a.labels_dir)
    human = {r["window_id"]: r["label"] for r in _rows(d / "human_v1.csv")}
    windows = {r["window_id"]: r for r in _rows(d / "windows.csv")}
    ids = {r["window_id"] for r in _rows(d / "split.csv") if r["split"] == a.split}
    judge = load_judge(a.judge, a.split)
    res = analyse(judge, human, windows, ids)
    dis = informative_disagreements(judge, human)
    title = a.title or f"Judge vs human_v1, {a.split} split ({Path(a.judge).name})"
    md = to_markdown(res, dis, title)
    if a.out_json:
        Path(a.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_json).write_text(json.dumps({**res, "disagreements": dis}, indent=1) + "\n")
    if a.out_md:
        Path(a.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out_md).write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
