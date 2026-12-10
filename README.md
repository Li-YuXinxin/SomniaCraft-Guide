
Sims 4 AI 指南
==============================

一、如何打开网站

双击 Sims4_AI指南.html 即可打开网站。

在线网址：https://li-yuxinxin.github.io/SomniaCraft-Guide/

二、如何添加资料

1. 将资料整理为 Markdown（.md）格式。
2. 在文件开头填写资料信息。
3. 将 MD 文件放进对应的 content 文件夹。
4. 双击“生成网页.bat”。
5. 重新打开 Sims4_AI指南.html。

三、资料分类

content/
    prompts/       提示词
    tutorials/     教程
    worldbooks/    世界书、JSON
    characters/    人物模板

四、资料信息格式

---
id: unique-id
title: 资料标题
category: 提示词
author: 作者昵称
updated: 2026-11-28
tags: 标签1, 标签2
---

五、附件

图片、JSON 等附件放入 attachments 文件夹。

正文中可以使用相对路径链接，例如：

[下载 JSON 附件](../../attachments/example.json)

六、重要说明

1. index.template.html 是网页模板，不要把它改名为最终网页。
2. Sims4_AI指南.html 是生成后的网页。
3. 新增资料后需要重新运行生成网页.bat。
4. 导入 MD 功能只保存到当前浏览器，不会自动修改原始 MD 文件。
5. 收藏和导入资料保存在浏览器本地，建议定期备份。
6. 分享网站时，建议将整个项目文件夹压缩发送。
7. 生成网页需要电脑安装 Python 3。
8. 访客只需要打开生成后的 HTML，不需要安装 Python。
