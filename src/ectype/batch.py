"""Many PDFs at once: `ectype batch` (Beaux: a library folder of scanned books with no text, and a
Zotero storage folder of journal articles, most of which already have text).

For every PDF found (in the folders given, and with `recursive` the folders inside them), one of:

- **skipped**: Ectype's own result (a "<name> - OCR.pdf" it wrote is not a scan to read); the
  book's result already beside it (unless `redo`); with `skip_existing`, a PDF that already shows
  text on more than half its pages (`TEXT_SHARE`; a born-digital article, or a scan someone already
  read); a file that can't be opened as a PDF (damaged, locked by a password, not a PDF);
- **done**: read in a temporary folder in Ectype's data folder (deleted afterwards: nothing is
  kept but the result), the result beside the PDF as `ectype run` puts it;
- **failed**: reported, and the next PDF goes on.

A page "shows text" when it has at least `MIN_CHARS` characters that can be selected or searched,
visible or hidden (an OCR layer); pages are looked at until the answer is certain, so a 500-page
book with text is decided in its first half at most.
"""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import stopping

TEXT_SHARE = 0.5  # more than this share of pages with text: the PDF has a text layer
MIN_CHARS = 10  # characters (not spaces) on a page for it to count as showing text
MODES = ("text", "plaintext", "pages", "traced", "substitute")
Progress = Callable[[str, str], None]


@dataclass
class Item:
    scan: Path
    action: str  # "do", "skip"
    why: str = ""  # for a skip: why, in plain words


@dataclass
class Result:
    done: list = field(default_factory=list)  # (scan, result file)
    skipped: list = field(default_factory=list)  # (scan, why)
    failed: list = field(default_factory=list)  # (scan, why)
    needs: list = field(default_factory=list)  # (scan, [languages], words found)


def find_pdfs(inputs: list[Path], recursive: bool = False) -> list[Path]:
    """The PDFs named, or inside the folders named, in name order; folders of Ectype's own work
    (*.ectype) are not looked into."""
    found: list[Path] = []
    for item in map(Path, inputs):
        if item.is_dir():
            walk = item.rglob("*") if recursive else item.glob("*")
            found += sorted(p for p in walk if p.is_file() and p.suffix.lower() == ".pdf"
                            and not any(part.endswith(".ectype") for part in p.relative_to(item).parts))
        elif item.is_file() and item.suffix.lower() == ".pdf":
            found.append(item)
    return list(dict.fromkeys(found))


def text_pages(pdf: Path, share: float = TEXT_SHARE) -> tuple[int, int, int]:
    """(pages with text, pages looked at, pages). Stops looking once more than `share` of the pages
    are known to have text, or once that can no longer happen."""
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf))
    try:
        total = len(doc)
        with_text = looked = 0
        for i in range(total):
            page = doc[i]
            try:
                textpage = page.get_textpage()
                try:
                    chars = sum(1 for c in textpage.get_text_range() if not c.isspace())
                finally:
                    textpage.close()
            finally:
                page.close()
            looked += 1
            with_text += chars >= MIN_CHARS
            if with_text > share * total or (with_text + total - looked) <= share * total:
                break
        return with_text, looked, total
    finally:
        doc.close()


def has_text_layer(pdf: Path, share: float = TEXT_SHARE) -> bool:
    with_text, _, total = text_pages(pdf, share)
    return total > 0 and with_text > share * total


def result_for(scan: Path, mode: str) -> Path:
    """Where `mode`'s result for the scan goes (its first choice of name)."""
    if mode == "plaintext":
        from .plaintext import companion

        return companion(scan)
    return scan.with_name(f"{scan.stem} - {'pages' if mode == 'pages' else 'OCR'}.pdf")


def _ours(path: Path, mode: str) -> bool:
    if mode == "plaintext":
        from .plaintext import is_ours

        return is_ours(path)
    from .project import made_by_ectype

    return made_by_ectype(path)


def plan(inputs: list[Path], mode: str = "text", recursive: bool = False, skip_existing: bool = False,
         share: float = TEXT_SHARE, redo: bool = False, progress: Progress | None = None) -> list[Item]:
    """What would be done with each PDF, without reading any."""
    import pikepdf

    from .project import made_by_ectype

    progress = progress or (lambda stage, msg: None)
    pdfs = find_pdfs(inputs, recursive)
    items: list[Item] = []
    for k, pdf in enumerate(pdfs, 1):
        stopping.check()
        progress("fraction", f"{k / max(1, len(pdfs)):.4f}")
        try:
            with pikepdf.open(pdf):
                pass
        except pikepdf.PasswordError:
            items.append(Item(pdf, "skip", "locked with a password"))
            continue
        except Exception:  # noqa: BLE001 - damaged, or not a PDF at all
            items.append(Item(pdf, "skip", "can't be opened as a PDF"))
            continue
        if made_by_ectype(pdf):
            items.append(Item(pdf, "skip", "made by Ectype (a result, not a scan)"))
            continue
        done = result_for(pdf, mode)
        if done.exists() and _ours(done, mode):
            if not redo:
                items.append(Item(pdf, "skip", f"already done: {done.name}"))
                continue
        elif done.exists() and mode == "plaintext":  # someone's own notes: never written over
            items.append(Item(pdf, "skip", f"a text file not made by Ectype is there: {done.name}"))
            continue
        if skip_existing:
            try:
                with_text, looked, total = text_pages(pdf, share)
            except Exception:  # noqa: BLE001
                items.append(Item(pdf, "skip", "its pages can't be read"))
                continue
            if total and with_text > share * total:
                items.append(Item(pdf, "skip", f"has a text layer: {with_text} of the first {looked} of its "
                                               f"{total} pages have text"))
                continue
        items.append(Item(pdf, "do"))
    return items


