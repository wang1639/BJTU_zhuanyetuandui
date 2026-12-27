import http.client
import ipaddress
import math
import os
import re
import socket
import ssl
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

from .recognition import CheckTask, MAX_VIDEO_SECONDS, RecognitionError, remaining

# 默认限制仍为 250 MiB；可通过 REVIEW_MAX_VIDEO_BYTES 为较长课次显式放宽。
MAX_DOWNLOAD_BYTES = int(os.getenv("REVIEW_MAX_VIDEO_BYTES", str(250 * 1024 * 1024)))
MAX_PLAYLIST_BYTES = 1024 * 1024
MAX_RESOURCES = 2000
MAX_REDIRECTS = 5
MAX_NETWORK_WAIT = 8
TLS_CONTEXT = ssl.create_default_context()


def public_address(host: str, port: int) -> str:
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise RecognitionError("MEDIA_UNREACHABLE", "无法解析视频链接地址。")
    for _, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast or getattr(ip, "is_site_local", False):
            raise RecognitionError("MEDIA_URL_BLOCKED", "视频转写只允许访问公网媒体地址。")
    return addresses[0][4][0]


class VideoDownload:
    def __init__(self, deadline: float, check: CheckTask):
        self.deadline = deadline
        self.check = check
        self.downloaded = 0
        self.resources = 0

    def timeout(self) -> float:
        self.check()
        return min(MAX_NETWORK_WAIT, remaining(self.deadline))

    def fetch(self, url: str, destination: Path, limit: int) -> tuple[str, str]:
        for _ in range(MAX_REDIRECTS + 1):
            self.resources += 1
            if self.resources > MAX_RESOURCES:
                raise RecognitionError("MEDIA_TOO_LARGE", "HLS 资源数量超过限制。")
            try:
                parsed = urlsplit(url)
                host = parsed.hostname
                if (parsed.scheme not in {"http", "https"} or not host or parsed.username is not None
                        or parsed.password is not None or any(ord(char) <= 32 or ord(char) == 127 for char in url)
                        or "\\" in url):
                    raise RecognitionError("MEDIA_URL_BLOCKED", "转写仅接受无登录凭据的 HTTP(S) 媒体链接。")
                if Path(parsed.path).suffix.lower() in {".htm", ".html"}:
                    raise RecognitionError("MEDIA_PAGE_ONLY", "平台页面仅供外部打开，请提供可直接访问的视频地址。")
                secure = parsed.scheme == "https"
                port = parsed.port or (443 if secure else 80)
                self.timeout()
                address = public_address(host, port)
                server_name = host.encode("idna").decode("ascii")
                request_path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
                with socket.create_connection((address, port), timeout=self.timeout()) as connection:
                    transport = TLS_CONTEXT.wrap_socket(connection, server_hostname=server_name) if secure else connection
                    try:
                        client = http.client.HTTPConnection(server_name, port)
                        client.sock = transport
                        client.request("GET", request_path, headers={
                            "Host": parsed.netloc.encode("idna").decode("ascii"),
                            "Accept-Encoding": "identity", "Connection": "close",
                        })
                        response = client.getresponse()
                        with response:
                            if response.status in {301, 302, 303, 307, 308} and response.getheader("Location"):
                                url = urljoin(url, response.getheader("Location"))
                                continue
                            if response.status in {401, 403, 407}:
                                raise RecognitionError("MEDIA_AUTH_REQUIRED", "视频需要登录、权限或有效链接。")
                            if response.status != 200:
                                raise RecognitionError("MEDIA_UNREACHABLE", "视频地址不可访问或链接已失效。")
                            mime = response.getheader("Content-Type", "").partition(";")[0].strip().lower()
                            if mime in {"text/html", "application/xhtml+xml"}:
                                raise RecognitionError("MEDIA_PAGE_ONLY", "该链接返回了网页，请在外部打开或提供公开视频地址。")
                            if mime in {"application/vnd.apple.mpegurl", "application/x-mpegurl", "audio/mpegurl"}:
                                limit = min(limit, MAX_PLAYLIST_BYTES)
                            self.consume(response, destination, limit)
                            return url, mime
                    finally:
                        transport.close()
            except TimeoutError:
                raise RecognitionError("TASK_TIMEOUT", "读取视频地址超时，请重试。") from None
            except (OSError, ValueError, UnicodeError, http.client.HTTPException):
                raise RecognitionError("MEDIA_UNREACHABLE", "视频地址无法连接或响应无效。") from None
        raise RecognitionError("MEDIA_UNREACHABLE", "视频地址重定向次数过多。")

    def consume(self, response: http.client.HTTPResponse, destination: Path, limit: int) -> None:
        length = response.getheader("Content-Length")
        limit = min(limit, MAX_DOWNLOAD_BYTES - self.downloaded)
        if length and int(length) > limit:
            raise RecognitionError("MEDIA_TOO_LARGE", "视频或播放列表超过下载大小限制。")
        received = 0
        with destination.open("wb") as target:
            while True:
                block = response.read1(min(65536, limit - received + 1))
                if not block:
                    break
                received += len(block)
                if received > limit:
                    raise RecognitionError("MEDIA_TOO_LARGE", "视频或播放列表超过下载大小限制。")
                target.write(block)
        if length and received != int(length):
            raise RecognitionError("MEDIA_UNREACHABLE", "视频传输中断，请重试。")
        self.downloaded += received


