"""Writers that produce *valid* PDF, DOCX, XLSX and TXT canary documents.

Each writer is deterministic for a given (seed, category, units) triple, so
regeneration with the same configuration yields byte-identical files. ZIP based
formats (DOCX/XLSX) are normalised to fixed entry timestamps and fixed core
properties to remove wall-clock dependence.
"""

from __future__ import annotations

import datetime as _dt
import random
import re
import zipfile
from pathlib import Path
from typing import Callable

from craion.canary import content

FIXED_DT = _dt.datetime(2020, 1, 1, 0, 0, 0)
_ZIP_DT = (2020, 1, 1, 0, 0, 0)

Writer = Callable[[Path, int, str, int], None]


def _rng(seed: int) -> random.Random:
    return random.Random(seed)


def write_txt(path: Path, seed: int, category: str, units: int) -> None:
    rng = _rng(seed)
    lines = [content.SYNTHETIC_NOTICE, content.title(rng, category), ""]
    if category in ("inventory", "spreadsheet"):
        lines.append(",".join(content.table_header(category)))
        lines += [",".join(str(v) for v in content.table_row(rng, category, i)) for i in range(units)]
    else:
        lines += [content.paragraph(rng, category, i) + "\n" for i in range(units)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_pdf(path: Path, seed: int, category: str, units: int) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    rng = _rng(seed)
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, invariant=1, title="CRAION synthetic canary",
        author="CRAION (synthetic)", creator="CRAION", subject=content.SYNTHETIC_NOTICE,
    )
    story = [Paragraph(content.SYNTHETIC_NOTICE, styles["Italic"]),
             Paragraph(content.title(rng, category), styles["Title"]), Spacer(1, 12)]
    for i in range(units):
        story.append(Paragraph(content.paragraph(rng, category, i), styles["BodyText"]))
    doc.build(story)


def write_docx(path: Path, seed: int, category: str, units: int) -> None:
    import docx

    rng = _rng(seed)
    d = docx.Document()
    d.add_paragraph(content.SYNTHETIC_NOTICE)
    d.add_heading(content.title(rng, category), level=1)
    if category in ("inventory", "spreadsheet"):
        header = content.table_header(category)
        t = d.add_table(rows=1, cols=len(header))
        for cell, h in zip(t.rows[0].cells, header):
            cell.text = h
        for i in range(units):
            cells = t.add_row().cells
            for cell, v in zip(cells, content.table_row(rng, category, i)):
                cell.text = str(v)
    else:
        for i in range(units):
            d.add_paragraph(content.paragraph(rng, category, i))
    cp = d.core_properties
    cp.author = "CRAION (synthetic)"
    cp.title = "CRAION synthetic canary"
    cp.comments = content.SYNTHETIC_NOTICE
    cp.created = FIXED_DT
    cp.modified = FIXED_DT
    cp.last_modified_by = "CRAION"
    cp.revision = 1
    d.save(str(path))
    normalize_zip(path)


def write_xlsx(path: Path, seed: int, category: str, units: int) -> None:
    from openpyxl import Workbook

    rng = _rng(seed)
    wb = Workbook()
    ws = wb.active
    ws.title = "data"
    ws.append([content.SYNTHETIC_NOTICE])
    ws.append([content.title(rng, category)])
    if category in ("inventory", "spreadsheet"):
        ws.append(content.table_header(category))
        for i in range(units):
            ws.append(content.table_row(rng, category, i))
    else:
        ws.append(["paragraph_no", "text"])
        for i in range(units):
            ws.append([i + 1, content.paragraph(rng, category, i)])
    wb.properties.creator = "CRAION (synthetic)"
    wb.properties.created = FIXED_DT
    wb.properties.modified = FIXED_DT
    wb.properties.lastModifiedBy = "CRAION"
    wb.save(str(path))
    normalize_zip(path)


def normalize_zip(path: Path) -> None:
    """Rewrite a ZIP container with fixed timestamps so its bytes are reproducible."""
    with zipfile.ZipFile(path, "r") as zin:
        entries = [(info, zin.read(info.filename)) for info in zin.infolist()]
    # Some writers (openpyxl) stamp the save time into core properties; pin it.
    fixed = FIXED_DT.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    entries = [(info, re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:)", rb"\g<1>" + fixed + rb"\g<2>", data)
                if info.filename == "docProps/core.xml" else data) for info, data in entries]
    tmp = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(tmp, "w") as zout:
        for info, data in entries:
            zi = zipfile.ZipInfo(info.filename, date_time=_ZIP_DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zout.writestr(zi, data)
    tmp.replace(path)


WRITERS: dict[str, Writer] = {"txt": write_txt, "pdf": write_pdf, "docx": write_docx, "xlsx": write_xlsx}


def write_to_size(path: Path, fmt: str, seed: int, category: str, target_bytes: int,
                  tolerance: float = 0.15, max_iter: int = 12) -> tuple[int, int]:
    """Write a document whose size approximates ``target_bytes``.

    Returns ``(units, actual_size)``. The number of content units (paragraphs or
    rows) is adjusted by proportional search followed by bisection. If the
    tolerance cannot be met (e.g. format overhead exceeds a tiny target) the
    closest attempt is kept and its real size is returned - never a fabricated one.
    """
    writer = WRITERS[fmt]
    units = 4
    seen: set[int] = set()
    best: tuple[float, int, int] | None = None
    for _ in range(max_iter):
        seen.add(units)
        writer(path, seed, category, units)
        size = path.stat().st_size
        err = abs(size - target_bytes) / target_bytes
        if best is None or err < best[0]:
            best = (err, units, size)
        if err <= tolerance:
            return units, size
        nxt = max(1, round(units * target_bytes / max(size, 1)))
        if nxt == units:
            nxt = units + 1 if size < target_bytes else units - 1
        if nxt < 1 or nxt in seen:
            break
        units = nxt
    assert best is not None
    if path.stat().st_size != best[2]:
        writer(path, seed, category, best[1])
    return best[1], path.stat().st_size
