import importlib
import json
import os
import re
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCALES = REPO_ROOT / "locales"


def make_png(path, size):
    Image.new("RGB", size, "red").save(path)


def count_pages(pdf_path):
    return len(re.findall(rb"/Type\s*/Page\b", Path(pdf_path).read_bytes()))


def flat_keys(data, prefix=""):
    keys = set()
    for key, value in data.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            keys |= flat_keys(value, f"{name}.")
        else:
            keys.add(name)
    return keys


def test_imports_do_not_touch_real_home():
    home = os.environ["HOME"]
    assert "collage-home-" in home
    importlib.import_module("placement")
    importlib.import_module("CollagePDFMaker")
    assert (Path(home) / "TalelleApps" / "logging.conf").is_file()


def test_locales_same_keys():
    codes = json.loads((LOCALES / "language_codes.json").read_text(encoding="utf-8"))
    keys = {
        code: flat_keys(json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8")))
        for code in codes.values()
    }
    assert set(keys) == {"en", "he", "ru"}
    assert keys["he"] == keys["en"]
    assert keys["ru"] == keys["en"]


def test_settings_json_valid():
    settings = json.loads((REPO_ROOT / "settings.json").read_text(encoding="utf-8"))
    assert {"language", "maxWidth", "maxHeight", "margin"} <= set(settings)
    for key in ("maxWidth", "maxHeight", "margin"):
        assert float(settings[key]) > 0


def test_cm_to_points():
    import placement

    assert placement.cm_to_points(2.54) == pytest.approx(72)
    assert placement.cm_to_points(0) == 0


def test_resize_image_respects_max(tmp_path):
    import placement

    path = tmp_path / "big.png"
    make_png(path, (1000, 2000))
    image = placement.resize_image(str(path), 100, 150)
    assert image.rotated is False
    assert image.width <= 100
    assert image.height <= 150
    assert image.width / image.height == pytest.approx(0.5, abs=0.02)


def test_resize_image_rotates_landscape(tmp_path):
    import placement

    path = tmp_path / "wide.png"
    make_png(path, (200, 100))
    image = placement.resize_image(str(path), 100, 150)
    assert image.rotated is True
    assert (image.width, image.height) == (75, 150)


def test_resize_image_skips_non_image(tmp_path):
    import placement

    path = tmp_path / "notes.txt"
    path.write_text("not an image")
    assert placement.resize_image(str(path), 100, 150) is None


def test_rotate_swaps_dimensions():
    import placement

    image = placement.VirtualImage("x.png", 30, 40, False)
    rotated = placement.rotate(image)
    assert (rotated.width, rotated.height, rotated.rotated) == (40, 30, True)
    assert placement.rotate(rotated).rotated is False


def test_collect_skips_non_images(tmp_path):
    import placement

    make_png(tmp_path / "a.png", (100, 200))
    (tmp_path / "readme.txt").write_text("not an image")
    images, min_size = placement.collect_and_resize_images(str(tmp_path), 10, 15)
    assert [os.path.basename(i.path) for i in images] == ["a.png"]
    assert min_size > 0


def test_place_images_creates_pdf(tmp_path):
    import placement

    folder = tmp_path / "images"
    folder.mkdir()
    for n in range(3):
        make_png(folder / f"img{n}.png", (300, 450))
    (folder / "notes.txt").write_text("skipped")
    out = tmp_path / "out.pdf"

    images, min_size = placement.collect_and_resize_images(str(folder), 10, 15)
    assert len(images) == 3
    placement.place_images_on_pdf(images, str(out), placement.cm_to_points(0.3), min_size,
                                  progress_callback=lambda value, label=None: None)

    assert out.read_bytes().startswith(b"%PDF")
    assert count_pages(out) == 1


def test_place_images_spills_to_second_page(tmp_path):
    import placement

    folder = tmp_path / "images"
    folder.mkdir()
    for n in range(5):
        make_png(folder / f"img{n}.png", (300, 450))
    out = tmp_path / "out.pdf"

    images, min_size = placement.collect_and_resize_images(str(folder), 10, 14)
    placement.place_images_on_pdf(images, str(out), placement.cm_to_points(0.3), min_size,
                                  progress_callback=lambda value, label=None: None)

    assert count_pages(out) == 2


def test_main_window_constructs():
    from PySide6.QtWidgets import QApplication

    import CollagePDFMaker

    app = QApplication.instance() or QApplication([])
    window = CollagePDFMaker.ImageToPDFConverter()
    try:
        assert window.current_language == "English"
        assert window.translations
    finally:
        window.close()
    assert app is not None
