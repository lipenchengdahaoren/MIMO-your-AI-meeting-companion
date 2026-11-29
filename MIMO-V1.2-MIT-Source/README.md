# MIMO · 你的 AI 会议伙伴

Windows 原生 WPF 会议发言工具。支持文字发言、AI 辅助、悬浮发言、划词朗读与本人音色转换。

## 许可证

MIMO 自有代码采用 [MIT License](LICENSE)，Copyright (c) 2026 MIMO 项目组。第三方组件保留原有许可与署名，见 [NOTICE.md](NOTICE.md) 与 [第三方说明](docs/THIRD-PARTY.txt)。

## 源码与构建

这里是从原版 V1.2 BuildKit 提取的原始源码，未使用反编译替代代码。

- app-src/src/：C# 与 XAML 界面。
- app-src/backend/：Python 后端及第三方 OpenVoice 代码。
- assets/、installer/、scripts/：图标、安装器与辅助脚本。
- build.ps1：原版完整离线安装包构建入口。

本源码仓库没有 inputs/、tools/ 内的固定依赖包、模型或便携 NSIS，直接执行 build.ps1 会因缺少这些输入而停止。完整离线构建需要另行保留的 MIMO-V1.2-BuildKit.zip；按照构建与发布说明.txt 准备后运行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -Version 1.2
```

运行环境、模型、驱动、安装包不应直接提交到 Git 源码历史，完整发行材料可作为单独的 Release 附件。

## 当前状态

V1.2 为迭代中的版本。本人音色质量、复杂打断场景、不同软件的划词及共享隐藏仍需实测；已知存在任务超时后界面状态可能不准确的问题。开源不代表全部功能已经稳定验收。

## 发布

GitHub 发布步骤见 [发布到GitHub.md](发布到GitHub.md)。此目录不含 API Key、个人录音或会议记录；请继续遵循 .gitignore 管理新增文件。