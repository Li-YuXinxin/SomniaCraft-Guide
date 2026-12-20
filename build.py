
import base64
import hashlib
import json
import mimetypes
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, quote
from html import escape

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph


# ============================================================
# 一、路径配置
# ============================================================

ROOT = Path(__file__).resolve().parent

TEMPLATE_FILE = ROOT / "index.template.html"
CONTENT_DIR = ROOT / "content"
ASSET_DIR = ROOT / "assets"
IMAGE_DIR = ASSET_DIR / "images"
VIDEO_DIR = ASSET_DIR / "videos"

DOCS_DIR = ROOT / "docs"
DOCS_ASSET_DIR = DOCS_DIR / "assets"

ROOT_OUTPUT_FILE = ROOT / "SomniaCraft使用指南.html"   # 本地双击打开用
DOCS_OUTPUT_FILE = DOCS_DIR / "index.html"             # GitHub Pages 发布目录

OUTPUT_FILES = [
    ROOT_OUTPUT_FILE,
    DOCS_OUTPUT_FILE,
]


# ============================================================
# 二、固定分类
# ============================================================

TEXT_CATEGORIES = [
    "故事剧情",
    "一起聊聊",
    "梦游",
    "事件生成",
    "梦境私语",
    "听TA说话",
    "织梦广场",
    "截图对话",
    "宠物心声",
    "SOBU",
    "织梦剧情",
    "自动气泡",
    "织梦墙",
    "线下互动",
    "自订对话",
    "自主织梦墙",
    "醒觉SOBU",
    "醒觉梦境设置"
]


SECTION_NAMES = {
    "config": "工坊设置",
    "prompts": "提示词",
    "worldbook": "世界书",
    "characters": "角色档案",
    "others": "其他资料",
    "tutorials": "使用教程",
}


# 角色档案：固定地图列表（文件夹名和筛选按钮名共用）
CHARACTER_MAPS = [
    "柳溪",
    "绿洲之泉",
    "温登堡",
    "圣米舒诺",
    "虎斑湾",
    "太阳谷",
    "苏拉尼岛",
    "布莱切斯特",
    "常青港",
    "树影斑驳山",
    "贝格利亨福德",
    "科珀代尔",
    "圣西果亚",
    "栗树岭",
    "托马朗",
    "恋爱之城",
    "渡鸦之森",
    "北港",
    "悦诗绿境",
    "吉比角",
    "安达里昂",
    "遗忘山谷",
    "诡奇小镇",
    "微光溪流",
    "托尔托萨",
    "月亮木工厂",
]

CHARACTER_UNCLASSIFIED_MAP = "未分类"

CHARACTER_TAGS = ["家庭", "角色"]


# 详情页支持的操作按钮白名单
# md 文件 frontmatter 中 actions 列表只能写这些名称，
# 未列出的按钮默认隐藏。
ALLOWED_ACTIONS = {
    "复制正文",
    "下载 Markdown",
    "下载 TXT",
    "下载 JSON",
    "下载 DOCX",
    "下载 DOC",
}


# ============================================================
# 三、通用工具
# ============================================================

def log(message):
    print(message)


def safe_read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except Exception as exc:
        log(f"[读取失败] {path}: {exc}")
        return ""


def file_to_data_uri(path):
    path = Path(path)

    if not path.exists() or not path.is_file():
        return None

    mime, _ = mimetypes.guess_type(str(path))
    mime = mime or "application/octet-stream"

    try:
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    except Exception as exc:
        log(f"[文件转换失败] {path}: {exc}")
        return None


def file_to_base64(path):
    path = Path(path)

    if not path.exists() or not path.is_file():
        return None

    try:
        return base64.b64encode(path.read_bytes()).decode("ascii")
    except Exception as exc:
        log(f"[附件读取失败] {path}: {exc}")
        return None


def get_mime(path):
    mime, _ = mimetypes.guess_type(str(path))
    return mime or "application/octet-stream"


class MediaStore:
    """
    图片处理模式：

      inline   - 根目录 HTML 使用，图片转 Data URI（保持原有行为）
      external - docs/index.html 使用，图片复制到 docs/assets 并返回相对 URL
    """

    def __init__(self, mode="inline"):
        self.mode = mode
        self.used = set()

    def image_uri(self, path):
        path = Path(path)

        if not path.exists() or not path.is_file():
            return None

        if self.mode == "inline":
            return file_to_data_uri(path)

        try:
            data = path.read_bytes()
        except Exception as exc:
            log(f"[图片读取失败] {path}: {exc}")
            return None

        return self._store_bytes(data, resolved_path=path)

    def image_uri_from_bytes(self, data, content_type=None):
        if self.mode == "inline":
            mime = (content_type or "image/png").split(";")[0].strip()
            encoded = base64.b64encode(data).decode("ascii")
            return f"data:{mime};base64,{encoded}"

        return self._store_bytes(data, content_type=content_type)

    def _store_bytes(self, data, resolved_path=None, content_type=None):
        try:
            root = ROOT.resolve()
            root_assets = (ROOT / "assets").resolve()
            rel = None

            if resolved_path is not None:
                resolved = Path(resolved_path).resolve()

                # 原来就在 assets 下的图片，保留原相对路径
                if resolved == root_assets or root_assets in resolved.parents:
                    rel = resolved.relative_to(root).as_posix()

            # 没有原路径的图片（如 DOCX 内嵌图）按内容哈希命名
            if rel is None:
                digest = hashlib.sha1(data).hexdigest()[:20]
                extension = ""

                if content_type:
                    extension = mimetypes.guess_extension(
                        content_type.split(";")[0].strip()
                    ) or ""

                if not extension and resolved_path is not None:
                    extension = Path(resolved_path).suffix

                if not extension:
                    extension = ".bin"

                if not extension.startswith("."):
                    extension = "." + extension

                rel = f"assets/generated/{digest}{extension.lower()}"

            dest = DOCS_DIR / rel
            dest.parent.mkdir(parents=True, exist_ok=True)

            if not dest.exists() or dest.read_bytes() != data:
                dest.write_bytes(data)

            self.used.add(rel)
            return quote(rel, safe="/")

        except Exception as exc:
            log(f"[图片外置失败] {resolved_path or '内存图片'}: {exc}")
            return None


