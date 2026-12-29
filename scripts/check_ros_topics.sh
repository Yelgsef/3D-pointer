#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_ros_env.sh"
source_ros_env false

ros2 topic list -t

TOPICS=(
    /cmd_vel
    /robot/pose
    /tf
    /tf_static
    /camera/image_raw
    /camera/depth/image_raw
    /camera/camera_info
    /human_perception/pose
    /human_perception/pose_3d
    /human_perception/pointing_estimate
)

available="$(ros2 topic list)"
for topic in "${TOPICS[@]}"; do
    if grep -Fxq "$topic" <<<"$available"; then
        echo
        ros2 topic info "$topic"
    else
        echo "Topic $topic is not currently registered." >&2
    fi
done
