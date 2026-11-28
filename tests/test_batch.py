"""`ectype batch`: every PDF in folders, its result beside it (Beaux: a library folder of scans
with no text, and Zotero's storage of journal articles, most with text; `--skip-existing` passes
over PDFs with text on more than half their pages)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pikepdf
import pytest
from PIL import Image

from ectype import batch, cli


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ECTYPE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OMP_THREAD_LIMIT", "1")
    return tmp_path / "data"


def _scan(path: Path, seed: int = 3) -> Path:
    """A one-page scan: a picture, no text."""
    from ectype.synth import Degrade, make_page

    path.parent.mkdir(parents=True, exist_ok=True)
    truth = Path(tempfile.mkdtemp()) / path.stem
    make_page(truth, "Inspiration is the word of God given to us. " * 6, seed=seed, point_size=10,
              page_size_pt=(432, 300),
              degrade=Degrade(skew_degrees=0.0, blur_sigma=0.3, noise_sigma=2, speckles=0, jpeg_quality=None))
    Image.open(truth / "scan.png").convert("L").save(path, "PDF", resolution=300)
    return path


def _with_text(path: Path, pages_with_text: int, pages: int) -> Path:
    """A PDF of `pages` pages, the first `pages_with_text` of them with a line of text."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = pikepdf.new()
    font = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                                BaseFont=pikepdf.Name.Helvetica))
    for i in range(pages):
        page = pdf.add_blank_page(page_size=(300, 300))
        if i < pages_with_text:
            page.Resources.Font = pikepdf.Dictionary(F1=font)
            page.Contents = pdf.make_stream(b"BT /F1 12 Tf 20 150 Td (An article with real text on it) Tj ET")
    pdf.save(path)
    return path


def test_a_pdf_with_text_on_more_than_half_its_pages_has_a_text_layer(tmp_path):
    assert batch.has_text_layer(_with_text(tmp_path / "a.pdf", 3, 4))
    assert not batch.has_text_layer(_with_text(tmp_path / "b.pdf", 2, 4)), "half is not more than half"
    assert not batch.has_text_layer(_with_text(tmp_path / "c.pdf", 0, 3))
    assert batch.has_text_layer(_with_text(tmp_path / "d.pdf", 2, 4), share=0.25)
    with_text, looked, total = batch.text_pages(_with_text(tmp_path / "e.pdf", 40, 60))
    assert total == 60 and looked < 60 and with_text > 30, "it stops looking once the answer is certain"


def test_what_is_passed_over_and_why(tmp_path, data):
    lib = tmp_path / "Library"
    scan = _scan(lib / "Scanned book.pdf")
    _with_text(lib / "Zotero" / "ABCD1234" / "Article.pdf", 5, 5)
    (lib / "Broken.pdf").write_bytes(b"not a pdf")
    (lib / "cover.jpg").write_bytes(b"x")  # pictures are not books here
    items = {i.scan.name: i for i in batch.plan([lib], recursive=True, skip_existing=True)}
    assert set(items) == {"Scanned book.pdf", "Article.pdf", "Broken.pdf"}
    assert items["Scanned book.pdf"].action == "do"
    assert items["Article.pdf"].action == "skip" and "text layer" in items["Article.pdf"].why
    assert items["Broken.pdf"].action == "skip" and "can't be opened" in items["Broken.pdf"].why
    assert {i.scan.name for i in batch.plan([lib])} == {"Scanned book.pdf", "Broken.pdf"}, "--recursive to go in"
    assert batch.plan([lib], recursive=True)[0].action  # without --skip-existing the article is read too
    assert [i.action for i in batch.plan([lib / "Zotero"], recursive=True)] == ["do"]
    assert scan.is_file()


def test_a_batch_puts_each_result_beside_its_pdf_and_keeps_nothing_else(tmp_path, data, capsys):
    lib = tmp_path / "Library"
    one = _scan(lib / "One.pdf")
    two = _scan(lib / "Shelf" / "Two.pdf", seed=4)
    _with_text(lib / "Article.pdf", 2, 2)
    assert cli.main(["batch", str(lib), "--recursive", "--mode", "text", "--lang", "eng", "--skip-existing",
                     "--list"]) == 0
    listed = capsys.readouterr().out
    assert "DO    " + str(one) in listed and "SKIP  " + str(lib / "Article.pdf") in listed
    assert not one.with_name("One - OCR.pdf").exists(), "--list reads nothing"
    assert cli.main(["batch", str(lib), "--recursive", "--mode", "text", "--lang", "eng", "--skip-existing"]) == 0
    out = capsys.readouterr().out
    assert "Done: 2." in out
    for scan in (one, two):
        result = scan.with_name(f"{scan.stem} - OCR.pdf")
        assert result.is_file() and batch.has_text_layer(result)
    assert not (lib / "Article - OCR.pdf").exists()
    assert not [p for p in (data / "work", data / "projects") if p.exists() and any(p.iterdir())]
    # Again: the results are passed over as Ectype's, the scans as done; --redo makes them again.
    assert cli.main(["batch", str(lib), "--recursive", "--skip-existing", "--list"]) == 0
    again = capsys.readouterr().out
    assert "0 to do" in again and "already done: One - OCR.pdf" in again and "made by Ectype" in again
    items = batch.plan([lib], recursive=True, skip_existing=True, redo=True)
    assert sorted(i.scan.name for i in items if i.action == "do") == ["One.pdf", "Two.pdf"]


