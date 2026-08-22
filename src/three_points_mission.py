#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
three_points_mission.py
TurtleBot3 three-point patrol mission (plain rclpy).
- Publishes the initial pose repeatedly until AMCL confirms localization
  via /amcl_pose, then sends 3 goals to Nav2 sequentially.
- Stops for STOP_TIME seconds after reaching each goal (patrol behavior).
"""

import math
import time

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.action import NavigateToPose
from action_msgs.msg import GoalStatus
from lifecycle_msgs.srv import GetState

# ===================== CONFIG (edit only here) =====================
# Robot start pose (x, y, yaw), meters / radians
INIT = (0.0, 0.0, 0.0)

# 3 patrol goals (x, y, yaw)
GOALS = [
    (0.9, -1.3, 0.0),     # goal 1: bottom-left, avoid lower-left cylinder
    (3.6, 1.8, 0.0),      # goal 2: top-right, straight line blocked by cylinders
    (1.4, -0.6, 0.0),     # goal 3: gap in 3rd row of cylinder array
]

# stop time (seconds) after reaching each goal
STOP_TIME = 3.0
# ====================================================================


def yaw_to_quat(yaw):
    """Convert yaw (radians) to quaternion (x, y, z, w)"""
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


class PatrolNode(Node):
    def __init__(self):
        super().__init__('patrol_node')
        self.client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.init_pub = self.create_publisher(
            PoseWithCovarianceStamped, '/initialpose', 10)
        self.localized = False
        self.create_subscription(
            PoseWithCovarianceStamped, '/amcl_pose', self.amcl_cb, 10)

    def amcl_cb(self, msg):
        self.localized = True

    def publish_init(self, x, y, yaw):
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x = x
        msg.pose.pose.position.y = y
        q = yaw_to_quat(yaw)
        msg.pose.pose.orientation.x, msg.pose.pose.orientation.y = q[0], q[1]
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = q[2], q[3]
        self.init_pub.publish(msg)

    def localize(self, timeout=60.0):
        """Publish initial pose repeatedly until AMCL confirms /amcl_pose."""
        self.get_logger().info('publishing initial pose repeatedly ...')
        t0 = time.time()
        while not self.localized and time.time() - t0 < timeout:
            self.publish_init(*INIT)
            rclpy.spin_once(self, timeout_sec=0.5)
        if not self.localized:
            self.get_logger().error(f'AMCL did not localize within {timeout}s')
            return False
        self.get_logger().info('AMCL localized')
        return True

    def wait_bt_active(self, timeout=40.0):
        """Wait until bt_navigator is fully activated (behavior tree loaded)."""
        self.get_logger().info('waiting for bt_navigator active ...')
        cli = self.create_client(GetState, '/bt_navigator/get_state')
        if not cli.wait_for_service(timeout_sec=5.0):
            self.get_logger().warn('bt_navigator get_state service unavailable, continuing')
            return
        req = GetState.Request()
        t0 = time.time()
        while time.time() - t0 < timeout:
            future = cli.call_async(req)
            rclpy.spin_until_future_complete(self, future)
            if future.result() is not None:
                label = future.result().current_state.label
                self.get_logger().info(f'bt_navigator state: {label}')
                if label == 'active':
                    return
            time.sleep(1.0)
        self.get_logger().warn(f'bt_navigator did not become active within {timeout}s')

    def make_goal(self, x, y, yaw):
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        q = yaw_to_quat(yaw)
        goal.pose.pose.orientation.x, goal.pose.pose.orientation.y = q[0], q[1]
        goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = q[2], q[3]
        return goal

    def run(self):
        self.get_logger().info('waiting for Nav2 action server ...')
        if not self.client.wait_for_server(timeout_sec=60.0):
            self.get_logger().error('action server not found in 60s')
            return False

        if not self.localize():
            return False

        self.wait_bt_active()

        total = len(GOALS)
        reached = 0
        for i, (x, y, yaw) in enumerate(GOALS, start=1):
            self.get_logger().info(f'[{i}/{total}] sending goal ({x}, {y}) ...')
            send_future = self.client.send_goal_async(self.make_goal(x, y, yaw))
            rclpy.spin_until_future_complete(self, send_future)
            goal_handle = send_future.result()
            if goal_handle is None or not goal_handle.accepted:
                self.get_logger().error(f'[{i}/{total}] goal rejected, skipping')
                continue

            result_future = goal_handle.get_result_async()
            rclpy.spin_until_future_complete(self, result_future)
            status = result_future.result().status
            if status == GoalStatus.STATUS_SUCCEEDED:
                reached += 1
                self.get_logger().info(
                    f'[{i}/{total}] reached goal ({x}, {y}), stopping {STOP_TIME}s')
            else:
                self.get_logger().warn(
                    f'[{i}/{total}] goal not reached (status {status}), '
                    f'stopping {STOP_TIME}s and continuing')

            time.sleep(STOP_TIME)  # patrol behavior: stop at each goal

        self.get_logger().info(f'three-point patrol: reached {reached}/{total}')
        return reached == total


def main():
    import sys
    rclpy.init()
    node = PatrolNode()
    ok = False
    try:
        ok = node.run()
    except KeyboardInterrupt:
        node.get_logger().info('interrupted by user')
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
