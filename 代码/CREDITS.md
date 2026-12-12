# 参考与致谢

这个项目的功能设计参考了下面这些开源项目。**没有复制它们的代码**：
GPL 项目的实现只用来对照行为，具体写法都是按本项目的结构重写的。
如果你要再分发本项目，只需要遵守本项目的 MIT 许可证。

> 完整调研笔记与 5 个参考项目的浅克隆索引在 [`../项目资料/开源调研/`](../项目资料/开源调研/README.md)，
> 其中 `上游仓库/`（第三方代码）不入库。

## 直接参照过的项目

| 项目 | 许可证 | 参考了什么 | 本项目的实现 |
|---|---|---|---|
| [gallery-dl](https://github.com/mikf/gallery-dl) | GPL-2.0 | 下载归档账本（同一作品不重复下）、`--limit-rate` 全局限速、ugoira 打包动图的处理方式 | `library_index.py` 用 SQLite 账本；`RateLimiter` 自写令牌桶；ugoira 下 zip 再用 Pillow 合成 gif |
| [PixivUtil2](https://github.com/Nandaka/PixivUtil2) | BSD-2 | 按作者批量下载、ugoira 转 gif、把元数据写进数据库的思路 | `preview_by_user()` + `PixivClient.user_illusts()`；`_convert_ugoira()`；`library_index` 的 works/dupes 表 |
| [pixez-flutter](https://github.com/LeoChen98/pixez-flutter) | GPL-3.0 | 「逛逛」的信息架构：推荐 / 榜单 / 新作 / 关注 / 画师 的入口划分 | `BROWSE_SOURCES` + 前端全屏浏览窗口，只读接口 |
| [Pixiv-Shaft](https://github.com/CeuiLiSA/Pixiv-Shaft) | GPL-2.0 | 大图查看器的交互（翻页、缩略图条、标签可点） | `openBrowseViewer()`，走 `/api/thumb` 代理显示原图 |
| [pixivpy](https://github.com/upbit/pixivpy) | Unlicense | App API 端点、`next_url` 翻页、`ugoira_metadata` 的字段结构 | `api_get()` 直接 GET `next_url`；`build_pages()` 读 `ugoira_meta` |
| [pixiv-ai-metadata-scanner](https://github.com/deepestevan/pixiv-ai-metadata-scanner) | MIT | `Range: bytes=0-N` 只取文件头判断元数据，不必下整图 | 已借鉴思路，**尚未接入**（见下方"还没做的"） |
| [Pixiv-Metatan](https://github.com/marc2825/Pixiv-Metatan) | MIT | NovelAI `stealth_pngcomp`/`stealth_pnginfo` 的 LSB 解码方式、可信度分级 | `metadata_inspect.py` 的 LSB 深扫；作品的 `exposure.level` |

更详细的功能对照和代码位置，见调研目录里的
`D:\工作区\项目\pixiv-开源调研\refs\REFERENCE.en.md`（英文，含每个项目的
关键文件行号和可借鉴点）。

## 只用来确认"该做什么 / 不该做什么"的项目

| 项目 | 许可证 | 参考点 |
|---|---|---|
| [PixivBatchDownloader](https://github.com/xuejianxianzun/PixivBatchDownloader) | GPL-3.0 | 界面上的筛选/批量操作习惯 |
| [Pixiv-Shaft](https://github.com/CeuiLiSA/Pixiv-Shaft) | GPL-2.0 | 移动端作品库的浏览组织方式 |
| [webextension-pixiv-toolkit](https://github.com/leoding86/webextension-pixiv-toolkit) | MIT | 作品 ID / 作者 ID 的输入习惯 |
| [RSSHub](https://github.com/DIYgod/RSSHub) | AGPL-3.0 | 只确认了 Pixiv 有哪些可用路由，无代码接触 |

## 本项目自己的实现

以下部分是按本项目结构原创的，没有对应上游：

- `library_index.py`：作品索引（works / dupes 表、mtime 增量、目录不敏感去重）
- `library_layout.py`：作品目录收敛、来源落盘（origin）、报告重建
- `metadata_inspect.py` 的额度体系：整图解压额度、EXIF 累计额度、IFD 总数上限、
  LSB 像素上限、notes 封顶
- `server.py` 的任务模型：下载/扫描两套 job、批次、命中搬移、断点续传

## 还没做的（写明避免误会）

- **Range 头探测**：扫描前只取前 N 字节判断元数据，可以把"先下 5 GB 再判断"
  变成"先下几 MB"。思路来自 pixiv-ai-metadata-scanner，属于下一步。
- **XMP 写出**：PixivUtil2 会把标签/作者写进图片 XMP，方便外部软件读；
  本项目只读不写。
- **按作者的扫描**：界面已经能按作者拉作品并下载，但「AI 元数据扫描」
  的持续扫描还不支持按作者作为方向（只支持标签 / 相似 / 相关推荐）。
- **收藏 / 关注**：客户端项目支持给作品点赞收藏、关注作者；这里只做只读浏览，
  没有写账号数据的接口。

## 许可证兼容性说明

- 本项目的 MIT 代码可以并入闭源项目。
- gallery-dl / PixivBatchDownloader / Pixiv-Shaft / RSSHub 是 GPL/AGPL：
  **只能阅读，不能复制代码**，本项目也没有复制。
- PixivUtil2（BSD-2）、pixivpy（Unlicense）、
  pixiv-ai-metadata-scanner（MIT）、Pixiv-Metatan（MIT）与 MIT 兼容，
  如需复制请保留对应版权声明。
