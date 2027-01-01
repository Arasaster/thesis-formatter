from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.conf import settings
from .models import Document
from payments.models import UserCredit
from openai import OpenAI
import json
import os
import re
import io
import tempfile
import traceback
import zipfile
from docx import Document as DocxDocument
from docx.shared import Pt, Inches, Emu, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from django.core.files.base import ContentFile
from django.http import JsonResponse
from django.urls import reverse
from django.db import transaction
from django.shortcuts import get_object_or_404
import logging

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# HARDCODED STYLE RULES
# ═══════════════════════════════════════════════════════════

STYLE_RULES = {
    'apa': {
        'name': 'APA 7th Edition',
        'font_name': 'Times New Roman',
        'font_size': 12,
        'line_spacing': 2.0,
        'margin_top': 1.0, 'margin_bottom': 1.0,
        'margin_left': 1.0, 'margin_right': 1.0,
        'heading1': {'font_size': 12, 'bold': True, 'alignment': 'center', 'spacing_before': 0, 'spacing_after': 0},
        'heading2': {'font_size': 12, 'bold': True, 'alignment': 'left', 'spacing_before': 0, 'spacing_after': 0},
        'heading3': {'font_size': 12, 'bold': True, 'italic': True, 'alignment': 'left', 'spacing_before': 0, 'spacing_after': 0},
        'paragraph': {'font_size': 12, 'alignment': 'justify', 'first_line_indent': 0.5, 'spacing_after': 0},
        'reference_entry': {'font_size': 12, 'alignment': 'left', 'hanging_indent': 0.5, 'spacing_after': 0},
    },
    'mla': {
        'name': 'MLA 9th Edition',
        'font_name': 'Times New Roman',
        'font_size': 12,
        'line_spacing': 2.0,
        'margin_top': 1.0, 'margin_bottom': 1.0,
        'margin_left': 1.0, 'margin_right': 1.0,
        'heading1': {'font_size': 12, 'bold': False, 'alignment': 'center', 'spacing_before': 12, 'spacing_after': 0},
        'heading2': {'font_size': 12, 'bold': False, 'italic': True, 'alignment': 'left', 'spacing_before': 12, 'spacing_after': 0},
        'heading3': {'font_size': 12, 'bold': False, 'alignment': 'left', 'spacing_before': 12, 'spacing_after': 0},
        'paragraph': {'font_size': 12, 'alignment': 'left', 'first_line_indent': 0.5, 'spacing_after': 0},
        'reference_entry': {'font_size': 12, 'alignment': 'left', 'hanging_indent': 0.5, 'spacing_after': 0},
    },
    'chicago': {
        'name': 'Chicago 17th Edition',
        'font_name': 'Times New Roman',
        'font_size': 12,
        'line_spacing': 2.0,
        'margin_top': 1.0, 'margin_bottom': 1.0,
        'margin_left': 1.25, 'margin_right': 1.0,
        'heading1': {'font_size': 14, 'bold': True, 'alignment': 'center', 'spacing_before': 24, 'spacing_after': 24},
        'heading2': {'font_size': 12, 'bold': True, 'alignment': 'left', 'spacing_before': 12, 'spacing_after': 12},
        'heading3': {'font_size': 12, 'bold': False, 'italic': True, 'alignment': 'left', 'spacing_before': 6, 'spacing_after': 6},
        'paragraph': {'font_size': 12, 'alignment': 'justify', 'first_line_indent': 0.5, 'spacing_after': 0},
        'reference_entry': {'font_size': 12, 'alignment': 'left', 'hanging_indent': 0.5, 'spacing_after': 6},
    },
    'harvard': {
        'name': 'Harvard',
        'font_name': 'Times New Roman',
        'font_size': 12,
        'line_spacing': 1.5,
        'margin_top': 1.0, 'margin_bottom': 1.0,
        'margin_left': 1.25, 'margin_right': 1.0,
        'heading1': {'font_size': 14, 'bold': True, 'alignment': 'left', 'spacing_before': 24, 'spacing_after': 12},
        'heading2': {'font_size': 12, 'bold': True, 'alignment': 'left', 'spacing_before': 12, 'spacing_after': 6},
        'heading3': {'font_size': 12, 'bold': False, 'italic': True, 'alignment': 'left', 'spacing_before': 6, 'spacing_after': 6},
        'paragraph': {'font_size': 12, 'alignment': 'justify', 'first_line_indent': 0, 'spacing_after': 12},
        'reference_entry': {'font_size': 12, 'alignment': 'left', 'hanging_indent': 0.5, 'spacing_after': 6},
    },
    'ieee': {
        'name': 'IEEE',
        'font_name': 'Times New Roman',
        'font_size': 10,
        'line_spacing': 1.0,
        'margin_top': 0.75, 'margin_bottom': 1.0,
        'margin_left': 0.625, 'margin_right': 0.625,
        'heading1': {'font_size': 10, 'bold': True, 'alignment': 'center', 'spacing_before': 12, 'spacing_after': 6, 'all_caps': True},
        'heading2': {'font_size': 10, 'bold': True, 'italic': True, 'alignment': 'left', 'spacing_before': 6, 'spacing_after': 6},
        'heading3': {'font_size': 10, 'bold': False, 'italic': True, 'alignment': 'left', 'spacing_before': 6, 'spacing_after': 6},
        'paragraph': {'font_size': 10, 'alignment': 'justify', 'first_line_indent': 0.2, 'spacing_after': 0},
        'reference_entry': {'font_size': 10, 'alignment': 'left', 'hanging_indent': 0.25, 'spacing_after': 0},
    },
    'oxford': {
        'name': 'Oxford / OSCOLA',
        'font_name': 'Times New Roman',
        'font_size': 12,
        'line_spacing': 1.5,
        'margin_top': 1.0, 'margin_bottom': 1.0,
        'margin_left': 1.5, 'margin_right': 1.0,
        'heading1': {'font_size': 14, 'bold': True, 'alignment': 'left', 'spacing_before': 24, 'spacing_after': 12},
        'heading2': {'font_size': 12, 'bold': True, 'alignment': 'left', 'spacing_before': 12, 'spacing_after': 6},
        'heading3': {'font_size': 12, 'bold': False, 'italic': True, 'alignment': 'left', 'spacing_before': 6, 'spacing_after': 6},
        'paragraph': {'font_size': 12, 'alignment': 'justify', 'first_line_indent': 0, 'spacing_after': 12},
        'reference_entry': {'font_size': 12, 'alignment': 'left', 'hanging_indent': 0.5, 'spacing_after': 6},
    },
}

