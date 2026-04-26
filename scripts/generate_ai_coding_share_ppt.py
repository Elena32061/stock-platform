from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


OUT_DIR = Path("artifacts")
OUT_FILE = OUT_DIR / "ai-coding-tools-didi-share-2026-04-25.pptx"
FONT_CN = "Microsoft YaHei"
FONT_EN = "Aptos"

BG = RGBColor(247, 245, 242)
CARD = RGBColor(255, 255, 255)
TEXT = RGBColor(24, 24, 27)
MUTED = RGBColor(99, 102, 110)
ORANGE = RGBColor(255, 106, 0)
ORANGE_LIGHT = RGBColor(255, 241, 232)
BLUE = RGBColor(11, 87, 208)
BLUE_LIGHT = RGBColor(232, 240, 254)
GREEN = RGBColor(22, 163, 74)
GREEN_LIGHT = RGBColor(236, 253, 245)
LINE = RGBColor(229, 231, 235)


def set_bg(slide, color=BG):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def add_shape(slide, left, top, width, height, fill, line=None, radius=True):
    shape = slide.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if radius else MSO_AUTO_SHAPE_TYPE.RECTANGLE,
        left,
        top,
        width,
        height,
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line or fill
    return shape


def add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text="",
    size=20,
    color=TEXT,
    bold=False,
    align=PP_ALIGN.LEFT,
    font=FONT_CN,
    margin=0.12,
):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(margin * 0.75)
    tf.margin_bottom = Inches(margin * 0.75)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_multi_text(slide, left, top, width, height, lines):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.14)
    tf.margin_right = Inches(0.14)
    tf.margin_top = Inches(0.10)
    tf.margin_bottom = Inches(0.08)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    first = True
    for item in lines:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.alignment = item.get("align", PP_ALIGN.LEFT)
        run = p.add_run()
        run.text = item["text"]
        run.font.name = item.get("font", FONT_CN)
        run.font.size = Pt(item.get("size", 18))
        run.font.bold = item.get("bold", False)
        run.font.color.rgb = item.get("color", TEXT)
        p.space_after = Pt(item.get("space_after", 4))
    return box


def add_title(slide, section, title, subtitle=None):
    add_shape(slide, Inches(0.45), Inches(0.42), Inches(0.14), Inches(0.75), ORANGE, ORANGE, radius=False)
    add_textbox(slide, Inches(0.72), Inches(0.40), Inches(3.5), Inches(0.30), section, 11, ORANGE, True, font=FONT_EN, margin=0.0)
    add_textbox(slide, Inches(0.72), Inches(0.68), Inches(8.9), Inches(0.62), title, 25, TEXT, True, margin=0.0)
    if subtitle:
        add_textbox(slide, Inches(0.72), Inches(1.20), Inches(9.8), Inches(0.42), subtitle, 11, MUTED, margin=0.0)
    slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Inches(0.72),
        Inches(1.58),
        Inches(12.55),
        Inches(1.58),
    ).line.color.rgb = LINE


def add_footer(slide, text="内部分享讨论稿 | 2026-04-25"):
    add_textbox(slide, Inches(0.72), Inches(7.05), Inches(6.0), Inches(0.22), text, 9, MUTED, margin=0.0)


def card_title(slide, left, top, width, height, title, accent=ORANGE, body=None):
    add_shape(slide, left, top, width, height, CARD, LINE)
    add_shape(slide, left, top, Inches(0.10), height, accent, accent, radius=False)
    add_textbox(slide, left + Inches(0.18), top + Inches(0.12), width - Inches(0.24), Inches(0.30), title, 16, TEXT, True, margin=0.0)
    if body:
        add_textbox(slide, left + Inches(0.18), top + Inches(0.48), width - Inches(0.28), height - Inches(0.56), body, 11, MUTED, margin=0.0)


def add_bullets(slide, left, top, width, height, bullets, size=15, color=TEXT):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    first = True
    for bullet in bullets:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.text = f"• {bullet}"
        p.level = 0
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(7)
        p.space_before = Pt(0)
        for run in p.runs:
            run.font.name = FONT_CN
            run.font.size = Pt(size)
            run.font.color.rgb = color
    return box