def safe_relative_path(reference, markdown_path):
    """
    将 frontmatter 中的相对路径转换成项目内的真实路径。

    支持：
      ../images/example.png
      ../videos/example.mp4
      assets/images/example.png

    不允许访问项目目录以外的文件。
    """

    if not reference:
        return None

    reference = unquote(str(reference).strip())

    if reference.startswith(("http://", "https://", "data:")):
        return reference

    reference = reference.replace("\\", "/")

    # 资源目录的快捷写法
    if reference.startswith("../images/"):
        candidate = IMAGE_DIR / reference[len("../images/"):]

    elif reference.startswith("../videos/"):
        candidate = VIDEO_DIR / reference[len("../videos/"):]

    elif reference.startswith("assets/"):
        candidate = ROOT / reference

    else:
        candidate = markdown_path.parent / reference

    try:
        candidate = candidate.resolve()
        root = ROOT.resolve()

        if candidate != root and root not in candidate.parents:
            log(f"[安全限制] 拒绝访问项目目录外文件：{reference}")
            return None

        return candidate

    except Exception:
        return None


# ============================================================
# 四、Frontmatter 解析
# ============================================================

def parse_frontmatter(text):
    """
    支持简单 YAML：
      title: 标题
      category: 分类
      type: text
      description: 描述
      tags:
        - 标签1
        - 标签2

    不依赖 PyYAML。
    """

    metadata = {}
    body = text

    if not text.startswith("---"):
        return metadata, body

    lines = text.splitlines()

    if not lines or lines[0].strip() != "---":
        return metadata, body

    end_index = None

    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            end_index = index
            break

    if end_index is None:
        return metadata, body

    current_list_key = None
    index = 1

    while index < end_index:
        line = lines[index]
        index += 1

        if not line.strip() or line.lstrip().startswith("#"):
            continue

        list_match = re.match(r"^\s*-\s*(.*)$", line)

        if list_match and current_list_key:
            metadata.setdefault(current_list_key, []).append(
                strip_yaml_value(list_match.group(1))
            )
            continue

        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)

        if not match:
            continue

        key = match.group(1).strip()
        value = match.group(2).strip()

        if not value:
            metadata[key] = []
            current_list_key = key
            continue

        current_list_key = None

        # 支持 YAML 多行引号字符串："..." 或 '...'
        if value[0] in ('"', "'"):
            quote = value[0]

            if len(value) >= 2 and value.endswith(quote) and not value[:-1].endswith("\\"):
                metadata[key] = strip_yaml_value(value)
                continue

            pieces = [value[1:]]
            closed = False

            while index < end_index:
                next_line = lines[index]
                index += 1
                stripped_right = next_line.rstrip()

                if stripped_right.endswith(quote) and not stripped_right[:-1].endswith("\\"):
                    pieces.append(stripped_right[:-1])
                    closed = True
                    break

                pieces.append(next_line)

            joined = "\n".join(pieces)

            if closed:
                metadata[key] = joined.strip("\n")
            else:
                metadata[key] = strip_yaml_value(value)

            continue

        # 支持 YAML 块字符串：| 与 >
        if value in ("|", "|-", "|+", ">", ">-", ">+"):
            block_lines = []
            block_indent = None

            while index < end_index:
                next_line = lines[index]

                if not next_line.strip():
                    block_lines.append("")
                    index += 1
                    continue

                indent = len(next_line) - len(next_line.lstrip(" "))

                if indent == 0:
                    break

                if block_indent is None:
                    block_indent = indent

                block_lines.append(next_line[min(indent, block_indent):])
                index += 1

            if value.startswith(">"):
                metadata[key] = " ".join(part.strip() for part in block_lines if part.strip())
            else:
                metadata[key] = "\n".join(block_lines).strip("\n")

            continue

        metadata[key] = strip_yaml_value(value)

    body = "\n".join(lines[end_index + 1:])

    return metadata, body


def strip_yaml_value(value):
    value = str(value).strip()

    if len(value) >= 2:
        if (value[0] == value[-1]) and value[0] in ("'", '"'):
            value = value[1:-1]

    return value


# ============================================================
# 五、分类识别
# ============================================================

def detect_type(metadata, relative_path):
    value = str(metadata.get("type", "")).lower().strip()

    if value in ("text", "image"):
        return value

    path_text = relative_path.as_posix().lower()

    if "/prompts/image/" in f"/{path_text}/":
        return "image"

    if "/prompts/text/" in f"/{path_text}/":
        return "text"

    return ""


def detect_section(relative_path):
    parts = relative_path.parts

    if len(parts) < 2:
        return "others"

    folder = parts[1].lower()

    if folder in SECTION_NAMES:
        return folder

    return "others"


def detect_category(metadata, section, doc_type, relative_path=None):
    category = str(metadata.get("category", "")).strip()

    if section == "prompts" and doc_type == "text":
        if category not in TEXT_CATEGORIES:
            log(f"[分类提醒] 提示词分类无效：{category or '未填写'}")
            return "未分类"

    if section == "prompts" and doc_type == "image":
        return category or "生图提示词"

    if section == "characters":
        map_folder = ""

        if relative_path is not None and len(relative_path.parts) > 4:
            map_folder = relative_path.parts[3].strip()

        if map_folder not in CHARACTER_MAPS:
            log(
                "[地图分类提醒] 无效地图文件夹："
                f"{map_folder or '未填写'}"
                f"（{relative_path.as_posix() if relative_path else '未知文件'}）"
            )
            return "未分类"

        return map_folder

    return category or SECTION_NAMES.get(section, "其他资料")


def parse_actions(metadata):
    """
    解析 frontmatter 的 actions 列表，返回详情页要显示的按钮名集合。

    支持写法（frontmatter）：
        actions:
          - 复制正文
          - 下载 JSON

    未写 actions 时返回空集合，即所有按钮默认隐藏。
    白名单外的条目会被忽略并提醒。
    """

    raw = metadata.get("actions", [])

    if isinstance(raw, str):
        raw = [raw]

    if not isinstance(raw, list):
        return []

    result = []

    for action in raw:
        name = str(action).strip()

        if not name:
            continue

        if name not in ALLOWED_ACTIONS:
            log(f"[actions 提醒] 未知按钮名：{name}")
            continue

        if name not in result:
            result.append(name)

    return result


# ============================================================
# 六、Markdown 图片处理
# ============================================================

def replace_markdown_images(markdown, markdown_path, warnings, media):
    """
    将 Markdown 正文中引用的本地图片替换成 Data URI 或外置文件 URL。
    """

    pattern = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")

    def replace(match):
        alt = match.group(1)
        reference = match.group(2).strip()

        path = safe_relative_path(reference, markdown_path)

        if isinstance(path, str):
            return match.group(0)

        if not path or not path.exists():
            warnings.append(f"Markdown 图片不存在：{reference}")
            return match.group(0)

        image_uri = media.image_uri(path)

        if not image_uri:
            return match.group(0)

        return f"![{alt}]({image_uri})"

    return pattern.sub(replace, markdown)