def test_one_failure_doesnt_stop_the_rest(tmp_path, data, monkeypatch):
    lib = tmp_path / "Library"
    a, b = _scan(lib / "A.pdf"), _scan(lib / "B.pdf", seed=4)
    real = batch.process

    def flaky(scan, *args, **kwargs):
        if scan.name == "A.pdf":
            raise RuntimeError("a damaged page")
        return real(scan, *args, **kwargs)

    monkeypatch.setattr(batch, "process", flaky)
    r = batch.run_batch(batch.plan([lib]), "plaintext", "eng")
    assert [s.name for s, _ in r.failed] == ["A.pdf"] and "damaged" in r.failed[0][1]
    assert [s.name for s, _ in r.done] == ["B.pdf"] and b.with_suffix(".txt").is_file()
    assert not a.with_suffix(".txt").exists()
    assert "FAILED" in batch.summary_text(r, "eng", "plaintext")


def test_someones_own_text_file_is_never_written_over(tmp_path, data):
    scan = _scan(tmp_path / "Book.pdf")
    scan.with_suffix(".txt").write_text("my notes", encoding="utf-8")
    [item] = batch.plan([tmp_path], mode="plaintext")
    assert item.action == "skip" and "not made by Ectype" in item.why


class Trash:
    """Where a recycled file went: the freedesktop trash set up here, or on Windows the real
    Recycle Bin, whose items are counted (SHQueryRecycleBinW) before and after."""

    def __init__(self, folder: Path, drive: Path):
        self.folder, self.drive = folder, drive
        self.before = self._count()

    def _count(self) -> int:
        import sys

        if sys.platform != "win32":
            return len(list(self.folder.glob("*"))) if self.folder.is_dir() else 0
        import ctypes

        class SHQUERYRBINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint32), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]

        info = SHQUERYRBINFO(ctypes.sizeof(SHQUERYRBINFO), 0, 0)
        assert ctypes.windll.shell32.SHQueryRecycleBinW(self.drive.anchor, ctypes.byref(info)) == 0
        return info.i64NumItems

    def holds(self, name: str, content: bytes | None = None) -> bool:
        import sys

        if sys.platform != "win32":
            path = self.folder / name
            return path.is_file() and (content is None or path.read_bytes() == content)
        return self._count() > self.before


@pytest.fixture
def trash(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    return Trash(tmp_path / "xdg" / "Trash" / "files", tmp_path)


def test_replace_puts_the_new_pdf_in_the_old_ones_place(tmp_path, data, trash, capsys):
    """Beaux: "a switch to replace the old PDF with the new PDF that has OCR". The old one goes to
    the Recycle Bin, so it can be had back."""
    lib = tmp_path / "Library"
    scan = _scan(lib / "Book.pdf")
    before = scan.read_bytes()
    assert not batch.has_text_layer(scan)
    assert cli.main(["batch", str(lib), "--lang", "eng", "--replace"]) == 0
    assert "replaced (the old PDF is in the Recycle Bin)" in capsys.readouterr().out
    assert sorted(p.name for p in lib.iterdir()) == ["Book.pdf"], "no '- OCR.pdf' beside it"
    assert batch.has_text_layer(scan)
    assert trash.holds("Book.pdf", before), "the old PDF is in the Recycle Bin"
    [item] = batch.plan([lib], skip_existing=True)
    assert item.action == "skip", "done once: passed over the next time"
    assert cli.main(["batch", str(lib), "--mode", "plaintext", "--replace"]) == 2


def test_the_old_pdf_stays_when_it_cant_go_to_the_recycle_bin(tmp_path, data, monkeypatch):
    from ectype import recycle
    from ectype.project import NotReplaced, replace_scan

    scan = _scan(tmp_path / "Book.pdf")
    result = batch.process(scan, "text", "eng")[0]
    assert result == tmp_path / "Book - OCR.pdf"

    def refuse(path):
        raise recycle.NotRecycled("it is open in another program")

    monkeypatch.setattr(recycle, "to_recycle_bin", refuse)
    with pytest.raises(NotReplaced, match="kept"):
        replace_scan(result, scan, 1)
    assert scan.is_file() and result.is_file() and not batch.has_text_layer(scan)
    monkeypatch.undo()
    with pytest.raises(NotReplaced, match="doesn't look whole"):
        replace_scan(result, scan, 3)  # pages missing: never replaced
    other = _with_text(tmp_path / "Other.pdf", 1, 1)  # not Ectype's
    with pytest.raises(NotReplaced):
        replace_scan(other, scan, 1)
    assert scan.is_file() and not batch.has_text_layer(scan)


def test_run_and_pages_replace_too(tmp_path, data, trash):
    scan = _scan(tmp_path / "Book.pdf")
    assert cli.main(["run", str(scan), "--mode", "text", "--replace"]) == 0
    assert sorted(p.name for p in tmp_path.iterdir() if p.suffix == ".pdf") == ["Book.pdf"]
    assert batch.has_text_layer(scan) and trash.holds("Book.pdf")
    other = _scan(tmp_path / "Pages" / "Turned.pdf", seed=4)
    assert cli.main(["pages", str(other), "--deskew", "--replace"]) == 0
    assert sorted(p.name for p in other.parent.iterdir()) == ["Turned.pdf"]
