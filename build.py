
import base64
import json
import mimetypes
import re
import sys
from pathlib import Path
from urllib.parse import unquote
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

OUTPUT_FILES = [
    ROOT / "SomniaCraft使用指南.html",   # 本地双击打开用
    ROOT / "docs" / "index.html",        # GitHub Pages 发布目录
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
    "others": "其他资料",
    "tutorials": "使用教程",
}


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

    for line in lines[1:end_index]:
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
        else:
            metadata[key] = strip_yaml_value(value)
            current_list_key = None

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


def detect_category(metadata, section, doc_type):
    category = str(metadata.get("category", "")).strip()

    if section == "prompts" and doc_type == "text":
        if category not in TEXT_CATEGORIES:
            log(f"[分类提醒] 文字提示词分类无效：{category or '未填写'}")
            return "未分类"

    if section == "prompts" and doc_type == "image":
        return category or "生图提示词"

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

def replace_markdown_images(markdown, markdown_path, warnings):
    """
    将 Markdown 正文中引用的本地图片替换成 Data URI。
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

        data_uri = file_to_data_uri(path)

        if not data_uri:
            return match.group(0)

        return f"![{alt}]({data_uri})"

    return pattern.sub(replace, markdown)


# ============================================================
# 七、DOCX 内容提取
# ============================================================

def docx_image_data_uri(document, relationship_id):
    """
    根据 DOCX 图片关系 ID 读取图片，并转换成 Data URI。
    """

    try:
        relationship = document.part.related_parts.get(relationship_id)

        if relationship is None:
            return None

        blob = relationship.blob
        content_type = relationship.content_type or "image/png"

        encoded = base64.b64encode(blob).decode("ascii")

        return f"data:{content_type};base64,{encoded}"

    except Exception as exc:
        log(f"[DOCX 图片提取失败] {exc}")
        return None


def docx_paragraph_to_html(paragraph, document):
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
                        data_uri = docx_image_data_uri(
                            document,
                            relationship_id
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
                        data_uri = docx_image_data_uri(
                            document,
                            relationship_id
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
                        data_uri = docx_image_data_uri(
                            document,
                            relationship_id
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


def docx_table_to_html(table, document):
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
                    docx_paragraph_to_html(paragraph, document)
                )

            for nested_table in cell.tables:
                cell_content.append(
                    docx_table_to_html(nested_table, document)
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



def docx_to_html(docx_path):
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
                html = docx_paragraph_to_html(block, document)

                if html:
                    output.append(html)

            elif isinstance(block, Table):
                output.append(
                    docx_table_to_html(block, document)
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

def parse_markdown(path, warnings):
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
        doc_type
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

    updated = str(
        metadata.get("updated") or ""
    ).strip()

    body = replace_markdown_images(
        body,
        path,
        warnings
    )

    preview_data = None

    if doc_type == "image" and metadata.get("preview"):
        preview_path = safe_relative_path(
            metadata.get("preview"),
            path
        )

        if preview_path and not isinstance(preview_path, str):
            preview_data = file_to_data_uri(preview_path)

    video_data = process_video(
        metadata.get("video"),
        path
    )

    # 世界书 JSON 附件
    json_attachment = None

    if section == "worldbook":
        json_path = find_attachment(path, [".json"])

        if json_path:
            json_attachment = make_attachment(json_path)

    # 教程 DOCX / DOC 附件
    docx_attachment = None
    doc_attachment = None
    docx_content_html = ""

    if section == "tutorials":
        docx_path = find_attachment(path, [".docx"])
        doc_path = find_attachment(path, [".doc"])

        if docx_path:
            docx_attachment = make_attachment(docx_path)
            docx_content_html = docx_to_html(docx_path)

        elif doc_path:
            doc_attachment = make_attachment(doc_path)

    item = {
        "id": relative_path.with_suffix("").as_posix(),
        "title": title,
        "category": category,
        "group": group,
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


# ============================================================
# 十一、构建网站
# ============================================================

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
    documents = []

    markdown_files = sorted(
        CONTENT_DIR.rglob("*.md")
    )

    print(f"\n发现 Markdown 文件：{len(markdown_files)} 个")

    seen_ids = set()

    for path in markdown_files:
        print(f"[解析] {path.relative_to(ROOT)}")

        item = parse_markdown(path, warnings)

        if not item:
            continue

        if item["id"] in seen_ids:
            warnings.append(
                f"重复文档 ID：{item['id']}"
            )
            continue

        seen_ids.add(item["id"])
        documents.append(item)

    # 检查文字提示词分类
    print("\n检查文字提示词分类：")

    for item in documents:
        if item["section"] == "prompts" and item["type"] == "text":
            print(f"  {item['category']}：{item['title']}")

    # 加载组别描述配置
    groups_config = {}
    groups_file = ROOT / "groups.json"

    if groups_file.exists():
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
                                entry["image"] = file_to_data_uri(image_path)
                            else:
                                print(f"[警告] 组别图片不存在：{image_ref}")
                    else:
                        entry["text"] = str(value or "").strip()

                    groups_config[section][name] = entry
        except Exception as e:
            print(f"[警告] 读取 groups.json 失败: {e}")

    # 注入 JSON 数据
    data_json = json.dumps(
        {
            "documents": documents,
            "groups": groups_config
        },
        ensure_ascii=False,
        separators=(",", ":")
    )


    output_html = template.replace(
        "__DATA__",
        data_json
    )

    for output_file in OUTPUT_FILES:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(
            output_html,
            encoding="utf-8"
        )

    # 关闭 GitHub Pages 的 Jekyll 处理，
    # 否则提示词里的 {{...}} 等写法可能被 Liquid 当成模板解析。
    (ROOT / "docs" / ".nojekyll").touch()

    print("\n" + "=" * 60)
    print("构建完成！")
    print(f"文档数量：{len(documents)}")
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
