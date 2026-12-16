# 计算机基础课程复习系统后端

后端使用 FastAPI、SQLModel 和 SQLite。接口字段与错误格式见 [API 契约](docs/api.md)。以下命令均在仓库根目录运行。

## 1. 安装依赖

使用 Python 3.11 或更高版本。在 Windows PowerShell 中运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

在 macOS 或 Linux 上，同样执行 `python -m venv .venv`。之后使用 `.venv/bin/python` 代替 `.\.venv\Scripts\python.exe`。

## 2. 启动服务

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

启动时自动建表。默认数据库为 `data/review.sqlite3`，上传文件保存在 `data/uploads/`。

## 3. 导入演示数据

保持服务运行，在另一个终端的仓库根目录执行以下命令。

```powershell
.\.venv\Scripts\python.exe -m backend.seed_sample
```

脚本导入数据结构课程的「二叉树的遍历」课次。空库首次导入新增 17 条记录，重复运行新增 0 条，已保存的复习状态和作答会保留。无证据候选会保存在数据库中供人工核对。

## 4. 通过 Swagger 调试

打开 [Swagger UI](http://127.0.0.1:8000/docs)，选择接口后点击 **Try it out**。

1. 调用 `GET /api/courses`，确认出现课程 `course-data-structures`。
2. 调用 `GET /api/courses/{course_id}/sessions`，使用该课程 ID 获取课次 `session-ds-tree`。
3. 查看该课次的 `timeline` 与 `review-clues`，然后用 `GET /api/review-clues/{clue_id}` 查看 `clue-ds-traversal` 及四类证据。
4. 对同一线索发送 PATCH 请求 `{"status":"confirmed"}`，再次 GET，确认状态为 `confirmed`。
5. 向该课次上传 UTF-8 `.txt` 笔记，表单 `type` 选择 `note`，确认返回 `201` 且状态为 `pending`。材料解析入口目前是占位函数。

## 5. 运行测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
