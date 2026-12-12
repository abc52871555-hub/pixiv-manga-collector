# Pixiv 漫画采集器

一个跑在本机的 Pixiv 漫画采集小工具：填写通行密钥后，可以按标签搜索、按作品找相似、沿相关推荐一层层往下找；支持 R-18、收藏数、作品类型筛选，下载时实时显示速度。还带 AI 元数据扫描、LSB / Alpha 隐写深扫、输入文件夹批量检查、线路测速、代理设置和历史扫描。

> 本项目是非官方工具，与 Pixiv 没有关系。仅限个人学习、备份自己账号可访问的内容，请遵守 Pixiv 服务条款和当地法律，不要传播受版权保护的作品。

![界面预览](代码/docs/preview.png)

## 程序结构

程序整体就是一个文件夹，里面固定三块：

```text
Pixiv漫画采集器/
├─ 代码/         程序本体（server.py、web/、tests/、docs/…）
├─ 输入/         你要检查的图片放这里；「输入文件夹」按钮就是扫它
├─ 输出/         下载结果、AI 扫描会话、重复副本、日志（运行时生成）
├─ 项目资料/     版本线路图、开源调研笔记、上游参考代码（见 项目资料/README.md）
├─ 启动.bat      Windows 双击启动
├─ README.md
└─ LICENSE
```

- 启动时如果 `输入/`、`输出/` 不在，会自动创建。
- 两个数据目录都跟着程序走，整个文件夹可以随便挪位置、拷到别的机器。
- 老版本（server.py 直接放根目录、数据在 `output/`）仍然兼容，不会找不到旧数据。

## 功能

- **三种抓取方向**
  - 按标签搜索：多个标签为「与」关系，支持漫画/插画/全部。
  - 按作品找相似：从种子作品提取画风标签并加权排序。
  - 相关推荐：从种子作品沿 Pixiv `/v2/illust/related` 队列一层层展开，可以「下一批」继续，不重复。
- **下载**
  - 原图下载，实时 MB/s、页/秒、剩余时间、速度曲线。
  - `.part` 断点续传；失败重试队列；已下载作品可跳过。
  - 下载限速（KB/s，所有并发合计生效，0 为不限）。
  - 动图（ugoira）作品自动下载打包 zip，装了 Pillow 时合成 gif。
  - 按作者：粘贴作者 ID 或主页链接，拉该作者的作品，「下一批」沿翻页继续；
    同一功能也有接口 `POST /api/preview` 传 `{"mode": "user", "user_id": 123}`。
    截图见 `代码/docs/author-tab.png`。
  - **逛逛（独立窗口）**：点抓取方向里的「逛逛 ↗」打开一个全屏浏览窗口，
    像逛 Pixiv 一样刷：
    - **为你推荐**：App 首页的「あなたへのおすすめ」，按你账号的浏览/收藏习惯算
      （普通账号就能用，不需要会员；有些内容会因为你没收藏过而偏随机）
    - **排行榜**：日榜 / 周榜 / 月榜 / 新人榜 / 原创榜
    - **新作** / **关注**（关注需要有实际关注的人）
    - **推荐画师**：Pixiv 的「おすすめユーザー」，点一下直接跳到按作者拉作品
    - **标签**：热门标签，点一个就在窗口里刷该标签的作品
    - 滚动到底自动加载；每张卡可以「看大图」或「加入下载列表」
    - 截图见 `代码/docs/browse-window.png`
  - **单作品提取**：左侧「单作品提取」填一个作品 ID（回车或点「提取」），
    直接取出这个作品并自动打开大图；只能填一个，填多个会提示改用「只取这些」。
  - **只取这些**：在「按作品找相似」里切到「只取这些」，输入几个作品 ID
    就只取这几个本身，不做相似检索；单个 ID 失败不影响其它。
  - **全部停止**：右上角常驻兜底按钮，任务在跑时出现，一点就停掉服务端
    所有扫描和下载（界面卡住、看不到任务时也能用）。
  - 重复启动不会报端口错误：检测到已有实例会直接打开页面。
