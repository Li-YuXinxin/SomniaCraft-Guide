SomniaCraft 使用指南与维护手册
==============================

欢迎使用 **SomniaCraft** AI 知识库与指南项目！本项目用于收录和管理 Sims 4 相关的 AI 提示词、世界书、工坊设置与使用教程。

---

### 一、 如何打开网站

- **本地浏览**：双击运行 **`生成网页.bat`** 后，打开生成的 **`SomniaCraft使用指南.html`** 即可。
- **在线预览**：[https://li-yuxinxin.github.io/SomniaCraft-Guide/](https://li-yuxinxin.github.io/SomniaCraft-Guide/)

---

### 二、 如何添加与维护资料

所有资料均以 Markdown (`.md`) 文件的形式存放在 `content/` 目录下。

1. **选择对应分类文件夹**：
   - `content/config/` — 工坊设置
   - `content/prompts/text/` — 文字提示词
   - `content/prompts/image/` — 生图提示词
   - `content/worldbook/` — 世界书
   - `content/others/` — 其他资料
   - `content/tutorials/` — 使用教程

2. **编写 Frontmatter（头部元数据）**：
   在 `.md` 文件最上方使用 YAML 格式定义资料信息：
   ```yaml
   ---
   title: 资料标题
   author: 作者昵称
   description: 资料简介（用于卡片展示和搜索）
   group: 组别名称 （可选，用于栏目内按组别筛选）
   updated: 2026-12-13
   actions:
     - 复制正文
     - 下载 Markdown
     - 下载 TXT
     - 下载 JSON
   ---
   ```
   > **说明**：`actions` 属性用于控制详情页顶部的操作按钮显示。不写 `actions` 则默认隐藏所有按钮。

3. **生成网页**：
   - 双击运行根目录下的 **`生成网页.bat`**（或 `生成网页并上传 GitHub.bat`）。
   - 脚本会自动解析 `content/` 下的所有文件、合并 `groups.json` 中的组别描述，并更新生成 `SomniaCraft使用指南.html` 以及 `docs/index.html`。

---

### 三、 组别与描述配置 (`groups.json`)

如果您希望为某个分类栏目添加**组别描述**以及**鼠标悬浮预览/点击查看大图**的图片教程，可以在项目根目录的 **`groups.json`** 中进行配置：

```json
{
    "worldbook": {
        "【原版】无国界城邦独立自治版世界观": {
            "text": "这里是组别的文字描述说明...",
            "image": "assets/images/example.png"
        }
    }
}
```
配置后，在网页对应的栏目中切换到该组别即可查看文字描述，鼠标悬浮可预览图片，单击可查看大图。

---

### 四、 重要注意事项

1. **不要直接修改最终生成的 HTML**：`index.template.html` 是网页骨架模板，所有的样式和脚本逻辑都在此维护；最终网页由 Python 脚本编译生成。
2. **环境要求**：生成网页需要电脑安装有 **Python 3**（构建脚本会自动处理 Markdown 解析、JSON 附件绑定等）。普通访客或用户只需直接双击打开生成的 `.html` 网页即可，无需任何环境。
3. **附件支持**：
   - 世界书通常会附带 `.json` 文件，直接放在同名 `.md` 文件旁边即可自动被识别并绑定。
   - 导出的 Markdown 与 TXT 文件会自动剔除头部的 YAML 属性，只保留纯正文内容。
