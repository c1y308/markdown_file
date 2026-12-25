#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
面经文档生成器：按公司读取源稿 JSON，渲染整页 HTML，再走 workbuddy-docx(general-writer) 链路转 .docx。

用法：
    python3 render.py "<源稿 json 路径>" ["<输出 docx 路径>"]
省略输出路径时，按公司名直接落在 E:/MarkdownFile/面经/<公司名>.docx。

单题渲染顺序：考察点 → 关键词 → 完整回答 → 追问预判。

源稿 JSON 结构（同一公司多批次累积，最终仍只有一份 docx）：
{
  "company": "公司名",
  "title": "公司名 嵌入式面经",
  "subtitle": "副标题",
  "docx": "E:/MarkdownFile/面经/公司名_嵌入式面经.docx",   // 可选，命令行参数优先
  "batches": [
    {
      "name": "第一批",            // 批次名，作为一级标题
      "date": "2026-12-13",
      "note": "一面 · 嵌入式软件", // 可选，批次说明
      "questions": [
        {
          "text": "题目原文",
          "topic": "实时性",        // 方向，用于总览表
          "project": "机器人部署",   // 对应项目，用于总览表
          "intent": "考察点一句话",
          "answer": ["段落1", "段落2"],
          "keywords": ["词1", "词2"],
          "followups": ["追问1", "追问2"]
        }
      ]
    }
  ]
}
正文段落支持 **加粗** 与 `等宽`。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

PLUGIN = r"C:\Users\CJ\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-docx\5.13.1-wb.46203104.g61cd03a9.h8967e7355108"
BASE_SCRIPTS = os.path.join(PLUGIN, "experts", "base", "scripts")
GW_SCRIPTS = os.path.join(PLUGIN, "experts", "general-writer", "scripts")
WORKSPACE = r"E:\MarkdownFile"

CN = "一二三四五六七八九十"
MAX_KEYWORDS = 5

# 正文彩色标注：颜色值 → CSS 类名（对应 :root 中的语义变量）
MARK_CLASS = {
    "FF0000": "mk-concept",    # 核心概念名
    "EE0000": "mk-thesis",     # 段落总起论点句
    "C00000": "mk-mechanism",  # 具体机制与结论
}


