# 学习与证据定位

`$CLI` 是解析好的 `scripts/zju.py` 绝对路径，`$COURSE` 是实际课程目录，`$TMP` 是本次任务单独创建的系统临时目录。命令都以 `uv run --script "$CLI"` 开头，下面省略。

## 课程资料长什么样

两个平台的默认资料库分别是 `~/ZJU-Courses/classroom` 和 `~/ZJU-Courses/lms`（可在 `~/.config/zju-learning/config.json` 的 `libraries` 改，别为找课程去读整个配置/认证目录）。课程身份是 `(platform, course_id)`，两边 ID 不互通，同一门课要靠课名、教师、学期对上。没发现课程不代表不存在，用户可能有自己的目录布局。

智云 `course.json`：

- `lessons[].{sub_id, name, date, lecturer, availability}`：堂次元数据，所有 `--sub` 用 `sub_id`。
- `lessons[].files.transcripts[].{path, format}`：转写，`context` 只解析 `md`。
- `lessons[].files.ppt_pdfs[].path` / `ppt_events[].path`：截图 PDF 与同名 JSON 事件映射。
- `lessons[].files.audio[].{path, part}` / `recordings[].{path, part}`：音频与录播分段。

LMS `course.json`：`files[].{path, upload_id, reference_id, activity}`。`activity` 是活动**标题**不是 ID；`upload_id` 是附件 ID，不能传给 `lms show`。预览版附件可能存成 `xxx.pptx.pdf`，实际是 PDF。

```bash
classroom courses --local --json          # 或 lms courses --local --json；指定库加 --library DIR
classroom subs --course-dir "$COURSE" --json
```

## LMS 只读查证

```bash
lms courses --json                        # 默认最新学年；旧课加 --all
lms activities 控制 信号 --json           # 课程 ID 或课名片段，可多个
lms activities ID --type material homework --json
lms show ACTIVITY_ID --read
lms forum list ACTIVITY_ID --full         # 讨论活动 ID；帖子详情：lms forum read TOPIC_ID
```

`lms courses` 和省略课程的 `lms activities` 默认只列最新学年未关闭的课程（查往年或已关闭课程加 `--all`）；`lms activities` 给了 ID 或课名片段时会匹配全部学年（此时不能配 `--all`）。`--type` 填英文（`material`、`homework`、`forum`、`exam`、`online_video`、`page` 等），课件也可能挂在作业、网页等其他活动里，按类型筛空了不代表没有。测验（`exam`）由独立接口并入 `activities`，查测验直接看 `activities --type exam --json`，不能把测验 ID 传给 `lms show`。`lms show` 没有 `--json`；`--read` 把附件转成文字打到 stdout，不向课程目录保存附件（PDF 依赖系统 `pdftotext`，扫描件和公式容易丢，读不出时不要自动跑 `sync`，先问用户）。`lms todo --json` 只列待办；LMS 的 JSON 保留 API 原始时间（按 `Z` 或时区偏移解析），文本输出将无时区值按北京时间转成运行环境本地时区。

## 智云：定位与时间轴

转写 Markdown 每行是 `**[HH:MM:SS.sss → HH:MM:SS.sss]** 文本`，直接 grep 关键词和同义词就能拿到起始时间作为 `--at`（注意 `--at` 只认 `H:MM:SS[.sss]` 或纯秒数，不认 `MM:SS`）。命中后读上下文，排除否定句、顺带一提和同名词。智云转写和截图 PDF 没有远端只读命令，本地缺失时需征得用户同意再同步。

```bash
classroom context --course-dir "$COURSE" --sub 456 --at 00:01:23.120 --window 20 --json
```

`context` 完全离线，只读 `course.json` 登记的资料。要看的字段：

- `location.course_dir`：所有 `path` / `file` / `pdf_path` 的基准目录。
- `transcript.segments`：原文、`begin_sec`/`end_sec`、来源文件和行号。
- `ppt.events`：窗口内及前后紧邻的候选页，含 `created_sec`、`pdf_path`、`pdf_status`、`pdf_page`、`relationship`、`selection`；`ppt.untimed_events` 时间未知，不要硬排进时间线。
- `audio.parts` / `video.parts`：本地分段，`duration_sec` 在 `context` 中为 `null`。
- `warnings` / `recording_frame_hint`：时间轴不确定提示与候选取帧窗口（不是已取到的帧）。

汇总状态如下（单文件看各条目的 `status`（`ok`/`missing`/`invalid`/`unavailable`/`unsafe_path`）、`reason` 及转写的 `search_status`，其中 TXT/SRT 转写是 `status=ok` 且 `search_status=unsupported_format`）：

