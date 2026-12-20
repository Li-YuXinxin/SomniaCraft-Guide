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
   - `content/prompts/text/` — 提示词
   - `content/prompts/image/` — 生图提示词
   - `content/worldbook/` — 世界书
   - `content/characters/<存档名>/<地图名>/` — 角色档案（例如 `content/characters/原版NPC/柳溪/`）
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
   recommended: true （可选，标为推荐；卡片显示「⭐ 推荐」并排在分类/组别最前）
   bundle: 搭配组名称 （可选，多个文件写相同值表示适合搭配使用；卡片显示「🧩 搭配组名称」）
   bundle_color: green （可选，搭配组标签颜色；预设：blue / green / orange / red / purple / pink / teal / gray，也可填 #7c3aed 这样的十六进制颜色，不填默认 blue）
   updated: 2026-12-13
   actions:
     - 复制正文
     - 下载 Markdown
     - 下载 TXT
     - 下载 JSON
   ---
   ```
   > **说明**：`actions` 属性用于控制详情页顶部的操作按钮显示。不写 `actions` 则默认隐藏所有按钮。

   **角色档案目录与 JSON 说明**：
   - 文件放在 `content/characters/<存档名>/<地图名>/` 下。`content/characters/` 下的一级文件夹都是存档，自动扫描并按文件夹名排序，无需改代码配置；存档名会显示在角色档案页顶部的存档下拉框中。
   - 二级文件夹是地图分类，由文件夹名决定。实际使用的地图文件夹：柳溪、绿洲之泉、温登堡、圣米舒诺、虎斑湾、太阳谷、苏拉尼岛、布莱切斯特、常青港、树影斑驳山、贝格利亨福德、科珀代尔、圣西果亚、栗树岭、托马朗、恋爱之城、渡鸦之森、北港、悦诗绿境、吉比角、安达里昂、遗忘山谷、诡奇小镇、微光溪流、托尔托萨、月亮木工厂；另有 `未分类` 兜底分组。无效地图文件夹会归入 `未分类` 并给出构建警告；没有任何有效数据的空存档不会展示。
   - 页面顶部先通过下拉框选择一个存档（默认记住上次选择，没有记录时选第一个），再按当前存档内有数据的地图、`家庭`/`角色` 类型和家庭筛选；切换存档会重置这些筛选。
   - 不同存档可以使用相同的地图名，数据互不影响。
   - 每个家庭只需要一个 `某家庭.md` 和一个同名 `某家庭.json`。md 只读 YAML（`title`、`description`、`author`、`updated`），正文忽略。
   - 家庭 JSON 的 `家庭资料` 生成 1 张家庭卡片；`角色设定` 数组中的每个对象生成 1 张成员卡片（标题取 `角色名称`）。
   - 同目录下没有 `家庭资料`、只有 `角色设定` 的 JSON 视为独立角色 JSON，按 `角色名称` 匹配并覆盖家庭成员；匹配不到时作为独立成员卡片显示。
   - 独立角色 JSON 存在同名 `.md` 时，会读取该 md 的 `author`、`description`、`updated` 作为卡片元信息（不覆盖 `title`）。
   - 可以在 md 的 frontmatter 中用 `bind_roles` 列表把这份 md 的 `author`、`description`、`updated` 绑定到同目录 JSON 角色设定中的指定角色（按 `角色名称` 匹配，只绑定角色卡片、不绑定家庭卡片、不覆盖标题）：
     ```yaml
     bind_roles:
       - 角色名称1
       - 角色名称2
     ```
     如果这份 md 同时与同目录的家庭 JSON 同名，会同时绑定家庭和 `bind_roles` 中的角色；`bind_roles` 中的角色在该目录找不到时，仍按原有同名 md 规则处理。
   - 当独立角色 JSON 没有对应的家庭 JSON 时，会根据 md 倒推家庭卡片：家庭名取 md 文件名（不含扩展名）。同名 md（无 `bind_roles`）会把该 JSON 的角色归入单人家庭；含 `bind_roles` 的 md 会把命中的多个角色 JSON 合并为同一家庭。角色卡片上会显示可点击的「所属家庭」，家庭详情页按 `## 家庭名` / `### 字段`、`## 角色名` / `### 字段` 的结构展示角色信息。
   - 倒推家庭导出的 JSON 使用固定模板（`家庭资料` 的五个字段保持为空，角色的模板字段齐全后合并进 `角色设定`）。
   - 独立角色 JSON 不限制文件名；家庭 JSON 必须与 md 同名。
   - 卡片上的 `家庭` / `角色` 彩色标签由系统自动生成，不再在 YAML 中手写 `tag` 或 `group`。

3. **生成网页**：
   - 双击运行根目录下的 **`生成网页.bat`**（或 `生成网页并上传 GitHub.bat`）。
   - 脚本会自动解析 `content/` 下的所有文件、合并 `groups.json` 中的组别描述，并更新生成 `SomniaCraft使用指南.html` 以及 `docs/index.html`。

---

### 三、 首页更新日志

在 `content/changelog/` 目录下新建 Markdown 文件即可添加一条更新日志：

```markdown
---
title: 2026-12-16 更新说明
date: 2026-12-16
---

日志正文，支持 Markdown 渲染。
```

- 按 `date` 从新到旧排序；`date` 缺失时依次回退 `updated`、文件名日期和文件修改日期。
- 首页“更新日志”默认只展开最新一条，其余折叠，点击标题可展开/折叠。
- `content/changelog/` 下的文件只用于首页更新日志，不进入资料库栏目、统计、搜索和“最近收录”。

---

### 四、 组别与描述配置 (`groups.json`)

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

### 五、 重要注意事项

1. **不要直接修改最终生成的 HTML**：`index.template.html` 是网页骨架模板，所有的样式和脚本逻辑都在此维护；最终网页由 Python 脚本编译生成。
2. **环境要求**：生成网页需要电脑安装有 **Python 3**（构建脚本会自动处理 Markdown 解析、JSON 附件绑定等）。普通访客或用户只需直接双击打开生成的 `.html` 网页即可，无需任何环境。
3. **附件支持**：
   - 世界书通常会附带 `.json` 文件，直接放在同名 `.md` 文件旁边即可自动被识别并绑定。
   - 世界书存在同名 JSON 时，详情页正文、复制正文、下载 Markdown/TXT 和搜索内容均由 JSON 的 `book.sections` 重建（每个 section 以 `title` 作标题 + `content`；如果 `title` 与 `content` 开头重复则跳过生成的 `title`）；没有同名 JSON 或 JSON 解析失败时回退显示 md 正文。
   - 导出的 Markdown 与 TXT 文件会自动剔除头部的 YAML 属性，只保留纯正文内容。