# ============================================================
# 七、DOCX 内容提取
# ============================================================

def docx_image_uri(document, relationship_id, media):
    """
    根据 DOCX 图片关系 ID 读取图片，
    按当前构建模式返回 Data URI 或外置文件 URL。
    """

    try:
        relationship = document.part.related_parts.get(relationship_id)

        if relationship is None:
            return None

        blob = relationship.blob
        content_type = relationship.content_type or "image/png"

        return media.image_uri_from_bytes(blob, content_type)

    except Exception as exc:
        log(f"[DOCX 图片提取失败] {exc}")
        return None


def docx_paragraph_to_html(paragraph, document, media):
    """
    按 XML 中的实际顺序处理段落内容。

    这样文字、图片、换行可以尽量保持 Word 原来的顺序。
    """

    output = []

    paragraph_style = ""

    try:
        style_name = paragraph.style.name.lower()
        if "heading" in style_name:
            match = re.search(r"(\d+)", style_name)
            level = int(match.group(1)) if match else 2
            level = max(1, min(level, 6))
            paragraph_style = f"h{level}"
    except Exception:
        pass

    for child in paragraph._p:
        tag = child.tag

        # 普通文字运行节点
        if tag == qn("w:r"):
            run_html = []

            for node in child.iter():
                node_tag = node.tag

                # 文字
                if node_tag == qn("w:t"):
                    value = node.text or ""
                    run_html.append(escape(value))

                # 换行
                elif node_tag in (qn("w:br"), qn("w:cr")):
                    run_html.append("<br>")

                # 图片
                elif node_tag == qn("a:blip"):
                    relationship_id = node.get(qn("r:embed"))

                    if relationship_id:
                        data_uri = docx_image_uri(
                            document,
                            relationship_id,
                            media
                        )

                        if data_uri:
                            run_html.append(
                                '<img class="docx-image" '
                                f'src="{data_uri}" '
                                'alt="Word 文档图片" loading="lazy">'
                            )

            content = "".join(run_html)

            if content:
                properties = child.find(qn("w:rPr"))

                bold = False
                italic = False
                underline = False

                if properties is not None:
                    bold = properties.find(qn("w:b")) is not None
                    italic = properties.find(qn("w:i")) is not None
                    underline = properties.find(qn("w:u")) is not None

                if bold:
                    content = f"<strong>{content}</strong>"

                if italic:
                    content = f"<em>{content}</em>"

                if underline:
                    content = f"<u>{content}</u>"

                run_html.append("") if False else None
                output.append(content)

        # 超链接
        elif tag == qn("w:hyperlink"):
            hyperlink_html = []

            for node in child.iter():
                if node.tag == qn("w:t"):
                    hyperlink_html.append(escape(node.text or ""))

                elif node.tag == qn("a:blip"):
                    relationship_id = node.get(qn("r:embed"))

                    if relationship_id:
                        data_uri = docx_image_uri(
                            document,
                            relationship_id,
                            media
                        )

                        if data_uri:
                            hyperlink_html.append(
                                '<img class="docx-image" '
                                f'src="{data_uri}" alt="Word 文档图片">'
                            )

            output.append("".join(hyperlink_html))

        # 独立图片节点或其他包含图片的结构
        else:
            for node in child.iter():
                if node.tag == qn("a:blip"):
                    relationship_id = node.get(qn("r:embed"))

                    if relationship_id:
                        data_uri = docx_image_uri(
                            document,
                            relationship_id,
                            media
                        )

                        if data_uri:
                            output.append(
                                '<img class="docx-image" '
                                f'src="{data_uri}" alt="Word 文档图片">'
                            )

    content = "".join(output)

    if not content.strip():
        return ""

    if paragraph_style:
        return f"<{paragraph_style}>{content}</{paragraph_style}>"

    return f"<p>{content}</p>"


def docx_table_to_html(table, document, media):
    """
    提取 DOCX 表格。
    单元格中的段落和图片也会处理。
    """

    rows_html = []

    for row in table.rows:
        cells_html = []

        for cell in row.cells:
            cell_content = []

            for paragraph in cell.paragraphs:
                cell_content.append(
                    docx_paragraph_to_html(paragraph, document, media)
                )

            for nested_table in cell.tables:
                cell_content.append(
                    docx_table_to_html(nested_table, document, media)
                )

            cells_html.append(
                "<td>" + "".join(cell_content) + "</td>"
            )

        rows_html.append(
            "<tr>" + "".join(cells_html) + "</tr>"
        )

    return (
        '<div class="docx-table-wrap">'
        '<table class="docx-table">'
        + "".join(rows_html)
        + "</table></div>"
    )



def iter_docx_blocks(document):
    """
    按照 DOCX 文档中的原始顺序遍历段落和表格。
    """

    body = document._element.body

    for child in body.iterchildren():

        if child.tag == qn("w:p"):
            yield Paragraph(child, document)

        elif child.tag == qn("w:tbl"):
            yield Table(child, document)



def docx_to_html(docx_path, media):
    """
    将 DOCX 内容转换为可直接嵌入网页的 HTML。

    支持：
    - 段落
    - 标题
    - 基础文字格式
    - 图片
    - 表格
    - 表格中的图片
    - 段落与表格的原始顺序
    """

    try:
        document = Document(str(docx_path))

        output = []

        for block in iter_docx_blocks(document):

            if isinstance(block, Paragraph):
                html = docx_paragraph_to_html(block, document, media)

                if html:
                    output.append(html)

            elif isinstance(block, Table):
                output.append(
                    docx_table_to_html(block, document, media)
                )

        return "\n".join(output)

    except Exception as exc:
        log(f"[DOCX 解析失败] {docx_path.name}: {exc}")
        return ""


# ============================================================
# 八、附件读取
# ============================================================

def find_attachment(markdown_path, extensions):
    """
    查找与 Markdown 同名的附件。
    """

    for extension in extensions:
        candidate = markdown_path.with_suffix(extension)

        if candidate.exists():
            return candidate

    return None


def make_attachment(path):
    if not path:
        return None

    encoded = file_to_base64(path)

    if not encoded:
        return None

    return {
        "name": path.name,
        "base64": encoded,
        "mime": get_mime(path),
    }


def make_bytes_attachment(name, data, mime="application/json"):
    return {
        "name": name,
        "base64": base64.b64encode(data).decode("ascii"),
        "mime": mime,
    }


