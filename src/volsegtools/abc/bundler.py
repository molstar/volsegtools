from pathlib import Path
from typing import Protocol

from volsegtools._model import PipelineContext
from volsegtools._storage.common import SerializedFileInfo


class Bundler(Protocol):
    """Bundles a collection of data sets into an another artifact.

    For some formats and workflows it might be beneficial to return mutliple
    artifacts, not just one.
    """

    def bundle(
        self,
        data_paths: list[SerializedFileInfo],
        output_path: Path,
        context: PipelineContext,
    ) -> list[Path]:
        """Bundles provided files into an another artifact.

        Parameters
        ----------
        data_paths
            List of files that should be bundled together.
        output_path
            Path to which should the result be stored.

        Returns
        -------
        List[Path]
            List of resulting artifacts.
        """
        ...
