#!/usr/bin/env bash
# Shared ROS 2 Jazzy + workspace environment helper for repo scripts.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS_DIR="$ROOT_DIR/HumanoidSimulation/ros2_ws"

unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_PYTHON_EXE PYTHONHOME PYTHONPATH || true
export PATH="/opt/ros/jazzy/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

source_ros_env() {
    local require_ws="${1:-true}"
    if [[ ! -f /opt/ros/jazzy/setup.bash ]]; then
        echo "ROS 2 Jazzy is required at /opt/ros/jazzy." >&2
        return 1
    fi
    if [[ "$require_ws" == "true" && ! -f "$WS_DIR/install/setup.bash" ]]; then
        echo "ROS workspace is not built. Run ./scripts/setup_ros_workspace.sh first." >&2
        return 1
    fi
    set +u
    source /opt/ros/jazzy/setup.bash
    if [[ -f "$WS_DIR/install/setup.bash" ]]; then
        source "$WS_DIR/install/setup.bash"
    fi
    set -u
}

run_perception_module() {
    local module="$1"
    shift
    source_ros_env true
    if [[ ! -x "$ROOT_DIR/.venv/bin/python" ]]; then
        echo "Perception environment is missing. Run ./scripts/setup_perception_venv.sh first." >&2
        return 1
    fi
    export PYTHONNOUSERSITE=1
    exec "$ROOT_DIR/.venv/bin/python" -m "$module" "$@"
}
