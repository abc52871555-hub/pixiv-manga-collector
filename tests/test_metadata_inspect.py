"""metadata_inspect 的对抗性测试：构造攻击样本，验证上限真的生效。

审计里每条都有实测数据（例如 291 KB 的 PNG 声明 10000×10000 会先吃掉 380 MB
内存；1000 个 EXIF 条目指向同一块 8 MB 值就是 8 GB），这里把那些构造固化成回归。

    python -m unittest discover -s tests -v
"""

import os
import struct
import sys
import tempfile
import time
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import metadata_inspect as mi  # noqa: E402


def png_chunk(ctype, payload):
    crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def make_png(chunks, width=8, height=8):
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    body = png_chunk(b"IHDR", ihdr) + b"".join(chunks)
    return mi.PNG_SIG + body + png_chunk(b"IEND", b"")


def make_tiff(tag, value, typ=2):
    """单个 ASCII 条目的最小 TIFF。"""
    header = b"II" + struct.pack("<H", 42) + struct.pack("<I", 8)
    data_offset = 8 + 2 + 12 + 4
    entry = struct.pack("<HHI", tag, typ, len(value)) + struct.pack("<I", data_offset)
    return header + struct.pack("<H", 1) + entry + struct.pack("<I", 0) + value


def make_png_exif(tag, value):
    tiff = make_tiff(tag, value)
    return make_png([png_chunk(b"eXIf", b"Exif\x00\x00" + tiff)])


def make_jpeg(payloads):
    out = b"\xff\xd8"
    for payload in payloads:
        out += b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return out + b"\xff\xd9"


def xmp_shard(guid, total, offset, chunk):
    header = mi._XMP_EXT_APP1 + b"\x00" + guid + struct.pack(">II", total, offset)
    return header + chunk


def tiff_with_duplicate_values(entries=40, value_len=2048):
    """构造 entries 个条目，全部指向同一段 value —— 不去重就是 entries 倍内存。"""
    header = b"II" + struct.pack("<H", 42) + struct.pack("<I", 8)
    ifd_size = 2 + 12 * entries + 4
    data_offset = 8 + ifd_size
    value = b"A" * value_len
    out = [header, struct.pack("<H", entries)]
    for _ in range(entries):
        # tag=305 Software, type=2 ASCII
        out.append(struct.pack("<HHI", 305, 2, value_len) + struct.pack("<I", data_offset))
    out.append(struct.pack("<I", 0))          # next IFD
    out.append(value)
    return b"".join(out)


class LsbSizeGuardTest(unittest.TestCase):
    """Pillow 的 load() 必须在尺寸/像素校验之后。"""

    def test_size_is_checked_before_decoding(self):
        calls = {"load": 0}

        class FakeImage:
            size = (10000, 10000)   # 100M 像素，远超 MAX_LSB_PIXELS

            def load(self):
                calls["load"] += 1
                raise AssertionError("校验之前不许解码")

            def close(self):
                pass

        class FakePIL:
            @staticmethod
            def open(_stream):
                return FakeImage()

        original = mi._PILImage
        mi._PILImage = FakePIL
        try:
            notes = []
            result = mi._lsb_open(b"fake", "png", notes)
        finally:
            mi._PILImage = original

        self.assertIsNone(result)
        self.assertEqual(calls["load"], 0, "尺寸超限的图不应该被解码")
        self.assertTrue(any("上限" in note for note in notes))


