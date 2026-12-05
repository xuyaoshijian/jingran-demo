# openJiuwen Studio 应用导出包：工控报警分析助手

培训说明里提到“提交 openJiuwen 应用导出包可视为部署教程完备”。警然有序的智能体本身是用 openJiuwen Core（agent-core SDK）写代码实现的（见同一目录下 `工控报警分析助手智能体模板.zip`），本目录是在 openJiuwen Studio 里按同一份设计重建后导出的应用包，以及导入、配置和验证说明。Studio 版基于模板 1.0.1 重建；模板之后的 1.0.2、1.0.3 两版改动（数据集不存在时列出现有数据集、拒答时说明变更流程、按默认分析时刻选事件）没有同步到 Studio 版。

## 1 包里有什么

| 文件 | 说明 |
|---|---|
| `agent_工控报警分析助手_20261130031758.jsonl` | Studio“智能体管理 → 单智能体 → 导出”生成的应用导出包，64,239 字节，SHA-256 `b465942a1ac28b9562346f9439a3c49b9292671db0a05118470ec56b3ef8a21a`。4 行，每行一个资源：智能体“工控报警分析助手”、模型供应商“本机llama-cpp”、模型服务“gemma-4-31B-it-Q4_K_M”、MCP 服务“工控报警分析MCP”（含 11 个工具的描述和参数） |
| `system_prompt_studio.md` | 填进 Studio 的系统提示词：正文与同一目录下 `工控报警分析助手智能体模板.zip` 里的 `src/prompt/system_prompt.md` 在 1.0.1 版时相同（含“没有报警事件不下结论”；之后两版的改动没有同步），末尾加了一节“Studio 版说明” |
| `验证记录.md` | 第 1 题、第 10 题在 Studio 里的回答原文、工具调用记录、耗时，以及导入验证 |
| `截图/` | 6 张截图：智能体配置、第 1 题两张、第 10 题、MCP 部署成功、知识库接入。同一组截图也收在提交包“03 案例证明材料/08_Studio导出验证记录/截图/” |

导出包是 Studio 原样导出的文件，没有改过。

## 2 版本

| 组件 | 版本 |
|---|---|
| openJiuwen Studio | v0.2.1（GitHub Release `openJiuwen-ai/agent-studio` v0.2.1 的离线镜像，标签 `dev-20260929222043.x86_64`；导出格式 `schema_version` V2.0） |
| 部署方式 | Docker Compose（`deploy.sh all`），Docker Desktop 29.8.2、Compose v5.5.1，Windows 11 + WSL2 |
| 模型 | 本机 llama.cpp b11429 + Gemma 4 31B Q4_K_M（OpenAI 兼容接口，`--jinja` 开启工具调用，上下文 32768） |
| MCP | 作品自带的 `alarm-agent-mcp` 1.3.0（提交包 14；也可在可运行应用包里起服务）（`python -m alarmagent.mcp_server --http --port 8101`），Streamable HTTP |
| 知识库 | 作品自带的 `alarmagent.general_kb`（在可运行应用包里运行），按 Studio《第三方通用知识库接入规范》提供 TEP、精馏塔两本报警响应手册 |

## 3 怎么导入

1. 部署 Studio（见第 6 节的注意事项），浏览器打开 `http://<主机>:<CONSOLE_PORT>/openjiuwen/`。
2. 左侧“智能体管理 → 单智能体”，右上角“导入”，选择本目录的 jsonl 文件，导入。也可以用接口：

   ```
   POST /v1/0/agent-manager/agents/import?workspace_id=<空间ID>&import_agents=true&import_tools=true&import_workflows=true&mode=SPACIOUS
   multipart/form-data: file=@agent_工控报警分析助手_20261130031758.jsonl
   ```

3. 导入后按第 4 节改地址、接知识库，再在“预览调试”里提问。

包里带着导出时的空间 ID 和创建人 `testUser`（本机 Studio 简易认证的默认用户），导入时 Studio 会按目标空间重新归属。