| 汇总状态 | 含义 |
| --- | --- |
| `ok` | 命中或可用 |
| `missing` | 没登记这类资料 |
| `missing_events` | 有 PDF 但没有事件映射，只能按内容找页 |
| `unsupported_format` | 已登记转写均非 Markdown（如只有 TXT/SRT） |
| `unavailable` | 已登记的文件全部不可用（丢失、损坏、越界等） |
| `no_matches` / `untimed_only` | 窗口附近无命中，或仅有缺少时间的 PPT 事件 |
| `neighbors_only` | 窗口内没有，仅返回前后紧邻的有时间事件（需核对 `pdf_status`/`pdf_page`/`relationship`，不保证有可读页） |
| `partial` | 部分文件可用，逐个看单文件状态 |

`ppt_events` 的 `relationship` 包括 `retained`（保留页）、`represented`（被去重合并到代表页）、`blank`（无页面）；单个事件映射不一致时 `context` 会把该事件标成 `invalid_mapping`，整体事件 JSON 结构无效则整个事件文件标为 `invalid`。去重后的代表页往往取较晚更完整的画面，可能包含该时刻还没出现的内容；核对具体时刻画面用 `recording-frame`。同一门课不同堂次可能有的去重有的没去重，别拿一堂的页码规律套另一堂。

时间轴没校准：转写、PPT、录播之间可能差几秒甚至更多；`created_sec` 是截图被观测到的时刻，不是页面显示区间。

截图 PDF 文本提取通常为空，要渲染候选页后**实际看图片**，生成了 PNG 不等于读过；当前环境不能看图时说明限制，不要把读不出的公式补成老师原话。`pdf_page` 从 1 开始，是 PDF 文件页码，和页脚上的课件编号不是一回事。转写里的公式和术语以页面为准纠正，说明是“根据课件更正”，保留原始时间。

## 媒体补证

```bash
classroom recording-frame --course-dir "$COURSE" --sub 456 \
  --at 00:12:03 --at 00:12:40 --at 00:13:15 --json
classroom recording-frame --course-dir "$COURSE" --sub 456 \
  --at 00:12:03 --window 6 --interval 2 --json
classroom recording-frame --course ID --sub 456 \
  --at 00:12:03 --json                      # 无已初始化课程目录时直读远端
classroom recording-frame --course-dir "$COURSE" --sub 456 \
  --frame 00:12:03="$TMP/a.jpg" --json
```

重复 `--at` 一次取多帧，复用同一份索引，比逐次调用快得多。`--window` 是中心时间前后各取的秒数，窗口模式必须同时给 `--window` 和 `--interval`（默认上限 100 帧，`--max-frames`）。`--frame TIME=PATH` 与 `--at`/`--output`/`--output-dir`/`--window`/`--interval` 互斥，`--output` 只用于单个非窗口 `--at`。每张输出图片和音频片段旁都会写同名元数据 `.json`；多次取帧可传 `--output-dir "$TMP/frames"` 复用缓存并便于统一清理。打开返回的图片看，记录 `actual_time_sec` 而不是请求时间。

能直接处理音频时，用 `classroom recording-audio-clip --course-dir "$COURSE" --sub 456 --at T --window 20 --json`（`--window` 默认 20 即前后各 20 秒，通常够用；也可改用左闭右开的 `--start A --end B`）截 WAV 自己听；一次只截疑点附近的 1–2 段短片段，分批听取、听清即停，不要一次读多段长音频撑爆上下文。不能处理音频就跳过，对无法核实的关键转写疑点直接标疑。

两条命令都是本地已登记且完整的媒体优先（音频优先本地 M4A，其次 MP4；未写入 `.zju/downloads.json` 的文件仍会回退远端），没有时回退远端按需读取（默认上限 64 MiB，超限时可按需调高 `--max-fetch-mb`）；`--offline` 禁止远端。没有已初始化课程目录时用 `--course ID` 替代 `--course-dir` 即可直读远端，但不要在另一门有 `course.json` 的目录里省略 `--course-dir`，以免自动套用当前目录报错。多段录播必须给从 1 开始的 `--part`，时间是该段内的播放时间；不能拿音频分段时长去猜课堂时间落在哪段，确认不了就列出候选说明缺口。不要靠下载完整视频、重编码或 ASR 来绕过证据不足。

## 引用

只引用实际读过的来源：课程/堂次、转写起止时间、PDF 页码、录播分段与实际帧时间，或 LMS 活动名。文件链接用解析后的绝对路径，临时图片只作辅助。分清哪些是课程原内容，哪些是你的推导、纠错或补充；课上没讲的可以讲，但要标明不是这门课的内容。
