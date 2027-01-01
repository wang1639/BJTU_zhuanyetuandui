# 计算机基础课程复习系统

Vue 3 + TypeScript 前端，FastAPI + SQLite 后端。系统面向计算机类专业基础课的课堂材料分析，整体分为**材料导入、内容解析、跨材料对齐、自动遗漏分析、知识图谱**五个模块：上传课堂录音、课件与笔记后，系统自动以知识点和时间为锚点关联课堂讲解、课件页与笔记，直接给出疑似遗漏、关联提示及证据，并根据课件页面生成知识图谱。

后端代码位于仓库根目录，前端代码位于 [`frontend/`](frontend/)，分工与后续计划见 [`docs/计算机基础课程复习系统前后端两人详细分工.docx`](docs/计算机基础课程复习系统前后端两人详细分工.docx)。

## 当前功能

- 课程列表、课次列表，支持新建课程与课次
- 课次页五阶段自动分析流程条：材料导入 → 内容解析 → 跨材料对齐 → 遗漏分析 → 知识图谱
- 课次页分析布局：左侧遗漏与关联提示列表，右侧自动判断与证据；时间轴从视频资源区的「查看时间轴」按钮打开弹窗查看
- 课堂录音、转写、课件、文本/图片笔记材料导入
- 课件支持 PDF、PPT、PPTX；PDF 按页提取文本进入时间轴；图片笔记支持 JPG、PNG、WEBP
- TXT / MD 文本笔记提取正文进入时间轴，并根据知识点检查笔记缺口
- 图片笔记可填写摘要，作为课堂资源展示
- 视频外链可选，支持 MP4、WebM 与 HLS `playlist.m3u8`
- 上传材料后自动分析，无需先回忆或自测；分析结果直接展示判断依据和证据
- 上传进度、格式校验、失败重试、加载 / 空 / 错误状态
- 图片笔记 OCR：自动识别、进度、低置信度提示、结果校正、重新识别与失败后人工补录
- 视频转写：发起 / 取消 / 重试、进度与错误提示、带时间戳的识别片段
- 识别结果进入时间轴和线索证据，显示置信度、需人工核对、已校正或视频来源
- 跨材料线索：课堂转写提到但笔记未覆盖的知识点生成“疑似漏记”建议复核
- 课件知识图谱：根据 PDF 课件的页面内容提取知识结构，使用 Dagre 分层布局，默认折叠、可收起，支持节点详情、课件页码、疑似遗漏高亮和关联概念查看
- 关联证据点击「定位时间」直接打开该时间点的视频弹窗并跳到对应进度；时间轴中的时间码也可直接打开对应视频
- 材料卡片支持删除：带二次确认，并同步清理文件、识别结果、时间轴内容和关联证据
- 视频链接支持删除：带二次确认，并同步清理转写任务、自动生成的转写材料、时间轴和证据
- 课次页支持「重新分析」：复用现有 OCR 与视频转写结果，重读 PDF/文本笔记并重建自动生成线索，保留已处理线索
- 真实 service 与 mock service 可切换

图片笔记上传后会自动进入 OCR 队列，视频外链可在后端发起带时间戳的转写。PDF 课件上传后按页解析文本并进入时间轴，同时生成知识图谱，TXT / MD 笔记提取正文进入时间轴。识别结果进入时间轴，可回溯到原始图片或视频。上传笔记、识别完成或点击「重新分析」后，系统会按已有知识点检查课堂材料与笔记文本，为疑似漏记内容生成自动分析结果。录音 ASR、PPT/PPTX 解析和上传的 SRT / VTT 转写解析仍待实现。

## 启动

### 后端（仓库根目录）

使用 Python 3.11 或以上版本。在 PowerShell 中创建虚拟环境、安装依赖并导入演示课次。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m data.seed
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

默认数据库为 `data/review.sqlite3`，上传的文件保存在 `data/uploads/`。样例导入和服务启动都会创建缺失的表。只启动服务可从空课程列表开始。运行 `python -m data.seed` 可载入“二叉树的遍历”课次及其两条规则线索。重复导入会保留线索 ID、复盘状态、作答和补写。可通过 `python -m data.seed "样例路径.json"` 导入采用同一 JSON 结构的其他课堂样例，命令失败时会返回非零退出码及错误说明。

#### 配置 OCR 与视频转写

- 本地 OCR 使用 Tesseract，默认语言包为简体中文和英语（`chi_sim+eng`）。将 `tesseract` 加到 PATH，或者用 `REVIEW_TESSERACT` 指定程序路径。用 `REVIEW_TESSERACT_LANG` 指定已安装的语言包。本地识别效果取决于字迹和图片质量。
- 也可同时设置 `REVIEW_AZURE_OCR_ENDPOINT` 和 `REVIEW_AZURE_OCR_KEY`，使用 Azure Document Intelligence Read 识别手写笔记。启用该配置后，笔记图片会提交到配置的 Azure 服务。
- 视频转写需要 FFmpeg、本地 CTranslate2 格式 Whisper 模型以及 `faster-whisper`。仓库提供 `requirements-recognition.txt`；其中暂时固定 `av==16.1.0`，因为 `faster-whisper 1.2.x` 与 PyAV 19 的接口不兼容。通过 `REVIEW_FFMPEG` 指定 FFmpeg 路径可覆盖 PATH 中的版本；没有系统 FFmpeg 时，也可用 `pip install imageio-ffmpeg` 并将环境变量指向 `imageio_ffmpeg.get_ffmpeg_exe()`。在启动服务的同一个 PowerShell 中执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-recognition.txt

