"""Checks that the scaffold's layer packages exist and import."""

import importlib

import pytest

import aexapp


@pytest.mark.parametrize("name", ["datasource", "repository", "ui"])
def test_layer_packages_import(name):
    """Import each layer package under ``aexapp``.

    :param name: Subpackage name, one of datasource, repository or ui.
    """
    importlib.import_module(f"aexapp.{name}")


def test_version():
    """Expose a non-empty ``aexapp.__version__``."""
    assert aexapp.__version__