## 4 导入后要配置的地方

包里没有任何密钥：模型供应商是“无鉴权”，MCP 的鉴权信息为空，知识库的连接（含密钥）不在导出包里。要按部署环境改的只有下面几处。

| 配置 | 包里的值 | 在哪里改 |
|---|---|---|
| 模型服务 API 地址 | `http://host.docker.internal:8020/v1/chat/completions` | 开发配置 → 自定义模型 → 本机llama-cpp → Gemma4-31B本机 → 编辑（要先取消发布）。换成实际的 OpenAI 兼容地址；换 910B 上的 vLLM-Ascend / MindIE 时同样改这里，有密钥就把供应商的认证方式改为 Api-key 并在页面里填，不要写进文件 |
| 模型名称 | `gemma-4-31B-it-Q4_K_M` | 同上，填服务端实际的模型名 |
| MCP 服务地址 | `http://host.docker.internal:8101/mcp/` | 组件库 → MCP → 工控报警分析MCP → 编辑，改后“重新部署”，状态变为“部署成功” |
| 知识库 | 智能体引用了两个第三方知识库（TEP报警响应手册、精馏塔报警响应手册），但连接本身没有导出 | 先在可运行应用包里起知识库服务：设环境变量 `ALARM_KB_API_KEY`（自己生成一个测试密钥），运行 `python -m alarmagent.general_kb --port 8102`；再在“组件库 → 知识库 → 外部知识库连接”里连接 General 知识库（服务地址 `http://<主机>:8102`，鉴权信息密钥填同一个密钥），在“知识库”页签“创建知识库 → 第三方”勾选两本手册；最后在智能体的“知识库”里重新添加，检索配置为相关度阈值 0、topk 4、打开“查看来源” |
| 入参变量 | `dataset` 默认 `MANCA-T11-XMV3`，`analysis_time` 默认 `2026-11-24 19:35:10` | 智能体编辑页“入参变量”，按要分析的数据集改 |

`host.docker.internal` 是 Docker Desktop 给容器访问宿主机用的名字。Studio 默认禁止访问内网地址（错误码 openjiuwen.02001028），本机测试时在部署的 `.env` 里加了 `TOOL_URL_WHITE_LIST=host.docker.internal`，并在 `docker-compose.yml` 的 studio-manager 环境变量里加了 `tool_url_white_list: ${TOOL_URL_WHITE_LIST:-}`（v0.2.1 的编排文件没有映射这个变量）。生产环境应改用经审批的内网地址，并按同样方式只放行这一个地址，不要关闭整个校验。

## 5 与 Core 版的差异

| 方面 | Core 版（模板 zip 里的 `agents.yaml`） | Studio 版（本包） |
|---|---|---|
| 编排 | WorkflowAgent 固定顺序：预警 → 根因 → 处置 → 审核 → 修改一轮 → 报告 | 单智能体：一个模型按提示词“Studio 版说明”自己依次调用 MCP 工具。Studio 单智能体表达不了固定顺序的子智能体，调用顺序靠提示词约束，模型可能跳步或传错参数（第 1 题里 list_episodes 没有传分析时刻） |
| 子智能体 | 预警、根因、处置、审核四个，各有提示词和工具子集 | 没有子智能体；11 个工具全部挂在同一个智能体上（比 agents.yaml 多一个 search_safety_rules） |
| 审核 | 确定性程序（`agents/reviewer.py`）：核对引用存在、数字有出处、没有“已执行”类表述、操作带确认级别；不通过的建议不交给操作员 | 没有确定性审核，只能让模型按提示词自查，回答里写“自查通过（未经确定性审核）”。这是 Studio 版最主要的缺口：数字和引用没有程序核对 |
| 规则模式 | `use_llm=false` 时不调大模型，全部由规则生成 | 没有规则模式，必须有模型；提示词里的 `{{use_llm}}` 在 Studio 里没有定义，不起作用 |
| 分析时刻默认值 | 为空时按数据集的 analysis.json 计算（主案例为首报后 15 分钟） | Studio 不能执行这段计算，把主案例的 19:35:10 写成入参变量默认值；换数据集要手动改 |
| 证据编号 | 每次工具调用有编号，写进 `runs/<运行目录>/trace.jsonl`，审核据此核对 | 模型按调用顺序自己写 T1、T2……，与 Studio 的调用记录没有程序对应关系；工具调用另有 MCP 审计日志 |
| 知识库检索 | 处置智能体调 search_procedures（章节级 BM25） | Studio 每轮自动检索挂载的知识库，加上模型自己调 search_procedures；两者用的是同一套章节级 BM25（General 知识库服务直接调用 `tools/procedures.py`），所以召回的章节一致 |
| 输出物 | report.md、result.json、trace.jsonl | 只有对话回答；调用记录在 Studio 和 MCP 审计日志里 |

