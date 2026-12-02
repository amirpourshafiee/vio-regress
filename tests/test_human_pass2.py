"""The committed pass-2 file is a valid second look at 40 windows of pass 1, and its
self-agreement is pinned (it is the ceiling any judge is compared with)."""
import csv
from pathlib import Path

import pytest

from vioreg.kappa import kappa

LAB = Path(__file__).resolve().parents[1] / "labels"
CODES = {"motion_blur", "low_texture", "illumination", "handling_event", "no_visual_cause", "unclear"}


def rows(name):
    return list(csv.DictReader(open(LAB / name)))


def test_pass2_is_40_distinct_windows_from_the_set_with_valid_codes():
    p2 = rows("human_v1_pass2.csv")
    ids = {r["window_id"] for r in rows("windows_ui.csv")}
    assert len(p2) == 40 and len({r["window_id"] for r in p2}) == 40
    assert {r["window_id"] for r in p2} <= ids
    assert {r["label"] for r in p2} <= CODES


def test_pass2_self_agreement_is_pinned():
    p1 = {r["window_id"]: r["label"] for r in rows("human_v1.csv")}
    p2 = rows("human_v1_pass2.csv")
    a, b = [p1[r["window_id"]] for r in p2], [r["label"] for r in p2]
    assert sum(x == y for x, y in zip(a, b)) == 33
    assert kappa(a, b, sorted(CODES)) == pytest.approx(0.747, abs=0.001)