STYLE_CHOICES = [
    ('apa', 'APA 7th Edition'),
    ('mla', 'MLA 9th Edition'),
    ('chicago', 'Chicago 17th Edition'),
    ('harvard', 'Harvard'),
    ('ieee', 'IEEE'),
    ('oxford', 'Oxford / OSCOLA'),
]

# Section detection keywords
CHAPTER_KEYWORDS = [
    'chapter', 'introduction', 'literature review', 'methodology',
    'results', 'discussion', 'conclusion', 'findings', 'background',
    'theoretical framework', 'data analysis'
]
FRONT_MATTER_KEYWORDS = [
    'abstract', 'acknowledgement', 'acknowledgment', 'dedication',
    'foreword', 'preface', 'table of contents', 'list of figures', 'list of tables'
]
REFERENCE_KEYWORDS = ['references', 'bibliography', 'works cited', 'reference list']
APPENDIX_KEYWORDS = ['appendix', 'appendices']


# ═══════════════════════════════════════════════════════════
# AI CLIENT
# ═══════════════════════════════════════════════════════════

def get_ai_client():
    return OpenAI(
        api_key=settings.OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1"
    )


# ═══════════════════════════════════════════════════════════
# DOCUMENT READER
# Reads every element — paragraphs AND tables
# ═══════════════════════════════════════════════════════════

def read_docx_structure(file_obj):
    doc = DocxDocument(file_obj)
    elements = []

    for block in doc.element.body:
        tag = block.tag.split('}')[-1]

        if tag == 'p':
            for p in doc.paragraphs:
                if p._element is block:
                    # Capture any embedded images in this paragraph BEFORE the
                    # text, so figures aren't silently dropped from the rebuild.
                    blips = block.findall('.//' + qn('a:blip'))
                    for blip in blips:
                        rId = blip.get(qn('r:embed'))
                        if not rId:
                            continue
                        try:
                            image_part = doc.part.related_parts[rId]
                        except KeyError:
                            continue
                        extent = block.find('.//' + qn('wp:extent'))
                        elements.append({
                            'type': 'image',
                            'image_bytes': image_part.blob,
                            'content_type': getattr(image_part, 'content_type', ''),
                            'width_emu': int(extent.get('cx')) if extent is not None else None,
                            'height_emu': int(extent.get('cy')) if extent is not None else None,
                        })
                    if p.text.strip():
                        elements.append({
                            'type': 'paragraph',
                            'text': p.text.strip(),
                            'style': p.style.name if p.style is not None else 'Normal'
                        })
                    break

        elif tag == 'tbl':
            for table in doc.tables:
                if table._element is block:
                    table_data = []
                    for row in table.rows:
                        row_data = [cell.text.strip() for cell in row.cells]
                        table_data.append(row_data)
                    if table_data:
                        elements.append({
                            'type': 'table',
                            'data': table_data
                        })
                    break

    return elements


