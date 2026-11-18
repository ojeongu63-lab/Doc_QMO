"""설정값 읽기 — src/qmo/config.toml"""
import tomllib
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("config.toml")


def load(path=None):
    with open(path or CONFIG_PATH, "rb") as f:
        return tomllib.load(f)


CFG = load()