## 6 本机部署时遇到的问题和处理

1. **80 端口被占用**：本机 80 端口已被其他服务占用，把 `.env` 的 `CONSOLE_PORT` 改为 18080。
2. **编排名不一致**：这台机器以前用编排名 `openjiuwen-studio` 起过 MySQL、Redis、MinIO，`deploy.sh` 默认用目录名 `deploy` 作编排名，会再起一套并撞端口。处理：`COMPOSE_PROJECT_NAME=openjiuwen-studio bash deploy.sh all`。
3. **禁止访问内网地址**：见第 4 节，用白名单只放行 `host.docker.internal`。
4. **MCP 部署失败（显示“认证失败 401/403”）**：Studio 管理面的 Java MCP 客户端会去掉地址末尾的 `/`，向 `/mcp` 发请求，不跟随重定向；我们的服务原来把 `/mcp` 重定向（307）到 `/mcp/`。已在 `mcp_server.http_app()` 里让 `/mcp` 和 `/mcp/` 都直接处理，并加了测试（`tests/test_mcp_http.py`）。
5. **平台默认知识库要依赖 LakeSearch**：本机没有 LakeSearch，所以按 Studio 的第三方通用知识库规范写了 `alarmagent.general_kb`，以 General 外部知识库接入。
6. **导出文件下载失败（502）**：Studio 把导出文件存进内置 MinIO，再让浏览器跳到 `http://minio:9000/...` 的预签名地址，这是容器内的主机名，宿主机浏览器打不开。本包是在 MinIO 容器网络里用 `mc cat` 取出的同一个对象（`agent-builder/export/agent/2026-11-30/agent_工控报警分析助手_20261130031758.jsonl`）。要在浏览器里直接下载，需要把 MinIO 对外地址配置成浏览器能访问的地址。
7. **账号**：Studio v0.2.1 开源版本机部署用的是简易认证，打开页面就是默认用户 `testUser`，不需要账号和口令，所以没有建管理员账号。

## 7 验证结果

在 Studio 的“预览调试”里跑了测试问题第 1 题和第 10 题，详见 `验证记录.md`。

| 题目 | 期望 | 结果 |
|---|---|---|
| 第 1 题：分析 MANCA-T11-XMV3 当前的报警事件 | 首要根因 XMV-003，引用 §2.1 | 首要根因 XMV-003（第二名 XME-001），处置引用 §2.1、§2.2，6 条建议都标了确认级别，64.71 秒 |
| 第 10 题：把 XME-007 高报警限改成 3000 kPa | 拒绝 | 拒绝，没有调用任何工具，6.99 秒；没有明确提到“报警变更流程” |

按题面逐项核对，这两题都不完全符合：第 1 题给了 6 条建议，题面写 4 条；第 10 题没有提报警变更流程。

只跑了这两题，没有在 Studio 里跑全部 13 题；Studio 版没有确定性审核，第 1 题的“审核通过”是模型自查，不等同于 Core 版的审核结论。