# ═══════════════════════════════════════════════════════════
# HEADING LEVEL DETECTOR
# ═══════════════════════════════════════════════════════════

def get_heading_level(style_name, text):
    style_lower = style_name.lower()
    text_lower = text.lower().strip()
    stripped = text.strip()

    if 'heading 1' in style_lower:
        return 1
    elif 'heading 2' in style_lower:
        return 2
    elif 'heading 3' in style_lower:
        return 3
    elif 'heading 4' in style_lower:
        return 4
    elif 'title' in style_lower:
        return 1

    # Manually-typed TOC lines ("Chapter One....3") are never real headings
    if re.search(r'\.{2,}\s*[ivxlc\d]+\s*$', stripped, re.IGNORECASE):
        return 0

    # A real heading is short and doesn't end like a sentence.
    # "Chapter Five presents the summary of findings..." must NOT qualify —
    # it's a sentence that happens to contain "conclusion", not a heading.
    looks_like_heading = (
        len(stripped) < 80
        and len(stripped.split()) <= 8
        and not stripped.endswith(('.', '!', '?', ','))
    )

    if looks_like_heading:
        if any(kw in text_lower for kw in CHAPTER_KEYWORDS + FRONT_MATTER_KEYWORDS + REFERENCE_KEYWORDS + APPENDIX_KEYWORDS):
            return 1
        if re.match(r'^\d+\.\d+\.\d+', stripped):
            return 3
        if re.match(r'^\d+\.\d+', stripped):
            return 2

    return 0


# ═══════════════════════════════════════════════════════════
# FRONT-MATTER JUNK FILTER
# Catches leftover title-page / fake-TOC lines from the original
# document so they don't get duplicated as unstyled paragraphs.
# ═══════════════════════════════════════════════════════════

def is_junk_frontmatter_line(text, cover):
    stripped = text.strip()
    lower = stripped.lower()

    if re.search(r'\.{2,}\s*[ivxlc\d]+\s*$', stripped, re.IGNORECASE):
        return True
    if lower == 'table of contents':
        return True
    if lower in REFERENCE_KEYWORDS or lower in APPENDIX_KEYWORDS:
        return True
    if lower == 'by':
        return True
    if re.match(r'^a (thesis|dissertation|project)\s+submitted', lower):
        return True
    if re.match(r'^[a-z]+,?\s+\d{4}$', lower):
        return True

    title = (cover.get('title') or '').strip().lower()
    author = (cover.get('author') or '').strip().lower()
    if title and title == lower:
        return True
    if author and author == lower:
        return True

    return False


# ═══════════════════════════════════════════════════════════
# AI METADATA DETECTION
# AI only extracts cover page info and TOC entries
# All formatting is done by hardcoded rules
# ═══════════════════════════════════════════════════════════

