from collections.abc import Iterator
from typing import TypeVar

import abc

import trimesh

from volsegtools._core import AxisValues
from volsegtools._model import PipelineContext
from volsegtools._storage import Channel

DataType = Channel | trimesh.Trimesh
TData = TypeVar("TData", bound=DataType)


class DownsamplingStrategy[TData](abc.ABC):
    """Downsamples given data."""

    def downsampled_origin(
        self, origin: AxisValues, voxel_size: AxisValues, level: int
    ) -> AxisValues:
        """Calculate new origin of the downsampled dataset.

        It is required to reimplement only for some methods. Namely for methods
        that are based on some kind of calculation that needs the kernel to be
        aligned with correct cells.

        Parameters
        ----------
        origin
            Original origin.
        voxel_size
            Original voxel size.
        level
            Current downsampling level.
        Returns
        -------
        AxisValues
            Origin that is adjusted for given downsampled method.

        """
        return origin

    @property
    @abc.abstractmethod
    def factor(self) -> float:
        """Denotes how much is the lattice reduced in each direction."""
        ...

    @property
    def supports_labels(self) -> bool:
        """Denotes whether this strategy supports labels processing.

        Basically, it does not introduce any news values except the ones
        already present in the data.
        """
        return False

    @abc.abstractmethod
    def execute(
        self,
        data: TData,
        context: PipelineContext,
    ) -> Iterator[TData]:
        """Executes give downsampling strategy on given data.

        It shall be implemented as a generator, where each yield represents
        one smaller resolution of the given data.

        Parameters
        ----------
        data
            Data that shall be downsampled by the algorithm implemented by
            the strategy. Some strategies might work with meshes and not
            channels.

        Raises
        ------
        TypeError
            If the given data is not of supported type.

        Yields
        ------
        Union[trimesh.Trimesh, Channel]
            Downsampled version of the data.
        """
        ...