class DecompressBudgetTest(unittest.TestCase):
    """单块限长挡不住"很多个合法小块"，必须有整图额度。"""

    def test_budget_is_shared_across_chunks(self):
        raw = b"x" * 5000
        packed = zlib.compress(raw)
        notes = []
        budget = {"left": 6000}

        first = mi._zlib_decompress(packed, notes, "块1", budget=budget)
        self.assertEqual(len(first), 5000)
        self.assertEqual(budget["left"], 1000)

        second = mi._zlib_decompress(packed, notes, "块2", budget=budget)
        self.assertEqual(len(second), 1000)

        third = mi._zlib_decompress(packed, notes, "块3", budget=budget)
        self.assertEqual(third, b"")
        self.assertTrue(any("上限" in note for note in notes))

    def test_many_ztxt_chunks_stay_within_budget(self):
        """60 个 4 MB 解压量的 zTXt：以前会驻留 240 MB 并跑十几秒。"""
        payload_text = b"y" * (4 * 1024 * 1024)
        packed = zlib.compress(payload_text)[:4000]   # 截断也无所谓，重点是不爆
        chunks = []
        for index in range(60):
            chunks.append(png_chunk(b"zTXt", b"k%d\x00\x00" % index + packed))
        data = make_png(chunks)

        started = time.time()
        notes = []
        fields = mi._parse_png(data, notes)
        elapsed = time.time() - started
        self.assertLess(elapsed, 5.0, "解压总量没有上限，解析被拖到 %.1f 秒" % elapsed)
        self.assertLess(len(fields), 60)


class ExifGuardTest(unittest.TestCase):
    def test_duplicate_value_offsets_are_decoded_once(self):
        tiff = tiff_with_duplicate_values(entries=40)
        notes = []
        fields = mi._parse_exif(tiff, notes)
        self.assertEqual(len(fields), 1, "同 tag 同偏移的值被重复解码了 %d 次" % len(fields))
        self.assertLessEqual(len(fields[0][1]), mi.MAX_FIELD_CHARS)

    def test_huge_fan_out_is_bounded(self):
        """IFD 指针扇出：400 个指针 × 400 个子 IFD，过去要 20 秒以上。"""
        entries_per_ifd = 200
        capacity = 1 + entries_per_ifd  # 手工排布，避免无限膨胀
        header = b"II" + struct.pack("<H", 42) + struct.pack("<I", 8)
        blocks = []
        offsets = []
        cursor = 8
        for _ in range(capacity):
            offsets.append(cursor)
            cursor += 2 + 12 * entries_per_ifd + 4
        # IFD0：entries_per_ifd 个指针条目，全部指向后续 IFD（越界的不算）
        for index in range(capacity):
            if index == 0:
                entries = []
                for child in offsets[1:]:
                    entries.append(struct.pack("<HHI", 34665, 4, 1) + struct.pack("<I", child))
            else:
                entries = [struct.pack("<HHI", 305, 2, 4) + b"abc\x00"]
            block = struct.pack("<H", len(entries)) + b"".join(entries) + struct.pack("<I", 0)
            blocks.append(block)

        started = time.time()
        notes = []
        mi._parse_exif(header + b"".join(blocks), notes)
        elapsed = time.time() - started
        self.assertLess(elapsed, 5.0, "IFD 扇出没有上限，解析被拖到 %.1f 秒" % elapsed)
        self.assertTrue(any("IFD" in note for note in notes))


class PngFieldGuardTest(unittest.TestCase):
    def test_keyword_is_truncated_to_spec(self):
        big_keyword = b"K" * (4 * 1024 * 1024)
        data = make_png([png_chunk(b"tEXt", big_keyword + b"\x00hello")])
        result = mi.inspect_image(self._write(data))
        keys = [key for key in result["fields"]]
        self.assertTrue(keys)
        self.assertLessEqual(max(len(key) for key in keys), 79 + len("png:text:"))

    def test_notes_are_capped(self):
        chunks = []
        for index in range(300):
            bad = png_chunk(b"tEXt", b"k%d\x00v" % index)
            chunks.append(bad[:-1] + b"\x00")   # 破坏 CRC
        data = make_png(chunks)
        result = mi.inspect_image(self._write(data))
        self.assertLessEqual(len(result["notes"]), mi.MAX_NOTES + 1)

    def test_compressed_xmp_still_produces_evidence(self):
        """压缩 iTXt 里的 XMP：以前 has_metadata=True 但 evidence 是空的。"""
        xmp = (
            b'<x:xmpmeta><rdf:Description>Stable Diffusion XL, steps: 30, '
            b'sampler: Euler a, seed: 12345</rdf:Description></x:xmpmeta>'
        )
        # keyword\0 + comp_flag(1) + comp_method(0) + 空语言标签\0 + 空翻译标签\0 + zlib 数据
        payload = (
            b"XML:com.adobe.xmp\x00" + b"\x01\x00" + b"\x00" + b"\x00" + zlib.compress(xmp)
        )
        data = make_png([png_chunk(b"iTXt", payload)])
        result = mi.inspect_image(self._write(data))
        self.assertTrue(result["has_metadata"])
        self.assertTrue(result["evidence"], "有生成标记却没有证据文本")

    def _write(self, data):
        handle = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        handle.write(data)
        handle.close()
        self.addCleanup(lambda: os.unlink(handle.name))
        return handle.name


