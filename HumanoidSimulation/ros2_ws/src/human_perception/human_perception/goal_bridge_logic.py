"""Pure geometry and temporal stability logic for pointing-to-navigation goals."""

import math
from typing import Optional, Tuple


def compute_standoff_goal(
    robot_xy: Tuple[float, float],
    target_xyz: Tuple[float, float, float],
    standoff_distance: float = 1.0,
) -> Tuple[float, float, float]:
    """Return (goal_x, goal_y, facing_yaw) stopped standoff_distance before target.

    If the robot is already within standoff_distance of the target, keep the
    robot at its current XY position while still returning the yaw facing the
    target so it does not back away or collide with the object.
    """
    rx, ry = float(robot_xy[0]), float(robot_xy[1])
    tx, ty = float(target_xyz[0]), float(target_xyz[1])
    standoff = float(standoff_distance)

    if not all(math.isfinite(v) for v in (rx, ry, tx, ty, standoff)):
        raise ValueError("Robot pose, target position, and standoff must be finite")
    if standoff < 0.0:
        raise ValueError("Standoff distance must be non-negative")

    dx = rx - tx
    dy = ry - ty
    distance = math.hypot(dx, dy)
    if distance < 1e-6:
        return rx, ry, 0.0

    facing_yaw = math.atan2(ty - ry, tx - rx)
    if distance <= standoff:
        return rx, ry, facing_yaw

    scale = standoff / distance
    goal_x = tx + dx * scale
    goal_y = ty + dy * scale
    return goal_x, goal_y, facing_yaw


def yaw_to_quaternion(yaw: float) -> Tuple[float, float, float, float]:
    """Convert a planar Z-axis yaw (radians) to an (x, y, z, w) quaternion."""
    half = 0.5 * float(yaw)
    return (0.0, 0.0, math.sin(half), math.cos(half))


class PointingGoalSelector:
    """Debounces per-frame pointing estimates into stable navigation triggers.

    A target is dispatched only after it appears consecutively for
    `required_consecutive_frames` valid frames. Once dispatched, the same
    target will not re-trigger until either a different target stabilizes or
    the human abstains (e.g. returns to Idle) for `reset_after_abstain_frames`.
    """

    def __init__(
        self,
        required_consecutive_frames: int = 5,
        reset_after_abstain_frames: int = 3,
        cooldown_seconds: float = 2.0,
        min_score: float = 0.75,
    ):
        if required_consecutive_frames < 1:
            raise ValueError("required_consecutive_frames must be >= 1")
        if reset_after_abstain_frames < 1:
            raise ValueError("reset_after_abstain_frames must be >= 1")
        if cooldown_seconds < 0.0:
            raise ValueError("cooldown_seconds must be >= 0.0")

        self.required_consecutive_frames = int(required_consecutive_frames)
        self.reset_after_abstain_frames = int(reset_after_abstain_frames)
        self.cooldown_seconds = float(cooldown_seconds)
        self.min_score = float(min_score)

        self.pending_target: Optional[str] = None
        self.consecutive_count: int = 0
        self.abstain_count: int = 0
        self.active_dispatched_target: Optional[str] = None
        self.last_dispatch_time: Optional[float] = None

    def update(
        self,
        selected_target_id: str,
        abstained: bool,
        score: float,
        now_sec: float,
    ) -> Optional[str]:
        """Process one pointing estimate frame; return target ID to dispatch or None."""
        is_valid = (
            not abstained
            and bool(selected_target_id)
            and math.isfinite(score)
            and score >= self.min_score
        )

        if not is_valid:
            self.pending_target = None
            self.consecutive_count = 0
            self.abstain_count += 1
            if self.abstain_count >= self.reset_after_abstain_frames:
                self.active_dispatched_target = None
            return None

        self.abstain_count = 0
        if selected_target_id == self.pending_target:
            self.consecutive_count += 1
        else:
            self.pending_target = selected_target_id
            self.consecutive_count = 1

        if self.consecutive_count < self.required_consecutive_frames:
            return None

        if selected_target_id == self.active_dispatched_target:
            return None

        if (
            self.last_dispatch_time is not None
            and (now_sec - self.last_dispatch_time) < self.cooldown_seconds
        ):
            return None

        self.active_dispatched_target = selected_target_id
        self.last_dispatch_time = float(now_sec)
        return selected_target_id
