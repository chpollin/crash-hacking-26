"""The runner's stage argument accepts the run order of knowledge/pipeline.md, Running."""

import argparse

import pytest

from pipeline.run import STAGES, _stages


def test_stage_lists_of_the_run_order() -> None:
    assert _stages("normalise,places,time,reconcile,extract") == (
        "normalise",
        "places",
        "time",
        "reconcile",
        "extract",
    )
    assert _stages("normalise,places,time,reconcile,extract,build")[-1] == "build"
    assert _stages("build,report") == ("build", "report")
    assert _stages("all") == STAGES and "fixture" not in STAGES
    assert _stages("fixture") == ("fixture",)


def test_unknown_stage_is_refused() -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="network"):
        _stages("build,network")