class SemanticsTest(unittest.TestCase):
    """has_metadata（有元数据）和 has_ai_markers（有生成痕迹）必须分开。"""

    def _inspect(self, data, suffix=".png"):
        handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
        handle.write(data)
        handle.close()
        self.addCleanup(lambda: os.unlink(handle.name))
        return mi.inspect_image(handle.name)

    def test_artist_only_is_metadata_but_not_ai(self):
        result = self._inspect(make_png_exif(315, b"Someone\x00"))
        self.assertTrue(result["has_metadata"], "Artist 字段没被算成元数据")
        self.assertFalse(result["has_ai_markers"], "普通 Artist 被误判成 AI 痕迹")
        self.assertEqual(result["generation_markers"], [])

    def test_lightroom_is_not_ai(self):
        result = self._inspect(make_png_exif(305, b"Adobe Lightroom Classic 13.0\x00"))
        self.assertTrue(result["has_metadata"])
        self.assertFalse(result["has_ai_markers"], "修图软件被误判成 AI 痕迹")

    def test_stable_diffusion_software_is_ai(self):
        result = self._inspect(make_png_exif(305, b"ComfyUI\x00"))
        self.assertTrue(result["has_ai_markers"])

    def test_truncated_png_is_marked_damaged(self):
        data = mi.PNG_SIG + b"\x00\x00\x00\x0dIHDR" + b"\x00" * 13   # 只有半个头
        result = self._inspect(data)
        self.assertTrue(result["damaged"], "截断的文件没有标记 damaged")

    def test_intact_png_is_not_damaged(self):
        result = self._inspect(make_png([]))
        self.assertFalse(result["damaged"])

    def test_error_result_has_all_keys(self):
        result = mi.inspect_image(os.path.join(tempfile.gettempdir(), "不存在的文件.png"))
        self.assertFalse(result["ok"])
        for key in ("has_metadata", "has_ai_markers", "damaged", "generation_markers"):
            self.assertIn(key, result)


class ExtendedXmpTest(unittest.TestCase):
    """大段 XMP 会被拆成多个 APP1 分片，必须合并后再解析。"""

    def test_shards_are_merged(self):
        text = b"<x:xmpmeta>Stable Diffusion, steps: 30, sampler: Euler a</x:xmpmeta>"
        guid = b"0" * 32
        half = len(text) // 2
        data = make_jpeg([
            xmp_shard(guid, len(text), 0, text[:half]),
            xmp_shard(guid, len(text), half, text[half:]),
        ])
        notes = []
        fields = mi._parse_jpeg(data, notes)
        merged = [value for key, _label, value in fields if key == "jpeg:xmp"]
        self.assertEqual(len(merged), 1, "分片没有被合并成一个 jpeg:xmp 字段")
        self.assertIn("Stable Diffusion", merged[0])

    def test_oversized_total_is_rejected(self):
        guid = b"1" * 32
        data = make_jpeg([xmp_shard(guid, mi.MAX_XMP_TOTAL + 1, 0, b"x")])
        notes = []
        fields = mi._parse_jpeg(data, notes)
        self.assertEqual(fields, [])
        self.assertTrue(any("长度异常" in note for note in notes))


if __name__ == "__main__":
    unittest.main(verbosity=2)
