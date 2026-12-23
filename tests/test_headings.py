"""Offline tests using synthetic headings only."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "feishu-paper-reading" / "scripts" / "plan_headings.py"
SPEC = importlib.util.spec_from_file_location("plan_headings", SCRIPT)
headings = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(headings)


def requests(xml, comments=None):
    doc = dict(document_id="example", revision_id=1, content=xml,
               reference_map={"comments": comments or {}})
    return headings.plan(doc)["requests"]


class HeadingTests(unittest.TestCase):
    def test_only_headings_and_reset(self):
        patches = requests(
            '<title id="title">标题</title><h1 id="a">概括</h1><p id="body">正文</p>'
            '<h1 id="b">方法</h1><h2 id="c">结构</h2><h3 id="d">单层</h3>'
            '<h2 id="e">数据</h2><h3 id="f">来源</h3>'
        )
        actual = {r["block_id"]: r["update_text_elements"]["elements"][0]["text_run"]["content"]
                  for r in patches}
        self.assertEqual(actual, dict(a="STEP 0 ：概括", b="STEP 1 ：方法",
                                      c="1.1 结构", d="1.1.1 单层", e="1.2 数据", f="1.2.1 来源"))

    def test_repeat_creates_no_patch(self):
        self.assertEqual(requests(
            '<h1 id="a">STEP 0 ：概括</h1><h1 id="b">STEP 1 ：方法</h1>'
            '<h2 id="c"><span text-color="rgb(46,161,33)">1.1 结构</span></h2>'
            '<h3 id="d"><span text-color="rgb(100,37,208)">1.1.1 单层</span></h3>'
        ), [])

    def test_comment_stays_on_quoted_words(self):
        patches = requests(
            '<h1 id="a">STEP 0 ：概括</h1><h2 id="b"><span comment-refs="ref">问题</span></h2>',
            {"ref": {"data": '<comment block-id="b" comment-id="example-comment"/>'}},
        )
        prefix, words = [e["text_run"] for e in patches[0]["update_text_elements"]["elements"]]
        self.assertNotIn("comment_ids", prefix["text_element_style"])
        self.assertEqual(words["content"], "问题")
        self.assertEqual(words["text_element_style"]["comment_ids"], ["example-comment"])

    def test_unsupported_content_stops_the_plan(self):
        for xml in ('<h1 id="a"><a href="https://example.org/">链接</a></h1>',
                    '<h1 id="a">概括</h1><h3 id="b">缺少上级</h3>'):
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                requests(xml)
