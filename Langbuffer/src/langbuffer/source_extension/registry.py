"""Normalización pura. Reconoce IDs; no decide si una emisión está activa."""
import re
from urllib.parse import parse_qs, urlsplit
from .contracts import Platform, SourceError, SourceRef

YT_ID = r"[A-Za-z0-9_-]{11}"
FB_ID = r"[0-9]{1,30}"
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
FB_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com",
            "web.facebook.com"}
RUMBLE_HOSTS = {"rumble.com", "www.rumble.com", "m.rumble.com"}
RUMBLE_ID = r"v[0-9a-z]{1,16}"
# Páginas de Rumble que también empiezan por "v" y no son un video.
RUMBLE_PAGES = {"videos", "video", "vod"}


def _single(query, name):
    values = query.get(name, ())
    return values[0] if len(values) == 1 else ""


def rumble_ref(path):
    """Página de video (/v7j6nhc-titulo.html) o reproductor embebido (/embed/v6xyz)."""
    match = re.fullmatch(r"/embed/(?:[0-9a-z]+\.)?(" + RUMBLE_ID + ")", path,
                         re.IGNORECASE)
    if match:
        identifier = match[1].lower()
        return SourceRef(Platform.RUMBLE, identifier,
                         "https://rumble.com/embed/" + identifier + "/")
    match = re.fullmatch(r"/(" + RUMBLE_ID + r")(?:-[A-Za-z0-9._~%-]{0,300})?(?:\.html)?",
                         path, re.IGNORECASE)
    if not match or match[1].lower() in RUMBLE_PAGES:
        raise SourceError("rumble_direct_video_link_required")
    # Rumble resuelve el video desde la página; conservar la ruta tal cual.
    return SourceRef(Platform.RUMBLE, match[1].lower(), "https://rumble.com" + path)


def normalize_url(raw: str) -> SourceRef:
    value = raw.strip()
    if len(value) > 4096 or any(c.isspace() or ord(c) < 32 for c in value):
        raise SourceError("invalid_source_url")
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or parsed.username or parsed.password
                or parsed.port is not None):
            raise SourceError("https_source_without_credentials_required")
        host = parsed.hostname or ""
        query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=40)
    except ValueError:
        raise SourceError("invalid_source_url") from None
    path = parsed.path.rstrip("/")
    if host in YT_HOSTS or host == "youtu.be":
        if "list" in query:
            raise SourceError("youtube_playlist_out_of_scope")
        identifier = ""
        if host == "youtu.be":
            match = re.fullmatch("/(" + YT_ID + ")", path)
            identifier = match[1] if match else ""
        elif path == "/watch":
            identifier = _single(query, "v")
        else:
            match = re.fullmatch("/live/(" + YT_ID + ")", path)
            identifier = match[1] if match else ""
        if not re.fullmatch(YT_ID, identifier):
            raise SourceError("youtube_direct_live_link_required")
        return SourceRef(Platform.YOUTUBE, identifier,
                         "https://www.youtube.com/watch?v=" + identifier)
    if host in FB_HOSTS:
        identifier = ""
        if path in {"/watch", "/watch/live", "/video.php"}:
            identifier = _single(query, "v")
        else:
            match = re.fullmatch(
                r"/(?:[A-Za-z0-9._-]+/)?videos/(" + FB_ID + ")", path)
            identifier = match[1] if match else ""
        if not re.fullmatch(FB_ID, identifier):
            raise SourceError("facebook_direct_video_link_required")
        return SourceRef(Platform.FACEBOOK, identifier,
                         "https://www.facebook.com/watch/?v=" + identifier)
    if host in RUMBLE_HOSTS:
        return rumble_ref(path)
    if host in {"fb.watch", "www.fb.watch"}:
        raise SourceError("facebook_direct_video_link_required")
    raise SourceError("unsupported_source_host")

