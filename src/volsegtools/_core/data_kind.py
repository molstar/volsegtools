from typing import Annotated

import enum

import pydantic


class DataKind(enum.IntEnum):
    """Representation of a data kind.

    During processing it is often required to know which kind of data is the
    currently processed dataset. For this reason each dataset should be
    accompanied with this value.
    """

    VOLUME = enum.auto()
    """
    The data is a simple volumetric data.
    """
    SEGMENTATION_VOLUME = enum.auto()
    """
    The data is volumetric, but it is representing a segmentation.
    """
    SEGMENTATION_MASK = enum.auto()
    """
    The data is volumetric, representing a segmentation and it is categorical.
    """
    SEGMENTATION_MESH = enum.auto()
    """
    The data is represented as a triangular mesh and it is representing a segmentation.
    """

    def is_volume(self) -> bool:
        """Checks whether the current kind is volumetric.

        Returns
        -------
        bool
            Whether current instance is volumetric.
        """
        return self.value < DataKind.SEGMENTATION_VOLUME

    def is_segmentation(self) -> bool:
        """Checks whether the current kind is a segmentation.

        Returns
        -------
        bool
            Whether current instance is a segmentation.
        """
        return self.value >= DataKind.SEGMENTATION_VOLUME

    def is_mesh(self) -> bool:
        """Check whether the current kind is a mesh.

        Returns
        -------
        bool
            Whether current instance is a mesh.
        """
        return self.value == DataKind.SEGMENTATION_MESH

    def is_labels(self) -> bool:
        """Check whether the current kind is label-based.

        Returns
        -------
        bool
            Whether current instance is label-based.
        """
        return (
            self.value == DataKind.SEGMENTATION_MASK
            or self.value == DataKind.SEGMENTATION_VOLUME
        )


SerializableDataKind = Annotated[
    DataKind,
    pydantic.PlainSerializer(
        lambda v: v.name.lower(),
        return_type=str,
    ),
]