def extract_worldbook_markdown(json_path):
    """
    从 SomniaCraft 世界书 JSON 中提取 section 内容，
    重建为用于页面渲染、复制和下载的 Markdown 文本。
    """

    raw = safe_read_text(json_path)

    if not raw:
        raise ValueError("JSON 读取失败或为空")

    data = json.loads(raw)

    if not isinstance(data, dict):
        raise ValueError("JSON 顶层不是对象")

    book = data.get("book")

    if not isinstance(book, dict):
        raise ValueError("缺少 book 对象")

    sections = book.get("sections")

    if not isinstance(sections, list):
        raise ValueError("缺少 book.sections 数组")

    blocks = []

    def normalize_heading(value):
        text = str(value or "").strip()
        text = re.sub(r"^\s*#{1,6}\s*", "", text)
        text = re.sub(r"[*_`~]", "", text).strip()

        # 忽略开头的序号：阿拉伯数字或中文数字 + 常见分隔符
        text = re.sub(
            r"^\s*(?:\d+|[一二三四五六七八九十百千零〇两]+)\s*[\.、,，:：)）]\s*",
            "",
            text
        ).strip()

        text = text.lower()
        text = re.sub(r"\s+", "", text)
        text = re.sub(
            r"[，,。.、：:；;！!？?（）()\[\]【】《》<>“”\"'‘’·—\-_/\\|~`*#]+",
            "",
            text
        )
        return text

    def process_content_lines(lines, remove_index):
        remaining = [
            line
            for index, line in enumerate(lines)
            if index != remove_index
        ]

        # 找出正文中已有的 Markdown 标题最小级别，用于整体挂到章节标题下方
        heading_levels = []
        in_fence = False

        for line in remaining:
            stripped = line.strip()

            if stripped.startswith("```"):
                in_fence = not in_fence
                continue

            if in_fence:
                continue

            match = re.match(r"^(#{1,6})\s+(.+)$", stripped)

            if match:
                heading_levels.append(len(match.group(1)))

        min_heading_level = min(heading_levels) if heading_levels else None
        processed = []
        in_fence = False

        for line in remaining:
            stripped = line.strip()

            if stripped.startswith("```"):
                in_fence = not in_fence
                processed.append(line)
                continue

            if in_fence:
                processed.append(line)
                continue

            heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped)

            if heading_match:
                level = len(heading_match.group(1))
                heading_text = heading_match.group(2)

                if min_heading_level is not None:
                    new_level = 3 + (level - min_heading_level)
                else:
                    new_level = 3

                new_level = max(3, min(new_level, 6))
                processed.append("#" * new_level + " " + heading_text)
                continue

            # 纯文本编号小标题（例如 1.1 使用目的）转为三级标题
            numbered_match = re.match(
                r"^(\d+(?:\.\d+)+)\s+(.+)$",
                stripped
            )

            if numbered_match:
                parts = numbered_match.group(1).split(".")
                new_level = max(3, min(6, 1 + len(parts)))
                processed.append("#" * new_level + " " + stripped)
                continue

            processed.append(line)

        while processed and not processed[0].strip():
            processed.pop(0)

        while processed and not processed[-1].strip():
            processed.pop()

        return "\n".join(processed)

    for section in sections:
        if not isinstance(section, dict):
            continue

        title = str(section.get("title") or "").strip()
        content = str(section.get("content") or "").strip()
        content_lines = content.splitlines()
        first_index = None
        first_line = ""

        for index, line in enumerate(content_lines):
            if line.strip():
                first_index = index
                first_line = line.strip()
                break

        title_repeated = bool(
            title
            and first_line
            and normalize_heading(title) == normalize_heading(first_line)
        )

        heading_text = ""
        remove_index = None

        if title_repeated:
            heading_text = re.sub(
                r"^\s*#{1,6}\s*",
                "",
                first_line
            ).strip()
            heading_text = re.sub(
                r"^[*_`~]+|[*_`~]+$",
                "",
                heading_text
            ).strip() or title
            remove_index = first_index
        elif title:
            heading_text = title

        processed_content = process_content_lines(
            content_lines,
            remove_index
        )

        if heading_text:
            blocks.append(f"## {heading_text}")

        if processed_content:
            blocks.append(processed_content)

    if not blocks:
        raise ValueError("book.sections 没有可显示内容")

    return "\n\n".join(blocks)


# ============================================================
# 九、视频处理
# ============================================================

def process_video(reference, markdown_path):
    if not reference:
        return None

    reference = str(reference).strip()

    if reference.startswith(("http://", "https://")):
        return reference

    path = safe_relative_path(reference, markdown_path)

    if not path or isinstance(path, str):
        return None

    if not path.exists():
        log(f"[视频不存在] {reference}")
        return None

    return file_to_data_uri(path)


# ============================================================
# 十、单个 Markdown 文档解析
# ============================================================

def parse_markdown(path, warnings, media=None):
    if media is None:
        media = MediaStore("inline")

    raw = safe_read_text(path)

    if not raw:
        return None

    metadata, body = parse_frontmatter(raw)

    relative_path = path.relative_to(ROOT)

    section = detect_section(relative_path)
    doc_type = detect_type(metadata, relative_path)

    category = detect_category(
        metadata,
        section,
        doc_type,
        relative_path
    )

    title = str(
        metadata.get("title") or path.stem
    ).strip()

    author = str(
        metadata.get("author") or "未注明"
    ).strip()

    description = str(
        metadata.get("description") or ""
    ).strip()

    group = str(
        metadata.get("group") or ""
    ).strip()

    recommended_value = str(
        metadata.get("recommended") or ""
    ).strip().lower()

    recommended = recommended_value in ("true", "1", "yes", "y", "是")

    bundle = str(
        metadata.get("bundle") or ""
    ).strip()

    bundle_color = str(
        metadata.get("bundle_color") or ""
    ).strip()

    updated = str(
        metadata.get("updated") or ""
    ).strip()

    raw_tag = metadata.get("tag", "")

    if isinstance(raw_tag, list):
        raw_tag = raw_tag[0] if raw_tag else ""

    tag = str(raw_tag or "").strip()

    # 世界书 JSON 附件与正文提取
    json_attachment = None
    worldbook_json_markdown = None

    if section == "worldbook":
        json_path = find_attachment(path, [".json"])

        if json_path:
            json_attachment = make_attachment(json_path)

            try:
                worldbook_json_markdown = extract_worldbook_markdown(json_path)
            except Exception as exc:
                warnings.append(
                    "世界书 JSON 解析失败，已回退 md 正文："
                    f"{json_path.relative_to(ROOT)}（{exc}）"
                )

    if section == "worldbook" and worldbook_json_markdown is not None:
        body = replace_markdown_images(
            worldbook_json_markdown,
            path,
            warnings,
            media
        )
    else:
        body = replace_markdown_images(
            body,
            path,
            warnings,
            media
        )

    preview_data = None

    if doc_type == "image" and metadata.get("preview"):
        preview_path = safe_relative_path(
            metadata.get("preview"),
            path
        )

        if preview_path and not isinstance(preview_path, str):
            preview_data = media.image_uri(preview_path)

    video_data = process_video(
        metadata.get("video"),
        path
    )

    # 教程 DOCX / DOC 附件
    docx_attachment = None
    doc_attachment = None
    docx_content_html = ""

    if section == "tutorials":
        docx_path = find_attachment(path, [".docx"])
        doc_path = find_attachment(path, [".doc"])

        if docx_path:
            docx_attachment = make_attachment(docx_path)
            docx_content_html = docx_to_html(docx_path, media)

        elif doc_path:
            doc_attachment = make_attachment(doc_path)

    item = {
        "id": relative_path.with_suffix("").as_posix(),
        "title": title,
        "category": category,
        "group": group,
        "recommended": recommended,
        "bundle": bundle,
        "bundle_color": bundle_color,
        "tag": tag,
        "actions": parse_actions(metadata),
        "author": author,
        "description": description,
        "updated": updated,
        "type": doc_type,
        "section": section,
        "filename": path.name,
        "content": body,
        "raw": raw,
        "preview_data": preview_data,
        "video_data": video_data,
        "json_attachment": json_attachment,
        "docx_attachment": docx_attachment,
        "doc_attachment": doc_attachment,
        "docx_content_html": docx_content_html,
    }

    return item


