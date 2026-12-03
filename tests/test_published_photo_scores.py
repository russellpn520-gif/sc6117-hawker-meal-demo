"""Frozen photo metrics must preserve denominators for complete, partial and withheld meals."""
from evaluation.paired_score import published_metrics


def test_public_scores_keep_subtotals_separate_from_complete_predictions():
    release = published_metrics("release")
    assert release["hawker"]["direct_all"]["n"] == 15
    paired = release["hawker"]["paired_including_subtotals"]
    assert paired["n"] == 2 and paired["pipeline_mae"]["kcal"] == 205.055
    assert release["hawker"]["paired_complete"]["n"] == 1
    assert release["packaged"]["paired_complete"]["n"] == 15
    assert published_metrics("paired")["hawker"]["paired_complete"] == {
        "n": 0, "direct_mae": {}, "pipeline_mae": {}}
