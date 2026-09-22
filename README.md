# Ceterio laptop teleoperation

Standalone ROS 2 Jazzy configuration for a PS5 DualSense paired over Bluetooth
with the operator laptop. This package temporarily shares the Ceterio workspace
for development; it can later move to its own repository without changing its
package name. It has no dependency on Ceterio robot packages, Docker, or robot
bringup. Run it natively on the laptop, not on the robot.

**Status: offline implementation only. Robot commissioning is blocked until
laptop-to-robot ROS 2 discovery is confirmed. All supplied controller mappings
are UNVERIFIED, and the default launch intentionally refuses to start nodes.**

## Command path

```mermaid
flowchart LR
    PS5[PS5 DualSense] -->|Bluetooth| Joy[Laptop: game_controller_node]
    Joy -->|/joy: Joy| Teleop[Laptop: teleop_twist_joy]
    Teleop -->|/cmd_vel_input/joy: TwistStamped over DDS| Mux[Robot: twist_mux]
    Mux -->|/cmd_vel: TwistStamped| Drive[diff_drive_controller]
    Drive --> HW[ceterio_canopen_hardware]
    HW -->|CAN| Motors[Robot drive system]
```

The SDL-backed `game_controller_node` provides consistent game-controller
ordering, unlike the device-dependent ordering of `joy_node`. This does not
replace measurement of the actual controller and transport in use.

## Install and build on the laptop

Use Ubuntu 24.04 and ROS 2 Jazzy. Place this package in a colcon workspace's
`src/` directory (directly or inside a source repository).

```bash
source /opt/ros/jazzy/setup.bash
sudo apt install ros-jazzy-joy ros-jazzy-teleop-twist-joy python3-yaml
cd ~/ros2_ws  # Substitute your workspace path.
colcon build --packages-select ceterio_teleop
source install/setup.bash
ros2 launch ceterio_teleop ps5_teleop.launch.py --show-args
```

`ament_cmake` installs the config, launch file, and documentation. Runtime
dependencies are `launch`, `launch_ros`, `joy`, `teleop_twist_joy`, and
`python3-yaml` (used to validate configuration before creating node actions).
No upstream driver source is copied into this package.

## Commissioning gate: network

The following steps are for future human-supervised commissioning, not offline
build checks. Keep physical motion inhibited during network, mapping, and
command-routing checks. Stop any old joystick/teleop test processes, especially
ones publishing directly to `/cmd_vel`.

Start the existing robot stack using its documented workflow. On the robot,
inspect the running container's effective settings:

```bash
docker compose exec ceterio_robot_bringup printenv \
  ROS_DOMAIN_ID RMW_IMPLEMENTATION ROS_AUTOMATIC_DISCOVERY_RANGE
```

The current repository defaults are below; match the actual deployment if it
overrides them. In each laptop terminal:

```bash
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=0
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 node list --no-daemon
ros2 topic list --no-daemon -t
ros2 topic type /cmd_vel
ros2 topic info /cmd_vel --verbose
```

Proceed only when the robot's mux and controller are visible, with stamped
velocity endpoints. Local joystick nodes alone do not prove robot discovery.
Synchronize laptop and robot clocks: teleop stamps commands on the laptop and
the controller evaluates their age. Keep `use_sim_time: false`.

## Measure the controller mapping

Pair the DualSense using the laptop Bluetooth settings. USB is only a debugging
alternative. Check the connection and enumerate the exact SDL device name:

```bash
bluetoothctl devices
bluetoothctl info <CONTROLLER_MAC>
ros2 run joy joy_enumerate_devices
# For USB debugging only:
lsusb
```

With every teleop process stopped, run the input node alone, selecting the
enumerated device name:

```bash
ros2 run joy game_controller_node --ros-args \
  -p device_name:='<EXACT_ENUMERATED_NAME>' -p sticky_buttons:=false
```

In another terminal run `ros2 topic echo /joy`. Measure one input at a time:

1. Move the left stick forward/backward; record axis index and sign.
2. Move the chosen turning stick left/right; record axis index and sign.
3. Hold and release R1; record the button index and verify its 1-to-0 transition.
4. An optional future turbo button may be measured, but leave turbo disabled.
5. Check neutral values and repeat the measurements after changing USB/Bluetooth
   transport or joystick node type.