def detect_document_metadata(elements):
    client = get_ai_client()

    # Build compact summary for AI — headings only
    summary_lines = []
    all_heading_lines = []

    for el in elements:
        if el['type'] == 'paragraph':
            style = el.get('style', '')
            text = el.get('text', '')
            level = get_heading_level(style, text)

            # First 40 elements for cover detection
            if len(summary_lines) < 40:
                summary_lines.append(f"[{style}] {text[:100]}")

            # All headings for TOC
            if level > 0 or len(text) < 80:
                all_heading_lines.append(f"[Level {level}|{style}] {text[:100]}")

        elif el['type'] == 'table':
            all_heading_lines.append(f"[TABLE] {len(el['data'])} rows")

    summary = '\n'.join(summary_lines)
    headings = '\n'.join(all_heading_lines[:60])

    try:
        response = client.chat.completions.create(
            model="openai/gpt-6-luna",
            messages=[
                {
                    "role": "system",
                    "content": "Extract metadata from thesis documents. Return ONLY valid JSON starting with { and ending with }. No markdown. No explanation."
                },
                {
                    "role": "user",
                    "content": f"""Extract cover page info and table of contents from this thesis.

THESIS BEGINNING:
{summary}

ALL HEADINGS:
{headings}

Return ONLY this JSON:
{{
    "cover_page": {{
        "university": "university name or empty string",
        "title": "full thesis title",
        "author": "author full name",
        "degree": "Doctor of Philosophy or Masters of Science etc",
        "department": "department or faculty name",
        "supervisor": "supervisor name or empty string",
        "date": "Month Year"
    }},
    "toc_entries": [
        {{"title": "Abstract", "level": 1, "page": "i"}},
        {{"title": "Acknowledgements", "level": 1, "page": "ii"}},
        {{"title": "Table of Contents", "level": 1, "page": "iii"}},
        {{"title": "Chapter One: Introduction", "level": 1, "page": "1"}},
        {{"title": "1.1 Background to the Study", "level": 2, "page": "2"}},
        {{"title": "1.2 Statement of the Problem", "level": 2, "page": "4"}}
    ],
    "changes_summary": "Applied [STYLE] formatting: font, margins, spacing, headings, TOC, page numbering"
}}

Use real values from the thesis. List every heading in toc_entries. Change Summary should have grater than 10 things effect listed per document"""
                }
            ],
            max_tokens=3000
        )

        raw = response.choices[0].message.content.strip()
        raw = raw.replace('```json', '').replace('```', '').strip()

        start = raw.find('{')
        end = raw.rfind('}') + 1
        if start == -1 or end == 0:
            raise Exception("No JSON found")

        raw = raw[start:end]

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raw = raw.replace(',}', '}').replace(',]', ']')
            return json.loads(raw)

    except Exception as e:
        # Fallback — build basic metadata from elements directly.
        # Logged so future failures show up in Render logs instead of
        # silently producing a blank cover page.
        print(f"[detect_document_metadata] AI extraction failed: {e}")
        traceback.print_exc()

        title = ''
        author = ''
        for el in elements[:10]:
            if el['type'] == 'paragraph':
                style = el.get('style', '').lower()
                text = el.get('text', '')
                if 'title' in style and not title:
                    title = text
                elif not author and len(text) < 60 and title:
                    author = text

        return {
            "cover_page": {
                "university": "", "title": title, "author": author,
                "degree": "", "department": "", "supervisor": "", "date": ""
            },
            "toc_entries": [],
            "changes_summary": "Document formatted successfully. (AI metadata extraction failed — some cover fields may be blank.)"
        }


# ═══════════════════════════════════════════════════════════
# PAGE NUMBER HELPERS
# ═══════════════════════════════════════════════════════════

def set_page_number_format(section, fmt='decimal', start=1):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn('w:pgNumType'))
    if pgNumType is None:
        pgNumType = OxmlElement('w:pgNumType')
        sectPr.append(pgNumType)
    pgNumType.set(qn('w:fmt'), fmt)
    pgNumType.set(qn('w:start'), str(start))


def add_footer_page_number(section, show=True):
    footer = section.footer
    footer.is_linked_to_previous = False

    for para in footer.paragraphs:
        para.clear()

    if not show:
        return

    para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    run = para.add_run()

    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')

    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = ' PAGE '

    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'end')

    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)


# ═══════════════════════════════════════════════════════════
# MAIN DOCUMENT BUILDER
# python-docx reads ALL content and applies style rules
# ═══════════════════════════════════════════════════════════

