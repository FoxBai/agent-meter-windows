<div align="center">

# Agent Meter for Windows

**在 Windows 右下角查看 AI 编程账户额度和本机 Token 用量。**

[![Windows 构建](https://github.com/FoxBai/agent-meter-windows/actions/workflows/windows-port.yml/badge.svg)](https://github.com/FoxBai/agent-meter-windows/actions/workflows/windows-port.yml)
[![下载预览版](https://img.shields.io/github/v/release/FoxBai/agent-meter-windows?include_prereleases&label=Windows%20预览版)](https://github.com/FoxBai/agent-meter-windows/releases)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[下载 Alpha 54 · Windows x64](https://github.com/FoxBai/agent-meter-windows/releases/tag/windows-v0.1.0-alpha.54) · [快速使用](windows/QUICK_START.md) · [数据来源](windows/OVERVIEW.md#支持的数据来源) · [更新记录](windows/CHANGELOG.md) · [English](windows/OVERVIEW.en.md)

</div>

点开托盘图标，先看各账户还剩多少额度、什么时候重置。点一个额度环，面板会滚到对应账户。切到「用量」可看今天、近 7 天、近 30 天和累计 Token，按应用和模型查看消耗。

<p align="center"><img src="windows/assets/screenshot.png" width="365" alt="深色托盘面板中的账户额度和用量趋势"> <img src="windows/assets/screenshot-light.png" width="365" alt="浅色主题账户面板"></p>

上图为虚构账户的演示画面。Windows 托盘移植最初在本仓库开发，上游已合入 Alpha 49。Windows 主线已同步上游 [0.13.6](https://github.com/Gary23333/agent-meter/commit/497c1ef)。[上游项目](https://github.com/Gary23333/agent-meter) · [合并记录](https://github.com/Gary23333/agent-meter/commit/fcc8d712)

## 安装与更新

1. 在发布页下载 `AgentMeter-Windows-x64.zip`。更新时先从旧版托盘菜单选择「退出」。
2. 解压整个文件夹，运行 `AgentMeter.Windows.exe`。便携包自带运行环境；使用 3D 桌宠或应用内网页登录另需 WebView2 Runtime。
3. 在右下角通知区域点击 Agent Meter 图标。找不到时展开隐藏图标。按 Esc 收起，右键图标可选择账户来源和刷新间隔。

## 查看近期用量与日志读取情况

面板优先读取最近更新的 Codex 会话。「账户」和「用量」页先显示今日、近 7 天已读出的 Token 以及日志读取进度。长会话按每次请求的时间归账。完整扫描结束后，窗口自动换成所有可用来源的汇总，并开放导出。首次有数字的时间取决于最近日志的大小。

右键托盘图标，勾选「加速 Codex 历史扫描」。首次完整刷新会为压缩日志建立本机索引。下次启动直接复用未改动日志的请求时间、模型和 Token 计数，再按当天日期计算各周期用量。新日志和已改动的日志照常读取，会话移入归档后仍只计一次，移出两个来源目录或删除后不再计入。

Alpha 53 也加快了近期活动的读取。索引已建好后，在同一台 Windows 电脑上用两个便携包交替复测三组，从启动采集进程到返回完整本机统计的中位耗时由 9.29 秒降至 **3.98 秒**。首次建立索引仍需读取压缩日志。[测试条件与各轮耗时](windows/PORT_PLAN.md#alpha-53-更快读取近期活动)

如果近期用量少于预期，打开「用量」查看读取情况。日志不完整时，面板会列出已读和未读份数。「复制目录」可以帮你找到程序实际读取的位置。所选周期没有消耗时，面板会给出最近有记录的日期。

<p align="center"><img src="windows/assets/alpha51-recent-usage.png" width="330" alt="扫描中的托盘面板，先显示已读日志的今日和近 7 天用量"> <img src="windows/assets/alpha54-read-notice.png" width="330" alt="演示托盘中 18 份日志已读，2 份未读，仍显示可用的 Token 总量和复制目录按钮"></p>

两幅实拍均来自隔离 Windows 桌面，使用虚构用量。

## 还能做什么

| 用途 | 打开位置 |
| --- | --- |
| 看额度、钱包、套餐，区分多个同服务账户 | 账户页。Qoder 在这里显示账户额度或余额 |
| 分析消耗、查看预算、导出 JSON 或 CSV | 用量页。金额按模型价格估算 |
| 对比本周与上周，导出分享图 | 报告页 |
| 在两台设备之间手动同步聚合数据 | 托盘菜单「多机同步」，六位短码配对 |
| 手动领取支持服务的每日积分 | 托盘菜单「每日积分领取」 |
| 查看近期活动、重置预测、桌宠与收集记录 | 应用、预测、桌宠和收集页 |

本机账本只统计本机可读取的记录。账户查询会联系各自服务，多机同步默认关闭。每日积分领取须由用户在窗口内主动触发。真实 Mac 与 Windows 间的首次配对，以及混合缩放双屏，仍待实机验收。[隐私与本地数据](windows/PRIVACY.md) · [已验证的范围](windows/PORT_PLAN.md)

## 从源码构建

需要 Windows x64、Python 3.10 和 .NET 8 SDK。在项目根目录运行：

```powershell
py -3.10 -m venv .venv-win
.\.venv-win\Scripts\python.exe -m pip install -r windows\requirements.txt
.\windows\build.ps1
.\windows\dist\AgentMeter\AgentMeter.Windows.exe
```

欢迎提交可复现的问题。界面问题请附版本、屏幕缩放和具体操作，截图可使用演示模式。项目沿用 MIT 许可证并保留上游署名。[反馈问题](https://github.com/FoxBai/agent-meter-windows/issues) · [参与贡献](windows/CONTRIBUTING.md) · [第三方许可](THIRD_PARTY_NOTICES.md)
