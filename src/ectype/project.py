"""A book project: a scan, its workspace, settings and per-page corrections.

The GUI drives everything through this class, and so can scripts; nothing here
depends on Qt. Settings live in <workspace>/project.json, preprocessing overrides
(split position, no split, rotation, skew) in <workspace>/overrides.json, the same
file `ectype preprocess --overrides` reads.

A project folder is kept only when it is wanted (Beaux: training is "the whole reason the
project folder exists"): a book opened in the app works in a folder marked not kept
(`Settings.kept` False, not in the projects index), deleted when the book is closed; the first
correction, training, or Save project keeps it (`Project.keep`). Folders left by a copy of the
app that ended without closing are removed later (`abandoned_projects`).
"""

from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from . import report
from .stopping import StopFlag

Progress = Callable[[str, str], None]  # (stage, message)

STAGES_TRACED = ["preprocess", "ocr", "segment", "cluster", "fonts", "traced"]
STAGES_SUBSTITUTE = ["preprocess", "ocr", "segment", "substitute"]
STAGES_TEXT = ["preprocess", "ocr", "textlayer"]
STAGES_PLAINTEXT = ["preprocess", "ocr", "plaintext"]  # no PDF: the OCR text as a .txt file (plaintext.py)
STAGES_PAGES = ["preprocess", "pages"]  # no OCR: the pages split, straightened, turned upright, as chosen
STAGES = {"traced": STAGES_TRACED, "substitute": STAGES_SUBSTITUTE, "text": STAGES_TEXT, "plaintext": STAGES_PLAINTEXT,
          "pages": STAGES_PAGES}
STAGES_MANUSCRIPT = ["preprocess", "read", "textlayer"]  # Kraken's lines read with the hands, a searchable PDF
# Rough share of a run's time per stage, for the progress bar (OCR takes the most).
STAGE_WEIGHT = {"preprocess": 12, "ocr": 50, "read": 75, "segment": 12, "cluster": 8, "fonts": 6, "traced": 12,
                "substitute": 12, "textlayer": 10, "plaintext": 3, "pages": 10}
OUTPUT_FOLDER = {"traced": "traced", "substitute": "substitute", "text": "textlayer", "pages": "pages-pdf"}
SUFFIX = {"pages": "pages"}  # the result beside the scan: "<scan> - <suffix>.pdf" ("OCR" otherwise)
PAGE_IMAGE_KINDS = ("original", "gray", "lossless", "bw")
# The choices a new book starts from: the last ones made in the app (`remember_choices`).
CHOICES = ("mode", "split_spreads", "orient", "deskew", "font", "lang", "page_image", "script", "ms_languages", "hands",
           "hand_reading", "text_form", "text_page_markers", "text_keep_heads", "text_keep_marks")
ABANDONED_AFTER = 12 * 3600  # seconds untouched before a folder not kept is taken as left behind


@dataclass
class Settings:
    source: str = ""
    mode: str = "traced"  # "traced", "substitute", "text" (the scan with an invisible text layer), "plaintext" (no PDF)
    # or "pages" (no OCR: the pages split, straightened and turned upright, as chosen below)
    split_spreads: bool = True
    orient: bool = True  # turn pages upright (Tesseract's orientation finding); off: as a PDF viewer shows them
    deskew: bool = True  # straighten slanted pages
    font: str = ""  # substitute mode; empty = default serif
    lang: str = "eng"  # Tesseract languages, e.g. "eng+grc"
    # "original" (the scan's own pictures, unchanged: the smallest, text layer and pages only), "gray" (JPEG),
    # "lossless" (gray, no loss) or "bw" (text layer only: black and white)
    page_image: str = "original"
    declined_languages: list = field(default_factory=list)  # languages the user chose not to add when offered
    name: str = ""  # output file name without .pdf
    script: str = "print"  # "print", or "manuscript" (Manuscript Mode: manuscript.py)
    ms_languages: list = field(default_factory=list)  # Manuscript Mode's languages, in order
    hands: dict = field(default_factory=dict)  # Manuscript Mode: language -> its hands (ids) to read with, in order
    hand_reading: str = "unsure"  # several hands: "every" line with every hand, or others only on "unsure" lines
    sample: list = field(default_factory=list)  # "Train for this book": the pages chosen to correct first
    text_form: str = "paragraphs"  # Export text: "paragraphs" (lines joined) or "lines" (as on the page)
    text_page_markers: bool = True  # Export text: "{p. 12 · PDF 14}" where each page begins
    text_keep_heads: bool = False  # Export text: keep running heads and page numbers
    text_keep_marks: bool = False  # Export text: keep vowel points and accents as read (else removed, for searching)
    kept: bool = True  # False: a book opened but not yet worked on, deleted when it is closed (an older project is kept)


def made_by_ectype(pdf: Path) -> bool:
    """True for a PDF Ectype wrote (its Producer, set since 0.8.0), so it may be replaced."""
    import pikepdf

    try:
        with pikepdf.open(pdf) as doc:
            return str(doc.docinfo.get("/Producer", "")).startswith("Ectype OCR")
    except Exception:  # noqa: BLE001 - unreadable: not ours to replace
        return False


