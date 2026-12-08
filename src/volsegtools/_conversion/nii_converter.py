from pathlib import Path

import logging

import nibabel as nib

from volsegtools._core import AxisValues, DataKind
from volsegtools._model import DataSetMetadata, PipelineContext, ResolutionMetadata
from volsegtools._processing.numpy_backend import NumPyBackend
from volsegtools._storage import DataSet, id_from_filepath
from volsegtools.abc import Converter

vst_logger = logging.getLogger("volsegtools")


class NiiConverter(Converter):
    @property
    def supported_suffixes(self):
        # Chosen from the NiBabel testing files
        # https://github.com/nipy/nibabel/tree/master/nibabel/tests/data
        return ["mnc", "nii", "PAR", "rst", "dcm", "HEAD", "tck", "trk"]

    @property
    def supports_compression(self) -> bool:
        return False

    async def convert_volume(
        self,
        input_path: Path,
        context: PipelineContext,
    ) -> list[DataSet]:
        raise RuntimeError("Cannot convert mesh to volume")

    async def convert_segmentation(
        self,
        input_path: Path,
        context: PipelineContext,
    ) -> list[DataSet]:
        vst_logger.info(f"... converting '{input_path}'")

        nibabel_img = nib.load(str(input_path))
        data = nibabel_img.get_fdata()

        data_set_info = DataSetMetadata(
            filename=input_path.name,
            axis_order=AxisValues(0, 1, 2),
            origin=AxisValues(0, 0, 0),
            id=id_from_filepath(
                input_path,
                self.supported_suffixes,
            ),
            kind=DataKind.SEGMENTATION_VOLUME,
        )
        data_set = DataSet(context.working_store, data_set_info)

        resolution_info = ResolutionMetadata(
            cell_size=AxisValues(10, 10, 10),
            lattice_shape=AxisValues(data.shape[0], data.shape[1], data.shape[2]),
        )
        resolution = data_set.add_resolution(resolution_info)

        frame = resolution.add_time_frame()
        channel = frame.add_channel(0)
        channel.set_data(data, NumPyBackend)

        return [data_set]

    async def collect_annotations(self, input_path, context) -> None:
        raise NotImplementedError

    async def collect_metadata(self, input_path, context) -> None:
        raise NotImplementedError
