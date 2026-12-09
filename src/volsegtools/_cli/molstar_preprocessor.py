# ruff: noqa: B008

from pathlib import Path
from typing import Annotated

import enum
import itertools
import logging
import shutil
import sys

import rich
import rich.console
import rich.logging
import typer

from volsegtools._core.data_kind import DataKind

import volsegtools as vst

vst_logger = logging.getLogger("volsegtools")

app = typer.Typer()


class DownsamplignAlgorithmKind(enum.StrEnum):
    NEAREST_NEIGHBOR = "nearest"
    MAX = "max"
    MIN = "min"
    AVG = "avg"
    MEAN = "mean"
    TRILINEAR = "trilinear"
    TRICUBIC = "tricubic"
    TRIQUINTIC = "triquintic"
    TRIQUINTIC_NO_SMOOTH = "triquintic_no_smooth"
    SMOOTHING = "smoothing"
    STRIDED_SMOOTHING = "strided_smoothing"
    SEPARATED_SMOOTHING = "separated_smoothing"
    NULL = "null"


class BundlingKind(enum.StrEnum):
    NULL = "null"
    MVXS = "mvsx"
    RESOLUTION_ZIP = "resolution_zip"
    ZIP = "zip"


class ErrorFunctionKind(enum.StrEnum):
    MSE = "mse"
    MAE = "mae"
    RMSE = "rmse"
    PSNR = "psnr"
    SSIM = "ssim"
    VFM = "vfm"
    HFEN = "hfen"


def get_error_function(kind: ErrorFunctionKind):
    match kind:
        case ErrorFunctionKind.MSE:
            return vst.MSE()
        case ErrorFunctionKind.MAE:
            return vst.MAE()
        case ErrorFunctionKind.RMSE:
            return vst.RMSE()
        case ErrorFunctionKind.SSIM:
            return vst.SSIM()
        case ErrorFunctionKind.VFM:
            return vst.VFM()
        case ErrorFunctionKind.HFEN:
            return vst.HFEN()
        case ErrorFunctionKind.PSNR:
            return vst.PSNR()
        case _:
            raise RuntimeError("Unknown kind encountered")


class SerializerKind(enum.StrEnum):
    BCIF = "bcif"
    MRC = "mrc"
    OBJ = "obj"
    PLY = "ply"
    STL = "stl"


def get_serializer(kind: SerializerKind):
    match kind:
        case SerializerKind.BCIF:
            return vst.BCIFSerializer()
        case SerializerKind.MRC:
            return vst.MRCSerializer()
        case SerializerKind.OBJ:
            return vst.OBJSerializer()
        case SerializerKind.PLY:
            return vst.PLYSerializer()
        case SerializerKind.STL:
            return vst.STLSerializer()
        case _:
            raise RuntimeError("Unknown kind encountered")


def get_downsampling_strategy(kind: DownsamplignAlgorithmKind):
    match kind:
        case DownsamplignAlgorithmKind.NEAREST_NEIGHBOR:
            return vst.NearestNeighbor()
        case DownsamplignAlgorithmKind.MAX:
            return vst.MaxPooling()
        case DownsamplignAlgorithmKind.MIN:
            return vst.MinPooling()
        case DownsamplignAlgorithmKind.AVG | DownsamplignAlgorithmKind.MEAN:
            return vst.MeanPooling()
        case DownsamplignAlgorithmKind.TRILINEAR:
            return vst.TrilinearInterpolation()
        case DownsamplignAlgorithmKind.TRICUBIC:
            return vst.TricubicInterpolation()
        case DownsamplignAlgorithmKind.TRIQUINTIC:
            return vst.TriquinticInterpolation()
        case DownsamplignAlgorithmKind.TRIQUINTIC_NO_SMOOTH:
            return vst.TriquinticInterpolation()
        case DownsamplignAlgorithmKind.SMOOTHING:
            return vst.Smoothing()
        case DownsamplignAlgorithmKind.STRIDED_SMOOTHING:
            return vst.StridedSmoothing(vst.Gaussian3DKernel(5, 1))
        case DownsamplignAlgorithmKind.SEPARATED_SMOOTHING:
            return vst.SeparatedSmoothing(5, 1)
        case DownsamplignAlgorithmKind.NULL:
            return vst.Null()
        case _:
            return vst.Null()


class CommandGroup(enum.StrEnum):
    DEFAULT = "Default"
    BENCHMARK_AND_DEBUG = "Benchmarking & Debugging"


