# 计算机基础课程复习系统 API 契约

## 通用约定

- 业务接口路径以 `/api` 开头，路径分隔词使用 ASCII 连字符 `-`。除材料上传外，请求体使用 `application/json`。业务响应和错误响应使用 JSON，`/files/{material_id}` 成功时返回文件内容。
- 所有资源 ID 均为区分大小写的字符串，长度为 1–128 个字符，可包含 ASCII 字母、数字、下划线和连字符。ID 是不透明标识符。
- 集合接口直接返回数组，时间轴返回含 `timeline_items` 的对象。空集合使用 `[]`。列表接口首期无分页。表中未列出的入参无须传递。
- `start_time`、`end_time` 和疑问标记的 `timestamp` 是相对本节课视频/时间轴起点的秒数，从 `0` 开始，支持小数。起止时间同时为 `null` 或同时为非负数，结束时间大于等于开始时间。缺失的单个时间戳返回 `null`。
- `date` 是 `YYYY-MM-DD` 格式的课次日期。数据库中的操作时间 `created_at` 使用 Unix 整数秒。课件 `page` 为从 1 开始的整数。
- 响应中标为可空的字段始终返回。空笔记在模型中存为 `null`，时间轴无笔记摘要时返回 `null`。

## 枚举

| 字段 | 取值及含义 |
| --- | --- |
| 线索 `status` | `pending` 待复核、`confirmed` 已确认、`ignored` 已忽略、`modified` 已修改、`completed` 已完成 |
| 证据 `type` | `transcript` 转写、`slide` 课件、`note` 笔记、`question_mark` 疑问标记 |
| 材料 `type` | `audio` 课堂录音、`transcript` 转写、`slide` 课件、`note` 文本或图片笔记 |
| 材料 `status` | `pending` 已接收且待处理、`completed` 已就绪 |
| 课次 `material_status` | 有至少一份材料就绪时返回 `completed`，否则返回 `pending`，包括尚无材料的课次 |

## 1. `GET /api/courses`

入参无。返回课程数组。`session_count` 为该课程课次数，最小为 0。

**200 OK**

~~~json
[
  {
    "id": "course-001",
    "name": "计算机网络",
    "course_code": "CS-NET",
    "session_count": 1
  }
]
~~~

## 2. `GET /api/courses/{course_id}/sessions`

路径参数 `course_id` 必填。返回指定课程的课次数组。

**200 OK**

~~~json
[
  {
    "id": "session-001",
    "title": "TCP 连接管理",
    "date": "2026-12-10",
    "material_status": "completed"
  }
]
~~~

## 3. `POST /api/sessions/{session_id}/materials`

路径参数 `session_id` 必填。请求体使用 `multipart/form-data`，每次上传一个文件。重复字段、额外字段、缺失必填字段和错误的表单字段类型均返回 422。

| 表单字段 | 类型 | 要求 |
| --- | --- | --- |
| `type` | 字符串 | 必填，取材料类型枚举值 |
| `file` | 二进制文件 | 必填，单个文件大于 0 字节且不超过 50 MiB（52,428,800 字节） |
| `caption` | 字符串 | 可选；`note` 类型上传图片时作为图片笔记摘要保存 |

`audio` 接受 MP3、WAV、M4A，`transcript` 接受 TXT、SRT、VTT，`slide` 接受 PDF、PPT、PPTX，`note` 接受 TXT、MD、JPG、JPEG、PNG、WEBP。文本文件使用 UTF-8。扩展名按大小写不敏感比较，文件内容须符合对应格式；旧版 `.ppt` 按 OLE 复合文档头校验，图片按文件头校验，录音按音频文件头校验。`filename` 为上传文件名，`material_id` 为创建后分配的材料 ID。PDF 课件上传后按页解析文本并进入时间轴，返回 `completed`；TXT/MD 文本笔记会提取正文并进入时间轴，返回 `completed`；图片笔记上传后创建 OCR 任务并返回 `completed`。PPT/PPTX、录音和转写文件等尚未实现解析的材料返回 `pending`。

