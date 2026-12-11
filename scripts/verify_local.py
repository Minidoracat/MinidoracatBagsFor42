"""本 repo 專屬檢查（verify_mod.py 第 19 項會跑這個檔）：強化版產生器補 alt 元素的邊界，不用本機遊戲。"""
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_reinforced as gr  # noqa: E402

XML = ("<clothingItem>\n  <m_MaleModel>a</m_MaleModel>\n  <m_FemaleModel>b</m_FemaleModel>\n"
       "  <m_GUID>x</m_GUID>\n{}</clothingItem>")


def alt(src):
    """'exit'（產生器停下），或解析產生結果：clothingItem 底下男、女 alt 元素的值（各一個 tuple）"""
    try:
        out = gr.clothing_xml("n", "p", src, False, {}, set(), alt=("AM", "AF"))[1]
    except SystemExit:
        return "exit"
    root = ET.fromstring(out)
    return tuple(tuple(e.text for e in root.findall(t)) for t in ("m_AltMaleModel", "m_AltFemaleModel"))


OK = (("AM",), ("AF",))


CASES = [(name, XML.format(extra), want) for name, extra, want in [
    ("沒有 alt 元素：補上一組", "", OK),
    ("成對空元素與自閉元素：各換成值", "  <m_AltMaleModel></m_AltMaleModel>\n  <m_AltFemaleModel/>\n", OK),
    ("空元素的開始、結束標籤 > 前有空白：換成值", "  <m_AltMaleModel ></m_AltMaleModel >\n", OK),
    ("註解裡寫了 <![CDATA[：外面的真元素照常換", "  <!-- 說明 <![CDATA[ 的寫法 -->\n  <m_AltMaleModel/>\n", OK),
    ("CDATA 裡寫了 <!--：外面的真元素照常換", "  <m_Notes><![CDATA[ <!-- ]]></m_Notes>\n  <m_AltMaleModel/>\n", OK),
    ("註解只提到名稱：照常換", "  <!-- note: m_AltMaleModelFallback -->\n  <m_AltMaleModel/>\n", OK),
    ("處理指令裡寫了 <!--：外面的真元素照常換", "  <?note <!-- ?>\n  <m_AltMaleModel/>\n", OK),
    ("註解掉的 alt 標籤：停", "  <!-- <m_AltMaleModel/> -->\n", "exit"),
    ("註解掉的 alt 標籤加一個真元素：停", "  <!-- <m_AltMaleModel/> -->\n  <m_AltMaleModel/>\n", "exit"),
    ("CDATA 裡的 alt 標籤：停", "  <m_Notes><![CDATA[<m_AltFemaleModel>x</m_AltFemaleModel>]]></m_Notes>\n", "exit"),
    ("CDATA 裡的空 alt 標籤：停", "  <m_Notes><![CDATA[<m_AltMaleModel/>]]></m_Notes>\n", "exit"),
    ("處理指令裡的 <!-- 接著 CDATA 裡的 alt 標籤：停", "  <?note <!-- ?>\n  <m_Notes><![CDATA[--> <m_AltMaleModel/>]]></m_Notes>\n", "exit"),
    ("子元素裡的 alt 標籤：停", "  <m_Notes><m_AltMaleModel/></m_Notes>\n", "exit"),
    ("alt 元素有值：停", "  <m_AltMaleModel>x</m_AltMaleModel>\n", "exit"),
    ("兩個同名 alt 元素：停", "  <m_AltMaleModel/>\n  <m_AltMaleModel/>\n", "exit"),
]] + [
    ("真的 m_FemaleModel 前面有註解掉的同一行：補在真元素後",
     XML.replace("  <m_MaleModel>", "  <!-- <m_FemaleModel>b</m_FemaleModel> -->\n  <m_MaleModel>").format(""), OK),
    ("根不是 clothingItem：停", XML.replace("clothingItem>", "clothingItems>").format(""), "exit"),
]

# 對照表照代表款 XML 的男女模型配對替代模型：只認 clothingItem 直屬的真元素
MODELS = [
    ("男女模型前有註解掉、男女對調的舊設定：取真元素",
     XML.replace("  <m_MaleModel>", "  <!-- <m_MaleModel>b</m_MaleModel> <m_FemaleModel>a</m_FemaleModel> -->\n  <m_MaleModel>").format(""),
     ("a", "b")),
    ("CDATA 裡有模型標籤：取真元素", XML.format("  <m_Notes><![CDATA[<m_FemaleModel>z</m_FemaleModel>]]></m_Notes>\n"), ("a", "b")),
    ("兩個 m_MaleModel：None", XML.format("  <m_MaleModel>c</m_MaleModel>\n"), None),
    ("模型路徑中間夾子元素：None", XML.replace("<m_MaleModel>a</m_MaleModel>", "<m_MaleModel>a<part/>_v2</m_MaleModel>").format(""), None),
    ("根不是 clothingItem：None", XML.replace("clothingItem>", "clothingItems>").format(""), None),
]

bad = 0
for label, fn, cases in (("alt 元素", alt, CASES), ("男女模型", gr.clothing_models, MODELS)):
    for name, src, want in cases:
        got = fn(src)
        if got == want:
            print(f"  PASS  強化版產生器 {label}：{name}")
        else:
            bad += 1
            print(f"  FAIL  強化版產生器 {label}：{name}（預期 {want}，得到 {got}）")
sys.exit(1 if bad else 0)
