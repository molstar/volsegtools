from pathlib import Path
from typing import override

import collections
import itertools
import logging
import zipfile

import molviewspec as mvs
import pydantic

from volsegtools._core.data_kind import DataKind
from volsegtools._model import PipelineContext
from volsegtools._storage import info_from_file_path
from volsegtools._storage.common import FileNameInfo, SerializedFileInfo
from volsegtools.abc import Bundler

vst_logger = logging.getLogger("volsegtools")

# It is better to distinguish between the individual primitives with colors.
X11_COLOR_NAMES = [
    "red",
    "aqua",
    "green",
    "yellow",
    "violet",
    "wheat",
    "orange",
    "palegreen",
    "sienna",
    "olive",
    "pink",
    "ivory",
    "purple",
    "coral",
    "blue",
    "brown",
]


class FileNameInfoWithKind(pydantic.BaseModel):
    info: FileNameInfo
    kind: DataKind


class MVSXBundler(Bundler):
    """Bundler for the MVSX format."""

    DEFAULT_OPACITY = 0.5

    @override
    def bundle(
        self,
        data_paths: list[SerializedFileInfo],
        output_path: Path,
        context: PipelineContext,
    ) -> list[Path]:
        parsed_paths = [
            FileNameInfoWithKind(info=info_from_file_path(x.path), kind=x.kind)
            for x in data_paths
        ]

        data_per_resolution = collections.defaultdict(list)
        for key, group in itertools.groupby(parsed_paths, lambda x: x.info.resolution):
            data_per_resolution[key] += list(group)

        output_file_paths = []

        for resolution in data_per_resolution:
            builder = mvs.create_builder()

            data_set_id = data_per_resolution[resolution][0].info.data_set
            vst_logger.info(
                f"Bundling Data set '{data_set_id}' with resolution {resolution}"
            )

            files = []
            segmentation_idx = 0
            for item in data_per_resolution[resolution]:
                vst_logger.info(f"... Adding {item.info.file_path.resolve()}")

                match item.info.suffix:
                    case "mrc":
                        format = "map"
                    case "bcif":
                        format = "bcif"
                    case _:
                        raise RuntimeError("Unsuported data format")

                files.append(item.info.file_path.resolve())
                if not item.kind.is_mesh():
                    volume = (
                        builder.download(url=f"assets/{item.info.file_path.name}")
                        .parse(format=format)
                        .volume()
                    )
                    repr = volume.representation(
                        type="isosurface", relative_isovalue=1.5, show_wireframe=False
                    )
                    if item.kind.is_segmentation():
                        repr.color(
                            color=X11_COLOR_NAMES[segmentation_idx % len(X11_COLOR_NAMES)]
                        )
                        segmentation_idx += 1
                    else:
                        repr.color(color="white").opacity(opacity=self.DEFAULT_OPACITY)

            state = mvs.MVSJ(data=builder.get_state()).dumps()

            archive_path = output_path / Path(f"{data_set_id}_r{resolution}.mvsx")
            with zipfile.ZipFile(
                archive_path, "w", compression=zipfile.ZIP_DEFLATED
            ) as archive:
                archive.writestr("index.mvsj", state)
                archive.mkdir("assets")
                for file in files:
                    archive.write(str(file), arcname=f"assets/{file.name}")

            output_file_paths.append(archive_path)
            vst_logger.info(f"Created MVSX archive at: {archive_path.resolve()}")

        return output_file_paths
