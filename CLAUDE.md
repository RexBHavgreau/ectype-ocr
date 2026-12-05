# Ectype OCR: notes for Claude

Read this first in every session. It carries what earlier sessions learned, so nothing has to be
rediscovered. Work to be done: `TASKS.md`. Background: `docs/releasing.md` (releases),
`docs/idml.md` (training, IDML), `README.md`, `docs/history/original-plan.md` (the first
design, October 2026: goals, the Acrobat analysis, prior art, the attribution rule; history,
not current).

## Keep this file current (standing rule)

Whenever a major problem or decision comes up, add it here **at the time**, in the same commit as
the fix or change, not at the end of the session. "Major" means anything a later session would
otherwise have to rediscover: a failure's real cause, a workaround, a design choice and why, a
convention, the user's preferences, plans for a coming version. Keep entries short (what, why,
where in the code). Update or remove an entry when it stops being true; move finished plans out
of "Planned".

## Tasks and other agents (Beaux, 2026-11-16)

- Beaux wants Claude's strongest model used as the **project manager**, and cheaper agents
  (smaller Claude models, GitHub Copilot from their Microsoft subscription, Qwen) to do the
  routine work. `TASKS.md` is the shared list (it took `PLAN.md`'s place); `AGENTS.md` is
  the short rule sheet every agent reads (Copilot and most tools read that name by
  themselves; `QWEN.md` and `.github/copilot-instructions.md` only point to it).
- **A Claude session here is the manager**: at the start, read `TASKS.md` (its last section
  is the manager's guide); check work marked "For review"; write new work as tasks a small
  model can do from the task text alone; keep for itself what the guide lists (kept data,
  downloads, threads, Qt lifetimes, anything judged by eye). Delegate before doing.
- Planned work lives in `TASKS.md` only ("For Claude", "Waiting for Beaux", "Later"). This
  file keeps what was learned and decided; when a task is finished, its lesson comes here and
  the task becomes one line under Done there.
- Other agents may not edit this file; the manager adds their lessons when checking their work.
- An agent running on Beaux's PC can do what a cloud session can't (run on Windows, reach
  ebible.org and Zenodo, try the installed app): give it those tasks.
- **First round (2026-11-16)**: Beaux ran T-001, T-002 (ChatGPT), T-005, T-006 (Copilot on
  their PC) and merged them the same day, before a manager's check; all four were sound.
  What it taught, now in the guide in `TASKS.md`: a worker uses whatever machine it has
  (T-006 ran on Python 3.14 with no Tesseract, so its 80 failures are mostly the setup, not
  faults; ChatGPT had no checkout and couldn't run commands), so a task must say what the
  machine needs and to stop without it; and T-005 could only pass by changing a test that
  asserted the download was off, so search `tests/` for a value before writing a task that
  changes it. Real leads from the Windows run are in T-012. Two were test faults fixed at
  the check: `test_lossless_background…` rewrote a PDF its helper still held open (Windows
  refuses), and the Van Dyck test's name and its "Tanzil is never asked" check.
- **Which Python** (Beaux asked, 2026-11-16, after T-003 was stopped for having 3.13):
  Ectype does not need an old Python. `pyproject.toml` asks for 3.10 or later; the whole
  suite passes on 3.13 (the cloud sessions' Python; 270 passed); 3.12 is only what
  `release.yml` and `ci.yml` build and test with. 3.14 is the one not ready: on Beaux's PC
  the traced-font tests ended in an access violation in vtracer (T-006; to be looked at in
  T-012). The "must be 3.12" rule in `AGENTS.md` was the manager's overcorrection after
  T-006 and is gone; document tasks need no setup at all.
- **Tests on Windows** (T-012, 2026-11-17; `windows` job in `ci.yml`, report in
  `docs/windows-tests-ci.md`): windows-latest, Python 3.12, Tesseract from Chocolatey with
  the training tools from MSYS2 (as `release.yml`), FriBiDi from MSYS2 beside Python and
  Pillow (so raqm works), FreeFont/Liberation/DejaVu in the user's font folder, Ectype IDML
  and Java as on Linux; `PYTHONFAULTHANDLER=1`, and after a crash each test file is run on
  its own. First result: 289 passed, 1 failed, 3 skipped, no crash; after the fix below it
  passed whole and the job is **required** (no `continue-on-error`). So the 80 failures on Beaux's
  PC (T-006) were its setup (no Tesseract, no fonts, Python 3.14); **the vtracer access
  violation does not happen on 3.12**, only on 3.14. Tests made portable: bytes not
  `read_text` where the file has CRLF on Windows (`test_stamps`), fonts found through
  `resources.font_index` not Linux paths (`test_substitute`), `encoding=` (`test_synth_compare`).
  **The one real fault: the window couldn't be narrowed** (least width 771 px on Linux, 1582
  on the runner, whose offscreen Qt font sets everything about twice as wide): Review's two
  colour legends were single unwrappable lines and Manuscript Review's buttons a fixed row.
  The legends now wrap and those buttons are a `FlowLayout` (536 px on Linux; the widest
  parts left are Review's correction bar, 532, and the Spreads tab, 521). The test compares a
  very wide window (2600) with a narrow one, since pixel widths depend on the machine's
  font, and guards the least width against the button row's (`< 2.2x`). **Lesson**: a
  `QLabel` that can't wrap, or a row of buttons in a plain `QHBoxLayout`, sets the least
  width of the whole window, through the tab widget, even from a tab not in view.
- **Rashi script is not untrained** (Beaux, 2026-11-16, correcting TASKS.md and the dated
  evaluation in `docs/`): they have at least one Rashi font and trained Hebrew on it with
  Train from fonts (Rashi uses the same Unicode letters as square Hebrew, so it trains
  `heb`); Beaux takes that to be why Ectype read the Rashi type in the Ben Ze'ev grammar
  (`corpus/Pages from Grammar_Hebrew - talmudlashonibrg00lb.pdf`). Not measured. Don't
  describe Rashi as having no model.
- **Stripping a bad text layer** (Beaux, 2026-11-16: a PDF with no OCR text layer, command
  line only; done 2026-11-17, `striptext.py`, `ectype strip-text PDF… [-o] [--all]`): a new
  PDF beside the old ("<name> - no text.pdf", "(2)" … if taken), never the PDF itself, never
  over an existing file; nothing written when there is nothing to remove. Only *invisible*
  text (text mode 3, followed through `Tr` and `q`/`Q`) goes by default, since visible type
  is the page's look in ClearScan and Ectype's traced PDFs (`--all` takes that too); a text
  block (BT … ET) holding both kinds is left whole ("mixed": the visible words' place
  depends on the hidden ones). Forms (and forms inside them) are done too, each once; a
  form's text mode is taken to start at 0. **Lesson**: the PG 82 extract in corpus/ shows text
  *outside* any BT … ET (after an ET with no new BT; not allowed, but viewers read it), which
  the first version left in: such text is handled on its own, and the tests written ahead
  (made-up PDFs) hadn't caught it, only the run on real scans did. Fonts no longer used are left in the file. Tried
  on the corpus: the grammar, PG 82, Patrologiæ and Origenes 5 extracts and Ectype's own
  text-layer PDF of Young all come out looking the same with no text left; the Acrobat
  ClearScan Young (visible type only) is left alone with a note. Its tests
  (`tests/test_striptext.py`) were written with the task, before the code.
- **Text encodings** (from that run): `src/` already stated UTF-8 for every file it reads
  or writes; other programs' output read with `text=True` now does too (T-010, done;
  `tests/test_text_encoding.py` keeps it so; `converter.py` is left out of it until T-013).
  Still open: the tests' own `read_text()` (T-011).
- **Second round (2026-11-16)**: T-003, T-004 (ChatGPT, documents) and T-010 (Copilot, code
  with a test given in the task) merged by Beaux and checked after: all sound, nothing
  invented, T-010's test file identical to the one in the task. Giving the test's text in
  the task worked. Added "a list only" tasks (T-016, T-017: a worker measures or compares
  and writes a report, changing nothing), which suit cheap agents and feed the manager's
  next tasks.

- **False "words in other scripts"** (T-018, Beaux 2026-11-25: "Ectype always alleges to find
  words that are in other languages … it wrongly recognizes languages that aren't there"). The
  script detector (Tesseract OSD on one unsure word) guesses wildly and is no surer of a wrong
  guess than of a right one (about 2 on its scale for plain English called Devanagari and for
  real Hebrew alike), so its certainty can't be the test; nor can reading the word again alone
  (tried: a right English reading alone scores 0-50, and Greek invents "ΕΣ"/"ΕΝ" with false
  certainty, which replaced "ταῦ"; dropped). What tells them apart: (1) a word already read in a
  chosen script other than Latin isn't counted (the grammar: "עליהכם", "נקבות" called Latin or
  Devanagari; Latin is left out because Greek read as English comes out in Latin letters); (2)
  the book: each page keeps the words it counted (`OcrPage.unread_words`, [script, text]) and
  its surely read words (`known`, confidence `scripts.KNOWN_CONF` 85), and after all pages
  `scripts.reassess` drops a counted word whose `word_form` the book reads surely elsewhere
  ("secondary.", "been.", "class" on the Treatise); Greek read as English ("pywata", "Vedc.") is
  no such word and still counts (`test_detects_greek_and_hebrew_on_an_english_page` guards it).
  A simple "looks like an English word" test was tried and dropped: it passed "pywata" and
  "tauta". Mostly-figure words still count: Hebrew read as English comes out as figures.
  Measured: the grammar 34 -> 0 (no more "add English"), the Treatise 38 -> 22 (scattered scraps
  and figures; no language offered). Pages read before keep their counts (`unread_words` None).

## Working with Beaux

- Beaux is an editor and a Hebrew / Old Testament scholar, not a programmer. Reports: short,
  plain, no jargon; say what it means for them and what they need to do.
- Develop on the session's branch; commit and push there. Open a PR to `main` when work is ready;
  **merge only when Beaux says so.**
- Beaux pushes the release tags (`vX.Y.Z`) themself. A new feature is a minor version (0.4.0 added
  Train from fonts); fixes alone are a patch version. The version comes from the tag: no version
  number to edit in the code.
- No force pushes. (Commit messages and PRs carry no model names: a convention of the Claude
  Code setup, written here by an early session; Beaux never asked for it.)
- Beaux likes to keep tweaking on the branch before merging; they test on their own Windows
  machine (a cloud session can't attach a Windows folder) and correct real books in Review.
- UX: the Log is a record, not the main view. Work must not switch to the Log tab (progress has
  its own window); a finished run brings Review forward.

## Releasing

**Before naming the next version to Beaux, look up the latest release on GitHub** (other
sessions and agents release too: on 2026-11-25 the manager suggested v0.11.3 from memory when
v0.11.4 was out). The tag for 0.11.3 was written `v.0.11.3`; tags are `vX.Y.Z`.

**Attaching to the release** (v0.11.5, 2026-11-25: both programs built, then
`softprops/action-gh-release@v2` found the release and failed, "Unexpected error fetching GitHub
release", so nothing was attached, release.yml unchanged since v0.11.4): both jobs now attach with
GitHub's own `gh` (`packaging/attach_to_release.sh`: makes the release if missing, generated notes
if it has none, replaces same-named files, retries). **A tag whose run failed**: run the workflow by
hand with `release` = the tag (e.g. v0.11.5): it builds that tag's code and attaches both, with no
new tag needed.

Merge to `main`, Beaux tags it, `release.yml` builds and attaches `Ectype-OCR-<v>-Setup.exe` and
`Ectype-OCR-Kraken-<v>-win64.zip`. The Windows installer workflow also runs on a branch push, but only one
that changes packaging files (its `paths`); otherwise run it by hand (workflow_dispatch). Check it
passes (bundling, packaged-app smoke test, installer, Kraken engine) before asking to
merge. The `Tests` workflow's `kraken` job takes about 20 minutes.

## What each version brought (for release notes and for knowing what is where)

**0.5.0** (this session, from Beaux's testing of 0.4.0 on Driver's *Treatise*):
- *Reading more scripts and characters.* Train from fonts now has Latin (Clementine Vulgate),
  Syriac (Peshitta OT, ETCBC), Arabic (Qurʾān from Tanzil.net and the Smith–Van Dyck Bible)
  and Transliteration (trains English: SBL Hebrew made from the WLC, other Semitic, IPA,
  European accented letters, superscript note numbers and verse parts). Hebrew lines come with
  the Codex's accents, as grammars print them (֫ stress mark), or pointed only.
- *Training.* Quick update when little is new (minutes, not hours); Train afresh as a box;
  prepared lines cached, preparation and checks run side by side; upgrades keep models and
  the first training after upgrading can be quick.
- *Review.* Save unchanged confirms a word (green); punctuation at a word's edges is a box of
  its own; bigger correction text; stretch a word's box over a missed letter; Add a word;
  special characters (Ω: recent ones, and a floating character pane with search).
- *Traced PDF.* Every word drawn as type (doubtful words traced letter by letter, not left as
  grey images); italic i dots and broken letters kept; level baselines with old-style
  figures (footnote text no longer copies interleaved).
- *IDML.* Reflow (live) or Facsimile (static) asked first; Reflow skips font matching;
  Facsimile shows its fonts to confirm; Unicode superscripts set as superscript formatting;
  a damaged installed font no longer stops the export.
- *Smaller.* No false "add Hindi/Arabic" offers; work doesn't switch to the Log tab; a known
  text that can't be downloaded leaves only its language unavailable.
- *The Ectype icon* (`assets/ectype-icon` is the master; the PNGs 16–512 and the .ico are
  copied to `src/ectype/icons` as package data): both exes and the Kraken engine's
  (PyInstaller `icon=`), the window and taskbar (`gui.app_icon`, AppUserModelID
  `Ectype.EctypeOCR`), the installer (`SetupIconFile`), its uninstall entry (the exe's icon),
  and the Train Hebrew and Greek shortcut. Changing the icon: replace both copies.

**0.4.0**: Train from fonts in the app; the updater installs over the existing copy wherever it
is; the training pool keeps lines set again.

**0.5.1's work shipped as 0.5.0**: Beaux tagged main as v0.5.0 after both merges (0.5.0 had
not been tagged), so the release "0.5.0" holds everything below too.

**0.6.0** (style set in Review is a new feature, so a minor version):
- *Italic words drawn half upright* (Treatise p. 1: *past*, *future*, *perfect* came out with
  letters from upright and italic shapes mixed): `word_italics` took only slants of 7-18
  degrees for italic, tuned on Young (8-12) to keep upright "very" (22-24) out; Driver's italic
  measures 16-28, so it was "upright", and its letters joined upright clusters or stayed apart.
  The upper limit now follows the book (`cluster.italic_limit`: median of its leaning words
  + 10, at least 18; Young 20, Treatise 28); slants are kept per page and italics decided in
  `collect` for the whole book (`CACHE_VERSION` 2).
- *Style set in Review* (Beaux: the correction box had no formatting): **B** and ***I*** buttons
  and Ctrl+B / Ctrl+I, small capitals by Ctrl+Shift+K only (Beaux: rare, no button). The box
  shows the word in its style. Saved as the log entry's `style` ({italic, bold, smallcaps},
  `review.word_styles`, last wins), over detection: `cluster.collect` sets the word's instances
  (bold and small capitals are part of the grouping key, so they group apart; `Glyph.bold`,
  `.smallcaps`), layout's `LWord.bold/.smallcaps`, IDML `FontStyle` Bold / `Capitalization`
  SmallCaps, Word `<w:b/>`, `<w:smallCaps/>`. Detected italic is shown on selecting a word
  (`Project.word_styles`).

**0.6.1** (a fix):
- *Arabic not offered for any font* (Beaux, 0.5.0: Times New Roman showed "—" for Arabic): the
  Arabic texts hadn't downloaded (Tanzil's form, untested from the cloud), and the window gave
  every font "—" without saying why. The Qurʾān now comes first from a verbatim copy of
  Tanzil's "simple" text in a public repository (`texts.QURAN_URL`, rizaumami/quran-epub at a
  fixed commit; SHA-1 16d8abb3, Tanzil's 2019 download), tested from here; Tanzil's form is the
  fallback. Tanzil's notice is kept in the cached copy (its terms), skipped when read. The
  Qurʾān uses only U+0621-0652, which Times New Roman has. A language whose text couldn't be
  downloaded is marked "(no text)" in the font table, and the status line says why
  (`support(failed=)`). Arabic uses the Qurʾān alone if Van Dyck's download fails (Van Dyck
  was switched on on 2026-11-16, see "Tasks and other agents").

**0.6.2** (Beaux agreed; from a training on v0.5.0 that ran 4+ hours):
- *Why it was slow*: Hebrew trained **77 typeface families**, nearly one per font set in Train
  from fonts (a font's 360-400 lines pass `FAMILY_MIN` 200 alone), each trained and checked in
  turn; Greek's pool held **149,600 lines**, and `pool.items` opened each line's .gt.txt and
  checked its .png (about 2 million file openings per training, each scanned by Defender:
  0.3% CPU, only Ectype OCR.exe in Task Manager), and would then have trained hundreds of
  single-font families. Short-lived tesseract.exe shown "Suspended" were line preparation.
- *Pool text in the index*: each line's text is in index.json (`pool.Writer.add`); an older
  pool reads its .gt.txt files once and keeps them (`pool.items`). A training reads the pool
  once (`train_language` passes its items to `plan` / `known_items`).
- *Families only for real books*: a family made of fonts alone (every book's `source`
  "synthetic") isn't trained; its lines still train the general model.
- *Progress bar and timer*: `training.Progress` (messages, and `fraction` within a stage's
  `part(lo, hi)`; `shares(n)` for parts side by side, the bar their mean). General model 0-0.7
  (lines prepared 0-0.25 of it, lstmtraining's "At iteration a/b/c" lines to 0.9, read as they
  come by `train._run_reporting`, then the checks), families 0.7-1 by families done; Train
  from fonts: setting lines 0-0.3 (by fonts), training 0.3-1. The app passes it as
  `progress("fraction", "0.42")`, which `MainWindow._progress_line` sends to the bar and not
  the Log (`_start(..., measured=True)`). Every run's window shows "Running for 0:42"
  (`elapsed_text`); the Log keeps "Took …".
- *Cores*: families (`_families_side_by_side`) and languages (`training.train_languages`,
  used by the app, `train-all` and `ectype train`) train side by side. **Lesson**: three
  lstmtrainings with their own threads (OpenMP, all cores each) on 4 cores ran ten times
  slower than one after another; each kept to one thread lost on the general model (one
  thread: 219 s, threads: 137-159 s). So each thread of work has a share of the cores
  (`train.cores_for`, `share_of_cores`: all, divided among trainings side by side), a
  Tesseract run takes its threads from `train.CORES` while it runs (OMP_THREAD_LIMIT), and
  Kraken's trainer (all cores itself) runs one at a time (`KRAKEN_ONE`). 4 cores, 4 books in
  3 families: 159 s -> 100 s. Shared files: registry blocks under `training._REGISTRY`,
  lstmf cache written through a per-thread .part file.

**0.7.0** (on the branch; Manuscript Mode is a new feature; it also holds the small fixes once
meant for 0.6.3, from Beaux's first 0.6.2 training: Train from fonts with Hebrew's 112,433 lines
ran over an hour and sat at 30% for minutes while the old pool's line texts were read once):
- *Small fixes*: `trainall.train_scripts` says "<code>: counting its pool's images"; the report
  at the end says how long it took (`MainWindow.took`, from `ProgressWindow.seconds`); Kraken
  training learns from augmented copies of each line (Kraken 7's own `--augment`,
  `train.fit_kraken`).
- *Manuscript Mode* (`manuscript.py`, `gui_manuscript.py`; Beaux's design): `Settings.script`
  "print"/"manuscript"; the Languages menu's first item switches ("Switch to Manuscript
  Mode" / "Switch to Print Mode"); the two lists don't overlap (`manuscript.LANGUAGES`: heb, grc,
  syr, ara, lat; `Settings.ms_languages`). Each language has a submenu of **hands**: Kraken
  models the user names (`hands/hands.json` in the user folder, `new_hand` copies an installed
  handwriting model or another hand; `starting_points`). Under the ticked hands, two choices
  (one unticks the other): every line with every hand, or other hands only on lines the first
  is unsure of (`Settings.hand_reading` "every"/"unsure"; unsure = mean confidence < 85 or a
  character < 50; Kraken reads whole lines). The surest reading is kept; lines the hands read
  differently are flagged. **No known text at all** (Beaux: it would bias the reading).
- *Reading* (stages preprocess, read, textlayer): the Kraken worker's `serve` takes `"op":
  "segment"` (Kraken's baseline line-finding, `blla.mlmodel` from the kraken package, or the
  book's `ms/segmenter.safetensors`) and `"baselines"` (read found lines; logical order from
  `record.logical_order(base_dir)`). `ms/<page>.lines.json` (lines; "edited", "found"),
  `ms/<page>.read.json` (readings by hand, cached by line key and the hand file's stamp),
  `ms/corrections/<page>.json` (line key -> text); `write_ocr` makes `ocr/<page>.ocr.json` so
  the text layer is made as for print. Pages are found again when the image changes or the
  book's line-finding was trained, unless the page has corrections or changed lines.
  **Settings → Read manuscripts with all processor cores** (`updates.all_cores`, default on):
  a Kraken process per four cores, threads shared (`cores_plan`, `ECTYPE_THREADS`); off, one
  process with half the cores.
- *Review's Kraken view* (`ManuscriptReviewTab` in a `QStackedWidget` with the print Review;
  the Glyphs tab hidden): each line a band (red unsure, orange hands differ, green corrected,
  grey unread); correct a whole line, Enter goes on to the next; stretch (BoxEditor), join with
  next, cut (click where), delete, draw a line, read the page again. List views: by page,
  least sure lines first (`least_sure`, disagreements first), sample pages. Ω has an
  "Editorial marks" set (Leiden: [ ] ⟨ ⟩ ( ) { } ⟦ ⟧ \ / ⸢ ⸣, dot below).
- *Training* (Train OCR model in Manuscript Mode, `train_book`): each hand on its corrected
  lines from every book (`hands/<id>/lines`, line pictures cut by the outline), a tenth held
  out, replaced only if better (`train_hand`, at least `HAND_MIN` 10 lines); the line-finding
  on pages whose lines were changed (`page_xml` PageXML, worker `segtrain`, "-i default" =
  Kraken's model). **Lesson**: Kraken's `-q early` has no maximum number of rounds (max_epochs
  -1); segtrain on one page kept improving for 15+ rounds, so it uses `-q fixed -N 10`.
  **Lesson**: a PageXML's `imageFilename` is read relative to the XML's folder; a relative
  one failed on Windows ("All 1 samples in dataset invalid"), so `page_xml` writes it whole.
  **Train for this book…** picks sample pages (`sample_pages`: at random, skipping the first
  and last tenth, or chosen) shown in Review's "Sample pages" view.
- *Tested here* on a Masoretic codex page Beaux sent (Kraken 7.1.1, CPU): lines found in about
  30-50 s a page; reading, correcting, the PDF, segtrain (one round, one page, about 60 s) and
  hand training all run. No Hebrew manuscript model could be tried (Zenodo is blocked from the
  cloud session); the release's Kraken check (`kraken_smoke.py`) now also finds, reads and
  trains lines. Intel graphics: Kraken's trainer can't use them (`ketos.util.to_ptl_device`).

**0.7.1** (fixes; with the next block, all one release):
- *Reflow said docx-to-idml wasn't installed* (Beaux, 0.7.0: it is on the computer). Ectype
  found it only through `program.json`, which docx-to-idml (0.8.0 and later) writes when it
  starts, so a copy saved but not opened since, moved, or older than 0.8.0 wasn't found.
  `converter.find_program` now also uses a copy the user pointed to (Export IDML → **Find
  docx-to-idml…**, kept as `docx2idml_exe` in Ectype's settings) and searches the usual places
  (`search_places`: Downloads, Desktop, Documents, home, LOCALAPPDATA\Programs, Program Files,
  and folders in them named for it) for `docx-to-idml-X.Y.Z.exe`, the newest of 0.8.0 or
  later (`MIN_VERSION`: the first with `convert`). An older copy found is named in the
  message, with how to update it (`too_old`).
- *A wrong word box couldn't be removed* (Beaux: two words in one box, or one word in two,
  had no fix): Review's **Delete word** (`review.delete_word`, `remove_word`): the box leaves
  the OCR file, its log entries and word image go, the line's later entries and images move
  back one (`_close_gap`); logged as `"deleted"` with its box, so `carry_corrections` removes
  the new reading's word in that place (IoU >= 0.5) **before** carrying the rest (else the
  words drawn there were laid over the old wrong box). Deleted entries don't count as
  corrected (`Project.corrected`, docx). Then Add a word draws the right ones.
- *Stretching a box was hard* (Beaux: "doesn't really work very well"): `BoxEditor`'s grab
  band was fixed in page pixels when the word was selected, so zooming made it tiny or
  swallowed the word. It now keeps 7 screen pixels (`rescale`, called on zoom by `ImageView`
  and on hover/press), draws square handles (11 px on screen) at corners and edge middles,
  and says when a drag ended that Save keeps the new box (`on_change`).
- *An IDML export seemed to go nowhere* (Beaux: a pop-up "with the text from the book" and no
  IDML where they told it): the pop-up was docx-to-idml's alert (`Alert`: running heads with
  Hebrew/Greek got masters of their own, listing the heads), and the IDML was saved, as
  always, in a folder of its own: `<chosen folder>/<name>/<name>.idml`, which only the status
  bar said. `MainWindow._idml_done` now says where it is (and logs it), has **Open folder**,
  and puts docx-to-idml's notes under Show Details, labelled as its notes.

*Also in 0.7.1* (Beaux hadn't tagged 0.7.1 yet, so these fixes, from their first Reflow IDML
and Substitute PDF of the Treatise, ship with it):
- *41 "chapter titles" and few footnotes*: Ectype's Word manuscript had 41 Heading 1s (whole
  paragraphs and footnotes), so docx-to-idml made 41 chapters; 5 footnotes. **Cause**: the
  Treatise PDF mixes scan resolutions (pages 1, 15, 17, 24, 25 at about 690 dpi, the rest 300),
  and type sizes were compared in pixels across the book, so those pages' text was "twice as
  large" (size class 2.0 = heading). Also at 300 dpi the same type measured 16 or 19 pixels on
  different pages (scanned at different zooms), and the notes are only a pixel smaller than
  the text there. **Fix**: a line's size is compared with its own page's main text
  (`cluster.relative_size`; the whole book's, in points, only on a page whose text is all 1.35x
  larger or smaller, a title page); a page's main text x-height is the 70th percentile of its
  lines' (`cluster.text_xh`; notes can outnumber text); lines mostly in capitals are sized by
  their capitals / 1.42, never below the page's text (`segment.line_x_heights`; the title's
  own letters had set the page's typical capital height); a "heading" with no letters or
  beginning lowercase stays text (`layout._blocks`); notes found by place too
  (`layout._mark_notes`: below a gap > 2 x-heights in the lower 55% of the page, first word a
  bare note number, not "1."); Heading 1 from size 1.4 (was 1.8). Raised `* † ‡ ! ? % >` count
  as references (`REFERENCE_MARKS`; the OCR reads the Treatise's raised figures as "*"), a
  raised word of up to three figures or marks standing apart is a reference, and notes left
  are matched in order when a page has exactly as many raised marks as notes
  (`docx.write_docx`). `cluster.RESULT_VERSION` 4 (clusters.json made again before an export,
  `Project._stale`), `CACHE_VERSION` 3. On the Treatise (stock models): headings 41 -> the
  title alone; notes found as notes on most pages; footnotes still few where the OCR garbled
  the reference (e.g. "-â¹" read as letters).
- *Substitute PDF* (Beaux's Treatise export, 0.7.0): words letter-spaced ("a s regards", "i t",
  "know n") where a word's box was wider than the word in the font, and the title's "ON" set
  over itself where it was narrower: the per-word spacing (Tc) now stays within
  `TC_MAX`/`TC_MIN` (0.06 / -0.04 em) and the word is centred in its box past that
  (`substitute.place_words`). A full line alone in another size between two lines of one
  size takes theirs, and the page's text size is the 70th percentile of its lines' (it was
  averaged with the notes'), `_line_fits`. Page 14's lower lines set wider than its upper
  ones is the scan's own (a page photographed at a slant), not a fault.
- *Substitute PDF had no italics, and Hebrew/Syriac stayed as the scan* (Beaux): it set every
  word in the one chosen font, and kept words with letters the font lacked (Hebrew in EB
  Garamond) as the scanned image under hidden text. Now a set of faces (`choose_faces`,
  `Face`): the font's own italic, bold and bold italic when installed (same family), and for
  each script it lacks an installed font with the letters (`SCRIPT_FONTS` order first: SBL
  Hebrew, Ezra SIL, …; Estrangelo Edessa, …; else the best coverage; .ttc skipped, subset_font
  takes single fonts). Italic as Traced measures it (`cluster.word_slants`, `italic_limit` over
  the book, `word_italics`), Latin words only (Greek leans by its shape: γέγονα came out
  italic), plus styles set in Review (any script). A script font is sized by its flat letters
  against the scan's (`_script_scales`, `FLAT`, 30th percentile: points below make ink
  taller). Right-to-left words go in visual order by letter, each letter's points after it
  (`_visual`; no shaping engine: marks drawn by their zero-advance outlines). Words no face
  can set still stay as the scan.

**0.7.2** (on the branch; a fix):
- *Kraken showed no models after the engine was installed* (Beaux, 0.7.1): the list loads only
  on "Show the models", easy to miss, and an empty answer from Zenodo was cached for a week
  (`kraken.list_models` now keeps only a non-empty list). `KrakenModelsPanel` loads the list
  as soon as the engine is there (`_load_when_free`: after the engine check's task ends), and
  says why when no models came back. **Then** (Beaux): "Show the models" stayed grey while the
  panel said "Kraken engine installed.": that line was shown after any download, whether or not
  the engine then started (`engine_status` ran `version` with a 180 s limit; a first start of
  the PyTorch engine, its thousands of files scanned by Defender, can take longer), and the
  reason was never shown. Now `engine_status` waits up to 900 s and reports `downloaded`, the
  panel shows why the engine didn't start, with **Check again** and "Download it again" and the
  Defender exclusion for `%LOCALAPPDATA%\Ectype OCR\kraken-engine`; the line says
  "downloaded and working" only when it is. **Then** (Beaux, the folder already excluded from
  Defender, the engine downloaded again): still grey. The 0.7.1 release's engine passed its
  start-up check on GitHub's Windows machine, which has Microsoft's Visual C++ runtime
  installed; many PCs don't, and PyTorch's DLLs need it. `ectype-kraken.spec` now bundles
  msvcp140*/vcruntime140*/concrt140/vcomp140 from System32 (app-local, beside the engine and in
  torch/lib), and `kraken_smoke.py` fails if they're missing (unconfirmed as Beaux's cause: the
  panel now shows the engine's own error if it still won't start). Panel (Beaux): the download
  is offered once in a pop-up when the Kraken tab is opened without the engine
  (`_offer_engine`, from `showEvent`), the button only while it's missing; "Show the models" is
  now "Reload the list", shown only with a working engine; the script filter has a "Script:"
  label and waits for the list. **Then** (Beaux has the VC++ runtime, 14.51): the likelier
  cause is PyInstaller starting PyInstaller: the app's bootloader leaves `_PYI_*` variables
  (and `_MEIPASS2`) and its DLL directory (SetDllDirectory) to its children, so the frozen
  engine, started from the frozen app, looked for its code and libraries in the app's
  `_internal`; the release check started the engine alone, so passed. `resources.frozen_child_env`
  drops them and sets `PYINSTALLER_RESET_ENVIRONMENT=1`, `clean_dll_search` resets the DLL
  directory around the start (kraken `_run`, `Session`, `converter.convert` for docx-to-idml,
  also PyInstaller); `kraken_smoke.py` starts the engine with the app's variables left in (a
  diagnostic, printed) and cleaned (must start). Beaux had taken Kraken for part of every reading: it is
  a language once a model is installed (ticked in Languages like any other; Tesseract reads
  the page, Kraken rereads words in its script).

**0.7.3** (a fix):
- *"The Kraken engine downloaded is for another version of Ectype OCR"* (Beaux, 0.7.2, after
  downloading it again): 0.7.0 raised the worker's protocol to 2 (manuscripts) and left the
  app's `kraken.PROTOCOL` at 1, so no engine since 0.7.0 was accepted; the earlier "greyed
  out" reports hid this message (0.7.2 first showed it, once the engine actually started).
  `kraken.PROTOCOL` is now imported from `kraken_worker`, so the two can't differ again. The
  engine already downloaded works: no new download needed, just Check again.

**0.7.4** (a fix):
- *Downloading "Pretrained multilingual Party base model" failed* (Beaux, 0.7.3, the first time
  the engine ran: "No loader found for …model.safetensors"): Party models read whole pages and
  Kraken 7's line reader can't load them, but Zenodo lists them as recognition models. The
  worker's `get` already refused them; now `kraken.page_model` (Party in the name or keywords,
  "page-wise" in the description) leaves them out of the list, the kept list included, and the
  refusal says in plain words to choose another.
- *A multilingual Kraken model showed up as Arabic only* (Beaux, 0.7.3): a model was named and
  used for one script, its first other than Latin (`main_script`; the repository lists scripts
  alphabetically, so Arabic). `kraken.reads` gives all its scripts other than Latin; the name
  lists them, reading (`ocr.py`) gives each script to a model that reads it (a model of fewer
  scripts first), and `scripts.scripts_read` counts them all as covered. Training such a model
  (`pool`, `trainall`) still uses its main script only.

**0.8.0** (on the branch; new features, so a minor version; Beaux chose to ship the whole 0.8.0
plan in it, not only the menus and crash recorder):
- *Run disappeared* (Beaux, 0.7.4: in a narrow window the toolbar put the buttons behind a »
  menu; everything should stay visible). The QToolBar is gone: the buttons and choices are in
  `MainWindow.button_row`, a `FlowLayout` (gui.py) that wraps onto more rows, above the tabs.
  Each button is an `action_button` over the window's QAction (a QToolButton follows its
  action's text, font and enabled state, not its visibility, so that is connected by hand);
  `mode_action`/`page_image_action` are now the combo boxes themselves.
- *Menus* (Beaux): **File** (Select PDF… Ctrl+O, Open project… Ctrl+Shift+O, Save project
  Ctrl+S, Show project folder, Exit Ctrl+Q), **Run** (Run F5, Update after corrections
  Shift+F5), **Export** (PDF… Ctrl+E, IDML…), Train OCR model… at the top of Training. The
  menus hold the same QActions as the buttons, so both enable and hide together. A project
  is kept as Ectype works (settings, corrections, readings), so Save project writes the
  settings and says where the project folder is.
- *Crash recorder* (Beaux's 0.7.4 crashed mid-run, froze then vanished; Windows: BEX64,
  ucrtbase.dll, c0000409 data 7 = abort() inside the app, cause unknown; the app kept no
  record, and `quiet_windows_errors` also hides Windows' crash box). `crashlog.py`: each
  running copy writes `<user folder>/crash/running-<pid>.txt` (start details; faulthandler,
  all threads' Python stacks on an abort; uncaught Python and thread exceptions; Qt warnings
  and fatal messages; the windowed app's stdout/stderr, fd 1/2, so Py_FatalError and C++
  terminate messages land there; each Log line with the memory in use, `note`). A normal exit
  deletes it (`close_cleanly`); one left at the next start (and not held open by a running
  copy) becomes `crash-<date>-<time>.txt` (10 kept) and the app says so with Open folder
  (`gui._offer_report`). `install` never stops the app from starting. The Log is also saved
  to the project's `log.txt` (`MainWindow._log`; never the Log tab brought forward).
- *A Task dropped while running* (found looking for the crash; not shown to be Beaux's): a
  QThread destroyed while it runs makes Qt abort the program, e.g. closing the languages or
  Kraken dialog while its download or list still loads. `Task._running` keeps each one from
  `start` until it ends, let go on the interface thread (`finished`, queued, then `wait`).
- *Tests on GitHub* failed in the IDML schema check: newer Java limits an XML element to 200
  attributes and InDesign's TextDefault/ParagraphStyle have more. `ci.yml` sets
  `JAVA_TOOL_OPTIONS=-Djdk.xml.elementAttributeLimit=0` (docx-to-idml's checker skips Java's
  "Picked up" line). docx-to-idml's own CI may need the same.
- *Every download checked* (`verify.py`, `fingerprints.json`, `tools/make_fingerprints.py`): each
  GitHub source (tessdata, tessdata_best, the known texts, the Qurʾān copy) is pinned to a commit
  (constants in `verify.py`) and each file's size and git blob id, plus SHA-256 for the texts, is on
  record; `verify.fetch` hashes as it downloads and renames into place only on a match (else
  `DownloadMismatch`, no .part left); a file not on record isn't downloaded. Kept known texts carry
  a `.check` stamp (pin + SHA-256); one without it or not matching is fetched again. Tanzil's form
  fallback is gone; Van Dyck's download was off until its fingerprint was recorded
  (`texts.VAN_DYCK_FINGERPRINT`, set on 2026-11-16 from Beaux's PC, TASKS.md T-005). Kraken models: the worker (`get`) checks every file against Zenodo's MD5 from the
  record's API and removes the download on a mismatch or when no MD5 can be read; a model file
  under a name not on record (the downloader may rename it) must have one listed file's MD5.
  Works against the real Zenodo (Beaux, 2026-11-16: the model they read with was installed
  through Ectype's Kraken panel; blocked from the cloud). The updater and
  the engine now also refuse a release file with no SHA-256 digest. To move a pin: change the
  constant, run `tools/make_fingerprints.py`, commit both. (Tooling note: this was made where the
  GitHub API was closed, so sizes come from HEAD requests and git ids from a blobless fetch.)
- *Stop* (`stopping.py`): the progress window's Stop sets the run's `StopFlag`; `Project.run`
  checks it between stages and in every `on_page` (after a page's files are written, so no half
  page); every progress message of a `Task` is a stop point (training, exports). Pools cancel
  pages not yet begun (`shutdown(cancel_futures=True)`); lstmtraining and ketos are killed
  (`stopping.watch`); cluster, fonts and the final PDF can't stop midway (no per-page point).
  `Stopped` is a BaseException, like KeyboardInterrupt, so `except Exception` code that carries
  on can't swallow it. A model is installed only after its training and checks finished. The
  window says what was kept; no Review, no Log tab.
- *Browser Review retired*: `ectype review` and `review.serve`/`make_handler` (a local web
  server any web page could post to) are gone; the desktop Review tab is the only one.
- *Lossless page background and PDF metadata* (from the 0.8.0 plan): `Settings.page_image` is
  "gray" (JPEG), "lossless" (same 8-bit gray, Flate, `PageSpec.lossless`; traced and substitute
  then keep the background at full resolution, not 150 dpi) or "bw" (text layer and manuscripts
  only; the Page image box disables it elsewhere and falls back to gray). PNG predictors gained
  about 1%, so not used. Lossless is several times larger (a noisy test page: 6.6 MB against
  0.8 MB). `pdfwrite.set_document_info` (called by `write_pdf`, title and language from
  `workspace_meta`: project.json's name, else output name, scan name; first language, or the
  first Manuscript Mode language) sets /Lang, Info Title/Producer/Creator, XMP and
  DisplayDocTitle; no tagging claimed.

**0.9.0** (on the branch; plain text is a new feature, so a minor version; Beaux wants companion
.txt files beside PDF scans so a search finds the right book and page):
- *Plain text* (`plaintext.py`): `write_text(workspace, dest, layout, form, page_markers, keep_heads,
  header, keep_marks)` walks the layout as `docx.write_docx` does (page order, a paragraph split by a
  page break joined, headings alone, running heads and folios left out, notes gathered under "Notes"),
  forms "paragraphs" and "lines". Words are `LWord.original` (new `raw` field, kept through
  `join_lines`; `build_layout` still flattens ¹ ᵃ for Word/InDesign), in the OCR's order (logical, also
  for right-to-left lines), no normalisation unless searching. UTF-8 with BOM, CRLF, `.part` then replace.
  With `keep_heads` a paragraph is not joined across a page break (the heads stand between).
  `build_layout` works with OCR only (checked on Treatise pages): no segmentation means no
  size classes, so headings and notes-by-size are not found; notes by place still are.
- *Markers* `{p. 172 · PDF 90}` / `{PDF 90}` (`page_marker`; PDF page from `pdf_pages`, which reads
  `preprocess/preprocess.json`: a split spread's halves share a number; image scans have none and
  fall back to docx's `{p. N}` / `{page N}`). On by default; same marker on notes and in lines form.
- *Search form* (Beaux: the files are for machine searching): `search_form` removes Hebrew points
  and accents, Greek accents and breathings, Syriac and Arabic vowel marks after letters of those
  scripts (NFD first, NFC after), maqaf to a space; transliteration marks stay. On by default;
  `Settings.text_keep_marks` / box "Keep vowel points and accents" / `--keep-marks` keep every
  character as read. The OCR is unchanged; only the writing differs. The header says which.
  Marks that belong only to those scripts (`_SCRIPT_MARKS`) go even with no letter before them:
  the Treatise's OCR began a word with its points ("ִּמם" after a space). Tried on the 26
  Treatise pages: 67 s for the folder command (eng+grc+heb), 62 page markers.
- *Companion files*: first line `Ectype OCR text of "<scan>" (<langs>; …), <date>` marks a file as
  Ectype's (`is_ours`); only such a file is overwritten (redo); any other .txt is never touched.
  `Project.text_destination`: beside the scan with its name; if a foreign .txt is there, in
  `<workspace>/plaintext/` (no second copy otherwise).
- *App*: Export menu **Export text…** (Ctrl+T; `TextDialog`, choices kept in Settings, runs through
  `_start`) and **Make text files for a folder of scans…** (`TextFilesDialog`, menu only);
  mode "Plain text only (no PDF)" (`STAGES_PLAINTEXT`: preprocess, ocr, plaintext; `output_pdf()` is
  None there, `run` returns the text file).
- *Batch* (`textfiles.py`, `ectype text-files`): per scan, preprocess + OCR in a temporary
  `user_data_dir()/work/<name>-<id>.ectype`, text written beside the scan, work folder deleted
  (unless `--keep`); one failure doesn't stop the rest; Stop (`stopping.check()` in each page) leaves
  no .txt for the book in hand (the file is written last, atomically).
- *docx-to-idml is now Ectype IDML* (Beaux renamed it at its 1.0.0, 2026-11-13; repo
  github.com/RexBHavgreau/ectype-idml, package `ectype_idml`, program `Ectype-IDML-X.Y.Z.exe`,
  settings `%APPDATA%\Ectype IDML`, which it also writes the old folder's program.json to while
  that exists). Ectype found only the old names, so Reflow would have lost it once the old folder
  went; CI's Reflow test failed ("No module named docx2idml"). `converter.settings_dirs` (new
  first), `EXE_NAME`/`EXE_GLOBS` take both names, "Find Ectype IDML…"; ci.yml clones ectype-idml
  and runs `python -m ectype_idml` (the env names ECTYPE_DOCX2IDML* stay). Its `convert` command
  (API 1) is unchanged.

**0.9.1** (fixes, from Beaux's first command-line use of 0.9.0 on a Spanish book):
- *`ectype text "<book>.pdf" --page-markers` was refused*: `text` took only a project folder and
  the markers had only `--no-page-markers` (my own example to Beaux was wrong). `text` now takes a
  scan too (its `<scan>.ectype` project if it has readings, else read now as `text-files` does,
  redo on) with `--lang`; `--page-markers` is accepted (the default).
- *The console filled with "fraction: 0.0013" lines* (progress meant for the app's bar):
  `cli._ConsoleProgress` shows one percentage updated in place, and only in a terminal.
- *A Spanish book read as English* (no `--lang`; default eng): `text-files` says which languages
  it reads in and how to choose others (`_language_note`); a language not installed is refused at
  once with the command to add it (`textfiles.check_languages`).
- *`ectype --help` didn't say commands have their own options* (Beaux: "I have no idea where to
  put them"): `cli.GUIDE`, an epilog with how to get a command's options and worked examples.
- *A failed Tesseract run showed only its command line* (Beaux: `--lang spa` with Spanish not
  installed, "returned non-zero exit status 1"): `TesseractEngine.recognize` no longer uses
  `check=True`; `ocr.tesseract_failure` says a missing language in plain words with the command
  to add it, else Tesseract's own last lines (`EngineUnavailable`).
- *`ectype ocr "<book>.pdf"` ended in a Python traceback* (Beaux: the step commands take a
  project folder): `cli._wrong_target` refuses a scan given to a command that takes a workspace
  (all but `text`) and says to use `text`/`run`, and a missing folder; `cli.main` turns any other
  failure into "Ectype stopped: …" with the traceback in `<user folder>/logs/last-command-error.txt`
  (ECTYPE_DEBUG=1 shows it raw). The step commands are marked "(a step, on a project folder)" in
  `--help`, and GUIDE says which they are.
- *Traced mode stopped on "Tratado de la Oración"* (Beaux, Windows): cv2.imread/imwrite take
  the path in the old ANSI code page, so a path with ó returned None ("'NoneType' object has no
  attribute 'astype'" in `cluster._page_instances`). Every OpenCV image read/write goes through
  `imagefiles.imread/imwrite` (np.fromfile + cv2.imdecode; imencode + tofile through .part); a
  test fails if cv2.imread/imwrite comes back. **Lesson**: never hand OpenCV a path on Windows.
- *The PDF goes beside the scan* (Beaux: "The OCR'd PDF should just go next to the current one"):
  `project.beside_scan` copies it as "<scan> - OCR.pdf" (never the scan; a same-named file
  Ectype didn't make, judged by its Producer `made_by_ectype`, is kept and the next free name
  taken), called by `Project.run` (the app; progress stage "pdf") and `ectype run`, whose project
  folder is now `<scan>.ectype` beside the scan (was reports/work-…) with its settings saved, so
  the app can open it. `run --mode plaintext` had crashed (cmd_text's new args); fixed, tested.

- *Data folder can move* (Beaux found 20+ GB in `%LOCALAPPDATA%\Ectype OCR` on C:): Settings → **Data folder…**
  / `ectype data-folder [--move D:\...]` (`datafolder.py`). `resources.user_data_dir()`: ECTYPE_DATA_DIR,
  else the pointer `default_data_dir()/location.json` (read on every call), else the default. The move copies
  everything, checks sizes (bytes for files under 1 MB), writes the pointer, and only then deletes the old
  copies (files in use are left and listed; `crash/running-*.txt` are never copied). A failure or Stop before the
  pointer removes the partial copy. The app closes afterwards (paths were read at start).
  Progress is reported at most once a second (`datafolder.EVERY`): Beaux's data is ~2 million small
  files, and a line per file would flood the Log and the console. Before this, Beaux could move
  it by hand: move the folder, `setx ECTYPE_DATA_DIR "D:\Ectype OCR"` (the mover then refuses, by
  design, and says to remove that setting).

**0.10.0** (on the branch; Beaux found 20+ GB in the data folder, mostly training material):
- *Free up space* (`freespace.py`; Settings menu and the Data folder window → `FreeSpaceDialog`,
  run through `MainWindow.free_space` / `_start`; `ectype free-space`, `--cache`,
  `--font-lines [LANG ...]`). `report()` only stats files. `remove_cache` deletes
  `training-cache/` (made again when training); `remove_leftovers` deletes `work/` folders not
  touched for an hour; `remove_font_lines` deletes the pool's **"synthetic" items only**, one font
  (book) at a time through `pool.Writer`, index saved after each (a Stop leaves the pool
  consistent), and the font's `books.json` record when none of its lines remain. Train from
  fonts remakes them: `synthtrain.font_done` needs the record's stamp **and** images present.
  Corrections, aligned and confident lines, models, texts and settings are never touched.
  Progress is throttled to once a second (millions of files).

**0.11.0** (on the branch; book projects leave the scans' folders):
- *Projects in the data folder* (Beaux keeps scans in library folders such as D:\Library and doesn't
  want `.ectype` folders there; they asked for "a folder in the same directory as the Ectype
  app", which is Program Files: Windows doesn't let programs write there and updates replace
  it, so they go in the data folder instead, and Beaux was told). `project.projects_dir()` =
  `user_data_dir()/projects`, so Data folder… moves them with everything else.
  `Project.for_scan`: an older `<scan>.ectype` beside the scan (with project.json) is used as
  before, never moved; else the folder named in `projects/index.json` (scan's resolved path,
  `os.path.normcase` -> folder name); else a new `<stem>.ectype` (`<stem> (2).ectype` … if another
  scan's project has the name), indexed. `Project.find_for_scan` looks without creating (used by
  `ectype text`). Only results (PDF "<name> - OCR.pdf", .txt) go beside the scan.
- *Results-only runs keep nothing*: `ectype run --mode text|plaintext` works in a temporary folder
  under `textfiles.work_root()` and deletes it (try/finally, so also on failure or Ctrl+C) unless
  `--keep` (then it is the book's project in `projects/`, openable in Review) or `-o`. Traced and
  substitute keep their project. A stopped text run starts over (cheap).
- *Choosing Kraken models* (Beaux: "all lumped together in the GUI, and in the CLI I just select
  the languages"). The stored form is unchanged (Kraken codes `kraken_<number>` inside
  `Settings.lang`, reading in ocr.py as before); only the showing and choosing changed.
  `languages.py`: `tesseract_codes`/`kraken_codes`, `kraken_for`, `reader_of`, `choose_reader`
  (`choose_reader_for_script`: removes the models that read that script, puts the chosen one in),
  `reader_rows`/`orphan_readers` (an older project with a model and no language of its script still
  shows it as that script's reader), `apply_kraken_choices` (the CLI's refusals in plain words).
  Menu (`LanguageButton.set_languages`, Print Mode only): the checklist holds Tesseract languages
  only; each ticked language with models gets a "Read <language> with" submenu (Tesseract alone /
  Kraken: <title> / Kraken: trained on <book>), rebuilt after a tick; then "Kraken models…" (opens the
  languages window on its Kraken tab), "Add languages…", "Trained models…". The Kraken panel lists
  the installed models by script and says how to use one. CLI: `ectype kraken list|available|add|remove`,
  `--kraken LANG=MODEL` on run, ocr, text, text-files (applied in `cli.apply_kraken_options`);
  `ectype languages` lists the models under their script; `--lang heb+kraken_<n>` still works.
  Tests: tests/test_kraken_choice.py. The app's panel works with the real engine and Zenodo (Beaux); the CLI's add/available not tried there.
- *Reading stopped: "min() iterable argument is empty"* (Beaux, 0.10.0, the Hebrew grammar with the
  multilingual PP-OCRv6 medium model, kraken_21788410, which reads ten scripts): `kraken.read_runs`
  read a line's runs script by script and put each in at once, so after the Hebrew run came back
  as more words, a later run's place in the line (taken before) pointed at the wrong words (the
  test shows "and" replaced by Arabic) or past the end (the crash). Every run is now read first,
  then all put in back to front per line. Also `ocr.kraken_scripts`: a model of several scripts
  reads only the ticked languages' scripts (ticking Hebrew no longer sends words the detector took
  for Arabic/Syriac to it); a model with none of its scripts ticked reads all, as before.
- *Measured* (the grammar extract, 17 pages, stock `heb`, here on 4 cores): Tesseract alone 3,085
  unpointed Hebrew words, 63.2% found in the hebrew-prose vocabulary, common ב/כ words (כמו כלל כל
  כאשר בין בלתי מבוא לבוא כי …) wrong 22 of 162; with PP-OCRv6 medium (kraken_21788410, Beaux's
  pre-release `kraken-test-models`) rereading the Hebrew: 3,386 words, 69.8%, 5 of 178 wrong; 4.5 min
  against about 1. Not yet against a checked transcription (Beaux will add corrected pages).
  **Against a transcription** (corpus/truth/, PDF page 5 of the extract, 238 words, made by Claude from
  the scan, not yet checked by Beaux; letters only: points, punctuation and the German glosses left
  out): Tesseract alone 24.4% of words wrong (8.2% of letters), with Kraken rereading 2.5% (1.2%).
  Beaux's own text export (0.10.0, Tesseract) was "unusable even as a starting point". Kraken's
  remaining errors: the book's syllable-divider stroke inside example words (אב׀רם) read as yod
  ("אבירם", "קירא"), and ר/ד once. The bracketed glosses are German in Hebrew letters (זילבע =
  Silbe), which no Hebrew model knows.
  **Beaux's jumbled text** (their export's header: `(kraken_21788410)`, the model alone, no `heb`):
  Tesseract finds the lines and words Kraken rereads, and with no Tesseract language it read as
  `eng` (ocr.py's fallback), left to right, cutting the Hebrew oddly, so Kraken's runs came out
  back to front within lines and the rest as English noise. `languages.reading_codes` (used by
  `ocr_pages` and `_ocr_one`): a one-script Kraken model with no ticked language of its script
  brings that script's Tesseract language (SUGGEST; Latin -> eng); a many-script model with none
  of its languages ticked stops the reading (`ReaderWithoutLanguage` -> `EngineUnavailable`)
  saying to tick the book's language and choose the model under "Read <language> with".
  Also fixed: the closing note named no words for a missing English ("this book has  that heb
  doesn't read": `missing_languages` matched scripts through SUGGEST, which has no Latin).
- *Free up space* lists "Book projects" with their size and never removes them
  (`freespace.report()["projects"]`). tests/conftest.py points ECTYPE_DATA_DIR at a throwaway
  folder for the whole test session.
- *Wrong languages caught early* (Beaux: Thomson's Athanasius, Greek and English facing pages,
  run with no --lang: misread Greek made 39,468 glyph "styles", and the fonts stage would have
  taken hours; Russian, Arabic and Hindi were also suggested). `scripts.suggest` offers the most
  frequent missing script and any other found at least half as often (`DOMINANT`): misread Greek
  also counts as Cyrillic/Arabic/Devanagari. After OCR, traced and substitute runs raise
  `project.LanguagesMissing` (`Project.missing_languages`) before segment: the app's Worker emits
  `languages_needed`, the window offers the language (`offer_languages(otherwise=...)`: Not now /
  Not for this book go on from "segment"); `ectype run` stops with the commands (exit 3; `--anyway`
  goes on); text/plaintext runs finish and say it; `text-files` lists such books in its summary
  ("NEEDS grc: …"). The Data folder window suggests D:\ProgramData when it exists (Beaux keeps
  program data there; a non-empty folder gets an "Ectype OCR" folder inside).
- *`ectype textlayer "<book>.pdf" --lang …` was refused* (Beaux guessed the step's name):
  `cli._as_run` (before argparse) turns `textlayer`/`traced`/`substitute` given a scan into
  `run <scan> --mode text|traced|substitute`, saying so; given a project folder they are the steps.
- *The fonts step failed on Beaux's Hebrew grammar* (talmudlashonibrg00lb, 17-page extract in
  corpus/): "Value 35256 does not fit in format h for yMax": a shape on a line whose x-height was
  measured far too small was scaled past a font's 32,767. `fontbuild.MAX_EXTENT` (12 x-heights):
  such a shape is left out of the font (the word keeps it in the scan). Also measured there: 92%
  of its 5,127 glyphs are single letters (doubtful pointed Hebrew is traced letter by letter,
  `VERBATIM_CONF`), so traced mode on such books is slow (cluster 58 s / 17 pages, mostly
  `average`); the searchable PDF (`--mode text`) is the practical output for them.
- *Cluster and fonts showed nothing and couldn't be stopped* (Beaux's Hebrew grammar, 479 pages: the
  cluster step ran 4+ hours in silence and Stop did nothing, so it looked frozen). `cluster_workspace`
  and `build_workspace_fonts` take `progress(done, total, what)`, told at most once a second and at
  each phase's end (`stopping.Ticker`, which also checks Stop at every item): measuring pages 10%,
  grouping letters 30%, averaging glyphs 50%, report sheets 10% (`cluster.PHASES`,
  `overall_fraction`); fonts per font built. `Project.run` moves the bar by it and says "grouping
  letters: 1,200 of 4,800" every 3 s; `ectype cluster/fonts/run` show it on one line
  (`_ConsoleProgress.phase`). `clusters.json` is now written **last** (after the report sheets), so a
  stopped run leaves none (or the earlier one) and it is never stale-but-fresh. Results unchanged
  (tests/test_cluster_progress.py). The built .otf files differ run to run (build timestamp).
- *Unpointed Hebrew prose for every Hebrew font* (Beaux's Hebrew grammar, 19th-century, unpointed,
  full spelling כמו כלל התנועות לבוא ובעבור: the model confused ב/כ; the WLC is pointed and spelled
  defectively, and a font with points never got unpointed lines). New known text `hebrew-prose`
  (`texts.py`: 60 fixed works, `PROSE_WORKS`, 1.16 M characters, 2.1 MB kept) from the Project
  Ben-Yehuda public domain dump, pinned (`verify.BENYEHUDA_COMMIT`, `PINS["hebrew-prose"]`, folder
  `txt_stripped/`) and fingerprinted like the others (`python tools/make_fingerprints.py hebrew-prose`
  now fingerprints one source and keeps the rest). Chosen from its catalogue: no translator, no
  original language, genre article, eight authors of expository prose (14 Ahad Ha'am, 8 each
  Smolenskin, Lilienblum, Sokolow, A. D. Gordon, 6 Brainin, 4 each Ussishkin, Magnes), 20-90 KB
  works spread evenly by catalogue number. `_prose_pieces`: pieces of 6-30 words cut at sentence
  ends, Hebrew marks removed (maqaf kept; NFC first, which unpacks pointed presentation forms),
  no Latin letters, titles and numbers dropped; ASCII quotes left as the source has them (no
  conversion to gershayim). The kept copy's pin names the works and `PROSE_VERSION`
  (`texts.prose_pin`). `synthtrain.unpointed_lines`: each Hebrew font gets a second book
  `font: <name> (unpointed)` with its own stamp (`UNPOINTED_VERSION`), 40% as many lines as the
  pointed set (`UNPOINTED_SHARE`), so a font whose pointed lines exist (Beaux's 112,000, over an
  hour) is not set again, only the new set made, and a second run makes nothing. A font without
  the points takes 70% from the prose, 30% from the WLC without points. If the prose can't be
  downloaded: said in the progress and `skipped`, lines come from the WLC without points, stamped
  `-bible`, and are made again once the prose can be had (`-prose`). Hebrew still isn't made
  unavailable by this (`support(failed=)` untouched). Free up space removes the set with the
  font's other lines (it is a synthetic book). Tried here: 13,107 pieces; FreeSerif, 20 lines,
  8 unpointed added, second run nothing.

**0.11.1** (on the branch; a fix):
- *"Windows fatal exception: access violation"* (Beaux, 0.11.0, the Hebrew grammar in traced mode
  with Kraken: the run finished, "Done", then the app died in `app.exec()`, main thread, no Python
  error). Not reproduced here (offscreen Qt). Likeliest cause, new in 0.11.0: `LanguageButton._fill_readers`
  removed each "Read … with" submenu's own `menuAction()` and `deleteLater()`'d it, though the
  submenu owns that action and keeps pointing to it; the menu is rebuilt after every run
  (`refresh`). Now the submenus themselves are deleted (`reader_menus`), also on a full rebuild
  (`set_languages`). **Then** Beaux said it happened on clicking a word's box in Review (and the
  keyboard afterwards acted as if Ctrl/Win were held: Windows lost the key-up). Clicking all 4,616
  words of the same pages here (offscreen, Linux) didn't crash, so it is Windows-only: suspects are
  Windows' text input (the correction box takes focus and selects the Hebrew) or a font Windows
  borrows for a character the box's font lacks (Beaux has a damaged installed font, see the IDML
  lesson). The menu fix is kept but probably not the cause. Review now notes in the crash report
  each page shown and each word clicked with its code points (`ReviewTab.show_page`, `select`), so
  the next report names the word.
- *Every Kraken word's first Hebrew letter missing from the traced type* (Beaux, 0.11.0, the grammar's
  segmentation picture: word boxes shifted a letter to the left). Kraken gives each letter one narrow
  column, at or just before its **left** edge (Hebrew א at 1295, ink 1290-1332; Greek ε at 30, ink
  40-65; in steps of about 10 px), not its width; `kraken._words` took that column as the letter, so
  a word's box ended at its first letter's left edge, and in Hebrew the first letter is the
  rightmost. Measured on the 17 pages: 28.2% of the lines' ink outside every word box, 3,497 of 3,532
  Hebrew words cut. `kraken.letter_spans` (also used by `manuscript.write_ocr`, which had the same
  fault in its text layer): a letter runs from its point to the next letter's point on the right,
  the cut moved to the emptiest column near it, the outer letters a little past the end points,
  every span trimmed to its ink (the page is read once per page in `read_runs`); marks take their
  letter's box. After: 0.3% of the ink outside, 52 of 3,532 word edges through ink (touching
  neighbours). Tests: synthetic right-to-left and left-to-right lines.

**0.11.2** (on the branch; fixes toward fewer glyphs, Beaux: "a book can only have a limited
number of workable font sizes and styles"):
- *Measured first* (the grammar extract after the 0.11.1 box fix, Kraken rereading): 1,316 glyphs in
  65 styles (5,127 / 751 with Tesseract alone in 0.10.0). Of the one-off glyphs, 132 come from
  doubtful words (verbatim, few now that Kraken reads the Hebrew), 157 from a letter's only
  instance in a size or style, and **442 from a letter's own odd shape**, which on sight are mostly
  ink given to the wrong letter: one "letter" holding a whole word (ירוה), parts of the lines above
  or below, smudges. So capping or averaging wouldn't help them; the ink-to-letter step
  (segment.py) would. Not done yet: ask Beaux before taking it on.
- *Type sizes from the book's own sizes* (`cluster.size_levels`): each line's size was rounded
  alone to 0.1 (`_size_class`), so a few per cent of measuring noise made eleven sizes of the
  grammar (0.7-3.3). Now the peaks of all its letters' sizes (log scale, smoothed by 0.025), split
  at low points under half the smaller peak; the text's level is 1.0, the others their median
  rounded to 0.1. Grammar: 6-7 sizes, 1,316 -> 1,070 glyphs, 65 -> 40 styles. Treatise: notes (0.82)
  kept apart from the text (0.98) as the 0.7.1 fix needs; sizes 0.8, 1.0, 1.2, 1.5; 255 -> 243 styles.
  A smoothing of 0.04 merged the Treatise's notes into its text.
- *A book's project swelled to 124 GB* (Beaux, the 479-page grammar; they deleted it). Almost all of
  a project is the glyph-grouping cache (`cluster/cache`: ~20 MB a page measured here, uncompressed:
  glyph composites as float arrays, one per glyph even of one letter; each page's crops). Its
  entries were named with the code version and removed only at the end of a run that **finished**
  (`Cache.prune`), so every update and every stopped run left a whole copy (several GB each on
  that book). Now (`cluster.Cache`): results live in `cache/v-<code version>/`, and other versions'
  folders and anything an older version left at the top are deleted when the next run opens the
  cache (`pages/` stays: checked by stamp, replaced page by page); `.npz` files are written with
  `savez_compressed` (lossless); a glyph of one letter isn't kept (made again: cheap). Grammar
  extract: cache 346 MB -> 63 MB, glyph pictures and clusters.json identical, a second run 7 s
  (54 s first). Free up space (window and `ectype free-space --cache`) also removes the book
  projects' working files (`freespace.project_work_folders`/`remove_project_work`: each project's
  `cluster/cache`; readings, corrections, fonts, PDFs untouched).
- *Ink to letters, first look* (Beaux asked for it after the measurements above). A fresh sample of
  the 361 odd one-off glyphs (after the size and box fixes): (1) a letter with its neighbour's ink
  (י holding יר, מ holding ים, ) holding (4): the reading had a letter fewer than the ink; (2)
  letters with vowel points (the pointed examples: real variants, rightly apart); (3) specks and
  blots read as punctuation; (4) a little of the small glosses' ink. For (1), `segment._align`
  now charges `ALIGN["wide"]` (2.0) per x-height by which split pieces make a letter wider than
  1.5x its usual width + 0.25 x-height (a broken letter's pieces stay within it): odd one-offs
  361 -> 354 (grammar), 347 -> 338 (Treatise); 5.0 gained nothing more. So most of (1) is letters
  touching in the print (one ink component over two letters), which no alignment can split:
  cutting a component at the reader's letter boundary would be the next step. Ink left out stays
  in the page's background image (better than a wrong letter drawn).
- *Kraken letter boxes keep to the line's own height*: the padding Kraken reads with reached into
  the lines above and below (`read_runs` passes the unpadded `bands` to `_words`); odd shapes 456 -> 442.

**0.12.0** (on the branch; new features, after v0.11.5; Beaux, 2026-11-28: "only create a project
folder when the user wants to train", "a simple tool", preprocessing steps on their own, and "adding a
text layer should realistically only increase the file size by the amount of data needed to set the text"):
- *Text layer over the scan's own pages* (`Settings.page_image` "original", the new default; GUI
  "Page image: as scanned (smallest)"; CLI `--page-image original`). **Cause of the growth**: every page
  was coded again as 8-bit grey JPEG from the preprocessed PNG, so a black-and-white JBIG2/CCITT scan
  grew 6-7x (corpus English-Greek dictionary 850 KB -> 5.7 MB; Treatise extract 1.8 -> 11.8 MB). Now
  (`textlayer.source_matrices`, `pdfwrite.PageSpec.source_page/source_matrix`, `pdfwrite.scan_form`): each
  output page draws the scan's page as a form XObject (`as_form_xobject(handle_transformations=False)`,
  copied with `copy_foreign`, so a spread's halves share one picture) through one `cm` matrix = output
  points <- (preprocess's 2x3 `transform`, centre-based, wrapped in half-pixel shifts) <- source pixels
  <- page space; the page box clips. Source pixels -> page space: for an "embedded image" page, from
  the matrix its content draws the picture with (`_image_placement`, so a picture drawn turned is still
  right); for a "rendered" page, the CropBox (pdfium renders it). After: 944 KB and 1.97 MB. The scan's
  own hidden text (an earlier OCR layer) is left out of the form (striptext's `_strip`). A page is coded as
  before (grey) if it can't be followed or the scan no longer matches what preprocessing measured
  (picture size, box at the recorded dpi). Traced and substitute draw the page again, so "original" is
  grey there (`project._redrawn`); the GUI shows grey and keeps the choice. **Checked**: rendered pages
  match `pages/*.png` exactly with poppler; pdfium places turned pictures up to 3 px off at 300 dpi
  (its rounding; tests/test_scan_pages.py allows 3).
- *Pages only* (mode "pages", `STAGES_PAGES` preprocess + pages, `textlayer.pages_workspace`, folder
  `pages-pdf/`, beside the scan as "<scan> - pages.pdf", `project.SUFFIX`; `ectype pages SCAN|FOLDER...
  [--split] [--deskew] [--orient]`, none given = all three, help with examples, own results skipped;
  `run --mode pages`). Each step can be left out: `Settings.orient`/`deskew` (with `split_spreads`), toolbar
  boxes "Straighten pages" / "Turn pages upright", `preprocess(orient=False)` keeps the page as a viewer
  shows it (the PDF's /Rotate, `SourcePage.shown_turned`), CLI `--no-orient`/`--no-deskew`.
- *Projects only when wanted*: `Settings.kept` (missing in an older project.json = kept). The app opens a
  scan with `Project.for_scan(scan, keep=False, choices=...)`: a folder in `projects/` marked not kept and
  not in the index; `Project.keep()` (first correction, word delete/add, manuscript line edit or
  correction, training, Train for this book, File -> Save project) marks and indexes it and tells the
  window (`on_kept`, a Log line and status). `Project.discard()` when another book is opened
  (`MainWindow.load`) and when the app closes (`discard_unkept`, not while a run is going); folders left by
  a crash are removed at the next start after 12 h untouched (`project.remove_abandoned`). No more
  `~/.ectype/scratch`: before a scan the app has `Project.scratch()`. New books start from the last
  choices (`choices.json` in the data folder, `CHOICES`, written by `save_settings` when
  `project.remembers`, the app's). CLI `run` keeps nothing in any mode unless --keep or -o; a traced or
  substitute run of a book already kept uses its project. Not moved or renamed when kept (Windows
  refuses to rename a folder with files open): the folder is in `projects/` from the start.

**0.13.0** (on the branch; a new command, after v0.12.0 was merged; Beaux, 2026-11-28: a library
folder of scans with no text, and Zotero's storage of journal articles):
- *`ectype batch FOLDER... [--recursive] [--mode text|plaintext|pages|traced|substitute] [--lang]
  [--skip-existing] [--text-share 50] [--list] [--redo]`* (`batch.py`; help with examples, `BATCH_HELP`).
  PDFs only (`find_pdfs`: Zotero folders hold snapshots' pictures). Each PDF is read in a temporary
  `work/` folder through `Project.run` and deleted (`process`), its result beside it as `run` puts it.
  Always passed over (`plan`, with the reason): Ectype's own results (`made_by_ectype`), a PDF whose
  Ectype result is already beside it (`result_for`; `--redo` makes it again), one that can't be
  opened (damaged, password, not a PDF), for plaintext a .txt Ectype didn't write. `--skip-existing`:
  also a PDF with text on **more than** `TEXT_SHARE` (half) of its pages (`text_pages`: pdfium's
  selectable characters, visible or hidden, at least `MIN_CHARS` 10 a page; stops looking once the
  answer is certain, so 13 corpus PDFs are judged in under 2 s). `--list` reads nothing. One failure
  doesn't stop the rest; a book with a script the languages don't read is listed "NEEDS" (traced and
  substitute stop after reading it, as in the app); Ctrl+C keeps what was done and says so. On the
  corpus: all the "Pages from" extracts except the Treatise and Irénée have text layers; Irénée in
  text mode 1.6 -> 1.7 MB, nothing left in the data folder. The Irénée extract (Greek, Latin, French)
  read as English is said to need Hindi: the old false-script fault (T-018), not batch's.
- *`--replace`* (Beaux: "a switch to replace the old PDF with the new PDF that has OCR"; on `batch`,
  `run` and `pages`): `project.replace_scan` puts the result under the scan's name (Zotero keeps its
  link) only after checking it (opens, `made_by_ectype`, as many pages as the project made), sends the
  old PDF to the Recycle Bin first (`recycle.to_recycle_bin`: Windows `SHFileOperationW` with
  FOF_ALLOWUNDO, silent but **FOF_WANTNUKEWARNING**, so Windows asks before a permanent delete, e.g. a
  network drive with no bin; No = nothing replaced; elsewhere the freedesktop trash, for tests). Any
  failure keeps both and says which is where (`NotReplaced`). Not in plaintext mode. A replaced PDF is
  then Ectype's, so the next batch passes it over. **On Windows** (the CI job, the runner's real Recycle
  Bin, no prompt): replacing works; the first tests failed only by looking for the old PDF in the
  freedesktop trash, so on Windows they count the Recycle Bin's items (`SHQueryRecycleBinW`, test_batch's
  `Trash`). Not yet tried on Beaux's PC.

**0.13.1** (a fix):
- *"Stopped: Tesseract has no reading data for Arabic, Armenian, … Syriac (Kraken): PP-OCRv6 (medium) …
  (kraken_21788410)"* (Beaux, 0.13.0, the model installed). Since 0.11.0 a model of many scripts is
  asked only for the ticked languages' scripts (`ocr.kraken_scripts`, the `defer` set), but
  `scripts.check_words` still counted every script the model reads as covered: a word the detector
  took for Arabic was read again "with the language that covers Arabic", the model's code, by
  **Tesseract**, which failed and stopped the run. Now `check_words` reads a word again only with a
  Tesseract language (`readable`); a script only a Kraken model covers, not asked of it, is left as
  read and not counted (no false "add Arabic"). Test: `test_kraken.py`, `…isnt_given_to_tesseract`.
- *vtracer 1.0.0* (published 2026-11-30) broke every traced test on CI (`AttributeError: module
  'vtracer' has no attribute 'convert_raw_image_to_svg'`): pyproject allowed `vtracer>=0.6`, so CI and
  the release build took 1.0. It has another interface (`Config(...).convert_pixels`) and writes the
  same curves in another SVG form (absolute points, comma-separated, relative `c`/`m` commands, no
  `translate`), which `trace._parse_path` doesn't read (it would trace nothing). Pinned `<1`;
  `trace_bitmap` says so in plain words if 1.0 is installed by hand. The installed v0.13.0 was built on
  2026-11-29, before 1.0, so it is unaffected. Moving to 1.0 would mean a parser for its form and a
  check that the fonts come out the same: not done.

**0.5.1 work** (in the v0.5.0 release; gaps filled, no new whole features):
- *Faster "Update after corrections"* (69 s -> ~21 s on Young, same output): glyph grouping
  keeps its work in `cluster/cache/` (`cluster.Cache`): each page's instances while its image,
  reading and segmentation are unchanged (`collect`), each letter's grouping and each
  composite by the fingerprints of the instances in it (`Instance.fingerprint`); results not
  used in a run are removed. Traced's check pictures (`*.overlay.png`) are saved with fast
  compression (they took half its time). Erased backgrounds are not kept: about 1 s a book.
- *Italic in training lines* (Treatise italic was often misread: "faken", "zs seliing"): for
  Transliteration and Latin, a font's italic face of the same weight (`synthtrain.italic_of`,
  among the chosen and installed fonts) sets a run of one to four words in 30% of lines and
  whole lines in 8% (`_italic_runs`, `render_runs`); the text is unchanged. Their lines are
  made again (`SCRIPT_VERSION` 3); fingerprints come from all-roman lines only.
- *Raised characters read again* (`raised.py`, after check_words in `ocr._ocr_one`): note
  numbers and verse parts the model read as "!", "?", "%", ">". A run of up to three at a word's
  end (before closing punctuation), or a lone mark of one or two starting a line, is raised when
  every separate piece of ink centred in its box ends 0.3 x-heights above the baseline (whole
  pieces: Tesseract's box can hold only the top of a y's arm or a t's crossbar, which looked
  raised; x-height = hOCR x_size - ascenders - descenders). Letters only a-h after a figure.
  Read again enlarged x3/x5, plain/sharpened, digits and a-h only, until two readings agree;
  stored as ¹ ᵃ. Treatise: all note marks and most verse parts right (13ᵇ, 547ᵈ, 27ᵇ); 171ᵃ
  read 171⁴, who³ unchanged. About 1.8 s a page.

## Decisions Beaux made about proposals (so they aren't offered again)

- Rejected: applying one correction everywhere the same misreading occurs ("too much can go
  wrong").
- Not for now: showing words dropped as noise as faint boxes in Review to restore them.
- Not build work, in Beaux's view: lone punctuation left as image, the odd "2" of the
  Treatise's "12.".
- **Ectype will be shared with others** (Beaux, after 0.7.3): so it must be safe for people
  who didn't build it (checked downloads, nothing a web page or a shared project folder can
  exploit); Windows remains the only platform.
- Not for now: an XML export (ThML, CCEL's format, or TEI) beside the companion text files
  (Beaux, 0.9.0: the files are for their own searching, and XML wouldn't add to the .txt). Also
  discussed then, not decided: a SQLite full-text index ("Search the library" in Ectype) and a
  "Combine text files" command; offer them only if Beaux asks about searching again.
- An English known text for Train from fonts: only a maybe (corrections already teach plain
  English; special characters are Transliteration's).

## Lessons learned (problems and their causes)

- **Tesseract's training tools on Windows** (0.3.1): in the UB Mannheim package,
  `unicharset_extractor` and `combine_lang_model` can't start: its ICU needs a C++ runtime entry
  point (`_ZSt15__get_once_callv`) its own `libstdc++-6.dll` lacks, and no other runtime fits both
  it and Tesseract. Without them Hebrew's vowel points can't be added ("Too few images could be
  prepared"). Fix: `release.yml` tests each tool with only its folder and Windows' on PATH, and
  takes failing ones from MSYS2's Tesseract into `tesseract\training` with their DLLs;
  `train.tool()` looks there first. The smoke test trains Hebrew to prove it.
- **The app runs Tesseract's tools with a restricted PATH** and Windows error boxes off
  (`resources.tesseract_env`, `quiet_windows_errors`), so a user's other programs' DLLs can't
  interfere and a missing DLL fails quietly instead of with popups.
- **Updates must install over the existing copy wherever it is** (0.4.0): Beaux's install is in
  `D:\Program Files\Ectype OCR`. The updater used to decide all-users vs per-user from whether the
  app was under C:\Program Files and put a second copy on C:. It now reads the installer's
  uninstall entry (HKLM / HKCU) and passes `/DIR=` (`updates.installer_command`).
- **Training pool: the same lines set again must be kept** (0.4.0): fonts found twice (two
  folders) had all their lines deleted, because `Writer.remove` left the origin mapped and the
  identical new images were taken as present. Fixed in `pool.Writer.remove`; a font counts as done
  only if its images exist. Fonts are also deduplicated by name (`synthtrain.fonts_in`).
- **Fonts without Hebrew vowel points** count as *Partial* support (`synthtrain.level`): their
  lines are set without the points, since the typeface also appears in unpointed books.
- **Kraken release check** uses PP-OCRv6 small (`packaging/kraken_smoke.py` PREFERRED); training
  PP-OCRv6 tiny crashed without a message and is only tried as a diagnostic.
- **English reads only é among accented letters** (0.5.0): tessdata_best's `eng` has 112
  characters, é the only one beyond ASCII, so ḥ ā š ü ə came out as plain letters, silently.
  Fix: Train from fonts → Transliteration (`translit.py`: English prose with SBL Hebrew made from
  the WLC, other Semitic, IPA, European words) trains `eng`, adding the letters. `train._foreign`
  keeps modifier letters (ʾ ʿ ː ᵉ) and IPA θ β χ in English lines; Latin counts a letter with a
  combining mark (p̄) as one character (`_graphemes`). A partial font sets only the lines it can.
- **False "add a language" offers** (0.5.0): on Driver's Treatise the script detector's wrong
  guesses on smudged words (Devanagari 16, Cyrillic 9, Arabic 7 over 26 pages, three on one
  page) made the app offer Hindi and Arabic. `scripts.suggest` now needs three on a page on
  one page in 20 of the book (two to three pages).
- **Review couldn't confirm a correct flagged word** (0.5.0): Save ignored unchanged text. Now
  it confirms (green, "Confirmed", training line saved).
- **Italic i's lost their dots in the traced type** (0.5.0, Treatise "I gıve", "ıs sellıng"): the
  dot leans right, over the gap or the next letter, so `_clusters` (dot over a stem) left it
  out, joined it to the m, or alignment took it for a letter. `segment._float_marks` sets
  floating marks aside before alignment (not in words with quotes, ʾ ʿ or superscripts) and
  `_join_marks` gives them to the nearest i/j/accented letter; it also joins a broken-off
  piece beside a letter (the v's arm that made "give" look like "gize").
- **Footnote text copied interleaved with the next line** (0.5.0): a baseline fitted to
  old-style figures (3 4 5 7 9 descend) sloped 5 pt across the line. `NO_DESCENDER` keeps only
  0 1 2 6 8; a fitted slope over 0.01 from Tesseract's is replaced by Tesseract's
  (`fit_baselines`).
- **Glyph grouping crashed** ("all input arrays must have the same shape"): the feature width
  was rounded per instance from xh * s, which cancels out but not in floating point
  (`cluster._feature`).
- **IDML export stopped: "OSError: invalid reference"** (0.5.0): one of Beaux's installed
  Windows fonts opens but fails when FreeType draws a letter. Font matching
  (`fontmatch._distance`, `_horizontal_scale`) now passes over such a face.
- **Windows text files:** write list/box/gt files with `newline="\n"`; read tool output as UTF-8.
- **Qt in tests:** free dialogs on the interface thread (close, deleteLater, processEvents) or a
  worker thread's garbage collection crashes the run.
- **Agents in worktrees**: the package is installed editable from the main checkout, so an
  agent in `.claude/worktrees/…` must run with `PYTHONPATH=<its worktree>/src` (a full path;
  `$PWD` was refused) or it tests the main tree's code.

- **Kept results are judged by content, never by file times or hand-bumped versions**
  (`stamps.py`): `code_version()` (hash of the package's .py files; in the packaged app the
  build's `__version__`), `file_digest`, `stamp`. Cluster caches are `.npy`/`.npz` (no pickle
  anywhere in src/; old `.pkl` are deleted unread), keyed on the code and the instances'
  fingerprints; a page's instances on code + png + seg + labels + ocr digests. `clusters.json`
  holds `inputs` (`cluster.inputs_stamp`; `Project._stale`). Segmentation: `<page>.seg.stamp`
  (code, png, ocr.json digests; `segment.seg_fresh`). OCR: `<page>.ocr.stamp` holds the png's
  digest only (no code: a reading is not redone after an upgrade; one made before has no
  sidecar and is trusted once if newer than its png). `CACHE_VERSION`/`RESULT_VERSION` are gone.

## Decisions

- One OCR model per language (not per book), trained on a shared pool of every project's
  corrections, lines set in fonts, and scans matched to known text. Typeface-family models are
  chosen automatically per book; Kraken family models are stored as small packs over the general
  model. A new model replaces the one in use only if it does better.
- Training (0.5.0): "Train OCR model" does a **quick update** when little is new
  (`training.plan`): the model in use trained further on the new images plus 3x earlier ones
  (replay, so nothing is forgotten), few iterations; only the families the new images touch are
  retrained (Kraken packs of the others keep their old general model as `base`). Training
  afresh (`--full`, a box in the dialog) is for now and then. Beaux's complaint: two dozen
  corrections took as long as a whole training. Also: `.lstmf` cache, parallel prep and checks,
  the model in use's per-image errors kept (`<which>.errors.json`).
  Models and the pool live in the user folder (`%LOCALAPPDATA%\Ectype OCR`), so upgrades keep
  them; a model trained before 0.5.0 (no `general.items.json`) is taken to know the pool images
  older than its training time, so the first training after upgrading can be quick too.
- Known texts: Hebrew Bible (WLC), Greek New Testament (SBLGNT), Latin Vulgate (Clementine,
  public domain, one TSV from github.com/lukesmithxyz/vul; Train from fonts → Latin trains
  `lat`, a quarter of its lines with word-final æ). More languages need a reliable
  public-domain text the app can download. Hebrew prose (0.11.0, `hebrew-prose`): Project Ben-Yehuda's public domain
  works, unpointed, for unpointed lines in every Hebrew font (see 0.11.0). Syriac: the Peshitta OT (with deuterocanon, 46
  books, unvowelled) from ETCBC/peshitta's `plain/0.2/<Book>.txt` (Beaux chose it; its text is
  CC BY-NC 4.0, credited in CREDITS.md, downloaded on the user's machine for their own
  training; the repo's MIT licence covers its programs only). Train from fonts → Syriac
  trains `syr` (and installed Syriac Kraken models), set right to left with raqm's Syriac
  shaping. Arabic (Beaux's choice, both): the Qurʾān, Tanzil's "simple" text (CC BY 3.0,
  unchanged, credit, notice kept), from a verbatim copy in a public repository
  (`texts.QURAN_URL`, since 0.6.1; tested), else Tanzil's POST form `download.php`
  (quranType=simple, outType=txt-2, agree=true; untested); and the Smith–Van Dyck Bible
  (`ebible.org/Scriptures/arb-vd_vpl.zip`, public domain; downloaded and fingerprinted on
  Beaux's PC 2026-11-16, 5,268,940 bytes; not yet tried in the app; ebible.org and
  tanzil.net are blocked from the cloud session), verses interleaved; trains `ara`. A failing
  download leaves only that script unavailable (`synthtrain.support`, `generate`), marked
  "(no text)" in the window with the reason. Hebrew lines set from fonts (0.5.0,
  `synthtrain.hebrew_form`, VERSION 2) come in three forms: the Codex's accents (35%), as
  grammars print it (30%: points, and ֫ ole over a stress before the last syllable, found
  from the Codex's accent, `texts.grammar_style`), points only (the rest, and every line of
  a font without the accents). Beaux: the stress mark is common in grammars; accents too.
  Matching scans to the text (`align.py`) still uses it without accents.
- Kraken is an optional add-on (its own download), for non-Latin scripts.
- Review (0.5.0): a punctuation mark at a word's start or end is a box of its own
  (`review.parts`), since typed beside Hebrew it jumps about in the text box; the correction log
  still holds the whole word's text, so `carry_corrections` works unchanged. Saving a word
  unchanged confirms it (green, and its line becomes training data).
- Review (0.5.0): a missed letter is taken in by stretching the word's box (`BoxEditor`, dashed,
  drag an edge), a missed word by drawing one ("Add a word", `review.add_word`). Segmentation
  gives a word the ink inside its box, so the letter is then traced and erased from the
  background. Letters that stay keep their boxes (`review.place_chars`). Log entries now carry
  the word's box ("resized", "added"); adding a word shifts the line's later entries and word
  training images along one (`_make_room`).
- Traced mode draws every word as type (0.5.0; Beaux: "faking it is not the answer"). A word
  read with confidence under 60 (`cluster.VERBATIM_CONF`) has each letter traced from its own
  ink, a cluster of its own, so a misreading can't draw a letter the page lacks; characters
  with no ink stay in the text via ActualText. Only a word with no glyph at all stays image
  (Treatise: 329 image words -> 30; PDF 1.55 -> 1.71 MB). `--min-conf` is gone.
- Review's special characters (0.5.0, Beaux's design): an Ω button beside the correction box
  opens the characters used last (`characters.recent`, `characters.json` in the user folder)
  and "More characters…", a floating, non-modal `CharacterPane` (sets: superscripts,
  transliteration, accented Latin, combining marks, IPA, Greek, Hebrew points, Hebrew accents,
  punctuation; search by Unicode name). A click inserts at the cursor; combining marks are
  shown on ◌ and inserted without it.
- IDML: Facsimile is the static export (frames where the text stands, lines kept, notes as
  text in their frames); Reflow is the live one (docx-to-idml: real paragraphs, Word
  footnotes become InDesign footnotes where a superscript reference matching the note's
  number was found on its page, the rest gathered under "Notes"). Unicode superscripts from
  the OCR go to both as plain characters with superscript formatting (`plain_superscripts`);
  the PDF's text keeps the Unicode ones. The dialog asks Reflow or Facsimile **first**
  (0.5.0): it used to come after the layout and font matching, so in 0.4.0 Beaux never saw
  the choice (and a damaged font stopped the export before it); Reflow skips font matching.
- Training from fonts is in the app (Training → Train from fonts…) as well as the batch file
  `Train Hebrew and Greek.bat` (`ectype train-all`).
- Transliteration is a choice in Train from fonts that trains `eng` (not a language of its
  own), off by default; Hebrew in SBL academic style is generated from the WLC by rules of
  thumb (`translit.hebrew`), plus some in Gesenius' older style (ḳ, qᵉṭal). Generated IPA is
  made-up words, so it reads worst. Its lines also carry superscripts as Unicode characters
  (note numbers word¹, verse parts 3ᵃ; Treatise read them as "!", "?", "%").

## Test material and expected results

- `corpus/Pages from Treatise 01.pdf`: 26 pages of Driver's *Treatise on the Use of the Tenses
  in Hebrew*, typical scan quality; the hard test (English, italic, Greek, pointed Hebrew with
  stress accents, transliteration, footnotes). Stock eng+grc+heb, 207 s for a full run: English
  roman nearly exact; Greek good even in footnotes; italic often wrong ("faken", "zs seliing");
  superscript letters wrong (3ᵃ "3%"); transliteration wrong (Noʿŏmi "Nodmi"); pointed Hebrew
  poor (כָּרָה "173"). `corpus/E J. Young Inspiration-1.pdf`: 13 pages, English; a full traced
  run 106 s.
- Transliteration training (300 lines in each of 4 fonts, 3,000 iterations): eng's character
  errors on a 5th font 14.8% -> 4.5% (qūdšāʾ ʾabbāʾ read exactly; stock: "qiidSa' 'abba'").
- Quick update (Hebrew, 480 lines in 4 fonts, then 27 "corrections"): afresh 75 s, quick 40 s;
  the gain grows with the pool, since a quick update's size doesn't.
- A stretched box (Review): a word with its first letter left out of its box came out
  "xclamation" with the "e" left in the background; stretched and retyped, "exclamation" with
  nothing left behind.
- Update after corrections on Young (17 pages): 69 s in 0.5.0 (segment 2, cluster 43, fonts
  4, traced 20); about 21 s since (cluster 4-6, traced 11), with identical output.

## Planned

The list of planned work is in `TASKS.md` (kept there so every agent sees one list). What
stays here is what was measured or learned behind those items:

- **Training stamps by content** (T-007, done 2026-11-17 by a cheaper Claude agent in a
  worktree, checked line by line): `stamps.remembered_digest` (a file's content digest, kept
  in memory beside its size and time so a big file is read once a run). Font stamps
  (`synthtrain._stamp`, `_unpointed_stamp`), matched editions (`trainall._stamp`, no longer
  holding the scan's path), Manuscript Mode (`manuscript._stamp`: page image, segmenter, hand
  models) and a model's kept errors (`training._stamp`) hold content. **Each accepts the old
  form once** when it still matches the file, and rewrites it (`font_done(old=)`, `_same`,
  `_old_stamp`), so Beaux's 112,000 Hebrew and 149,600 Greek lines are not set again; it is
  one-way (an older version would then see a mismatch). `VERSION`/`SCRIPT_VERSION`/
  `UNPOINTED_VERSION` stay hand-kept on purpose (a code hash would remake an hour of lines
  after every update). **Left on file times on purpose**: `pool.Writer.add`'s shortcut
  (size, time, text hash: only skips copying an unchanged source image; the item's id is
  already its content) and `training.known_items` (a pre-0.5.0 model is taken to know images
  older than its training time; nothing to compare by content, used once). Both would need
  every pool image opened (2 million files, each scanned by Defender). Cost to know: each
  run reads every usable font once (Train from fonts) and each model or scan once.
- **Kraken as the main reader** (Beaux: "more accurate and much stronger"): measure first,
  Tesseract against Kraken models on the Treatise and Young with checked pages, before making it
  the default; the engine is a ~290 MB download and Ectype's tracing needs each letter's place.
  **Party** (Kiessling's page model, Beaux chose it for its low listed error rate): needs the
  separate `party` package, not Kraken's line reader; check its speed on CPU, its size, and
  whether it gives each letter's place (traced PDFs need it) before offering it. Listed error
  rates come from each model's own test pages, so they don't compare across models.
- **Kraken reads the whole page: measured, not built** (after 0.11.0). On the grammar's PDF page 5
  (corpus/truth), Kraken finding the lines itself (blla, as Manuscript Mode does) and reading them
  with PP-OCRv6 medium: 2.9% of words / 1.8% of letters wrong, 34 lines, 84 s to find the lines and
  15 s to read on 4 CPU cores; Tesseract's lines with Kraken rereading the Hebrew: 2.5% / 1.2%, about
  16 s a page. It also set a paragraph's large first word as a line of its own, out of order. So
  for printed books the rereading stays; whole-page reading is worth it only where Tesseract's
  lines fail (columns, curved or skewed lines), which Manuscript Mode already covers. Try it
  again on such a book if Beaux has one.
- Manuscripts, later: straightening curved pages (Beaux: not now); training on Intel graphics
  (needs changes to Kraken); a Hebrew manuscript model tried on Beaux's PC (BiblIA, Zenodo).
- Possibly an English known text for Train from fonts (Latin is done: the Vulgate).
- **Better reading of Driver's Treatise** (accents, the stress mark and superscripts are in
  the training lines since 0.5.0): train Hebrew on lines in fonts like Driver's and measure on
  the Treatise. A checked transcription of a few Treatise
  pages (Beaux can correct or confirm one) would give real error rates.
- **Lone punctuation left as image**: the 30 words the Treatise still draws as image are
  nearly all ; : , with no ink tied to them (`traced.place_page`, "no glyph").
- Syriac with vowels: the Peshitta text is unvowelled; vowelled Syriac is learned only from
  corrections.
