# -*- coding: utf-8 -*-
"""
case_writer.py —— 测试用例 xlsx 生成工具（测试用例项目专用）

严格遵循《测试用例生成流程规范.md》第 0.1 / 4.5 / 4.6 节的格式约定：
  - 主用例表 10 列：用例编号 | 主模块 | 模块 | 用例名称 | 用例描述 | 前置条件 | 操作步骤 | 预期结果 | 执行结果 | 备注
  - 主模块 / 模块列纵向合并单元格（连续同值且 >=2 行）
  - 表头加粗 + 灰底 + 居中 + 自动换行 + 冻结首行
  - 全表自动换行 + 顶端对齐，固定列宽
  - 辅助交付物：待确认清单 / 覆盖率自检

依赖：openpyxl
"""

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------- 主用例表

CASE_COLUMNS = [
    '用例编号', '主模块', '模块', '用例名称', '用例描述',
    '前置条件', '操作步骤', '预期结果', '执行结果', '备注',
]

CASE_WIDTHS = {
    '用例编号': 10, '主模块': 12, '模块': 14, '用例名称': 20, '用例描述': 22,
    '前置条件': 28, '操作步骤': 36, '预期结果': 36, '执行结果': 9, '备注': 30,
}

CENTER_COLS = {'用例编号', '主模块', '模块', '执行结果'}

HEADER_FILL = PatternFill('solid', fgColor='FFE7E6E6')
HEADER_FONT = Font(bold=True, size=10)
BODY_FONT = Font(size=10)
THIN = Side(style='thin', color='FF9E9E9E')
HEADER_BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _fill_down(rows, key):
    """同列连续空值向下填充（源数据里主模块/模块常只写首行）。"""
    last = ''
    for r in rows:
        v = str(r.get(key, '') or '').strip()
        if v:
            last = v
        r[key] = last
    return rows


def _merge_runs(ws, rows, key, col_idx, start_row=2):
    """对连续同值的列做纵向合并（长度 >=2 才合并）。"""
    if not rows:
        return
    run_start = 0
    for i in range(1, len(rows) + 1):
        cur = rows[i][key] if i < len(rows) else None
        if i == len(rows) or cur != rows[run_start][key]:
            if i - run_start >= 2:
                ws.merge_cells(
                    start_row=start_row + run_start, start_column=col_idx,
                    end_row=start_row + i - 1, end_column=col_idx,
                )
            run_start = i


def write_case_workbook(path, rows, prefix='CT', sheet_name='Sheet1', number=True):
    """生成主用例表。

    rows: list[dict]，键取 CASE_COLUMNS 中的列名（用例编号可省略，自动生成）。
    prefix: 用例编号前缀，如 CT / AU。
    number: 是否自动补全用例编号。
    """
    rows = [dict(r) for r in rows]
    _fill_down(rows, '主模块')
    _fill_down(rows, '模块')

    if number:
        seq = 0
        for r in rows:
            if str(r.get('用例编号', '') or '').strip():
                continue
            seq += 1
            r['用例编号'] = '%s-%04d' % (prefix, seq)

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name

    ws.append(CASE_COLUMNS)
    for c, name in enumerate(CASE_COLUMNS, start=1):
        cell = ws.cell(row=1, column=c)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = HEADER_BORDER
        ws.column_dimensions[get_column_letter(c)].width = CASE_WIDTHS[name]
    ws.row_dimensions[1].height = 28

    for r in rows:
        ws.append([r.get(name, '') or '' for name in CASE_COLUMNS])

    for row_idx in range(2, len(rows) + 2):
        for c, name in enumerate(CASE_COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=c)
            cell.font = BODY_FONT
            cell.alignment = Alignment(
                horizontal='center' if name in CENTER_COLS else 'left',
                vertical='top',
                wrap_text=True,
            )

    for name in ('主模块', '模块'):
        _merge_runs(ws, rows, name, CASE_COLUMNS.index(name) + 1)

    ws.freeze_panes = 'A2'
    wb.save(path)
    return len(rows)


# ------------------------------------------------------------ 辅助交付物

PENDING_COLUMNS = ['序号', '用例编号', '关联模块', '待确认问题', '测试建议/最合理预期', '确认状态']
PENDING_WIDTHS = {'序号': 6, '用例编号': 12, '关联模块': 18, '待确认问题': 46,
                  '测试建议/最合理预期': 46, '确认状态': 12}

CHECK_COLUMNS = ['序号', '检查项', '结论', '说明与涉及用例编号']
CHECK_WIDTHS = {'序号': 6, '检查项': 60, '结论': 12, '说明与涉及用例编号': 60}


def write_aux_workbook(path, columns, widths, rows, sheet_name='Sheet1'):
    """生成辅助交付物（待确认清单 / 覆盖率自检）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(columns)
    for c, name in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=c)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = HEADER_BORDER
        ws.column_dimensions[get_column_letter(c)].width = widths.get(name, 20)
    ws.row_dimensions[1].height = 24

    seq_col = columns[0] if columns else None
    for i, r in enumerate(rows, start=1):
        values = []
        for name in columns:
            v = r.get(name, '')
            if name == seq_col and (v == '' or v is None):
                v = i
            values.append(v)
        ws.append(values)

    for row_idx in range(2, len(rows) + 2):
        for c, name in enumerate(columns, start=1):
            cell = ws.cell(row=row_idx, column=c)
            cell.font = BODY_FONT
            cell.alignment = Alignment(
                horizontal='center' if name in (seq_col, '结论', '确认状态') else 'left',
                vertical='top',
                wrap_text=True,
            )
    ws.freeze_panes = 'A2'
    wb.save(path)
    return len(rows)


def write_pending(path, rows):
    return write_aux_workbook(path, PENDING_COLUMNS, PENDING_WIDTHS, rows)


def write_check(path, rows):
    return write_aux_workbook(path, CHECK_COLUMNS, CHECK_WIDTHS, rows)
