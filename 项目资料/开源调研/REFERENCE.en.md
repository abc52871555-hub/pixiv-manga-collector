# REFERENCE NOTES — five Pixiv projects, what they do and where the good code is

> Purpose: a single lookup file for an agent working on **`（github）pixiv作品浏览采集`**.
> Every path below is relative to `D:\工作区\项目\（github）pixiv作品浏览采集\项目资料\开源调研\上游仓库\`.
> Line numbers are from the shallow clones taken on 2026-12-05 and will drift after updates.
> License matters: only **MIT / BSD-2 / Unlicense** code may be copied into the MIT-licensed host project. **GPL-2.0 (gallery-dl) is read-only.**

| dir | project | license | can copy code? | one-line role |
|---|---|---|---|---|
| `pixivpy\` | upbit/pixivpy | Unlicense | yes | App API SDK — the endpoint dictionary |
| `PixivUtil2\` | Nandaka/PixivUtil2 | BSD-2 | yes (keep notice) | SQLite metadata archive, the schema to steal |
| `pixiv-ai-metadata-scanner\` | deepestevan | MIT | yes (keep notice) | header-only AI metadata scan via HTTP Range |
| `Pixiv-Metatan\` | marc2825 | MIT | yes (keep notice) | alpha-channel stealth decoding + trust grading |
| `gallery-dl\` | mikf | GPL-2.0 | **NO** | architecture textbook: extractor/downloader/postprocessor |

Host project anchors used throughout: `server.py:453` PixivClient, `server.py:1765` DownloadJob, `server.py:2297` ScanJob (799 lines), `server.py:4039` `_library_scan`, `server.py:294` `find_work_dir`, `server.py:322` `scan_downloaded_ids`, `metadata_inspect.py:1713` lines total.

---

## 1. pixivpy — App API SDK (Unlicense)

**What it is.** A thin, complete client for `app-api.pixiv.net`. No downloading, no UI, no storage. OAuth refresh, request signing headers, endpoint wrappers, `next_url` pagination, error mapping.

**Key code**

| location | symbol | why it matters |
|---|---|---|
| `pixivpy3/api.py:17` | `class BasePixivAPI` | owns the `requests` session, access/refresh token state, `auth()` |
| `pixivpy3/aapi.py:62` | `class AppPixivAPI(BasePixivAPI)` | 929-line endpoint surface (sync) |
| `pixivpy3/aapi.py:139` | `parse_qs(next_url)` | converts a `next_url` into `{offset: ...}` params — the correct pagination primitive |
| `pixivpy3/aapi.py:291` | `illust_detail` | `/v1/illust/detail`, returns `meta_pages` |
| `pixivpy3/aapi.py:460` | `illust_ranking` | ranking modes + date |
| `pixivpy3/aapi.py:764` | `ugoira_metadata` | ugoira frame/delay JSON |
| `pixivpy3/bapi.py` | `ByPassSniApi` | DNS/SNI bypass variant, useful when CDN is blocked |
| `pixivpy3/models.py` | 389 lines | field names actually returned by the API |

**Copy-worthy pattern**

```python
# aapi.py:139 — pagination without re-deriving offsets
@classmethod
def parse_qs(cls, next_url):
    query = urllib.parse.urlparse(next_url).query
    return dict(urllib.parse.parse_qsl(query))
