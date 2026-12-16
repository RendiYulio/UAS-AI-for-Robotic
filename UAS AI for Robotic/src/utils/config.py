"""Configuration loader utilities.

Resolves the project `config/` directory regardless of the current working
directory so the modules can be executed from anywhere.
"""

import os

import yaml

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")


def config_path(name):
    return os.path.join(CONFIG_DIR, name)


def load_yaml(name):
    path = config_path(name)
    with open(path, "r") as handle:
        return yaml.safe_load(handle)


def load_system_config():
    return load_yaml("system_config.yaml")


def load_target_config():
    return load_yaml("target_config.yaml")


def load_stereo_calibration():
    return load_yaml("stereo_calibration.yaml")
