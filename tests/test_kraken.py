"""Kraken as the second engine. Most tests use a stand-in for the worker; the last ones need
the Kraken engine (ECTYPE_KRAKEN, or Kraken installed) and a model (ECTYPE_KRAKEN_TEST_MODEL),
which CI downloads from Kraken's repository."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from ectype import kraken, scripts
from ectype.ocr import Char, Line, OcrPage, Word


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ECTYPE_DATA_DIR", str(tmp_path / "data"))
    model = tmp_path / "heb.safetensors"
    model.write_bytes(b"x")
    kraken.register("kraken_123", {"title": "Printed Hebrew", "doi": "10.5281/zenodo.123", "file": str(model),
                                   "scripts": ["Hebr", "Latn"]})
    return tmp_path


def _word(text, x0, conf=90.0, w=80):
    return Word(text, [x0, 100, x0 + w, 140], conf, [Char(c, [x0 + 10 * i, 100, x0 + 10 * i + 9, 140], conf)
                                                    for i, c in enumerate(text)])


def test_models_are_languages(data):
    from ectype import languages

    assert kraken.is_model("kraken_123") and not kraken.is_model("heb")
    assert kraken.main_script("kraken_123") == "Hebrew", "the script it is chosen for, not Latin"
    assert scripts.script_of("kraken_123") == "Hebrew"
    assert languages.name("kraken_123") == "Hebrew (Kraken): Printed Hebrew"
    assert "kraken_123" in languages.installed()
    assert kraken.code_for("10.5281/zenodo.7051645") == "kraken_7051645"
    assert kraken.printed({"summary": "Printed Greek, 19th c.", "keywords": []}) is True
    assert kraken.printed({"summary": "Medieval Hebrew manuscripts", "keywords": []}) is False


class FakeSession:
    def __init__(self, answers):
        self.answers, self.requests = answers, []

    def read(self, model, image, boxes, pack=None):
        self.requests.append(boxes)
        return [self.answers.pop(0) for _ in boxes]


def test_runs_of_a_script_are_read_by_kraken(data):
    line = Line([0, 100, 900, 140], [0, 0], 30.0, None, None,
                [_word("in", 0), _word("דבר", 100, 60), _word("8", 200, 40, w=20), _word("אמר", 240, 55),
                 _word("and", 400), _word("א", 500, 30)])
    page = OcrPage("tesseract", "eng+kraken_123", [1000, 300], 300.0, [line])
    # Kraken's reading of the first run: three words in reading order, right to left on the page.
    first = {"text": "דָּבָר אֵת אָמַר", "chars": [[c, [320 - 12 * i, 100, 326 - 12 * i, 140], 90.0]
                                                    for i, c in enumerate("דָּבָר אֵת אָמַר")]}
    second = {"text": "א", "chars": [["א", [505, 100, 520, 140], 80.0]]}
    session = FakeSession([first, second])
    assert kraken.read_runs(page, Path("p.png"), {"Hebrew": ("heb.safetensors", None)}, session) == 4
    assert [w.text for w in line.words] == ["in", "דָּבָר", "אֵת", "אָמַר", "and", "א"], \
        "the figure between two Hebrew words went with them"
    assert len(session.requests[0]) == 2, "one request for the page's runs"
    x0, y0, x1, y1 = session.requests[0][0]
    assert x0 < 100 and x1 > 320 and y0 < 100 and y1 > 140, "the run's box, padded"
    # the letters keep to the line's own height, not the padding Kraken reads with
    assert line.words[1].box[1] == 100 and line.words[1].box[3] == 140 and line.words[1].conf == 90.0


def test_detected_words_are_left_for_kraken(data):
    page = OcrPage("tesseract", "eng+kraken_123", [1000, 300], 300.0,
                   [Line([0, 100, 600, 140], [0, 0], 30.0, None, None, [_word("the", 0, 96), _word("13723", 100, 80)])])
    unread = scripts.check_words(np.full((300, 1000), 255, np.uint8), page, ["eng", "kraken_123"],
                                 lambda crop, lang: pytest.fail("Tesseract mustn't read it again"),
                                 detect_fn=lambda crop: ("Hebrew", 3.0), defer=frozenset({"Hebrew"}))
    assert not unread and page.lines[0].words[1].script == "Hebrew", "a confident figure is checked too"
    assert not hasattr(page.lines[0].words[0], "script"), "plain words aren't sent to the detector"


def test_kraken_models_train_on_their_scripts_pool(data, tmp_path):
    from ectype import pool
    from ectype.project import Project

    folder = tmp_path / "ws" / "training" / "words"
    folder.mkdir(parents=True)
    for i in range(21):
        Image.new("L", (40 + i, 20), 255).save(folder / f"w{i}.png")
        (folder / f"w{i}.gt.txt").write_text("שָׁלוֹם\n", encoding="utf-8")
    project = Project(tmp_path / "ws")
    project.set_languages(["eng", "kraken_123"])
    assert pool.key_for("kraken_123") == "heb", "a Kraken Hebrew model learns from the Hebrew pool"
    assert project.trainable() == [("kraken_123", 21)]
    assert pool.summary("heb")["ws"]["source"] == "correction"


def test_engine_download_is_found_in_the_release(monkeypatch):
    class Response:
        def __init__(self, body):
            self.body = body

        def read(self):
            return json.dumps(self.body).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    name = kraken.ENGINE_ASSET.format(version="0.3.0")
    release = {"assets": [{"name": "Ectype-OCR-0.3.0-Setup.exe", "browser_download_url": "u1"},
                          {"name": name, "browser_download_url": "u2", "size": 5, "digest": "sha256:ab"}]}
    asset = kraken.engine_asset("0.3.0", opener=lambda req, timeout: Response(release))
    assert asset == {"name": name, "url": "u2", "size": 5, "digest": "sha256:ab"}
    assert kraken.engine_asset("0.3.0", opener=lambda req, timeout: Response({"assets": []})) is None


def test_engine_status_without_kraken(monkeypatch):
    monkeypatch.setattr(kraken, "worker_command", lambda: None)
    assert kraken.engine_status() == {"installed": False, "problem": "The Kraken engine isn't installed.",
                                      "downloaded": False}


def test_engine_downloaded_but_not_starting(monkeypatch):
    """Beaux, 0.7.1: the engine downloaded, "Kraken engine installed." said, and the models
    button stayed grey with no reason given. The reason is now given."""
    monkeypatch.setattr(kraken, "worker_command", lambda: ["ectype-kraken.exe"])

    def slow(args, timeout=600, progress=None):
        raise kraken.KrakenError(f"Kraken took longer than {timeout:.0f} seconds (version).")
    monkeypatch.setattr(kraken, "_run", slow)
    status = kraken.engine_status()
    assert status["downloaded"] and not status["installed"] and "900 seconds" in status["problem"]


def test_models_panel(data, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qt = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from ectype.gui import AddLanguagesDialog

    records = [{"doi": "10.5281/zenodo.9", "summary": "Printed polytonic Greek", "script": ["Grek"], "keywords": [],
                "language": ["grc"], "cer": 2.5, "date": "2024-01-01", "license": "CC-BY-4.0", "description": "Teubner"},
               {"doi": "10.5281/zenodo.8", "summary": "Hebrew manuscripts", "script": ["Hebr"], "keywords": [],
                "language": ["heb"], "cer": 6.0, "date": "2023-01-01", "license": "CC-BY-4.0", "description": ""}]
    monkeypatch.setattr(kraken, "engine_status", lambda: {"installed": True, "kraken": "7.1", "torch": "2.9"})
    monkeypatch.setattr(kraken, "list_models", lambda refresh=False, progress=None: records)
    installed = []
    monkeypatch.setattr(kraken, "install_model", lambda r, progress=None: installed.append(r["doi"]) or "kraken_9")
    app = qt.QApplication.instance() or qt.QApplication([])
    dialog = AddLanguagesDialog()
    panel = dialog.kraken

    def wait():
        while panel.task is not None and panel.task.isRunning():
            app.processEvents()
        app.processEvents()

    wait()
    assert panel.engine_ok and "7.1" in panel.engine_label.text()
    panel.load()
    wait()
    assert panel.script.currentText() == "Greek" and panel.table.rowCount() == 1
    panel.script.setCurrentIndex(panel.script.findText("Hebrew"))
    assert panel.table.rowCount() == 0, "manuscript models hidden while 'printed only' is ticked"
    panel.printed.setChecked(False)
    assert panel.table.rowCount() == 1
    panel.script.setCurrentIndex(panel.script.findText("Greek"))
    panel.table.selectRow(0)
    assert "Teubner" in panel.description.toPlainText()
    panel.download()
    wait()
    assert installed == ["10.5281/zenodo.9"] and dialog.downloaded == ["kraken_9"]
    import gc

    dialog.deleteLater()  # freed on the interface thread, not later from a worker thread
    del dialog, panel
    app.processEvents()
    gc.collect()


# -- with the Kraken engine and a model ------------------------------------------------

MODEL = os.environ.get("ECTYPE_KRAKEN_TEST_MODEL")
needs_kraken = pytest.mark.skipif(not MODEL or kraken.worker_command() is None,
                                  reason="needs the Kraken engine and a model (ECTYPE_KRAKEN_TEST_MODEL)")


@needs_kraken
def test_worker_reads_a_line():
    font = ImageFont.truetype(str(__import__("ectype.synth", fromlist=["find_font"]).find_font("FreeSerif")), 40)
    img = Image.new("L", (600, 80), 255)
    ImageDraw.Draw(img).text((20, 56), "λόγος", font=font, fill=0, anchor="ls")
    with kraken.Session() as session, __import__("tempfile").TemporaryDirectory() as tmp:
        png = Path(tmp) / "line.png"
        img.save(png)
        (result,) = session.read(MODEL, png, [[0, 0, 600, 80]])
    assert result["text"].strip() and all(len(c) == 3 for c in result["chars"])


def test_accents_join_their_letters():
    from ectype.ocr import Char, Word

    result = {"chars": [["η", [10, 0, 10, 40], 99.0], ["̓", [14, 0, 14, 40], 90.0], ["͂", [16, 0, 16, 40], 95.0],
                        ["ν", [20, 0, 26, 40], 99.0]]}
    (word,) = kraken._words(result, [0, 100, 40, 140], Char, Word)
    assert word.text == "ἦν" and [c.text for c in word.chars] == ["ἦ", "ν"] and word.chars[0].conf == 90.0


@needs_kraken
def test_a_family_pack_over_the_general_model(tmp_path):
    """A pack of no changes, laid over the model, reads exactly as the model does."""
    if not MODEL.endswith(".safetensors"):
        pytest.skip("packs are over .safetensors models")
    info = kraken._run(["pack", MODEL, MODEL, str(tmp_path / "f1.pack.safetensors")])
    assert info["bytes"] < info["full_bytes"] / 10, "unchanged layers aren't stored"
    font = ImageFont.truetype(str(__import__("ectype.synth", fromlist=["find_font"]).find_font("FreeSerif")), 40)
    img = Image.new("L", (600, 80), 255)
    ImageDraw.Draw(img).text((20, 56), "λόγος", font=font, fill=0, anchor="ls")
    img.save(tmp_path / "line.png")
    with kraken.Session() as session:
        plain = session.read(MODEL, tmp_path / "line.png", [[0, 0, 600, 80]])
        packed = session.read(MODEL, tmp_path / "line.png", [[0, 0, 600, 80]], str(tmp_path / "f1.pack.safetensors"))
    assert plain == packed


def test_an_empty_model_list_is_asked_for_again(tmp_path, monkeypatch):
    """Zenodo not answering once mustn't leave the Kraken models list empty for a week."""
    monkeypatch.setenv("ECTYPE_DATA_DIR", str(tmp_path))
    answers = [[], [{"doi": "10.5281/zenodo.1", "summary": "Hebrew"}]]
    monkeypatch.setattr(kraken, "_run", lambda args, **kw: answers.pop(0))
    assert kraken.list_models() == []
    assert not (kraken.models_dir() / "listing.json").exists(), "nothing kept"
    assert kraken.list_models()[0]["summary"] == "Hebrew"
    monkeypatch.setattr(kraken, "_run", lambda args, **kw: [])
    assert kraken.list_models()[0]["summary"] == "Hebrew", "a good list is kept"


