from pathlib import Path


def extract_audio(path: Path) -> None:
    # 预留录音 ASR 入口：语音识别后生成带时间戳的转写片段。
    pass


def extract_transcript(path: Path) -> None:
    # 预留 TXT、SRT 和 VTT 转写片段读取入口。
    pass


def extract_slides(path: Path) -> None:
    # 预留 PDF 和 PPTX 页索引提取入口。
    pass


def extract_notes(path: Path) -> None:
    # 预留文本笔记及疑问标记读取入口。
    pass