- **输入文件夹（检查本地图片有没有 AI 痕迹）**
  - 把图丢进 `输入/`，点右上角「输入文件夹」：递归扫描、一张一行。
  - **先快后细**：列表用快速模式（只读文本块/EXIF/XMP，不解压隐写载荷），
    几秒标出哪些有 AI 痕迹；点某一行再做完整深扫（含 LSB / Alpha 隐写）。
  - 顶部按「全部 / 有 AI 痕迹 / 无痕迹 / 读不了」筛选，可按文件名搜索。
  - 详情面板给全部字段、证据原文、命中标记、解析提示，可「看原图」或「复制 JSON」。
  - 有 AI 痕迹的排在列表最前面；结果有缓存，重复打开几乎瞬间。
  - 纯本地：不需要登录、不联网、只读文件，不会改动或删除输入文件夹里的东西。
  - 也可以「临时看一张」：选一张图直接检查，不写进输入文件夹。
  - 截图见 `代码/docs/input-folder.png`。
- **AI 元数据扫描**
  - 按当前方向持续收集 AI 作品，每批 5/10/20/30/50 个，下载后检查原图。
  - 识别 PNG 文本块、JPEG EXIF/XMP、ComfyUI workflow、NovelAI Comment JSON。
  - 安装 Pillow 后额外做 LSB / Alpha 隐写深扫（NovelAI `stealth_pngcomp` / `stealth_pnginfo`、RGB LSB 等）。
  - 命中作品隔离到「命中作品」目录，显示暴露等级、暴露描述和原始字段；支持历史扫描、搜索、分页、导出 CSV/JSON。
- **下载库**
  - 扫描本机 `输出/`，查看已经下载的作品和每一页原图。
  - 按标题/ID/标签/作者搜索，按来源、类型、R-18、元数据命中、标签、作者、扫描会话筛选。
  - 支持按作者、标签、月份、来源、命中情况、类型分组查看。
  - 内置图片查看器：翻页、缩略图、键盘左右键、打开作品文件夹、跳转 Pixiv。
- **通行密钥**
  - 支持一键登录窗口（pywebview + WebView2，登录后自动抓取 `pixiv://` 回调）。
  - 支持手动粘贴授权码/回调 URL（界面里给了 4 步图文流程，含"地址栏没有链接"的兜底做法）。
  - 支持从本机 gppt、pixiv-token-getter、旧密钥文件等常见位置导入。
  - **有密钥文件时启动自动连接**，不用每次点「连接账号」；失败会在页面上提示原因。
  - **缺组件可以一键安装**：提取密钥的窗口里会写明缺什么、缺了有什么影响，
    点「一键安装缺少的组件」直接跑 pip，装完自动变可用（只允许装 pywebview / pillow）。
  - `启动.bat` 首次运行也会询问是否安装 Pillow / pywebview，不会再只丢一句"请自己装"。
- **网络**
  - 跟随系统代理 / 直连 / 自定义 HTTP 代理。
  - 线路测试：分别测直连和当前线路的 API 延迟、CDN 下载速度。
- **本机安全**
  - 只监听 `127.0.0.1`。
  - API 带一次性 Token 和 Host/Origin 校验。
  - 密钥默认只保存在内存，勾选「记住」才会写入程序目录。

## 环境要求

- Windows 10/11（其他系统可手动运行，但一键登录窗口依赖 WebView2/pywebview）
- Python 3.10+
- `requests`
- 可选：`Pillow`（LSB / Alpha 深扫、缩略图）
- 可选：`pywebview`（一键登录窗口）

```bash
cd 代码
python -m pip install -r requirements.txt
# 可选
python -m pip install pillow pywebview
```

## 启动

双击根目录的 `启动.bat`（默认地址 <http://127.0.0.1:8765>），或者：

```bash
cd 代码
python server.py --open
```

常用参数：

```bash
python server.py --port 8765 --key-file "C:\path\pixiv_通行密钥.json" --open
```

数据目录可以用环境变量覆盖：`PIXIV_INPUT_DIR` / `PIXIV_OUTPUT_DIR`。

## 通行密钥

密钥文件格式：

```json
{
  "account": "user_xxxxxx",
  "refresh_token": "你的 refresh_token"
}
```

