from typing import override

import dask.array as da
import zarr

from volsegtools._model.metadata import DescriptiveStatistics
from volsegtools.abc import ComputationBackend
from volsegtools.typing import ZarrObject


class DaskBackend(ComputationBackend[da.Array]):
    """Computation backend based on the dask library.

    This backend should be used if there is an access to (even multiple)
    multi-core CPU. As it is balancing the load between them leveraging modern
    approaches in the parallel programming.
    """

    DEFAULT_CHUNKS = (256, 256, 256)
    """Default chunks used for working with the data using Dask.

    It should be some reasonable size that should be around ~2MiB according
    to the documentation.
    """

    @staticmethod
    @override
    def get_name() -> str:
        return "dask"

    @staticmethod
    @override
    def load_from_zarr(zarr_object: ZarrObject) -> da.Array:
        if isinstance(zarr_object, zarr.Group):
            raise RuntimeError("Cannot load dask array from group")
        return da.from_zarr(
            url=zarr_object,
            chunks=DaskBackend.DEFAULT_CHUNKS,
        )

    @staticmethod
    @override
    def calculate_statistics(array: da.Array) -> DescriptiveStatistics:
        array = da.from_zarr(array)
        stats = da.compute(
            da.mean(array),
            da.std(array),
            da.max(array),
            da.min(array),
        )

        return DescriptiveStatistics(*stats)

    @staticmethod
    @override
    def store_to_zarr(array: da.Array, target_zarr: ZarrObject) -> None:
        if isinstance(target_zarr, zarr.Group):
            raise RuntimeError("Cannot store dask array to group")

        if hasattr(target_zarr, "shards") and target_zarr.shards is not None:
            target_chunks = target_zarr.shards
        else:
            target_chunks = target_zarr.chunks

        aligned_dask = array.rechunk(target_chunks)

        da.store(
            aligned_dask,
            target_zarr,
            overwrite=True,
            lock=False,
            compute=True,
        )