def build_formatted_docx(metadata, original_elements, style_key, output_path):
    rules = STYLE_RULES.get(style_key, STYLE_RULES['apa'])
    doc = DocxDocument()

    # Force Word to recalculate all fields (TOC page numbers, PAGE fields)
    # automatically on open — removes the manual "right-click > update field" step.
    settings_el = doc.settings.element
    update_fields = OxmlElement('w:updateFields')
    update_fields.set(qn('w:val'), 'true')
    settings_el.append(update_fields)

    font_name = rules['font_name']
    font_size = rules['font_size']
    line_spacing = rules['line_spacing']
    cover = metadata.get('cover_page', {})
    toc_entries = metadata.get('toc_entries', [])

    # Default paragraph style
    normal_style = doc.styles['Normal']
    normal_style.font.name = font_name
    normal_style.font.size = Pt(font_size)

    ALIGN_MAP = {
        'center': WD_ALIGN_PARAGRAPH.CENTER,
        'right': WD_ALIGN_PARAGRAPH.RIGHT,
        'justify': WD_ALIGN_PARAGRAPH.JUSTIFY,
        'left': WD_ALIGN_PARAGRAPH.LEFT,
    }

    # ── Set margins ──
    def set_margins(sec):
        sec.top_margin = Inches(rules['margin_top'])
        sec.bottom_margin = Inches(rules['margin_bottom'])
        sec.left_margin = Inches(rules['margin_left'])
        sec.right_margin = Inches(rules['margin_right'])

    set_margins(doc.sections[0])

    # ── Write paragraph ──
    def write_para(text, rule_key='paragraph', override=None):
        r = dict(rules.get(rule_key, rules['paragraph']))
        if override:
            r.update(override)

        para = doc.add_paragraph()
        run = para.add_run(text.upper() if r.get('all_caps') else text)
        run.font.name = font_name
        run.font.size = Pt(r.get('font_size', font_size))
        run.bold = r.get('bold', False)
        run.italic = r.get('italic', False)

        para.alignment = ALIGN_MAP.get(r.get('alignment', 'left'), WD_ALIGN_PARAGRAPH.LEFT)
        para.paragraph_format.space_before = Pt(r.get('spacing_before', 0))
        para.paragraph_format.space_after = Pt(r.get('spacing_after', 0))
        para.paragraph_format.line_spacing = line_spacing

        if r.get('first_line_indent'):
            para.paragraph_format.first_line_indent = Inches(r['first_line_indent'])
        if r.get('hanging_indent'):
            para.paragraph_format.left_indent = Inches(r['hanging_indent'])
            para.paragraph_format.first_line_indent = Inches(-r['hanging_indent'])

        return para

    # ── Write table ──
    def write_table(table_data, table_number):
        if not table_data or not table_data[0]:
            return
        # Table title above (APA/Chicago style)
        write_para(f"Table {table_number}", override={
            'bold': True, 'alignment': 'left',
            'font_size': font_size,
            'spacing_before': 12, 'spacing_after': 6
        })
        num_cols = max(len(row) for row in table_data)
        t = doc.add_table(rows=len(table_data), cols=num_cols)
        t.style = 'Table Grid'
        for i, row_data in enumerate(table_data):
            for j, cell_text in enumerate(row_data):
                if j < num_cols:
                    cell = t.rows[i].cells[j]
                    cell.text = cell_text
                    for p in cell.paragraphs:
                        for r in p.runs:
                            r.font.name = font_name
                            r.font.size = Pt(font_size)
                            r.bold = (i == 0)
        # Separator after table — prevents merging
        sep = doc.add_paragraph()
        sep.paragraph_format.space_before = Pt(12)
        sep.paragraph_format.space_after = Pt(12)

    # ── Write image (figure) ──
    skipped_images = []

    def write_image(el):
        image_bytes = el.get('image_bytes')
        if not image_bytes:
            return
        max_width = Inches(6.0)  # fits inside 1" margins on Letter/A4
        width = None
        width_emu = el.get('width_emu')
        if width_emu:
            emu_width = Emu(width_emu)
            width = emu_width if emu_width < max_width else max_width
        try:
            stream = io.BytesIO(image_bytes)
            if width:
                pic_para = doc.add_picture(stream, width=width)
            else:
                pic_para = doc.add_picture(stream, width=max_width)
        except Exception:
            # Formats python-docx/Pillow can't read (e.g. legacy .wmf/.emf)
            # are skipped rather than aborting the whole document.
            skipped_images.append(el.get('content_type', 'unknown format'))
            return
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ── Write heading ──
    def write_heading(text, level=1):
        para = doc.add_heading(text, level=level)
        for run in para.runs:
            run.font.name = font_name
            run.font.size = Pt(rules.get(f'heading{level}', {}).get('font_size', font_size))
            run.bold = rules.get(f'heading{level}', {}).get('bold', True)
            run.italic = rules.get(f'heading{level}', {}).get('italic', False)
            run.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
        para.alignment = ALIGN_MAP.get(
            rules.get(f'heading{level}', {}).get('alignment', 'left'),
            WD_ALIGN_PARAGRAPH.LEFT
        )
        para.paragraph_format.space_before = Pt(rules.get(f'heading{level}', {}).get('spacing_before', 12))
        para.paragraph_format.space_after = Pt(rules.get(f'heading{level}', {}).get('spacing_after', 12))
        return para

    # ── Write TOC ──
    def write_toc():
        write_heading('TABLE OF CONTENTS', level=1)

        para = doc.add_paragraph()

        run_begin = para.add_run()
        fldChar_begin = OxmlElement('w:fldChar')
        fldChar_begin.set(qn('w:fldCharType'), 'begin')
        fldChar_begin.set(qn('w:dirty'), 'true')
        run_begin._r.append(fldChar_begin)

        run_instr = para.add_run()
        instrText = OxmlElement('w:instrText')
        instrText.set(qn('xml:space'), 'preserve')
        instrText.text = ' TOC \\o "1-3" \\h \\z \\u '
        run_instr._r.append(instrText)

        run_sep = para.add_run()
        fldChar_sep = OxmlElement('w:fldChar')
        fldChar_sep.set(qn('w:fldCharType'), 'separate')
        run_sep._r.append(fldChar_sep)

        # Placeholder text is its own normal run (a run cannot contain a run) —
        # this is what shows briefly before Word auto-updates the field on open.
        run_placeholder = para.add_run('Right-click and select Update Field to generate TOC')
        run_placeholder.font.name = font_name
        run_placeholder.font.size = Pt(font_size)
        run_placeholder.italic = True

        run_end = para.add_run()
        fldChar_end = OxmlElement('w:fldChar')
        fldChar_end.set(qn('w:fldCharType'), 'end')
        run_end._r.append(fldChar_end)

    # ════════════════════════════════════════
    # PRE-SCAN — split front matter from body
    # ════════════════════════════════════════
    first_chapter_idx = None
    for i, el in enumerate(original_elements):
        if el['type'] == 'paragraph':
            text = el.get('text', '').lower().strip()
            style = el.get('style', '')
            level = get_heading_level(style, el.get('text', ''))
            is_front = any(kw in text for kw in FRONT_MATTER_KEYWORDS)
            is_chapter = (
                level == 1
                and any(kw in text for kw in CHAPTER_KEYWORDS)
                and not is_front
            )
            if is_chapter:
                first_chapter_idx = i
                break

    front_elements = original_elements[:first_chapter_idx] if first_chapter_idx else []
    body_elements = original_elements[first_chapter_idx:] if first_chapter_idx is not None else original_elements

    # ════════════════════════════════════════
    # WORD SECTION 0 — COVER PAGE
    # ════════════════════════════════════════
    set_page_number_format(doc.sections[0], fmt='decimal', start=0)
    add_footer_page_number(doc.sections[0], show=False)

    write_para(cover.get('university', ''), override={
        'bold': True, 'alignment': 'center', 'font_size': 14, 'spacing_after': 48
    })
    write_para(cover.get('title', ''), override={
        'bold': True, 'alignment': 'center', 'font_size': 16, 'spacing_after': 24
    })
    if cover.get('author'):
        write_para(f"By\n{cover.get('author')}", override={
            'alignment': 'center', 'font_size': 12, 'spacing_after': 48
        })
    if cover.get('degree'):
        write_para(
            f"Submitted in partial fulfillment of the requirements\nfor the degree of {cover.get('degree')}",
            override={'alignment': 'center', 'font_size': 12, 'spacing_after': 12}
        )
    if cover.get('department'):
        write_para(cover.get('department'), override={
            'alignment': 'center', 'font_size': 12, 'spacing_after': 12
        })
    if cover.get('supervisor'):
        write_para(f"Supervisor: {cover.get('supervisor')}", override={
            'alignment': 'center', 'font_size': 12, 'spacing_after': 12
        })

    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_para.paragraph_format.space_before = Pt(200)
    date_run = date_para.add_run(cover.get('date', ''))
    date_run.font.name = font_name
    date_run.font.size = Pt(font_size)

    # ════════════════════════════════════════
    # WORD SECTION 1 — FRONT MATTER (Roman)
    # ════════════════════════════════════════
    front_section = doc.add_section()
    set_margins(front_section)
    set_page_number_format(front_section, fmt='lowerRoman', start=1)
    add_footer_page_number(front_section, show=True)

    write_toc()
    doc.add_page_break()

    prev_was_table_fm = False
    table_counter_fm = 0
    for el in front_elements:
        if el['type'] == 'table':
            table_counter_fm += 1
            if prev_was_table_fm:
                doc.add_paragraph().paragraph_format.space_after = Pt(24)
            write_table(el['data'], table_counter_fm)
            prev_was_table_fm = True
            continue
        if el['type'] == 'image':
            write_image(el)
            prev_was_table_fm = False
            continue
        prev_was_table_fm = False

        text = el.get('text', '')

        # Skip leftover title-page / fake-TOC lines from the original doc —
        # the real cover page and real TOC already cover this content.
        if is_junk_frontmatter_line(text, cover):
            continue

        style = el.get('style', '')
        level = get_heading_level(style, text)
        if level == 1 and len(doc.paragraphs) > 5:
            doc.add_page_break()
        if level == 1:
            write_heading(text, 1)
        elif level == 2:
            write_heading(text, 2)
        elif level == 3:
            write_heading(text, 3)
        else:
            write_para(text, 'paragraph')

    # ════════════════════════════════════════
    # WORD SECTION 2 — BODY (Arabic)
    # ════════════════════════════════════════
    body_section = doc.add_section()
    set_margins(body_section)
    set_page_number_format(body_section, fmt='decimal', start=1)
    add_footer_page_number(body_section, show=True)

    in_references = False
    table_counter = 0
    prev_was_table = False
    chapter_count = 0
    prev_level = 0

    for el in body_elements:
        if el['type'] == 'table':
            table_counter += 1
            if prev_was_table:
                doc.add_paragraph().paragraph_format.space_after = Pt(24)
            write_table(el['data'], table_counter)
            prev_was_table = True
            continue
        if el['type'] == 'image':
            write_image(el)
            prev_was_table = False
            continue
        prev_was_table = False
        text = el.get('text', '')
        style = el.get('style', '')
        text_lower = text.lower().strip()
        level = get_heading_level(style, text)

        is_reference_heading = any(kw in text_lower for kw in REFERENCE_KEYWORDS) and level == 1 and chapter_count > 0
        is_appendix_heading  = any(kw in text_lower for kw in APPENDIX_KEYWORDS)  and level == 1 and chapter_count > 0
        is_chapter_heading   = level == 1 and not is_reference_heading and not is_appendix_heading

        if is_reference_heading:
            if prev_level == 0:
                doc.add_page_break()
            in_references = True
        elif is_appendix_heading:
            if prev_level == 0:
                doc.add_page_break()
        elif is_chapter_heading:
            if prev_level == 0:
                if chapter_count > 0:
                    doc.add_page_break()
                chapter_count += 1

        if level == 1:
            write_heading(text, 1)
        elif level == 2:
            write_heading(text, 2)
        elif level == 3:
            write_heading(text, 3)
        else:
            if in_references:
                write_para(text, 'reference_entry')
            else:
                write_para(text, 'paragraph')

        prev_level = level if level > 0 else 0

    # ════════════════════════════════════════
    # SAVE
    # ════════════════════════════════════════
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)
    return skipped_images

