# vioreg: a regression harness for visual-inertial odometry, with a vision-language-model judge

## What it is

vioreg is an open-source regression harness for visual-inertial odometry (VIO, estimating motion from camera and inertial data), run on the EuRoC dataset (11 sequences). It does two jobs:

1. **A deterministic gate** that decides whether a new VIO build is a regression, in a nightly continuous integration (CI) job.
2. **A measured judge** that looks at camera frames from a failing window and proposes a cause, evaluated against human labels with Cohen's kappa.

## Part 1: the gate

Baselines are keyed by (sequence, VIO commit, image digest, config hash). A run gets one of: PASS, QUALITY FAIL, NEEDS-REBASELINE, DATA FETCH FAILED, NONDETERMINISTIC. Quality is judged by relative pose error (RPE) ratio (margin 1.28) and pose count (margin 4).

A real finding from the nightly: on one machine type (Xeon 6975P-C) the recorder sometimes started 5 to 14 poses late, never on the baseline machine type (EPYC 7763). That tripped the pose-count check although every pose recorded was bit-identical to the baseline. The fix is a narrow waiver: a pose-count-only failure passes with a warning when every run equals the baseline trajectory minus at most 40 leading poses (2 s), the end is unchanged and the baseline file exists. Anything else still fails. The cause (recorder subscribes late) is a hypothesis, not confirmed. After the fix, nightlies #9 to #20 passed. 15 tests cover the waiver and its edges.

## Part 2: the judge, and how it was measured

**Data.** 213 windows: 88 natural failures, 70 injected faults, 55 controls. Labels use six codes: motion_blur, low_texture, illumination, handling_event, no_visual_cause, unclear. The fault type of injected windows is hidden from the judge and from the labeler by salted ids.

**Split.** 40% dev (85 windows), 60% test (128), stratified by (label, source), fixed seed, frozen before any judge run.

**Judge.** claude-sonnet-5-5, frames only (no metadata), 3 repeats, majority vote, cached, hard call cap. The test split can only run with an explicit flag and refuses to overwrite.

**Protocol.** Human labels were frozen and never edited. The judge prompt (V1) was run on dev. A second prompt (V2, one line narrowed) was written with an accept rule fixed before its dev run: keep V2 only if dev kappa rises by at least 0.05 and no label loses more than 2 agreeing windows. V2 passed. The prompt and model were then frozen in git and the test split was run exactly once.

**Results (agreement with the human labels, Cohen's kappa).**

![Judge kappa vs human labels](judge/judge_kappa.png)

| Run | kappa | raw agreement |
|---|---|---|
| V1, dev (n=85) | 0.284 | 0.459 |
| V2, dev (n=85) | 0.376 | 0.541 |
| V2, test (n=128), run once | 0.281 | 0.469 (60/128) |

Test 95% interval, resampling the 11 sequences: 0.15 to 0.41.

By source on test: injected (n=43) kappa 0.618; control (n=32) 0.125; natural (n=53) 0.033, with a sequence-bootstrap interval of -0.13 to 0.21 (permutation p = 0.39), so it cannot be told apart from chance. The judge is useful on injected faults such as blur and gamma, and weak to none on natural windows. Its main error is calling human "illumination" windows "no_visual_cause" (17 of 42), and it over-calls low_texture (17 versus 7 human) and handling_event (11 versus 3).

**Human ceiling.** The labeler relabeled 40 random windows 14 days later: raw agreement 33/40, kappa 0.747 (95% interval 0.57 to 0.89). On those same 40 windows the judge scores 0.45. The comparison is indicative only, because the 40 windows are 45% injected versus 33% overall.

**What the V2 result does and does not show.** V2 was designed after reading dev windows, so its dev gain was in-sample. Test kappa (0.281) is lower than dev (0.376), but the difference is not statistically separable (intervals overlap heavily). V1 never ran on test, and V1's dev score (0.284) is about equal to V2's test score, so whether V2 beats V1 out of sample is unknown.

## Independent review

A separate reviewer with no access to my conclusions recomputed every number with plain scikit-learn and numpy: all matched. It confirmed the commit order (accept rule before the V2 dev run, freeze before the test run), that the judge code never reads human labels, and that prompts and images carry no metadata. It also found wording errors in my notes, which I corrected (for example the gap between labeling passes is 14 days, not 6; and my first comparison of the judge to the human ceiling mixed different window subsets).

## Limitations

- The judge model (Claude) is the same model family that wrote the V2 prompt, so the V2 tuning could share blind spots with the judge.
- Labels come from a single human rater who worked fast (median 2 s per window). Self-agreement of 0.747 measures that rater's quick-label habit, and only 4 of 6 codes appear in the 40-window retest.
- The split is by window, not by sequence: all 11 sequences appear in both dev and test, so test is not scene-held-out.
- "Run once" is enforced by refusing to overwrite the output file; the cache is not committed, so a deliberate re-run could not be detected from the repository alone. The git history and timestamps are the evidence.
- Confidence intervals resample only 11 sequences and are likely too narrow. Per-source kappas have small n.
- Six pass-1 labels looked doubtful on a second look and were left unchanged by design.

## Next steps

Score injected windows against their true fault type (an objective label independent of the human rater); add per-source intervals; run V1 on a fresh split to answer whether V2 helps; label with a second rater.