def json_field_text(value):
    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, indent=2).strip()

    return str(value).strip()


def build_json_fields(obj, exclude=()):
    fields = []

    if not isinstance(obj, dict):
        return fields

    excluded = set(exclude)

    for key, value in obj.items():
        key_text = str(key)

        if key_text in excluded:
            continue

        text = json_field_text(value)

        if not text:
            continue

        fields.append({
            "label": key_text,
            "value": text,
        })

    return fields


def fields_search_text(title, fields):
    parts = [str(title or "")]

    for field in fields:
        parts.append(str(field.get("label") or ""))
        parts.append(str(field.get("value") or ""))

    return "\n".join(parts).strip()


def safe_download_name(value, fallback="未命名角色"):
    name = re.sub(r'[\\/:*?"<>|\r\n]+', "_", str(value or "")).strip().strip(".")
    return name or fallback


DERIVED_FAMILY_FIELDS = {
    "家庭背景": "",
    "发展方向": "",
    "禁忌事项": "",
    "家庭前情摘要": "",
    "AI 总结家庭摘要": "",
}

DERIVED_ROLE_FIELDS = {
    "sim_id": "",
    "角色名称": "",
    "整体个性": "",
    "说话方式": "",
    "心声风格": "",
    "发文风格": "",
    "心情叙述风格": "",
    "AI 总结与群聊印象": "",
    "补充背景": "",
    "禁忌": "",
}


def build_derived_family_json_data(role_objects):
    """按固定模板把多个角色对象合并成家庭 JSON 结构。"""

    roles = []

    for obj in role_objects:
        normalized = dict(DERIVED_ROLE_FIELDS)

        if isinstance(obj, dict):
            normalized.update(obj)

        roles.append(normalized)

    return {
        "家庭资料": dict(DERIVED_FAMILY_FIELDS),
        "角色设定": roles,
    }


def parse_bind_roles(metadata):
    """
    解析 md frontmatter 的 bind_roles 列表。

    支持写法：
        bind_roles:
          - 角色名称1
          - 角色名称2
    """

    raw = metadata.get("bind_roles", [])

    if isinstance(raw, str):
        raw = [raw]

    if not isinstance(raw, list):
        return []

    result = []

    for role_name in raw:
        name = str(role_name).strip()

        if name and name not in result:
            result.append(name)

    return result


def apply_character_metadata(card, metadata):
    """把 md 的 author/description/updated 元信息应用到已生成的卡片上。"""

    author = str(metadata.get("author") or "").strip()
    description = str(metadata.get("description") or "").strip()
    updated = str(metadata.get("updated") or "").strip()

    if author:
        card["author"] = author

    if description:
        card["description"] = description

    if updated:
        card["updated"] = updated


