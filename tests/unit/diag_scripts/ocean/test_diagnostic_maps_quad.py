"""Tests for the ocean quadmap diagnostic."""

import pytest
from iris.cube import Cube

from esmvaltool.diag_scripts.ocean import diagnostic_maps_quad


@pytest.mark.parametrize(
    "exp_label, ctl_label",
    [
        ("My experiment", "My reference"),
        ("UKESM1-0-LL", "HadGEM3-GC31-LL"),
    ],
)
def test_create_plotting_data(exp_label, ctl_label):
    """Test difference calculations and plot labels."""
    experiment = Cube(
        [10.0],
        long_name="Sea Surface Temperature",
        units="K",
        attributes={
            "source_id": "UKESM1-0-LL",
            "plot_label": exp_label,
        },
    )
    control = Cube(
        [8.0],
        long_name="Sea Surface Temperature",
        units="K",
        attributes={
            "source_id": "HadGEM3-GC31-LL",
            "plot_label": ctl_label,
        },
    )
    observation = Cube(
        [7.0],
        long_name="Sea Surface Temperature",
        units="K",
        attributes={"short_name": "woa18"},
    )

    exp, exp_ctr, ctr_obs, exp_obs = diagnostic_maps_quad.create_plotting_data(
        control, experiment, observation
    )

    assert exp.attributes["plot_label"] == exp_label
    assert exp_ctr.attributes["plot_label"] == (
        f"{exp_label} minus {ctl_label}"
    )
    assert ctr_obs.attributes["plot_label"] == (f"{ctl_label} minus woa18")
    assert exp_obs.attributes["plot_label"] == (f"{exp_label} minus woa18")

    assert experiment.attributes["source_id"] == "UKESM1-0-LL"
    assert control.attributes["source_id"] == "HadGEM3-GC31-LL"

    assert exp.data.item() == 10.0
    assert exp_ctr.data.item() == 2.0
    assert ctr_obs.data.item() == 1.0
    assert exp_obs.data.item() == 3.0


@pytest.mark.parametrize(
    "use_alias",
    [True, False],
)
def test_load_data_plot_labels(monkeypatch, use_alias):
    """Test alias retrieval and source ID fallback."""
    experiment = Cube(
        [10.0],
        attributes={"source_id": "UKESM1-0-LL"},
    )
    control = Cube(
        [8.0],
        attributes={"source_id": "HadGEM3-GC31-LL"},
    )
    observation = Cube(
        [7.0],
        attributes={"short_name": "woa18"},
    )

    input_files = {
        "experiment.nc": {"short_name": "tos"},
        "control.nc": {"short_name": "tos"},
        "observation.nc": {"short_name": "tos"},
    }

    if use_alias:
        input_files["experiment.nc"]["alias"] = "My experiment"
        input_files["control.nc"]["alias"] = "My reference"

    cubes = {
        "experiment.nc": experiment,
        "control.nc": control,
        "observation.nc": observation,
    }

    config = {
        "exper_model": "experiment.nc",
        "control_model": "control.nc",
        "observational_dataset": "observation.nc",
    }

    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "get_input_files",
        lambda config: input_files,
    )
    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "match_model_to_key",
        lambda label, selector, files: selector,
    )
    monkeypatch.setattr(
        diagnostic_maps_quad.iris,
        "load_cube",
        lambda filename: cubes[filename],
    )
    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "bgc_units",
        lambda cube, short_name: cube,
    )

    exp, ctl, obs = diagnostic_maps_quad.load_data(config)

    if use_alias:
        assert exp.attributes["plot_label"] == "My experiment"
        assert ctl.attributes["plot_label"] == "My reference"
    else:
        assert exp.attributes["plot_label"] == "UKESM1-0-LL"
        assert ctl.attributes["plot_label"] == "HadGEM3-GC31-LL"

    assert exp.attributes["source_id"] == "UKESM1-0-LL"
    assert ctl.attributes["source_id"] == "HadGEM3-GC31-LL"
    assert obs.attributes["short_name"] == "woa18"


def test_quadmap_plot_labels_and_colours(monkeypatch, tmp_path):
    """Test subplot labels and colour-map selection."""
    labels = [
        "My experiment",
        "My experiment minus My reference",
        "My reference minus woa18",
        "My experiment minus woa18",
    ]

    cubes = [
        Cube(
            [10.0],
            long_name="Sea Surface Temperature",
            attributes={"plot_label": label},
        )
        for label in labels
    ]

    calls = []

    def mock_plot(axis, cube, contour_levels, title, cmap):
        calls.append((title, cmap))

    monkeypatch.setattr(
        diagnostic_maps_quad,
        "plot_global_single_level",
        mock_plot,
    )

    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "get_input_files",
        lambda config: {},
    )

    monkeypatch.setattr(
        diagnostic_maps_quad,
        "save_cube",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "get_image_format",
        lambda config: ".png",
    )

    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "folder",
        lambda path: path,
    )

    monkeypatch.setattr(
        diagnostic_maps_quad.diagtools,
        "prepare_provenance_record",
        lambda *args, **kwargs: {},
    )

    monkeypatch.setattr(
        diagnostic_maps_quad,
        "save_figure",
        lambda *args, **kwargs: None,
    )

    try:
        diagnostic_maps_quad.create_quadmap(
            *cubes, {"plot_dir": str(tmp_path)}
        )

        assert calls == [
            ("My experiment", "viridis"),
            ("My experiment minus My reference", "bwr"),
            ("My reference minus woa18", "bwr"),
            ("My experiment minus woa18", "bwr"),
        ]
    finally:
        diagnostic_maps_quad.plt.close("all")
