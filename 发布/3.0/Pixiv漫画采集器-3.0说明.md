# Pixiv 漫画采集器 3.0 说明

这是 3.0 正式版的发布包。

解压后双击 `启动.bat`，浏览器会打开 <http://127.0.0.1:8765>。第一次用需要填 Pixiv 的 refresh token，入口在右上角「设置 → 账号」，也可以点「提取通行密钥」。

- 安装包：`pixiv-manga-collector-3.0.zip`
- 大小：4,428,792 字节（约 4.22 MiB）
- SHA-256：`02C46B0F07EDA4AA64269CDD0F8E90987C67DCB12B722F931269C8A23912A85D`

完整更新内容在 `更新内容.md`，功能和安装说明在仓库 README。

## 包里有什么

```text
Pixiv漫画采集器-3.0/
├─ 代码/                程序本体
│  ├─ server.py         本地后端
│  ├─ mcp_http.py       MCP HTTP 服务
│  ├─ mcp_bridge.py     MCP stdio 桥接
│  ├─ web/              页面、样式、脚本、字体、内置背景
│  ├─ docs/             README 用的两张截图
│  ├─ library_*.py      作品索引 / 目录整理
│  ├─ metadata_inspect.py
│  └─ token_login.py
├─ 输入/                放要检查的图片
├─ 输出/                下载、扫描结果（运行时生成）
├─ 启动.bat
├─ README.md
└─ LICENSE
```

包是干净的：没带通行密钥、`settings.json`、日志、下载作品、扫描结果和测试。

## 自带的背景和预设

3.0 把「雾」做成了内置外观预设，不需要再往 `输出/.ui/` 放预设文件：

- 第一次用（浏览器里没有旧的界面设置）会直接启用「雾」。
- 默认参数：背景模糊 4、玻璃模糊 4、遮罩模糊 2、透明度 59%、默认字体。
- 背景图在 `代码/web/backgrounds/mist.jpg`；另外还有一个「樱花」内置背景。
- 外观面板里可以改字体、背景和滑块，也能另外保存最多 3 个自己的预设。

## 运行环境

- Windows 10 / 11
- Python 3.10 及以上
- 需要 `requests`
- 可选 `Pillow`：缩略图、LSB / Alpha 深扫、动图转 gif 会用到
- 可选 `pywebview`：一键登录窗口会用到

`启动.bat` 会检查 Python，缺 `requests` 时会安装，然后启动服务并打开浏览器；Pillow / pywebview 可以在页面里需要时安装。

## 第一次用

1. 解压
2. 双击 `启动.bat`
3. 打开 <http://127.0.0.1:8765>
4. 右上角「设置 → 账号」填 token，或点「提取通行密钥」
5. 回「抓取」选方向，扫描，勾作品，下载

## 从旧版升上来

保留原来的 `代码/pixiv_通行密钥.json`、`输入/`、`输出/`，用新包里的 `代码/` 和 `启动.bat` 覆盖旧文件。

- 自己保存的收藏、书签、队列、MCP Token、外观预设都在 `输出/.ui/`，保留这个目录即可。
- 2.0 安装包自带的 `5fe3a741` 旧「雾」预设会被内置的「雾」自动接管，不会在列表里重复出现。
- 旧的 `pixiv_通行密钥.json` 和 `settings.json` 不会被新包覆盖。

## 校验

PowerShell：

```powershell
Get-FileHash .\pixiv-manga-collector-3.0.zip -Algorithm SHA256
```

结果应该是：

```text
02C46B0F07EDA4AA64269CDD0F8E90987C67DCB12B722F931269C8A23912A85D
```

## 注意

这个工具不是 Pixiv 官方的，只适合备份自己账号能看的内容。Pixiv 的服务条款和当地法律还是要遵守，不要传播下载的作品。