def build_character_cards(warnings):
    """
    将 content/characters/<存档>/<地图>/<家庭>.md 与配套 JSON 展开为多张卡片：

      - 存档：content/characters/ 下的一级文件夹，自动扫描
      - 家庭卡片：来自同名家庭 JSON 的 家庭资料
      - 成员卡片：来自 角色设定 数组中的每个对象
      - 独立角色 JSON 按 角色名称 匹配并覆盖成员卡片内容
      - 匹配不到的独立角色 JSON 生成独立的成员卡片
    """

    characters_dir = CONTENT_DIR / "characters"

    if not characters_dir.exists():
        return []

    allowed_maps = set(CHARACTER_MAPS) | {CHARACTER_UNCLASSIFIED_MAP}
    cards = []

    save_dirs = sorted(
        [path for path in characters_dir.iterdir() if path.is_dir()],
        key=lambda path: path.name
    )

    targets = []

    for save_dir in save_dirs:
        save_name = save_dir.name.strip()
        map_dirs = sorted(
            [path for path in save_dir.iterdir() if path.is_dir()],
            key=lambda path: path.name
        )

        for map_dir in map_dirs:
            targets.append((save_name, map_dir))

    for save_name, map_dir in targets:
        map_name = map_dir.name.strip()

        if map_name in allowed_maps:
            category = map_name
        else:
            category = CHARACTER_UNCLASSIFIED_MAP
            warnings.append(
                "角色档案地图文件夹不在固定列表，已归入未分类："
                f"{map_dir.relative_to(ROOT)}"
            )

        md_files = sorted(map_dir.glob("*.md"), key=lambda path: path.name)
        json_files = sorted(map_dir.glob("*.json"), key=lambda path: path.name)

        family_records = {}
        standalone_records = []

        for json_path in json_files:
            raw_json = safe_read_text(json_path)

            if not raw_json:
                warnings.append(
                    f"角色 JSON 读取失败或为空：{json_path.relative_to(ROOT)}"
                )
                continue

            try:
                data = json.loads(raw_json)
            except Exception as exc:
                warnings.append(
                    f"角色 JSON 解析失败：{json_path.relative_to(ROOT)}（{exc}）"
                )
                continue

            if not isinstance(data, dict):
                warnings.append(
                    f"角色 JSON 顶层不是对象，已跳过：{json_path.relative_to(ROOT)}"
                )
                continue

            if isinstance(data.get("家庭资料"), dict):
                md_path = json_path.with_suffix(".md")

                if md_path.exists():
                    family_records[md_path] = (json_path, data)
                else:
                    warnings.append(
                        "家庭 JSON 找不到同名 md，已跳过："
                        f"{json_path.relative_to(ROOT)}"
                    )
            elif isinstance(data.get("角色设定"), list):
                standalone_records.append((json_path, data))
            else:
                warnings.append(
                    "角色 JSON 缺少 家庭资料 或 角色设定，已跳过："
                    f"{json_path.relative_to(ROOT)}"
                )

        md_infos = {}

        for md_path in md_files:
            raw_md = safe_read_text(md_path)
            metadata, _ = parse_frontmatter(raw_md or "")
            md_infos[md_path] = {
                "metadata": metadata,
                "bind_roles": parse_bind_roles(metadata),
            }

        role_names_in_map = set()

        for _json_path, data in list(family_records.values()) + standalone_records:
            roles = data.get("角色设定")

            if not isinstance(roles, list):
                continue

            for obj in roles:
                if isinstance(obj, dict):
                    name = json_field_text(obj.get("角色名称"))
                    if name:
                        role_names_in_map.add(name)

        binding_md_paths = {
            md_path
            for md_path, info in md_infos.items()
            if info["bind_roles"]
        }
        matched_binding_md_paths = {
            md_path
            for md_path in binding_md_paths
            if any(
                name in role_names_in_map
                for name in md_infos[md_path]["bind_roles"]
            )
        }
        fallback_binding_md_paths = binding_md_paths - matched_binding_md_paths
        consumed_md_paths = set()
        map_cards = []
        member_cards_by_name = {}
        role_obj_by_card = {}
        standalone_cards_by_json = {}

        for md_path in md_files:
            record = family_records.get(md_path)

            if not record:
                continue

            json_path, data = record
            metadata = md_infos[md_path]["metadata"]

            family_title = str(metadata.get("title") or md_path.stem).strip()
            description = str(metadata.get("description") or "").strip()
            author = str(metadata.get("author") or "未注明").strip()
            updated = str(metadata.get("updated") or "").strip()

            relative_md = md_path.relative_to(ROOT)
            base_id = relative_md.with_suffix("").as_posix()
            family_id = base_id

            family_fields = build_json_fields(data.get("家庭资料"))
            family_card = {
                "id": base_id + "#family",
                "title": family_title,
                "save": save_name,
                "category": category,
                "group": family_title,
                "family_id": family_id,
                "family_title": family_title,
                "character_type": "家庭",
                "tag": "家庭",
                "actions": [],
                "author": author,
                "description": description,
                "updated": updated,
                "type": "character",
                "section": "characters",
                "filename": md_path.name,
                "content": "",
                "raw": "",
                "preview_data": None,
                "video_data": None,
                "json_attachment": make_attachment(json_path),
                "docx_attachment": None,
                "doc_attachment": None,
                "docx_content_html": "",
                "fields": family_fields,
                "search_text": fields_search_text(family_title, family_fields),
            }

            map_cards.append(family_card)
            consumed_md_paths.add(md_path)

            roles = data.get("角色设定")

            if roles is None:
                continue

            if not isinstance(roles, list):
                warnings.append(
                    "家庭 JSON 的 角色设定 不是数组，已忽略："
                    f"{json_path.relative_to(ROOT)}"
                )
                continue

            for index, obj in enumerate(roles):
                if not isinstance(obj, dict):
                    warnings.append(
                        f"家庭 JSON 的角色设定第 {index + 1} 项不是对象，已跳过："
                        f"{json_path.relative_to(ROOT)}"
                    )
                    continue

                role_name = json_field_text(obj.get("角色名称"))

                if not role_name:
                    role_name = f"{md_path.stem}-成员{index + 1}"
                    warnings.append(
                        f"家庭成员缺少 角色名称，已使用 {role_name} 兜底："
                        f"{json_path.relative_to(ROOT)}"
                    )

                fields = build_json_fields(
                    obj,
                    exclude=("角色名称", "sim_id")
                )
                payload = json.dumps(
                    {"角色设定": [obj]},
                    ensure_ascii=False,
                    indent=2
                )
                attachment = make_bytes_attachment(
                    f"{safe_download_name(role_name)}.json",
                    payload.encode("utf-8")
                )
                member_card = {
                    "id": f"{base_id}#member-{index}",
                    "title": role_name,
                    "save": save_name,
                    "category": category,
                    "group": family_title,
                    "family_id": family_id,
                    "family_title": family_title,
                    "character_type": "角色",
                    "tag": "角色",
                    "actions": [],
                    "author": author,
                    "description": description,
                    "updated": updated,
                    "type": "character",
                    "section": "characters",
                    "filename": md_path.name,
                    "content": "",
                    "raw": "",
                    "preview_data": None,
                    "video_data": None,
                    "json_attachment": attachment,
                    "docx_attachment": None,
                    "doc_attachment": None,
                    "docx_content_html": "",
                    "fields": fields,
                    "search_text": fields_search_text(role_name, fields),
                }

                map_cards.append(member_card)
                member_cards_by_name.setdefault(role_name, []).append(member_card)
                role_obj_by_card[id(member_card)] = obj

        standalone_new_cards = []

        for json_path, data in standalone_records:
            roles = data.get("角色设定")

            if not isinstance(roles, list):
                continue

            attachment = make_attachment(json_path)
            relative_json = json_path.relative_to(ROOT)
            same_md_path = json_path.with_suffix(".md")
            same_md_info = md_infos.get(same_md_path)
            use_same_md = bool(
                same_md_info
                and (
                    not same_md_info["bind_roles"]
                    or same_md_path in fallback_binding_md_paths
                )
            )
            produced_cards = []

            for index, obj in enumerate(roles):
                if not isinstance(obj, dict):
                    warnings.append(
                        f"独立角色 JSON 的角色设定第 {index + 1} 项不是对象，已跳过："
                        f"{relative_json}"
                    )
                    continue

                role_name = json_field_text(obj.get("角色名称"))

                if not role_name:
                    role_name = json_path.stem or "未命名角色"
                    warnings.append(
                        f"独立角色缺少 角色名称，已使用 {role_name} 兜底："
                        f"{relative_json}"
                    )

                fields = build_json_fields(
                    obj,
                    exclude=("角色名称", "sim_id")
                )
                matches = member_cards_by_name.get(role_name, [])

                if matches:
                    if len(matches) > 1:
                        warnings.append(
                            "独立角色 JSON 角色名称匹配到多个家庭成员，已替换第一个："
                            f"{role_name}（{relative_json}）"
                        )

                    target = matches[0]
                    target["title"] = role_name
                    target["fields"] = fields
                    target["search_text"] = fields_search_text(role_name, fields)
                    target["json_attachment"] = attachment
                    role_obj_by_card[id(target)] = obj
                    produced_cards.append(target)
                    continue

                standalone_id = (
                    f"{relative_json.with_suffix('').as_posix()}#role-{index}"
                )
                standalone_card = {
                    "id": standalone_id,
                    "title": role_name,
                    "save": save_name,
                    "category": category,
                    "group": "",
                    "family_id": "",
                    "family_title": "",
                    "character_type": "角色",
                    "tag": "角色",
                    "actions": [],
                    "author": "未注明",
                    "description": "",
                    "updated": "",
                    "type": "character",
                    "section": "characters",
                    "filename": json_path.name,
                    "content": "",
                    "raw": "",
                    "preview_data": None,
                    "video_data": None,
                    "json_attachment": attachment,
                    "docx_attachment": None,
                    "doc_attachment": None,
                    "docx_content_html": "",
                    "fields": fields,
                    "search_text": fields_search_text(role_name, fields),
                }

                standalone_new_cards.append(standalone_card)
                produced_cards.append(standalone_card)
                role_obj_by_card[id(standalone_card)] = obj

            standalone_cards_by_json[json_path] = produced_cards

            if use_same_md:
                for card in produced_cards:
                    apply_character_metadata(card, same_md_info["metadata"])
                consumed_md_paths.add(same_md_path)

        map_cards.extend(standalone_new_cards)

        for md_path in matched_binding_md_paths:
            info = md_infos[md_path]
            matched_cards = []
            missing_roles = []

            for role_name in info["bind_roles"]:
                matches = [
                    card
                    for card in map_cards
                    if card.get("character_type") == "角色"
                    and card.get("title") == role_name
                ]

                if matches:
                    matched_cards.extend(matches)
                else:
                    missing_roles.append(role_name)

            for card in matched_cards:
                apply_character_metadata(card, info["metadata"])

            consumed_md_paths.add(md_path)

            for role_name in missing_roles:
                warnings.append(
                    "md 的 bind_roles 未找到对应角色："
                    f"{role_name}（{md_path.relative_to(ROOT)}）"
                )

        for md_path in md_files:
            if md_path in family_records:
                continue

            info = md_infos[md_path]
            bind_roles = info["bind_roles"]

            if bind_roles:
                member_cards = []

                for role_name in bind_roles:
                    for card in map_cards:
                        if (
                            card.get("character_type") == "角色"
                            and card.get("title") == role_name
                            and not card.get("family_id")
                            and card not in member_cards
                        ):
                            member_cards.append(card)
            else:
                same_json_path = md_path.with_suffix(".json")
                member_cards = [
                    card
                    for card in standalone_cards_by_json.get(same_json_path, [])
                    if not card.get("family_id")
                ]

            if not member_cards:
                continue

            metadata = info["metadata"]
            family_title = md_path.stem
            relative_md = md_path.relative_to(ROOT)
            base_id = relative_md.with_suffix("").as_posix()
            family_id = base_id
            family_card_id = base_id + "#family"

            role_objects = []

            for card in member_cards:
                obj = role_obj_by_card.get(id(card))

                if obj is None:
                    obj = {"角色名称": card.get("title", "")}

                role_objects.append(obj)

            payload = json.dumps(
                build_derived_family_json_data(role_objects),
                ensure_ascii=False,
                indent=2
            )
            attachment = make_bytes_attachment(
                f"{safe_download_name(family_title, '未命名家庭')}.json",
                payload.encode("utf-8")
            )
            family_card = {
                "id": family_card_id,
                "title": family_title,
                "save": save_name,
                "category": category,
                "group": family_title,
                "family_id": family_id,
                "family_title": family_title,
                "character_type": "家庭",
                "tag": "家庭",
                "actions": [],
                "author": str(metadata.get("author") or "未注明").strip(),
                "description": str(metadata.get("description") or "").strip(),
                "updated": str(metadata.get("updated") or "").strip(),
                "type": "character",
                "section": "characters",
                "filename": md_path.name,
                "content": "",
                "raw": "",
                "preview_data": None,
                "video_data": None,
                "json_attachment": attachment,
                "docx_attachment": None,
                "doc_attachment": None,
                "docx_content_html": "",
                "fields": [],
                "search_text": fields_search_text(family_title, []),
            }

            for card in member_cards:
                card["family_id"] = family_id
                card["family_title"] = family_title
                card["group"] = family_title

            first_member_index = min(
                (
                    index
                    for index, card in enumerate(map_cards)
                    if any(card is member for member in member_cards)
                ),
                default=len(map_cards)
            )
            map_cards.insert(first_member_index, family_card)

        for md_path in md_files:
            if md_path in consumed_md_paths:
                continue

            if md_path in binding_md_paths:
                warnings.append(
                    "md 的 bind_roles 未找到对应角色，且缺少同名家庭 JSON，已跳过："
                    f"{md_path.relative_to(ROOT)}"
                )
            else:
                warnings.append(
                    "角色档案缺少同名家庭 JSON，已跳过："
                    f"{md_path.relative_to(ROOT)}"
                )

        cards.extend(map_cards)

    return cards


