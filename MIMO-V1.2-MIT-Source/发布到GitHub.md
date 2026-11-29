# 将 MIMO 发布到 GitHub

## 网页方式（无需安装 Git）

1. 登录 GitHub，打开 https://github.com/new 。账户登录由你自己完成。
2. Repository name 填 MIMO，说明可填“Windows AI 会议发言助手”。选择 Public，开启公开源码。
3. 不勾选自动生成 README、.gitignore、License；这些文件已在源码中。点击 Create repository。
4. 在空仓库页面点击 uploading an existing file，或者 Add file → Upload files。
5. 将本源码目录内的文件和子文件夹一起拖入上传区，保留目录结构。上传解压后的文件，不要只上传源码 ZIP，也不要上传隐藏的 .git 目录。
6. 检查包含根目录 LICENSE、README.md、.gitignore，以及 app-src、assets、docs、installer、scripts。提交说明填写 Initial open-source release，点击 Commit changes。
7. 查看仓库首页是否显示 README 与 MIT license。

安装包：进入仓库 Releases → Draft a new release，标签填 v1.2，上传 MIMO-V1.2-Setup.exe 后发布。不要把安装 EXE 提交到源码目录。全量离线 BuildKit 可作为独立附件，保留第三方许可。

## 已安装 Git 时

在本源码目录打开 PowerShell：

```powershell
git init -b main
git add .
git status
git commit -m "Initial open-source release"
git remote add origin https://github.com/你的用户名/MIMO.git
git push -u origin main
```

若 Git 提示缺少身份，请先在该仓库设置自己的 user.name 与 user.email，再提交；推荐使用 GitHub 设置 → Emails 中提供的隐私 noreply 邮箱。首次推送按 Git Credential Manager 的提示在浏览器登录；不要把 GitHub 密码、Token 或 AI Key 写进源码。

## 后续更新

```powershell
git add .
git commit -m "Describe the change"
git push
```

已有 origin 时无需再运行 remote add。若通过网页方式首次上传，后续建议使用 GitHub Desktop 克隆仓库后继续开发，避免本地目录与远端历史分别初始化。

参考：
- https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository
- https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github
- https://choosealicense.com/licenses/mit/