def add_rank_list(slide, left, top, width, height, items, accent=ORANGE):
    row_h = height / len(items)
    for idx, item in enumerate(items):
        y = top + row_h * idx
        add_shape(slide, left, y, width, row_h - Inches(0.06), CARD, LINE)
        badge = add_shape(slide, left + Inches(0.12), y + Inches(0.10), Inches(0.42), Inches(0.42), accent, accent)
        badge.text_frame.text = str(idx + 1)
        badge.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        for run in badge.text_frame.paragraphs[0].runs:
            run.font.name = FONT_EN
            run.font.size = Pt(16)
            run.font.bold = True
            run.font.color.rgb = CARD
        add_textbox(slide, left + Inches(0.62), y + Inches(0.08), Inches(2.0), Inches(0.28), item["name"], 16, TEXT, True, margin=0.0)
        add_textbox(slide, left + Inches(0.62), y + Inches(0.34), width - Inches(0.74), Inches(0.34), item["reason"], 10.5, MUTED, margin=0.0)


def add_simple_table(slide, left, top, width, height, headers, rows, header_fill=TEXT):
    table = slide.shapes.add_table(len(rows) + 1, len(headers), left, top, width, height).table
    col_width = width // len(headers)
    for i in range(len(headers)):
        table.columns[i].width = col_width
    for i, head in enumerate(headers):
        cell = table.cell(0, i)
        cell.text = head
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_fill
        cell.text_frame.word_wrap = True
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
            for run in p.runs:
                run.font.name = FONT_CN
                run.font.size = Pt(10)
                run.font.bold = True
                run.font.color.rgb = CARD
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD if r % 2 else BG
            cell.text_frame.word_wrap = True
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if c else PP_ALIGN.CENTER
                for run in p.runs:
                    run.font.name = FONT_CN
                    run.font.size = Pt(9.5)
                    run.font.color.rgb = TEXT if c < 2 else MUTED
    return table


