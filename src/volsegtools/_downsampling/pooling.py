from collections.abc import Iterator
from typing import override

import logging
import math

import dask.array as da
import numpy as np

from volsegtools._core import AxisValues
from volsegtools._downsampling.common import calculate_steps, shifted_origin_from_block
from volsegtools._model.pipeline_state import PipelineContext
from volsegtools._processing.dask_backend import DaskBackend
from volsegtools._storage.channel import Channel
from volsegtools.abc.downsampling_strategy import DownsamplingStrategy

vst_logger = logging.getLogger("volsegtools")


class PoolingDownsamplingStrategy(DownsamplingStrategy[Channel]):
    DEFAULT_BLOCK_SIZE = 2
    DEFAULT_PADDING_MODE = "reflect"

    def __init__(
        self,
        operation,
        block_size: int = DEFAULT_BLOCK_SIZE,
        padding_mode: str = DEFAULT_PADDING_MODE,
        discreet: bool = False,
    ):
        """
        'edge' padding mode is good for masks
        'reflect' padding mode is good for continuous volumes
        """
        self.operation = operation
        self.block_size = block_size
        self.padding_mode = padding_mode
        self.is_discreete = discreet

    @override
    def downsampled_origin(
        self, origin: AxisValues, voxel_size: AxisValues, level: int
    ) -> AxisValues:
        return shifted_origin_from_block(origin, voxel_size, self.factor, level)

    @property
    @override
    def factor(self) -> float:
        return float(self.block_size)

    @staticmethod
    def is_discreete_dtype(dtype: np.dtype) -> bool:
        return np.isdtype(dtype, ("bool", "integral"))

    @override
    def execute(self, data: Channel, context: PipelineContext) -> Iterator[Channel]:
        lattice = data.handle.get_lattice(DaskBackend)

        original_dtype = lattice.dtype

        axes_block_sizes = {
            0: self.block_size,
            1: self.block_size,
            2: self.block_size,
        }

        resolution = 1
        for _ in range(calculate_steps(data, context.size_threshold, self.block_size)):
            log_msg = "... downsampling '{}' for resolution number {}"
            vst_logger.info(log_msg.format(data.data_set.metadata.id, resolution))

            paddings = []
            for dim in lattice.shape:
                remainder = dim % self.block_size
                pad = self.block_size - remainder if remainder != 0 else 0
                paddings.append((0, pad))

            lattice = da.pad(lattice, pad_width=paddings, mode=self.padding_mode)
            lattice = da.coarsen(self.operation, lattice, axes_block_sizes)

            if not self.is_discreete and self.is_discreete_dtype(original_dtype):
                lattice = da.rint(lattice)
            lattice = lattice.astype(original_dtype)

            lattice = lattice.rechunk("auto")
            resolution += 1
            yield lattice


class MeanPooling(PoolingDownsamplingStrategy):
    def __init__(
        self,
        block_size: int = PoolingDownsamplingStrategy.DEFAULT_BLOCK_SIZE,
        padding_mode: str = PoolingDownsamplingStrategy.DEFAULT_PADDING_MODE,
    ):
        super().__init__(np.mean, block_size, padding_mode)


class MinPooling(PoolingDownsamplingStrategy):
    def __init__(
        self,
        block_size: int = PoolingDownsamplingStrategy.DEFAULT_BLOCK_SIZE,
        padding_mode: str = PoolingDownsamplingStrategy.DEFAULT_PADDING_MODE,
    ):
        super().__init__(np.min, block_size, padding_mode, discreet=True)

    @property
    @override
    def supports_labels(self) -> bool:
        return True


class MaxPooling(PoolingDownsamplingStrategy):
    def __init__(
        self,
        block_size: int = PoolingDownsamplingStrategy.DEFAULT_BLOCK_SIZE,
        padding_mode: str = PoolingDownsamplingStrategy.DEFAULT_PADDING_MODE,
    ):
        super().__init__(np.max, block_size, padding_mode, discreet=True)

    @property
    @override
    def supports_labels(self) -> bool:
        return True
