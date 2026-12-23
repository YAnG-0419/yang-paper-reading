"""Prepare, but never send, a Feishu batch_update for plain paper-note headings."""
import argparse
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

# The default text color is unset. The other two are native Feishu colors.
COLORS = {1: (None, None), 2: (4, "rgb(46,161,33)"), 3: (6, "rgb(100,37,208)")}
STEP = re.compile(r"^STEP\s*(\d+)(\s*[：:]\s*|\s+)", re.IGNORECASE)
NUMBER = re.compile(r"^\d+(?:\.\d+)+[ \u3000]+")


def read_segments(node):
    """Accept plain runs with optional color or one comment reference per run."""
    segments = []
    if node.text:
        segments.append((node.text, None, None))
    for child in node:
        if (child.tag != "span" or len(child) or
                set(child.attrib) - {"comment-refs", "text-color"}):
            raise ValueError(f"{node.get('id')} 包含链接、公式或其他富文本，需要单独保留样式")
        segments.append((child.text or "", child.get("text-color"), child.get("comment-refs")))
        if child.tail:
            segments.append((child.tail, None, None))
    return segments


def run(content, color, comment_id=None):
    style = {}
    if color is not None:
        style["text_color"] = color
    if comment_id:
        style["comment_ids"] = [comment_id]
    value = {"content": content}
    if style:
        value["text_element_style"] = style
    return {"text_run": value}


def plan(doc):
    if not doc.get("document_id") or not doc.get("revision_id"):
        raise ValueError("需要含文档 ID 和版本号的完整快照")
    root = ET.fromstring("<doc>" + doc["content"] + "</doc>")
    comments = (doc.get("reference_map") or {}).get("comments") or {}
    counters = [-1, 0, 0]
    requests = []
    for n in root:
        if not re.fullmatch(r"h[1-3]", n.tag):
            continue
        block = n.get("id")
        if not block or set(n.attrib) - {"id"}:
            raise ValueError("遇到缺少 ID 或有特殊属性的标题，请核对原始块")
        level = int(n.tag[1])
        parts = read_segments(n)
        text = "".join(p[0] for p in parts)
        if level == 1:
            counters = [counters[0] + 1, 0, 0]
            m = STEP.match(text)
            sep = m.group(2) if m else " ："
            prefix = f"STEP {counters[0]}{sep}"
        else:
            if counters[0] < 0 or (level == 3 and counters[1] == 0):
                raise ValueError(f"标题层级跳跃，请检查 {text}")
            counters[level-1] += 1
            if level == 2:
                counters[2] = 0
            m = NUMBER.match(text)
            prefix = ".".join(str(v) for v in counters[:level]) + " "
        trim = m.end() if m else 0
        core = text[trim:]
        if not core.strip():
            raise ValueError(f"标题正文为空 {block}")
        color, css = COLORS[level]
        if text == prefix + core and all(style == css for s, style, ref in parts if s):
            continue
        if any(ref for s, style, ref in parts):
            elements = [run(prefix, color)]
            for s, _, ref in parts:
                if trim and ref:
                    raise ValueError(f"{block} 旧编号位于评论选区，需要单独处理")
                remainder = s[trim:]
                trim = max(0, trim - len(s))
                if not remainder:
                    continue
                cid = None
                if ref:
                    c = ET.fromstring(comments[ref]["data"])
                    if c.get("block-id") != block or not c.get("comment-id"):
                        raise ValueError(f"{block} 的评论信息不完整")
                    cid = c.get("comment-id")
                elements.append(run(remainder, color, cid))
        else:
            elements = [run(prefix + core, color)]
        requests.append({"block_id": block, "update_text_elements": {"elements": elements}})
    return {"requests": requests}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="lark-cli docs +fetch --detail full 的完整 JSON")
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    if not snapshot.get("ok") or snapshot.get("data", {}).get("has_more"):
        parser.error("请先读取完整文档")
    doc = snapshot["data"]["document"]
    patch = plan(doc)
    print(f"revision {doc['revision_id']} · {len(patch['requests'])} 处标题变更", file=sys.stderr)
    print(json.dumps(patch, ensure_ascii=False, indent=2))