def cn_num(i: int) -> str:
    """1 -> 一, 12 -> 十二"""
    if i <= 10:
        return CN[i - 1]
    if i < 20:
        return "十" + CN[i - 11]
    return CN[i // 10 - 1] + "十" + (CN[i % 10 - 1] if i % 10 else "")


def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def rich(s: str) -> str:
    """转义后处理 {RRGGBB|文本} 彩色标注、**加粗** 与 `等宽`。"""
    out = esc(s)

    def _mark(m):
        hexv = m.group(1).upper()
        cls = MARK_CLASS.get(hexv)
        body = m.group(2)
        return f'<span class="{cls}">{body}</span>' if cls else body

    out = re.sub(r"\{([0-9A-Fa-f]{6})\|([^{}]*)\}", _mark, out)
    while "**" in out:
        out = out.replace("**", "<strong>", 1)
        if "**" in out:
            out = out.replace("**", "</strong>", 1)
        else:
            out += "</strong>"
    while "`" in out:
        out = out.replace("`", '<span class="mono">', 1)
        if "`" in out:
            out = out.replace("`", "</span>", 1)
        else:
            out += "</span>"
    return out


def kw_bold(s: str) -> str:
    """关键词整词加粗；已自带 <strong> 时不重复包裹。"""
    inner = rich(s)
    if inner.startswith("<strong>") and inner.endswith("</strong>"):
        return inner
    return f"<strong>{inner}</strong>"


CSS = """
:root {
  --fs-cover-title: 28pt;
  --fs-cover-sub: 14pt;
  --fs-h1: 18pt;
  --fs-h2: 14pt;
  --fs-body: 12pt;
  --ff-heading: "SimHei", "黑体", sans-serif;
  --ff-body: "SimSun", "宋体", serif;
  --ff-code: "Consolas", "Courier New", monospace;
  --lh-body: 1.75;
  --lh-heading: 1.4;
  --fw-bold: 700;
  --fw-normal: 400;
  --color-primary: #1F4E79;
  --color-text: #1A1A1A;
  --color-muted: #595959;
  --color-mark-concept: #FF0000;
  --color-mark-thesis: #EE0000;
  --color-mark-mechanism: #C00000;
  --color-border: #D9D9D9;
  --color-bg: #F2F5F9;
  --spacing-paragraph: 0.45em;
  --spacing-section: 1.6em;
  --margin-page: 2.4cm;
  --page-content-width: 15.6cm;
}
body {
  max-width: var(--page-content-width);
  margin-left: auto;
  margin-right: auto;
  font-family: var(--ff-body);
  font-size: var(--fs-body);
  color: var(--color-text);
}
@page {
  margin: var(--margin-page);
  @bottom-center { content: counter(page); }
}
@page cover {
  margin: var(--margin-page);
  @bottom-center { content: none; }
}
section[role="cover"] { page: cover; }

.cover-title {
  font-family: var(--ff-heading); font-size: var(--fs-cover-title);
  font-weight: var(--fw-bold); color: var(--color-primary);
  text-align: center; text-indent: 0; line-height: var(--lh-heading);
  margin: 5.4cm 0 0.8em 0;
}
.cover-sub {
  font-family: var(--ff-body); font-size: var(--fs-cover-sub);
  color: var(--color-text); text-align: center; text-indent: 0;
  line-height: var(--lh-body); margin: 0 0 2.4cm 0;
}
.cover-meta {
  font-family: var(--ff-body); font-size: var(--fs-body);
  color: var(--color-muted); text-align: center; text-indent: 0;
  line-height: 2; margin: 0;
}
.toc-title {
  font-family: var(--ff-heading); font-size: var(--fs-h1);
  font-weight: var(--fw-bold); color: var(--color-primary);
  text-align: left; text-indent: 0; line-height: var(--lh-heading);
  margin: 0 0 1em 0;
}
.toc-list, .toc-list ol, .toc-list ul { list-style: none; }
.toc-list li {
  font-family: var(--ff-body); font-size: var(--fs-body);
  text-align: left; line-height: 1.9;
}
.toc-list a { color: var(--color-text); text-decoration: none; }
h1.chap {
  font-family: var(--ff-heading); font-size: var(--fs-h1);
  font-weight: var(--fw-bold); color: var(--color-primary);
  text-align: left; text-indent: 0; line-height: var(--lh-heading);
  margin: var(--spacing-section) 0 0.6em 0;
}
h2.q {
  font-family: var(--ff-heading); font-size: var(--fs-h2);
  font-weight: var(--fw-bold); color: var(--color-text);
  text-align: left; text-indent: 0; line-height: var(--lh-heading);
  margin: 1.4em 0 0.5em 0;
}
.p-body {
  font-family: var(--ff-body); font-size: var(--fs-body);
  line-height: var(--lh-body); text-align: justify; text-indent: 2em;
  margin: 0 0 var(--spacing-paragraph) 0;
}
.p-kw {
  font-family: var(--ff-body); font-size: var(--fs-body);
  line-height: var(--lh-body); text-align: left; text-indent: 2em;
  margin: 0 0 var(--spacing-paragraph) 0;
}
.p-note {
  font-family: var(--ff-body); font-size: var(--fs-body);
  line-height: var(--lh-body); text-align: left; text-indent: 0;
  margin: 0 0 var(--spacing-paragraph) 0; color: var(--color-muted);
}
.lis {
  font-family: var(--ff-body); font-size: var(--fs-body);
  line-height: var(--lh-body); text-align: left;
}
.mono { font-family: var(--ff-code); font-size: var(--fs-body); }
.mk-concept { color: var(--color-mark-concept); }
.mk-thesis { color: var(--color-mark-thesis); }
.mk-mechanism { color: var(--color-mark-mechanism); }
table.tb { width: 100%; border-collapse: collapse; margin: 0.4em 0 1em 0; }
th.cell, td.cell {
  font-family: var(--ff-body); font-size: var(--fs-body);
  text-align: left; text-indent: 0; line-height: 1.55;
  padding: 0.35em 0.45em; border: 1px solid var(--color-border);
}
thead th.cell {
  font-family: var(--ff-heading); font-weight: var(--fw-bold);
  color: var(--color-primary); background: var(--color-bg);
}
caption.tcap {
  font-family: var(--ff-heading); font-size: var(--fs-body);
  color: var(--color-muted); text-align: left; padding: 0 0 0.3em 0;
}
"""


def build_html(data: dict) -> str:
    company = data.get("company", "")
    title = data.get("title") or f"{company} 嵌入式面经"
    subtitle = data.get("subtitle") or "答题绑定个人项目：RK3588 四足机器人运控部署、RISC-V 操作系统移植"
    batches = data.get("batches", [])

    today = data.get("date", "")
    total_q = sum(len(b.get("questions", [])) for b in batches)

    toc = []
    body = []
    sec = 0

    # 总览
    if total_q:
        sec += 1
        sid = f"section-{sec}"
        toc.append(f'<li><a href="#{sid}">{cn_num(sec)}、题目总览</a></li>')
        head = (f'<h1 class="chap" id="{sid}">{cn_num(sec)}、题目总览</h1>'
                f'<p class="p-body">共 {len(batches)} 批、{total_q} 道题，按批次归档；'
                f'同一家公司的后续批次会并入本文档，新增批次在文末追加，不覆盖已有内容。'
                f'表中可看出每批的考察侧重，面试前按目录直达即可。</p>'
                '<table class="tb"><caption class="tcap">表 1　题目索引</caption><thead><tr>'
                '<th class="cell">批次</th><th class="cell">序号</th><th class="cell">题目</th>'
                '<th class="cell">方向</th><th class="cell">对应项目</th></tr></thead><tbody>')
        rows = []
        for b in batches:
            qs = b.get("questions", [])
            for i, q in enumerate(qs):
                rows.append(
                    f'<tr><td class="cell">{esc(b.get("name", ""))}</td>'
                    f'<td class="cell">Q{i + 1}</td>'
                    f'<td class="cell">{esc(q.get("text", ""))}</td>'
                    f'<td class="cell">{esc(q.get("topic", ""))}</td>'
                    f'<td class="cell">{esc(q.get("project", ""))}</td></tr>')
        body.append(head + "".join(rows) + "</tbody></table>")

    # 批次
    for b in batches:
        sec += 1
        sid = f"section-{sec}"
        bname = b.get("name", "")
        bdate = b.get("date", "")
        heading = f'{bname}' + (f'（{bdate}）' if bdate else "")
        toc.append(f'<li><a href="#{sid}">{cn_num(sec)}、{esc(heading)}</a><ol>')
        body.append(f'<h1 class="chap" id="{sid}">{cn_num(sec)}、{esc(heading)}</h1>')
        if b.get("note"):
            body.append(f'<p class="p-note">{rich(b["note"])}</p>')

        for i, q in enumerate(b.get("questions", [])):
            qid = f"{sid}-{i + 1}"
            short = q.get("text", "")
            toc.append(f'<li><a href="#{qid}">（{cn_num(i + 1)}）{esc(short)}</a></li>')
            body.append(f'<h2 class="q" id="{qid}">（{cn_num(i + 1)}）{esc(short)}</h2>')
            intent = q.get("intent", "")
            if intent:
                body.append(f'<p class="p-note"><strong>考察点：</strong>{rich(intent)}</p>')
            kws_pre = q.get("keywords", [])
            if len(kws_pre) > MAX_KEYWORDS:
                print(f"[warn] 关键词超过 {MAX_KEYWORDS} 个，已截断：{q.get('text', '')[:24]}",
                      file=sys.stderr)
                kws_pre = kws_pre[:MAX_KEYWORDS]
            if kws_pre:
                body.append('<p class="p-kw"><strong>关键词：</strong>'
                            + " / ".join(kw_bold(k) for k in kws_pre) + '</p>')
            for p in q.get("answer", []):
                body.append(f'<p class="p-body">{rich(p)}</p>')
            fus = q.get("followups", [])
            if fus:
                body.append('<p class="p-note"><strong>追问预判：</strong></p><ul>')
                for f in fus:
                    body.append(f'<li class="lis">{rich(f)}</li>')
                body.append('</ul>')
        toc.append('</ol></li>')

    toc_html = ('<section role="cover"><nav class="doc-toc" aria-label="文档目录">'
                '<p class="toc-title">目录</p><ol class="toc-list">'
                + "".join(toc) + '</ol></nav></section>')

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="docx-page-size" content="A4">
<style>{CSS}</style>
</head>
<body>
<section role="cover">
  <p class="cover-title">{esc(title)}</p>
  <p class="cover-sub">{rich(subtitle)}</p>
  <p class="cover-meta">整理日期：{esc(today) if today else "【待填：整理日期】"}</p>
  <p class="cover-meta">共 {len(batches)} 批 · {total_q} 道题</p>
</section>
{toc_html}
<section role="body" data-page-restart="1">
{chr(10).join(body)}
</section>
</body>
</html>
"""


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", **kw)
    return r


def finalize_fields(docx_path: str) -> dict:
    """HTML→docx 引擎不分页，目录页码只能是占位缓存。这里做两件事：
    1) 把域标记置 dirty，Word 打开时重算真实页码；
    2) 清空 PAGEREF 缓存数字，避免预览器显示一个假的“1”。
    """
    stats = {"dirty": 0, "cleared": 0}
    tmp = docx_path + ".tmp"
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in ("word/document.xml", "word/footer1.xml", "word/footer2.xml", "word/footer3.xml"):
                s = data.decode("utf-8")
                orig = s
                s, n_dirty = re.subn(r'(<w:fldChar w:fldCharType="begin") w:fldLock="0" w:dirty="0"',
                                     r'\1 w:fldLock="0" w:dirty="1"', s)
                s, n_clear = re.subn(
                    r'(PAGEREF [^<]*</w:instrText></w:r>'
                    r'<w:r><w:fldChar w:fldCharType="separate"[^>]*/></w:r>'
                    r'<w:r>)<w:t>[^<]*</w:t>',
                    r'\1<w:t xml:space="preserve"></w:t>', s)
                stats["dirty"] += n_dirty
                stats["cleared"] += n_clear
                if s != orig:
                    data = s.encode("utf-8")
            zout.writestr(item, data)
    os.replace(tmp, docx_path)
    return stats


def main():
    if len(sys.argv) < 2:
        print("usage: render.py <source.json> [output.docx]")
        return 2
    src = sys.argv[1]
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)

    docx = sys.argv[2] if len(sys.argv) > 2 else data.get("docx")
    if not docx:
        company_name = (data.get("company") or "").strip() or "未命名公司"
        docx = os.path.join(r"E:\MarkdownFile\面经", company_name + ".docx")

    title = data.get("title") or (data.get("company", "") + " 嵌入式面经")

    r = run([sys.executable, os.path.join(BASE_SCRIPTS, "prepare.py"),
             "--workspace", WORKSPACE, "--title", title, "--user-path", docx])
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 1
    prep = json.loads(r.stdout.strip().splitlines()[-1])
    if not prep.get("success"):
        print(json.dumps(prep, ensure_ascii=False))
        return 1
    work_dir = prep["work_dir"]

    stage2 = os.path.join(work_dir, "stage2")
    os.makedirs(stage2, exist_ok=True)
    with open(os.path.join(stage2, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"doc_type": "other", "title": title,
                   "audience": "本人面试备战与复盘"}, f, ensure_ascii=False)
    with open(os.path.join(stage2, "page.html"), "w", encoding="utf-8") as f:
        f.write(build_html(data))

    r = run([sys.executable, os.path.join(GW_SCRIPTS, "build.py"), "--dir", work_dir])
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 1
    built = json.loads(r.stdout.strip().splitlines()[-1])
    if not built.get("ok"):
        print(json.dumps(built, ensure_ascii=False))
        return 1

    r = run([sys.executable, os.path.join(BASE_SCRIPTS, "deliver.py"),
             "--dir", work_dir, "--output", docx])
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 1
    out = json.loads(r.stdout.strip().splitlines()[-1])
    if not out.get("success"):
        print(json.dumps(out, ensure_ascii=False))
        return 1
    fs = finalize_fields(docx)
    print(json.dumps({"success": out.get("success"),
                      "docx": docx,
                      "work_dir": work_dir,
                      "tables": built.get("tables"),
                      "questions": sum(len(b.get("questions", [])) for b in data.get("batches", [])),
                      "fields_dirty": fs["dirty"],
                      "pageref_cleared": fs["cleared"]},
                     ensure_ascii=False))
    return 0 if out.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
