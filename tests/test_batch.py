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