```

**Gotchas**
- No retry/backoff at all — do not copy its request loop, copy only the endpoint/param shapes.
- Last commit 2025-07; new fields (e.g. new `illust_ai_type` values) are not tracked.
- `auth(refresh_token=...)` is the only viable login path since Pixiv killed password grant.

**Relation to host project.** `PixivClient` (`server.py:453`) implements only `search_illust`, `illust_detail`, `illust_related`. This repo is the map for adding `user_illusts`, `illust_bookmark`, `illust_ranking`, `novel_*`, `ugoira_metadata`.

---

## 2. PixivUtil2 — SQLite metadata archive (BSD-2)

**What it is.** A long-lived downloader/archiver. Its real value is not downloading — it is the **relational model**: every work, artist, tag, translation, AI flag and engagement counter lands in `db.sqlite`, and XMP sidecars are written next to the originals.

**Schema map — `PixivDBManager.py`**

| line | table | contents |
|---|---|---|
| `:48` | `pixiv_master_member` | artist id/name/account |
| `:78` | `pixiv_master_image` | work: id, title, type, pages, dates, bookmarks, path |
| `:97` | `pixiv_manga_image` | manga-specific page mapping |
| `:108` | `pixiv_master_tag` | tag dictionary |
| `:114` | `pixiv_tag_translation` | translated tag names |
| `:123` | `pixiv_image_to_tag` | work ↔ tag join table |
| `:133` | **`pixiv_ai_info`** | AI-generation metadata per work — closest prior art to the host project |
| `:142` | `pixiv_stats` | view / like / bookmark / comment counters |
| `:156` | `pixiv_master_series` | series id |
| `:165` | `pixiv_image_to_series` | work ↔ series |
| `:176` | `fanbox_master_post` | Fanbox posts |

**Key code**

| location | symbol | why it matters |
|---|---|---|
| `model/PixivImage.py:382` | `WriteInfo()` | per-work JSON sidecar — comparable to host's `info.json` |
| `model/PixivImage.py:474` | `WriteXMP()` | pyexiv2 XMP template, `Xmp.dc.creator`, dc:subject from tags |
| `model/PixivArtist.py` | artist model | normalisation of renamed artists |
| `handler/PixivDownloadHandler.py` | download orchestration | skip-existing + retry policy |

**Excerpt — XMP sidecar construction (`PixivImage.py:485-493`)**

```python
info.write('<?xpacket begin="" ...?>\n<x:xmpmeta ...>')
info_dict = info.read_xmp()
info_dict['Xmp.dc.creator'] = [self.artist.artistName]
```

**Copy-worthy patterns**
- The join-table design (`image_to_tag`, `image_to_series`) instead of storing tags as a JSON blob.
- `pixiv_ai_info` + `pixiv_stats` as separate tables: metadata that arrives later does not bloat the main row.
- XMP sidecar instead of rewriting image bytes — non-destructive and survives re-download.

**Gotchas**
- Python-2-era naming (`WriteInfo`, `WriteXMP`), heavy GUI deps, `pyexiv2` is Windows-sensitive.
- Copy the schema and the field mapping, not the architecture.

**Relation to host project.** Replaces `_library_scan` (`server.py:4039`), which walks the tree and re-parses every `info.json` + `metadata_scan.json` on each refresh. Ten thousand works × an 80 KB `metadata_scan.json` is hundreds of MB of JSON parsing per cold refresh.

---

## 3. pixiv-ai-metadata-scanner — header-only AI scan via HTTP Range (MIT)

**What it is.** A userscript that marks AI-generated works on any pixiv listing page (artist / search / bookmarks / artwork). It fetches **only the first ~256 KB** of the original PNG, parses the text chunks, and shows ComfyUI workflow / A1111 parameters / NovelAI comment on hover.

**Key code**

| location | symbol | why it matters |
|---|---|---|
| `src/transport.js:19` | `createGmFetchHeader()` | header-only fetch with `Range` |
| `src/transport.js:32` | `Range: \`bytes=0-${headerBytes - 1}\`` | the whole trick, one line |
| `src/transport.js:44` | `res.status === 429` → reject with status | lets the caller back off |
| `src/png.js:21` | `parsePngTextChunks()` | tEXt / zTXt / iTXt (+ zlib inflate) from a partial buffer |
| `src/metadata.js:27` | `analyzeMetadata()` | dispatch by generator signature |
| `src/metadata.js:135` | `extractFromComfyPrompt()` | ComfyUI `prompt` graph → readable prompt/params |
| `src/metadata.js:198` | `parseA1111Parameters()` | K/V line parser for `parameters` |
| `src/metadata.js:251` | `isNovelAiComment()` | NovelAI `Comment` JSON discriminator |
| `src/pixiv.js` | URL building + API fallback | rebuilds `i.pximg.net` original URL, falls back to API |

**Excerpt (`src/transport.js:24-45`)**

```js
const req = gmxhr({
  url, method: 'GET', responseType: 'arraybuffer', timeout: 20000,
  headers: { Referer: REFERER, Range: `bytes=0-${headerBytes - 1}` },
  onload(res) {
    if (res.status === 200 || res.status === 206) resolve(new Uint8Array(res.response));
    else if (res.status === 404 || res.status === 403) resolve(null);
    else if (res.status === 429) { const e = new Error('rate limited'); e.status = 429; reject(e); }
  },
});
```

