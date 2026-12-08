from __future__ import annotations

from typing import TYPE_CHECKING

from volsegtools._model import TimeFrameMetadata
from volsegtools._storage.channel import Channel
from volsegtools._storage.mesh import Mesh

if TYPE_CHECKING:
    from volsegtools._storage.data_set import DataSet
    from volsegtools._storage.resolution import Resolution


class TimeFrame:
    def __init__(self, parent: Resolution, id):
        self.parent = parent
        self.channels = []
        self.meshes = []
        self.metadata = TimeFrameMetadata(id=id)

    @property
    def resolution(self) -> Resolution:
        """Resolution associated with this time frame."""
        return self.parent

    @property
    def data_set(self) -> DataSet:
        """Dataset associated with this time frame."""
        return self.parent.data_set

    @property
    def zarr_path(self):
        """Zarr path to this time frame."""
        return self.resolution.zarr_path / f"time_frame_{self.metadata.id}"

    def add_channel(self, id: int | None = None) -> Channel:
        """Add a new channel to this time frame.

        Parameters
        ----------
        id
            Either it is the desired id of the channel, or you do not have to
            provide any and then the time frame is going to assign its own.

        Raises
        ------
        RuntimeError
            If channel with the same id is already present.

        Returns
        -------
        Channel
            New channel associated with this time frame.
        """
        if id is None:
            id = len(self.channels)

        if any(x.metadata.id == id for x in self.channels):
            raise RuntimeError(
                f"Channel '{id}' is already present in time frame '{self.metadata.id}"
            )

        self.channels.append(Channel(self, id))
        return self.channels[-1]

    def add_mesh(self, id: int | None = None) -> Mesh:
        """Add a new mesh to this time frame.

        Parameters
        ----------
        id
            Either it is the desired id of the mesh, or you do not have to
            provide any and then the time frame is going to assign its own.

        Raises
        ------
        RuntimeError
            If mesh with the same id is already present.

        Returns
        -------
        Mesh
            New mesh associated with this time frame.
        """
        if id is None:
            id = len(self.meshes)

        if any(x.metadata.id == id for x in self.meshes):
            raise RuntimeError(
                f"Mesh '{id}' is already present in time frame '{self.metadata.id}"
            )

        self.meshes.append(Mesh(self, id))
        return self.meshes[-1]

    def __iter__(self):
        yield from self.channels

    def __str__(self):
        return f"TimeFrame({self.metadata}, {self.channels}, {self.meshes})"

    def __repr__(self):
        return self.__str__()