**201 Created**

~~~json
{
  "material_id": "material-001",
  "type": "slide",
  "filename": "tcp.pdf",
  "status": "completed"
}
~~~

## 4. `GET /api/sessions/{session_id}/timeline`

路径参数 `session_id` 必填。返回对象 `timeline_items`。有时间的条目按 `start_time` 升序排列，无时间的条目排在末尾。

| 条目字段 | 类型 |
| --- | --- |
| `start_time`、`end_time` | 秒数或 `null` |
| `transcript` | 转写文本或 `null` |
| `slide_id` | 课件页 ID 或 `null` |
| `page` | 课件页码或 `null`，与 `slide_id` 同时有值或同时为空 |
| `note_excerpt` | 笔记摘要或 `null` |
| `question_mark` | 疑问标记文本或 `null` |
| `slide_text` | PDF 课件该页提取出的文本或 `null` |
| `knowledge_point_ids` | 知识点 ID 数组 |

**200 OK**

~~~json
{
  "timeline_items": [
    {
      "start_time": 1120,
      "end_time": 1180,
      "transcript": "客户端发送 ACK 确认报文。",
      "slide_id": "slide-023",
      "page": 23,
      "note_excerpt": "第一步 SYN，第二步 SYN-ACK。",
      "question_mark": null,
      "slide_text": "TCP 三次握手：SYN、SYN-ACK、ACK。",
      "knowledge_point_ids": ["kp-001"]
    },
    {
      "start_time": null,
      "end_time": null,
      "transcript": null,
      "slide_id": null,
      "page": null,
      "note_excerpt": null,
      "question_mark": "第三步报文起什么作用？",
      "knowledge_point_ids": ["kp-001"]
    }
  ]
}
~~~

## 5. `GET /api/sessions/{session_id}/review-clues`

路径参数 `session_id` 必填。可选查询参数 `status` 取线索状态枚举值，`knowledge_point_id` 为知识点 ID。传入两项时同时匹配。`clue` 是列表显示用的复习提示，`reason` 是触发原因。`evidence_summary` 按四种证据类型返回数量，每个计数均为非负整数。

导入课堂样例时，后端按知识点模板关联同课次的转写片段、课件页、笔记和疑问标记。规则优先使用学生记录的疑问，其次提示转写中出现但关联笔记未匹配的模板关键词，最后生成回顾课堂材料的提示。每条发布的线索都带有可查的证据，规则线索的 `confidence` 为 `null`。

上传 TXT/MD 文本笔记后，后端会按已有知识点检查课堂转写与笔记文本。若某个知识点名称出现在已完成视频的转写中、但所有已就绪笔记中都没有出现，则生成一条“疑似漏记”的建议复核线索（ID 以 `gap-` 开头），并关联命中的转写片段作为证据。该规则只判断内容是否覆盖，不判断学生的表述是否正确。

**200 OK**

~~~json
[
  {
    "id": "clue-001",
    "clue": "补写第三步报文及作用",
    "reason": "笔记记录了前两步，课堂讲解和课件包含第三步",
    "status": "pending",
    "evidence_summary": {
      "transcript": 1,
      "slide": 1,
      "note": 1,
      "question_mark": 0
    }
  }
]
~~~

## 6. `GET /api/review-clues/{clue_id}`

路径参数 `clue_id` 必填。返回完整线索。`knowledge_point` 为知识点名称，`prompt` 为学生作答提示，`reason` 对应数据库字段 `trigger_reason`。`confidence` 为 0 到 1 的数值或 `null`。`student_answer` 和 `modified_text` 为已保存的文本或 `null`。`evidence` 至少含一个可用来源的对象。缺少可用来源时暂不发布该线索。

