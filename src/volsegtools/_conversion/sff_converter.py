from pathlib import Path

import logging

import sfftkrw as sff

from volsegtools._core import AxisValues, DataKind
from volsegtools._model import DataSetMetadata, PipelineContext, ResolutionMetadata
from volsegtools._processing import MeshBackend, NumPyBackend
from volsegtools._storage import DataSet, id_from_filepath
from volsegtools.abc import Converter

vst_logger = logging.getLogger("volsegtools")


class SFFConverter(Converter):
    @property
    def supported_suffixes(self):
        return ["sff", "hff"]

    @property
    def supports_compression(self) -> bool:
        return False

    async def convert_volume(
        self,
        input_path: Path,
        context: PipelineContext,
    ) -> list[DataSet]:
        raise RuntimeError("SFF does not support normal volumes")

    async def convert_segmentation(
        self,
        input_path: Path,
        context: PipelineContext,
    ) -> list[DataSet]:
        vst_logger.info(f"... converting '{input_path}'")

        seg = sff.SFFSegmentation.from_file(str(input_path))

        # Determine whether it contains volumes, meshes, or both

        # This is going to work only if there are not multiple segmentations
        # in a single file...
        lshape = seg.lattice_list[0].data_array.shape

        data_set_info = DataSetMetadata(
            filename=input_path.name,
            axis_order=AxisValues(0, 1, 2),
            origin=AxisValues(0, 0, 0),
            id=id_from_filepath(
                input_path,
                self.supported_suffixes,
            ),
            kind=DataKind.SEGMENTATION_MASK,
        )
        data_set = DataSet(context.working_store, data_set_info)

        resolution_info = ResolutionMetadata(
            cell_size=AxisValues(10, 10, 10),
            lattice_shape=AxisValues(lshape[0], lshape[1], lshape[2]),
        )
        resolution = data_set.add_resolution(resolution_info)

        frame = resolution.add_time_frame()

        for idx, lattice in enumerate(seg.lattice_list):
            channel = frame.add_channel(idx)
            channel.set_data(lattice.data_array, NumPyBackend)

        for segment in seg.segment_list:
            if not segment.mesh_list:
                continue
            for idx, mesh_data in segment.mesh_list:
                mesh = frame.add_mesh(idx)
                # TODO: this needs better handling for cases when we do not
                # have faces...
                mesh.set_data(mesh_data, MeshBackend)

        return [data_set]

    async def collect_annotations(self, input_path, context) -> None:
        raise NotImplementedError

    async def collect_metadata(self, input_path, context) -> None:
        raise NotImplementedError
