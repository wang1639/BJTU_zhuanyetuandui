import csv
import json
import os
import subprocess
import sys
import wave
from collections.abc import Callable
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx
from pydantic import TypeAdapter

from ..models.schemas import RecognitionSegment

OCR_TIMEOUT = 120
VIDEO_TIMEOUT = 3600
MAX_VIDEO_SECONDS = 7200
MAX_IMAGE_BYTES = 50 * 1024 * 1024
CheckTask = Callable[[], None]
Progress = Callable[[int], None]


class RecognitionError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


class RecognitionCancelled(Exception):
    pass


def remaining(deadline: float) -> float:
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise RecognitionError("TASK_TIMEOUT", "识别超时，请重试或使用更短的材料。")
    return seconds


def required_program(name: str, default: str) -> str:
    program = which(os.getenv(name, default))
    if program is None:
        raise RecognitionError("ENGINE_UNAVAILABLE", f"请安装 {default} 或配置 {name} 后重试。")
    return program


def run_command(
    args: list[str], deadline: float, check: CheckTask, *, error_code: str, error_detail: str,
    on_tick: Callable[[], None] | None = None,
) -> None:
    try:
        process = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        raise RecognitionError("ENGINE_UNAVAILABLE", "识别所需程序未安装或未配置。") from None
    try:
        while True:
            check()
            if on_tick is not None:
                on_tick()
            try:
                status = process.wait(timeout=min(0.5, remaining(deadline)))
                break
            except subprocess.TimeoutExpired:
                continue
        if status != 0:
            raise RecognitionError(error_code, error_detail)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def recognize_image(path: Path, check: CheckTask) -> tuple[str, float | None]:
    if not path.is_file():
        raise RecognitionError("FILE_NOT_FOUND", "原始笔记图片不可读取。")
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise RecognitionError("FILE_TOO_LARGE", "图片超过 50 MiB。")
    deadline = monotonic() + OCR_TIMEOUT
    endpoint = os.getenv("REVIEW_AZURE_OCR_ENDPOINT")
    key = os.getenv("REVIEW_AZURE_OCR_KEY")
    if bool(endpoint) != bool(key):
        raise RecognitionError("ENGINE_UNAVAILABLE", "请同时配置 Azure OCR 服务地址和访问密钥。")
    if endpoint and key:
        return azure_read(path, endpoint, key, deadline, check)

    tesseract = required_program("REVIEW_TESSERACT", "tesseract")
    with TemporaryDirectory() as directory:
        output = Path(directory) / "ocr"
        run_command(
            [tesseract, str(path), str(output),
             "-l", os.getenv("REVIEW_TESSERACT_LANG", "chi_sim+eng"), "tsv"],
            deadline, check, error_code="OCR_FAILED", error_detail="无法识别图片，请检查图片及 OCR 语言包。",
        )
        lines: dict[tuple[str, ...], list[str]] = {}
        scores = []
        with output.with_suffix(".tsv").open(encoding="utf-8", newline="") as result:
            for row in csv.DictReader(result, delimiter="\t"):
                word = (row["text"] or "").strip()
                score = float(row["conf"])
                if word and 0 <= score <= 100:
                    line = tuple(row[key] for key in ("page_num", "block_num", "par_num", "line_num"))
                    lines.setdefault(line, []).append(word)
                    scores.append(score / 100)
        return ocr_text([" ".join(words) for words in lines.values()], scores)


def ocr_text(lines: list[str], scores: list[float]) -> tuple[str, float | None]:
    text = "\n".join(lines).strip()
    if not text:
        raise RecognitionError("OCR_NO_TEXT", "图片中未识别出文字，可手工补录或换用更清晰的图片。")
    if len(text) > 50_000:
        raise RecognitionError("OCR_TEXT_TOO_LONG", "识别文字超过长度限制，请拆分图片后重试。")
    return text, sum(scores) / len(scores) if scores else None