def beside_scan(pdf: Path, scan: Path, suffix: str = "OCR") -> Path:
    """Copy the finished PDF beside the scan as "<scan name> - OCR.pdf" ("- pages.pdf" for Pages
    only). The scan itself is never touched, and a file of that name Ectype didn't make is kept:
    the copy then takes the next free name ("… - OCR (2).pdf"). Written through a temporary file,
    so a failure leaves nothing half."""
    import shutil

    pdf, scan = Path(pdf), Path(scan)
    n = 1
    while True:
        dest = scan.with_name(f"{scan.stem} - {suffix}{'' if n == 1 else f' ({n})'}.pdf")
        if dest.resolve() != scan.resolve() and (not dest.exists() or made_by_ectype(dest)):
            break
        n += 1
    if dest.resolve() == pdf.resolve():
        return dest
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(pdf, part)
    part.replace(dest)
    return dest


class NotReplaced(OSError):
    """The scan was not replaced; what is where is in the message."""


def replace_scan(result: Path, scan: Path, pages: int | None = None) -> Path:
    """Put the finished PDF in the scan's place, under the scan's name (Beaux: `--replace`; Zotero
    keeps its link to the file, since the name is the same). Only when the new PDF is checked: it
    opens, Ectype made it, and it has `pages` pages (the pages Ectype made of the scan). The old PDF
    goes to the Recycle Bin, so it can be had back; if it can't go there (open in another program,
    or Windows asked about deleting it for good and was told No), nothing is replaced and both stay.
    Returns the scan's path, now holding the new PDF."""
    import pikepdf

    from .recycle import NotRecycled, to_recycle_bin

    result, scan = Path(result), Path(scan)
    if scan.suffix.lower() != ".pdf":
        raise NotReplaced(f"only a PDF is replaced; {scan.name} stays, the result is {result.name}")
    try:
        with pikepdf.open(result) as pdf:
            count = len(pdf.pages)
    except Exception as exc:  # noqa: BLE001 - unreadable: the scan stays
        raise NotReplaced(f"the new PDF can't be read ({exc}); {scan.name} is kept") from exc
    if not made_by_ectype(result) or count == 0 or (pages is not None and count != pages):
        raise NotReplaced(f"the new PDF doesn't look whole ({count} pages, {pages} expected); "
                          f"{scan.name} is kept and the new one is {result.name}")
    try:
        to_recycle_bin(scan)
    except NotRecycled as exc:
        raise NotReplaced(f"{scan.name} couldn't go to the Recycle Bin ({exc}), so it is kept; "
                          f"the new PDF is {result.name}") from exc
    try:
        os.replace(result, scan)
    except OSError as exc:
        raise NotReplaced(f"the old {scan.name} is in the Recycle Bin, but the new PDF couldn't take its name "
                          f"({exc}); it is {result.name}") from exc
    return scan


def projects_dir() -> Path:
    """Where the book projects are kept: in Ectype's data folder (moves with it), so the folders
    of scans hold only results."""
    from .resources import user_data_dir

    return user_data_dir() / "projects"


def _scan_key(scan: Path) -> str:
    return os.path.normcase(str(Path(scan).resolve()))


def _read_index() -> dict[str, str]:
    path = projects_dir() / "index.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _write_index(index: dict[str, str]) -> None:
    folder = projects_dir()
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / "index.json.part"
    part.write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    part.replace(folder / "index.json")


def find_for_scan(scan: Path) -> Path | None:
    """The scan's existing project folder (an older one beside the scan, else the one in the
    projects folder), or None. Creates nothing."""
    scan = Path(scan)
    beside = scan.with_name(scan.stem + ".ectype")
    if (beside / "project.json").is_file():
        return beside
    name = _read_index().get(_scan_key(scan))
    if name and (projects_dir() / name).is_dir():
        return projects_dir() / name
    return None


def _new_project_folder(scan: Path, keep: bool = True) -> Path:
    """A new folder in the projects folder named for the scan ("<name> (2).ectype" if another
    scan's project has the name), recorded in the index when kept."""
    index = _read_index()
    taken = set(index.values())
    n = 1
    while True:
        name = f"{Path(scan).stem}{'' if n == 1 else f' ({n})'}.ectype"
        if name not in taken and not (projects_dir() / name).exists():
            break
        n += 1
    if keep:
        index[_scan_key(scan)] = name
        _write_index(index)
    return projects_dir() / name


def _choices_file() -> Path:
    from .resources import user_data_dir

    return user_data_dir() / "choices.json"


def last_choices() -> dict:
    """The choices last made in the app (mode, languages, page image, …), for a new book."""
    try:
        data = json.loads(_choices_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k in CHOICES} if isinstance(data, dict) else {}


def remember_choices(settings: "Settings") -> None:
    path = _choices_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_text(json.dumps({k: getattr(settings, k) for k in CHOICES}, indent=1, ensure_ascii=False),
                        encoding="utf-8")
        part.replace(path)
    except OSError:
        pass  # a convenience: never a reason for the app to fail


