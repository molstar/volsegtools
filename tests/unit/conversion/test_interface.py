import inspect

import pytest

import volsegtools as vst


@pytest.mark.parametrize(
    "converter",
    [
        vst.CIFConverter,
        vst.MRCConverter,
        vst.CZIConverter,
        vst.ImarisConverter,
        vst.MeshConverter,
        vst.NGFFConverter,
        vst.NiiConverter,
        vst.NumpyConverter,
        vst.SFFConverter,
        vst.TIFFConverter,
        vst.VRMLConverter,
    ],
)
def test_builtin_converters_satisfy_required_interface(converter):
    assert issubclass(converter, vst.abc.Converter)
    assert not inspect.isabstract(converter), (
        f"{converter.__name__} has unimplemented abstract members: "
        f"{', '.join(sorted(converter.__abstractmethods__))}"
    )
