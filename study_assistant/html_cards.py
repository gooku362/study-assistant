from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

from .documents import safe_name


def extract_question_card(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"<question_card>\s*(.*?)\s*</question_card>", text, re.DOTALL | re.IGNORECASE)
    return (match.group(1) if match else text).strip()


def markdownish_to_html(text: str) -> str:
    text = extract_question_card(text)
    lines = text.splitlines()
    parts: list[str] = []
    in_list = False
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            parts.append("<p>" + "<br>".join(html.escape(x) for x in paragraph) + "</p>")
            paragraph = []

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            parts.append("</ul>")
            in_list = False

    for raw in lines:
        line = raw.strip()
        if not line:
            flush_paragraph()
            close_list()
            continue
        title = re.fullmatch(r"【(.+?)】", line)
        if title:
            flush_paragraph()
            close_list()
            parts.append(f"<h2>{html.escape(title.group(1))}</h2>")
            continue
        if re.match(r"^#{1,3}\s+", line):
            flush_paragraph()
            close_list()
            level = min(3, len(line) - len(line.lstrip("#")))
            parts.append(f"<h{level}>{html.escape(line.lstrip('#').strip())}</h{level}>")
            continue
        if re.match(r"^[-*]\s+", line):
            flush_paragraph()
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{html.escape(re.sub(r'^[-*]\\s+', '', line))}</li>")
            continue
        if re.match(r"^\d+[.、]\s+", line):
            flush_paragraph()
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{html.escape(re.sub(r'^\\d+[.、]\\s+', '', line))}</li>")
            continue
        close_list()
        paragraph.append(line)
    flush_paragraph()
    close_list()
    body = "\n".join(parts)
    # Re-open escaped LaTeX delimiters so MathJax can render them.
    body = body.replace("\\(", "\\(").replace("\\)", "\\)")
    body = body.replace("\\[", "\\[").replace("\\]", "\\]")
    body = body.replace("&amp;", "&")
    return body


def write_question_card_html(
    target_folder: Path,
    filename_stem: str,
    title: str,
    ai_body: str,
    metadata: dict[str, object] | None = None,
) -> Path:
    target_folder.mkdir(parents=True, exist_ok=True)
    html_path = target_folder / f"{safe_name(filename_stem)}.html"
    meta = metadata or {}
    meta_rows = "\n".join(
        f"<span><b>{html.escape(str(k))}</b>: {html.escape(str(v))}</span>"
        for k, v in meta.items()
        if v not in (None, "")
    )
    body = markdownish_to_html(ai_body)
    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <script>
    window.MathJax = {{
      tex: {{
        inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
        displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']]
      }},
      svg: {{ fontCache: 'global' }}
    }};
  </script>
  <script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f5f5f7;
      --card: #ffffff;
      --ink: #1d1d1f;
      --muted: #6e6e73;
      --blue: #007aff;
      --line: #e5e5ea;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei UI", sans-serif;
      line-height: 1.72;
    }}
    main {{
      max-width: 920px;
      margin: 36px auto;
      padding: 0 20px 48px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 16px;
      box-shadow: 0 18px 45px rgba(0,0,0,.07);
      overflow: hidden;
    }}
    header {{
      padding: 28px 32px 18px;
      border-bottom: 1px solid var(--line);
    }}
    h1 {{
      margin: 0 0 12px;
      font-size: 28px;
      letter-spacing: 0;
    }}
    .meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px 14px;
      color: var(--muted);
      font-size: 14px;
    }}
    article {{ padding: 28px 32px 34px; }}
    h2 {{
      margin: 28px 0 10px;
      color: var(--blue);
      font-size: 20px;
    }}
    h2:first-child {{ margin-top: 0; }}
    p {{ margin: 12px 0; }}
    ul {{ padding-left: 22px; margin: 10px 0 16px; }}
    li {{ margin: 6px 0; }}
    mjx-container {{
      overflow-x: auto;
      overflow-y: hidden;
      max-width: 100%;
      padding: 2px 0;
    }}
    .footer {{
      color: var(--muted);
      font-size: 13px;
      padding: 0 32px 24px;
    }}
  </style>
</head>
<body>
<main>
  <section class="card">
    <header>
      <h1>{html.escape(title)}</h1>
      <div class="meta">{meta_rows}</div>
    </header>
    <article>{body}</article>
    <div class="footer">生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}</div>
  </section>
</main>
</body>
</html>
"""
    html_path.write_text(doc, encoding="utf-8")
    return html_path