def hls_error(detail: str) -> RecognitionError:
    return RecognitionError("HLS_UNSUPPORTED", detail)


def prepare_hls(download: VideoDownload, base_url: str, playlist: Path) -> Path:
    for _ in range(3):
        if playlist.stat().st_size > MAX_PLAYLIST_BYTES:
            raise RecognitionError("MEDIA_TOO_LARGE", "HLS 播放列表超过大小限制。")
        try:
            lines = [line.strip() for line in playlist.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
        except UnicodeDecodeError:
            raise hls_error("HLS 播放列表编码无效。") from None
        if not lines or lines[0] != "#EXTM3U":
            raise hls_error("HLS 播放列表无效。")
        if any(line.startswith(("#EXT-X-KEY:", "#EXT-X-SESSION-KEY:")) and line != "#EXT-X-KEY:METHOD=NONE"
               for line in lines):
            raise RecognitionError("MEDIA_AUTH_REQUIRED", "加密 HLS 仅供通过原平台访问。")
        variants = [lines[index + 1] for index, line in enumerate(lines[:-1])
                    if line.startswith("#EXT-X-STREAM-INF:") and not lines[index + 1].startswith("#")]
        if not variants:
            break
        audio = [match[1] for line in lines if line.startswith("#EXT-X-MEDIA:TYPE=AUDIO,")
                 and (match := re.search(r'(?:^|,)URI="([^"]+)"', line))]
        base_url, _ = download.fetch(urljoin(base_url, (audio or variants)[0]), playlist, MAX_PLAYLIST_BYTES)
    else:
        raise hls_error("HLS 播放列表嵌套过深。")

    if "#EXT-X-ENDLIST" not in lines:
        raise hls_error("仅支持已经结束的 HLS 点播。")
    if any(line.startswith("#EXT-X-BYTERANGE:") for line in lines):
        raise hls_error("当前不支持字节范围形式的 HLS 点播。")
    entries = []
    duration = 0.0
    for line in lines:
        if line.startswith("#EXTINF:"):
            try:
                seconds = float(line[8:].split(",", 1)[0])
            except ValueError:
                raise hls_error("HLS 分片时长无效。") from None
            if not math.isfinite(seconds) or seconds < 0:
                raise hls_error("HLS 分片时长无效。")
            duration += seconds
            entries.append(f"#EXTINF:{seconds},")
        elif line.startswith("#EXT-X-MAP:"):
            match = re.fullmatch(r'#EXT-X-MAP:URI="([^"]+)"', line)
            if match is None:
                raise hls_error("HLS 初始化分片格式不受支持。")
            entries.append(("map", match[1]))
        elif line.startswith(("#EXT-X-TARGETDURATION:", "#EXT-X-VERSION:", "#EXT-X-MEDIA-SEQUENCE:")):
            tag, value = line.split(":", 1)
            if not value.isascii() or not value.isdecimal() or len(value) > 10:
                raise hls_error("HLS 播放列表数值无效。")
            entries.append(f"{tag}:{value}")
        elif line == "#EXT-X-DISCONTINUITY":
            entries.append(line)
        elif not line.startswith("#"):
            entries.append(("segment", line))
    if duration > MAX_VIDEO_SECONDS:
        raise RecognitionError("MEDIA_TOO_LONG", "视频超过 120 分钟。")
    if not duration:
        raise hls_error("HLS 播放列表没有有效时长。")

    local_lines = ["#EXTM3U"]
    for entry in entries:
        if isinstance(entry, str):
            local_lines.append(entry)
            continue
        kind, url = entry
        extension = ".mp4" if kind == "map" else Path(urlsplit(url).path).suffix.lower()
        if extension not in {".mp4", ".m4s", ".aac", ".mp3", ".ts"}:
            extension = ".ts"
        filename = f"part-{len(local_lines)}{extension}"
        download.fetch(urljoin(base_url, url), playlist.parent / filename, MAX_DOWNLOAD_BYTES)
        local_lines.append(f'#EXT-X-MAP:URI="{filename}"' if kind == "map" else filename)
    local_lines.append("#EXT-X-ENDLIST")
    playlist.write_text("\n".join(local_lines) + "\n", encoding="utf-8")
    return playlist


def download_video(url: str, workspace: Path, deadline: float, check: CheckTask) -> tuple[Path, str]:
    download = VideoDownload(deadline, check)
    source = workspace / "source.m3u8"
    limit = MAX_PLAYLIST_BYTES if urlsplit(url).path.lower().endswith(".m3u8") else MAX_DOWNLOAD_BYTES
    base_url, _ = download.fetch(url, source, limit)
    with source.open("rb") as stream:
        header = stream.read(16)
    if header.startswith((b"#EXTM3U", b"\xef\xbb\xbf#EXTM3U")):
        return prepare_hls(download, base_url, source), "hls"
    if header[4:8] == b"ftyp":
        return source.rename(workspace / "source.mp4"), "mov"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return source.rename(workspace / "source.webm"), "matroska"
    raise RecognitionError("MEDIA_UNSUPPORTED", "视频地址未返回可识别的 MP4、WebM 或 HLS 媒体。")