# ═══════════════════════════════════════════════════════════
# VIEWS
# ═══════════════════════════════════════════════════════════

@login_required
def upload(request):
    user_credit, _ = UserCredit.objects.get_or_create(user=request.user)
    if user_credit.credits <= 0:
        return redirect('payments:pricing')

    error = None
    if request.method == 'POST':
        thesis_file = request.FILES.get('thesis')
        citation_style = request.POST.get('citation_style', 'apa')
        allowed_styles = {value for value, _label in STYLE_CHOICES}
        max_file_size = 25 * 1024 * 1024

        if thesis_file is None:
            error = 'Choose a Word document to upload.'
        elif not thesis_file.name.lower().endswith('.docx'):
            error = 'Only .docx Word documents are supported.'
        elif thesis_file.size > max_file_size:
            error = 'The document must be 25 MB or smaller.'
        elif citation_style not in allowed_styles:
            error = 'Choose one of the supported citation styles.'
        else:
            try:
                # A .docx file is a ZIP package containing the main Word document.
                # This rejects renamed PDFs and arbitrary files before processing.
                with zipfile.ZipFile(thesis_file) as archive:
                    if 'word/document.xml' not in archive.namelist():
                        raise zipfile.BadZipFile('Missing Word document content')
                thesis_file.seek(0)
            except (zipfile.BadZipFile, OSError):
                error = 'This file is not a valid .docx Word document.'

        if error:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'status': 'error', 'message': error}, status=400)
        else:
            doc = Document.objects.create(
                user=request.user,
                original_file=thesis_file,
                university=citation_style,
                status='uploaded'
            )

            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({
                    'status': 'success',
                    'redirect_url': reverse('formatter:processing', kwargs={'doc_id': doc.id})
                })

            return redirect('formatter:processing', doc_id=doc.id)

    return render(request, 'formatter/upload.html', {
        'style_choices': STYLE_CHOICES,
        'credits': user_credit.credits,
        'error': error,
    })

