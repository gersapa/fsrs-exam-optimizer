"""Configuration parity: mapping, hashes, invariants, and bounds."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fsrs_core.domain.config import SchedulerConfig
from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS
from fsrs_core.kernel.errors import FsrsCoreError

from fsrs_exam_optimizer import CardState, PresetConfig, no_extra_reviews, optimize_schedule
from fsrs_exam_optimizer.contracts import InvalidMemorySnapshot
from tests.parity.engine_support import ENGINE, make_model, neutral_card, scheduler_config
from tests.support import PRESET_ID, make_preset, make_scenario, make_snapshot

TIE_PARAMETERS = (
    DEFAULT_FSRS6_PARAMETERS[0],
    DEFAULT_FSRS6_PARAMETERS[1],
    DEFAULT_FSRS6_PARAMETERS[2],
    2.5,
) + DEFAULT_FSRS6_PARAMETERS[4:]


@pytest.mark.parametrize("parameters", [DEFAULT_FSRS6_PARAMETERS, TIE_PARAMETERS])
def test_parameter_hash_matches_the_engine(parameters: tuple[float, ...]) -> None:
    preset = make_preset(parameters=parameters)
    assert preset.parameter_hash == scheduler_config(preset).parameters_hash


def test_hash_covers_weights_only() -> None:
    first = make_preset(desired_retention=0.8)
    second = make_preset(
        desired_retention=0.95,
        learning_steps_seconds=(30,),
        maximum_interval_days=100,
    )
    assert first.parameter_hash == second.parameter_hash
    assert make_preset(parameters=TIE_PARAMETERS).parameter_hash != first.parameter_hash


def test_preset_maps_to_the_engine_config_field_by_field() -> None:
    preset = make_preset(
        desired_retention=0.8,
        learning_steps_seconds=(30, 120),
        relearning_steps_seconds=(300, 900),
        maximum_interval_days=42,
        enable_fuzzing=False,
    )
    config = scheduler_config(preset)
    assert config.parameters == preset.parameters
    assert config.desired_retention == preset.desired_retention
    assert config.learning_steps == (timedelta(seconds=30), timedelta(seconds=120))
    assert config.relearning_steps == (timedelta(seconds=300), timedelta(seconds=900))
    assert config.maximum_interval == 42
    assert config.enable_fuzzing is False


def test_empty_step_lists_map_to_empty_tuples() -> None:
    preset = make_preset(learning_steps_seconds=(), relearning_steps_seconds=())
    config = scheduler_config(preset)
    assert config.learning_steps == ()
    assert config.relearning_steps == ()
    ENGINE.validate_config(config)


@pytest.mark.parametrize("maximum", [1, 36500])
def test_interval_bounds_are_accepted_by_both(maximum: int) -> None:
    preset = make_preset(maximum_interval_days=maximum)
    config = scheduler_config(preset)
    assert config.maximum_interval == maximum
    ENGINE.validate_config(config)


@pytest.mark.parametrize("retention", [0.01, 0.99])
def test_retention_bounds_are_accepted_by_both(retention: float) -> None:
    preset = make_preset(desired_retention=retention)
    assert scheduler_config(preset).desired_retention == retention


@pytest.mark.parametrize(
    ("preset_kwargs", "config_kwargs"),
    [
        ({"parameters": DEFAULT_FSRS6_PARAMETERS[:20]}, {"parameters": DEFAULT_FSRS6_PARAMETERS[:20]}),
        ({"desired_retention": 0.0}, {"desired_retention": 0.0}),
        ({"desired_retention": 1.0}, {"desired_retention": 1.0}),
        ({"maximum_interval_days": 0}, {"maximum_interval": 0}),
        ({"learning_steps_seconds": (0,)}, {"learning_steps": (timedelta(0),)}),
        ({"relearning_steps_seconds": (-1,)}, {"relearning_steps": (timedelta(seconds=-1),)}),
    ],
)
def test_invalid_configs_are_rejected_by_both(
    preset_kwargs: dict[str, object], config_kwargs: dict[str, object]
) -> None:
    with pytest.raises(InvalidMemorySnapshot):
        make_preset(**preset_kwargs)
    with pytest.raises(FsrsCoreError):
        SchedulerConfig(**config_kwargs)  # type: ignore[arg-type]


def test_out_of_bounds_weights_pass_construction_but_fail_validation() -> None:
    parameters = (0.0,) + DEFAULT_FSRS6_PARAMETERS[1:]  # w[0] must be >= 0.001
    preset = PresetConfig(preset_id=PRESET_ID, desired_retention=0.9, parameters=parameters)
    config = scheduler_config(preset)
    assert config.parameters == parameters
    with pytest.raises(FsrsCoreError):
        ENGINE.validate_config(config)


def test_non_finite_weights_are_rejected_by_the_neutral_dto() -> None:
    parameters = (float("nan"),) + DEFAULT_FSRS6_PARAMETERS[1:]
    with pytest.raises(InvalidMemorySnapshot):
        make_preset(parameters=parameters)


def test_preflight_validation_rejects_out_of_bounds_weights() -> None:
    parameters = (0.0,) + DEFAULT_FSRS6_PARAMETERS[1:]
    preset = make_preset(parameters=parameters)
    with pytest.raises(InvalidMemorySnapshot):
        make_model().validate_preset(preset)


def test_facade_rejects_an_invalid_preset_before_any_planning() -> None:
    bad_preset = make_preset(parameters=(0.0,) + DEFAULT_FSRS6_PARAMETERS[1:])
    snapshot = make_snapshot((neutral_card(CardState.NEW),), preset=bad_preset)
    with pytest.raises(InvalidMemorySnapshot):
        no_extra_reviews(snapshot, make_scenario())
    with pytest.raises(InvalidMemorySnapshot):
        optimize_schedule(snapshot, make_scenario())
