# Csv-plotly-chart

纯前端 CSV 折线图查看器的 **Plotly.js 实现**。这是独立实验仓库，不影响原 ECharts 版：[Csv-liner-chart](https://github.com/xilb/Csv-liner-chart)。

## 在线使用

**https://xilb.github.io/Csv-plotly-chart/**

选择或拖入 CSV 即可，文件只在浏览器内解析，不上传服务器。

## 功能

- UTF-8、GBK、GB18030、Big5、UTF-16、Latin-1 编码识别与手动切换
- X 轴自动识别数值、时间和类别；Y 轴数值列多选、搜索、全选、清空
- 0/1 数字量独立右轴，使用 `hv` 阶梯线；模拟量保留原始数值
- Plotly 统一悬浮读数、滚轮缩放、框选缩放、底部 RangeSlider、双击复位
- 导出 PNG；选择项按文件名记忆；数据预览每次加载 100 行
- 超过 20,000 点时模拟量使用 ScatterGL；数字量保留 Scatter 阶梯线
- 超过 50,000 行时抽稀，并额外保留数字量跳变前后采样点
- 支持设备日志时间 `MMDDYY HH:mm:ss:SSS`，例如 `121426 11:28:53:433`
- 响应式布局，包含窗口及容器尺寸变化处理

## 本地运行

直接用浏览器打开 `docs/index.html`，无需安装依赖或构建。`file://` 模式使用仓库内的 Plotly.js；在线模式优先 CDN，失败后回退到本地副本。

## 部署

GitHub Pages：main 分支 `/docs` 目录。Plotly.js 4.4.0 的压缩发行版及 MIT 许可证已放在 `docs/`。

## 测试

```bash
pytest tests/test_static_smoke.py
```

需要 Playwright 和 Chromium。测试覆盖编码、选列、双轴、时间格式、类别轴、预览、持久化、PNG 导出及大数据抽稀。