程序会按以下顺序查找：

1. `--key-file` 指定的路径；
2. `代码/` 目录下的 `pixiv_通行密钥.json`；
3. 桌面 `api/pixiv_通行密钥.json`（`~/Desktop/api/...`）；
4. `代码/` 目录的 `config.json`。

也可以直接在页面里点「提取通行密钥」：一键登录、手动粘贴或从本机工具缓存导入。

> 不要把 `pixiv_通行密钥.json`、refresh_token 或 `settings.json` 提交到 Git 仓库、截图或发给别人。

## 目录

```text
Pixiv漫画采集器/
├─ 代码/
│  ├─ server.py              本地后端：Pixiv API、下载、扫描、设置
│  ├─ metadata_inspect.py    图片元数据检查（纯标准库 + 可选 Pillow 深扫）
│  ├─ library_index.py       作品索引（SQLite）：去重与库浏览不再扫目录名
│  ├─ library_layout.py      作品目录收敛工具（默认只出计划，不动磁盘）
│  ├─ token_login.py         一键登录窗口（pywebview，可选）
│  ├─ web/                   米白色单页界面
│  ├─ tests/                 单元测试（标准库 unittest，无需额外依赖）
│  ├─ docs/                  截图
│  ├─ requirements.txt
│  ├─ settings.json          设置（运行时生成，不提交）
│  └─ pixiv_通行密钥.json    密钥（勾选记住时生成，不提交）
├─ 输入/                     待检查的图片（内容不提交，保留 .gitkeep）
├─ 输出/                     下载结果、扫描会话、重复副本（内容不提交）
│  ├─ 作品/                  收敛后的作品目录
│  ├─ AI元数据扫描/          扫描会话与命中作品
│  ├─ _重复副本/             归档的重复副本
│  ├─ .library.db            作品索引
│  └─ logs/app.log           日志
├─ 项目资料/                 版本线路图 + 开源调研（见其 README）
│  ├─ 版本线路图/            交互版版本时间线（HTML + 截图）
│  └─ 开源调研/              5 个参考项目的调研笔记（上游克隆不入库）
├─ 启动.bat
├─ README.md
└─ LICENSE
```

### 作品索引

`输出/.library.db` 是作品索引，记录每个作品目录在哪、有几页、多大。
它是派生数据，删掉会按磁盘重建。有了它，"这个作品下过没有"不再依赖
"作品必须放在输出第一层"这个假设，同一作品出现两份目录也只算一个。

```powershell
cd 代码
python library_index.py --root ..\输出 --stats --verify   # 统计并与暴力扫盘比对
```

### 整理作品目录

扫描任务会把作品下进批次目录（`输出/AI元数据扫描/{会话}/batch_xxx/{id}_标题/`）。
`library_layout.py` 可以把它们收敛到统一的 `输出/作品/`，**默认只看不动**：

```powershell
cd 代码
python library_layout.py --root ..\输出 --plan                          # 只出计划
python library_layout.py --root ..\输出 --apply --merge --park           # 执行：搬运 + 合并缺失文件 + 归档重复副本
python library_layout.py --root ..\输出 --apply --repair-reports         # 给缺 report.json 的会话重建报告
python library_layout.py --root ..\输出 --apply --verify                 # 迁移后自检
```

搬运是同盘重命名（不复制数据）；只清理变空的 `batch_*` 目录，会话目录本身保留；
重复副本挪到 `输出/_重复副本/` 而不是删掉；每次执行都会写
`输出/作品/_迁移记录-<时间>.json`，每条源→目标都能回溯。
迁移会把来源（会话 / 批次 / 是否命中）写进作品的 `info.json`，
所以搬到 `作品/` 之后，作品库里的来源筛选和历史命中依然有效。

## 设置

右上角「线路测试」打开网络与设置，可以修改：
- 代理模式、代理地址；
- 下载超时、API 最小间隔；
- 默认每批数量、最大批次、最大磁盘占用；
- 命中浏览器通知。

设置保存到 `代码/settings.json`，日志在 `输出/logs/app.log`。

## 下载库

右上角「下载库」会扫描本机 `输出/`：

