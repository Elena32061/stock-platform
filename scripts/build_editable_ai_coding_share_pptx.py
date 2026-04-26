from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


OUT_PATH = Path("artifacts/ai-coding-tools-didi-share-beamer-zh-2026-04-editable.pptx")


BG = RGBColor(0xF7, 0xF2, 0xEC)
BG_ALT = RGBColor(0xFB, 0xF7, 0xF2)
CARD = RGBColor(0xFE, 0xFC, 0xF8)
ACCENT = RGBColor(0x9A, 0x64, 0x48)
ACCENT_SOFT = RGBColor(0xE9, 0xDD, 0xD3)
SAGE = RGBColor(0xD7, 0xE0, 0xD8)
TEXT = RGBColor(0x2F, 0x2B, 0x28)
MUTED = RGBColor(0x7A, 0x6F, 0x68)
LINE = RGBColor(0xD8, 0xC9, 0xBE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
LEFT = Inches(0.85)
RIGHT = Inches(12.48)
CONTENT_W = Inches(11.65)


def add_rect(slide, x, y, w, h, fill, line=None, radius=False):
    shape_type = SHAPE.ROUNDED_RECTANGLE if radius else SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line or fill
    if line is None:
        shape.line.fill.background()
    return shape


def set_slide_bg(slide, color=BG):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def add_decor(slide, cover=False):
    add_rect(slide, Inches(11.85), Inches(0.9), Inches(1.2), Inches(0.55), SAGE)
    add_rect(slide, Inches(0.0), Inches(6.25), Inches(1.1), Inches(0.55), ACCENT_SOFT)
    if cover:
        line = slide.shapes.add_shape(SHAPE.RECTANGLE, Inches(0.86), Inches(0.25), Inches(3.15), Pt(1.2))
        line.fill.solid()
        line.fill.fore_color.rgb = ACCENT
        line.line.fill.background()


def add_textbox(slide, x, y, w, h, text="", font_size=20, color=TEXT, bold=False,
                font_name="Arial", align=PP_ALIGN.LEFT, margins=(0, 0, 0, 0),
                vertical=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = vertical
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = margins
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font_name
    p.alignment = align
    return box


def add_paragraphs(box, lines, font_size=18, color=TEXT, bullet=False, level=0,
                   font_name="Arial", space_after=6, line_spacing=1.15):
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = line
        p.level = level
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if bullet:
            p.bullet = True
        for run in p.runs:
            run.font.size = Pt(font_size)
            run.font.color.rgb = color
            run.font.name = font_name


def add_section_header(slide, title):
    add_textbox(slide, LEFT, Inches(0.35), CONTENT_W, Inches(0.42), title,
                font_size=24, color=TEXT, bold=True, font_name="Times New Roman")
    line = slide.shapes.add_shape(SHAPE.RECTANGLE, LEFT, Inches(0.88), CONTENT_W, Pt(0.75))
    line.fill.solid()
    line.fill.fore_color.rgb = LINE
    line.line.fill.background()


def add_card(slide, x, y, w, h, title, body_lines, body_font=16):
    add_rect(slide, x, y, w, h, BG_ALT, line=BG_ALT, radius=True)
    add_textbox(slide, x + Inches(0.18), y + Inches(0.14), w - Inches(0.36), Inches(0.32),
                title, font_size=16, color=ACCENT, bold=True)
    body = slide.shapes.add_textbox(x + Inches(0.18), y + Inches(0.48), w - Inches(0.36), h - Inches(0.58))
    body.text_frame.word_wrap = True
    add_paragraphs(body, body_lines, font_size=body_font, color=TEXT, bullet=True, space_after=4)
    return body


def style_table(table, headers, rows, font_size=12.5, header_fill=ACCENT_SOFT):
    for col_idx, value in enumerate(headers):
        cell = table.cell(0, col_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_fill
        cell.text = value
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.LEFT
            for run in p.runs:
                run.font.bold = True
                run.font.size = Pt(font_size)
                run.font.color.rgb = TEXT
                run.font.name = "Arial"
    for row_idx, row in enumerate(rows, start=1):
        for col_idx, value in enumerate(row):
            cell = table.cell(row_idx, col_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD if row_idx % 2 else BG_ALT
            cell.text = value
            tf = cell.text_frame
            tf.word_wrap = True
            for p in tf.paragraphs:
                p.alignment = PP_ALIGN.LEFT
                for run in p.runs:
                    run.font.size = Pt(font_size)
                    run.font.color.rgb = TEXT
                    run.font.name = "Arial"
    for row in table.rows:
        for cell in row.cells:
            cell.margin_left = Pt(6)
            cell.margin_right = Pt(6)
            cell.margin_top = Pt(4)
            cell.margin_bottom = Pt(4)


def add_table_slide(slide, title, headers, rows, col_widths, note=None, top=1.45, height=4.85, font_size=12.5):
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, title)
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), LEFT, Inches(top), CONTENT_W, Inches(height))
    table = shape.table
    for idx, width in enumerate(col_widths):
        table.columns[idx].width = Inches(width)
    style_table(table, headers, rows, font_size=font_size)
    if note:
        add_textbox(slide, LEFT, Inches(top) + Inches(height) + Inches(0.08), CONTENT_W, Inches(0.34),
                    note, font_size=9.5, color=MUTED)


def build():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    if len(prs.slides):
        prs.slides._sldIdLst.remove(prs.slides._sldIdLst[0])

    # 1. Cover
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide, cover=True)
    add_rect(slide, Inches(0.95), Inches(0.72), Inches(8.55), Inches(1.96), CARD, line=CARD, radius=True)
    add_textbox(slide, Inches(1.1), Inches(1.02), Inches(8.1), Inches(0.38),
                "这份材料更像一份近期试用笔记。", font_size=19, color=TEXT, font_name="Times New Roman")
    add_textbox(slide, Inches(1.1), Inches(1.45), Inches(8.15), Inches(0.78),
                "想把真实能用、值得试、需要注意的地方，和大家一起摊开聊一聊。",
                font_size=18, color=TEXT, font_name="Times New Roman")
    add_textbox(slide, LEFT, Inches(3.08), CONTENT_W, Inches(0.72),
                "AI Coding 工具观察与试用笔记", font_size=31, color=TEXT, bold=True, font_name="Times New Roman")
    add_textbox(slide, LEFT, Inches(3.86), CONTENT_W, Inches(0.45),
                "最近试下来的一些产品观察、价格整理和使用体感",
                font_size=20, color=MUTED, font_name="Times New Roman")
    line = slide.shapes.add_shape(SHAPE.RECTANGLE, LEFT, Inches(4.65), Inches(11.1), Pt(1.1))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()
    add_textbox(slide, LEFT, Inches(5.4), Inches(4.6), Inches(0.4), "一线研发试用整理",
                font_size=16, color=MUTED)
    add_textbox(slide, LEFT, Inches(5.84), Inches(3.0), Inches(0.45), "2026 年 4 月",
                font_size=18, color=MUTED)
    add_textbox(slide, LEFT, Inches(6.38), Inches(3.4), Inches(0.32), "滴滴出行业务研发",
                font_size=13.5, color=MUTED)

    # 2. Today / 3 items
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "今天想和大家一起看 3 件事")
    intro = slide.shapes.add_textbox(LEFT, Inches(1.18), Inches(5.4), Inches(1.2))
    add_paragraphs(intro, [
        "AI Coding 现在已经发展到哪一层了，不再只是补全了吗？",
        "国内和国外，哪些工具更值得研发团队持续关注？",
        "如果团队真的要开始试，哪些用法最容易先做出收益？",
    ], font_size=18, bullet=True, space_after=7)
    add_card(slide, LEFT, Inches(3.18), Inches(3.55), Inches(1.55), "变化 1", [
        "工具开始能读仓库、跨文件改代码、跑命令，而不是只补几行代码。"
    ], body_font=15)
    add_card(slide, Inches(4.9), Inches(3.18), Inches(3.55), Inches(1.55), "变化 2", [
        "差异点开始从“模型聪不聪明”变成“能不能接住真实工程流程”。"
    ], body_font=15)
    add_card(slide, Inches(8.55), Inches(3.18), Inches(3.55), Inches(1.55), "变化 3", [
        "真正拉开差距的，越来越像规则、记忆、工具调用、治理和团队沉淀。"
    ], body_font=15)

    # 3. Framework
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "不妨先用一个顺手的框架看它")
    frame_box = slide.shapes.add_textbox(LEFT, Inches(1.3), Inches(6.0), Inches(3.6))
    add_paragraphs(frame_box, [
        "1. 补全层：根据当前文件上下文生成代码。",
        "2. 问答层：解释代码、生成测试、定位报错、给修复方案。",
        "3. Agent 层：拆任务、多文件修改、执行命令、自检修复。",
        "4. 工作流层：接 IDE、终端、PR、知识库、MCP、浏览器和 CI。",
    ], font_size=19, space_after=10, line_spacing=1.2)
    add_rect(slide, LEFT, Inches(5.45), CONTENT_W, Inches(0.82), CARD, line=CARD, radius=True)
    add_textbox(slide, Inches(1.05), Inches(5.67), Inches(10.9), Inches(0.42),
                "一句话说，现在更值得关注的是“它能不能参与研发过程”，而不只是“它能不能写一段代码”。",
                font_size=17, color=MUTED)

    # 4. Landscape
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "先把产品格局摊开，再看排名")
    add_card(slide, LEFT, Inches(1.35), Inches(5.45), Inches(3.2), "国外产品整体更强在", [
        "Agent 深度、多文件协同、终端联动",
        "IDE / GitHub / CLI / Cloud Agent 一体化",
        "MCP、Memory、Rules、审计能力更完整",
        "开发者生态成熟，传播和迭代速度更快",
    ])
    add_card(slide, Inches(6.83), Inches(1.35), Inches(5.45), Inches(3.2), "国内产品整体更强在", [
        "中文体验、本地化和企业交付支持",
        "知识库、专享版、私有化部署更常见",
        "采购、合规、数据边界沟通更顺",
        "单价和落地配套往往更友好",
    ])
    add_rect(slide, LEFT, Inches(5.55), CONTENT_W, Inches(0.76), CARD, line=CARD, radius=True)
    add_textbox(slide, Inches(1.06), Inches(5.77), Inches(10.85), Inches(0.33),
                "团队视角更像是标准化工具 + 进阶工具的组合，而不是只选一个总冠军。",
                font_size=16.5, color=MUTED)

    # 5. Global ranking
    slide = prs.slides.add_slide(blank)
    add_table_slide(
        slide,
        "国外 AI Coding 工具：这次先看这 5 个",
        ["排名", "工具", "这次把它放进前排的原因"],
        [
            ["1", "GitHub Copilot", "最均衡。IDE、GitHub、CLI、Cloud Agent 和企业治理都很成熟。"],
            ["2", "Cursor", "AI-native IDE 体验强，多文件编辑和 Background Agent 很顺手。"],
            ["3", "Claude Code", "终端 Agent 能力突出，MCP、Hooks、Memory 很适合复杂工程任务。"],
            ["4", "Windsurf", "Flow 体验完整，适合“边写边跑边看结果”的开发模式。"],
            ["5", "Gemini Code Assist", "Google Cloud 场景、源码引用和企业版定制能力有吸引力。"],
        ],
        [0.8, 2.2, 8.65],
        top=1.32,
        height=4.95,
        font_size=12.5,
    )

    # 6. Domestic ranking
    slide = prs.slides.add_slide(blank)
    add_table_slide(
        slide,
        "国内 AI Coding 工具：这次先看这 5 个",
        ["排名", "工具", "这次把它放进前排的原因"],
        [
            ["1", "通义灵码", "综合最稳，助手到智能体演进清晰，企业版和知识库能力成熟。"],
            ["2", "CodeBuddy", "Agents、Subagents、MCP、企业版、专享版、私有化路径都比较完整。"],
            ["3", "TRAE", "AI-first IDE 进展快，适合追求强交互和强自主的研发同学。"],
            ["4", "文心快码", "中文对话和智能体能力比较完整，适合企业知识增强场景。"],
            ["5", "CodeGeeX", "插件形态成熟，代码补全、问答、单测和企业增强能力比较均衡。"],
        ],
        [0.8, 2.1, 8.75],
        top=1.32,
        height=4.95,
        font_size=12.5,
    )

    # 7. Pricing
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "价格先看个大概：起步价和企业形态有什么差别")
    add_card(slide, LEFT, Inches(1.22), Inches(5.25), Inches(4.55), "国外产品", [], body_font=14)
    add_card(slide, Inches(6.75), Inches(1.22), Inches(5.25), Inches(4.55), "国内产品", [], body_font=14)
    g_table = slide.shapes.add_table(6, 2, Inches(1.03), Inches(1.63), Inches(5.08), Inches(3.86)).table
    g_table.columns[0].width = Inches(1.6)
    g_table.columns[1].width = Inches(3.48)
    style_table(
        g_table,
        ["工具", "公开起步价 / 计费口径"],
        [
            ["Copilot", "Pro $10 / 人 / 月；Pro+ $39 / 人 / 月"],
            ["Cursor", "Pro $20 / 月；Teams $40 / 人 / 月"],
            ["Windsurf", "Pro $20 / 月；Teams $40 / 人 / 月"],
            ["Gemini Code Assist", "Standard $22.8 / 人 / 月；Enterprise $54 / 人 / 月"],
            ["Claude Code", "官方以 API 用量计费，Docs 给出的团队常见区间约 $100-$200 / 人 / 月"],
        ],
        font_size=11.2,
    )
    d_table = slide.shapes.add_table(6, 2, Inches(6.78), Inches(1.63), Inches(5.08), Inches(3.86)).table
    d_table.columns[0].width = Inches(1.55)
    d_table.columns[1].width = Inches(3.53)
    style_table(
        d_table,
        ["工具", "公开起步价 / 计费口径"],
        [
            ["通义灵码", "企业标准版 79 元 / 人 / 月；企业专属版 159 元 / 人 / 月"],
            ["CodeBuddy", "旗舰版 78 元 / 人 / 月；专享版 158 元 / 人 / 月"],
            ["TRAE", "公开 pricing 页可见，企业版多按销售方案"],
            ["文心快码", "公开定价入口可见，企业增强和私有化另询"],
            ["CodeGeeX", "企业版手册公开，价格通常按部署方案"],
        ],
        font_size=11.2,
    )
    add_textbox(slide, LEFT, Inches(5.94), CONTENT_W, Inches(0.26),
                "注：按 2026-04-25 官网公开信息整理；合同价、私有化和大客户折扣未计入。",
                font_size=9.5, color=MUTED)

    # 8. Compare dimensions
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "如果站在一线研发视角，通常会比较这些")
    add_card(slide, LEFT, Inches(1.35), Inches(5.45), Inches(3.4), "先看能不能接住真实工程", [
        "代码库理解和长上下文能力",
        "多文件修改稳不稳，会不会越改越乱",
        "能不能自己跑测试、lint、构建并解释错误",
        "改坏以后是否容易回滚和收拾残局",
    ])
    add_card(slide, Inches(6.83), Inches(1.35), Inches(5.45), Inches(3.4), "再看能不能沉淀成团队资产", [
        "Rules / Instructions / Prompt files",
        "Memory / 自定义智能体 / Subagents",
        "MCP / 知识库 / 外部工具接入",
        "权限、审计、私有化和企业治理",
    ])

    # 9. Task table
    slide = prs.slides.add_slide(blank)
    add_table_slide(
        slide,
        "按任务选工具，往往比盯着总榜更实用",
        ["任务", "更顺手的工具", "为什么"],
        [
            ["读陌生仓库", "Claude Code / Cursor / 灵码", "长上下文、仓库检索、多文件分析更重要。"],
            ["首版功能开发", "Cursor / Copilot / Windsurf", "IDE 内多文件编辑、补全和计划更顺。"],
            ["PR Review", "Copilot / Gemini / GitHub 侧工具", "PR 总结、自动评审和平台集成更成熟。"],
            ["批量重构", "Claude Code / Cursor / CodeBuddy", "终端、脚本、连续执行能力更值钱。"],
            ["企业规范问答", "灵码 / 文心快码 / Gemini Enterprise", "知识库、权限、企业定制能力更关键。"],
        ],
        [2.0, 3.1, 6.55],
        top=1.36,
        height=4.82,
        font_size=12.2,
    )

    # 10. Team assets
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "真正容易拉开差距的，不只是模型，还有这些团队资产")
    add_card(slide, LEFT, Inches(1.28), Inches(5.15), Inches(3.85), "建议优先沉淀的东西", [
        "项目规则，例如 .cursor/rules、.lingma/rules",
        "仓库说明，例如 AGENTS.md、copilot-instructions.md",
        "Prompt files / 自定义智能体 / Subagents",
        "MCP 配置、知识库、企业过滤策略",
    ], body_font=15)
    add_card(slide, Inches(7.0), Inches(1.28), Inches(4.1), Inches(1.35), "一个比较稳的提问模板", [
        "目标 + 上下文 + 边界 + 成功标准 + 自检要求"
    ], body_font=16)
    add_card(slide, Inches(7.0), Inches(2.88), Inches(4.1), Inches(1.55), "为什么值得做", [
        "少重复喂上下文，让 AI 更像“懂这个仓库”，也更容易从个人经验变成团队资产。"
    ], body_font=15)

    # 11. Workflows
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "3 个很适合马上试起来的工程工作流")
    add_card(slide, LEFT, Inches(1.3), Inches(3.35), Inches(2.55), "1. 接手老模块", [
        "先让它画模块地图、关键入口、数据流和阅读顺序，再决定从哪看起。"
    ], body_font=15)
    add_card(slide, Inches(4.35), Inches(1.3), Inches(3.35), Inches(2.55), "2. 修复杂 Bug", [
        "先给复现路径、日志和预期结果，让它先分析根因，再给最小修复方案。"
    ], body_font=15)
    add_card(slide, Inches(7.4), Inches(1.3), Inches(3.35), Inches(2.55), "3. 做批量重构", [
        "先让它拆影响面、分批策略、回滚点和每批验证动作，不要一上来就全量改。"
    ], body_font=15)
    add_rect(slide, LEFT, Inches(5.18), CONTENT_W, Inches(0.82), CARD, line=CARD, radius=True)
    add_textbox(slide, Inches(1.05), Inches(5.42), Inches(11.0), Inches(0.34),
                "共同点都是：先说清上下文和计划，再让工具动手。",
                font_size=16.5, color=MUTED)

    # 12. Five rules
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "如果团队准备开始试，这 5 条比较管用")
    rule_box = slide.shapes.add_textbox(LEFT, Inches(1.38), Inches(10.6), Inches(4.7))
    add_paragraphs(rule_box, [
        "1. 先说清目标，不要一句“帮我改一下”。",
        "2. 把关键上下文给够，尤其是文件、接口、日志和约束。",
        "3. 明确哪些文件能改，哪些地方不要碰。",
        "4. 先让它给方案和 Todo，再让它动手。",
        "5. 最后一定人工 review，特别是核心链路和安全逻辑。",
    ], font_size=19, space_after=12, line_spacing=1.16)

    # 13. Where to start / not automate
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "真要落地时，建议把“先试哪里”和“别急着自动化哪里”一起看")
    add_card(slide, LEFT, Inches(1.28), Inches(5.35), Inches(3.25), "适合先试的 3 类任务", [
        "低风险高收益：代码理解、文档整理、老仓库接手",
        "易标准化：单测补齐、脚手架生成、重复性重构",
        "可量化：首版交付时间、PR 往返轮次、返工次数",
    ], body_font=15)
    add_card(slide, Inches(6.78), Inches(1.28), Inches(5.35), Inches(3.25), "别急着全自动的 3 类场景", [
        "高风险链路：资金、权限、安全、隐私、合规",
        "无测试兜底的大改动：依赖升级、接口迁移、批量替换",
        "外部知识真实性要求高：法规、价格、平台规则、许可证",
    ], body_font=15)

    # 14. Pilot
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "如果要做试点，不妨把它当成一次小实验")
    add_card(slide, LEFT, Inches(1.36), Inches(3.25), Inches(2.58), "试点范围", [
        "2-3 个仓库、10 人以内小团队，先试代码理解、补测试、小功能。"
    ], body_font=15)
    add_card(slide, Inches(4.42), Inches(1.36), Inches(3.25), Inches(2.58), "记录指标", [
        "首版代码时间、PR 往返轮次、单测覆盖率、线上缺陷 / 回滚。"
    ], body_font=15)
    add_card(slide, Inches(7.48), Inches(1.36), Inches(3.25), Inches(2.58), "沉淀结果", [
        "项目规则、提示词模板、常见工作流、知识库和 MCP 配置。"
    ], body_font=15)

    # 15. Standout
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide, color=ACCENT_SOFT)
    add_rect(slide, Inches(1.05), Inches(1.15), Inches(11.1), Inches(4.9), CARD, line=CARD, radius=True)
    add_textbox(slide, Inches(1.5), Inches(1.7), Inches(10.2), Inches(0.38),
                "如果这次分享最后只记住一句话", font_size=16, color=ACCENT, bold=True)
    add_textbox(slide, Inches(1.5), Inches(2.35), Inches(10.0), Inches(2.7),
                "AI Coding 当然重要，\n但更重要的也许是，\n团队能不能把它用得顺手、用得安心，\n再慢慢用成自己的工作流。",
                font_size=27, color=TEXT, bold=True, font_name="Times New Roman")
    add_textbox(slide, Inches(1.5), Inches(5.4), Inches(5.4), Inches(0.3),
                "内部交流 / 观察笔记", font_size=12, color=MUTED)

    # 16. References
    slide = prs.slides.add_slide(blank)
    set_slide_bg(slide)
    add_decor(slide)
    add_section_header(slide, "这份分享主要参考了哪些官方资料")
    refs = slide.shapes.add_textbox(LEFT, Inches(1.26), Inches(11.0), Inches(5.25))
    add_paragraphs(refs, [
        "GitHub Copilot Plans: github.com/features/copilot/plans",
        "Cursor Pricing: cursor.com/pricing",
        "Anthropic Pricing / Claude Code Docs: anthropic.com/pricing ; docs.anthropic.com",
        "Windsurf Pricing / Docs: windsurf.com/pricing ; docs.windsurf.com",
        "Gemini Code Assist Pricing: codeassist.google/products/business",
        "通义灵码计费文档: help.aliyun.com/.../billing-description",
        "CodeBuddy 官方文档: codebuddy.cn/docs",
        "TRAE Pricing: trae.ai/pricing",
        "文心快码官方文档 / 产品定价: comate.baidu.com/docs",
        "CodeGeeX 企业版手册: v4-enterprise.codegeex.cn/docs/guide/user_manual.html",
    ], font_size=15, bullet=True, space_after=7)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT_PATH)
    print(OUT_PATH)
    print(f"slides={len(prs.slides)}")


if __name__ == "__main__":
    build()