def process(scan: Path, mode: str, lang: str, page_image: str = "original", split: bool = True,
            deskew: bool = True, orient: bool = True, font: str = "", progress: Progress | None = None,
            fraction: Callable[[float], None] | None = None, replace: bool = False) -> tuple[Path | None, tuple | None]:
    """One PDF, read in a temporary folder (always deleted): (its result beside it, or with `replace`
    in its place, the old one in the Recycle Bin; or None; and (languages to add, words found) when
    the book has a script the languages don't read)."""
    from .languages import split as split_codes
    from .project import LanguagesMissing, Project
    from .textfiles import work_root

    work = work_root() / f"{scan.stem[:40]}-{uuid.uuid4().hex[:8]}.ectype"
    try:
        project = Project(work, scan)
        s = project.settings
        s.mode, s.page_image, s.font = mode, page_image, font
        s.split_spreads, s.deskew, s.orient = split, deskew, orient
        s.name = scan.stem
        project.set_languages(split_codes(lang))
        try:
            out = project.run(progress=progress, fraction=fraction)
        except LanguagesMissing as missing:
            return None, (missing.codes, missing.found)
        need = project.missing_languages() if mode != "pages" else None
        if out is not None and Path(out).parent != scan.parent:  # not placed beside the scan
            raise OSError(f"the result couldn't be put beside the PDF; it was {out}")
        if out is not None and replace:
            from .project import replace_scan

            out = replace_scan(Path(out), scan, len(project.pages()))
        return (Path(out) if out else None), need
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            work.parent.rmdir()  # the work root too, if nothing else is in it
        except OSError:
            pass


def run_batch(items: list[Item], mode: str, lang: str, progress: Progress | None = None, result: Result | None = None,
              **choices) -> Result:
    """Process the items to do, one after another; one PDF's failure doesn't stop the rest.
    `progress(stage, message)`: a "book" line as each begins, its stage lines, and ("fraction",
    "0.42") for the whole batch."""
    from .project import found_words

    progress = progress or (lambda stage, msg: None)
    result = result if result is not None else Result()  # given: what was done is there even after Ctrl+C
    result.skipped += [(i.scan, i.why) for i in items if i.action == "skip"]
    todo = [i.scan for i in items if i.action == "do"]
    for k, scan in enumerate(todo):
        stopping.check()
        progress("book", f"[{k + 1}/{len(todo)}] {scan}")

        def fraction(f: float, k=k) -> None:
            progress("fraction", f"{(k + f) / len(todo):.4f}")

        try:
            out, need = process(scan, mode, lang, progress=lambda stage, msg: None, fraction=fraction, **choices)
        except stopping.Stopped:
            raise
        except Exception as exc:  # noqa: BLE001 - reported, and the batch goes on
            result.failed.append((scan, str(exc) or type(exc).__name__))
            progress("book", f"   failed: {exc}")
            continue
        if need:
            result.needs.append((scan, need[0], found_words(need[1])))
        if out is not None:
            result.done.append((scan, out))
            progress("book", "   replaced (the old PDF is in the Recycle Bin)" if out == scan else f"   -> {out.name}")
        elif need:
            progress("book", f"   stopped after reading: the book has {found_words(need[1])} "
                             f"(add {'+'.join(need[0])} to --lang)")
        else:
            result.failed.append((scan, "no result was made"))
    return result


def summary_text(result: Result, lang: str, mode: str) -> str:
    from collections import Counter

    lines = [f"Done: {len(result.done)}.  Skipped: {len(result.skipped)}.  Failed: {len(result.failed)}."]
    if result.skipped:
        why = Counter(w.split(":")[0].split(" (")[0] for _, w in result.skipped)
        lines.append("Skipped: " + "; ".join(f"{n} {w}" for w, n in why.most_common()))
    for scan, why in result.failed:
        lines.append(f"FAILED {scan}: {why}")
    for scan, codes, found in result.needs:
        lines.append(f"NEEDS {'+'.join(codes)}: {scan} ({found})")
    if result.needs:
        more = sorted({c for _, codes, _ in result.needs for c in codes})
        lines.append(f"Those books have words the languages didn't read. To read them again with more languages: "
                     f"--lang {'+'.join(dict.fromkeys(lang.split('+') + more))} --redo, on those files.")
    return "\n".join(lines)