def _not_kept(folder: Path) -> bool:
    try:
        return json.loads((folder / "project.json").read_text(encoding="utf-8")).get("kept", True) is False
    except (OSError, ValueError, AttributeError):
        return False


def abandoned_projects(age: float = ABANDONED_AFTER) -> list[Path]:
    """Folders of books never kept that nothing has touched for `age` seconds: left by a copy of the
    app that ended without closing them (a crash, the computer turned off)."""
    from .freespace import _newest

    root = projects_dir()
    if not root.is_dir():
        return []
    now = time.time()
    return sorted(p for p in root.glob("*.ectype") if p.is_dir() and _not_kept(p) and now - _newest(p) > age)


def remove_abandoned(age: float = ABANDONED_AFTER) -> int:
    """Delete `abandoned_projects`. Returns how many went."""
    gone = 0
    for folder in abandoned_projects(age):
        shutil.rmtree(folder, ignore_errors=True)
        gone += not folder.exists()
    return gone


def _redrawn(page_image: str) -> str:
    """Traced and substitute PDFs draw the page again (the type erased from it), so the scan's own
    pictures can't be used: "original" is grey JPEG there, and black and white too."""
    return page_image if page_image in ("gray", "lossless") else "gray"


def _size_note(out: dict) -> str:
    if out.get("scan_bytes") and out.get("as_scanned"):
        return f" (the scan: {out['scan_bytes']:,} bytes; its own pictures kept on {out['as_scanned']} pages)"
    return ""


class LanguagesMissing(Exception):
    """The pages were read and hold a script none of the chosen languages reads (Greek in a book
    read as English only): stop before the slow stages, which would build on misreadings (Beaux,
    Thomson's Athanasius: 39,468 glyph "styles" and a fonts stage of hours)."""

    def __init__(self, codes: list[str], found: dict[str, int]):
        self.codes, self.found = codes, found
        super().__init__("This book has " + found_words(found) + " that the chosen languages don't read.")


def found_words(found: dict[str, int]) -> str:
    return ", ".join(f"{script} ({n:,} words)" for script, n in found.items())