def test_engine_offered_once_when_the_kraken_tab_is_opened(data, monkeypatch):
    """No engine yet: opening the Kraken tab offers its download once; the script filter waits
    for the list; with the engine working, there is no download button."""
    import sys

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    qt = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from ectype.gui import AddLanguagesDialog

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(kraken, "engine_status", lambda: {"installed": False, "downloaded": False,
                                                          "problem": "The Kraken engine isn't installed."})
    asked = []
    monkeypatch.setattr(qt.QMessageBox, "question",
                        lambda *a, **k: asked.append(a[2]) or qt.QMessageBox.StandardButton.No)
    app = qt.QApplication.instance() or qt.QApplication([])
    dialog = AddLanguagesDialog()
    panel = dialog.kraken
    dialog.show()
    while panel.task is not None and panel.task.isRunning():
        app.processEvents()
    for _ in range(5):
        app.processEvents()
    assert asked == [], "not while the Tesseract tab is in view"
    dialog.tabs.setCurrentWidget(panel)
    for _ in range(5):
        app.processEvents()
    dialog.tabs.setCurrentIndex(0)
    dialog.tabs.setCurrentWidget(panel)
    for _ in range(5):
        app.processEvents()
    assert len(asked) == 1 and "Download it now" in asked[0], "offered once"
    assert panel.engine_button.isVisible() and not panel.script.isEnabled() and not panel.list_button.isVisible()
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