**Copy-worthy patterns**
- `Range` first, full download only on a hit: for "scan 50, hit 3" this is an order of magnitude of bandwidth.
- Treat `403/404` as "no metadata", not as an error — pixiv returns 403 for deleted/`R-18`-gated originals.
- 4 concurrent / 4 req/s / 30 s backoff on 429 (`src/scanner.js`).
- Server-side equivalent in Python: `requests.get(url, headers={"Range": "bytes=0-262143", "Referer": "https://www.pixiv.net/"})`, then parse chunks from the partial bytes with the existing `metadata_inspect.py` PNG parser.

**Gotchas.** Greasemonkey/DOM-coupled; only PNG text chunks (no LSB/alpha). Port algorithms, not the module.

**Relation to host project.** `ScanJob._inspect_work` (`server.py:2859`) inspects files **after** they are fully downloaded. This repo is the fix.

---

## 4. Pixiv-Metatan — alpha stealth decoding + trust grading (MIT)

**What it is.** A Chrome/Edge extension that previews pixiv thumbnails and reads embedded generation info from the full-size image, **including NovelAI's alpha-channel stealth payload**, then tells the user how much the claim can be trusted.

**Key code**

| location | symbol | why it matters |
|---|---|---|
| `src/metadata/stealth.ts:13` | `STEALTH_MAGIC = 'stealth_pngcomp'` | compressed payload magic (15 bytes) |
| `src/metadata/stealth.ts:15` | `UNCOMPRESSED_MAGIC = 'stealth_pnginfo'` | uncompressed variant |
| `src/metadata/stealth.ts:33` | `unfilter()` | PNG scanline reconstruction before LSB extraction |
| `src/metadata/stealth.ts:54` | `idatStream()` | streaming IDAT inflate (`DecompressionStream`) |
| `src/metadata/stealth.ts:71` | `readStealth()` | end-to-end alpha extract → decompress → JSON |
| `src/metadata/inspect.ts:9` | `imageFormat()` | magic-byte sniffing |
| `src/metadata/inspect.ts:33` | `classify()` | text-chunk classification |
| `src/metadata/inspect.ts:81` | `inspectExif()` | JPEG/WebP EXIF path |
| `src/metadata/inspect.ts:100` | `inspectImage()` | single entry point, mirrors host's `inspect_image()` |
| `src/metadata/normalize.ts` | `classifyTextChunks()` | unify ComfyUI/A1111/NovelAI shapes |
| `src/limits.ts` | constants | 48 MB image, 2 MB text, 40 M px, 1000 pages, 15 s, 1 MB stealth |
| `src/network/referer-rule.ts` | Referer injection | required for `i.pximg.net`, same issue the host solves |
| `src/ui/result.ts:11` | `TRUST_STEPS` | `声明 / 有签名未验证 / 签名已验证` |
| `src/ui/result.ts:18` | `verdict()` | one-sentence verdict + trust level |
| `docs/TEST_STATUS.md` | verification matrix | states which formats are actually verified |

**Excerpt (`src/ui/result.ts:11-30`)**

```ts
export const TRUST_STEPS = ['書いてあるだけ', '署名あり・未確認', '署名を確認済み'] as const;
export function verdict(result: InspectionResult): Verdict {
  // ...
  trust: result.novelaiSignature === 'verified' ? 2 : signed ? 1 : 0,
}
```

**Copy-worthy patterns**
- **Three-level trust** instead of binary hit/miss. Metadata is user-editable; saying "verified" without a signature check is dishonest. Host's `exposure` / `命中` should become this scale.
- `limits.ts` as a single policy module (host currently scatters `MAX_LSB_*` at the top of `metadata_inspect.py`).
- `TEST_STATUS.md`: publish which formats have real test coverage; the host has none.

**Gotchas.** WXT/TypeScript build; the README itself says real-pixiv verification is still in progress. Cross-check its alpha decoder against the host's LSB implementation — disagreement is a bug in one of them.

**Relation to host project.** Direct counterpart of `metadata_inspect.py:_lsb_deep_scan`; its `stealth.ts` is the reference implementation to diff against.

---

## 5. gallery-dl — architecture textbook (GPL-2.0, read only)

**What it is.** A generic gallery downloader. Pixiv is one extractor among 100+. The value here is the decomposition, not any pixiv-specific line.

**Key code**

