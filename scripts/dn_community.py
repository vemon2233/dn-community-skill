#!/usr/bin/env python3
"""dn-community Agent API 客户端。纯标准库。

凭据：环境变量 DN_COMMUNITY_ORIGIN + DN_COMMUNITY_TOKEN，否则读 CONFIG 文件。
写操作的参数用 --json <文件> 或 stdin（UTF-8）传，中文不走命令行。
"""
import argparse
import base64
import json
import os
import sys
import uuid
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def _default_config():
    override = os.environ.get("DN_COMMUNITY_CONFIG")
    if override:
        return override
    mine = r"D:\3_AIOutput\7_AutoMaintain\dn-community\config.json"
    return mine if os.path.isdir(r"D:\3_AIOutput") else os.path.join(os.path.expanduser("~"), ".config", "dn-community", "config.json")


CONFIG = _default_config()  # 作者本机在 D:\3_AIOutput，其他机器 ~/.config/dn-community/
DEFAULT_ORIGIN = "https://dn-hz.sanyu.uk"  # 社区站点；环境变量 / config.json 可覆盖
API = "/api/agent/v1"
# 子命令 -> (方法, 路径, 是否写入, 所需权限)
OPS = {
    "me": ("GET", "/me", False, None),
    "events": ("GET", "/events", False, "events:read"),
    "event": ("GET", "/events/{entryId}", False, "events:read"),
    "posts": ("GET", "/posts", False, "posts:read"),
    "post": ("GET", "/posts/{entryId}", False, "posts:read"),
    "create-event": ("POST", "/events", True, "events:create"),
    "create-post": ("POST", "/posts", True, "posts:create"),
    "comment": ("POST", "/comments", True, "comments:create"),
    "join": ("POST", "/events/{entryId}/join", True, "events:rsvp"),
    "leave": ("POST", "/events/{entryId}/leave", True, "events:rsvp"),
}
BJ = timezone(timedelta(hours=8))


def load_config():
    origin = os.environ.get("DN_COMMUNITY_ORIGIN", "").strip()
    token = os.environ.get("DN_COMMUNITY_TOKEN", "").strip()
    if not (origin and token) and os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
        origin = origin or cfg.get("origin", "")
        token = token or cfg.get("token", "")
    return (origin or DEFAULT_ORIGIN).rstrip("/"), token


ORIGIN = ""


def validate_origin(origin):
    global ORIGIN
    if not origin:
        sys.exit("未配置站点地址：设 DN_COMMUNITY_ORIGIN 或运行 setup --origin https://<社区域名>")
    p = urllib.parse.urlparse(origin)
    local = p.hostname in ("127.0.0.1", "localhost")
    ok = p.netloc and (p.scheme == "https" or (local and p.scheme == "http"))
    if not (ok and p.path in ("", "/") and not p.query and not p.fragment):
        sys.exit("DN_COMMUNITY_ORIGIN 必须是站点根地址，如 https://community.example.com（不带路径）")
    ORIGIN = origin


def check_config(origin, token):
    validate_origin(origin)
    if not token:
        sys.exit(no_token_hint())


def no_token_hint():
    return (
        f"还没有 token。打开 {ORIGIN}/ 登录 → 「我的」（桌面端「我的空间」）→ 展开「Agent 授权」新建，"
        "令牌只显示一次；然后在终端运行 setup --token dn_agent_… 写入（token 不要贴进聊天）"
    )


def call(method, path, body=None, idem=None):
    origin, token = load_config()
    check_config(origin, token)
    # Cloudflare 对 Python-urllib 默认 UA 直接 403，用普通浏览器 UA
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    }
    data = None
    if method == "POST":
        data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")  # 紧凑 JSON，省 16 KiB 额度
        headers["Content-Type"] = "application/json"
        headers["Idempotency-Key"] = idem
    req = urllib.request.Request(origin + API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"error": raw.strip() or e.reason}
    except urllib.error.URLError as e:
        sys.exit(f"连不上 {origin}：{e.reason}")


def bj(ms):
    return datetime.fromtimestamp(ms / 1000, BJ).strftime("%Y-%m-%d %H:%M") if ms else "-"


def show_table(items):
    if not items:
        print("（没有结果）")
        return
    for it in items:
        head = f"{it['entryId']}  [{it['category']}] {it.get('title') or '（无标题）'}"
        if "startsAt" in it:
            fee = it.get("feeFen", 0)
            fee_s = "免费" if not fee else f"¥{fee / 100:.2f}"
            head += (
                f"\n    {it['startsAt'][:16].replace('T', ' ')} 截止 {it['deadline'][:16].replace('T', ' ')}"
                f"  {it.get('location', '')}  {it['attendeeCount']}/{it['capacity']}  {fee_s}"
                + ("  已报名" if it.get("joined") else "")
                + ("  已取消" if it.get("cancelled") else "")
                + (f"  已修改 v{it['version']}" if it.get("version") else "")
            )
        print(head)
        excerpt = (it.get("excerpt") or "").strip().splitlines()
        excerpt = excerpt[0][:60] if excerpt else ""
        print(f"    {excerpt}  赞 {it['likeCount']}  评 {it['commentCount']}  {it.get('url', '')}")


