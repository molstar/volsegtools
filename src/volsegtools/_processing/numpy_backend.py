from typing import Any, override

import numpy as np
import numpy.typing as npt
import zarr

from volsegtools._model.metadata import DescriptiveStatistics
from volsegtools.abc import ComputationBackend
from volsegtools.typing import ZarrObject


class NumPyBackend(ComputationBackend[npt.NDArray]):
    DEFAULT_CHUNKS = (256, 256, 256)

    @staticmethod
    @override
    def get_name() -> str:
        return "numpy"

    @staticmethod
    @override
    def load_from_zarr(zarr_object: ZarrObject) -> Any:
        if isinstance(zarr_object, zarr.Group):
            raise RuntimeError("Cannot load dask array from group")
        return zarr_object[...]

    @staticmethod
    @override
    def calculate_statistics(array: npt.NDArray) -> DescriptiveStatistics:
        return DescriptiveStatistics(
            mean=np.mean(array),
            std=np.std(array),
            max=np.max(array),
            min=np.min(array),
        )

    @staticmethod
    @override
    def store_to_zarr(array, target_zarr: ZarrObject) -> None:
        if isinstance(target_zarr, zarr.Group):
            raise RuntimeError("Cannot store dask array to group")
        target_zarr[:] = array[:]
