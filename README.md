# TurtleBot3 三点巡检仿真作业

基于 ROS2 Humble + Nav2 的 TurtleBot3（waffle）仿真巡检任务：在 `turtlebot3_world` 环境中，由代码自动驱动机器人依次到达 **3 个目标点**，每个目标点到达后**停留 3 秒**再继续，全程体现避障与路线规划。

## 环境要求

- Ubuntu 22.04
- ROS 2 Humble
- Gazebo 11（`ros-humble-gazebo-*`）
- Nav2（`ros-humble-navigation2`、`ros-humble-nav2-bringup`）
- Cartographer（`ros-humble-cartographer`、`ros-humble-cartographer-ros`）
- TurtleBot3 源码（`humble` 分支）：DynamixelSDK / turtlebot3_msgs / turtlebot3 / turtlebot3_simulations
- 环境变量：`ROS_DOMAIN_ID=30`，`TURTLEBOT3_MODEL=waffle`

## 运行方法

### 方式一：一键启动

```bash
bash ~/turtlebot3_ws/src/start.sh
```


### 方式二：手动多终端

终端 1 —— 启动仿真：

```bash
export TURTLEBOT3_MODEL=waffle
ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
```

终端 2 —— 启动导航：

```bash
export TURTLEBOT3_MODEL=waffle
ros2 launch turtlebot3_navigation2 navigation2.launch.py use_sim_time:=True map:=$HOME/turtlebot3_ws/map.yaml
```

终端 3 —— 运行巡检任务：

```bash
python3 ~/turtlebot3_ws/src/three_points_mission.py
```

> 地图由 Cartographer 建图后用 `map_saver_cli -f ~/map` 保存，已放入仓库根目录。


## 项目结构

```
turtlebot3_ws/
├── README.md                          # 本说明
├── .gitignore
├── map.yaml / map.pgm                 # 自建地图（巡检用）
├── build/                             # colcon 构建产物
├── install/                           # colcon 安装产物
├── log/                               # 构建/运行日志
└── src/
    ├── three_points_mission.py        # 三点巡检核心脚本
    ├── start.sh                       # 一键启动脚本
    ├── DynamixelSDK/                  # TurtleBot3 依赖（humble 分支）
    ├── turtlebot3/                    # TurtleBot3 主包（humble 分支）
    ├── turtlebot3_msgs/               # TurtleBot3 消息定义（humble 分支）
    └── turtlebot3_simulations/        # TurtleBot3 仿真包（humble 分支）
```

## 实现思路

1. **自动定位**：脚本向 `/initialpose` 发布初始位姿 `(0,0)`，免去 RViz 手动 `2D Pose Estimate`，AMCL 据此完成定位。
2. **自动导航**：通过 Nav2 的 `/navigate_to_pose` Action 依次发送 3 个目标点，使用 `send_goal_async + spin_until_future_complete` 等待每个目标完成，并检查动作状态码（`GoalStatus.STATUS_SUCCEEDED`）判断是否到达。
3. **巡检行为**：每个目标点到达后停留 `STOP_TIME`（3 秒）再发送下一个目标点。
4. **失败处理**：目标被 Nav2 拒绝或未成功时，打印日志并继续下一个目标点，保证任务不中断。

目标点配置（`three_points_mission.py` 顶部）：

| 目标 | 坐标 (x, y) | 说明 |
|---|---|---|
| 起点 | (0.0, 0.0) | 出生点 |
| 目标点 1 | (0.9, -1.3) | 左下，需绕开左下方圆柱 |
| 目标点 2 | (3.6, 1.8) | 右上，直线穿越圆柱阵被挡，需绕行 |
| 目标点 3 | (1.4, -0.6) | 9 圆柱阵第三行中间空隙，需穿行避障 |

## 已实现功能

- 3 个目标点自动巡检，逐个到达
- 每个目标点到达后停留 3 秒（巡检行为）
- 自动发布初始位姿，全程无需在 RViz 中手动操作
- 目标失败/被拒绝时自动跳过，不中断任务
- 一键启动脚本，少量命令完成整套环境启动

## 加分项

- 全程代码驱动：自动初始位姿 + 自动发送目标点，无需手动点 RViz
- 使用 Script 方式实现少量命令启动（`start.sh`）
- 设计合理的巡检行为（每点停留 3 秒）

