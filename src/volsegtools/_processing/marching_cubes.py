from typing import override

import logging

import numpy as np
import skimage.measure
import trimesh
import trimesh.voxel.ops

from volsegtools._core import DataKind
from volsegtools._model.pipeline_state import PipelineContext
from volsegtools._processing.mesh_backend import MeshBackend
from volsegtools._processing.numpy_backend import NumPyBackend
from volsegtools._storage import Channel, DataSet
from volsegtools.abc import PostProcessingStep

vst_logger = logging.getLogger("volsegtools")


class MarchingCubesStep(PostProcessingStep):
    """Turn voxel data into meshes using the marching cubes algorithm."""

    def __init__(
        self,
        absolute_isovalue: float | None = None,
        relative_isovalue: float | None = None,
    ) -> None:
        """Initialize the marching cubes step.

        Parameters
        ----------
        absolute_isovalue
            Absolute iso-value that shall be used by this algorithm. It does
            not matter what are the statistics of the voxel lattice.
            Mutually exlusive with ``relative_isovalue``.

        relative_isovalue
            Relative is-value that shall be used by this algorithm. It is
            dependent on the statistics of the provided voxel lattice.
            Mutually exlusive with ``absolute_isovalue``.
        """
        if absolute_isovalue is not None and relative_isovalue is not None:
            raise ValueError("Absolute and Relative iso-values are mutually exlusive")

        if absolute_isovalue is None and relative_isovalue is None:
            raise ValueError("You have to set either absolute, or relative iso-value")

        self.absolute_isovalue = absolute_isovalue
        self.relative_isovalue = relative_isovalue

    def isovalue(self, channel: Channel) -> float:
        """Return the absolute isovalue for this data."""
        if self.absolute_isovalue:
            return self.absolute_isovalue

        if self.relative_isovalue:
            stats = channel.metadata.statistics
            return stats.mean + self.relative_isovalue * stats.std

        raise RuntimeError("Both absolute and relative iso-values are None!")

    @override
    async def execute(
        self,
        datasets: list[DataSet],
        context: PipelineContext,
    ) -> list[DataSet]:
        for ds in datasets:
            ds.metadata.kind = DataKind.SEGMENTATION_MESH
            channels = list(ds.flat_channel_iter())
            for channel in channels:
                resolution = channel.resolution
                voxel_size = np.divide(
                    resolution.metadata.cell_size.to_tuple(),
                    resolution.metadata.lattice_shape.to_tuple(),
                )

                vertices, faces, _, _ = skimage.measure.marching_cubes(
                    channel.handle.get_lattice(NumPyBackend),
                    level=self.isovalue(channel),
                    spacing=tuple(voxel_size),
                    # This is setting the correct winding order for triangles
                    gradient_direction="ascent",
                )
                # Shift all vertices by the distance from origin.
                vertices += resolution.origin.to_tuple()

                mesh = channel.time_frame.add_mesh()
                mesh.set_data(trimesh.Trimesh(vertices, faces), MeshBackend)
                vst_logger.info(
                    "... transformed channel %d in %d. resolution from '%s' to a mesh",
                    channel.metadata.id,
                    channel.resolution.metadata.id,
                    channel.data_set.metadata.id,
                )

            # We have to remove the datasets that were transformed into meshes
            # because otherwise they would also be serialized, etc.
            for rs in ds.resolutions:
                for tf in rs.time_frames:
                    tf.channels.clear()

        return datasets
