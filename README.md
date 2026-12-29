# 3Dpointer — Unity + ROS 2 RGB-D Human Pointing Estimation

A Unity 6 + ROS 2 Jazzy simulation and perception pipeline where a mobile robot observer (`RobotObserver`) captures synchronized metric RGB-D images of a rigged human (`HumanTarget`), reconstructs 3D human keypoints in ROS `map` coordinates, and estimates which candidate object the human is pointing at.

## Repository Structure

```text
.
├── HumanoidSimulation/              # Unity 6 (6000.6.3f1) project
│   ├── Assets/
│   │   ├── Animations/              # Animator controllers & clips
│   │   ├── Characters/              # Rigged low-poly HumanTarget FBX
│   │   ├── Editor/                  # Legacy scene builder / setup tools
│   │   ├── Materials/               # Scene & character materials
│   │   ├── RobotVision/             # RobotEyeRT RenderTexture
│   │   ├── Scenes/                  # Active scene: HumanoidSimulation.unity
│   │   ├── Scripts/
│   │   │   ├── Camera/              # ThirdPersonFollowCamera
│   │   │   ├── ROS/                 # Camera, Pose/TF, Animation, GroundTruth, ClickGoal
│   │   │   ├── HumanTargetGestureController.cs
│   │   │   └── RobotObserverScenarioControls.cs
│   │   └── Shaders/                 # Linear metric depth shader
│   ├── Packages/                    # Unity Package Manager manifest & lock
│   ├── ProjectSettings/             # Unity project configuration
│   └── ros2_ws/src/                 # ROS 2 Jazzy packages
│       ├── human_perception/        # 2D pose, 3D RGB-D pose, pointing estimator, evaluators
│       ├── human_perception_msgs/   # Custom ROS 2 message definitions
│       ├── humanoid_navigation/     # Proportional waypoint controller
│       └── unity_tf_bridge/         # Transient-local /tf_static relay
├── scripts/                         # Setup, launch, and verification scripts
│   └── tools/                       # One-off asset generation & camera capture tools
└── docs/                            # Technical docs, evidence, and archived milestone logs
```

## Architecture & Data Flow

1. **Unity (`HumanoidSimulation.unity`)**
   - `RobotObserver` subscribes to `/cmd_vel`, publishes `/robot/pose`, dynamic `map -> base_link` on `/tf`, and static `base_link -> robot_camera_optical_frame` via `/unity/tf_static`.
   - `RobotEyeCamera` (`RobotCameraPublisher`) publishes synchronized 640×360 RGB (`/camera/image_raw`), metric axial depth (`/camera/depth/image_raw`, `32FC1`), and pinhole intrinsics (`/camera/camera_info`) at 5 Hz.
   - `SimulationGroundTruthPublisher` publishes evaluation-only truth under `/simulation/ground_truth/...` (strictly isolated from perception nodes).
2. **ROS 2 Perception Pipeline**
   - `unity_tf_bridge` relays `/unity/tf_static` to `/tf_static` with `TRANSIENT_LOCAL` QoS.
   - `human_perception.pose_detector` runs MediaPipe Pose on RGB and publishes `/human_perception/detection`, `/human_perception/pose`, and `/human_perception/debug/image`.
   - `human_perception.human_pose_3d_node` synchronizes 2D pose, metric depth, and `CameraInfo` to reconstruct optical-frame 3D keypoints on `/human_perception/pose_3d`.
   - `human_perception.pointing_estimator` transforms 3D keypoints to `map`, computes eye-to-wrist and elbow-to-wrist rays, ranks candidate objects, and publishes `/human_perception/pointing_estimate` + RViz markers.

## Prerequisites

- **OS**: Ubuntu 24.04
- **ROS 2**: Jazzy at `/opt/ros/jazzy` (`colcon`, `rosdep`, `python3`)
- **Unity**: `6000.6.3f1` (Built-in Render Pipeline, ROS-TCP-Connector `0.7.0`)

## Quick Start

```bash
# 1. Clone ROS-TCP-Endpoint (if missing) and build the ROS 2 workspace
./scripts/setup_ros_workspace.sh

# 2. Create the perception Python virtualenv (.venv)
./scripts/setup_perception_venv.sh

# 3. Launch ROS TCP Endpoint, static TF relay, perception pipeline, and Unity Editor
./scripts/start_all.sh
```

In Unity, open `HumanoidSimulation/Assets/Scenes/HumanoidSimulation.unity` and enter **Play Mode**.

### Useful Runtime Commands

```bash
# Stop all processes started by start_all.sh
./scripts/start_all.sh --stop

# Toggle perception nodes without stopping Unity or the TCP endpoint
./scripts/start_all.sh --stop-perception
./scripts/start_all.sh --start-perception

# Verify active ROS topics
./scripts/check_ros_topics.sh

# Drive robot via keyboard teleop or click-to-navigate (run one at a time)
./scripts/start_teleop.sh
./scripts/start_navigation.sh

# Closed-loop: automatically navigate to the pointed candidate object
# (run alongside start_navigation.sh, not start_teleop.sh)
./scripts/start_pointing_goal_bridge.sh
```

### Unity Play Mode Scenario Controls

Focus the Unity Game view and press:

- `F1` – `F3`: Move `HumanTarget` to front, out-of-view, or behind robot
- `F4`: Turn `RobotObserver` toward `HumanTarget`
- `F5`: Place occluder between robot and human
- `F6`: Reset scenario
- `F7`: Idle pose
- `F8`: Point left at `TargetObjectA`
- `F9`: Point right at `TargetObjectB`

## Running Tests

```bash
bash -c 'source scripts/_ros_env.sh && source_ros_env true && python3 -m pytest \
  HumanoidSimulation/ros2_ws/src/humanoid_navigation/test \
  HumanoidSimulation/ros2_ws/src/human_perception/test'
```

## Documentation

- [ROS 2 + Unity Setup](docs/ROS2_UNITY_SETUP.md)
- [Robot Observer Setup](docs/ROBOT_OBSERVER_SETUP.md)
- [Human Target Setup](docs/HUMAN_TARGET_SETUP.md)
- [ROS Camera Pipeline](docs/ROS_CAMERA_PIPELINE.md)
- [RGB-D Implementation](docs/RGBD_IMPLEMENTATION.md)
- [TF Frame Conventions](docs/TF_FRAME_CONVENTIONS.md)
- [Perception Baseline (2D)](docs/PERCEPTION_BASELINE.md)
- [3D Pose Estimation](docs/3D_POSE_ESTIMATION.md)
- [Pointing Estimator & Evaluation](docs/POINTING_EVALUATION.md)
- [Ground Truth Interface](docs/GROUND_TRUTH_INTERFACE.md)
- Historical milestone logs and legacy trial runs are kept under `docs/archive/` and `docs/evidence/legacy/`.
