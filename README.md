# Ceterio Teleop

ROS 2 Jazzy teleoperation package for controlling the Ceterio robot with a PS5 DualSense controller connected to an Ubuntu laptop.

The laptop and robot must be on the same network and use the same `ROS_DOMAIN_ID`.

## Requirements

* Ubuntu 24.04
* ROS 2 Jazzy
* PS5 DualSense controller
* Laptop and Ceterio robot on the same network

Install dependencies:

```bash
sudo apt install ros-jazzy-joy ros-jazzy-teleop-twist-joy
```

## Clone and Build

Clone the package into your ROS 2 workspace:

```bash
cd ~/ros2_ws/src
git clone https://github.com/SAJIB3489/ceterio_teleop.git
```

Build:

```bash
cd ~/ros2_ws
colcon build --symlink-install --packages-select ceterio_teleop
source install/setup.bash
```

## Connect the PS5 Controller

Pair the PS5 DualSense with the Ubuntu laptop using Bluetooth. Turn on the laptop and Press the 

**Bluetooth Connection:**

 - Turn off your controller.
 - **Press and hold** the **Create** and **PS** buttons together.
 - **Release the buttons** once the light bar flashes quickly.
 - **Open Bluetooth settings** on your device to pair.

![setup](doc/ps5-connection-with-laptop.jpg)

Check that ROS detects it:

```bash
ros2 run joy joy_enumerate_devices
```

Expected controller name:

```text
DualSense Wireless Controller
```

## ROS 2 Network

The laptop and robot should use the same ROS 2 settings.

Example:

```bash
export ROS_DOMAIN_ID=0
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
```

Verify that the laptop can see the robot:

```bash
ros2 node list
ros2 topic list
```

The robot should expose:

```text
/cmd_vel_input/joy
```

## Start Teleoperation

On the laptop:

```bash
ros2 launch ceterio_teleop ps5_teleop.launch.py
```

The command path is:

```mermaid
flowchart LR
    PS5[PS5 DualSense] -->|Bluetooth| Joy[Laptop: game_controller_node]
    Joy -->|/joy: Joy| Teleop[Laptop: teleop_twist_joy]
    Teleop -->|/cmd_vel_input/joy: TwistStamped over DDS| Mux[Robot: twist_mux]
    Mux -->|/cmd_vel: TwistStamped| Drive[diff_drive_controller]
    Drive --> HW[ceterio_canopen_hardware]
    HW -->|CAN| Motors[Robot drive system]
```

## Controls

* Hold **R1** to enable robot movement.
* Left stick up/down: move forward/backward.
* Right stick left/right: rotate left/right.
* Release **R1** to stop joystick control.

Current maximum teleoperation speeds:

```text
Linear:  0.20 m/s
Angular: 0.20 rad/s
```

Turbo mode is disabled.

## Verify Commands

To inspect the joystick command:

```bash
ros2 topic echo /cmd_vel_input/joy
```

The topic uses:

```text
geometry_msgs/msg/TwistStamped
```

## Safety

Use the controller only in a clear test area.

The PS5 command is routed through the robot's existing `twist_mux`, `diff_drive_controller`, and safety system. Do not publish directly to `/cmd_vel` or CAN.

Keep the physical emergency stop accessible during testing.

## License

Apache-2.0