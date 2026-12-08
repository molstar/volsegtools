from pathlib import Path

import logging

import trimesh

from volsegtools._core import AxisValues, DataKind
from volsegtools._model import DataSetMetadata, PipelineContext, ResolutionMetadata
from volsegtools._processing.mesh_backend import MeshBackend
from volsegtools._storage import DataSet, id_from_filepath
from volsegtools.abc import Converter

vst_logger = logging.getLogger("volsegtools")


class MeshConverter(Converter):
    @property
    def supported_suffixes(self):
        return ["obj", "ply", "stl"]

    @property
    def supports_compression(self) -> bool:
        return False

    async def convert_volume(
        self, input_path: Path, context: PipelineContext
    ) -> list[DataSet]:
        # TODO: we could include some algorithm for conversion of mesh to volume
        raise RuntimeError("Cannot convert mesh to volume")

    async def convert_segmentation(
        self,
        input_path: Path,
        context: PipelineContext,
    ) -> list[DataSet]:
        vst_logger.info(f"... converting '{input_path}'")
        mesh_data = trimesh.load_mesh(input_path)

        data_set_info = DataSetMetadata(
            filename=input_path.name,
            axis_order=AxisValues(0, 1, 2),
            origin=AxisValues(0, 0, 0),
            id=id_from_filepath(
                input_path,
                self.supported_suffixes,
            ),
            kind=DataKind.SEGMENTATION_MESH,
        )
        data_set = DataSet(context.working_store, data_set_info)
        resolution = data_set.add_resolution(
            ResolutionMetadata(
                cell_size=AxisValues(0, 0, 0),
                lattice_shape=AxisValues(0, 0, 0),
            )
        )
        frame = resolution.add_time_frame()
        mesh = frame.add_mesh(0)
        mesh.set_data(mesh_data, MeshBackend)

        return [data_set]

    async def collect_annotations(self, input_path) -> None:
        pass

    async def collect_metadata(self, input_path) -> None:
        raise NotImplementedError
