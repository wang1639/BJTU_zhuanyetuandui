import json
import os
import sys
from pathlib import Path
from statistics import mean


def main() -> None:
    from faster_whisper import WhisperModel

    model_path, audio, output = sys.argv[1:]
    model = WhisperModel(model_path, device="cpu", compute_type="int8", local_files_only=True)
    segments, _ = model.transcribe(
        audio, language=os.getenv("REVIEW_WHISPER_LANGUAGE", "zh") or None, word_timestamps=True, vad_filter=True,
    )
    result = []
    for segment in segments:
        text = segment.text.strip()
        if text:
            result.append({
                "start_time": segment.start,
                "end_time": segment.end,
                "text": text,
                "confidence": mean(word.probability for word in segment.words) if segment.words else None,
            })
    Path(output).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