def show_detail(d):
    print(f"{d['entryId']}  [{d['kind']}/{d['category']}] {d.get('title') or '（无标题）'}")
    if "startsAt" in d:
        fee = d.get("feeFen", 0)
        print(
            f"  时间 {d['startsAt'][:16].replace('T', ' ')}  截止 {d['deadline'][:16].replace('T', ' ')}"
            f"  地点 {d.get('location', '')}  {d['attendeeCount']}/{d['capacity']}"
            f"  {'免费' if not fee else f'¥{fee / 100:.2f}'}  {'已报名' if d.get('joined') else '未报名'}"
            + ("  已取消" if d.get("cancelled") else "")
            + (f"  已修改 v{d['version']}" if d.get("version") else "")
        )
    print(f"  发布 {bj_parse(d['createdAt'])}  赞 {d['likeCount']}  评 {d['commentCount']}  {d.get('url', '')}")
    print("  --- 正文 ---")
    for line in (d.get("body") or "").splitlines():
        print("  " + line)
    if d.get("comments"):
        print(f"  --- 评论 {len(d['comments'])} ---")
        for c in d["comments"]:
            reply = f"  ↳回复 {c['replyTo']}" if c.get("replyTo") else ""
            print(f"  [{c['commentId']}]{reply} {c['body']}")


def bj_parse(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso


def show_write(d, idem, dry):
    if dry or d.get("dryRun"):
        print("预览（未提交）：")
        print(json.dumps(d.get("preview", d), ensure_ascii=False, indent=2))
        return
    if d.get("replayed"):
        print("replayed: 返回的是上次的结果，没有重复写入")
    if "joined" in d:
        print(f"{d['entryId']}  {'已报名' if d['joined'] else '已退出'}")
    elif "commentId" in d:
        print(f"评论 {d['commentId']}  发在 {d['entryId']}")
    else:
        print(f"{d['entryId']}  [{d.get('kind')}/{d.get('category')}] {d.get('title') or ''}")
        if d.get("imageCount"):
            print(f"  配图 {d['imageCount']} 张")
        if "startsAt" in d:
            print(f"  {d['startsAt'][:16].replace('T', ' ')}  {d.get('location', '')}  {d.get('capacity')}")
    if d.get("url"):
        print(f"  {d['url']}")
    print(f"幂等键 {idem}（重试同一次写入时 --idem 复用）")


def read_json_arg(path):
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    if not raw.strip():
        return {}
    body = json.loads(raw)
    if not isinstance(body, dict):
        sys.exit("--json 内容必须是 JSON 对象")
    return body


def build_parser():
    ap = argparse.ArgumentParser(prog="dn_community.py", description="DN 社区 Agent API")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, entry=False):
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true", help="输出原始 JSON")
        if entry:
            p.add_argument("entryId")
        return p

    for name in ("me", "create-event", "create-post", "comment"):
        add(name)
    for name in ("event", "post", "join", "leave"):
        add(name, entry=True)
    for name in ("events", "posts"):
        p = add(name)
        p.add_argument("--query")
        p.add_argument("--limit", type=int)
    sub.choices["events"].add_argument("--past", action="store_true", help="包含已开始的活动")
    for name in ("create-event", "create-post", "comment", "join", "leave"):
        p = sub.choices[name]
        p.add_argument("--data", metavar="FILE", help="请求体 JSON 文件（UTF-8），- 读 stdin")
        p.add_argument("--dry-run", action="store_true", help="只预览不提交")
        p.add_argument("--idem", metavar="KEY", help="复用幂等键")
    sub.choices["join"].add_argument("--version", type=int, metavar="N", help="活动版本；省略则先读最新版本再报名")

    s = sub.add_parser("setup", help="保存站点地址和 token 到 " + CONFIG)
    s.add_argument("--origin", help="https 根地址；省略则沿用已保存的站点")
    s.add_argument("--token", help="dn_agent_…；省略则只保存站点")
    for name in ("create-event", "create-post"):
        sub.choices[name].add_argument(
            "--image", metavar="FILE", action="append", default=[],
            help="本地图片 JPEG/PNG/WebP，可重复最多 3 张，每张 <1.5 MiB；首图为封面。需 images:upload 权限",
        )
    return ap


IMAGE_TYPES = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".webp": "webp"}
IMAGE_MAX = 1572864  # 服务端：原文件小于 1.5 MiB


