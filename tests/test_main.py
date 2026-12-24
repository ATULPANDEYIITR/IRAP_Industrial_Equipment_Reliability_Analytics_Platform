from irap import __version__
from irap.main import app


def test_package_version_and_asgi_app_are_exposed() -> None:
    assert __version__ == "1.0.0"
    assert app.title == "IRAP | Industrial Reliability Analytics"
    assert app.version == __version__
