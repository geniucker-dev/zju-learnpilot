# 命令与副作用速查

`$CLI` 是 `scripts/zju.py` 的绝对路径，命令均以 `uv run --script "$CLI"` 开头，下面省略。参数细节以 `<命令> --help` 为准。

| 意图 | 命令 | 副作用 |
| --- | --- | --- |
| 本地课程 | `classroom courses --local --json` / `lms courses --local --json` | 离线只读；默认库 `~/ZJU-Courses/classroom`、`~/ZJU-Courses/lms`，可加 `--library` |
| 本地堂次 / 定位 | `classroom subs --course-dir DIR --json`、`classroom context …` | 离线只读 |
| 智云课程与堂次 | `classroom courses --json`、`classroom search 关键词`、`classroom subs --course ID --json` | 联网只读 |
| 某天的课 | `classroom day [YYYY-MM-DD] [--days N]` | 联网只读，含追踪课程 |
| LMS 课程 | `lms courses --json`，往年加 `--all` | 联网只读；ID 与智云不同 |
| LMS 活动与待办 | `lms activities [课程…] [--type T…] --json`、`lms todo --json` | 联网只读 |
| 活动详情 | `lms show ACTIVITY_ID [--read]` | 联网只读；`--read` 文字打到 stdout，不向课程目录保存附件 |
| 讨论区 | `lms forum list ACTIVITY_ID [--mine] [--full]`、`lms forum read TOPIC_ID` | 联网只读 |
| 媒体补证 | `classroom recording-frame` / `recording-audio-clip` | 本地优先，必要时联网；默认写系统临时目录与用户索引缓存，不碰课程目录（音频仅能处理音频的 Agent 用） |
| 同步智云 | `classroom sync ID --course-dir DIR` | 写盘；默认 PPT + Markdown，音频按需加 `--recording-audio` |
| 同步 LMS | `lms sync ID --library DIR` | 写盘；默认跳过音视频（`--videos` 开启）和超过 200 MiB 的附件（`--max-size`） |
| 单项资料 | `classroom transcript/ppt/recording-audio --course-dir DIR --sub SID` | 写盘，更新元数据 |
| 完整录播 | `classroom recording --course-dir DIR --sub SID` | 大文件下载，用户明确要完整视频时才用 |
| 追踪课程 | `classroom add/rm ID`、`classroom tracked` | 改/读本地追踪设置 |
| 发帖、上传、交作业 | `lms forum post/reply`、`lms upload`、`lms submit` | 远端写入，需用户明确授权 |

## 同步要点

课程资料下载、同步与追踪设置变更，都只在用户明确要求时执行。

- `--library` 是课程目录的父目录，`--course-dir` 是课程目录本身，两者互斥。已初始化的目录能从 `course.json` 推断课程 ID，首次写入要给 ID。
- `--dry-run` 只预览写入计划，但仍会访问 API、可能刷新认证会话，不是离线开关。
- `sync --all` 只在用户明确要同步全部课程时用；联网只读的 `lms courses --all`、`lms activities --all` 可按需查往年或已关闭课程（`activities` 指定课程时不能配 `--all`）。用户说“我的智云课程”指默认全部可见课程，**不要加 `--mine`**；只在明确要求网页「仅展示我的课程」或指定 `--mine`/`--has-tasks` 时，配合智云列表或 `sync --all` 使用（与 `lms forum list --mine` 无关）。
- 已有资料按 `.zju/downloads.json` 跳过。不要为刷新元数据用 `--force`。
- 音频优先从本地完整录播无损提取，否则只下音轨。`--recording` 是完整视频，和 `--recording-audio` 不同。
- 重复 ID、平台冲突、状态损坏时报告并保留现场，不要自行删文件或接管。

退出码：0 命令完成（不保证所有资料齐全，结合 stderr 看跳过项）；1 配置/认证/运行或运行期校验错误；2 命令行参数错误或下载任务存在失败；130 中断。JSON 在 stdout，诊断在 stderr。部分失败时保留已成功的资料并列出失败项，不要无限重试。

## 登录与写入

需要认证但未登录时，让用户在自己的终端运行 `uv run --script "<实际 CLI 路径>" login`。不要读取或打印凭据，不要自动 `login --reset`。

远端写入前先列出具体目标和要提交的内容；用户已经明确授权同样内容和目标的，不必反复确认。查询或学习请求不等于授权提交。只有 `lms submit` 有默认交互确认和 `--yes`（`--draft` 也会写入远端），`--yes` 只在已获授权、参数和附件核对无误后使用；`forum post`/`reply` 与 `upload` 直接执行，带 `--attach` 时会先上传附件，失败后先核实再决定是否重试。不要用猜的活动 ID、课程 ID 或附件路径去写。

## 数据与分发

课程目录放在 Skill 目录之外，安装器更新可能整个替换 Skill 目录。配置、凭据和缓存沿用 `zju-learning` 命名空间，不要因为 Skill 名称或安装路径变了就重置。

[LICENSE](../LICENSE) 保留 MIT 条款。CLI 源自 [8eoyw/zju-learning-cli](https://github.com/8eoyw/zju-learning-cli) 与 [PeiPei233/zju-learning-assistant](https://github.com/PeiPei233/zju-learning-assistant)，原版权声明随脚本与许可证分发。
