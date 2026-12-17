from importlib.metadata import version

import atomcorrect


def test_distribution_version():
    assert atomcorrect.__version__ == version("atomcorrect")
