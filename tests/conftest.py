import pytest

from qmo import sample
from qmo.docmap import build_map
from qmo.hwpx import convert


@pytest.fixture(scope="session")
def pair(tmp_path_factory):
    """가짜 견본 한 쌍 → (기본 경로, 상세 경로)"""
    return sample.make_pair(tmp_path_factory.mktemp("sample"))


@pytest.fixture(scope="session")
def an(pair):
    d = convert(pair[0])
    return d, build_map(d, sample.AN_NAME)


@pytest.fixture(scope="session")
def ds(pair):
    d = convert(pair[1])
    return d, build_map(d, sample.DS_NAME)