@login_required
def processing(request, doc_id):
    # Claim the document in a short transaction. The row lock ensures that
    # concurrent refreshes cannot both start the same formatting job.
    with transaction.atomic():
        doc = get_object_or_404(
            Document.objects.select_for_update(),
            id=doc_id,
            user=request.user,
        )
        should_process = doc.status == 'uploaded'
        if should_process:
            user_credit = UserCredit.objects.select_for_update().filter(
                user=request.user
            ).first()
            if user_credit is None or user_credit.credits <= 0:
                doc.status = 'failed'
                doc.changes_summary = (
                    'You do not have enough credits to process this document. '
                    'Your credit was not deducted.'
                )
                doc.save(update_fields=['status', 'changes_summary'])
                should_process = False
            else:
                doc.status = 'processing'
                doc.save(update_fields=['status'])

    if should_process:
        tmp_path = None
        try:
            with doc.original_file.open('rb') as f:
                original_elements = read_docx_structure(f)

            metadata = detect_document_metadata(original_elements)
            style_key = doc.university or 'apa'

            # Use a unique temporary path so concurrent jobs for different
            # documents cannot overwrite one another's output.
            with tempfile.NamedTemporaryFile(
                prefix=f'thesis_{doc.id}_',
                suffix='.docx',
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name

            skipped_images = build_formatted_docx(
                metadata, original_elements, style_key, tmp_path
            )

            with open(tmp_path, 'rb') as f:
                doc.formatted_file.save(
                    f'doc_{doc.id}_formatted.docx',
                    ContentFile(f.read()),
                    save=False,
                )

            summary = metadata.get(
                'changes_summary',
                'Document formatted successfully.',
            )
            if skipped_images:
                summary += (
                    f" Note: {len(skipped_images)} embedded image(s) could not be "
                    f"converted (unsupported format) and were left out. Please "
                    f"re-insert these manually if needed."
                )

            # Completion and credit deduction are one database transaction.
            # A failed transaction cannot leave a completed document uncharged
            # or deduct a credit without recording completion.
            with transaction.atomic():
                locked_doc = Document.objects.select_for_update().get(
                    id=doc.id,
                    user=request.user,
                )
                user_credit = UserCredit.objects.select_for_update().get(
                    user=request.user
                )

                if locked_doc.status != 'processing':
                    raise RuntimeError('Document is no longer eligible for completion.')
                if user_credit.credits <= 0:
                    raise RuntimeError('No credits remain for this formatting job.')

                user_credit.credits -= 1
                user_credit.save(update_fields=['credits', 'updated_at'])

                locked_doc.formatted_file = doc.formatted_file.name
                locked_doc.changes_summary = summary
                locked_doc.status = 'completed'
                locked_doc.save(update_fields=['changes_summary', 'status', 'formatted_file'])

        except Exception:
            logger.exception(
                "Document formatting failed for document_id=%s user_id=%s",
                doc_id,
                request.user.id,
            )
            # Keep internal tracebacks in server logs, never in the user's page.
            Document.objects.filter(
                id=doc_id,
                user=request.user,
                status='processing',
            ).update(
                status='failed',
                changes_summary=(
                    'We could not format this document. Your credit was not '
                    'deducted. Please check that the file is a valid Word '
                    'document and try again. If the problem continues, contact support.'
                ),
            )
            try:
                if doc.formatted_file:
                    doc.formatted_file.delete(save=False)
            except Exception:
                logger.exception(
                    "Could not clean up formatted file for document_id=%s",
                    doc_id,
                )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    logger.exception(
                        "Could not remove temporary file for document_id=%s",
                        doc_id,
                    )

    doc.refresh_from_db()
    return render(request, 'formatter/processing.html', {'doc': doc})

@login_required
def result(request, doc_id):
    doc = get_object_or_404(Document, id=doc_id, user=request.user)
    return render(request, 'formatter/result.html', {'doc': doc})
