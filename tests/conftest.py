import pathlib

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name):
    return yaml.safe_load((ROOT / "configs" / name).read_text())


@pytest.fixture
def cfg():
    return load("world.yml"), load("models.yml"), load("designs.yml")["designs"]
