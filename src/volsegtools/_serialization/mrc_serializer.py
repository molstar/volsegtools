from pathlib import Path
from typing import override

import logging

from mrcfile.utils import mode_from_dtype

import dask.array as da
import mrcfile

from volsegtools._model.pipeline_state import PipelineContext
from volsegtools._processing import DaskBackend
from volsegtools._storage import DataSet, SerializedFileInfo, create_file_name
from volsegtools.abc import Serializer

vst_logger = logging.getLogger("volsegtools")


class MRCSerializer(Serializer):
    @override
    async def serialize(
        self,
        data_set: DataSet,
        output_path: Path,
        context: PipelineContext,
    ) -> list[SerializedFileInfo]:
        output_files = []

        for channel in data_set.flat_channel_iter():
            file_name = create_file_name(channel, ".mrc")
            output_file_path = (output_path / file_name).resolve()
            vst_logger.info(f"... serialized into {output_file_path}")

            data = channel.handle.get_lattice(DaskBackend)
            data = data.transpose((2, 1, 0))

            with mrcfile.new_mmap(
                output_file_path,
                shape=data.shape,
                mrc_mode=mode_from_dtype(data.dtype),
                overwrite=True,
            ) as mrc:
                da.store(data, mrc.data, lock=False)

                mrc.set_volume()

                mrc.header.mapc = 1
                mrc.header.mapr = 2
                mrc.header.maps = 3

                mrc.header.cella.x = channel.resolution.metadata.cell_size.x
                mrc.header.cella.y = channel.resolution.metadata.cell_size.y
                mrc.header.cella.z = channel.resolution.metadata.cell_size.z

                mrc.header.nxstart = 0
                mrc.header.nystart = 0
                mrc.header.nzstart = 0

                mrc.header.origin.x = channel.resolution.origin.x
                mrc.header.origin.y = channel.resolution.origin.y
                mrc.header.origin.z = channel.resolution.origin.z

                mrc.update_header_stats()

            output_files.append(
                SerializedFileInfo(
                    path=output_file_path,
                    kind=data_set.metadata.kind,
                )
            )

        return output_files