def data_url(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMAGE_TYPES:
        sys.exit(f"不支持的图片类型 {path}（只收 JPEG / PNG / WebP）")
    size = os.path.getsize(path)
    if size >= IMAGE_MAX:
        sys.exit(f"{path} 有 {size} 字节，超过 1.5 MiB 上限")
    with open(path, "rb") as f:
        return f"data:image/{IMAGE_TYPES[ext]};base64," + base64.b64encode(f.read()).decode("ascii")


def run(a):
    if a.cmd == "setup":
        validate_origin((a.origin or load_config()[0]).rstrip("/"))  # 都没有就由它报错
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump({"origin": ORIGIN, "token": a.token or ""}, f, ensure_ascii=False, indent=2)
        print("已保存站点 " + ORIGIN + "（" + CONFIG + "）")
        if not a.token:
            print(no_token_hint())
        else:
            print("已保存 token")
        return

    method, path, write, scope = OPS[a.cmd]
    query = {}
    body = None
    idem = None
    if "{entryId}" in path:
        path = path.replace("{entryId}", urllib.parse.quote(getattr(a, "entryId").strip(), safe=""))
    if a.cmd in ("events", "posts"):
        if a.query:
            query["query"] = a.query
        if a.limit:
            query["limit"] = a.limit
        if a.cmd == "events" and a.past:
            query["includePast"] = "true"
        if query:
            path += "?" + urllib.parse.urlencode(query)
    if write:
        if a.data:
            body = read_json_arg(a.data)
        elif not sys.stdin.isatty():  # 管道 / 重定向进来的就是请求体
            body = read_json_arg("-")
        else:
            body = {}
        if a.cmd == "comment":
            body["entryId"] = body["entryId"].strip()
        if a.dry_run:
            body["dryRun"] = True
        idem = a.idem or uuid.uuid4().hex
        if getattr(a, "image", None):
            body["images"] = list(body.get("images") or []) + [data_url(p) for p in a.image]
            if len(body["images"]) > 3:
                sys.exit("最多 3 张图片")
        if a.cmd in ("join", "leave"):
            body.pop("entryId", None)  # 编号在路径里，正文不能再带
        if a.cmd == "join":
            version = a.version
            if version is None:
                # 省略版本时服务端按 0 处理，活动被改过就 409；先读最新版，顺手把安排亮给 agent
                st, ev = call("GET", "/events/" + urllib.parse.quote(a.entryId.strip(), safe=""))
                if st != 200 or "error" in ev:
                    print(f"读活动失败 HTTP {st}：{ev.get('error', ev)}", file=sys.stderr)
                    sys.exit(1)
                version = ev.get("version", 0)
                print(
                    f"按 v{version} 报名：{ev['startsAt'][:16].replace('T', ' ')}  {ev.get('location', '')}"
                    f"  {ev['attendeeCount']}/{ev['capacity']}  {'免费' if not ev.get('feeFen') else '付费'}",
                    file=sys.stderr,
                )
            body["version"] = version
    status, data = call(method, path, body, idem)
    if status == 401:
        print(f"token 过期或被撤销：打开 {ORIGIN}/ 「我的 → Agent 授权 → 我的授权」查看；重建后运行 setup --token …", file=sys.stderr)
    elif status == 409 and "已更新" in str(data.get("error", "")):
        print(f"活动被改过：重新 event {a.entryId.strip()} 核对时间地点，用户确认后 join … --version <新版本>", file=sys.stderr)
    elif status == 403 and "上传图片" in str(data.get("error", "")):
        print(
            f"需要 images:upload（且同时有 events:create / posts:create）。现有授权改不了权限："
            f"打开 {ORIGIN}/ 「我的 → Agent 授权」新建一个勾了「上传图片」的 token，再运行 setup --token …",
            file=sys.stderr,
        )
    elif status == 403 and scope:
        # 服务端只说"没权限"，这里补上缺哪个、现在有哪些
        st, info = call("GET", "/me")
        have = ", ".join(info.get("scopes", [])) if st == 200 else "（查不到）"
        print(
            f"当前授权没有 {scope}（只有：{have}）。现有授权改不了权限："
            f"打开 {ORIGIN}/ 「我的 → Agent 授权」新建一个勾上 {scope} 的 token，再运行 setup --token …",
            file=sys.stderr,
        )
    out = {"status": status, "idempotencyKey": idem if write else None, "data": data}

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif status >= 400 or "error" in data:
        print(f"HTTP {status}：{data.get('error', data)}")
    elif a.cmd == "me":
        scopes = ",".join(data.get("scopes", []))
        have = set(data.get("scopes", []))
        can = [n for n, (_, _, _, s) in OPS.items() if s is None or s in have]
        lack = [f"{n}({s})" for n, (_, _, _, s) in OPS.items() if s and s not in have]
        print(f"成员 {data.get('name')}  授权 {data.get('agent')}  权限 {scopes or '无'}  到期 {bj(data.get('expiresAt'))}")
        print(f"可用：{' '.join(can)}{'  可上传图片（--image）' if 'images:upload' in have else ''}")
        if lack:
            print(f"缺权限：{' '.join(lack)}（要用就去「Agent 授权」重建 token 勾上）")
    elif a.cmd in ("events", "posts"):
        show_table(data.get("items", []))
    elif a.cmd in ("event", "post"):
        show_detail(data)
    else:
        show_write(data, idem, a.dry_run)
    sys.exit(1 if status >= 400 or "error" in data else 0)


if __name__ == "__main__":
    run(build_parser().parse_args())
