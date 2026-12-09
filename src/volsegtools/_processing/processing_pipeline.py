from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

import asyncio
import logging

from volsegtools._conversion.converter_map import ConverterMap
from volsegtools._core import AxisValues, Bytes, DataKind, Timer, WorkingStore
from volsegtools._downsampling import (
    Null,
    calculate_steps,
    calculate_threshold_for_resolution,
)
from volsegtools._model import (
    PipelineContext,
    PipelineStageKind,
    PipelineState,
    PipelineStateManager,
)
from volsegtools._processing import DaskBackend
from volsegtools._storage import DataSet, SerializedFileInfo
from volsegtools.abc import (
    Bundler,
    DownsamplingStrategy,
    PostConversionStep,
    PostProcessingStep,
    Serializer,
)

vst_logger = logging.getLogger("volsegtools")

T = TypeVar("T")


def _flatten[T](list_of_lists: list[list[T]]) -> list[T]:
    # Source - https://stackoverflow.com/a/952952
    return [x for xs in list_of_lists for x in xs]


# TODO: finish documentation


class ProcessingPipeline():
    """Processing pipeline for downsampling or conversion."""

    DEFAULT_SIZE_THRESHOLD = Bytes("5MiB")
    """
    Default threshold for accepting new resolution.

    Everything smaller than this limit is going to be discarted and every
    well-defined downsampling method should stop generating new resolutions.
    """

    # It is safe to ignore the B008 error here, because the Null downsampling
    # strategy does not contain any state. Thus, it is safe to share it between
    # instances.
    def __init__(
        self,
        volume_converter_map: ConverterMap | None = None,
        segmentation_converter_map: ConverterMap | None = None,
        volume_downsampler: DownsamplingStrategy | None = Null(),  # noqa: B008
        mask_downsampler: DownsamplingStrategy | None = Null(),  # noqa: B008
        segmentation_downsampler: DownsamplingStrategy | None = Null(),  # noqa: B008
        mesh_downsampler: DownsamplingStrategy | None = Null(),  # noqa: B008
        volume_serializer: Serializer | None = None,
        mask_serializer: Serializer | None = None,
        segmentation_serializer: Serializer | None = None,
        mesh_serializer: Serializer | None = None,
        post_processing_steps: list[PostProcessingStep] | None = None,
        post_conversion_steps: list[PostConversionStep] | None = None,
        bundler: Bundler | None = None,
        local_store_path: Path | None = None,
        output_dir: Path | None = None,
        keep_original: bool = False,
        resolution_target: int | None = None,
        size_threshold: Bytes = DEFAULT_SIZE_THRESHOLD,
    ):
        post_conversion_steps = post_conversion_steps or []
        post_processing_steps = post_processing_steps or []

        self._downsampler_map = {
            DataKind.VOLUME: volume_downsampler,
            DataKind.SEGMENTATION_MASK: mask_downsampler,
            DataKind.SEGMENTATION_VOLUME: segmentation_downsampler,
            DataKind.SEGMENTATION_MESH: mesh_downsampler,
        }

        self._volume_converter_map = volume_converter_map
        self._segmentation_converter_map = segmentation_converter_map

        self._output_dir = output_dir if output_dir is not None else Path()

        self._serializer_map = {
            DataKind.VOLUME: volume_serializer,
            DataKind.SEGMENTATION_MASK: mask_serializer,
            DataKind.SEGMENTATION_VOLUME: segmentation_serializer,
            DataKind.SEGMENTATION_MESH: mesh_serializer,
        }

        self.working_store = WorkingStore(local_store_path)

        self._post_processing_steps = post_processing_steps
        self._post_conversion_steps = post_conversion_steps
        self._bundler = bundler

        self._keep_original = keep_original

        self._callbacks = []

        self.state = PipelineStateManager(
            self,
            PipelineState(
                stage=PipelineStageKind.NOT_STARTED,
                msg="The pipeline has not yet started",
            ),
        )

        self._resolution_target = resolution_target
        self.context = PipelineContext(
            timer=Timer(),
            working_store=self.working_store,
            output_dir=self._output_dir,
            state=self.state,
            size_threshold=size_threshold,
        )

    @property
    def keep_original(self) -> bool:
        """Check whether original resolution should be kept.

        Returns
        -------
        bool
            Whether original resolutions should be kept.
        """
        return self._keep_original

    @staticmethod
    def pipeline_stage(kind: PipelineStageKind | str):
        """Decorator denoting a pipeline stage.

        This makes it possible to denote a method as a stage, which means that
        some common state updates are done. That is: change is logged by the
        logger, new stage added to the timer and the general state shall be
        updated.

        Parameters
        ----------
        kind
            Kind of the stage. It can be string to support stages that are not
            standardized by the enumeration.
        """

        def inner(func):
            def wrapper(self, *args, **kwargs):
                vst_logger.info(kind)
                self.context.timer.push_stage(str(kind))
                self.state.update(stage=PipelineStageKind(kind))
                return func(self, *args, **kwargs)

            return wrapper

        return inner

    def add_state_change_callback(self, cb: Callable) -> None:
        """Adds a new callback to the state observation.

        Parameters
        ----------
        cb
            Callback that should be called on each state change.
        """
        self.state.add_callback(cb)

    @property
    def started(self) -> bool:
        """Checks whether this pipeline has started

        Returns
        -------
        bool
            Whether the pipeline has started processing.
        """
        return self.state.current != PipelineStageKind.NOT_STARTED

    @property
    def done(self) -> bool:
        """Checks whether this pipeline has finished its work.

        Returns
        -------
        bool
            Whether the pipeline has finished working.
        """
        return self.state.current == PipelineStageKind.FINISHED

    def sync_process(
        self,
        volume_files: list[Path] | None = None,
        segmentation_files: list[Path] | None = None,
        metadata_files: list[Path] | None = None,
        annotation_files: list[Path] | None = None,
    ) -> list[Path]:
        """Processes given data in synchronous manner.

        Not everything has to be asynchronnous, so this is a convenience
        wrapper.

        For description of parameters see:
        :meth:`~volsegtools.ProcessingPipeline.process`.

        """
        return asyncio.run(
            self.process(
                volume_files or [],
                segmentation_files or [],
                metadata_files or [],
                annotation_files or [],
            ),
        )

    async def process(
        self,
        volume_files: list[Path] | None = None,
        segmentation_files: list[Path] | None = None,
        metadata_files: list[Path] | None = None,
        annotation_files: list[Path] | None = None,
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
        volumes, segmentations, metadata, annotations = (
            await self.convert_volumes(volume_files or []),
            await self.convert_segmentations(segmentation_files or []),
            await self.collect_metadata(metadata_files or []),
            await self.collect_annotation(annotation_files or []),
        )

        datasets = await self.apply_post_conversion_steps(
            volumes,
            segmentations,
            metadata,
            annotations,
        )

        datasets = [await self.downsample(ds) for ds in datasets]
        datasets = await self.apply_post_processing_steps(datasets)

        if not self.keep_original:
            for dataset in datasets:
                if len(dataset.resolutions) <= 1:
                    vst_logger.warning("No more resolutions produced, stopping")
                    return []
                dataset.resolutions = dataset.resolutions[1:]

        serialized_files = _flatten([await self.serialize(ds) for ds in datasets])
        output_files = await self.bundle(serialized_files)
        return [file.resolve() for file in output_files]

    @pipeline_stage("Volume Conversion")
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
        if len(paths) == 0:
            return []

        volumes = []

        if self._volume_converter_map is None:
            raise RuntimeError("No volume converter map was set!")

        if self._volume_converter_map.is_empty():
            raise RuntimeError("There are no valid volume converters!")

        for path in paths:
            converter = self._volume_converter_map["".join(path.suffixes)]
            self.state.update(msg=f"Converting '{path}'")
            volumes += await converter.convert_volume(path, self.context)
            self.context.timer.push_event(f"Finished converting {path}")

        return volumes

    @pipeline_stage("Segmentation Conversion")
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
        if len(paths) == 0:
            return []

        segmentations = []

        if self._segmentation_converter_map is None:
            raise RuntimeError("No volume converter map was set!")

        if self._segmentation_converter_map.is_empty():
            raise RuntimeError("There are no segmentation converters!")

        for path in paths:
            converter = self._segmentation_converter_map["".join(path.suffixes)]
            self.state.update(msg=f"Converting '{path}'")
            segmentations += await converter.convert_segmentation(path, self.context)

        return segmentations

    @pipeline_stage("Metadata Collection")
    async def collect_metadata(self, paths: list[Path]):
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
        if len(paths) == 0:
            return []

        return []

    @pipeline_stage("Annotation Collection")
    async def collect_annotation(self, paths: list[Path]):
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
        if len(paths) == 0:
            return []

        return []

    @pipeline_stage("Post-Conversion Steps")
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
        datasets = []
        for step in self._post_conversion_steps:
            vst_logger.info(f"... using the '{type(step).__name__}' post-conversion step")
            datasets += await step(
                volumes, segmentations, metadata, annotations, self.context
            )

        # No step was applied.
        if datasets == []:
            return volumes + segmentations

        return datasets

    @pipeline_stage("Downsampling")
    async def downsample(self, dataset: DataSet) -> DataSet:
        """Downsamples given data.

        This function creates a hierarchical resolution pyramid by adding lower
        resolutions to the given dataset.

        If the input dataset contains labels and chosen downsampler does not
        support labels processing a warning will be issued.

        Parameters
        ----------
        data_set
            Dataset in the original resolution.

        Returns
        -------
        list[DataSet]
            List of datasets, each in different resolution.
        """
        downsampler = self._downsampler_map.get(dataset.metadata.kind)

        vst_logger.info(f"... dataset: '{dataset.metadata.id}'")

        if downsampler is None:
            msg = f"There is no downsampler for '{dataset.metadata.kind}'."
            vst_logger.error(msg)
            raise RuntimeError(msg)

        if dataset.metadata.kind.is_labels() and not downsampler.supports_labels:
            vst_logger.warning(
                "Chosen downsampling method does not support labels! "
                "The data might not be valid after the downsampling."
            )

        vst_logger.info(
            f"... using the '{type(downsampler).__name__}' downsampling method"
        )

        self.state.update(msg=f"Downsampling '{dataset.metadata.id}'")

        msg = "Finished downsampling '{}' of ch{} with r{}"

        # The original resolution is not calculated to the total amount.
        current_levels = len(dataset.resolutions) - 1

        if (
            self._resolution_target is not None
            and self._resolution_target > current_levels
        ):
            self.context.size_threshold = calculate_threshold_for_resolution(
                next(dataset.flat_channel_iter()),
                self._resolution_target,
            )

        levels = calculate_steps(
            next(dataset.flat_channel_iter()),
            self.context.size_threshold,
        )
        if levels <= current_levels:
            id = dataset.metadata.id
            vst_logger.warning(
                f"Dataset '{id}' already contains {levels} resolution levels."
            )
            return dataset

        lowest_resolution = dataset.resolutions[-1]
        ref_cell_size = lowest_resolution.metadata.cell_size
        ref_shape = lowest_resolution.metadata.lattice_shape

        # TODO: add handling of mesh data
        for channel in lowest_resolution.flat_channel_iter():
            frame = channel.time_frame
            for idx, downsampled_data in enumerate(
                downsampler.execute(channel, self.context),
                start=lowest_resolution.metadata.id + 1,
            ):
                vst_logger.info(
                    "... downsampled channel %s to %s. resolution",
                    channel.metadata.id,
                    idx,
                )
                lattice_shape = AxisValues(*downsampled_data.shape)

                resolution, is_new = dataset.get_resolution(idx)
                if is_new:
                    step = downsampler.factor ** (idx - lowest_resolution.metadata.id)
                    resolution.metadata.cell_size = AxisValues(
                        ref_cell_size.x * (lattice_shape.x * step / ref_shape.x),
                        ref_cell_size.y * (lattice_shape.y * step / ref_shape.y),
                        ref_cell_size.z * (lattice_shape.z * step / ref_shape.z),
                    )
                    resolution.metadata.lattice_shape = lattice_shape
                    resolution.metadata.origin = downsampler.downsampled_origin(
                        lowest_resolution.origin,
                        lowest_resolution.metadata.voxel_size,
                        idx - lowest_resolution.metadata.id,
                    )

                frame, _ = resolution.get_time_frame(frame.metadata.id)
                new_channel = frame.add_channel(channel.metadata.id)

                new_channel.set_data(downsampled_data, DaskBackend)
                self.context.timer.push_event(
                    msg.format(
                        dataset.metadata.id, channel.metadata.id, resolution.metadata.id
                    )
                )

        vst_logger.info(
            f"... number of new resolution levels: {len(dataset.resolutions) - 1}"
        )

        return dataset

    @pipeline_stage("Post-Processing Steps")
    async def apply_post_processing_steps(self, datasets: list[DataSet]) -> list[DataSet]:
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
        # we are creating this variable so that we are not overriding the input
        # dataset variable. And we need it because we are applying changes
        # incrementally in the loop.
        processed_data = datasets
        for step in self._post_processing_steps:
            vst_logger.info(f"... using the '{type(step).__name__}' post-processing step")
            processed_data = await step.execute(processed_data, self.context)
        return processed_data

    @pipeline_stage("Serialization")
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
        kind = dataset.metadata.kind

        serializer = self._serializer_map[kind]
        if serializer is None:
            raise RuntimeError(f"Could not find serializer for '{kind}'")

        vst_logger.info(f"... dataset: '{dataset.metadata.id}'")

        return await serializer.serialize(
            dataset,
            self._output_dir,
            self.context,
        )

    @pipeline_stage("Bundling")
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
        if self._bundler is None:
            return [f.path for f in files]
        return self._bundler.bundle(files, self._output_dir, self.context)
