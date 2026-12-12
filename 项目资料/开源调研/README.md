# 开源调研 —— 5 个 Pixiv 参考项目

> 浅克隆（`--depth 1`），只读参考用，不参与本项目构建。
> 拉取时间：2026-12-05　目录：`D:\工作区\项目\（github）pixiv作品浏览采集\项目资料\开源调研\上游仓库\`

## 总览

| # | 项目 | 许可 | 体积 | Commit | 定位 | 能不能抄代码 |
|---|---|---|---|---|---|---|
| 1 | [upbit/pixivpy](https://github.com/upbit/pixivpy) | **Unlicense** | 0.9 MB | `4f2e9ea` 2025-07-31 | App API 底座 | ✅ 随便抄 |
| 2 | [Nandaka/PixivUtil2](https://github.com/Nandaka/PixivUtil2) | **BSD-2** | 7.6 MB | `46bb910` 2026-10-25 | 元数据库模型 | ✅ 保留版权声明即可 |
| 3 | [deepestevan/pixiv-ai-metadata-scanner](https://github.com/deepestevan/pixiv-ai-metadata-scanner) | **MIT** | 0.3 MB | `ba6c361` 2026-10-12 | AI 元数据扫描（Range 读头） | ✅ 保留版权声明即可 |
| 4 | [marc2825/Pixiv-Metatan](https://github.com/marc2825/Pixiv-Metatan) | **MIT** | 1.5 MB | `782c8cd` 2026-11-24 | Alpha 隐写 + 可信度分级 | ✅ 保留版权声明即可 |
| 5 | [mikf/gallery-dl](https://github.com/mikf/gallery-dl) | **GPL-2.0** | 6.8 MB | `ba971ee` v1.32.22 | 架构教科书 | ❌ **只看不抄** |

**红线**：本项目是 MIT。1–4 可借鉴实现，5 只能学设计；一旦复制 GPL 代码，整个项目必须改为 GPL。

---

## 1. pixivpy —— API 底座（Unlicense）

```bash
上游仓库/pixivpy/pixivpy3/aapi.py     # 929 行，App API 全端点实现（真正的核心）
上游仓库/pixivpy/pixivpy3/api.py      # 226 行，同步封装（AppPixivAPI 继承 Aapi）
上游仓库/pixivpy/pixivpy3/models.py   # 389 行，数据模型
上游仓库/pixivpy/pixivpy3/utils.py    # 分页 / next_url 解析
上游仓库/pixivpy/example_bypass_sni.py
```

**该抄什么**
- `auth()` → `_refresh_access_token()` 的刷新与过期处理（比你 `PixivClient` 里的手写逻辑更全）
- 429 / 5xx 的重试与 `Retry-After` 处理
- `next_url` 分页解析（`parse_qs` 拿 `offset`）
- 错误码 → 异常的映射表

**注意**：2025-07 后未更新；Pixiv 新增字段（如 `illust_ai_type` 的新取值）不会自动跟进，字段仍要自己兜底。

---

## 2. PixivUtil2 —— 元数据库模型（BSD-2）

```bash
上游仓库/PixivUtil2/PixivDBManager.py          # SQLite 建表 / 迁移 / 查询
上游仓库/PixivUtil2/model/PixivImage.py        # 单作品字段、XMP/JSON 导出
上游仓库/PixivUtil2/model/PixivArtist.py       # 画师模型
上游仓库/PixivUtil2/model/PixivNovel.py        # 小说模型
上游仓库/PixivUtil2/handler/PixivDownloadHandler.py
上游仓库/PixivUtil2/common/                    # 配置项定义
```

**该抄什么**
- `db.sqlite` 的表结构：作品表 / 标签表 / 画师表 / 映射表（它踩过“标签重复”“映射表不唯一”的坑，release note 里有 hotfix）
- XMP sidecar 的字段映射（`writeImageXMP`）
- 互动数（view/like/bookmark/comment）落盘为 JSON 的字段命名
- 已下载去重与断点续传的判断逻辑

**注意**：代码有 Python 2 时代遗留，命名与结构偏老；抄 schema 和字段，别抄架构。

---

## 3. pixiv-ai-metadata-scanner —— AI 元数据扫描（MIT）

```bash
上游仓库/pixiv-ai-metadata-scanner/src/png.js        # PNG tEXt/iTXt/zTXt + zlib 解压
上游仓库/pixiv-ai-metadata-scanner/src/metadata.js   # ComfyUI / A1111 / NovelAI 识别
上游仓库/pixiv-ai-metadata-scanner/src/transport.js  # 66 行：HTTP Range 读头部 + 限流退避
上游仓库/pixiv-ai-metadata-scanner/src/scanner.js    # 批量队列与进度
上游仓库/pixiv-ai-metadata-scanner/test/             # 单测 fixture
```

**该抄什么（优先级最高）**
- `transport.js` 里的 **Range 请求**：只取 PNG 前 ~256KB 就能解析完文本块，不必下载整图
- 三种生成器的识别特征与字段拆分
- 并发 4 / 4 req/s / 429 退避 30s 的参数选择（可直接用）
- 测试 fixture 的构造方式

**注意**：油猴环境，DOM 与 `fetch` 强绑定；移植到 Python 只取算法与参数。

---

## 4. Pixiv-Metatan —— 隐写与可信度（MIT）

```bash
上游仓库/Pixiv-Metatan/src/metadata/stealth.ts   # NovelAI Alpha 通道隐写解码
上游仓库/Pixiv-Metatan/src/metadata/png.ts       # PNG 文本块
上游仓库/Pixiv-Metatan/src/metadata/exif.ts      # JPEG/WebP EXIF
上游仓库/Pixiv-Metatan/src/metadata/normalize.ts # 多来源归一化
上游仓库/Pixiv-Metatan/src/limits.ts             # 体积/像素上限，防病态文件
上游仓库/Pixiv-Metatan/src/ui/result.ts          # 可信度三级刻度文案
上游仓库/Pixiv-Metatan/docs/TEST_STATUS.md       # 哪些格式已验证、哪些没验证
上游仓库/Pixiv-Metatan/AGENTS.md                 # 作者的工程约定
```

**该抄什么**
- `stealth.ts`：Alpha 通道（`stealth_pnginfo` / `stealth_pngcomp`）解码，可和你 `metadata_inspect.py` 的 LSB 实现交叉验证
- **可信度分级**：把“命中/未命中”升级成“仅声明 / 有签名未验证 / 已验证”
- `limits.ts` 的防御性上限（你这块已经做了，可对照补齐）
- `docs/TEST_STATUS.md` 的诚实标注方式——直接借这个产品态度

**注意**：WXT + TypeScript；它自己标注“真实 pixiv 页面验证仍在进行中”，别把它当权威。

---

## 5. gallery-dl —— 架构教科书（GPL-2.0，只看）

```bash
上游仓库/gallery-dl/gallery_dl/job.py               # 任务调度主干
上游仓库/gallery-dl/gallery_dl/extractor/pixiv.py   # 站点实现（1300+ 行）
上游仓库/gallery-dl/gallery_dl/config.py            # 配置继承与覆盖
上游仓库/gallery-dl/gallery_dl/option.py            # CLI 参数体系
上游仓库/gallery-dl/gallery_dl/postprocessor/       # 后处理管线（metadata 就在这里）
上游仓库/gallery-dl/gallery_dl/downloader/          # 断点续传 / 分块
```

**该学什么（用脑子学，不用编辑器抄）**
- **extractor 插件化**：站点 = 一个类 + 注册装饰器，`items()` 只吐 `(message, url)`，下载与后处理完全解耦 → 这是把你 4,772 行 `server.py` 拆开的模板
- **postprocessor 管线**：`metadata` / `ugoira` / `exec` 可自由串联，元数据落盘就是其中一个环节
- **配置层级**：全局 → extractor → 单次 `-o`，层层覆盖
- **限流与重试**：`sleep-request`、`retries`、`timeout` 的默认值与退避策略

**禁止**：复制任何代码到 MIT 项目。需要相同能力就照着重写。

---

## 怎么用这套库

```powershell
cd "D:\工作区\项目\（github）pixiv作品浏览采集\项目资料\开源调研\上游仓库"

# 找 Range 读头的实现
Select-String -Path .\pixiv-ai-metadata-scanner\src\*.js -Pattern 'Range|206' -Context 2,6

# 找 SQLite 建表语句
Select-String -Path .\PixivUtil2\PixivDBManager.py -Pattern 'CREATE TABLE' -Context 0,12

# 找 alpha 隐写解码
Select-String -Path .\Pixiv-Metatan\src\metadata\stealth.ts -Pattern 'alpha|stealth' -Context 2,8

# 对比自己的实现
Select-String -Path "..\..\代码\metadata_inspect.py" -Pattern 'def _lsb_deep_scan'
```

建议每读一个就回填到本文件对应小节：**我学了什么 / 抄没抄 / 抄了哪几行**——既是笔记，也是许可证合规记录。

## 维护

```powershell
# 更新全部（仍是浅克隆）
Get-ChildItem -Directory | ForEach-Object { git -C $_.FullName pull --depth 1 --ff-only }
```
