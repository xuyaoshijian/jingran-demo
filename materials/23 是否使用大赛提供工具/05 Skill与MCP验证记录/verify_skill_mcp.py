"""Skill 和 MCP 在 openJiuwen 里的验证（不调用大模型）。

    python deliverables/openjiuwen_proof/Skill与MCP验证/verify_skill_mcp.py          # 在仓库根目录
    .venv\\Scripts\\python <本脚本的路径> --out <结果目录>                             # 或在可运行应用包根目录，装好依赖后

先在本机起工控报警分析 MCP。它和 `alarmagent mcp --http` 是同一个应用：/mcp/ 走 Streamable HTTP，/sse 走 SSE；端口随机，只监听
127.0.0.1。然后做两项验证：

1. MCP：用 openJiuwen 自带的两个 MCP 客户端 SseClient、StreamableHttpClient 各连一次。每次都列出工具，并调用一次
   rank_root_causes，默认参数是 MANCA-T11-XMV3、2026-11-24 19:35:10、k=3。返回的前三名要和本机直接调用算子的结果一致。
2. Skill：建一个 openJiuwen ReActAgent，用 register_skill 逐个注册 skills/ 下的 Skill。register_skill 内部用的是 openJiuwen 的
   SkillManager，这和智能体模板运行时（alarmagent template-run）的做法一样。注册后读回每个 Skill 的名称和说明，再取出
   SkillManager 生成、写进系统提示词的那段 Skill 清单。智能体的文件工具只有 read_file，而且限制在 skills/ 目录内，没有 shell：
   Skill 能读，不能执行脚本。

结果写在本文件夹：验证结果.json、验证记录.md，MCP 服务端的审计记录在 mcp_calls/。记录里不写本机绝对路径、密钥和地址，MCP 地址
只记路径（如 /sse）。全部符合预期时退出码为 0，否则为 1。
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import importlib.metadata as md
import json
import logging
import platform
import re
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent


def _root() -> Path:
    """The repository (this file sits in deliverables/openjiuwen_proof/…), or else the current folder when that is a
    runnable application package (src/alarmagent and skills/ at its root), e.g. with a copy of this script elsewhere."""
    candidates = ([HERE.parents[2]] if len(HERE.parents) > 2 else []) + [Path.cwd()]
    return next((c for c in candidates if (c / "src" / "alarmagent").is_dir() and (c / "skills").is_dir()), candidates[0])


ROOT = _root()
if str(ROOT / "src") not in sys.path:          # python -I ignores PYTHONPATH
    sys.path.insert(0, str(ROOT / "src"))

SKILLS = ROOT / "skills"
MAIN_CASE = {"scenario": "MANCA-T11-XMV3", "at": "2026-11-24 19:35:10", "k": 3}
TRANSPORTS = (("sse", "/sse"), ("streamable-http", "/mcp/"))
BEIJING = dt.timezone(dt.timedelta(hours=8))
COMMAND = "python deliverables/openjiuwen_proof/Skill与MCP验证/verify_skill_mcp.py"


def plain(text: str) -> str:
    """The record keeps no absolute local path: the repository root becomes <仓库根目录>, any other user's home folder
    (drive letter, then Users and the user name, with plain or escaped separators) <本机用户目录>."""
    for p in sorted({str(ROOT), ROOT.as_posix(), str(ROOT).replace("\\", "\\\\"), str(ROOT).replace("\\", "\\\\\\\\")},
                    key=len, reverse=True):
        text = text.replace(p, "<仓库根目录>")
    return re.sub(r"[A-Za-z]:(?:\\+|/)Users(?:\\+|/)[^\\/'\"\s]+", "<本机用户目录>", text)


def front_matter(skill_md: Path) -> dict:
    import yaml
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    return yaml.safe_load(text.split("---", 2)[1]) or {}


def top3(reply) -> list[list]:
    data = reply.get("data") if isinstance(reply, dict) and "code" in reply else reply
    return [[c.get("tag"), c.get("score")] for c in (data or {}).get("candidates", [])[:3]]


def shown(ranked: list[list]) -> str:
    return "；".join(f"{tag}（{score}）" for tag, score in ranked) or "（无）"


# ------------------------------------------------------------------------------------------------------------- MCP

async def check_transport(kind: str, url: str, case: dict) -> dict:
    """One openJiuwen MCP client: connect, list the tools, call rank_root_causes, disconnect."""
    from openjiuwen.core.foundation.tool import McpServerConfig
    from openjiuwen.core.foundation.tool.mcp.client.sse_client import SseClient
    from openjiuwen.core.foundation.tool.mcp.client.streamable_http_client import StreamableHttpClient

    cls = {"sse": SseClient, "streamable-http": StreamableHttpClient}[kind]
    client = cls(McpServerConfig(server_id=f"mcp_alarm_agent_{uuid.uuid4().hex[:6]}", server_name="mcp_alarm_agent",
                                 server_path=url, client_type=kind))
    row: dict = {"transport": kind, "client": f"{cls.__module__}.{cls.__name__}", "endpoint": urlparse(url).path}
    t0 = time.time()
    try:
        row["connected"] = bool(await client.connect(timeout=30))
        row["tools"] = sorted(t.name for t in await client.list_tools(timeout=30))
        raw = await client.call_tool("rank_root_causes", dict(case), timeout=120)
        reply = json.loads(raw) if isinstance(raw, str) else raw
        row["call"] = {"tool": "rank_root_causes", "arguments": dict(case),
                       "code": reply.get("code") if isinstance(reply, dict) else None, "top3": top3(reply)}
    except Exception as e:  # noqa: BLE001 - recorded as this transport's result
        row["error"] = plain(f"{type(e).__name__}: {e}")[:300]
    finally:
        try:
            await client.disconnect(timeout=10)
        except Exception:  # noqa: BLE001 - cleanup only
            pass
    row["seconds"] = round(time.time() - t0, 2)
    return row


# ----------------------------------------------------------------------------------------------------------- Skill

async def check_skills() -> dict:
    """Register every skills/<name>/ with a ReActAgent (openJiuwen SkillManager underneath) and read it back."""
    from openjiuwen.core.runner import Runner
    from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig
    from openjiuwen.core.sys_operation import LocalWorkConfig, OperationMode, SysOperationCard

    suffix = uuid.uuid4().hex[:8]
    sysop = SysOperationCard(id=f"skill_check_{suffix}", mode=OperationMode.LOCAL,
                             work_config=LocalWorkConfig(sandbox_root=[str(SKILLS)], restrict_to_sandbox=True, shell_allowlist=[]))
    Runner.resource_mgr.add_sys_operation(sysop)
    agent = ReActAgent(card=AgentCard(id=f"skill_check_{suffix}", name="skill_check", description="Skill 注册验证"))
    cfg = ReActAgentConfig()
    cfg.sys_operation_id = sysop.id
    agent.configure(cfg)

    dirs = sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").is_file())
    errors = {}
    for d in dirs:
        try:
            await agent.register_skill(str(d))
        except Exception as e:  # noqa: BLE001 - a Skill that fails to register is reported, the rest go on
            errors[d.name] = plain(f"{type(e).__name__}: {e}")[:300]
    util = agent._skill_util                   # what register_skill used; its .skill_manager is openJiuwen's SkillManager
    manager = util.skill_manager
    got = {s.name: s for s in manager.get_all()}
    rows = []
    for d in dirs:
        fm = front_matter(d / "SKILL.md")
        s = got.get(d.name)
        rows.append({"skill": d.name, "registered": s is not None, "name_matches": fm.get("name") == d.name,
                     "description_matches": bool(s) and s.description == fm.get("description"),
                     "directory": f"skills/{d.name}" if s and Path(s.directory).resolve() == d.resolve() else None,
                     "description": (fm.get("description") or "")[:60] + "…", "error": errors.get(d.name)})
    prompt = plain(util.get_skill_prompt())
    fs = Runner.resource_mgr.get_sys_operation(sysop.id).fs()   # the same file operation the agent's read_file uses

    async def read(path: Path, shown: str) -> dict:
        try:
            res = await fs.read_file(str(path), mode="text", encoding="utf-8")
        except Exception as e:  # noqa: BLE001 - a refusal may come as an exception
            return {"file": shown, "code": None, "chars": 0, "refused": plain(f"{type(e).__name__}: {e}")[:200]}
        content = res.data.content if res.code == 0 and res.data is not None else ""
        return {"file": shown, "code": res.code, "chars": len(content or ""),
                **({} if res.code == 0 else {"refused": plain(str(res.message))[:200]})}
    inside = await read(SKILLS / "alarm-analysis" / "SKILL.md", "skills/alarm-analysis/SKILL.md")
    outside = await read(ROOT / "pyproject.toml", "pyproject.toml（skills/ 以外）")
    return {"manager": f"{type(manager).__module__}.{type(manager).__name__}", "found": len(dirs),
            "registered": manager.count(), "rows": rows, "skill_prompt": prompt,
            "prompt_lists_all": all(f"Skill name: {d.name};" in prompt for d in dirs),
            "sandbox": {"sandbox_root": "skills/", "shell_allowlist": [], "read_inside": inside, "read_outside": outside}}


# ----------------------------------------------------------------------------------------------------------- run

def run(out: Path = HERE, case: dict | None = None) -> dict:
    import httpx

    from alarmagent import mcp_server, template_run
    from alarmagent.tools import registry

    case = dict(case or MAIN_CASE)
    out.mkdir(parents=True, exist_ok=True)
    calls_dir = out / "mcp_calls"
    calls_dir.mkdir(exist_ok=True)
    for old in calls_dir.glob("mcp-audit-*.jsonl"):
        old.unlink()
    started = dt.datetime.now().astimezone()
    logging.disable(logging.INFO)                  # openJiuwen logs every connect and call at INFO
    try:
        with template_run._LocalMcp() as server:
            server.log_to(calls_dir)
            base = f"http://127.0.0.1:{server.port}"
            h = httpx.get(base + "/health", timeout=10, trust_env=False).json()

            async def everything():
                rows = [await check_transport(kind, base + path, case) for kind, path in TRANSPORTS]
                return rows, await check_skills()
            transports, skills = asyncio.run(everything())
    finally:
        logging.disable(logging.NOTSET)
    direct = top3(registry.call("rank_root_causes", case["scenario"], {k: v for k, v in case.items() if k != "scenario"}))
    audit = template_run.read_calls(calls_dir)

    checks = []
    for t in transports:
        name = "SSE" if t["transport"] == "sse" else "Streamable HTTP"
        checks.append({"item": f"{name}：连接 MCP 并列出工具", "ok": bool(t.get("connected")) and len(t.get("tools", [])) == h["tools"],
                       "detail": f"{len(t.get('tools', []))} 个工具（服务端 /health 报 {h['tools']} 个）" + (f"；{t['error']}" if t.get("error") else "")})
        call = t.get("call") or {}
        checks.append({"item": f"{name}：调用 rank_root_causes", "ok": call.get("code") == 0 and call.get("top3") == direct and bool(direct),
                       "detail": f"code {call.get('code')}，前三名 {shown(call.get('top3', []))}，和本机直接调用算子的结果"
                                 + ("一致" if call.get("top3") == direct else f"不一致（直接调用：{shown(direct)}）")})
    checks.append({"item": "两种方式列出的工具相同", "ok": len({tuple(t.get("tools", [])) for t in transports}) == 1,
                   "detail": "、".join(transports[0].get("tools", []))})
    checks.append({"item": "服务端审计记录到两次 rank_root_causes", "ok": sum(a.get("tool") == "rank_root_causes" for a in audit) == 2,
                   "detail": f"mcp_calls/ 里共 {len(audit)} 条调用记录"})
    checks.append({"item": "SkillManager 注册 skills/ 下全部 Skill", "ok": skills["registered"] == skills["found"] > 0
                   and all(r["registered"] and r["name_matches"] and r["description_matches"] for r in skills["rows"]),
                   "detail": f"找到 {skills['found']} 个，注册 {skills['registered']} 个；名称、说明都和 SKILL.md 一致"})
    checks.append({"item": "SkillManager 生成的 Skill 清单列出全部 Skill", "ok": skills["prompt_lists_all"],
                   "detail": "这段文字由 ReActAgent 拼进系统提示词"})
    sb = skills["sandbox"]
    checks.append({"item": "文件操作限定在 skills/ 内：能读 SKILL.md，读不到 skills/ 以外的文件",
                   "ok": sb["read_inside"]["code"] == 0 and sb["read_inside"]["chars"] > 0 and sb["read_outside"]["code"] != 0
                   and sb["read_outside"]["chars"] == 0,
                   "detail": f"读 {sb['read_inside']['file']}：code {sb['read_inside']['code']}，{sb['read_inside']['chars']} 字；"
                             f"读 {sb['read_outside']['file']}：code {sb['read_outside']['code']}，被拒绝；shell 白名单为空"})
    result = {
        "title": "Skill 和 MCP 在 openJiuwen 里的验证（不调用大模型）",
        "run_at_local": started.isoformat(timespec="seconds"),
        "run_at_beijing": started.astimezone(BEIJING).strftime("%Y-%m-%d %H:%M:%S"),
        "command": COMMAND,
        "versions": {"openjiuwen": md.version("openjiuwen"), "mcp": md.version("mcp"), "python": platform.python_version(),
                     "mcp_server": f"{mcp_server.SERVICE} {mcp_server.VERSION}"},
        "mcp": {"server": {k: h.get(k) for k in ("status", "version", "tools", "transports")}, "case": case,
                "transports": transports, "direct_call_top3": direct},
        "skills": skills,
        "checks": checks,
        "passed": all(c["ok"] for c in checks),
    }
    (out / "验证结果.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "验证记录.md").write_text(report(result), encoding="utf-8")
    return result


def report(r: dict) -> str:
    m, s = r["mcp"], r["skills"]
    case = m["case"]
    lines = [f"# {r['title']}", "",
             f"- 运行时间：{r['run_at_beijing']}（北京时间），本机时间 {r['run_at_local']}。",
             f"- 版本：openjiuwen {r['versions']['openjiuwen']}，mcp {r['versions']['mcp']}，Python {r['versions']['python']}；"
             f"MCP 服务 {r['versions']['mcp_server']}。",
             f"- 命令：`{r['command']}`。本机起 MCP 服务（随机端口，只监听 127.0.0.1），不调用大模型。",
             f"- 结论：{'全部符合预期' if r['passed'] else '有不符合预期的项，见下表'}（{sum(c['ok'] for c in r['checks'])}/{len(r['checks'])}）。",
             "", "## 核对项", "", "| 核对项 | 结果 | 说明 |", "|---|---|---|"]
    lines += [f"| {c['item']} | {'✓' if c['ok'] else '✗'} | {c['detail']} |" for c in r["checks"]]
    lines += ["", "## MCP：openJiuwen 的两个 MCP 客户端", "",
              f"调用参数：rank_root_causes（scenario={case.get('scenario')}"
              + (f"，at={case['at']}" if case.get("at") else "") + f"，k={case.get('k')}）。", "",
              "| 传输方式 | openJiuwen 客户端 | 服务端路径 | 工具数 | 返回 code | 前三名（位号，得分） | 用时（秒） |",
              "|---|---|---|---|---|---|---|"]
    for t in m["transports"]:
        call = t.get("call") or {}
        lines.append(f"| {t['transport']} | `{t['client']}` | `{t['endpoint']}` | {len(t.get('tools', []))} | {call.get('code')} | "
                     f"{'；'.join(f'{a}（{b}）' for a, b in call.get('top3', []))} | {t['seconds']} |")
    lines += ["", f"本机直接调用同一算子的前三名：{shown(m['direct_call_top3'])}。"
              "服务端的审计记录在 `mcp_calls/`，每次工具调用一行。", "",
              "## Skill：openJiuwen 的 SkillManager", "",
              f"用 `ReActAgent.register_skill` 逐个注册（内部是 `{s['manager']}`）："
              f"找到 {s['found']} 个，注册 {s['registered']} 个。", "",
              "| Skill | 注册 | 名称与 SKILL.md 一致 | 说明与 SKILL.md 一致 | 说明（前 60 字） |", "|---|---|---|---|---|"]
    lines += [f"| {x['skill']} | {'✓' if x['registered'] else '✗'} | {'✓' if x['name_matches'] else '✗'} | "
              f"{'✓' if x['description_matches'] else '✗'} | {x['description']} |" for x in s["rows"]]
    lines += ["", "SkillManager 生成的 Skill 清单如下。智能体运行时，ReActAgent 把这段文字拼进系统提示词；目录已换成 `<仓库根目录>`。", "",
              "```text", s["skill_prompt"].strip(), "```", "",
              f"智能体的文件工具只有 read_file，限制在 `{s['sandbox']['sandbox_root']}` 内，shell 白名单为空，所以 Skill 能读，"
              f"不能执行脚本。用同一个受限的文件操作试读两次："
              f"`{s['sandbox']['read_inside']['file']}` 返回 code {s['sandbox']['read_inside']['code']}；"
              f"{s['sandbox']['read_outside']['file']} 返回 code {s['sandbox']['read_outside']['code']}，没有读到内容。", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(HERE), help="结果写到这里（默认本文件夹）")
    a = ap.parse_args(argv)
    r = run(Path(a.out))
    for c in r["checks"]:
        print(("✓ " if c["ok"] else "✗ ") + c["item"] + "：" + c["detail"])
    print("全部符合预期" if r["passed"] else "有不符合预期的项")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