| 证据 `type` | 对象其余字段 |
| --- | --- |
| `transcript` | `start_time`、`end_time` 为秒数或 `null`，`text` 为转写文本 |
| `slide` | `page` 为课件页码，`file_url` 为课件 URL，`text` 为解析出的页面文本或 `null` |
| `note` | `text` 为笔记文本 |
| `question_mark` | `timestamp` 为秒数或 `null`，`text` 为疑问标记文本 |

**200 OK**

~~~json
{
  "id": "clue-001",
  "knowledge_point": "TCP三次握手",
  "prompt": "补写第三步报文及作用",
  "reason": "笔记记录了前两步，课堂讲解和课件包含第三步",
  "status": "pending",
  "confidence": null,
  "student_answer": null,
  "modified_text": null,
  "evidence": [
    {
      "type": "transcript",
      "start_time": 1120,
      "end_time": 1180,
      "text": "客户端发送 ACK 确认报文。"
    },
    {
      "type": "slide",
      "page": 23,
      "file_url": "/files/tcp.pdf",
      "text": "TCP 三次握手：SYN、SYN-ACK、ACK。"
    },
    {
      "type": "note",
      "text": "第一步 SYN，第二步 SYN-ACK。"
    }
  ]
}
~~~

**分工文档原始 ReviewClue 样例**

~~~json
{ "id":"clue-001", "knowledge_point":"TCP三次握手", "prompt":"补写第三步报文及作用", "reason":"笔记记录了前两步，课堂讲解和课件包含第三步", "status":"pending", "evidence":[{"type":"transcript","start_time":1120,"end_time":1180,"text":"..."},{"type":"slide","page":23,"file_url":"..."},{"type":"note","text":"..."}] }
~~~

## 7. `PATCH /api/review-clues/{clue_id}`

路径参数 `clue_id` 必填，请求体为 JSON 对象。

| 字段 | 类型 | 要求 |
| --- | --- | --- |
| `status` | 线索状态 | 必填 |
| `student_answer` | 字符串或 `null` | 可选，字符串去除首尾空白后须非空 |
| `modified_text` | 字符串或 `null` | 可选，字符串去除首尾空白后须非空，目标为 `modified` 时必填且为非空字符串 |

省略可选字段时沿用现有值，显式传 `null` 时清除该字段的现有值。每次成功更新保存线索状态与一条包含更新后文本的操作快照。课堂原始证据保存在各自的来源记录中。后续读取线索详情可取得已保存的状态及文本。

**请求示例**

~~~json
{
  "status": "modified",
  "student_answer": "第三步由客户端发送 ACK。",
  "modified_text": "第三步由客户端发送 ACK，确认已收到服务端的 SYN-ACK。"
}
~~~

**200 OK**

~~~json
{
  "id": "clue-001",
  "knowledge_point": "TCP三次握手",
  "prompt": "补写第三步报文及作用",
  "reason": "笔记记录了前两步，课堂讲解和课件包含第三步",
  "status": "modified",
  "confidence": null,
  "student_answer": "第三步由客户端发送 ACK。",
  "modified_text": "第三步由客户端发送 ACK，确认已收到服务端的 SYN-ACK。",
  "evidence": [
    {
      "type": "transcript",
      "start_time": 1120,
      "end_time": 1180,
      "text": "客户端发送 ACK 确认报文。"
    },
    {
      "type": "slide",
      "page": 23,
      "file_url": "/files/tcp.pdf"
    },
    {
      "type": "note",
      "text": "第一步 SYN，第二步 SYN-ACK。"
    }
  ]
}
~~~

## 8. `GET /api/knowledge-points`

可选查询参数 `course_id` 和 `chapter_id` 均为 ID 字符串，传入两项时同时匹配。返回知识点数组。`name` 为知识点名称，未关联章节时 `chapter_id` 为 `null`。合法筛选值无匹配时返回 `[]`，线索列表同样适用。

**200 OK**

~~~json
[
  {
    "id": "kp-001",
    "name": "TCP三次握手",
    "course_id": "course-001",
    "chapter_id": "chapter-004"
  }
]
~~~

## 9. `POST /api/courses`

