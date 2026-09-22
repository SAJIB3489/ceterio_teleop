# SPDX-License-Identifier: Apache-2.0
"""Launch standard joystick nodes only after validating operator configuration."""

import math
from pathlib import Path

import yaml
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def _launch_nodes(context):
    config_file = LaunchConfiguration('config_file').perform(context)
    try:
        config = yaml.safe_load(Path(config_file).read_text(encoding='utf-8'))
        joy = config['game_controller_node']['ros__parameters']
        teleop = config['teleop_twist_joy']['ros__parameters']
        name = joy['device_name']
        if not isinstance(name, str) or not name.strip() or 'UNVERIFIED' in name:
            raise ValueError('device_name must be measured with joy_enumerate_devices')
        for label, value in (
            ('enable_button (R1)', teleop['enable_button']),
            ('axis_linear.x', teleop['axis_linear']['x']),
            ('axis_angular.yaw', teleop['axis_angular']['yaw']),
        ):
            if type(value) is not int or value < 0:
                raise ValueError(f'{label} must be a measured nonnegative integer')
        if teleop['require_enable_button'] is not True:
            raise ValueError('require_enable_button must be true')
        if teleop['enable_turbo_button'] != -1:
            raise ValueError('turbo must remain disabled so R1 is always required')
        if teleop['publish_stamped_twist'] is not True:
            raise ValueError('publish_stamped_twist must be true for the robot mux')
        if joy['sticky_buttons'] is not False:
            raise ValueError('sticky_buttons must be false for hold-to-drive operation')
        if joy['use_sim_time'] is not False or teleop['use_sim_time'] is not False:
            raise ValueError('use_sim_time must be false on the real-robot laptop')
        for group, axis, limit in (
            ('scale_linear', 'x', 0.20),
            ('scale_linear_turbo', 'x', 0.20),
            ('scale_angular', 'yaw', 0.50),
            ('scale_angular_turbo', 'yaw', 0.50),
        ):
            value = teleop[group][axis]
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or abs(value) > limit):
                raise ValueError(f'{group}.{axis} must be finite and within +/-{limit}')
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as exc:
        raise RuntimeError(
            f'Invalid PS5 configuration {config_file}: {exc}. '
            'See ceterio_teleop/README.md; controller mappings are not preverified.'
        ) from exc

    return [
        Node(
            package='joy', executable='game_controller_node',
            name='game_controller_node', output='screen', parameters=[joy],
            remappings=[('joy', '/joy')],
        ),
        Node(
            package='teleop_twist_joy', executable='teleop_node',
            name='teleop_twist_joy', output='screen', parameters=[teleop],
            remappings=[('joy', '/joy'), ('cmd_vel', '/cmd_vel_input/joy')],
        ),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'config_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('ceterio_teleop'), 'config', 'ps5_teleop.yaml',
            ]),
            description='PS5 parameter YAML with measured device name and mappings',
        ),
        OpaqueFunction(function=_launch_nodes),
    ])
