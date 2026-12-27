"""Serves the app screens from static/.

The page is written in many small files. The browser gets one script and one stylesheet, joined here in the order below,
compressed, and sent again only after a file has changed. An edit shows on the next reload: there is no build step.
"""
import gzip
import hashlib
from functools import lru_cache
from pathlib import Path

from django.http import HttpResponse
from django.urls import path
from django.utils.cache import get_conditional_response, patch_vary_headers

STATIC = Path(__file__).resolve().parent.parent / "static"

# Order matters: a file may use what the files above it define.
SCRIPTS = [f"js/{name}.js" for name in (
    "core/helpers", "core/motion", "pages/sign-in", "core/shell",
    "pages/letters", "pages/statistics", "pages/account", "pages/applications", "pages/application", "pages/profile", "pages/answers",
    "pages/job-sites", "core/polling", "core/widgets", "core/inbox",
    "pages/tracker", "pages/documents", "pages/assistant", "core/charts", "pages/interview", "pages/skills", "pages/companies",
    "pages/knowledge", "pages/dashboard", "pages/settings", "pages/jobs", "pages/roadmaps", "pages/practice", "pages/ready",
    "core/speech", "pages/resume-fixes", "start")]
STYLES = ["css/base.css", "css/pages.css", "css/prep.css"]

# address: (files, content type)
FILES = {
    "": (["index.html"], "text/html; charset=utf-8"),
    "app.js": (SCRIPTS, "text/javascript; charset=utf-8"),
    "app.css": (STYLES, "text/css; charset=utf-8"),
    "sw.js": (["sw.js"], "text/javascript; charset=utf-8"),
    "manifest.webmanifest": (["manifest.webmanifest"], "application/manifest+json"),
    "icon.svg": (["icon.svg"], "image/svg+xml"),
    "fonts/inter.woff2": (["fonts/inter.woff2"], "font/woff2"),
}


@lru_cache(maxsize=32)
def _load(files: tuple[str, ...], stamp: tuple[int, ...]) -> tuple[bytes, bytes, str]:
    """The joined content, the same content compressed, and a tag that changes with it. `stamp` makes an edit a new entry."""
    data = b"\n".join((STATIC / f).read_bytes() for f in files)
    return data, gzip.compress(data, 9, mtime=0), hashlib.sha256(data).hexdigest()[:20]


def screen(files: list[str], content_type: str):
    def view(request):
        data, packed, tag = _load(tuple(files), tuple((STATIC / f).stat().st_mtime_ns for f in files))
        use_gzip = "gzip" in request.headers.get("Accept-Encoding", "") and len(packed) < len(data)
        response = HttpResponse(packed if use_gzip else data, content_type=content_type)
        if use_gzip:
            response["Content-Encoding"] = "gzip"
        response["ETag"] = f'"{tag}{"-gz" if use_gzip else ""}"'
        response["Cache-Control"] = "no-cache"  # keep a copy, but ask first whether it is still current
        patch_vary_headers(response, ["Accept-Encoding"])
        return get_conditional_response(request, etag=response["ETag"], response=response)
    return view


urlpatterns = [path(address, screen(*spec)) for address, spec in FILES.items()]
