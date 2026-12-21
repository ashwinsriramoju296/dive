"""Web observation and browser actions for dive.

Playwright + Chromium are optional.  When they are missing, observe and a plain
act (open only) fetch the HTML with urllib and render a PNG summary card.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import shutil
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

from .font import draw_text, wrap_text
from .png import Canvas, parse_color

USER_AGENT = "dive/0.1 (+https://github.com/ashwinsriramoju296/dive)"
MAX_HTML_BYTES = 2_000_000
SUMMARY_TEXT_LIMIT = 4000


class DiveError(RuntimeError):
    """A user-facing dive error."""


def _first_line(exc: BaseException, limit: int = 400) -> str:
    return " ".join(str(exc).split())[:limit]


def clean_text(value: str) -> str:
    return " ".join((value or "").split())


def _resolve_backend(backend: str | None) -> str:
    choice = (backend or os.environ.get("DIVE_BACKEND") or "auto").strip().lower()
    if choice not in {"auto", "playwright", "http"}:
        raise DiveError(f"unknown backend {choice!r}; use auto, playwright or http")
    return choice


class _SummaryParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.headings: list[str] = []
        self.links: list[dict[str, str]] = []
        self._skip_depth = 0
        self._in_title = False
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._link_stack: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = True
        elif tag in {"h1", "h2", "h3"}:
            self._heading_tag = tag
            self._heading_parts = []
        elif tag == "a":
            href = dict(attrs).get("href")
            if href and len(self.links) < 100:
                self.links.append({"text": "", "href": urljoin(self.base_url, href)})
                self._link_stack.append(len(self.links) - 1)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript"}:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = False
        elif tag == self._heading_tag:
            heading = clean_text("".join(self._heading_parts))
            if heading and len(self.headings) < 20:
                self.headings.append(heading[:200])
            self._heading_tag = None
            self._heading_parts = []
        elif tag == "a" and self._link_stack:
            self._link_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._link_stack:
            index = self._link_stack[-1]
            if len(self.links[index]["text"]) < 1000:
                self.links[index]["text"] += data
        if self._heading_tag:
            if sum(len(part) for part in self._heading_parts) < 1000:
                self._heading_parts.append(data)
        if not self._in_title:
            self.text_parts.append(data)

    def close(self) -> None:
        super().close()
        if self._heading_tag is not None:
            heading = clean_text("".join(self._heading_parts))
            if heading and len(self.headings) < 20:
                self.headings.append(heading[:200])


def parse_html(html: str, base_url: str) -> dict:
    """Extract title, headings, links and text from HTML."""
    parser = _SummaryParser(base_url)
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        # HTMLParser is forgiving, but keep whatever was collected if it fails.
        pass
    title = clean_text("".join(parser.title_parts))
    if not title:
        title = urlparse(base_url).netloc or base_url
    full_text = clean_text(" ".join(parser.text_parts))
    links = []
    for link in parser.links[:25]:
        href = link["href"]
        if not href:
            continue
        links.append({"text": clean_text(link["text"])[:120], "href": href})
    return {
        "title": title[:300],
        "headings": parser.headings[:20],
        "links": linÖX§zÍ¸×ß\…ªìrëS…ëh¢V¥­æÊ¶§NŠŞiÛazjŞiÛh¢Z.¶›­‰Ùbr
P
1ø•Û-v‹­¡÷ìzŞ¹ß§Kˆœİ]\Èˆİ[[X\VÈœİ]\È—Kˆ˜˜XÚÙ[™ˆš‹ˆœØÜ™Y[œÚİˆİŠİ]
KˆœØÜ™Y[œÚİÚÚ[™ˆœİ[[X\WØØ\™‹ˆÚYˆØ\™İÚYˆšZYÚˆØ\™ÚZYÚˆœİ\ÈˆŞÈ˜Xİ[Ûˆˆ›Ü[ˆ‹\™Ù]ˆ\››ÚÈˆY_WKˆšXY[™ÜÈˆİ[[X\VÈšXY[™ÜÈ—Kˆ›[šÜÈˆÛ›Ü›X[\ÙWÛ[šÜÊİ[[X\VÈ›[šÜÈ—JKˆ^ˆİ[[X\VÈ^—Kˆ^Û[™İˆİ[[X\VÈ^Û[™İ—Kˆ››İHˆ›İKˆBˆYˆ˜[˜XÚ×Ü™X\ÛÛ‚ˆ™\İ[È™˜[˜XÚ×Ü™X\ÛÛˆ—HH˜[˜XÚ×Ü™X\ÛÛ‚ˆ™]\›ˆ™\İ[‚‚™Yˆ\ØÛİ™\—Øœ›İÜÙ\œÊ
HOˆ\İÙXİN‚ˆˆˆ‘š[™Ú›ÛZ][KĞÚ›ÛYH^Xİ]X›\ÈÛˆU[™[ˆH^]ÜšYÚœ›İÜÙ\ˆØXÚKˆˆˆ‚ˆ›İ[™ˆ\İÙXİHH×BˆÙY[ˆÙ]Üİ—HHÙ]

B‚ˆ›Üˆ˜[YH[ˆ
˜Ú›ÛZ][H‹˜Ú›ÛZ][KXœ›İÜÙ\ˆ‹™ÛÛÙÛKXÚ›ÛYH‹™ÛÛÙÛKXÚ›ÛYK\İX›H‹˜Ú›ÛYHŠN‚ˆ]HÚ][ÚXÚ
˜[YJBˆYˆ][™]›İ[ˆÙY[‚ˆÙY[‹˜Y
]
Bˆ›İ[™˜\[™
È›˜[YHˆ˜[YKœ]ˆ]œÛİ\˜ÙHˆ”UŸJB‚ˆ›ÛİÎˆ\İÔ]HH×Bˆ[—Ü]HÜË™[š\›Û‹™Ù]
”VUÔ’QÒĞ”“ÕÔÑT”×ÔUŠBˆYˆ[—Ü]‚ˆ›ÛİË˜\[™
]
[—Ü]
K™^[™\Ù\Š
JBˆ›ÛİË˜\[™
]šÛYJ
HÈ‹˜ØXÚHˆÈ›\Ë\^]ÜšYÚŠBˆ›ÛİØØXÚHH]
‹Ü›ÛİË˜ØXÚKÛ\Ë\^]ÜšYÚŠBˆYˆ›ÛİØØXÚH›İ[ˆ›ÛİÎ‚ˆ›ÛİË˜\[™
›ÛİØØXÚJB‚ˆ^Xİ]X›WÛ˜[Y\ÈH
˜Ú›ÛYH‹šXY\Ü×ÜÚ[‹˜Ú›ÛYKZXY\ÜË\Ú[ŠBˆ›Üˆ›Ûİ[ˆ›ÛİÎ‚ˆN‚ˆYˆ›İ›Ûİš\×Ù\Š
N‚ˆÛÛ[YBˆ^Ù\ÔÑ\œ›Ü‚ˆÛÛ[YBˆN‚ˆÚ[™[ˆHÛÜY
›Ûİš]\™\Š
JBˆ^Ù\ÔÑ\œ›Ü‚ˆÛÛ[YBˆ›ÜˆÚ[[ˆÚ[™[‚ˆYˆ›İÚ[š\×Ù\Š
HÜˆ›İÚ[›˜[YKœİ\İÚ]

˜Ú›ÛZ][KH‹˜Ú›ÛZ][WÚXY\Ü×ÜÚ[HŠJN‚ˆÛÛ[YBˆ›Üˆ^Xİ]X›WÛ˜[YH[ˆ^Xİ]X›WÛ˜[Y\Î‚ˆ›Üˆ]\›ˆ[ˆ
ˆŠŠ‹ŞÙ^Xİ]X›WÛ˜[Y_H‹
N‚ˆ›ÜˆØ[™Y]H[ˆÚ[™ÛØŠ]\›ŠN‚ˆYˆØ[™Y]Kš\×Ùš[J
N‚ˆ]İ^HİŠØ[™Y]JBˆYˆ]İ^›İ[ˆÙY[‚ˆÙY[‹˜Y
]İ^
Bˆ›İ[™˜\[™
ˆÈ›˜[YHˆÚ[›˜[YKœ]ˆ]İ^œÛİ\˜ÙHˆœ^]ÜšYÚXØXÚHŸBˆ
Bˆœ™XZÂˆ™]\›ˆ›İ[™