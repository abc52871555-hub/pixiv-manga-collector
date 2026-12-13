# Pixiv 漫画采集器 2.0 说明

这是 2.0 的发布包。

解压后双击 `启动.bat`，浏览器会打开 <http://127.0.0.1:8765>。第一次用需要填 Pixiv 的 refresh token，入口在右上角「设置 → 账号」，也可以点「提取通行密钥」。

- 安装包：`pixiv-manga-collector-2.0.zip`
- 大小：12,894,700 字节（约 12.30 MiB）
- SHA-256：`8F67DA2F6610DBEB36F937AFD065ABE091FB74A57543FCC43E0DF8F16332B07C`

完整更新内容在 `更新内容.md`。

## 包里有什么

```text
Pixiv漫画采集器-2.0/
├─ 代码/                程序本体
│  ├─ server.py         本地后端
│  ├─ web/              页面、样式、脚本、字体
│  ├─ docs/             界面截图
│  ├─ library_*.py      作品索引 / 目录整理
│  ├─ metadata_inspect.py
│  ├─ token_login.py
│  └─ requirements.txt
├─ 输入/                放要检查的图片
├─ 输出/                下载、扫描结果（运行时生成）
├─ 启动.bat
├─ README.md
└─ LICENSE
```

包是干净的：没带通行密钥、`settings.json`、日志、下载作品和扫描结果，也没带测试和 `项目资料/`。

## 自带的背景和预设

包里带了一个外观预设「雾」，以及它的背景图：

- `输出/.ui/background.png`：第一次启动就是这张背景
- `输出/.ui/presets/5fe3a741/`：预设「雾」
- 参数：背景模糊 4、玻璃模糊 3、遮罩模糊 16、面板透明度 46%、按钮透明度 52%、可爱体

打开「外观」能看到这个预设。不想要的话，删掉预设或者点「恢复默认」都行。

## 运行环境

- Windows 10 / 11
- Python 3.10 及以上（这个包在 3.14 上测过）
- 需要 `requests`
- 可选 `Pillow`：缩略图、LSB 深扫、动图转 gif 会用到
- 可选 `pywebview`：一键登录窗口会用到

`启动.bat` 会自己检查。缺 `requests` 会直接装；`Pillow` 和 `pywebview` 会问你要不要装。

## 第一次用

1. 解压
2. 双击 `启动.bat`
3. 打开 <http://127.0.0.1:8765>
4. 右上角「设置 → 账号」填 token，或点「提取通行密钥」
5. 回「抓取」选方向，扫描，勾作品，下载

## 从旧版升上来

保留原来的 `代码/pixiv_通行密钥.json`、`输入/`、`输出/`，用新包里的 `代码/` 和 `启动.bat` 覆盖旧文件就行。

`输出/.ui/` 里的背景和预设建议留着，那是自己的外观设置。

## 校验

PowerShell：

```powershell
Get-FileHash .\pixiv-manga-collector-2.0.zip -Algorithm SHA256
```

结果应该是：

```text
8F67DA2F6610DBEB36F937AFD065ABE091FB74A57543FCC43E0DF8F16332B07C
```

## 注意

这个工具不是 Pixiv 官方的，只适合备份自己账号能看的内容。Pixiv 的服务条款和当地法律还是要遵守，不要传播下载的作品。