| location | symbol | why it matters |
|---|---|---|
| `gallery_dl/job.py:35` | `class Job` | orchestrator; `run()` at `:149`, `dispatch()` at `:210` |
| `gallery_dl/job.py:285-297` | `handle_url/dispatch/update_kwdict` | message types: url, directory, queue, finalize |
| `gallery_dl/extractor/pixiv.py:20` | `PixivExtractor` | shared auth/headers/params |
| `pixiv.py:399,430,577,616,686,756,822` | `PixivUser/Artworks/Work/Favorite/Ranking/Search/Followed` extractors | one class per URL shape |
| `gallery_dl/archive.py:47` | `DownloadArchive` | SQLite dedupe ledger; `add()` `:91`, `check()` `:96` |
| `gallery_dl/postprocessor/metadata.py:18` | `MetadataPP` | metadata → JSON/`stdout`/modify/delete, `run()` at `:129` |
| `gallery_dl/downloader/http.py:20` | `HttpDownloader` | `download()` `:99`, `_download_impl()` `:112`, rate `:396-403` |
| `gallery_dl/extractor/__init__.py:278` | `add(cls)` | a site = a class + one registration call |

**Excerpt (`gallery_dl/archive.py:91-100`)**

```python
def add(self, kwdict):
    key = kwdict.get(self._cache_key) or self.keygen(kwdict)
    self.cursor.execute(self._stmt_insert, (key,))

def check(self, kwdict):
    key = kwdict[self._cache_key] = self.keygen(kwdict)
    self.cursor.execute(self._stmt_select, (key,))
    return self.cursor.fetchone()
```

**Patterns to re-implement (not copy)**
1. **Extractor contract**: a site class yields `(message, url)` pairs; downloading and post-processing never know which site they are on.
2. **Archive ledger**: dedupe by key in SQLite, never by scanning directory names.
3. **Postprocessor pipeline**: metadata writing is one stage, not a branch inside the download loop.
4. **Config layering**: global → per-extractor → per-invocation (`-o`).
5. **Downloader rate control** kept separate from API rate control.

**Gotchas.** GPL-2.0. Reading the design is fine; copying any expression into an MIT project is not.

**Relation to host project.** The template for splitting `server.py` (~4,800 lines): `ScanJob` 799 lines and `DownloadJob` 477 lines mix HTTP, filesystem, persistence and UI state in one class.

---

## Cheat sheet: "I need X → look at Y"

| Need | Go to |
|---|---|
| Add a missing App API endpoint | `pixivpy\pixivpy3\aapi.py` (search for the method name) |
| Correct `next_url` pagination | `pixivpy3\aapi.py:139` `parse_qs` |
| Design the metadata DB | `PixivUtil2\PixivDBManager.py:48-176` |
| XMP sidecar fields | `PixivUtil2\model\PixivImage.py:474` |
| Fetch only the header | `pixiv-ai-metadata-scanner\src\transport.js:19-55` |
| Parse PNG text chunks from a partial buffer | `pixiv-ai-metadata-scanner\src\png.js:21` |
| ComfyUI graph → prompt text | `pixiv-ai-metadata-scanner\src\metadata.js:135` |
| NovelAI alpha stealth decode | `Pixiv-Metatan\src\metadata\stealth.ts:71` |
| Defensive size/time limits | `Pixiv-Metatan\src\limits.ts` |
| Trust grading wording | `Pixiv-Metatan\src\ui\result.ts:11-30` |
| Dedupe ledger design | `gallery-dl\gallery_dl\archive.py:47-105` |
| Job/extractor/postprocessor split | `gallery-dl\gallery_dl\job.py` + `postprocessor\metadata.py` |
| Downloader resume/rate logic | `gallery-dl\gallery_dl\downloader\http.py:99-403` |

## Verification commands

```powershell
cd "D:\工作区\项目\（github）pixiv作品浏览采集\项目资料\开源调研\上游仓库"

# the Range trick
Select-String .\pixiv-ai-metadata-scanner\src\transport.js -Pattern 'Range' -Context 2,4

# the schema
Select-String .\PixivUtil2\PixivDBManager.py -Pattern 'CREATE TABLE' -Context 0,6

# stealth decoder
Select-String .\Pixiv-Metatan\src\metadata\stealth.ts -Pattern 'export async function readStealth' -Context 0,20

# dedupe ledger
Get-Content .\gallery-dl\gallery_dl\archive.py | Select-Object -Skip 86 -First 20
```

## Maintenance

```powershell
Get-ChildItem -Directory | ForEach-Object { git -C $_.FullName pull --depth 1 --ff-only }
```

After pulling, re-check line numbers for the anchors above; symbol names are stable, offsets are not.
