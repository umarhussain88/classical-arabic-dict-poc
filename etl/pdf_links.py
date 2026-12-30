"""Deterministic single-page Archive.org BookReader URL resolvers for Lane, Lisān al-ʿArab, and Tāj al-ʿArūs.

Uses Internet Archive's BookReader `/details/<item>/<subprefix>/page/n<N>/mode/1up?view=theater`
so browsers stream only the single ~150 KB page image instead of downloading 30–50 MB PDFs.
"""

from __future__ import annotations

import re
from urllib.parse import quote

_VOL_PAGE_RE = re.compile(r"Vol\.\s*(\d+),\s*p\.\s*(\d+)")
_LANE_PAGE_RE = re.compile(r"(\d+)")

# E. W. Lane's Arabic-English Lexicon (8 Parts, London 1863–1893, continuous pagination 1..3064)
_LANE_ARCHIVE_ITEM = "ArabicEnglishLexicon.CopiousEasternSources.EnlargedSuppl.Kamoos.Lane.Poole.1863"
_LANE_PARTS: tuple[tuple[int, int, int, str, int], ...] = (
    # (part_no, start_print_page, end_print_page, BookReader file_subprefix, approx_frontmatter_pages)
    (1, 1, 368, "01.ArabicEnglLex.v1p1.let.1.2.3.4..Alif.Ba.Ta.Tha..Lane.1863.", 38),
    (2, 369, 837, "02.ArabicEnglLex.v1p2.let.5.6.7..Jim.Cha.Kha.Lane1865.", 12),
    (3, 838, 1280, "03.ArabicEnglLex.v1p3.let.8.9.10.11.Dal.Dhal.Ra.Zay.Lane.1867", 12),
    (4, 1281, 1757, "04.ArabicEnglLex.v1p4.let.12.13.14.Sin.Shin.Sad.Lane.1872.", 10),
    (5, 1758, 2219, "05.ArabicEnglLex.v1p5.let.15.16.17.18..Dad.Tad.Zad.Ayin..Lane.1874.1877.1893.", 10),
    (6, 2220, 2475, "06.ArabicEnglLex.v1p6.let.19.20.Ghayin.Fa.Lane-Poole.1877.", 42),
    (7, 2476, 2749, "07.ArabicEnglLex.v1p7.let.21.22.23.24.Qaf.Kaf.Lam.Mim..Lane-Poole.1885.", 14),
    (8, 2750, 3200, "08.ArabicEnglLex.v1p8.let25.26.27.28.Nun.Ha.Waw.Ya..Lane-Poole.1893.", 10),
)

# Ibn Manẓūr's Lisān al-ʿArab (Dar Sadir, Beirut, 15 vols — collated per OpenITI lisan.yml)
_LISAN_FILES: dict[int, tuple[str, str]] = {
    1: ("LissanaAlArab", "01_10576"),
    2: ("LissanaAlArab", "02_10577"),
    3: ("LissanaAlArab", "03_10578"),
    4: ("LissanaAlArab", "04_10579"),
    5: ("LissanaAlArab", "05_10580"),
    6: ("LissanaAlArab", "06_10581"),
    7: ("LissanaAlArab", "07_10582"),
    8: ("LissanaAlArab", "08_10583"),
    9: ("LissanaAlArab", "09_10584"),
    10: ("LissanaAlArab", "10_10585"),
    11: ("LissanaAlArab", "11_10586"),
    12: ("lis01804", ""),  # Vol. 12 fallback to full Dar Sadir Archive collection viewer
    13: ("LissanaAlArab", "13_10588"),
    14: ("LissanaAlArab", "14_10589"),
    15: ("LissanaAlArab", "15_10590"),
}