Copy `config/ps5_teleop.yaml` to a local operator configuration. Replace all
`UNVERIFIED_*` values with measured values, using integers for indices. Positive
linear x must mean forward; positive angular yaw must mean left rotation. If
needed, reverse a scale's sign without increasing its magnitude. Record the
device, connection type, measurement date, and mapping in comments in your copy.
The launcher checks configuration values; it cannot prove physical measurement.

Stop the input-only process before starting the complete launch:

```bash
ros2 launch ceterio_teleop ps5_teleop.launch.py \
  config_file:=/absolute/path/to/verified_ps5_teleop.yaml
```

## Dead-man, limits, and arbitration

Hold measured R1 to drive. Release it to request zero velocity. Standard
`teleop_twist_joy` sends one zero command on release, not a continuous stream.
Physical stopping is subject to latency and the existing controller limits.

Normal scales are 0.10 m/s and 0.25 rad/s. The absolute ceiling is 0.20 m/s and
0.50 rad/s, matching the existing controller. Turbo scales are present but
inactive: `enable_turbo_button: -1`. Upstream turbo independently enables motion,
so enabling it would violate the requirement that R1 always be held. This launch
rejects turbo enablement. Raise normal scales only after low-speed validation.

The robot mux entry uses priority 80 and a 0.25 s timeout. It overrides Nav2
(10) and behaviors (20), remains below keyboard (90) and web (100), and respects
the existing priority-100 locks. It does not publish lock messages or change
existing priorities. The `joystick` lock on `/joy_priority` is distinct from
the new `joy` velocity input.

Use exclusive manual operation initially: stop the navigation service, stop
keyboard command publishers, and ensure the web joystick is idle. Mux timeout
can make another source eligible again; release or network loss does not cancel
an autonomous goal. A guarantee of stopping while other sources remain active
requires a separately designed robot-side mode/interlock.

The 20 Hz joystick autorepeat supports held-stick operation. If input stops,
the mux input expires after 0.25 s, but the mux does not itself generate a zero
on expiration. With no other active source, the existing controller's 0.5 s
command timeout supplies the stop request. Do not add these timeouts together
or interpret them as a guaranteed physical stopping time. Bluetooth loss
detection and reconnection behavior must be tested; autorepeat is not an
independent Bluetooth watchdog. Restart the laptop launch after reconnecting,
with sticks centered and R1 released, before re-enabling motion.

Keep the physical emergency stop, scanner safety behavior, controller limits,
and CAN path intact. This package neither implements nor validates the robot's
hardware/PLC safety functions. Existing mux locks are not universal emergency
stops: priority-100 web commands are not masked by a priority-100 lock.

## Staged acceptance tests (not yet performed)

1. **Network:** pass the discovery gate above before commissioning.
2. **Input only:** verify `/joy`, measured axes, signs, and R1 transitions.
3. **Teleop, motion inhibited:** inspect `/cmd_vel_input/joy`. Verify stamped
   messages, no nonzero command without R1, conservative limits while held,
   and a zero command on release.
4. **Mux, motion inhibited:** inspect `/cmd_vel`; verify joystick routing,
   keyboard/web precedence, and existing lock behavior. Test process exit,
   Bluetooth disconnect, Wi-Fi loss, and reconnection separately. Verify
   controller timeout response, not just absence of mux messages. Check that
   competing command sources cannot resume motion in the manual workflow.
5. **Physical low speed:** human-supervised open-area testing at no more than
   0.10 m/s and 0.25 rad/s; verify emergency stop and scanner enforcement.
6. **Full configured limits:** only after successful low-speed validation,
   consider normal scales up to 0.20 m/s and 0.50 rad/s; keep turbo disabled.

Do not publish commands directly to `/cmd_vel` or CAN for these tests.

## License

Original package files are Apache-2.0, matching the Ceterio project license
currently at `../LICENSE`. When extracting this package to its own repository,
include the Apache-2.0 license text there. `joy` and `teleop_twist_joy` remain
external dependencies under their own licenses.
