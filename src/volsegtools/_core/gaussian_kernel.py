from typing import override

import numpy as np

from volsegtools._core.kernel import ConvolutionKernel


class Gaussian3DKernel(ConvolutionKernel):
    """Gaussian 3D kernel."""

    def __init__(self, size: int, sigma: float):
        self._size = size
        ax = np.linspace(-(size // 2), size // 2, size)
        xx, yy, zz = np.meshgrid(ax, ax, ax, indexing="ij")
        kernel = np.exp(-(xx**2 + yy**2 + zz**2) / (2.0 * sigma**2))
        self._kernel_lattice = kernel / np.sum(kernel)

    @property
    @override
    def size(self) -> int:
        return self._size

    @override
    def as_ndarray(self) -> np.ndarray:
        return self._kernel_lattice
