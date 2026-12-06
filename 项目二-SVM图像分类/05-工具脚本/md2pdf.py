"""把研究报告的 markdown 转成 PDF：markdown → HTML（带中文排版 CSS）→ Edge 无头打印。

本机没有 pandoc / LibreOffice / weasyprint，只有 Edge，所以走浏览器打印这条路。
Edge 的 --print-to-pdf 对中文路径不友好，先写到纯英文临时名再改名。

用法（在 svm_project 目录下）：
    python md2pdf.py 报告.md 输出.pdf
"""
import base64
import pathlib
import re
import subprocess
import sys

import markdown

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
strong { font-family: "Microsoft YaHei", "微软雅黑", sans-serif; font-weight: normal; }
code {
  font-family: Consolas, "Courier New", monospace;
  font-size: 9pt;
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
}
pre code { background: none; }
table {
  border-collapse: collapse;
  width: auto;
  max-width: 100%;
  margin: 6pt 0 10pt 0;
  font-size: 9pt;
  page-break-inside: avoid;
}
th, td {
  border: 0.75pt solid #888;
  padding: 3pt 5pt;
  text-align: left;
  vertical-align: top;
}
th { background: #eeeeee; font-family: "Microsoft YaHei", "微软雅黑", sans-serif; font-weight: normal; }
img { max-width: 100%; max-height: 175mm; display: block; margin: 6pt auto; page-break-inside: avoid; break-before: avoid; break-after: avoid; }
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
    """把 <img src="配图/x.png"> 换成 base64 data URI。

    Edge 无头打印时，即使加了 --allow-file-access-from-files，file:// 下的相对
    图片路径仍可能加载失败（表现是 PDF 里出现 14×16 的占位图）。内联进 HTML
    就完全不依赖文件访问权限。
    """
    def repl(match):
        src = match.group(1)
        if src.startswith(("data:", "http://", "https://")):
            return match.group(0)
        path = (base_dir / src).resolve()
        if not path.exists():
            print("  图片缺失，保持原样：", src)
            return match.group(0)
        ext = path.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        print(f"  内联图片 {src}（{len(data) // 1024} KB base64）")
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