新建课程。请求体为 JSON 对象。`name` 必填；`course_code` 可选，省略时由服务端生成 `COURSE-` 开头的编码。`course_code` 全局唯一，重复时返回 409。新课程的课次数为 0。

**请求示例**

~~~json
{
  "name": "操作系统",
  "course_code": "CS-OS"
}
~~~

**201 Created**

~~~json
{
  "id": "course-7c9a2f9b0b5c4f9f8a1d2e3f4a5b6c7d",
  "name": "操作系统",
  "course_code": "CS-OS",
  "session_count": 0
}
~~~

## 10. `POST /api/courses/{course_id}/sessions`

在指定课程下新建课次。请求体 `title` 与 `date` 必填，日期格式为 `YYYY-MM-DD`。新课次没有材料时 `material_status` 为 `pending`。课程不存在返回 404。

**请求示例**

~~~json
{
  "title": "进程与线程",
  "date": "2026-12-18"
}
~~~

**201 Created**

~~~json
{
  "id": "session-0f7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c",
  "title": "进程与线程",
  "date": "2026-12-18",
  "material_status": "pending"
}
~~~

## 11. `GET /api/sessions/{session_id}/materials`

返回该课次的材料数组，用于页面展示课堂资源。`file_url` 在本机可读取对应文件且扩展名一致时返回 `/files/{material_id}`，否则为 `null`；`caption` 为笔记摘要，没有时返回 `null`。图片笔记与普通文本、课件、转写材料都使用同一接口。

**200 OK**

~~~json
[
  {
    "material_id": "material-001",
    "type": "note",
    "filename": "handwritten-notes.jpg",
    "status": "completed",
    "file_url": "/files/material-001",
    "caption": "手写笔记：三种遍历的访问顺序"
  }
]
~~~

## 12. `GET /api/sessions/{session_id}/media-links`

返回该课次的可选视频外链数组。首期不要求上传视频文件；`kind` 固定为 `video`，`url` 必须为 `http://` 或 `https://` 链接。视频地址可以是 MP4、WebM 或 HLS 的 `playlist.m3u8`；前端对 M3U8 使用 `hls.js` 播放，非直链平台页面只提供外部打开。

## 13. `POST /api/sessions/{session_id}/media-links`

新增一个视频外链。链接须包含有效主机名，可带端口、路径、查询参数和片段。课次不存在时返回 404；链接或字段校验失败时返回 422。

**请求示例**

~~~json
{
  "kind": "video",
  "title": "二叉树遍历录播",
  "url": "https://example.com/lesson.mp4"
}
~~~

**201 Created**

~~~json
{
  "id": "media-7c9a2f9b0b5c4f9f8a1d2e3f4a5b6c7d",
  "session_id": "session-001",
  "kind": "video",
  "title": "二叉树遍历录播",
  "url": "https://example.com/lesson.mp4"
}
~~~

## 14. `GET /files/{material_id}`

读取本机保存的材料文件，用于 PDF 内嵌预览、图片笔记预览和材料文件打开。支持字节范围读取，成功返回 200 或 206。材料不存在或文件不可用时返回 404，范围请求格式错误返回 400，范围超出文件时返回 416 并附带 `Content-Range`。

## 15. 第五阶段识别接口

| 方法及路径 | 操作 |
| --- | --- |
| `POST /api/materials/{material_id}/ocr` | 创建或重新识别 OCR 任务，返回 202。图片上传成功时也会自动创建任务。 |
| `GET /api/materials/{material_id}/ocr` | 查询图片 OCR 状态和结果。旧图片在首次创建任务前返回 `OCR_NOT_STARTED`（404）。 |
| `PATCH /api/materials/{material_id}/ocr` | 采用或校正文字，提交如 `{"corrected_text":"后序遍历先访问左右子树。"}`，返回更新结果。 |
| `POST /api/media-links/{link_id}/transcribe` | 创建或重试视频转写任务，返回 202。处理中或已完成时返回当前任务，避免重复写入转写。 |
| `GET /api/media-links/{link_id}/transcript` | 查询视频任务和已保存的分片。任务尚未创建时返回 `TRANSCRIPT_NOT_STARTED`（404）。 |
| `DELETE /api/media-links/{link_id}/transcribe` | 取消待处理或处理中的任务，返回更新后的任务。已完成时返回 `TASK_ALREADY_COMPLETED`（409）。 |

