import json
import os
import sys
import wave
from pathlib import Path
from statistics import mean


def main() -> None:
    from faster_whisper import WhisperModel

    model_path, audio, output = sys.argv[1:4]
    progress_path = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    with wave.open(audio, "rb") as track:
        duration = track.getnframes() / track.getframerate()
    model = WhisperModel(model_path, device="cpu", compute_type="int8", local_files_only=True)
    segments, _ = model.transcribe(
        audio, language=os.getenv("REVIEW_WHISPER_LANGUAGE", "zh") or None, word_timestamps=True, vad_filter=True,
    )
    result = []
    last_progress = 55
    for segment in segments:
        text = segment.text.strip()
        if text:
            result.append({
                "start_time": segment.start,
                "end_time": segment.end,
                "text": text,
                "confidence": mean(word.probability for word in segment.words) if segment.words else None,
            })
        if progress_path is not None and duration > 0:
            fraction = min(1.0, max(0.0, segment.end / duration))
            value = min(99, 55 + int(44 * fraction))
            if value > last_progress:
                last_progress = value
                progress_path.write_text(str(value), encoding="ascii")
    Path(output).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
