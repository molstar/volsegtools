from pathlib import Path
from typing import Any, Protocol

from volsegtools._storage import DataSet, SerializedFileInfo


class ProcessingPipeline(Protocol):
    """Processes given dataset."""

    async def convert_volumes(self, paths: list[Path]) -> list[DataSet]:
        """Converts list of volume files into a list of datasets.

        Parameters
        ----------
        paths
            List of paths to files containing volumetric data.

        Returns
        -------
        list[DataSet]
            List of datasets containing volumetric data.
        """
        ...

    async def convert_segmentations(self, paths: list[Path]) -> list[DataSet]:
        """Converts list of segmentation files into a list of datasets.

        Parameters
        ----------
        paths
            List of paths to files containing segmentations.

        Returns
        -------
        list[DataSet]
            List of datasets containing segmentation data.
        """
        ...

    async def collect_metadata(self, paths: list[Path]) -> list[Any]:
        """Collects metadata from a list of files.

        It is expected that the metadata is then going to be incorporated to
        datasets gotten from other files in the post-conversion step.

        Parameters
        ----------
        paths
            List of paths to files containing metadata.

        Returns
        -------
        list[Any]
            List of any data that should be passed to post-conversion step.
        """
        ...

    async def collect_annotation(self, paths: list[Path]) -> list[Any]:
        """Collects annotations from collection of files.

        It is expected that the annotations are then going to be incorporated
        to datasets gotten from other files in the post-conversion step.

        Parameters
        ----------
        paths
            List of paths to files containing annotations.

        Returns
        -------
        list[Any]
            List of any data that should be passed to post-conversion step.

        """
        ...

    async def apply_post_conversion_steps(
        self,
        volumes: list[DataSet],
        segmentations: list[DataSet],
        metadata: list[Any],
        annotations: list[Any],
    ) -> list[DataSet]:
        """Does some processing of the converted data.

        Some downsampling algorithms might need some additional processing or
        data collection. There also could be some formats that store metadata
        externally in some other data or serialization format.

        For these cases it is possible to do additional processing steps.

        Parameters
        ----------
        volumes
            List of datasets containing volumetric data.
        segmentations
            List of datasets containing segmentations.
        metadata
            List of arbitrary data containing metadata.
        annotations
            List of arbitrary data containing annotations.
        """
        ...

    async def downsample(self, dataset: DataSet) -> DataSet:
        """Downsamples given data.

        This function creates a hierarchical resolution pyramid by adding lower
        resolutions to the given dataset.

        Parameters
        ----------
        data_set
            Dataset in the original resolution.

        Returns
        -------
        list[DataSet]
            List of datasets, each in different resolution.
        """
        ...

    async def apply_post_processing_steps(
        self,
        datasets: list[DataSet],
    ) -> list[DataSet]:
        """Applies post processing steps on the downsampled data.

        Some downsampling methods are known to produce some artifacts that can
        be mitigated by additional processing steps. For these cases it is
        possible to use this method.

        Parameters
        ----------
        data_set
            List of original datasets.

        Returns
        -------
        list[Any]
            List of processed datasets.
        """
        ...

    # TODO: Path is not enough, we need some additional information further in
    # the pipeline. Attach some metadata to the path.
    async def serialize(self, dataset: DataSet) -> list[SerializedFileInfo]:
        """Serializes given data into files.

        There should be a serializer for each data kind that should be used for
        serialization of said kind.

        Parameters
        ----------
        data_set
            Dataset that should be serialized.

        Returns
        -------
        list[Path]
            List of paths to the serialized files.
        """
        ...

    async def bundle(self, files: list[SerializedFileInfo]) -> list[Path]:
        """Bundles serialized files into some kind of archive.

        Parameters
        ----------
        files
            List of paths to serialized files.

        Returns
        -------
        list[Path]
            List of bundled files.

        """
        ...

    async def process(
        self,
        volume_files: list[Path],
        segmentation_files: list[Path],
        metadata_files: list[Path],
        annotation_files: list[Path],
    ) -> list[Path]:
        """Processes given data using this processing pipeline.

        Parameters
        ----------
        volumes
            List of paths to files containing volumetric data.
        segmentations
            List of paths to files containing segmentations.
        metadata
            List of paths to files containing metadata.
        annotations
            List of paths to files containing annotations.

        Returns
        -------
        list[Path]
            List of resulting files, both serialized and bundled into some
            archive.
        """
        ...

    def sync_process(
        self,
        volume_files: list[Path],
        segmentation_files: list[Path] | None = None,
        metadata_files: list[Path] | None = None,
        annotation_files: list[Path] | None = None,
    ) -> list[Path]:
        """Processes given data in synchronous manner.

        Not everything has to be asynchronnous, so this is a convenience
        wrapper.

        For description of parameters see:
        :meth:`~volsegtools.abc.ProcessingPipeline.process`.

        """
        ...
