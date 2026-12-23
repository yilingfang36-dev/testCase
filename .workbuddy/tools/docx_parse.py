# -*- coding: utf-8 -*-
"""
docx_parse.py —— 策划案 docx 解析工具（测试用例项目专用）

用途：把 proposal/*.docx 解析成「可读的完整需求」：
  1. 按文档顺序还原正文 / 表格 / 图片占位，输出 *_order.txt
  2. 导出 word/media 下的全部图片（策划案 UI 稿全在这里）

用法：
    python docx_parse.py <proposal.docx> <输出目录>
    # 例：
    python docx_parse.py ..\\..\\proposal\\NewActivityProposal.docx ..\\tmp\\new

输出：
    <输出目录>/<文件名>_order.txt    顺序化正文（图片用 [IMG xxx] 占位）
    <输出目录>/images/*.png          全部图片，按文档出现顺序编号
    <输出目录>/_summary.txt          解析摘要（图片数/表格数/行数）

要点提醒（详见《测试用例生成流程规范.md》1.0）：
    - 末尾「界面逻辑表」的第 2 列是 UI 截图，第 3 列才是文字规则
    - 必须逐张查看导出的图片，按钮状态/组件层级/文案只存在于图里
"""

import os
import sys
import zipfile
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
V = '{urn:schemas-microsoft-com:vml}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'


def para_text(p):
    """抽取段落纯文本，保留制表符与换行。"""
    parts = []
    for node in p.iter():
        if node.tag == W + 't':
            parts.append(node.text or '')
        elif node.tag == W + 'tab':
            parts.append('\t')
        elif node.tag == W + 'br':
            parts.append('\n')
    return ''.join(parts)


def img_rids(p):
    """收集段落内的图片关系 ID（兼容 VML <v:imagedata> 与 DrawingML <a:blip>）。"""
    ids = []
    for node in p.iter():
        if node.tag == V + 'imagedata':
            rid = node.get(R + 'id')
            if rid:
                ids.append(rid)
        elif node.tag == A + 'blip':
            rid = node.get(R + 'embed')
            if rid:
                ids.append(rid)
    return ids


class DocxParser(object):
    def __init__(self, src, outdir):
        self.src = src
        self.outdir = outdir
        self.imgdir = os.path.join(outdir, 'images')
        self.z = zipfile.ZipFile(src)
        self.rels = self._load_rels()
        self.lines = []
        self.img_index = 0
        self.img_total = 0
        self.tbl_total = 0
        self.existing_media = 0

    def _load_rels(self):
        rels = {}
        try:
            rxml = ET.fromstring(self.z.read('word/_rels/document.xml.rels'))
            for rel in rxml:
                rels[rel.get('Id')] = rel.get('Target')
        except KeyError:
            pass
        return rels

    def _emit_image(self, rid, indent=''):
        self.img_index += 1
        target = self.rels.get(rid, '')
        base = os.path.basename(target) or ('rid_%s.png' % rid)
        name = 'img%03d_%s' % (self.img_index, base)
        try:
            data = self.z.read('word/' + target)
            with open(os.path.join(self.imgdir, name), 'wb') as f:
                f.write(data)
        except Exception as exc:  # 图片读取失败不阻断整体解析
            name += '  (读取失败: %s)' % exc
        self.lines.append('%s[IMG %s]' % (indent, name))

    def _walk(self, el, depth=0):
        pad = '    ' * depth
        for child in el:
            if child.tag == W + 'p':
                text = para_text(child).strip()
                rids = img_rids(child)
                if text:
                    self.lines.append(pad + text)
                for rid in rids:
                    self._emit_image(rid, pad + ('  ' if text else ''))
                if not text and not rids:
                    self.lines.append('')
            elif child.tag == W + 'tbl':
                self.tbl_total += 1
                self.lines.append(pad + '[TABLE]')
                for tr in child.findall(W + 'tr'):
                    cells = []
                    for tc in tr.findall(W + 'tc'):
                        cell_parts = [para_text(p).strip() for p in tc.findall(W + 'p')]
                        cells.append(' '.join(x for x in cell_parts if x))
                    n_img = len(img_rids(tr))
                    row = ' | '.join(cells)
                    if n_img:
                        row += '  [含图 %d]' % n_img
                    self.lines.append(pad + row)
                    for rid in img_rids(tr):
                        self._emit_image(rid, pad + '  ')
                self.lines.append(pad + '[/TABLE]')
            elif child.tag in (W + 'sdt', W + 'sdtContent', W + 'body'):
                self._walk(child, depth)

    def run(self):
        if not os.path.isdir(self.imgdir):
            os.makedirs(self.imgdir)
        try:
            names = self.z.namelist()
            self.existing_media = len([n for n in names if n.startswith('word/media/')])
        except Exception:
            pass
        root = ET.fromstring(self.z.read('word/document.xml'))
        body = root.find(W + 'body')
        if body is not None:
            self._walk(body)

        # 折叠连续空行
        out = []
        blank = 0
        for line in self.lines:
            if line.strip() == '':
                blank += 1
                if blank > 1:
                    continue
            else:
                blank = 0
            out.append(line)

        stem = os.path.splitext(os.path.basename(self.src))[0]
        order_path = os.path.join(self.outdir, stem + '_order.txt')
        with open(order_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out))

        self.img_total = self.img_index
        summary = [
            '源文件: %s' % self.src,
            'word/media 图片总数: %d' % self.existing_media,
            '已导出图片数: %d -> %s' % (self.img_total, self.imgdir),
            '表格数: %d' % self.tbl_total,
            '顺序化文本行数: %d -> %s' % (len(out), order_path),
        ]
        with open(os.path.join(self.outdir, '_summary.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(summary))
        return summary


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    parser = DocxParser(argv[1], argv[2])
    for line in parser.run():
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