class Project:
    def __init__(self, workspace: Path, source: Path | None = None, kept: bool | None = None,
                 choices: dict | None = None):
        """`kept` False: a new folder for a book not (yet) wanted as a project; `choices`: settings a
        new folder starts from (`last_choices`)."""
        self.workspace = Path(workspace)
        new = not (self.workspace / "project.json").is_file()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.settings = self._load_settings()
        self.remembers = False  # the app's: its choices become the next book's (`remember_choices`)
        self.on_kept: Callable[["Project"], None] | None = None  # told when the project is first kept
        if new and choices:
            for k, v in choices.items():
                if k in CHOICES:
                    setattr(self.settings, k, v)
        if new and kept is not None:
            self.settings.kept = kept
        if source is not None:
            self.settings.source = str(Path(source).resolve())
            if not self.settings.name:
                self.settings.name = Path(source).stem
        if source is not None or (new and (kept is not None or choices)):
            self.save_settings()

    @classmethod
    def for_scan(cls, scan: Path, keep: bool = True, choices: dict | None = None) -> "Project":
        """The scan's project: an older one beside the scan keeps working; otherwise the one
        recorded in Ectype's projects folder, or a new folder there (see `find_for_scan`). With
        `keep` False a new folder is not kept until `keep` is called (the app's way)."""
        scan = Path(scan)
        found = find_for_scan(scan)
        if found is not None:
            return cls(found, scan)
        return cls(_new_project_folder(scan, keep), scan, kept=keep, choices=choices)

    @classmethod
    def scratch(cls, choices: dict | None = None) -> "Project":
        """The app's project before a scan is chosen: a folder not kept, holding only the choices."""
        return cls(_new_project_folder(Path("Untitled"), keep=False), kept=False, choices=choices)

    def kept(self) -> bool:
        return self.settings.kept

    def keep(self) -> bool:
        """Keep this project (its readings and corrections stay, for Review and training): marked
        kept and recorded in the projects index. True when it wasn't kept before."""
        if self.settings.kept:
            return False
        self.settings.kept = True
        self.save_settings()
        if self.settings.source and projects_dir() in self.workspace.parents:
            index = _read_index()
            index[_scan_key(Path(self.settings.source))] = self.workspace.name
            _write_index(index)
        if self.on_kept:
            self.on_kept(self)
        return True

    def discard(self) -> bool:
        """Delete the folder of a project never kept (the book is closed). True when it went."""
        if self.settings.kept or not (self.workspace / "project.json").is_file():
            return False
        shutil.rmtree(self.workspace, ignore_errors=True)
        return not self.workspace.exists()

    @staticmethod
    def find_for_scan(scan: Path) -> Path | None:
        return find_for_scan(scan)

    # -- settings and overrides -------------------------------------------------

    def _load_settings(self) -> Settings:
        path = self.workspace / "project.json"
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            return Settings(**{k: v for k, v in data.items() if k in Settings.__dataclass_fields__})
        return Settings()

    def save_settings(self) -> None:
        report.write_json(self.workspace / "project.json", asdict(self.settings))
        if self.remembers:
            remember_choices(self.settings)

    @property
    def overrides_path(self) -> Path:
        return self.workspace / "overrides.json"

    def overrides(self) -> dict[str, dict]:
        if self.overrides_path.is_file():
            return json.loads(self.overrides_path.read_text(encoding="utf-8"))
        return {}

    def _set_override(self, page: int, key: str, value) -> None:
        data = self.overrides()
        entry = data.setdefault(str(page), {})
        if value is None:
            entry.pop(key, None)
        else:
            entry[key] = value
        if not entry:
            data.pop(str(page))
        report.write_json(self.overrides_path, data)

    def set_split(self, page: int, x: int | bool | None) -> None:
        """Split source page at x (in the upright image), False for no split, None for automatic."""
        self._set_override(page, "split", x)

    def set_rotation(self, page: int, clockwise: int | None) -> None:
        self._set_override(page, "rotate", None if clockwise is None else clockwise % 360)

    def reset_page(self, page: int) -> None:
        data = self.overrides()
        data.pop(str(page), None)
        report.write_json(self.overrides_path, data)

    # -- what the workspace holds ----------------------------------------------

    def sources(self) -> list[dict]:
        """Source pages as preprocessing saw them (orientation, split, review thumbnail)."""
        path = self.workspace / "preprocess" / "preprocess.json"
        return json.loads(path.read_text(encoding="utf-8"))["sources"] if path.is_file() else []

    def pages(self) -> list[str]:
        return sorted(p.stem for p in (self.workspace / "pages").glob("p*.png"))

    def page_image(self, page: str) -> Path:
        return self.workspace / "pages" / f"{page}.png"

    def ocr(self, page: str):
        from .ocr import OcrPage

        path = self.workspace / "ocr" / f"{page}.ocr.json"
        return OcrPage.from_json(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else None

    def output_pdf(self) -> Path | None:
        if self.settings.mode == "plaintext" and not self.manuscript():
            return None  # this mode makes no PDF
        folder = "textlayer" if self.manuscript() else OUTPUT_FOLDER.get(self.settings.mode, "traced")
        name = (self.settings.name or self.workspace.name) + ".pdf"
        path = self.workspace / folder / name
        return path if path.is_file() else None

    def text_destination(self) -> tuple[Path, str]:
        """Where the Plain text mode writes: beside the scan with its name (Treatise 01.pdf ->
        Treatise 01.txt), unless a text file Ectype didn't write is already there; then in
        <workspace>/plaintext/, with the reason. (No scan: there too.)"""
        from .plaintext import companion, default_path, is_ours

        fallback = default_path(self.workspace, self.settings.name or self.workspace.name)
        if self.settings.source and Path(self.settings.source).parent.is_dir():
            beside = companion(Path(self.settings.source))
            if not beside.exists() or is_ours(beside):
                return beside, ""
            return fallback, f"{beside.name} is already there and wasn't written by Ectype, so the text is in {fallback}"
        return fallback, ""

    def output_text(self) -> Path | None:
        """The plain text the Plain text mode's run wrote, if it is there."""
        path = self.text_destination()[0]
        return path if path.is_file() else None

    def write_text(self, dest: Path | None = None, layout=None, form: str | None = None,
                   page_markers: bool | None = None, keep_heads: bool | None = None,
                   keep_marks: bool | None = None) -> dict:
        """The book's OCR text (as corrected in Review) as a .txt file at dest (default
        `text_destination`), in the saved text choices unless given, led by the line that marks it
        as Ectype's (plaintext.header_line)."""
        from .plaintext import header_line, write_text

        s = self.settings
        note = ""
        if dest is None:
            dest, note = self.text_destination()
        scan = Path(s.source).name if s.source else (s.name or self.workspace.name)
        keep = s.text_keep_marks if keep_marks is None else keep_marks
        out = write_text(self.workspace, Path(dest), layout, form=form or s.text_form, keep_marks=keep,
                         page_markers=s.text_page_markers if page_markers is None else page_markers,
                         keep_heads=s.text_keep_heads if keep_heads is None else keep_heads,
                         header=header_line(scan, s.lang, keep_marks=keep))
        out["note"] = note
        return out

    def corrected(self, page: str) -> set[tuple[int, int]]:
        path = self.workspace / "corrections" / f"{page}.json"
        if not path.is_file():
            return set()
        return {(e["line"], e["word"]) for e in json.loads(path.read_text(encoding="utf-8")) if not e.get("deleted")}

    def suspects(self) -> list[dict]:
        path = self.workspace / "cluster" / "clusters.json"
        return json.loads(path.read_text(encoding="utf-8")).get("suspects", []) if path.is_file() else []

    def suspect_words(self) -> dict[str, set[tuple[int, int]]]:
        from .review import _flags

        return _flags(self.workspace)

    def style_sheets(self) -> list[Path]:
        return sorted((self.workspace / "cluster").glob("style-*.png"), key=lambda p: int(p.stem.split("-")[1]))

    # -- actions -----------------------------------------------------------------

    def correct(self, page: str, line: int, word: int, text: str, span: tuple[int, int] | None = None,
                box: list[int] | None = None, style: dict | None = None) -> dict:
        from .review import correct

        self.keep()
        return correct(self.workspace, page, line, word, text, span, box, style)

    def word_styles(self, page: str) -> dict[tuple[int, int], dict]:
        """Each word's style on a page: italic as detected (the glyph grouping's), and what was
        set in Review over it (italic, bold, small capitals)."""
        from .review import word_styles

        out: dict[tuple[int, int], dict] = {}
        clusters, seg = self.workspace / "cluster" / "clusters.json", self.workspace / "segment" / f"{page}.seg.json"
        if clusters.is_file() and seg.is_file():
            italic = {u: g["italic"] for g in json.loads(clusters.read_text(encoding="utf-8"))["glyphs"]
                      for p, u in g["instances"] if p == page}
            votes: dict[tuple[int, int], list[bool]] = {}
            for u in json.loads(seg.read_text(encoding="utf-8"))["units"]:
                if u["id"] in italic and u["text"].isalpha():
                    votes.setdefault((u["line"], u["word"]), []).append(italic[u["id"]])
            out = {k: {"italic": sum(v) * 2 > len(v)} for k, v in votes.items()}
        for k, st in word_styles(self.workspace, page).items():
            out.setdefault(k, {}).update(st)
        return out

    def delete_word(self, page: str, line: int, word: int) -> dict:
        from .review import delete_word

        self.keep()
        return delete_word(self.workspace, page, line, word)

    def add_word(self, page: str, box: list[int], text: str) -> dict:
        from .review import add_word

        self.keep()
        return add_word(self.workspace, page, box, text)

    def stages(self) -> list[str]:
        if self.manuscript():
            return STAGES_MANUSCRIPT
        return STAGES.get(self.settings.mode, STAGES_TRACED)

    def update_stage(self) -> str:
        """Where to start again after OCR corrections: the stage after OCR (reading)."""
        stages = self.stages()
        read = "read" if self.manuscript() else "ocr"
        return stages[stages.index(read) + 1] if read in stages else stages[-1]  # Pages only reads nothing

    # -- Manuscript Mode (manuscript.py) -------------------------------------------------

    def manuscript(self) -> bool:
        return self.settings.script == "manuscript"

    def set_script(self, script: str) -> None:
        """Print or Manuscript Mode. Each keeps its own languages; pages are read again on the next run."""
        self.settings.script = "manuscript" if script == "manuscript" else "print"
        self.save_settings()

    def set_hands(self, lang: str, hand_ids: list[str]) -> None:
        """The hands a manuscript language is read with, in order; the language is chosen while it has one."""
        s = self.settings
        s.hands = {**s.hands, lang: list(hand_ids)}
        if hand_ids and lang not in s.ms_languages:
            s.ms_languages = s.ms_languages + [lang]
        if not hand_ids:
            s.hands.pop(lang, None)
            s.ms_languages = [c for c in s.ms_languages if c != lang]
        self.save_settings()

    def set_hand_reading(self, how: str) -> None:
        from .manuscript import EVERY, UNSURE

        self.settings.hand_reading = EVERY if how == EVERY else UNSURE
        self.save_settings()

    def correct_line(self, page: str, index: int, text: str) -> dict:
        from .manuscript import correct_line

        self.keep()
        return correct_line(self.workspace, page, index, text, self.settings, self.book())

    def manuscript_corrections(self) -> int:
        """Lines corrected or confirmed in this manuscript."""
        from .manuscript import corrections_of

        return sum(len(corrections_of(self.workspace, p)) for p in self.pages())

    def train_manuscript(self, progress: Progress | None = None) -> list[str]:
        """Train the book's hands on their corrected lines and the line-finding on its changed lines."""
        from .manuscript import train_book
        from .training import Progress as Bar

        progress = progress or (lambda stage, msg: None)
        bar = Bar(lambda msg: progress("train", msg), lambda f: progress("fraction", f"{f:.4f}"))
        self.keep()
        return train_book(self.workspace, self.settings, bar)

    def choose_sample(self, n: int = 5, pages: list[str] | None = None) -> list[str]:
        """"Train for this book": the pages to correct first (given, or n at random from the middle)."""
        from .manuscript import sample_pages

        self.keep()
        self.settings.sample = sorted(pages) if pages is not None else sample_pages(self.pages(), n)
        self.save_settings()
        return self.settings.sample

    def read_pages(self, pages: list[str], progress: Progress | None = None) -> dict:
        """Read some pages again (after their lines were changed in Review), and remake their OCR files."""
        from . import updates
        from .manuscript import read_workspace

        return read_workspace(self.workspace, self.settings, all_cores=updates.all_cores(updates.load_settings()),
                              pages=pages)

    def languages(self) -> list[str]:
        """The OCR languages chosen. A per-book model of an earlier version counts as the
        language it was trained for: the trained models now stand behind the languages."""
        from .languages import split
        from .models import stock_code

        out = []
        for code in split(self.settings.lang):
            code = stock_code(code)
            if code not in out:
                out.append(code)
        return out

    def set_languages(self, codes: list[str]) -> None:
        """OCR languages, in order (the first is the main one). Pages are read again on
        the next run."""
        from .languages import join

        self.settings.lang = join(codes)
        self.save_settings()

    def unread_scripts(self) -> dict[str, int]:
        """Words found in scripts none of the OCR languages covers, by script (last OCR run)."""
        path = self.workspace / "ocr" / "ocr.json"
        return json.loads(path.read_text(encoding="utf-8")).get("unread_scripts", {}) if path.is_file() else {}

    def language_suggestions(self) -> list[str]:
        """Languages to offer for those scripts (not ones chosen, or declined for this project)."""
        from .scripts import suggest

        path = self.workspace / "ocr" / "ocr.json"
        pages = [r.get("unread_scripts") or {} for r in json.loads(path.read_text(encoding="utf-8"))["pages"]] \
            if path.is_file() else []
        return [lang for lang in suggest(self.unread_scripts(), self.languages(), pages)
                if lang not in self.settings.declined_languages]

    def missing_languages(self) -> tuple[list[str], dict[str, int]] | None:
        """(languages to add, {script: words} they would read), or None when nothing is missing."""
        from .scripts import SUGGEST

        codes = self.language_suggestions()
        if not codes:
            return None
        found = {script: n for script, n in self.unread_scripts().items()
                 if (SUGGEST.get(script) or ("eng" if script == "Latin" else None)) in codes}  # Latin: English, as suggest()
        return codes, found

    def decline_languages(self, codes: list[str]) -> None:
        self.settings.declined_languages = sorted(set(self.settings.declined_languages) | set(codes))
        self.save_settings()

    def corrected_lines(self) -> int:
        """Lines corrected in Review."""
        from .train import training_pairs

        return len(training_pairs(self.workspace))

    def corrected_words(self) -> int:
        """Words corrected into another script than the main text's."""
        from .train import training_pairs

        return len(training_pairs(self.workspace, words=True))

    def base_language(self) -> str:
        """The main OCR language."""
        return self.languages()[0]

    def book(self) -> str:
        return self.settings.name or self.workspace.name

    def sync_pool(self) -> dict[str, int]:
        """Add this project's corrections to the languages' training pools (pool.py)."""
        from .pool import sync_workspace

        return sync_workspace(self.workspace, self.book(), self.languages())

    def trainable(self) -> list[tuple[str, int]]:
        """The chosen languages with enough in their pools to train: (code, images)."""
        from .training import MIN_ITEMS, trainable

        self.sync_pool()
        out = []
        for code in self.languages():
            n = trainable(code)
            if n >= MIN_ITEMS:
                out.append((code, n))
        return out

    def train_model(self, progress: Progress | None = None, mode: str = "auto") -> list[dict]:
        """Train the chosen languages' models from their pools (training.py): each language's
        general model, and its typeface families' (mode: "auto", a quick update when little is
        new; "full", afresh). Then find which reads this book best."""
        from .train import TrainingError
        from .training import MIN_ITEMS, Progress, choose_for_workspace, train_languages

        progress = progress or (lambda stage, msg: None)
        say = lambda msg: progress("train", msg)  # noqa: E731
        self.keep()
        plan = self.trainable()
        if not plan:
            raise TrainingError(f"Nothing to train yet: each language needs at least {MIN_ITEMS} corrected lines or "
                                "words in its pool. Correct more in Review (every project's corrections count).")
        bar = Progress(say, lambda f: progress("fraction", f"{f:.4f}"))
        done = train_languages([code for code, _ in plan], bar, mode=mode)  # side by side
        failed = {code: r for code, r in done.items() if isinstance(r, Exception)}
        if len(failed) == len(done):
            raise next(iter(failed.values()))
        reports = [r if not isinstance(r, Exception) else {"code": code, "mode": mode, "general": {"installed": False},
                                                           "families": {}, "lines": [f"{code}: {r}"]}
                   for code, r in done.items()]
        chosen = choose_for_workspace(self.workspace, self.book(), self.languages(), say)
        for r in reports:
            r["chosen"] = chosen.get(r["code"])
        return reports

    def has_corrections(self) -> bool:
        return any((self.workspace / "corrections").glob("*.json"))

    def run(self, start: str = "preprocess", progress: Progress | None = None,
            fraction: Callable[[float], None] | None = None, stop: StopFlag | None = None) -> Path | None:
        """Run the pipeline from `start` to the output PDF. Stages before it keep their results.
        `fraction(f)` reports how much of the run is done, from 0 to 1, page by page. `stop`:
        when requested, the run ends with Stopped at the next page (or stage); what was
        finished stays."""
        progress = progress or (lambda stage, msg: None)
        fraction = fraction or (lambda f: None)
        stages = self.stages()
        if start not in stages:
            raise ValueError(f"unknown stage {start!r}; choose from {', '.join(stages)}")
        ws = self.workspace
        s = self.settings
        running = stages[stages.index(start):]
        whole = sum(STAGE_WEIGHT.get(st, 10) for st in running)
        before = 0.0
        fraction(0.0)
        for stage in running:
            weight = STAGE_WEIGHT.get(stage, 10)

            if stop:
                stop.check()

            def on_page(done: int, total: int, stage=stage, weight=weight, before=before) -> None:
                if stop:
                    stop.check()
                fraction((before + weight * done / max(1, total)) / whole)
                if stage in ("ocr", "segment") or done == total:
                    progress(stage, f"page {done} of {total}")

            def on_work(done: int, total: int, what: str, stage=stage, weight=weight, before=before) -> None:
                # Inside a long stage (cluster, fonts): the bar moves by the stage's own measure,
                # and a message every few seconds says where it is.
                if stop:
                    stop.check()
                if stage == "cluster":
                    from .cluster import overall_fraction

                    part = overall_fraction(what, done, total)
                else:
                    part = done / max(1, total)
                fraction((before + weight * part) / whole)
                now = time.monotonic()
                if done >= total or now - last_said.get(stage, -99.0) >= 3.0:
                    last_said[stage] = now
                    progress(stage, f"{what}: {done:,} of {total:,}")

            last_said: dict[str, float] = {}
            progress(stage, "running")
            if stage == "preprocess":
                if not s.source or not Path(s.source).is_file():
                    raise FileNotFoundError("no scan to preprocess; open a scan first")
                from .preprocess import preprocess

                if s.mode == "pages" and not self.manuscript() and not (s.split_spreads or s.orient or s.deskew):
                    raise ValueError("Pages only needs at least one of: split spreads, straighten (deskew), "
                                     "turn pages upright")
                out = preprocess(Path(s.source), ws, keep_spreads=not s.split_spreads, overrides=self.overrides(),
                                 on_page=on_page, orient=s.orient, deskew=s.deskew)
                msg = f"{len(out['sources'])} source pages -> {len(out['pages'])} pages"
            elif stage == "ocr":
                from .ocr import ocr_pages

                out = ocr_pages(ws / "pages", ws / "ocr", lang=s.lang, on_page=on_page)
                msg = f"{sum(r['words'] for r in out['pages'])} words"
                if out["unread_scripts"]:
                    from .languages import name

                    found = ", ".join(f"{script} ({n} words)" for script, n in out["unread_scripts"].items())
                    msg += f"; words in scripts the OCR languages don't cover: {found}"
                    if out["suggest_languages"]:
                        msg += "; add " + ", ".join(name(c) for c in out["suggest_languages"])
                if s.mode in ("traced", "substitute") and not self.manuscript():
                    missing = self.missing_languages()
                    if missing:
                        progress(stage, msg)
                        raise LanguagesMissing(*missing)
            elif stage == "read":
                from . import updates
                from .manuscript import read_workspace

                out = read_workspace(ws, s, on_page=on_page, all_cores=updates.all_cores(updates.load_settings()))
                msg = (f"{out['lines']} lines on {out['pages']} pages; {out['unsure']} unsure"
                       + (f", {out['disagree']} read differently by the hands" if out["disagree"] else ""))
            elif stage == "segment":
                from .segment import segment_workspace

                out = segment_workspace(ws, on_page=on_page)
                msg = f"{sum(r['units'] for r in out['pages'])} glyph units"
            elif stage == "cluster":
                from .cluster import cluster_workspace

                out = cluster_workspace(ws, progress=on_work)
                msg = f"{len(out['glyphs'])} glyphs in {len(out['styles'])} styles; {len(out['suspects'])} probable misreadings"
            elif stage == "fonts":
                from .fontbuild import build_workspace_fonts

                out = build_workspace_fonts(ws, family=f"Ectype {s.name or ws.name}", progress=on_work)
                bad = [st["style"] for st in out["styles"] if st["validation"]["ots"] not in ("pass", "not installed")]
                msg = f"{len(out['styles'])} fonts" + (f"; validation problems in styles {bad}" if bad else ", all valid")
            elif stage == "plaintext":
                out = self.write_text()
                msg = (f"{out['chars']:,} characters, {out['paragraphs']} paragraphs, {out['notes']} notes: {out['text']}"
                       + (f" ({out['note']})" if out["note"] else ""))
            elif stage == "textlayer":
                from .textlayer import textlayer_workspace

                out = textlayer_workspace(ws, out_name=s.name or None, image=s.page_image, on_page=on_page)
                msg = f"{out['bytes']:,} bytes; {out['words']} words as an invisible text layer" + _size_note(out)
            elif stage == "pages":
                from .textlayer import pages_workspace

                out = pages_workspace(ws, out_name=s.name or None, image=s.page_image, on_page=on_page)
                msg = f"{out['bytes']:,} bytes; {len(out['pages'])} pages" + _size_note(out)
            elif stage == "traced":
                from .traced import traced_workspace

                out = traced_workspace(ws, out_name=s.name or None, image=_redrawn(s.page_image), on_page=on_page)
                msg = f"{out['bytes']:,} bytes; {out['words']} words as text, {out['fallback_words']} left as image"
            else:
                from .substitute import substitute_workspace
                from .synth import find_font

                out = substitute_workspace(ws, find_font(s.font or None), out_name=s.name or None,
                                           image=_redrawn(s.page_image), on_page=on_page)
                msg = f"{out['bytes']:,} bytes"
            progress(stage, msg)
            before += weight
            fraction(before / whole)
        if s.mode == "plaintext" and not self.manuscript():
            return self.output_text()
        pdf = self.output_pdf()
        placed = self.place_pdf(pdf) if pdf is not None else None
        if placed is not None:
            progress("pdf", f"saved beside the scan: {placed}")
        return placed or pdf

    def place_pdf(self, pdf: Path) -> Path | None:
        """A copy of the finished PDF beside the scan (Beaux: "The OCR'd PDF should just go next
        to the current one"), or None when there is no scan folder to put it in."""
        if not self.settings.source:
            return None
        scan = Path(self.settings.source)
        if not scan.parent.is_dir():
            return None
        try:
            return beside_scan(pdf, scan, SUFFIX.get(self.settings.mode, "OCR") if not self.manuscript() else "OCR")
        except OSError:
            return None

    # -- IDML ---------------------------------------------------------------------

    def _stale(self, stage: str) -> bool:
        """True when a stage's results are missing, or were not made from what is there now: each
        page's segmentation from its image, reading and the program's code (`segment.seg_fresh`);
        the glyph groups from every page's reading, segmentation and Review styles
        (`cluster.inputs_stamp`, kept in clusters.json)."""
        ws = self.workspace
        if stage == "segment":
            from .segment import seg_fresh

            return any(not seg_fresh(ws, p.name.removesuffix(".ocr.json")) for p in (ws / "ocr").glob("*.ocr.json"))
        from .cluster import inputs_stamp

        try:
            kept = json.loads((ws / "cluster" / "clusters.json").read_text(encoding="utf-8")).get("inputs")
        except (OSError, ValueError, AttributeError):
            return True
        return not isinstance(kept, str) or kept != inputs_stamp(ws)

    def prepare_idml(self, progress: Progress | None = None, match_fonts: bool = True) -> dict:
        """What an IDML export needs beyond the OCR: segmentation and glyph styles (for
        slant, running heads and font matching), then the page layout and (match_fonts, for
        Facsimile) the fonts most like the scan's. No glyph tracing. Returns {"layout", "matches"}."""
        progress = progress or (lambda stage, msg: None)
        if not self.pages() or not any((self.workspace / "ocr").glob("*.ocr.json")):
            raise FileNotFoundError("no OCR yet; run the pipeline first")
        ws = self.workspace
        if self._stale("segment"):
            from .segment import segment_workspace

            progress("segment", "running")
            out = segment_workspace(ws)
            progress("segment", f"{sum(r['units'] for r in out['pages'])} glyph units")
        if self._stale("cluster"):
            from .cluster import cluster_workspace

            progress("cluster", "running")
            said = [-99.0]

            def on_work(done: int, total: int, what: str) -> None:
                now = time.monotonic()
                if done >= total or now - said[0] >= 3.0:
                    said[0] = now
                    progress("cluster", f"{what}: {done:,} of {total:,}")

            out = cluster_workspace(ws, progress=on_work)
            progress("cluster", f"{len(out['glyphs'])} glyphs in {len(out['styles'])} styles")
        from .fontmatch import match_styles, write_matches
        from .layout import build_layout

        progress("layout", "running")
        layout = build_layout(ws)
        progress("layout", f"{sum(len(p.blocks) for p in layout.pages)} text blocks on {len(layout.pages)} pages")
        if not match_fonts:
            return {"layout": layout, "matches": None}
        progress("fonts", "comparing the scan's letters with the installed fonts")
        matches = match_styles(ws, layout, progress=lambda msg: progress("fonts", msg))
        write_matches(ws / "cluster" / "font-matches.json", matches)
        return {"layout": layout, "matches": matches}

    def export_idml(self, dest: Path, options=None, prepared: dict | None = None,
                    progress: Progress | None = None) -> dict:
        """Export to dest (an .idml path): the export folder is dest's name beside it,
        holding the IDML and its Links, as docx-to-idml writes them."""
        from .idml import export_idml

        dest = Path(dest)
        prepared = prepared or self.prepare_idml(progress)
        if progress:
            progress("idml", "reflow: writing the manuscript and running docx-to-idml" if options is None or
                     options.mode == "reflow" else "facsimile: laying out the pages")
        out = export_idml(self.workspace, dest.parent, dest.stem, options, prepared["layout"], prepared["matches"],
                          lang=self.settings.lang)
        if progress:
            progress("idml", out["idml"])
            for line in out.get("report", []):
                progress("idml", line)
        return out

    def export(self, dest: Path) -> Path:
        pdf = self.output_pdf()
        if pdf is None:
            raise FileNotFoundError("nothing to export yet; run the pipeline first")
        dest = Path(dest)
        shutil.copyfile(pdf, dest)
        return dest