# ============================================================
# 十一、构建网站
# ============================================================

def build_documents(markdown_files, media, warnings, verbose=False):
    documents = []
    seen_ids = set()

    for path in markdown_files:
        if verbose:
            print(f"[解析] {path.relative_to(ROOT)}")

        item = parse_markdown(path, warnings, media)

        if not item:
            continue

        if item["id"] in seen_ids:
            warnings.append(
                f"重复文档 ID：{item['id']}"
            )
            continue

        seen_ids.add(item["id"])
        documents.append(item)

    return documents


def parse_changelog_date(metadata, path):
    date_value = str(
        metadata.get("date") or metadata.get("updated") or ""
    ).strip()

    if date_value:
        return date_value

    match = re.search(r"(\d{4})[-_/]?(\d{1,2})[-_/]?(\d{1,2})", path.stem)

    if match:
        year, month, day = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"

    try:
        return datetime.fromtimestamp(
            path.stat().st_mtime
        ).strftime("%Y-%m-%d")
    except Exception:
        return ""


def build_changelogs(media, warnings):
    changelog_dir = CONTENT_DIR / "changelog"

    if not changelog_dir.exists():
        return []

    logs = []

    for path in sorted(changelog_dir.rglob("*.md")):
        raw = safe_read_text(path)

        if not raw:
            continue

        metadata, body = parse_frontmatter(raw)
        title = str(metadata.get("title") or path.stem).strip()
        date = parse_changelog_date(metadata, path)

        body = replace_markdown_images(
            body,
            path,
            warnings,
            media
        )

        logs.append({
            "id": path.relative_to(ROOT).with_suffix("").as_posix(),
            "title": title,
            "date": date,
            "filename": path.name,
            "content": body,
        })

    logs.sort(
        key=lambda item: (item["date"] or "", item["filename"]),
        reverse=True
    )

    return logs


