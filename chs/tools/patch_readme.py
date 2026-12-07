"""build_chs/README.md: Chinese notes for the release patches, with the checksums of this build (called by build.py)."""
import datetime, hashlib, os, zlib


def _commit(root):
    """short commit id of the CHS checkout, read from .git without running git ("" if unknown)"""
    try:
        g = os.path.join(root, ".git")
        head = open(os.path.join(g, "HEAD"), encoding="utf-8").read().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            p = os.path.join(g, ref)
            if os.path.exists(p): return open(p, encoding="utf-8").read().strip()[:7]
            for line in open(os.path.join(g, "packed-refs"), encoding="utf-8"):
                if line.strip().endswith(" " + ref): return line.split()[0][:7]
        return head[:7]
    except OSError:
        return ""


def _sums(data):
    return "%08X" % zlib.crc32(data), hashlib.md5(data).hexdigest(), hashlib.sha1(data).hexdigest()


def write(outdir, rom0, built, root):
    crc, md5, sha1 = _sums(rom0)
    commit = _commit(root)
    rows = []
    for rom_path, bps_path, rom, patch in built:
        c, m, _ = _sums(rom)
        kind = "调试版" if rom_path.endswith("-debug.z64") else "普通版"
        rows.append("| `%s` | %s | %.1f MB | `%s` | `%s` |" % (os.path.basename(bps_path), kind, len(patch) / 1048576, c, m))
    text = """# 宝可梦竞技场金银（日版）简体中文汉化补丁

生成日期：%(date)s%(commit)s

## 补丁文件

| 补丁 | 版本 | 大小 | 打补丁后 CRC32 | 打补丁后 MD5 |
|---|---|---|---|---|
%(rows)s

- **普通版**：正常游玩用这个。
- **调试版**：在普通版的基础上恢复了游戏里残留的开发者调试功能（见下文），只用于测试。

两个补丁都要打在**同一个日版原始 ROM** 上，不能叠加使用。

## 需要的原版 ROM

日版《ポケモンスタジアム金銀》（Pocket Monsters Stadium Kin Gin，Japan），64 MB，**.z64 格式（大端字节序）**。

| 项目 | 值 |
|---|---|
| 大小 | %(size)d 字节 |
| CRC32 | `%(crc)s` |
| MD5 | `%(md5)s` |
| SHA-1 | `%(sha1)s` |

如果手上的是 .n64 或 .v64（字节序不同），先用 ROM 转换工具转成 .z64，否则校验值对不上、补丁会被拒绝。
本补丁不包含任何游戏 ROM。

## 为什么是 BPS 而不是 IPS

IPS 格式只能修改 ROM 的前 16 MB，而这个游戏是 64 MB，汉化的改动一直分布到 ROM 末尾，所以只能用 BPS。
BPS 会校验原版 ROM、打完的结果和补丁本身的 CRC32，原版 ROM 不对时会直接拒绝打补丁，不会生成坏 ROM。

## 打补丁的方法

- **Rom Patcher JS**（网页版，任何系统都能用）：https://www.marcrobledo.com/RomPatcher.js/
  选择原版 ROM 和 `.bps` 补丁，点“Apply patch”，保存生成的 ROM。
- **Floating IPS（Flips）**（Windows，也有 Linux/macOS 版）：选“Apply Patch”，先选 `.bps`，再选原版 ROM，最后选保存位置。

打完后可以用上表的 CRC32 / MD5 核对结果。

## 运行

- 模拟器或实机都可以。开发和测试主要在 ares 模拟器上进行，**没有在实机上测试过**。
- **不需要扩展内存（Expansion Pak）**，4 MB 和 8 MB 都能运行。
- 存档格式和原版相同。
- 可以通过 Transfer Pak 连接 GB 的宝可梦卡带：日版原版卡带，以及基于日版的汉化版卡带都可以。
  汉化版 GB 卡带里用“名字 token”存储的中文宝可梦名和人名，会在竞技场里显示成中文，存回卡带时也会还原成 token。

## 调试版的额外功能

- 标题画面“PUSH START”时按住 **L + 十字键上**：打开开发用的场景列表（英文），可以直接进入对战、研究所、宝可梦学院、GB 模拟器等。
- 列表第一项“Debugger”：开发者工具菜单（模型查看器、画面查看器、宝可梦编辑器、GB 存档编辑器、音乐室等）。
- 训练家对战、道馆馆主之城的对战选择（按住 Z）等调试功能。
- 调试菜单和调试工具保持英文。

## 已知问题与未翻译的部分

- 图片里的日文（例如城市地图和大厅的部分标志、杯赛的球等级按钮、图鉴的分布/放大/叫声按钮、状态栏的“ふつう”、问答面板的部分文字等）没有翻译。
- 没有在 N64 实机上测试。
- 研究所的宝可梦交换需要两张卡带，“不记录放弃交换”等交换流程没有在模拟器里完整测试。

## 字体与授权

游戏里的中文字形由以下字体渲染而成，均采用 SIL Open Font License 1.1：

- 思源黑体 CN（Source Han Sans，Adobe）
- ChillReunion（ChillType）
- Fusion Pixel 10px（缝合像素字体，TakWolf；上游字体：方舟像素字体、精品點陣體 9×9、Galmuri）

完整的授权文本在源码仓库的 `chs/fonts/` 目录里。
""" % dict(date=datetime.date.today().isoformat(), commit=("，源码提交 `%s`" % commit) if commit else "",
           rows="\n".join(rows), size=len(rom0), crc=crc, md5=md5, sha1=sha1)
    path = os.path.join(outdir, "README.md")
    open(path, "w", encoding="utf-8").write(text)
    print("wrote %s" % path)
