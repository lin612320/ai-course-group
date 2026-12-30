"""把项目三研究报告与分工说明的 Markdown 转成 PDF：markdown → HTML（中文排版 CSS）→ Edge 无头打印。

沿用项目二 05-工具脚本/md2pdf.py 的版式与内联策略；对体积大于 800 KB 的大尺寸实拍样例网格图，
内联进 HTML 时自动转为高质量 JPEG（quality=88，宽 ≤1600 px），在保持印刷清晰度的同时避免 PDF 膨胀。

用法（在 项目三-植物叶片病害识别 目录下）：
    python 05-工具脚本/md2pdf.py 01-研究报告/G07-P03-研究报告.md 07-提交件/G07-P03-report.pdf
"""
import base64
import io
import pathlib
import re
import subprocess
import sys

import markdown
from PIL import Image

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

CSS = """
@page { size: A4; margin: 20mm 18mm 20mm 18mm; }
body {
  font-family: "SimSun", "宋体", serif;
  font-size: 10.5pt;
  line-height: 1.75;
  color: #111;
  max-width: 100%;
}
h1 {
  font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
  font-size: 18pt;
  text-align: center;
  margin: 0 0 18pt 0;
  page-break-after: avoid;
}
h2 {
  font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
  font-size: 14pt;
  margin: 18pt 0 8pt 0;
  page-break-after: avoid;
}
h3 {
  font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
  font-size: 12pt;
  margin: 14pt 0 6pt 0;
  page-break-after: avoid;
}
h4 {
  font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
  font-size: 11pt;
  margin: 12pt 0 6pt 0;
  page-break-after: avoid;
}
p { margin: 0 0 6pt 0; text-align: left; text-indent: 2em; }
p:has(img) { text-indent: 0; }
p:has(> strong:only-child) { text-indent: 0; margin: 8pt 0 3pt 0; page-break-after: avoid; break-after: avoid; }
blockquote {
  margin: 6pt 0 8pt 0;
  padding: 4pt 10pt;
  border-left: 3px solid #999;
  background: #f9f9f9;
  font-size: 9.8pt;
}
blockquote p { text-indent: 0; margin: 0; }
strong { font-family: "Microsoft YaHei", "微软雅黑", sans-serif; font-weight: normal; }
code {
  font-family: Consolas, "Courier New", monospace;
  font-size: 8.8pt;
  background: #f2f2f2;
  padding: 0 2px;
  border-radius: 2px;
}
pre {
  background: #f7f7f7;
  border-left: 3px solid #bbb;
  padding: 6pt 8pt;
  overflow-x: auto;
  page-break-inside: avoid;
  font-size: 8.5pt;
  line-height: 1.45;
}
pre code { background: none; }
table {
  border-collapse: collapse;
  width: auto;
  max-width: 100%;
  margin: 6pt 0 10pt 0;
  font-size: 8.5pt;
  page-break-inside: avoid;
}
th, td {
  border: 0.75pt solid #888;
  padding: 3pt 4.5pt;
  text-align: left;
  vertical-align: top;
}
th { background: #eeeeee; font-family: "Microsoft YaHei", "微软雅黑", sans-serif; font-weight: normal; }
img { max-width: 100%; max-height: 112mm; display: block; margin: 4pt auto 6pt auto; page-break-inside: avoid; break-before: avoid; break-after: avoid; }
hr { border: none; border-top: 0.75pt solid #bbb; margin: 12pt 0; }
ul, ol { margin: 4pt 0 8pt 0; padding-left: 22pt; }
li { margin-bottom: 3pt; text-align: left; }
a { color: #0645ad; text-decoration: none; }
"""

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
{body}
</body>
</html>
"""


def inline_images(html, base_dir):
    """把 <img src="配图/x.png"> 内联为 base64 data URI；大实拍图转为高质量 JPEG。"""
    def repl(match):
        src = match.group(1)
        if src.startswith(("data:", "http://", "https://")):
            return match.group(0)
        path = (base_dir / src).resolve()
        if not path.exists():
            print("  图片缺失，保持原样：", src)
            return match.group(0)
        raw = path.read_bytes()
        ext = path.suffix.lower().lstrip(".")
        if len(raw) > 800 * 1024 and ext == "png":
            with Image.open(io.BytesIO(raw)) as im:
                im = im.convert("RGB")
                if im.width > 1600:
                    ratio = 1600 / im.width
                    im = im.resize((1600, int(im.height * ratio)), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=88, optimize=True)
                raw = buf.getvalue()
                mime = "image/jpeg"
        else:
            mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
        data = base64.b64encode(raw).decode("ascii")
        print(f"  内联图片 {src}（{len(data) // 1024} KB base64, {mime}）")
        return f'src="data:{mime};base64,{data}"'

    return re.sub(r'src="([^"]+)"', repl, html)


def main():
    if len(sys.argv) < 3:
        raise SystemExit("用法：python md2pdf.py <输入.md> <输出.pdf>")
    src = pathlib.Path(sys.argv[1]).resolve()
    dst = pathlib.Path(sys.argv[2]).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    text = src.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = HTML.format(title=src.stem, css=CSS, body=inline_images(body, src.parent))

    tmp_html = dst.parent / "_md2pdf_tmp.html"
    tmp_pdf = dst.parent / "_md2pdf_tmp.pdf"
    tmp_html.write_text(page, encoding="utf-8")

    for old in (tmp_pdf, dst):
        if old.exists():
            old.unlink()

    result = subprocess.run([
        EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
        f"--print-to-pdf={tmp_pdf}", tmp_html.as_uri(),
    ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    if not tmp_pdf.exists():
        print("Edge 输出：", result.stdout, result.stderr)
        raise SystemExit("PDF 未生成")
    tmp_pdf.replace(dst)
    tmp_html.unlink(missing_ok=True)
    print(f"已生成 {dst}（{dst.stat().st_size / 1024:.0f} KB）")


if __name__ == "__main__":
    main()
