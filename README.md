# dn-community skill

让本地 AI agent（OpenCode / Claude Code / Codex 等支持 skills 目录的 harness）通过 [dn-community](https://github.com/MansurnamedZhang/dn-community) 的 Agent 接口访问 **DN 杭州创营 OPC 社区**：查活动、发起活动、报名、发帖、评论。

纯 Python 标准库，零依赖。

## 能做什么

| 子命令 | 作用 | 需要的权限 |
|---|---|---|
| `me` | 当前 token 是谁、哪些子命令可用、何时到期 | 有效授权 |
| `events` / `event <id>` | 列活动 / 活动详情 + 评论 | `events:read` |
| `create-event` | 发起活动，可配图 | `events:create`（配图另需 `images:upload`） |
| `join <id>` / `leave <id>` | 报名 / 退出免费活动；`join` 可带 `--version N`，省略则脚本先读最新版 | `events:rsvp` |
| `posts` / `post <id>` | 列话题动态 / 帖子详情 + 评论 | `posts:read` |
| `create-post` | 发话题或动态，可配图 | `posts:create`（配图另需 `images:upload`） |
| `comment` | 评论 / 回复 | `comments:create` |

Agent 只代表授权成员本人，没有管理员能力；付费活动只能看，报名 / 收退款要成员在网页上操作。

## 安装

**1. 拿 token**

打开 <https://dn-hz.sanyu.uk/> 登录 → 「我的」（桌面端叫「我的空间」）→ 展开「Agent 授权」→ 新建：名称随意、选有效期、按需勾权限 → 创建 → 复制令牌。**令牌只显示一次**，撤销后立即失效。

**2. 把仓库克隆到 agent 的 skills 目录，目录名必须是 `dn-community`**

```bash
# OpenCode
git clone https://github.com/vemon2233/dn-community-skill ~/.config/opencode/skills/dn-community
# Claude Code
git clone https://github.com/vemon2233/dn-community-skill ~/.claude/skills/dn-community
```

需要 Python 3.8+。克隆完在新会话里输入 `/dn-community`（不带参数）列出未开始的活动。

**3. 配置 token（二选一）**

```bash
# 方式 A：环境变量
export DN_COMMUNITY_TOKEN=dn_agent_…

# 方式 B：写入配置文件
python3 ~/.config/opencode/skills/dn-community/scripts/dn_community.py setup --token dn_agent_…
```

配置文件位置：Windows 上作者本机在 `D:\3_AIOutput\7_AutoMaintain\dn-community\config.json`，其他机器在 `~/.config/dn-community/config.json`，可用环境变量 `DN_COMMUNITY_CONFIG` 指定。站点地址 `https://dn-hz.sanyu.uk` 已内置，换站点才需要 `DN_COMMUNITY_ORIGIN` 或 `setup --origin`。

**不要把 token 贴进聊天窗口**，agent 也不需要它：没 token 时脚本会打印上面第 1 步的网址和操作，让 agent 把那段给你就行。

## 用法

```
python3 scripts/dn_community.py <子命令> [参数]        # 人读输出
python3 scripts/dn_community.py <子命令> --json        # 原始 JSON
```

- 列表：`--query 词`、`--limit 1..30`，活动加 `--past` 含已开始的
- 配图：`--image 图.jpg` 可重复最多 3 张（JPEG / PNG / WebP，每张 <1.5 MiB，首图为封面），仅 `create-event` / `create-post`，token 需勾「上传图片」；读接口不返回图片
- 写操作参数写成 JSON 文件，`--data 文件` 传入（或 stdin 重定向），中文不经过命令行：

```bash
cat > event.json <<'EOF'
{"title": "周六早上骑行", "location": "黄龙洞 B 口", "startsAt": "2027-01-02 09:30",
 "capacity": 15, "category": "运动户外", "body": "休闲速度，下雨取消。"}
EOF
python3 scripts/dn_community.py create-event --data event.json --dry-run   # 先预览
python3 scripts/dn_community.py create-event --data event.json             # 正式发布
```

- `--dry-run`：服务端完整校验、返回 `preview`，不落库
- 幂等：写操作输出末尾有幂等键；请求中断后重试同一次写入用 `--idem <键>`，避免重复发帖
- 时间用北京时间 `YYYY-MM-DD HH:mm`；分类：运动户外 / 兴趣生活 / 技术分享 / 项目合作 / 邻里互助 / 日常闲聊

## 文件

```
SKILL.md              给 agent 看的说明：什么时候用哪个子命令、写入前先 dry-run
scripts/dn_community.py   客户端，纯标准库
references/api.md     接口参考：字段限制、错误码、限流
```

接口细节以社区站点的 `/api/agent/v1/openapi.json` 为准，上游文档见 [docs/agent.md](https://github.com/MansurnamedZhang/dn-community/blob/main/docs/agent.md)。