def test_frozen_children_start_clean(monkeypatch):
    """Started from the packaged app, the Kraken engine (packaged the same way) inherited the
    app's PyInstaller settings and looked for its code in the app's folder. They're dropped."""
    from ectype.resources import frozen_child_env

    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", r"D:\Program Files\Ectype OCR\_internal")
    monkeypatch.setenv("_PYI_PARENT_PROCESS_LEVEL", "1")
    monkeypatch.setenv("_MEIPASS2", "x")
    env = kraken._env()
    assert not any(k.startswith(("_PYI_", "_MEIPASS")) for k in env)
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1" and env["PYTHONUTF8"] == "1"
    assert "PATH" in frozen_child_env({"PATH": "x", "_PYI_ARCHIVE_FILE": "y"})


def test_the_app_expects_the_engines_protocol(monkeypatch):
    """0.7.0 raised the worker's protocol to 2 and left the app at 1, so every engine
    downloaded was "for another version of Ectype OCR" (Beaux, 0.7.2)."""
    from ectype import kraken, kraken_worker
    assert kraken.PROTOCOL == kraken_worker.PROTOCOL
    monkeypatch.setattr(kraken, "worker_command", lambda: ["engine"])
    monkeypatch.setattr(kraken, "_run", lambda args, timeout=None: {"protocol": kraken_worker.PROTOCOL,
                                                                   "kraken": "7.1.1", "torch": "2.14.0"})
    assert kraken.engine_status()["installed"] is True


