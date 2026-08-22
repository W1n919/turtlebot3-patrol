#!/bin/bash
# start.sh - TurtleBot3 three-point patrol launcher
# Usage: bash start.sh

export TURTLEBOT3_MODEL=waffle
export ROS_DOMAIN_ID=30
source /opt/ros/humble/setup.bash
source ~/turtlebot3_ws/install/setup.bash

cleanup() {
  pkill -9 -f 'bin/gzserver' 2>/dev/null
  pkill -9 -f 'bin/gzclient' 2>/dev/null
  pkill -9 -f 'lib/robot_state_publisher' 2>/dev/null
  pkill -9 -f 'lib/rviz2/rviz2' 2>/dev/null
  pkill -9 -f 'lib/cartographer_ros' 2>/dev/null
  pkill -9 -f 'lib/nav2_' 2>/dev/null
  pkill -9 -f 'lib/amcl' 2>/dev/null
  pkill -9 -f 'bin/ros2 launch' 2>/dev/null
  pkill -9 -f 'three_points_mission' 2>/dev/null
  pkill -9 -f 'teleop_keyboard' 2>/dev/null
  # fallback: kill anything still matching project names
  local pids
  pids=$(ps -eo pid,cmd | grep -E "gzserver|gzclient|robot_state_publisher|/rviz2|bt_navigator|controller_server|planner_server|map_server|amcl|three_points_mission|teleop_keyboard|ros2 launch|turtlebot3_gazebo|turtlebot3_navigation2" | grep -v grep | awk '{print $1}')
  if [ -n "$pids" ]; then
    echo "[start.sh] killing remaining: $pids"
    kill -9 $pids 2>/dev/null
  fi
  sleep 1
  # report what is left (should be empty)
  local left
  left=$(ps -eo pid,cmd | grep -E "gzserver|gzclient|robot_state_publisher|/rviz2|bt_navigator|controller_server|planner_server|map_server|amcl|three_points_mission|teleop_keyboard|ros2 launch|turtlebot3_gazebo|turtlebot3_navigation2" | grep -v grep | awk '{print $1}')
  if [ -n "$left" ]; then
    echo "[start.sh] WARNING: still running: $left"
  else
    echo "[start.sh] cleanup complete"
  fi
}

trap 'echo "[start.sh] cleaning up ..."; cleanup; wait 2>/dev/null' EXIT

echo "[start.sh] cleaning leftover processes ..."
cleanup

echo "[start.sh] starting Gazebo simulation ..."
ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py &
until timeout 3 ros2 topic info /odom 2>/dev/null | grep -q "Publisher count: 1"; do
  sleep 1
done
echo "[start.sh] robot ready, letting Gazebo fully open ..."
sleep 6

echo "[start.sh] starting Navigation2 ..."
ros2 launch turtlebot3_navigation2 navigation2.launch.py use_sim_time:=True map:=$HOME/turtlebot3_ws/map.yaml &
until timeout 3 ros2 topic info /map 2>/dev/null | grep -q "Publisher count: 1"; do
  sleep 1
done
echo "[start.sh] map loaded"

echo "[start.sh] running three-point mission ..."
if python3 ~/turtlebot3_ws/src/three_points_mission.py; then
  echo "[start.sh] mission SUCCESS"
  echo "[start.sh] windows kept open. Press Enter when done to close everything and clean up."
  read -r
else
  echo "[start.sh] mission failed, cleaning up ..."
  cleanup
fi

echo "[start.sh] done"
