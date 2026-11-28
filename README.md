# 警然有序：工控报警智能预测与决策（在线演示）

第二届石油和化工行业人工智能创新大赛，智能体赛道作品。团队：守夜人。

- **演示地址**：https://xuyaoshijian.github.io/jingran-demo/
- **经典业务视图**：https://xuyaoshijian.github.io/jingran-demo/classic.html

## 看什么

打开就是 3D 数字孪生大屏，默认回放主案例 MANCA-T11-XMV3：

1. 19:15，TEP 装置的 A 进料阀 XMV-003 被关死；
2. 19:17，智能体发出预警，比第一条报警（19:20）早 3.0 分钟；
3. 19:35，智能体给出首要根因 XMV-003 和 4 条处置建议，审核通过后由操作员逐条确认；
4. 数据集记录的是无人干预时的结局：02:25 装置紧急停车。

操作方式：
- 点“播放”回放全过程；
- 点橙色故障点，看诊断面板（结论、根因、不处置的后果、处置方案）；
- 点“看流程”“故障传播”，看装置导览和故障沿管线传播的过程；
- 右上角进入经典业务视图：报警一览、趋势、智能体工作台、三条线对比。

## 说明

- 这是**静态演示**，页面里嵌入的是已完成的分析结果和审计轨迹，不需要服务器，也不联网。“问智能体”和现场重新分析要连演示服务才能用，这里会提示“需要演示服务”。
- 系统**只建议、不执行**：页面上的“确认 / 驳回”只记录在页面里，不下发 DCS。
- 页面里只有公开数据和本团队的分析结果，不含任何企业数据或密钥。

## 数据和第三方内容

- **数据**：Manca, *Tennessee-Eastman-Process Alarm Management Dataset*（Technical Report V1.2），IEEE DataPort，DOI 10.21227/326k-qr90，许可 CC BY 4.0。这是仿真数据，不是企业生产数据。
- **three.js r170**：MIT 许可，已内联进页面，许可全文见 [THIRD_PARTY/three.js-LICENSE.txt](THIRD_PARTY/three.js-LICENSE.txt)。
- **设备实物参考照片**：来自 Wikimedia Commons（CC BY / CC BY-SA），只做了缩放。作者和许可见 [THIRD_PARTY/实物参考照片_来源与许可.md](THIRD_PARTY/实物参考照片_来源与许可.md)，页面上每张照片旁也有署名。