# Murtaḍā al-Zabīdī's Tāj al-ʿArūs (Kuwait / Dar al-Hidaya 40-volume edition on Archive.org)
_TAJ_ARCHIVE_ITEM = "TajAl0Arus"
_TAJ_BUNDLES: tuple[tuple[int, int, str], ...] = (
    (1, 3, "1-2-3= أ - ب"),
    (4, 7, "4-5-6-7= ب-ت-ث-ج-ح-خ-د"),
    (8, 10, "8-9-10= د ذ ر"),
    (11, 13, "11-12-13= ر"),
    (14, 16, "14-15-16= ر ز س"),
    (17, 19, "17-18-19=س ش ص ض ط"),
    (20, 22, "20-21-22= ط ظ ع غ"),
    (23, 25, "23-24-25= ف ق"),
    (26, 28, "26-27-28= ق ك ل"),
    (29, 31, "29-30-31= ل م"),
    (32, 34, "32-33-34= م ن"),
    (35, 37, "35-36-37= ن ه و ي"),
    (38, 40, "38-39-40= و ي"),
)


def _bookreader_url(item: str, subprefix: str, page_no: int) -> str:
    """Build an Archive.org single-page BookReader URL (fast image streaming, no full PDF download)."""
    return f"https://archive.org/details/{item}/{quote(subprefix)}/page/n{max(1, page_no)}/mode/1up?view=theater"


def lane_pdf_info(page_str: str) -> dict[str, str]:
    """Return {'label': 'Part 7, p. 2590', 'pdf_url': '...'} for a Lane page reference."""
    m = _LANE_PAGE_RE.search(page_str or "")
    if not m:
        return {
            "label": "",
            "pdf_url": f"https://archive.org/details/{_LANE_ARCHIVE_ITEM}",
        }
    pno = int(m.group(1))
    for part_no, start_p, end_p, subprefix, frontmatter in _LANE_PARTS:
        if start_p <= pno <= end_p:
            scan_page = max(1, (pno - start_p) + frontmatter)
            return {
                "label": f"Part {part_no}, p. {pno}",
                "pdf_url": _bookreader_url(_LANE_ARCHIVE_ITEM, subprefix, scan_page),
            }
    return {
        "label": f"p. {pno}",
        "pdf_url": f"https://archive.org/details/{_LANE_ARCHIVE_ITEM}",
    }


def lisan_pdf_info(vol_page_str: str) -> dict[str, str]:
    """Return {'label': 'Vol. 1, p. 698', 'pdf_url': '...'} for a Dar Sadir Lisān reference."""
    m = _VOL_PAGE_RE.search(vol_page_str or "")
    if not m:
        return {"label": vol_page_str or "", "pdf_url": "https://archive.org/details/LissanaAlArab"}
    vol, page = int(m.group(1)), int(m.group(2))
    item, subprefix = _LISAN_FILES.get(vol, ("LissanaAlArab", ""))
    url = _bookreader_url(item, subprefix, page) if subprefix else f"https://archive.org/details/{item}"
    return {"label": f"Vol. {vol}, p. {page}", "pdf_url": url}


def taj_pdf_info(vol_page_str: str) -> dict[str, str]:
    """Return {'label': 'Vol. 13, p. 246 (~scan)', 'pdf_url': '...'} for a 40-vol Tāj al-ʿArūs reference."""
    m = _VOL_PAGE_RE.search(vol_page_str or "")
    if not m:
        return {"label": vol_page_str or "", "pdf_url": f"https://archive.org/details/{_TAJ_ARCHIVE_ITEM}"}
    vol, page = int(m.group(1)), int(m.group(2))
    for v_start, v_end, subprefix in _TAJ_BUNDLES:
        if v_start <= vol <= v_end:
            approx_page = max(1, (vol - v_start) * 560 + page)
            return {
                "label": f"Vol. {vol}, p. {page} (~Vols {v_start}–{v_end} scan)",
                "pdf_url": _bookreader_url(_TAJ_ARCHIVE_ITEM, subprefix, approx_page),
            }
    return {"label": f"Vol. {vol}, p. {page}", "pdf_url": f"https://archive.org/details/{_TAJ_ARCHIVE_ITEM}"}
