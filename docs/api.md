# 计算机基础课程复习系统 API 契约

## 通用约定

- 路径以 `/api` 开头，路径分隔词使用 ASCII 连字符 `-`。除材料上传外，请求体使用 `application/json`。所有响应均为 JSON。
- 所有资源 ID 均为区分大小写的字符串，长度为 1–128 个字符，可包含 ASCII 字母、数字、下划线和连字符。ID 是不透明标识符。
- 集合接口直接返回数组，时间轴返回含 `timeline_items` 的对象。空集合使用 `[]`。列表接口首期无分页。表中未列出的入参无须传递。
- `start_time`、`end_time` 和疑问标记的 `timestamp` 是相对本节课录音或时间轴起点的秒数，从 `0` 开始，支持小数。起止时间同时为 `null` 或同时为非负数，结束时间大于等于开始时间。缺失的单个时间戳返回 `null`。
- `date` 是 `YYYY-MM-DD` 格式的课次日期。数据库中的操作时间 `created_at` 使用 Unix 整数秒。课件 `page` 为从 1 开始的整数。
- 响应中标为可空的字段始终返回。空笔记在模型中存为 `null`，时间轴无笔记摘要时返回 `null`。

## 枚举

| 字段 | 取值及含义 |
| --- | --- |
| 线索 `status` | `pending` 待复核、`confirmed` 已确认、`ignored` 已忽略、`modified` 已修改、`completed` 已完成 |
| 证据 `type` | `transcript` 转写、`slide` 课件、`note` 笔记、`question_mark` 疑问标记 |
| 材料 `type` | `audio` 录音、`transcript` 转写、`slide` 课件、`note` 笔记 |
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

路径参数 `session_id` 必填。请求体使用 `multipart/form-data`，每次上传一个文件。

| 表单字段 | 类型 | 要求 |
| --- | --- | --- |
| `type` | 字符串 | 必填，取材料类型枚举值 |
| `file` | 二进制文件 | 必填，单个文件大于 0 字节且不超过 50 MiB（52,428,800 字节） |

`audio` 接受 MP3、WAV、M4A，`transcript` 接受 TXT、SRT、VTT，`slide` 接受 PDF、PPTX，`note` 接受 TXT、MD。文本文件使用 UTF-8。扩展名按大小写不敏感比较，文件内容须符合对应格式。`filename` 为上传文件名，`material_id` 为创建后分配的材料 ID。

**201 Created**

~~~json
{
  "material_id": "material-001",
  "type": "slide",
  "filename": "tcp.pdf",
  "status": "pending"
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
| `slide` | `page` 为课件页码，`file_url` 为课件 URL |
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
      "file_url": "/files/tcp.pdf"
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

## 统一错误响应

所有错误沿用以下对象格式。按 `code` 分支，`detail` 用于直接展示。

~~~json
{"detail":"可读错误说明","code":"错误码"}
~~~

| HTTP | `code` | 适用情况 |
| --- | --- | --- |
| 400 | `INVALID_FILE` | 文件为空，或文件内容损坏 |
| 404 | `COURSE_NOT_FOUND` | 路径中的课程不存在 |
| 404 | `SESSION_NOT_FOUND` | 路径中的课次不存在 |
| 404 | `CLUE_NOT_FOUND` | 路径中的线索无法找到或未发布 |
| 413 | `FILE_TOO_LARGE` | 单文件超过大小限制 |
| 415 | `UNSUPPORTED_FILE_TYPE` | 文件格式与材料类型不匹配或格式不受支持 |
| 422 | `VALIDATION_ERROR` | 入参缺失、ID 格式错误、枚举非法或请求体校验失败 |
| 500 | `INTERNAL_ERROR` | 服务端处理失败 |

## 数据模型约定

SQLite 连接启用 `PRAGMA foreign_keys = ON`。写入之前用 Create 或 Update schema 校验数据。内部 Update schema 描述可更新字段的完整值，HTTP 局部更新使用 `ReviewCluePatch`。线索关联的知识点应属于其课次所在课程，证据应来自同一课次且可用，疑问标记证据关联带疑问标记的笔记。这些跨记录条件在发布线索和写入关联时校验。

分工文档指定了接口路径、关键字段、线索状态和证据类型。本契约补定集合响应形状、材料类型及就绪状态、上传限制、空值与更新语义、稳定错误码。时间轴增加 `question_mark` 以呈现文档要求的疑问标记，完整线索增加两项作答文本以支持刷新恢复。