def test_whole_page_models_are_left_out_of_the_list(tmp_path, monkeypatch):
    """Party, a model that reads whole pages, was listed and failed to download (Beaux, 0.7.3)."""
    from ectype import kraken
    party = {"doi": "10.5281/zenodo.20642057", "summary": "Pretrained multilingual Party base model",
             "keywords": [], "description": "# Llama Party\n\nParty is page-wise recognition of text."}
    lines = {"doi": "10.5281/zenodo.1", "summary": "Printed Hebrew", "keywords": ["print"], "description": ""}
    monkeypatch.setattr(kraken, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(kraken, "_run", lambda args, timeout=None, progress=None: [party, lines])
    assert [r["doi"] for r in kraken.list_models()] == ["10.5281/zenodo.1"]
    assert [r["doi"] for r in kraken.list_models()] == ["10.5281/zenodo.1"], "also from the kept list"


def test_a_model_of_many_scripts_reads_each_of_them(data):
    """A multilingual model was named, and used, for Arabic alone, the first in its list
    (Beaux, 0.7.3)."""
    from ectype import languages

    model = data / "multi.safetensors"
    model.write_bytes(b"x")
    kraken.register("kraken_9", {"title": "Multilingual print", "doi": "10.5281/zenodo.9", "file": str(model),
                                 "scripts": ["Arab", "Grek", "Hebr", "Latn", "Syrc"]})
    assert kraken.reads("kraken_9") == ["Arabic", "Greek", "Hebrew", "Syriac"]
    assert languages.name("kraken_9") == "Arabic, Greek, Hebrew, Syriac (Kraken): Multilingual print"
    assert scripts.scripts_read("kraken_9") == ["Arabic", "Greek", "Hebrew", "Syriac"]
    assert kraken.reads("kraken_123") == ["Hebrew"]


def test_two_scripts_on_one_line_by_one_model(data):
    """Beaux, 0.10.0, a multilingual model (PP-OCRv6) on a Hebrew grammar: "min() iterable argument is
    empty". The Hebrew run, read first, came back as more words than Tesseract's, so the Arabic run's
    place in the line (taken before) pointed past its words. Every run is now read before any is put in."""
    line = Line([0, 100, 900, 140], [0, 0], 30.0, None, None,
                [_word("דבר", 100, 60), _word("and", 300), _word("كتب", 500, 60), _word("x", 700)])
    page = OcrPage("tesseract", "heb+kraken_9", [1000, 300], 300.0, [line])
    hebrew = {"text": "דָּבָר אֵת", "chars": [[c, [170 - 8 * i, 100, 176 - 8 * i, 140], 90.0]
                                             for i, c in enumerate("דָּבָר אֵת")]}
    arabic = {"text": "كتب", "chars": [[c, [560 - 15 * i, 100, 570 - 15 * i, 140], 85.0] for i, c in enumerate("كتب")]}
    session = FakeSession([hebrew, arabic])
    model = ("multi.safetensors", None)
    assert kraken.read_runs(page, Path("p.png"), {"Hebrew": model, "Arabic": model}, session) == 3
    assert [w.text for w in line.words] == ["דָּבָר", "אֵת", "and", "كتب", "x"]


def test_a_many_script_model_reads_only_the_ticked_scripts(monkeypatch):
    from ectype import ocr
    from ectype.models import Resolved

    monkeypatch.setattr(kraken, "reads", lambda code: {"kraken_9": ["Arabic", "Greek", "Hebrew", "Syriac"],
                                                       "kraken_5": ["Greek"]}[code])
    heb = Resolved(code="heb", engine="tesseract", model="heb")
    multi = Resolved(code="kraken_9", engine="kraken", model="multi.safetensors")
    assert ocr.kraken_scripts([heb, multi]) == {"Hebrew": ("multi.safetensors", None)}
    grc = Resolved(code="grc", engine="tesseract", model="grc")
    greek = Resolved(code="kraken_5", engine="kraken", model="greek.safetensors")
    assert ocr.kraken_scripts([heb, grc, multi, greek]) == {"Greek": ("greek.safetensors", None),
                                                            "Hebrew": ("multi.safetensors", None)}
    # an older project holding the model alone: it reads all its scripts, as before
    assert set(ocr.kraken_scripts([Resolved(code="eng", engine="tesseract", model="eng"), multi])) == \
        {"Arabic", "Greek", "Hebrew", "Syriac"}


def _blocks(spans, width=600, height=60):
    """A page of black blocks, one per letter, at the given column spans."""
    import numpy as np

    gray = np.full((height, width), 255, np.uint8)
    for a, b in spans:
        gray[10:50, a:b] = 0
    return gray


def test_letter_boxes_cover_each_letter_right_to_left(data):
    """Beaux, 0.11.0: each word box ended at its first letter's left edge, so in Hebrew that
    letter (the rightmost) was left out of the traced type. Kraken gives one narrow column a
    letter, at or just before its left edge; a letter now runs to the next letter's point."""
    from ectype.ocr import Char, Word

    # Two words read right to left: אבג (letters at 500-540, 455-495, 420-450) and דה.
    ink = [(500, 540), (455, 495), (420, 450), (330, 370), (290, 325)]
    gray = _blocks(ink)
    # Kraken's points: the left edge, give or take a few pixels; a point for the space; a mark.
    chars = [["א", [503, 0, 503, 60], 90.0], ["ְ", [520, 0, 520, 60], 80.0], ["ב", [455, 0, 455, 60], 90.0],
             ["ג", [424, 0, 424, 60], 90.0], [" ", [400, 0, 405, 60], 90.0],
             ["ד", [332, 0, 332, 60], 90.0], ["ה", [288, 0, 288, 60], 90.0]]
    words = kraken._words({"chars": chars}, [270, 0, 580, 60], Char, Word, gray)
    assert [w.text for w in words] == ["אְבג", "דה"]
    assert words[0].box[0] == 420 and words[0].box[2] == 540, "the first letter's whole width is in the box"
    assert words[1].box[0] == 290 and words[1].box[2] == 370
    assert [c.box[0:3:2] for c in words[0].chars] == [[500, 540], [455, 495], [420, 450]]
    assert [c.box[0:3:2] for c in words[1].chars] == [[330, 370], [290, 325]]


def test_letter_boxes_left_to_right_and_without_the_page(data):
    from ectype.ocr import Char, Word

    ink = [(40, 65), (70, 94), (109, 143), (145, 176)]  # ἐν ἀρ: Greek, measured points before each
    gray = _blocks(ink, width=300)
    chars = [["ε", [30, 0, 30, 60], 90.0], ["̓", [50, 0, 50, 60], 90.0], ["ν", [70, 0, 70, 60], 90.0],
             [" ", [80, 0, 80, 60], 90.0], ["α", [100, 0, 100, 60], 90.0], ["ρ", [140, 0, 140, 60], 90.0]]
    words = kraken._words({"chars": chars}, [20, 0, 290, 60], Char, Word, gray)
    assert [w.text for w in words] == ["ἐν", "αρ"]
    assert [c.box[0:3:2] for w in words for c in w.chars] == [[40, 65], [70, 94], [109, 143], [145, 176]]
    # Without the page the spans still run point to point (no letter one pixel wide).
    bare = kraken._words({"chars": chars}, [20, 0, 290, 60], Char, Word)
    assert all(c.box[2] - c.box[0] >= 20 for w in bare for c in w.chars)


def test_a_word_taken_for_a_script_the_model_isnt_asked_for_isnt_given_to_tesseract(data, tmp_path):
    """Beaux (0.13.0, the multilingual PP-OCRv6 medium model, kraken_21788410, reading Hebrew): the
    run stopped with "Tesseract has no reading data for Arabic, …, Syriac (Kraken): PP-OCRv6 …". The
    model reads ten scripts but is asked only for the ticked languages' (Hebrew); a word the detector
    took for Arabic found the model "covering" Arabic and was handed to Tesseract to read again,
    with the model's code as Tesseract's language."""
    model = tmp_path / "multi.safetensors"
    model.write_bytes(b"x")
    kraken.register("kraken_21788410", {"title": "PP-OCRv6 (medium) multilingual", "file": str(model),
                                        "scripts": ["Arab", "Grek", "Hebr", "Syrc", "Latn"]})
    from ectype.ocr import kraken_scripts
    from ectype.models import resolve_all

    resolved = resolve_all(["eng", "heb", "kraken_21788410"])
    defer = frozenset(kraken_scripts(resolved))
    assert defer == {"Hebrew"}, "the model reads only the ticked language's script"
    page = OcrPage("tesseract", "eng+heb+kraken_21788410", [1000, 300], 300.0,
                   [Line([0, 100, 600, 140], [0, 0], 30.0, None, None, [_word("the", 0, 96), _word("Jlas", 100, 20)])])
    asked = []

    def reread(crop, lang):
        asked.append(lang)
        assert not kraken.is_model(lang), "Tesseract was given a Kraken model as its language"
        return []

    unread = scripts.check_words(np.full((300, 1000), 255, np.uint8), page, ["eng", "heb", "kraken_21788410"],
                                 reread, detect_fn=lambda crop: ("Arabic", 6.0), defer=defer)
    assert asked == [] and not unread, "a script only the model covers, not asked of it: left as read, not counted"
    assert page.lines[0].words[1].text == "Jlas"