def add_world_badge(slide, left, top, title, body, fill):
    add_shape(slide, left, top, Inches(2.8), Inches(1.05), fill, fill)
    add_textbox(slide, left + Inches(0.16), top + Inches(0.12), Inches(2.45), Inches(0.24), title, 15, CARD, True, margin=0.0)
    add_textbox(slide, left + Inches(0.16), top + Inches(0.42), Inches(2.45), Inches(0.42), body, 11, CARD, margin=0.0)


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank = prs.slide_layouts[6]

    # 1. Cover
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_shape(slide, Inches(0.65), Inches(0.75), Inches(5.9), Inches(5.9), CARD, LINE)
    add_shape(slide, Inches(6.1), Inches(0.0), Inches(7.3), Inches(7.5), ORANGE_LIGHT, ORANGE_LIGHT, radius=False)
    add_shape(slide, Inches(7.15), Inches(1.10), Inches(4.95), Inches(1.0), ORANGE, ORANGE)
    add_textbox(slide, Inches(7.45), Inches(1.38), Inches(4.2), Inches(0.30), "给滴滴同事的内部分享", 16, CARD, True, margin=0.0)
    add_multi_text(
        slide,
        Inches(1.05),
        Inches(1.15),
        Inches(4.8),
        Inches(2.6),
        [
            {"text": "AI Coding 工具", "size": 28, "bold": True},
            {"text": "全景、排行与使用建议", "size": 28, "bold": True, "space_after": 10},
            {"text": "国内 / 国外产品对比", "size": 14, "color": MUTED},
            {"text": "功能拆解、典型场景、企业落地", "size": 14, "color": MUTED},
        ],
    )
    card_title(slide, Inches(1.05), Inches(4.10), Inches(4.8), Inches(1.05), "本次分享回答 3 个问题", ORANGE)
    add_bullets(slide, Inches(1.20), Inches(4.55), Inches(4.4), Inches(0.55), [
        "哪些 AI Coding 工具值得重点关注？",
        "国内外产品差别在哪？",
        "团队应该怎么安全、有效地用起来？",
    ], size=14)
    add_shape(slide, Inches(7.15), Inches(2.45), Inches(4.95), Inches(3.45), CARD, RGBColor(255, 213, 184))
    add_textbox(slide, Inches(7.45), Inches(2.75), Inches(4.25), Inches(0.36), "这套 PPT 的定位", 18, TEXT, True, margin=0.0)
    add_bullets(slide, Inches(7.45), Inches(3.18), Inches(4.25), Inches(2.0), [
        "不是“工具大杂烩”，而是研发工作流视角",
        "排行是基于 2026-04-25 官方信息的综合判断",
        "面向企业研发，优先关注成熟度、治理、安全、落地性",
    ], size=14)
    add_textbox(slide, Inches(7.45), Inches(5.65), Inches(3.5), Inches(0.24), "分享时间建议：25-30 分钟", 12, MUTED, margin=0.0)
    add_footer(slide)

    # 2. Why now
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "WHY NOW", "为什么现在必须关注 AI Coding", "从补全工具，演进为能读代码、改代码、跑命令、提 PR 的开发代理")
    add_world_badge(slide, Inches(0.82), Inches(1.95), "76%", "Stack Overflow 2024：开发者“正在用或计划用”AI 工具", ORANGE)
    add_world_badge(slide, Inches(3.85), Inches(1.95), "81%", "开发者认为最大收益是生产力提升", BLUE)
    add_world_badge(slide, Inches(6.88), Inches(1.95), "82%", "当前最常见场景仍是“写代码”", GREEN)
    card_title(slide, Inches(0.82), Inches(3.35), Inches(3.9), Inches(2.6), "对团队的真实影响", ORANGE)
    add_bullets(slide, Inches(1.00), Inches(3.78), Inches(3.5), Inches(1.9), [
        "代码理解成本下降，老代码接手更快",
        "需求到原型的时间被压缩",
        "测试、文档、重构这种“没人爱做”的工作更容易推进",
    ], size=14)
    card_title(slide, Inches(4.82), Inches(3.35), Inches(3.7), Inches(2.6), "工具边界已经变化", BLUE)
    add_bullets(slide, Inches(5.00), Inches(3.78), Inches(3.3), Inches(1.9), [
        "过去：代码补全 + 问答",
        "现在：多文件编辑 + 终端执行 + 审查 + 云端异步代理",
        "下一步：和知识库、工单、CI/CD、设计稿深度打通",
    ], size=14)
    card_title(slide, Inches(8.62), Inches(3.35), Inches(3.9), Inches(2.6), "对企业意味着什么", GREEN)
    add_bullets(slide, Inches(8.80), Inches(3.78), Inches(3.5), Inches(1.9), [
        "重点不只是“买哪个工具”",
        "更关键的是数据边界、权限模型、团队规则和复用资产",
        "真正的差距会体现在工作流，而不是模型名字",
    ], size=14)
    add_footer(slide)

    # 3. What is AI Coding
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "DEFINITION", "AI Coding 到底是什么", "建议统一为 4 层能力模型，避免把所有产品都当成“代码补全工具”")
    stages = [
        ("1. 补全", "根据当前文件上下文生成行级或函数级代码", ORANGE_LIGHT, ORANGE),
        ("2. 问答", "解释代码、生成测试、修 Bug、提供方案", BLUE_LIGHT, BLUE),
        ("3. Agent", "自主拆任务、多文件修改、跑命令、修回归", GREEN_LIGHT, GREEN),
        ("4. 工作流", "接 IDE、终端、浏览器、PR、知识库、MCP", RGBColor(245, 243, 255), RGBColor(109, 40, 217)),
    ]
    x = 0.9
    for idx, (title, body, fill, accent) in enumerate(stages):
        add_shape(slide, Inches(x), Inches(2.1), Inches(2.9), Inches(2.6), fill, fill)
        badge = add_shape(slide, Inches(x + 0.20), Inches(2.22), Inches(0.48), Inches(0.48), accent, accent)
        badge.text_frame.text = str(idx + 1)
        badge.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        for run in badge.text_frame.paragraphs[0].runs:
            run.font.name = FONT_EN
            run.font.size = Pt(16)
            run.font.bold = True
            run.font.color.rgb = CARD
        add_textbox(slide, Inches(x + 0.82), Inches(2.25), Inches(1.8), Inches(0.26), title, 18, TEXT, True, margin=0.0)
        add_textbox(slide, Inches(x + 0.20), Inches(2.90), Inches(2.5), Inches(1.1), body, 14, MUTED, margin=0.0)
        if idx < len(stages) - 1:
            slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(x + 2.95),
                Inches(3.38),
                Inches(x + 3.24),
                Inches(3.38),
            ).line.color.rgb = accent
        x += 3.05
    add_shape(slide, Inches(1.0), Inches(5.25), Inches(11.3), Inches(1.0), CARD, LINE)
    add_textbox(slide, Inches(1.25), Inches(5.53), Inches(10.8), Inches(0.25), "一句话定义：AI Coding 工具 = 具备代码理解、修改、执行和协作能力的研发代理，而不只是聊天机器人。", 18, TEXT, True, margin=0.0)
    add_footer(slide)

    # 4. Market map
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "LANDSCAPE", "全球 AI Coding 工具格局", "按“上下文深度 × 执行自治度”看市场，更容易理解谁适合企业研发、谁适合个人提效")
    add_shape(slide, Inches(1.0), Inches(2.0), Inches(10.6), Inches(4.35), CARD, LINE)
    slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(2.0), Inches(5.75), Inches(10.9), Inches(5.75)).line.color.rgb = LINE
    slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(2.0), Inches(5.75), Inches(2.0), Inches(2.25)).line.color.rgb = LINE
    add_textbox(slide, Inches(10.85), Inches(5.80), Inches(1.4), Inches(0.22), "上下文深度", 10, MUTED, margin=0.0)
    add_textbox(slide, Inches(1.02), Inches(2.02), Inches(0.9), Inches(0.22), "执行自治度", 10, MUTED, margin=0.0)
    quadrants = [
        (Inches(2.3), Inches(2.45), "低自治 / 低上下文\n轻量补全与问答", ORANGE_LIGHT),
        (Inches(7.0), Inches(2.45), "低自治 / 高上下文\n强代码库理解", BLUE_LIGHT),
        (Inches(2.3), Inches(4.20), "高自治 / 低上下文\n偏任务执行", GREEN_LIGHT),
        (Inches(7.0), Inches(4.20), "高自治 / 高上下文\nAgentic IDE / Cloud Agent", RGBColor(245, 243, 255)),
    ]
    for left, top, text, fill in quadrants:
        add_shape(slide, left, top, Inches(3.2), Inches(1.2), fill, fill)
        add_textbox(slide, left + Inches(0.18), top + Inches(0.20), Inches(2.8), Inches(0.7), text, 16, TEXT, True, margin=0.0)
    add_textbox(slide, Inches(2.55), Inches(3.05), Inches(2.65), Inches(0.30), "CodeGeeX / 早期插件类工具", 12, TEXT, True, margin=0.0)
    add_textbox(slide, Inches(7.25), Inches(3.05), Inches(3.15), Inches(0.35), "GitHub Copilot / Gemini Code Assist", 12, TEXT, True, margin=0.0)
    add_textbox(slide, Inches(2.55), Inches(4.82), Inches(2.75), Inches(0.35), "Claude Code / CLI Agent", 12, TEXT, True, margin=0.0)
    add_textbox(slide, Inches(7.25), Inches(4.82), Inches(3.25), Inches(0.35), "Cursor / Windsurf / Lingma / CodeBuddy / Trae", 12, TEXT, True, margin=0.0)
    add_footer(slide)

    # 5. International ranking
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "RANKING | GLOBAL", "国外 AI Coding 工具综合排行", "口径：面向企业研发分享，按产品成熟度、Agent 能力、治理能力、生态集成做综合判断")
    add_rank_list(
        slide,
        Inches(0.85),
        Inches(2.0),
        Inches(5.1),
        Inches(4.4),
        [
            {"name": "GitHub Copilot", "reason": "最均衡：IDE + GitHub + CLI + Cloud Agent + 企业治理，适合大团队标准化。"},
            {"name": "Cursor", "reason": "AI-native IDE 体验极强，多文件编辑和 Background Agent 很成熟，适合高频开发者。"},
            {"name": "Claude Code", "reason": "终端 Agent 能力强，MCP / Hooks / Memory 完整，适合平台、后端、复杂工程任务。"},
            {"name": "Windsurf", "reason": "Cascade 的“Flow”体验完整，浏览器、预览、规则、记忆、多任务协作都很强。"},
            {"name": "Gemini Code Assist", "reason": "Google Cloud 场景和合规能力强，带源码引用和企业版私有代码定制。"},
        ],
        accent=ORANGE,
    )
    card_title(slide, Inches(6.2), Inches(2.0), Inches(6.1), Inches(1.15), "为什么 GitHub Copilot 仍排第一", ORANGE)
    add_bullets(slide, Inches(6.42), Inches(2.42), Inches(5.7), Inches(0.6), [
        "企业治理最好理解：策略、审计、GitHub 原生工作流、云端代理都较成熟",
    ], size=13)
    card_title(slide, Inches(6.2), Inches(3.3), Inches(2.8), Inches(2.55), "适合先试用", BLUE)
    add_bullets(slide, Inches(6.38), Inches(3.73), Inches(2.4), Inches(1.7), [
        "Copilot",
        "Cursor",
        "Claude Code",
    ], size=15)
    card_title(slide, Inches(9.15), Inches(3.3), Inches(3.15), Inches(2.55), "最强单点能力", GREEN)
    add_bullets(slide, Inches(9.33), Inches(3.73), Inches(2.8), Inches(1.7), [
        "Copilot: GitHub 生态与治理",
        "Cursor: IDE 代理体验",
        "Claude Code: 终端自动化",
        "Windsurf: Flow + 预览",
    ], size=13)
    add_footer(slide)

    # 6. Domestic ranking
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "RANKING | CN", "国内 AI Coding 工具综合排行", "口径：更看重中文体验、企业版能力、私有化/专属部署、与本土工作流的适配度")
    add_rank_list(
        slide,
        Inches(0.85),
        Inches(2.0),
        Inches(5.1),
        Inches(4.4),
        [
            {"name": "通义灵码", "reason": "综合最稳：代码生成、问答、多文件修改、编程智能体、企业知识库和专属版都成熟。"},
            {"name": "腾讯云 CodeBuddy", "reason": "企业能力很完整：Agents、Subagents、MCP、企业版、专享版、私有化都有。"},
            {"name": "TRAE", "reason": "AI-first IDE / SOLO 进展快，偏个人与创新团队体验强，适合高自主研发场景。"},
            {"name": "文心快码", "reason": "Agent、Memory、Subagents、自定义智能体比较完整，中文交互和模型选择友好。"},
            {"name": "CodeGeeX", "reason": "插件形态成熟，代码补全/问答/单测/翻译/企业知识库/微调能力齐全。"},
        ],
        accent=BLUE,
    )
    card_title(slide, Inches(6.2), Inches(2.0), Inches(6.1), Inches(1.2), "为什么灵码排第一", BLUE)
    add_bullets(slide, Inches(6.42), Inches(2.44), Inches(5.7), Inches(0.7), [
        "从“助手”到“智能体”演进清晰，插件、IDE、企业版、知识库与部署形态最均衡",
    ], size=13)
    card_title(slide, Inches(6.2), Inches(3.4), Inches(2.95), Inches(2.45), "个人效率首选", ORANGE)
    add_bullets(slide, Inches(6.38), Inches(3.83), Inches(2.5), Inches(1.5), [
        "TRAE",
        "通义灵码",
        "文心快码",
    ], size=15)
    card_title(slide, Inches(9.3), Inches(3.4), Inches(3.0), Inches(2.45), "企业落地优先", GREEN)
    add_bullets(slide, Inches(9.48), Inches(3.83), Inches(2.65), Inches(1.5), [
        "通义灵码",
        "CodeBuddy",
        "文心快码",
    ], size=15)
    add_footer(slide)

    # 7. Comparison table
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "COMPARE", "国内外工具差异，不在“会不会写代码”", "真正差异主要出在生态、治理、本地化和组织落地方式")
    add_simple_table(
        slide,
        Inches(0.75),
        Inches(1.95),
        Inches(11.9),
        Inches(4.95),
        ["维度", "国外代表", "国内代表", "对滴滴同事的启发"],
        [
            ["产品形态", "IDE + GitHub + CLI + Cloud Agent", "插件 + IDE + 企业版 + 私有化", "国内更容易进企业，国外更容易形成统一开发面"],
            ["核心强项", "Agent 深度、生态成熟、模型选择多", "中文体验、成本、企业交付、云生态集成", "选型不能只看 demo，要看组织适配"],
            ["治理与安全", "策略、审计、GitHub 原生治理更成熟", "专享版 / 专属版 / 私有化更常见", "高敏感仓库优先看部署形态和权限控制"],
            ["上下文能力", "MCP、Memory、Rules、远程 Agent 更普遍", "知识库、企业代码库增强、业务文档增强更常见", "平台团队应关注“接公司系统”的能力"],
            ["适合人群", "高频工程师、平台研发、国际化团队", "中文团队、业务研发、企业采购场景", "多数团队会走“混合工具栈”"],
            ["主要短板", "价格、数据顾虑、海外服务依赖", "极限 Agent 体验和国际生态仍有差距", "不要幻想一把梭，按仓库和团队分层更现实"],
        ],
    )
    add_footer(slide)

    # 8. Capability matrix
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "CAPABILITIES", "功能全景图：该看哪些能力，而不是只看模型", "分享时建议把工具能力拆成 8 个功能层，帮助团队更理性地比较产品")
    add_simple_table(
        slide,
        Inches(0.65),
        Inches(2.0),
        Inches(12.0),
        Inches(4.85),
        ["工具", "代码补全", "多文件修改", "终端/命令", "PR/Review", "MCP/扩展", "Memory/Rules", "企业治理"],
        [
            ["GitHub Copilot", "强", "强", "强", "强", "强", "中", "强"],
            ["Cursor", "强", "强", "强", "中", "强", "中", "中"],
            ["Claude Code", "中", "强", "强", "中", "强", "强", "中"],
            ["Windsurf", "强", "强", "强", "中", "强", "强", "中"],
            ["Gemini Code Assist", "强", "中", "中", "弱", "强", "中", "强"],
            ["通义灵码", "强", "强", "强", "中", "中", "中", "强"],
            ["CodeBuddy", "强", "强", "强", "中", "强", "中", "强"],
            ["文心快码", "强", "强", "中", "中", "中", "强", "中"],
        ],
    )
    add_textbox(slide, Inches(0.82), Inches(6.95), Inches(11.6), Inches(0.22), "判断逻辑：如果团队目标是“写得更快”，看补全；如果目标是“一个需求从计划到提交”，重点看 Agent、命令执行、PR 和企业治理。", 10, MUTED, margin=0.0)

    # 9. Scenarios
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "SCENARIOS", "最值得优先推广的 5 个使用场景", "不是所有场景都要上 AI。优先挑“上下文明确、价值清楚、复用高”的任务")
    scenario_cards = [
        ("读老代码", "让工具先产出架构图、调用链、关键文件与风险点。", ORANGE),
        ("小功能开发", "让 AI 先写实现计划和 Todo，再限定改动范围。", BLUE),
        ("Bug 修复", "给复现步骤、日志和期望结果，要求先找根因再修复。", GREEN),
        ("单测补齐", "按模块批量生成测试、自动跑编译和修复错误。", RGBColor(109, 40, 217)),
        ("批量重构", "接口迁移、命名统一、升级 SDK、生成变更说明。", RGBColor(190, 24, 93)),
    ]
    for idx, (title, body, accent) in enumerate(scenario_cards):
        row = idx // 3
        col = idx % 3
        left = Inches(0.85 + col * 4.1)
        top = Inches(2.0 + row * 2.05)
        width = Inches(3.55 if row == 0 else (3.55 if idx < 4 else 3.55))
        add_shape(slide, left, top, width, Inches(1.72), CARD, LINE)
        add_shape(slide, left, top, Inches(0.12), Inches(1.72), accent, accent, radius=False)
        add_textbox(slide, left + Inches(0.20), top + Inches(0.18), Inches(2.9), Inches(0.28), title, 17, TEXT, True, margin=0.0)
        add_textbox(slide, left + Inches(0.20), top + Inches(0.56), width - Inches(0.32), Inches(0.82), body, 12.5, MUTED, margin=0.0)
    add_shape(slide, Inches(0.85), Inches(5.95), Inches(11.65), Inches(0.65), ORANGE_LIGHT, ORANGE_LIGHT)
    add_textbox(slide, Inches(1.05), Inches(6.12), Inches(11.2), Inches(0.24), "不建议一上来就把 AI 用在“核心交易链路 / 高安全敏感逻辑 / 无测试兜底的大规模自动改造”上。", 14, TEXT, True, margin=0.0)
    add_footer(slide)

    # 10. Usage
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "USAGE", "正确使用方式：先把任务说清楚，再让 AI 干活", "大多数体验差，不是模型不行，而是上下文、目标、边界和验收标准没给够")
    steps = [
        ("1", "给目标", "你要它做什么？一句话说清产出。"),
        ("2", "给上下文", "关键文件、错误日志、接口文档、业务背景。"),
        ("3", "给边界", "哪些文件能改、不能改；哪些依赖不能动。"),
        ("4", "先要计划", "先输出方案/Todo，不要一上来就改代码。"),
        ("5", "要求自检", "跑测试、lint、类型检查，解释风险点。"),
        ("6", "人工 review", "关键逻辑、边界条件、安全问题必须人工兜底。"),
    ]
    for idx, (num, title, body) in enumerate(steps):
        left = Inches(0.88 + (idx % 3) * 4.05)
        top = Inches(2.0 + (idx // 3) * 1.9)
        add_shape(slide, left, top, Inches(3.45), Inches(1.5), CARD, LINE)
        badge = add_shape(slide, left + Inches(0.14), top + Inches(0.16), Inches(0.42), Inches(0.42), ORANGE, ORANGE)
        badge.text_frame.text = num
        badge.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        for run in badge.text_frame.paragraphs[0].runs:
            run.font.name = FONT_EN
            run.font.size = Pt(15)
            run.font.bold = True
            run.font.color.rgb = CARD
        add_textbox(slide, left + Inches(0.64), top + Inches(0.18), Inches(2.4), Inches(0.24), title, 16, TEXT, True, margin=0.0)
        add_textbox(slide, left + Inches(0.16), top + Inches(0.68), Inches(3.0), Inches(0.55), body, 12.5, MUTED, margin=0.0)
    add_shape(slide, Inches(0.88), Inches(5.98), Inches(11.55), Inches(0.62), BLUE_LIGHT, BLUE_LIGHT)
    add_textbox(slide, Inches(1.08), Inches(6.14), Inches(11.1), Inches(0.24), "好用的提示词模板：目标 + 成功标准 + 约束 + 可用上下文 + 交付格式。", 14, TEXT, True, margin=0.0)
    add_footer(slide)

    # 11. Rollout
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "ROLL OUT", "面向滴滴内部的落地建议", "分享里要给到“怎么推进”的答案，否则听完容易停留在围观工具")
    card_title(slide, Inches(0.82), Inches(2.0), Inches(3.8), Inches(3.85), "建议先从 3 类任务切入", ORANGE)
    add_bullets(slide, Inches(1.02), Inches(2.43), Inches(3.35), Inches(2.8), [
        "代码理解：老仓库、陌生模块、排查依赖",
        "单测与文档：低风险、高复用、容易量化",
        "小型需求 / 低风险重构：适合形成方法论",
    ], size=14)
    card_title(slide, Inches(4.77), Inches(2.0), Inches(3.8), Inches(3.85), "建议同步建立 4 条治理线", BLUE)
    add_bullets(slide, Inches(4.97), Inches(2.43), Inches(3.35), Inches(2.8), [
        "允许接入哪些仓库、哪些数据源",
        "哪些命令可自动执行，哪些必须人工确认",
        "哪些代码禁止外发，哪些仓库要求私有化",
        "提示词、规则、Agent 配置如何团队共享",
    ], size=14)
    card_title(slide, Inches(8.72), Inches(2.0), Inches(3.8), Inches(3.85), "最后要看这 4 个结果指标", GREEN)
    add_bullets(slide, Inches(8.92), Inches(2.43), Inches(3.35), Inches(2.8), [
        "从需求到首版代码的时间",
        "代码 review 周期和返工次数",
        "单测覆盖率和自动修复比例",
        "生产问题、回滚、误改的数量",
    ], size=14)
    add_footer(slide)

    # 12. Selection
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "CHOICE", "怎么选工具：按人群和任务来，不要只按口碑", "一家公司通常不会只用一个工具，更现实的是做分层组合")
    add_simple_table(
        slide,
        Inches(0.75),
        Inches(2.0),
        Inches(11.95),
        Inches(4.85),
        ["角色 / 场景", "更适合的工具", "原因"],
        [
            ["通用研发团队", "GitHub Copilot / 通义灵码", "最容易形成统一使用习惯，治理和接入成本较低"],
            ["高频编码工程师", "Cursor / Windsurf / Trae", "AI-native IDE 体验更强，多文件编辑和 Agent 更顺手"],
            ["平台 / 后端 / 运维", "Claude Code / CodeBuddy", "终端、命令、MCP、脚本化能力更强"],
            ["云原生 / Google Cloud 团队", "Gemini Code Assist", "Cloud 生态与引用、合规和企业版能力更自然"],
            ["中文企业采购与知识库场景", "通义灵码 / CodeBuddy / 文心快码", "本地化、部署、企业知识增强更友好"],
            ["低门槛试点", "通义灵码 / Copilot / CodeGeeX", "安装简单、学习成本低，适合先培养使用习惯"],
        ],
    )
    add_textbox(slide, Inches(0.88), Inches(6.95), Inches(11.6), Inches(0.22), "建议的现实策略：1 个标准化工具 + 1~2 个进阶工具；不同仓库按敏感度和任务类型分层。", 10, MUTED, margin=0.0)

    # 13. Close + sources
    slide = prs.slides.add_slide(blank)
    set_bg(slide)
    add_title(slide, "SUMMARY", "结论与参考来源", "排行是推断，能力描述尽量基于 2026-04-25 可访问的官方产品页和文档")
    add_shape(slide, Inches(0.85), Inches(2.0), Inches(4.9), Inches(3.6), CARD, LINE)
    add_textbox(slide, Inches(1.10), Inches(2.28), Inches(4.3), Inches(0.30), "3 句结论", 18, TEXT, True, margin=0.0)
    add_bullets(slide, Inches(1.10), Inches(2.75), Inches(4.15), Inches(2.1), [
        "AI Coding 会成为研发标配，但工具差异会长期存在。",
        "国外工具更强在生态和 Agent 深度，国内工具更强在中文、本地化和企业交付。",
        "真正决定收益的不是模型名字，而是团队工作流、治理边界和复用资产。",
    ], size=15)
    add_shape(slide, Inches(6.0), Inches(2.0), Inches(6.35), Inches(4.2), CARD, LINE)
    add_multi_text(
        slide,
        Inches(6.25),
        Inches(2.22),
        Inches(5.8),
        Inches(3.65),
        [
            {"text": "主要参考来源", "size": 18, "bold": True, "space_after": 8},
            {"text": "GitHub Copilot: github.com/features/copilot ; docs.github.com/en/copilot", "size": 10, "color": MUTED},
            {"text": "Cursor: cursor.com ; docs.cursor.com ; cursor.com/changelog", "size": 10, "color": MUTED},
            {"text": "Claude Code: code.claude.com/docs/en/overview ; /mcp ; /memory", "size": 10, "color": MUTED},
            {"text": "Windsurf: windsurf.com/editor ; docs.windsurf.com", "size": 10, "color": MUTED},
            {"text": "Gemini Code Assist: developers.google.com/gemini-code-assist/docs/overview", "size": 10, "color": MUTED},
            {"text": "通义灵码: tongyi.aliyun.com/lingma ; help.aliyun.com/zh/lingma", "size": 10, "color": MUTED},
            {"text": "CodeBuddy: codebuddy.cn/docs", "size": 10, "color": MUTED},
            {"text": "TRAE: trae.ai ; trae.ai/solo ; trae.ai/blog", "size": 10, "color": MUTED},
            {"text": "文心快码: comate.baidu.com/docs", "size": 10, "color": MUTED},
            {"text": "CodeGeeX: v4-enterprise.codegeex.cn/docs", "size": 10, "color": MUTED},
            {"text": "行业采用：survey.stackoverflow.co/2024/ai", "size": 10, "color": MUTED},
        ],
    )
    add_textbox(slide, Inches(0.85), Inches(6.70), Inches(11.6), Inches(0.24), "备注：本页“排行”是为了帮助团队交流而做的综合排序，不等于全球真实市场份额，也不应替代正式采购评估。", 10, MUTED, margin=0.0)
    add_footer(slide)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_FILE))
    return OUT_FILE


if __name__ == "__main__":
    path = build_deck()
    print(path)
