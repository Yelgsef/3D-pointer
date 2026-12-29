import math
import pytest

from human_perception.goal_bridge_logic import (
    PointingGoalSelector,
    compute_standoff_goal,
    yaw_to_quaternion,
)


def test_standoff_goal_stops_before_target_along_approach_line():
    # Robot at (-9, 0), TargetObjectA at (-6, -1.3, 0.28), standoff = 1.0 m
    gx, gy, yaw = compute_standoff_goal((-9.0, 0.0), (-6.0, -1.3, 0.28), standoff_distance=1.0)
    dist_to_target = math.hypot(gx - (-6.0), gy - (-1.3))
    assert math.isclose(dist_to_target, 1.0, abs_tol=1e-6)
    # Goal must lie between robot and target
    assert -9.0 < gx < -6.0
    assert -1.3 < gy < 0.0
    # Facing yaw points from robot/goal toward target (+X, -Y quadrant)
    expected_yaw = math.atan2(-1.3 - 0.0, -6.0 - (-9.0))
    assert math.isclose(yaw, expected_yaw, abs_tol=1e-6)


def test_standoff_goal_holds_position_when_already_within_standoff():
    gx, gy, yaw = compute_standoff_goal((-6.5, -1.3), (-6.0, -1.3, 0.28), standoff_distance=1.0)
    assert math.isclose(gx, -6.5, abs_tol=1e-6)
    assert math.isclose(gy, -1.3, abs_tol=1e-6)
    assert math.isclose(yaw, 0.0, abs_tol=1e-6)


def test_standoff_goal_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        compute_standoff_goal((float("nan"), 0.0), (-6.0, 0.0, 0.0), 1.0)
    with pytest.raises(ValueError):
        compute_standoff_goal((-9.0, 0.0), (-6.0, 0.0, 0.0), -0.5)


def test_yaw_to_quaternion_unit_length():
    qx, qy, qz, qw = yaw_to_quaternion(math.pi / 2.0)
    assert math.isclose(qx, 0.0)
    assert math.isclose(qy, 0.0)
    assert math.isclose(qz, math.sqrt(0.5), abs_tol=1e-6)
    assert math.isclose(qw, math.sqrt(0.5), abs_tol=1e-6)


def test_selector_requires_consecutive_frames_and_deduplicates():
    selector = PointingGoalSelector(
        required_consecutive_frames=3,
        reset_after_abstain_frames=2,
        cooldown_seconds=1.0,
        min_score=0.75,
    )
    assert selector.update("TargetObjectA", False, 0.95, 10.0) is None
    assert selector.update("TargetObjectA", False, 0.95, 10.2) is None
    # 3rd consecutive frame dispatches
    assert selector.update("TargetObjectA", False, 0.95, 10.4) == "TargetObjectA"
    # Holding the same gesture does not spam /goal_pose
    assert selector.update("TargetObjectA", False, 0.95, 12.0) is None
    assert selector.update("TargetObjectA", False, 0.95, 13.0) is None


def test_selector_resets_count_on_flicker_or_low_score():
    selector = PointingGoalSelector(required_consecutive_frames=3, min_score=0.80)
    assert selector.update("TargetObjectA", False, 0.90, 1.0) is None
    assert selector.update("TargetObjectA", False, 0.90, 1.2) is None
    # Low score breaks the streak
    assert selector.update("TargetObjectA", False, 0.60, 1.4) is None
    assert selector.update("TargetObjectA", False, 0.90, 1.6) is None
    assert selector.update("TargetObjectA", False, 0.90, 1.8) is None
    assert selector.update("TargetObjectA", False, 0.90, 2.0) == "TargetObjectA"


def test_selector_switches_target_and_respects_cooldown():
    selector = PointingGoalSelector(
        required_consecutive_frames=2,
        reset_after_abstain_frames=2,
        cooldown_seconds=2.0,
    )
    assert selector.update("TargetObjectA", False, 0.95, 10.0) is None
    assert selector.update("TargetObjectA", False, 0.95, 10.2) == "TargetObjectA"

    # Switch to B during cooldown -> blocked until cooldown elapses
    assert selector.update("TargetObjectB", False, 0.95, 10.4) is None
    assert selector.update("TargetObjectB", False, 0.95, 10.6) is None
    # Once cooldown (>= 12.2s) has passed, B dispatches
    assert selector.update("TargetObjectB", False, 0.95, 12.3) == "TargetObjectB"


def test_selector_retriggers_same_target_after_idle_abstain():
    selector = PointingGoalSelector(
        required_consecutive_frames=2,
        reset_after_abstain_frames=2,
        cooldown_seconds=1.0,
    )
    assert selector.update("TargetObjectA", False, 0.95, 1.0) is None
    assert selector.update("TargetObjectA", False, 0.95, 1.2) == "TargetObjectA"

    # Single abstain frame is not enough to reset active target
    assert selector.update("", True, 0.0, 2.5) is None
    assert selector.update("TargetObjectA", False, 0.95, 2.7) is None
    assert selector.update("TargetObjectA", False, 0.95, 2.9) is None

    # Two consecutive abstain frames clear active target -> pointing at A again re-triggers
    assert selector.update("", True, 0.0, 3.1) is None
    assert selector.update("", True, 0.0, 3.3) is None
    assert selector.update("TargetObjectA", False, 0.95, 3.5) is None
    assert selector.update("TargetObjectA", False, 0.95, 3.7) == "TargetObjectA"
