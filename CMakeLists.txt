# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.8)
project(ceterio_teleop)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})
install(FILES README.md DESTINATION share/${PROJECT_NAME})

ament_package()