def report_error(msg: str):
    vst_logger.error(msg)
    print(f"Error: {msg}", file=sys.stderr)


@app.command(deprecated=True)
def run(
    volume_source: Annotated[
        list[Path] | None,
        typer.Option(
            "--volume-source",
            "--vs",
            help="Specifies a path to volumetric data.",
        ),
    ] = None,
    segmentation_source: Annotated[
        list[Path] | None,
        typer.Option(
            "--segmentation-source",
            "--ss",
            help="Specifies a path to segmentation data.",
        ),
    ] = None,
    verbose: Annotated[
        int,
        typer.Option(
            "--verbose",
            "-v",
            help="Verbose logging.",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
            count=True,
        ),
    ] = 0,
    store_path: Annotated[
        Path | None,
        typer.Option(
            help="Path to a directory used as temporary storage",
            file_okay=False,
        ),
    ] = None,
    output_path: Annotated[
        Path,
        typer.Option(
            help="Path to store outputs.",
            file_okay=False,
        ),
    ] = Path.cwd() / "volsegtools_workdir",
    rm_tmp: Annotated[
        bool,
        typer.Option(help="Remove temporal Zarr store created during downsampling."),
    ] = False,
    overwrite_tmp: Annotated[
        bool, typer.Option(help="Overwrite temporal Zarr store if present.")
    ] = False,
    error_func: Annotated[
        list[ErrorFunctionKind] | None,
        typer.Option(
            help="Which error functions shall be used for evaluation",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
            case_sensitive=False,
        ),
    ] = None,
    eval_size: Annotated[
        bool,
        typer.Option(
            help="Report size measurements",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
        ),
    ] = False,
    size_report_path: Annotated[
        Path | None,
        typer.Option(
            help="Where should we store size report",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
        ),
    ] = None,
    show_time: Annotated[
        bool,
        typer.Option(
            help="Report time measurements",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
        ),
    ] = False,
    time_report_path: Annotated[
        Path | None,
        typer.Option(
            help="Where should we store time report",
            rich_help_panel=CommandGroup.BENCHMARK_AND_DEBUG,
        ),
    ] = None,
    strategy: Annotated[
        DownsamplignAlgorithmKind,
        typer.Option(
            "--strategy",
            "-s",
            help="Name of downsampling strategy",
            metavar="METHOD",
            case_sensitive=False,
        ),
    ] = DownsamplignAlgorithmKind.NULL,
    list_strategies: Annotated[
        bool,
        typer.Option(
            help="List available downsampling strategies and exit.",
        ),
    ] = False,
    keep_original: Annotated[
        bool,
        typer.Option(
            help="Keep original resolution and include it in the results",
        ),
    ] = False,
    volume_serializer: Annotated[
        SerializerKind,
        typer.Option(
            help="Serializer for the volumes.",
            metavar="SERIALIZER",
        ),
    ] = SerializerKind.MRC,
    segmentation_volume_serializer: Annotated[
        SerializerKind,
        typer.Option(
            help="Serializer for the segmentation volumes.",
            metavar="SERIALIZER",
        ),
    ] = SerializerKind.MRC,
    segmentation_mask_serializer: Annotated[
        SerializerKind,
        typer.Option(
            help="Serializer for the segmentation masks.",
            metavar="SERIALIZER",
        ),
    ] = SerializerKind.MRC,
    segmentation_mesh_serializer: Annotated[
        SerializerKind,
        typer.Option(
            help="Serializer for the segmentation meshes.",
            metavar="SERIALIZER",
        ),
    ] = SerializerKind.PLY,
    bundling_approach: Annotated[
        BundlingKind,
        typer.Option(
            "--bundle",
            "-b",
            help="Type of bundling.",
            case_sensitive=False,
        ),
    ] = BundlingKind.NULL,
    size_limit: Annotated[
        vst.Bytes,
        typer.Option(
            "--size-limit",
            "-l",
            metavar="SIZE",
            parser=vst.Bytes.parse,
            help="Lower limit for keeping resolutions in bytes.",
            case_sensitive=False,
        ),
    ] = vst.Bytes("5MiB"),
) -> None:
    if segmentation_source is None:
        segmentation_source = []
    if volume_source is None:
        volume_source = []
    for file_path in itertools.chain(volume_source, segmentation_source):
        if not file_path.exists():
            vst_logger.error(f"The file: {file_path} does not exists")
            raise typer.Exit()

    if list_strategies:
        for idx, strategy in enumerate(DownsamplignAlgorithmKind):
            print(f"{idx}: {strategy}")
        raise typer.Exit()

    if not output_path.exists():
        output_path.mkdir(parents=True, exist_ok=True)

    console = rich.console.Console()

    vst.logger.addHandler(rich.logging.RichHandler(console=console, show_time=False))
    if verbose == 1:
        vst.logger.setLevel(level=logging.INFO)
    elif verbose > 1:
        vst.logger.setLevel(level=logging.DEBUG)

    if overwrite_tmp and store_path and store_path.exists():
        shutil.rmtree(store_path)

    vst.logger.info(
        f"Lower size limit for downsampling: {size_limit} bytes"
        f" ({size_limit / 1024} KiB"
        f" / {size_limit / 1024**2} MiB)"
    )

    builder = vst.create_builder()
    (
        builder.add_volume_converter(vst.MRCConverter())
        .add_volume_converter(vst.TIFFConverter())
        .add_volume_converter(vst.NGFFConverter())
        .add_volume_converter(vst.ImarisConverter())
        .add_volume_converter(vst.CIFConverter())
        .add_volume_converter(vst.CZIConverter())
        .add_volume_converter(vst.NumpyConverter())
        .add_segmentation_converter(vst.MeshConverter())
        .add_segmentation_converter(vst.NiiConverter())
        .add_segmentation_converter(vst.MRCConverter())
        .add_segmentation_converter(vst.SFFConverter())
        .add_segmentation_converter(vst.VRMLConverter())
        .add_segmentation_converter(vst.CIFConverter())
        .add_segmentation_converter(vst.CZIConverter())
        .set_downsampling_strategy(get_downsampling_strategy(strategy))
        .set_serializer(get_serializer(volume_serializer), DataKind.VOLUME)
        .set_serializer(
            get_serializer(segmentation_mask_serializer), DataKind.SEGMENTATION_MASK
        )
        .set_serializer(
            get_serializer(segmentation_volume_serializer), DataKind.SEGMENTATION_VOLUME
        )
        .set_serializer(
            get_serializer(segmentation_mesh_serializer), DataKind.SEGMENTATION_MESH
        )
        .set_output_dir(output_path)
        .keep_original(keep_original)
        .set_downsampling_size_threshold(size_limit)
    )

    if store_path:
        builder.set_local_store_path(store_path)

    match bundling_approach:
        case BundlingKind.MVXS:
            builder.set_bundler(vst.MVSXBundler())
        case BundlingKind.RESOLUTION_ZIP:
            builder.set_bundler(vst.ResolutionZipBundler())
        case BundlingKind.ZIP:
            builder.set_bundler(vst.ZipBundler())

    vst_logger.info(f"Setting bundler to: '{bundling_approach}'")

    if strategy == DownsamplignAlgorithmKind.TRIQUINTIC:
        builder.add_post_process_step(vst.SmoothingStep())

    # TODO: make strategy part of data set metadata

    if eval_size:
        if size_report_path is not None:
            reporter = vst.JSONSizeReporter(size_report_path)
        else:
            reporter = vst.ConsoleSizeReporter()
        builder.add_post_process_step(
            vst.SizeEvaluationStep(
                reporter,
                label=f"{strategy}",
            )
        )

    if error_func is not None:
        builder.add_post_process_step(
            vst.ErrorEvaluationStep(
                [get_error_function(fn) for fn in error_func],
                reporter=vst.ConsoleErrorReporter(),
                label=f"{strategy}",
            )
        )

    pipeline: vst.ProcessingPipeline = builder.build()

    with console.status("Processing...") as status:

        def update_status(state):
            status.update(f"Processing... {state.stage} ")

        try:
            pipeline.add_state_change_callback(update_status)
            pipeline.sync_process(
                volume_files=volume_source,
                segmentation_files=segmentation_source,
            )

            pipeline.context.timer.pop_stage()
        except vst.UnsupportedCompressionError as err:
            report_error(str(err))
        finally:
            if rm_tmp and store_path and store_path.exists():
                shutil.rmtree(store_path)

    if show_time:
        pipeline.context.timer.print_report(vst.ConsoleTimerReporter())
    if time_report_path:
        pipeline.context.timer.print_report(
            vst.JSONTimerReporter(
                output_path=time_report_path,
                label=volume_source[0].stem,
                method=str(strategy),
            )
        )


if __name__ == "__main__":
    app()
    typer.Exit(code=0)
