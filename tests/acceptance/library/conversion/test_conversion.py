from pathlib import Path

from ciftools.models.data import CIFDataBlock
from ciftools.serialization import loads
from pytest_bdd import given, scenario, then, when

import mrcfile
import numpy as np

import volsegtools as vst


@scenario(
    "library/conversion/conversion.feature",
    "Converting a volume from MRC to BinaryCIF",
)
def test_mrc_volume_to_bcif() -> None:
    pass


@given("a valid MRC volume file", target_fixture="mrc_path")
def create_mrc_volume(datasets) -> Path:
    return datasets["volume.mrc"]


@when("I convert the volume to BinaryCIF", target_fixture="outputs")
def convert_volume(mrc_path: Path, tmp_path: Path) -> list[Path]:
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    pipeline = (
        vst.create_builder()
        .add_volume_converter(vst.MRCConverter())
        .set_downsampling_strategy(vst.Null())
        .set_serializer(vst.BCIFSerializer(), vst.DataKind.VOLUME)
        .keep_original(True)
        .set_local_store_path(tmp_path / "store")
        .set_output_dir(output_dir)
        .build()
    )

    return pipeline.sync_process(volume_files=[mrc_path])


@then(
    "a valid BinaryCIF volume is produced",
    target_fixture="bcif_volume",
)
def check_binary_cif(outputs: list[Path]) -> CIFDataBlock:
    assert len(outputs) == 1

    path = outputs[0]

    assert path.is_file()
    assert path.suffix == ".bcif"

    cif = loads(path.read_bytes(), lazy=True)

    volume_blocks = [
        block for block in cif.data_blocks if "volume_data_3d" in block.categories
    ]

    assert len(volume_blocks) == 1

    block = volume_blocks[0]
    assert "volume_data_3d_info" in block.categories
    assert "values" in block.categories["volume_data_3d"]

    return block


@then("the resulting volume contains the same data")
def check_readability(datasets, bcif_volume: CIFDataBlock) -> None:
    values = bcif_volume.categories["volume_data_3d"]["values"].as_ndarray()

    with mrcfile.open(datasets["volume.mrc"]) as mrc:
        assert np.allclose(values, np.ravel(mrc.data, order="F"), rtol=1e-3)
