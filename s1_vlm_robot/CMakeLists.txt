cmake_minimum_required(VERSION 3.5)
project(s1_vlm_robot)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
find_package(rclpy REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# 安装 Python 包
ament_python_install_package(${PROJECT_NAME})

# 安装 launch 目录
install(DIRECTORY
  launch
  DESTINATION share/${PROJECT_NAME}
)

# 安装 config 目录
install(DIRECTORY
  config
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