任务字段包括 `task_id`、`status`（`pending`、`processing`、`completed`、`failed`）、`progress`（0–100）、`retry_count`、`updated_at`（Unix 秒）、`error`（空或统一错误对象）与 `needs_review`。取消、超时分别使用 `TASK_CANCELLED` 和 `TASK_TIMEOUT`，状态为 `failed`。失败和低置信度可通过 `needs_review` 显示“需人工核对”。可以对失败任务再次 POST。正在处理的任务重复 POST 返回同一个任务状态。

OCR 还返回 `material_id`、`image_url`、`recognized_text`、`corrected_text`、`confidence`（0–1 或空）。展示时优先使用人工校正文本。重新识别保留此前文字和人工校正。校正可在 OCR 失败时提交，适用于手工补录；失败状态仍保留。非图片材料返回 `OCR_UNSUPPORTED_MATERIAL`（415）。

视频还返回 `link_id`、`video_url`、`confidence` 和 `segments`。分片包括 `id`、`material_id`、`start_time`、`end_time`、`text`、`confidence` 和 `needs_review`，时间统一为秒。支持公开的 MP4、WebM 和未加密 HLS 点播。需要登录、含加密内容或不可访问的链接会报告可读错误，外链仍可在资源区打开。转写 URL 的网络请求及重定向只访问公网 HTTP(S)，不发送账户凭据、Cookie 或身份头。

时间轴和线索证据可带识别来源字段。OCR 笔记带 `material_id`、`image_url`、`confidence`、`needs_review`、`corrected`，视频转写带 `media_link_id`、`video_url`、`confidence`、`needs_review`。识别结果中匹配课次知识点名称的文本可生成“建议复核”线索。

## 16. `DELETE /api/sessions/{session_id}/materials/{material_id}`

删除指定课次中的材料，成功返回 204 无响应体。服务会同步删除该材料的文件、OCR 或转写任务、页面文本、笔记、转写分片，以及对应的证据；若线索因此失去全部证据，该线索及其复盘操作也会被移除。删除视频转写自动生成的 `video-transcript-...` 材料会同时移除对应转写任务，之后可重新发起转写。材料仍有待处理或处理中的 OCR 任务时返回 `MATERIAL_BUSY`（409）；材料不存在或不属于该课次时返回 `MATERIAL_NOT_FOUND`（404）。

## 17. `DELETE /api/media-links/{link_id}`

删除视频链接，成功返回 204 无响应体。服务会同步删除对应转写任务、自动生成的转写材料和转写分片、证据及失去全部证据的线索。视频正在转写时返回 `MEDIA_LINK_BUSY`（409），请先取消转写；链接不存在时返回 `MEDIA_LINK_NOT_FOUND`（404）。

## 18. `POST /api/sessions/{session_id}/reanalyze`

根据当前已保存材料重新分析，成功返回 200。服务会重新读取现有 PDF 课件和 TXT/MD 文本笔记，复用已完成的 OCR 与视频转写结果（不会重新转写视频），然后按当前知识点重建自动生成的复习线索。没有复盘操作的自动生成 `recognition-`、`gap-` 线索会被清理并重新生成，已处理线索与样例规则线索保留；每个知识点在自动生成结果中只保留一条线索，优先保留笔记缺口线索，其次是图片笔记 OCR 来源，最后是视频转写来源。示例响应：

~~~json
{
  "reparsed_materials": 2,
  "slides": 68,
  "notes": 2,
  "clues_created": 10,
  "clues_removed": 14
}
~~~

## 19. `GET /api/sessions/{session_id}/knowledge-graph`

