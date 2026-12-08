import pytest

import volsegtools as vst


@pytest.mark.parametrize(
    "input",
    [
        "file",
        "file.ext1",
        "file.ext2",
        "file.ext1.gz",
        "file.ext2.gz",
        "relative/file",
        "relative/file.ext1",
        "relative/file.ext2",
        "relative/file.ext1.gz",
        "relative/file.ext2.gz",
        "/absolute/file",
        "/absolute/file.ext1",
        "/absolute/file.ext2",
        "/absolute/file.ext1.gz",
        "/absolute/file.ext2.gz",
    ],
)
def test_id_from_filepath(input):
    assert vst.id_from_filepath(input, ["ext1", "ext2"]) == "file"


@pytest.mark.parametrize(
    "input",
    [
        "file.name",
        "file.name.ext1",
        "file.name.ext2",
        "file.name.ext1.gz",
        "file.name.ext2.gz",
        "relative/file.name",
        "relative/file.name.ext1",
        "relative/file.name.ext2",
        "relative/file.name.ext1.gz",
        "relative/file.name.ext2.gz",
        "/absolute/file.name",
        "/absolute/file.name.ext1",
        "/absolute/file.name.ext2",
        "/absolute/file.name.ext1.gz",
        "/absolute/file.name.ext2.gz",
    ],
)
def test_id_from_filepath_preserves_dots(input):
    assert vst.id_from_filepath(input, ["ext1", "ext2"]) == "file.name"


@pytest.mark.parametrize(
    "input",
    [
        "file.name",
        "file.name.pre.ext1",
        "file.name.ext2",
        "file.name.pre.ext1.gz",
        "file.name.ext2.gz",
        "relative/file.name",
        "relative/file.name.pre.ext1",
        "relative/file.name.ext2",
        "relative/file.name.pre.ext1.gz",
        "relative/file.name.ext2.gz",
        "/absolute/file.name",
        "/absolute/file.name.pre.ext1",
        "/absolute/file.name.ext2",
        "/absolute/file.name.pre.ext1.gz",
        "/absolute/file.name.ext2.gz",
    ],
)
def test_id_from_filepath_works_with_complex_extensions(input):
    assert vst.id_from_filepath(input, ["pre.ext1", "ext2"]) == "file.name"