def azure_read(
    path: Path, endpoint: str, key: str, deadline: float, check: CheckTask,
) -> tuple[str, float | None]:
    base = httpx.URL(endpoint)
    if base.scheme != "https" or not base.host or base.userinfo:
        raise RecognitionError("ENGINE_UNAVAILABLE", "Azure OCR 服务地址配置无效。")
    analyze = base.join("/documentintelligence/documentModels/prebuilt-read:analyze?api-version=2024-11-30")
    try:
        with httpx.Client(headers={"Ocp-Apim-Subscription-Key": key}, trust_env=False) as client:
            check()
            response = client.post(
                analyze, content=path.read_bytes(), headers={"Content-Type": "application/octet-stream"},
                timeout=min(10, remaining(deadline)),
            )
            response.raise_for_status()
            operation = httpx.URL(response.headers["Operation-Location"])
            if (operation.scheme, operation.host, operation.port) != (base.scheme, base.host, base.port) or operation.userinfo:
                raise RecognitionError("OCR_FAILED", "OCR 服务返回了无效的任务地址。")
            while True:
                check()
                response = client.get(operation, timeout=min(10, remaining(deadline)))
                response.raise_for_status()
                result = response.json()
                if result["status"] == "succeeded":
                    pages = result["analyzeResult"]["pages"]
                    lines = [line["content"] for page in pages for line in page.get("lines", [])]
                    scores = [word["confidence"] for page in pages for word in page.get("words", [])
                              if 0 <= word.get("confidence", -1) <= 1]
                    return ocr_text(lines, scores)
                if result["status"] == "failed":
                    raise RecognitionError("OCR_FAILED", "云端 OCR 未能识别该图片。")
                sleep(min(1, remaining(deadline)))
    except httpx.TimeoutException:
        raise RecognitionError("TASK_TIMEOUT", "OCR 服务响应超时，请重试。") from None
    except (httpx.HTTPError, KeyError, ValueError):
        raise RecognitionError("OCR_FAILED", "无法读取 OCR 服务结果，请检查服务配置和图片格式。") from None


def transcribe_video(url: str, check: CheckTask, progress: Progress) -> list[RecognitionSegment]:
    from .video_source import download_video

    deadline = monotonic() + VIDEO_TIMEOUT
    model = os.getenv("REVIEW_WHISPER_MODEL")
    if not model or not Path(model).is_dir() or not (Path(model) / "model.bin").is_file():
        raise RecognitionError("ENGINE_UNAVAILABLE", "请配置本地 Whisper 模型目录后重试。")
    ffmpeg = required_program("REVIEW_FFMPEG", "ffmpeg")
    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        source, demuxer = download_video(url, workspace, min(deadline, monotonic() + 300), check)
        progress(30)
        audio = workspace / "audio.wav"
        run_command(
            [ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "file",
             "-f", demuxer, "-i", str(source), "-map", "0:a:0", "-vn",
             "-t", str(MAX_VIDEO_SECONDS + 1), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)],
            deadline, check, error_code="AUDIO_EXTRACTION_FAILED", error_detail="视频没有可提取的音轨或媒体内容无效。",
        )
        with wave.open(str(audio), "rb") as track:
            duration = track.getnframes() / track.getframerate()
        if duration > MAX_VIDEO_SECONDS:
            raise RecognitionError("MEDIA_TOO_LONG", "视频音轨超过 120 分钟。")
        if not duration:
            raise RecognitionError("NO_AUDIO", "视频音轨为空。")
        progress(55)
        output = workspace / "segments.json"
        progress_file = workspace / "asr-progress.txt"

        def report_whisper_progress() -> None:
            try:
                value = int(progress_file.read_text(encoding="ascii"))
            except (OSError, ValueError):
                return
            if 55 <= value <= 99:
                progress(value)

        run_command(
            [sys.executable, "-m", "backend.extractors.whisper_worker", model, str(audio), str(output), str(progress_file)],
            deadline, check, error_code="ASR_FAILED", error_detail="语音转写失败，请检查 faster-whisper 和本地模型。",
            on_tick=report_whisper_progress,
        )
        try:
            segments = TypeAdapter(list[RecognitionSegment]).validate_python(json.loads(output.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            raise RecognitionError("ASR_FAILED", "语音识别返回了无效的分片。") from None
        if not segments:
            raise RecognitionError(
                "ASR_NO_SPEECH",
                "该视频音轨中没有检测到清晰语音，可能是录制时麦克风未收音。请更换有清晰讲解的视频后重试。",
            )
        if any(segment.end_time > duration + 0.1 for segment in segments):
            raise RecognitionError("ASR_FAILED", "识别分片超出音轨长度。")
        return sorted(segments, key=lambda segment: (segment.start_time, segment.end_time))
