# S1 VLM 机器人行为树实现计划

## 概述

为 S1 VLM 机器人添加基于 `py_trees` 的行为树系统。

**目标**：
- ✅ 实时避障（基于 YOLO 视觉检测）
- ✅ 任务执行管理（VLM 下发的动作）
- ✅ 自主行为模式（跟随、巡逻、待命）
- ✅ 语音切换模式
- ✅ 全异步非阻塞设计

**优先级**：避障 > 任务执行 > 自主行为

---

## 实现任务

### 任务 1: 创建自定义消息定义

**文件**: `s1_vlm_robot/msg/ObstacleStatus.msg`, `s1_vlm_robot/msg/BehaviorTask.msg`

### 任务 2: 实现障碍物检测节点

**文件**: `s1_vlm_robot/s1_vlm_robot/nodes/obstacle_detector.py`

### 任务 3: 实现行为节点目录结构

**目录**: `s1_vlm_robot/s1_vlm_robot/nodes/behaviors/`

### 任务 4: 实现行为树主节点

**文件**: `s1_vlm_robot/s1_vlm_robot/nodes/behavior_tree_node.py`

### 任务 5: 修改 VLM 解析节点

**文件**: `s1_vlm_robot/s1_vlm_robot/nodes/vlm_parser_node.py`

### 任务 6: 修改启动文件

**文件**: `s1_vlm_robot/launch/s1_vlm_robot_qwen.launch.py`

### 任务 7: 创建配置文件

**文件**: `s1_vlm_robot/config/behavior_config.yaml`

### 任务 8: 更新 VLM Prompt

**文件**: `s1_vlm_robot/config/vlm_prompt.yaml`

### 任务 9: 更新 setup.py 和 CMakeLists.txt

---

## 文件变更清单

| 文件 | 操作 |
|------|------|
| `msg/ObstacleStatus.msg` | 新建 |
| `msg/BehaviorTask.msg` | 新建 |
| `nodes/obstacle_detector.py` | 新建 |
| `nodes/behavior_tree_node.py` | 新建 |
| `nodes/behaviors/*.py` | 新建 (6个文件) |
| `nodes/vlm_parser_node.py` | 修改 |
| `config/behavior_config.yaml` | 新建 |
| `config/vlm_prompt.yaml` | 修改 |
| `launch/s1_vlm_robot_qwen.launch.py` | 修改 |
| `CMakeLists.txt` | 修改 |
| `package.xml` | 修改 |
| `setup.py` | 修改 |

---

## 依赖安装

```bash
pip install py-trees py-trees-ros ultralytics
```

---

## 验证步骤

1. 编译 ROS2 包
2. 启动系统
3. 测试避障
4. 测试模式切换
5. 测试任务执行
