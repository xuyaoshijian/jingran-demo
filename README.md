# 警然有序：工控报警智能预测与决策（作品网站）

第二届石油和化工行业人工智能创新大赛，智能体赛道作品。团队：守夜人。

- **3D 大屏**：https://xuyaoshijian.github.io/jingran-demo/ —— 打开就是 TEP 数字孪生，停在主案例的第一条报警；可以直接在底部向智能体提问
- **作品首页**：https://xuyaoshijian.github.io/jingran-demo/home.html —— 按组委会《提交物清单格式》列出 01–23 和附1–附3：文档（PDF）、视频、典型案例、证明材料和资产说明
- 3D 大屏也在 https://xuyaoshijian.github.io/jingran-demo/screen.html（同一个页面；带大屏参数的旧链接，如 `?v=diag`、`?case=`，照常可用）
- **经典业务视图**：https://xuyaoshijian.github.io/jingran-demo/classic.html
- **在线问答 · 工具台 · 测试**：https://xuyaoshijian.github.io/jingran-demo/console.html

## 在线功能

页面打开时先请求在线服务 `https://ws-ec500i.tailb97ba7.ts.net/api/health`（4 秒超时）：

- 连上时：可以向智能体提问、现场分析、调用工具、跑测试，资产包可以下载。在线服务每人、每天都有访问上限。
- 连不上时：退回离线回放。大屏、经典视图、文档、视频照常可看。

## 说明

- 系统**只建议、不执行**：页面上的“确认 / 驳回”只记录在页面里，不下发 DCS。
- 页面里只有公开数据和本团队的分析结果，不含任何企业数据或密钥；在线服务调用的大模型接口只收到公开数据集的分析材料。
- 本站由生成脚本 `scripts/build_site.py` 从初赛提交文件夹生成，构建时间和版本见 [site.json](site.json)。公开副本里去掉了队员姓名。

## 数据和第三方内容

- **数据**：Manca, *Tennessee-Eastman-Process Alarm Management Dataset*（Technical Report V1.2），IEEE DataPort，DOI 10.21227/326k-qr90，许可 CC BY 4.0。这是仿真数据，不是企业生产数据。
- **three.js r170**：MIT 许可，已内联进页面，许可全文见 [THIRD_PARTY/three.js-LICENSE.txt](THIRD_PARTY/three.js-LICENSE.txt)。
- **设备实物参考照片**：来自 Wikimedia Commons（CC BY / CC BY-SA），只做了缩放。作者和许可见 [THIRD_PARTY/实物参考照片_来源与许可.md](THIRD_PARTY/实物参考照片_来源与许可.md)，页面上每张照片旁也有署名。
