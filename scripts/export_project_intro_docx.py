#!/usr/bin/env python
"""Export TestHub project introduction to Word (.docx)."""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs' / 'TestHub项目介绍.docx'


def set_run_font(run, name='微软雅黑', size=11, bold=False, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), name)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def add_title(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_run_font(run, size=22, bold=True, color=(0x1F, 0x49, 0x7D))
    return p


def add_subtitle(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_run_font(run, size=12, color=(0x60, 0x60, 0x60))
    return p


def add_heading(doc, text, level=1):
    h = doc.add_heading(level=level)
    h.clear()
    run = h.add_run(text)
    set_run_font(run, size=16 if level == 1 else 14, bold=True, color=(0x1F, 0x49, 0x7D))
    return h


def add_para(doc, text, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_run_font(run, bold=bold)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.35
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style='List Bullet')
        run = p.add_run(item)
        set_run_font(run)
        p.paragraph_format.space_after = Pt(4)


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        for p in hdr_cells[i].paragraphs:
            for r in p.runs:
                set_run_font(r, bold=True, size=10)
    for ri, row in enumerate(rows):
        cells = table.rows[ri + 1].cells
        for ci, val in enumerate(row):
            cells[ci].text = val
            for p in cells[ci].paragraphs:
                for r in p.runs:
                    set_run_font(r, size=10)
    doc.add_paragraph()


def build_document():
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Pt(54)
    section.bottom_margin = Pt(54)
    section.left_margin = Pt(72)
    section.right_margin = Pt(72)

    add_title(doc, 'TestHub 智能测试管理平台')
    add_subtitle(doc, '项目介绍文档')
    doc.add_paragraph()

    add_heading(doc, '一、项目定位')
    add_para(
        doc,
        'TestHub 是一套 AI 驱动的全栈测试管理平台，面向测试团队与研发团队，'
        '把「需求分析 → 用例设计 → 接口测试 → UI/APP 自动化 → 执行与报告」串成一条链路，'
        '减少工具割裂、重复录入和手工维护成本。'
    )
    add_para(
        doc,
        '平台采用 Django 4.2 + Vue 3 前后端分离架构，提供统一 Web 界面，'
        '支持多项目、多成员协作，并深度集成多种大模型能力。'
    )
    add_para(doc, '技术标签：Python 3.12 · Django · Vue 3 · MySQL · Playwright / Selenium · Allure · JWT')

    add_heading(doc, '二、解决什么问题')
    add_table(
        doc,
        ['痛点', 'TestHub 的应对'],
        [
            ['需求到用例转化慢', 'AI 解析需求文档，自动生成与评审测试用例'],
            ['接口测试工具分散', '类 Postman 的接口管理 + 套件 + 定时任务 + Allure 报告'],
            ['场景搭建成本高', 'Swagger 导入、流量录制、智能 CRUD 场景生成'],
            ['UI 自动化门槛高', '可视化录制、双引擎执行、AI 智能模式（Browser-use）'],
            ['移动端测试缺平台', 'Android APP 自动化（Airtest + 组件化编排）'],
            ['测试数据与加解密零散', '数据工厂 50+ 工具，可在接口/UI 测试中直接引用'],
        ],
    )

    add_heading(doc, '三、核心能力概览')

    add_heading(doc, '1. AI 智能化', level=2)
    add_bullets(doc, [
        '需求分析：上传 PDF / Word / TXT，自动提取业务需求并生成测试用例',
        '用例评审：支持 AI 自动评审与人工评审流程',
        '多模型：DeepSeek、通义千问、硅基流动、OpenAI 兼容 API 等',
        '智能助手：集成 Dify，提供测试咨询与问答',
        'AI 智能模式（UI）：基于 Browser-use，AI 理解页面并自动完成测试任务',
    ])

    add_heading(doc, '2. 测试用例全生命周期', level=2)
    add_bullets(doc, [
        '用例创建、编辑、版本、标签、附件、评论',
        '测试计划与执行记录、结果统计与报告',
        '用例评审：多人评审、模板、检查清单、状态跟踪',
    ])

    add_heading(doc, '3. API 测试', level=2)
    add_bullets(doc, [
        'HTTP / WebSocket 项目管理，树形集合组织接口',
        '环境变量（全局/项目级）、动态函数与变量替换（含 SM2 等国密场景）',
        '测试套件批量执行，步骤间变量传递与提取',
        'Swagger/OpenAPI 导入（URL/文件），可选 AI 补全描述与示例',
        '流量录制：mitmproxy 代理 + HAR 导入，AI + 规则分析依赖关系',
        '智能场景生成：从 Swagger 推断 CRUD 流程并生成套件',
        '定时任务、邮件/Webhook 通知、Allure 报告',
    ])

    add_heading(doc, '4. UI 自动化（Web）', level=2)
    add_bullets(doc, [
        'Selenium + Playwright 双引擎',
        '元素库、页面对象（POM）、可视化步骤编辑',
        '录制助手：真实浏览器录制，自动生成元素与步骤',
        '条件分支、失败策略、重试、运行时变量、键盘操作',
        '多浏览器套件执行，截图/录像，Cron 定时任务',
    ])

    add_heading(doc, '5. APP 自动化（Android）', level=2)
    add_bullets(doc, [
        '基于 Airtest 的图像/坐标/区域定位',
        '设备池、锁定、ADB 集成',
        '组件化编排、UI Flow（JSON）、变量作用域',
        'Celery 异步执行、pytest + Allure、实时进度',
    ])

    add_heading(doc, '6. 数据工厂', level=2)
    add_bullets(doc, [
        '51+ 工具：字符、编码、随机、加密（含 SM2）、测试数据、JSON、Crontab 等',
        '标签管理、使用记录、在接口/UI 测试中一键引用',
    ])

    add_heading(doc, '7. 统一配置与安全', level=2)
    add_bullets(doc, [
        '配置中心：AI 模型、提示词、UI 浏览器环境、Dify、定时任务通知等',
        'JWT 双 Token：自动刷新、黑名单防重放、刷新期请求排队',
    ])

    add_heading(doc, '四、技术架构')
    add_para(doc, '前端：Vue 3 + Element Plus + Pinia + Vue Router + ECharts + Monaco Editor')
    add_para(doc, '后端：Django 4.2 + Django REST Framework + MySQL 8.0+')
    add_para(doc, '关键依赖：drf-spectacular、httpx、APScheduler、mitmproxy、langchain-openai、browser-use、Allure')
    add_para(
        doc,
        '架构分层：浏览器端（Vue 3）通过 REST API / WebSocket 访问 Django 后端；'
        '后端按 apps 模块化组织，涵盖用例管理、API 测试、UI/APP 自动化、AI 需求分析、数据工厂、配置中心等。'
    )

    add_heading(doc, '五、典型使用场景')
    add_bullets(doc, [
        '新需求上线：上传 PRD → AI 生成用例 → 评审通过 → 纳入测试计划执行',
        '接口回归：Swagger 导入 → 配环境变量 → 组套件 → 定时跑 + Allure 报告',
        '真实流量转用例：浏览器代理录制 / HAR 导入 → AI 分析 → 生成场景套件',
        'Web 回归：录制助手录登录/主流程 → 套件多浏览器执行',
        '复杂页面探索：AI 智能模式，用自然语言描述任务由 AI 操作浏览器',
        'APP 冒烟：设备池选机 → UI Flow 编排 → 异步执行看报告',
    ])

    add_heading(doc, '六、后端模块结构')
    add_table(
        doc,
        ['模块', '职责'],
        [
            ['users / projects', '用户、项目、成员、版本'],
            ['testcases / testsuites / executions / reviews', '用例、套件、执行、评审'],
            ['requirement_analysis', 'AI 需求分析与用例生成'],
            ['api_testing', '接口、环境、套件、录制、AI 生成'],
            ['ui_automation', '元素、脚本、套件、录制、AI 模式'],
            ['app_automation', 'Android 设备、元素、用例、执行'],
            ['data_factory', '测试数据与工具'],
            ['assistant', 'Dify 智能助手'],
            ['core', '通知配置、统一定时任务调度'],
        ],
    )

    add_heading(doc, '七、部署与访问（开发环境）')
    add_table(
        doc,
        ['服务', '地址'],
        [
            ['前端', 'http://localhost:3000'],
            ['后端 API', 'http://localhost:8000'],
            ['API 文档', 'http://localhost:8000/api/docs/'],
            ['Admin 后台', 'http://localhost:8000/admin/'],
        ],
    )
    add_para(doc, '环境要求：Python 3.12、MySQL 8.0+、Node.js 18+（开发）、Java 17+（Allure，可选）')

    add_heading(doc, '八、项目亮点')
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Pt(18)
    run = p.add_run(
        'TestHub 把 AI 用例生成、类 Postman 接口测试、流量录制与场景生成、'
        'Web/UI/APP 自动化和数据工厂收进一个平台，让测试团队从需求到回归在一个系统里完成，'
        '而不是在多套工具之间来回切换。'
    )
    set_run_font(run, size=11, bold=True, color=(0x1F, 0x49, 0x7D))

    add_heading(doc, '九、许可与社区')
    add_bullets(doc, [
        '许可证：以仓库 LICENSE 文件为准',
        '欢迎通过 Issue / Pull Request 参与贡献',
    ])

    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run('文档根据 README.md 整理生成 · TestHub 智能测试管理平台')
    set_run_font(run, size=9, color=(0x99, 0x99, 0x99))

    return doc


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = build_document()
    doc.save(OUTPUT)
    print(f'已导出: {OUTPUT}')


if __name__ == '__main__':
    main()
