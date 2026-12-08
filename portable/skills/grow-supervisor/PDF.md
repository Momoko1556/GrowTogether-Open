# 每日课件的可选本地 PDF 渲染

模型先根据当天计划编写内容，用宿主原生文件工具生成 PDF；没有原生 PDF 工具、但支持命令行时，可用此脚本。它只渲染文件，不读取聊天、不联网、不调度、不发送附件。

用 UTF-8 保存 `today.json`，结构如下（内容由模型据当天实际计划填写）：

```json
{
  "title": "英语课件｜工作进展",
  "date": "2026-12-07",
  "sections": [
    {"heading": "今日目标", "lines": ["用两句话汇报进度（建议 10 分钟）。"]},
    {"heading": "材料与练习", "lines": ["I finished the first draft. I will send it tomorrow.", "把 first draft 换成你今天做过的事。"]},
    {"heading": "提交与验收", "lines": ["在绑定窗口发两句话；第一句说已完成事项，第二句说下一步。"]}
  ]
}
```

如宿主没有 ReportLab，可按环境规则配置该可选依赖（`python -m pip install reportlab`）。默认发现部分 Linux 系统自带的 Droid Sans Fallback TrueType 字体；其他系统可用 `--font` 指向覆盖所需字符、允许嵌入的 TrueType `.ttf`。不要用字形不能嵌入的字体，不把渲染报错当成生成成功。

```sh
python scripts/render_daily_pdf.py today.json GrowTogether-2026-12-07.pdf
```

检查名称、日期、正文与字形后，用宿主的原窗口附件工具投递。成功回执才算送达；只获得本机文件或不能从后台发文件时，明确说尚未送达。
