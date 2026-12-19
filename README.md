# 计算机基础课程复习系统

Vue 3 + TypeScript 前端，FastAPI + SQLite 后端。系统面向计算机类专业基础课的课后复盘，整体分为**材料导入、内容解析、跨材料对齐、复习线索生成、学生复习反馈**五个模块：学生导入课堂录音、课件与笔记，系统以知识点和时间为锚点关联课堂讲解、课件页与笔记，生成带证据的“建议复核”线索；学生先回忆、再看证据，最后确认、忽略或修改。

后端代码位于仓库根目录，前端代码位于 [`frontend/`](frontend/)，分工与后续计划见 [`docs/计算机基础课程复习系统前后端两人详细分工.docx`](docs/计算机基础课程复习系统前后端两人详细分工.docx)。

## 当前功能

- 课程列表、课次列表，支持新建课程与课次
- 课次页五阶段复盘流程条：材料导入 → 内容解析 → 跨材料对齐 → 复习线索生成 → 学生复习反馈
- 课次页三栏布局：线索列表、当前线索、时间轴
- 课堂录音、转写、课件、文本/图片笔记材料导入
- 课件支持 PDF、PPT、PPTX；图片笔记支持 JPG、PNG、WEBP
- 图片笔记可填写摘要，作为课堂资源展示
- 视频外链可选，支持 MP4、WebM 与 HLS `playlist.m3u8`
- 主动回忆、证据展开、确认 / 忽略 / 修改 / 完成、刷新后状态恢复
- 上传进度、格式校验、失败重试、加载 / 空 / 错误状态
- 真实 service 与 mock service 可切换

课堂录音上传后会等待后端 ASR 解析；视频通过链接添加，不要求上传视频文件。当前第二阶段的真实样例数据已包含课堂转写、课件、笔记、知识点和两条带证据的复习线索；录音转写、OCR、课件解析等真实算法入口仍为占位，界面会明确显示“待解析/部分待解析”，不会伪装成已完成识别。

## 启动

### 后端第二阶段（仓库根目录）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from backend.database import init_db; init_db()"
.\.venv\Scripts\python.exe -m data.seed
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

默认数据库为 `data/review.sqlite3`。导入样例和启动服务时也会自动创建缺失的表。样例包含“数据结构”课程下的“二叉树的遍历”课次、课堂材料及两条可查询的线索。重复导入只补充缺失记录，保留已有线索状态。

在 <http://127.0.0.1:8000/docs> 展开六个查询接口，使用 **Try it out** 执行。路径参数示例使用 `course-data-structures`、`session-ds-tree` 和 `clue-ds-traversal`。

在另一个 PowerShell 中从仓库根目录运行接口测试。测试使用临时 SQLite 数据库。

```powershell
.\.venv\Scripts\python.exe -m pytest -q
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
backend/                    FastAPI 接口、模型、服务、解析占位、线索规则
data/seed.py                第二阶段样例导入入口
data/sample/                样例课程 JSON
tests/                      后端接口测试
docs/api.md                 API 契约
docs/                       分工文档等
frontend/src/               Vue 页面、组件、services、types
frontend/README.md          前端启动与功能说明
```

## 验证

- 后端：`pytest -q`，21 项测试通过
- 前端：`npm run type-check`、`npm run build` 通过
- 浏览器联调：五阶段流程展示、课程 / 课次创建、课堂录音与图片笔记上传、HLS 视频加载、两条样例线索、主动回忆、证据展开、状态更新均已验证

更详细的前端说明见 [`frontend/README.md`](frontend/README.md)，接口字段与错误格式见 [`docs/api.md`](docs/api.md)。
