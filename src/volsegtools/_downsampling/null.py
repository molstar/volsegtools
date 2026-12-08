from collections.abc import Iterator
from typing import override

import logging

from volsegtools._model.pipeline_state import PipelineContext
from volsegtools.abc import DownsamplingStrategy, TData

vst_logger = logging.getLogger("volsegtools")


class Null(DownsamplingStrategy[TData]):
    @property
    @override
    def factor(self) -> float:
        return 0

    @override
    def execute(self, data: TData, context: PipelineContext) -> Iterator[TData]:
        yield from []