- 普通下载、AI 扫描批次、命中隔离作品都会汇总；
- 搜索标题 / ID / 标签 / 作者；
- 筛选来源、类型、R-18、命中情况、标签、作者、扫描会话；
- 标签支持多选，多选时取“同时包含”；
- 按作者、标签、月份、来源、命中情况、类型分组；
- 点卡片进入图片查看器，支持翻页、缩略图、键盘左右键、打开文件夹和跳转 Pixiv；
- 命中作品的查看器左右两侧显示作品信息和完整提取字段，可复制单个字段；
- 支持勾选作品、全选、批量删除；删除前确认，删除会永久移除作品目录。

下载库只读本地文件，不会上传图片；删除是永久删除，请确认后再操作。

## 保存标签和作品 ID

标签输入框和作品 ID 输入框旁边都有「保存」按钮：

- 标签：保存输入框里的标签组；输入框为空时保存当前已选标签；
- 作品 ID：保存输入框里的 ID 组；输入框为空时保存当前已选 ID；
- 已保存项可以点击恢复，也可以单独删除或清空；
- 保存记录存在浏览器 localStorage，最多各 12 组，不会上传。

## 开发检查

```bash
cd 代码
python -m py_compile server.py metadata_inspect.py token_login.py library_index.py library_layout.py
node --check web/app.js
python -m unittest discover -s tests -v
```

测试只用标准库 `unittest`，不需要额外依赖；`tests/` 里既有目录扫描/索引的
功能测试，也有针对元数据解析器的对抗性样本（畸形 PNG/EXIF、解压炸弹、
IFD 扇出），用来确认各项上限真的生效。

## 已知限制

- 相关推荐 API 对部分作品可能返回空；如果所有种子都被 R-18/筛选条件排除，会提示没有可用种子。
- 相关推荐可能展开很多层，开始后需要一点时间才能凑满一批 AI 作品。
- 有损 WebP 会破坏 LSB，隐写深扫只对无损图片有效；超大图会跳过深扫
  （单边 8000 像素、总像素 1200 万以内才做，避免解出几百 MB 数据）。
- 输入文件夹一次最多列 400 张、最多递归 4 层；超出会在状态栏提示。
- 一键登录依赖 Windows WebView2 和 pywebview；不可用时仍可手动粘贴或导入。
- 动图（ugoira）没装 Pillow 时只保留 zip 原包，不合成 gif。
- 按作者只能拉公开作品列表；私密、仅关注可见的作品不会出现。
- 损坏的图片会带 `damaged: true` 返回，但解析器不会去修复文件。

## 隐私与免责声明

- 本项目不会把密钥上传到第三方；所有请求都在本机发起。
- 请只登录自己的 Pixiv 账号，不要分享、出售或批量传播下载内容。
- 请遵守 Pixiv 的服务条款、API 使用规则和当地法律；因使用本项目产生的账号或法律风险由使用者自行承担。
- 项目不包含任何作品图片、用户密钥或私人数据。

## 许可证

[MIT](LICENSE)

## 致谢

- 通行密钥 OAuth2 PKCE 流程参考 [gppt](https://github.com/eggplants/get-pixivpy-token)。
- 功能设计参考了 [gallery-dl](https://github.com/mikf/gallery-dl)、
  [PixivUtil2](https://github.com/Nandaka/PixivUtil2)、
  [pixivpy](https://github.com/upbit/pixivpy)、
  [pixiv-ai-metadata-scanner](https://github.com/deepestevan/pixiv-ai-metadata-scanner)、
  [Pixiv-Metatan](https://github.com/marc2825/Pixiv-Metatan)：
  具体参考了什么、哪些只读不抄、许可证怎么算，见 [代码/CREDITS.md](代码/CREDITS.md)。
- 本项目没有复制上述 GPL 项目的代码；若要再分发，只需遵守本项目的 MIT 许可证。
- 凭据缓存导入思路参考 [pixiv-token-getter](https://github.com/redtidev1918/pixiv-token-getter)。
- LSB / Alpha 隐写格式参考 NovelAI 官方元数据工具与公开实现。
- 感谢所有提交 Issue / PR 的使用者。