# 下载本地 CTranslate2 格式模型；下载较慢时可先设置 $env:HF_ENDPOINT = "https://hf-mirror.com"
$env:HF_ENDPOINT = "https://hf-mirror.com"
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir=r'D:\models\faster-whisper-small')"

$env:REVIEW_FFMPEG = "D:\tools\ffmpeg.exe"
$env:REVIEW_WHISPER_MODEL = "D:\models\faster-whisper-small"
$env:REVIEW_WHISPER_LANGUAGE = "zh"

# 默认单个媒体最多 250 MiB；较长的高清回放可按需放宽到 2 GiB
$env:REVIEW_MAX_VIDEO_BYTES = "2147483648"
```

在 Swagger 中上传 JPG、JPEG、PNG 或 WEBP 笔记，使用返回的 `material_id` 查询 `GET /api/materials/{material_id}/ocr`，通过同路径 PATCH 提交 `{"corrected_text":"校正后的文字"}`。添加公开 MP4、WebM 或 HLS 点播外链后，使用返回的 `id` 调用 `POST /api/media-links/{link_id}/transcribe`，再查询 `GET /api/media-links/{link_id}/transcript` 与课次时间轴。任务失败后可重新发起。置信度低于 0.75 或置信度缺失时，已识别的内容会标记为“需人工核对”。

同一个数据库一次处理一个识别任务。OCR 最长 120 秒，视频任务最长 60 分钟，下载阶段最多 5 分钟，默认媒体最多 250 MiB（可用 `REVIEW_MAX_VIDEO_BYTES` 放宽），音轨最多 120 分钟。HLS 支持未加密、带结束标记的普通分片点播。学校平台页面可作为外部打开入口。任务状态与错误码见 [API 契约](docs/api.md)。

#### Swagger 演示

在 <http://127.0.0.1:8000/docs> 展开相应接口，点击 **Try it out**，填写参数后点击 **Execute**。

1. 用 `GET /api/courses` 查看“数据结构”，再用 `GET /api/courses/{course_id}/sessions` 和课程 ID `course-data-structures` 找到样例课次。
2. 以 `session-ds-tree` 查询课次时间轴与线索列表，查看转写、课件页、笔记和疑问标记。用 `GET /api/review-clues/{clue_id}` 和 `clue-ds-traversal` 查看线索的理由与证据。
3. 用同一线索 ID 调用 PATCH，选择 `modified` 请求示例保存作答和补写。重启后再次查询详情，核对状态、作答、补写和证据。
4. 将 PATCH 请求的 `status` 改为 `invalid`，检查 422 和 `VALIDATION_ERROR`。用 `missing` 作为课次 ID 查询时间轴，检查 404 和 `SESSION_NOT_FOUND`。
5. 向样例课次上传一个空的 `.txt` 笔记文件，检查 400 和 `INVALID_FILE`。换成非空 UTF-8 笔记文件重试，检查 201 和 `pending`。需要演示空课次时，用新建课次接口创建一条课次，再查询它的材料、时间轴和线索。

在另一个 PowerShell 中从仓库根目录运行接口测试。测试使用临时 SQLite 数据库及临时上传目录。

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
```

### 前端

```powershell
cd frontend
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>。Vite 会将 `/api` 和 `/files` 代理到 `http://127.0.0.1:8000`，不需要额外配置跨域。后端接口文档位于 <http://127.0.0.1:8000/docs>。

也可以脱离后端使用 Mock 模式，详见 [`frontend/README.md`](frontend/README.md)。

## 目录

```text
backend/                    FastAPI 接口、模型、识别任务、解析、线索规则
data/seed.py                样例导入与线索生成入口
data/sample/                样例课程 JSON
tests/                      后端接口测试
docs/api.md                 API 契约
docs/                       分工文档等
frontend/src/               Vue 页面、组件、services、types
frontend/README.md          前端启动与功能说明
```

## 验证

- 后端：`pytest -q tests`，60 项测试通过，包含 PDF 解析、OCR、视频转写、取消重试、识别证据、笔记缺口线索、材料/视频删除、重新分析与知识图谱
- 前端：`npm run type-check`、`npm run build`、`npm test` 通过（19 项单元测试）
- 浏览器联调：五阶段自动分析流程、PDF 页面文本、文本笔记上传、笔记缺口线索、图片 OCR、视频转写、证据直接展示、材料与视频删除、重新分析按钮、折叠式知识图谱与节点详情、时间轴弹窗、证据时间点视频直达均已验证

更详细的前端说明见 [`frontend/README.md`](frontend/README.md)，接口字段与错误格式见 [`docs/api.md`](docs/api.md)。