def load_groups_config(media):
    groups_config = {}
    groups_file = ROOT / "groups.json"

    if not groups_file.exists():
        return groups_config

    try:
        with open(groups_file, "r", encoding="utf-8") as f:
            raw_groups = json.load(f)

        for section, entries in raw_groups.items():
            groups_config[section] = {}

            for name, value in entries.items():
                entry = {"text": "", "image": None}

                if isinstance(value, dict):
                    entry["text"] = str(value.get("text") or "").strip()
                    image_ref = str(value.get("image") or "").strip()

                    if image_ref:
                        image_path = ROOT / image_ref

                        if image_path.exists() and image_path.is_file():
                            entry["image"] = media.image_uri(image_path)
                        else:
                            print(f"[警告] 组别图片不存在：{image_ref}")
                else:
                    entry["text"] = str(value or "").strip()

                groups_config[section][name] = entry
    except Exception as e:
        print(f"[警告] 读取 groups.json 失败: {e}")

    return groups_config


def cleanup_docs_assets(used_paths):
    """
    删除 docs/assets 中本次构建不再引用的旧图片。
    """
    if not DOCS_ASSET_DIR.exists():
        return 0

    used_abs = {(DOCS_DIR / rel).resolve() for rel in used_paths}
    entries = list(DOCS_ASSET_DIR.rglob("*"))
    removed = 0

    for path in entries:
        if path.is_file() and path.resolve() not in used_abs:
            try:
                path.unlink()
                removed += 1
            except Exception as exc:
                print(f"[警告] 清理旧图片失败：{path}: {exc}")

    directories = sorted(
        (path for path in entries if path.is_dir()),
        key=lambda path: len(path.parts),
        reverse=True
    )

    for directory in directories:
        try:
            directory.rmdir()
        except OSError:
            pass

    try:
        DOCS_ASSET_DIR.rmdir()
    except OSError:
        pass

    return removed


def make_data_json(documents, groups_config, changelogs=None):
    return json.dumps(
        {
            "documents": documents,
            "groups": groups_config,
            "changelogs": changelogs or []
        },
        ensure_ascii=False,
        separators=(",", ":")
    )


def main():
    print("=" * 60)
    print("SomniaCraft 使用指南 - 网站构建")
    print("=" * 60)

    if not TEMPLATE_FILE.exists():
        print("[错误] 找不到 index.template.html")
        return

    if not CONTENT_DIR.exists():
        print("[错误] 找不到 content 文件夹")
        return

    template = safe_read_text(TEMPLATE_FILE)

    if "__DATA__" not in template:
        print("[错误] 模板中没有找到 __DATA__ 数据占位符")
        return

    warnings = []

    all_markdown_files = sorted(
        CONTENT_DIR.rglob("*.md")
    )

    markdown_files = []
    character_markdown_count = 0
    changelog_markdown_count = 0

    for path in all_markdown_files:
        relative_parts = path.relative_to(CONTENT_DIR).parts

        if relative_parts and relative_parts[0].lower() == "characters":
            character_markdown_count += 1
        elif relative_parts and relative_parts[0].lower() == "changelog":
            changelog_markdown_count += 1
        else:
            markdown_files.append(path)

    print(
        f"\n发现 Markdown 文件：{len(markdown_files)} 个"
        f"（另有角色档案 md {character_markdown_count} 个，"
        f"更新日志 md {changelog_markdown_count} 个）"
    )

    # 根目录 HTML：所有图片内嵌为 Data URI
    media_root = MediaStore("inline")
    documents = build_documents(
        markdown_files,
        media_root,
        warnings,
        verbose=True
    )

    character_cards = build_character_cards(warnings)
    documents.extend(character_cards)

    changelogs_root = build_changelogs(media_root, warnings)

    # 检查提示词分类
    print("\n检查提示词分类：")

    for item in documents:
        if item["section"] == "prompts" and item["type"] == "text":
            print(f"  {item['category']}：{item['title']}")

    groups_root = load_groups_config(media_root)
    root_data_json = make_data_json(documents, groups_root, changelogs_root)
    root_html = template.replace("__DATA__", root_data_json)

    ROOT_OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    ROOT_OUTPUT_FILE.write_text(root_html, encoding="utf-8")

    # docs/index.html：图片外置到 docs/assets，不再内嵌 base64
    docs_warnings = []
    media_docs = MediaStore("external")
    documents_docs = build_documents(
        markdown_files,
        media_docs,
        docs_warnings
    )
    documents_docs.extend(character_cards)
    changelogs_docs = build_changelogs(media_docs, docs_warnings)

    for message in docs_warnings:
        if message not in warnings:
            warnings.append(message)

    groups_docs = load_groups_config(media_docs)
    docs_data_json = make_data_json(documents_docs, groups_docs, changelogs_docs)
    docs_html = template.replace("__DATA__", docs_data_json)

    DOCS_OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    DOCS_OUTPUT_FILE.write_text(docs_html, encoding="utf-8")

    removed_assets = cleanup_docs_assets(media_docs.used)

    # 关闭 GitHub Pages 的 Jekyll 处理，
    # 否则提示词里的 {{...}} 等写法可能被 Liquid 当成模板解析。
    (DOCS_DIR / ".nojekyll").touch()

    print("\n" + "=" * 60)
    print("构建完成！")
    print(f"文档数量：{len(documents)}")
    print(f"角色档案卡片：{len(character_cards)} 张")
    print(f"更新日志：{len(changelogs_root)} 条")
    print(f"docs 外置图片：{len(media_docs.used)} 个")

    if removed_assets:
        print(f"docs 清理旧图片：{removed_assets} 个")

    for output_file in OUTPUT_FILES:
        size_mb = output_file.stat().st_size / 1024 / 1024
        print(f"输出文件：{output_file}")
        print(f"文件大小：{size_mb:.2f} MB")

    if warnings:
        print("\n构建提醒：")

        for warning in warnings:
            print(" - " + warning)

    else:
        print("\n没有发现明显问题。")

    print("=" * 60)


if __name__ == "__main__":
    main()
