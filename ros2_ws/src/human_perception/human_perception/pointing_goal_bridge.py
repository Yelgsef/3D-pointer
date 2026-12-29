#!/usr/bin/env python3
"""Bridge stable 3D pointing estimates into safe /goal_pose commands."""

import json
import math
import time

import rclpy
from geometry_msgs.msg import Pose, PoseStamped
from human_perception_msgs.msg import PointingEstimate
from rcl_interfaces.msg import SetParametersResult
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from human_perception.goal_bridge_logic import (
    PointingGoalSelector,
    compute_standoff_goal,
    yaw_to_quaternion,
)
from human_perception.pointing_geometry import DEFAULT_CANDIDATES, parse_candidates


class PointingGoalBridge(Node):
    def __init__(self):
        super().__init__("pointing_goal_bridge")
        self.declare_parameter("estimate_topic", "/human_perception/pointing_estimate")
        self.declare_parameter("pose_topic", "/robot/pose")
        self.declare_parameter("goal_topic", "/goal_pose")
        self.declare_parameter("map_frame", "map")
        self.declare_parameter(
            "candidate_map_json",
            json.dumps(DEFAULT_CANDIDATES, separators=(",", ":")),
        )
        self.declare_parameter("standoff_distance_m", 1.0)
        self.declare_parameter("required_consecutive_frames", 5)
        self.declare_parameter("reset_after_abstain_frames", 3)
        self.declare_parameter("cooldown_seconds", 2.0)
        self.declare_parameter("min_score", 0.75)
        self.declare_parameter("pose_timeout_seconds", 1.0)

        self.map_frame = str(self.get_parameter("map_frame").value)
        self.candidates = parse_candidates(self.get_parameter("candidate_map_json").value)
        self.standoff_distance = float(self.get_parameter("standoff_distance_m").value)
        self.pose_timeout = float(self.get_parameter("pose_timeout_seconds").value)

        self.selector = PointingGoalSelector(
            required_consecutive_frames=int(
                self.get_parameter("required_consecutive_frames").value
            ),
            reset_after_abstain_frames=int(
                self.get_parameter("reset_after_abstain_frames").value
            ),
            cooldown_seconds=float(self.get_parameter("cooldown_seconds").value),
            min_score=float(self.get_parameter("min_score").value),
        )

        self.robot_xy = None
        self.pose_received_at = None

        self.goal_pub = self.create_publisher(
            PoseStamped, self.get_parameter("goal_topic").value, 10
        )
        self.create_subscription(
            Pose, self.get_parameter("pose_topic").value, self.on_pose, 10
        )
        self.create_subscription(
            PointingEstimate,
            self.get_parameter("estimate_topic").value,
            self.on_estimate,
            10,
        )
        self.add_on_set_parameters_callback(self.on_parameters)
        self.get_logger().info(
            f"Bridging {self.get_parameter('estimate_topic').value} -> "
            f"{self.get_parameter('goal_topic').value} "
            f"(standoff={self.standoff_distance:.2f} m, "
            f"frames={self.selector.required_consecutive_frames})"
        )

    def on_parameters(self, parameters):
        for parameter in parameters:
            if parameter.name == "candidate_map_json":
                try:
                    self.candidates = parse_candidates(parameter.value)
                except (TypeError, ValueError, json.JSONDecodeError) as error:
                    return SetParametersResult(successful=False, reason=str(error))
            elif parameter.name == "standoff_distance_m":
                value = float(parameter.value)
                if not math.isfinite(value) or value < 0.0:
                    return SetParametersResult(
                        successful=False, reason="standoff_distance_m must be finite and >= 0"
                    )
                self.standoff_distance = value
        return SetParametersResult(successful=True)

    def on_pose(self, message):
        x, y = message.position.x, message.position.y
        if not math.isfinite(x) or not math.isfinite(y):
            return
        self.robot_xy = (float(x), float(y))
        self.pose_received_at = time.monotonic()

    def on_estimate(self, estimate):
        now = time.monotonic()
        if (
            self.robot_xy is None
            or self.pose_received_at is None
            or (now - self.pose_received_at) > self.pose_timeout
        ):
            return

        score = float(estimate.scores[0]) if estimate.scores else 0.0
        target_id = self.selector.update(
            selected_target_id=estimate.selected_target_id,
            abstained=bool(estimate.abstained),
            score=score,
            now_sec=now,
        )
        if target_id is None:
            return

        if target_id not in self.candidates:
            self.get_logger().warning(
                f"Selected target '{target_id}' is not in candidate_map_json; ignoring."
            )
            return

        goal_x, goal_y, yaw = compute_standoff_goal(
            self.robot_xy, self.candidates[target_id], self.standoff_distance
        )
        qx, qy, qz, qw = yaw_to_quaternion(yaw)

        goal = PoseStamped()
        goal.header.stamp = estimate.header.stamp
        goal.header.frame_id = self.map_frame
        goal.pose.position.x = goal_x
        goal.pose.position.y = goal_y
        goal.pose.position.z = 0.0
        goal.pose.orientation.x = qx
        goal.pose.orientation.y = qy
        goal.pose.orientation.z = qz
        goal.pose.orientation.w = qw

        self.goal_pub.publish(goal)
        self.get_logger().info(
            f"Dispatched goal for {target_id} at map ({goal_x:.2f}, {goal_y:.2f}) "
            f"(standoff {self.standoff_distance:.2f} m, score {score:.2f})."
        )


def main(args=None):
    rclpy.init(args=args)
    node = PointingGoalBridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