返回当前课次的知识图谱。`source_name` 是课件文件名，`slide_count` 是已解析课件页数。`nodes` 包含 `id`、`label`、`kind`（`root` / `group` / `concept` / `detail`）、`description`、`pages`（课件页码）、`level`、`order`、`knowledge_point_id` 和 `clue_kind`（`gap` 表示疑似遗漏，`recognition` 表示有关联提示）。`edges` 使用 `source`、`target`、`relation` 描述节点关系。操作系统课程会按课件中的章节标题、术语和知识点组织知识结构；其他课程返回当前课程知识点与课件的通用关系图。

自动分析结果页面直接展示 `GET /api/review-clues/{clue_id}` 的判断理由与证据，不再要求先提交回忆。`PATCH /api/review-clues/{clue_id}` 及其状态字段仍保留，用于兼容已有数据和后续可选操作。

## 统一错误响应

所有错误沿用以下对象格式。按 `code` 分支，`detail` 用于直接展示。

~~~json
{"detail":"可读错误说明","code":"错误码"}
~~~

| HTTP | `code` | 适用情况 |
| --- | --- | --- |
| 400 | `INVALID_FILE` | 文件为空，或文件内容损坏 |
| 400 | `INVALID_RANGE` | 文件请求的字节范围格式错误 |
| 404 | `COURSE_NOT_FOUND` | 路径中的课程不存在 |
| 409 | `COURSE_CODE_EXISTS` | 新建课程时课程编码重复 |
| 404 | `SESSION_NOT_FOUND` | 路径中的课次不存在 |
| 404 | `CLUE_NOT_FOUND` | 路径中的线索无法找到或未发布 |
| 404 | `FILE_NOT_FOUND` | 材料文件不存在或不可读取 |
| 404 | `MATERIAL_NOT_FOUND` | 材料不存在、已删除或不属于当前课次 |
| 409 | `MATERIAL_BUSY` | 材料仍在 OCR 识别中，暂不能删除 |
| 409 | `MEDIA_LINK_BUSY` | 视频仍在转写中，请先取消转写再删除 |
| 404 | `MEDIA_LINK_NOT_FOUND` | 视频链接不存在 |
| 404 | `OCR_NOT_STARTED` / `TRANSCRIPT_NOT_STARTED` | 识别任务尚未创建 |
| 409 | `TASK_ALREADY_COMPLETED` | 视频转写已完成，无法取消 |
| 404 | `NOT_FOUND` | 请求路径不存在 |
| 405 | `METHOD_NOT_ALLOWED` | 路径不支持该请求方法 |
| 413 | `FILE_TOO_LARGE` | 单文件超过大小限制 |
| 415 | `UNSUPPORTED_FILE_TYPE` | 文件格式与材料类型不匹配或格式不受支持 |
| 415 | `OCR_UNSUPPORTED_MATERIAL` | 材料类型不支持 OCR |
| 416 | `RANGE_NOT_SATISFIABLE` | 请求的字节范围超出文件 |
| 422 | `VALIDATION_ERROR` | 入参缺失、ID 格式错误、枚举非法或请求体校验失败 |
| 500 | `INTERNAL_ERROR` | 服务端处理失败 |

## 数据模型约定

SQLite 连接启用 `PRAGMA foreign_keys = ON`。写入之前用 Create 或 Update schema 校验数据。内部 Update schema 描述可更新字段的完整值，HTTP 局部更新使用 `ReviewCluePatch`。线索关联的知识点应属于其课次所在课程，证据应来自同一课次且可用，疑问标记证据关联带疑问标记的笔记。这些跨记录条件在发布线索和写入关联时校验。

分工文档指定了接口路径、关键字段、线索状态和证据类型。本契约补定集合响应形状、材料类型及就绪状态、上传限制、空值与更新语义、稳定错误码。时间轴增加 `question_mark` 以呈现文档要求的疑问标记，完整线索增加两项作答文本以支持刷新恢复。
