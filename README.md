# PDFProcessor

PDFProcessor 是一个用于批量处理 PDF 面单的桌面工具：支持拆分整包 PDF 为单页、OCR 识别收件信息、生成汇总表（Excel/CSV）、根据订单数据将订单号与 SKU 叠加写入到 PDF 指定位置，并提供可视化坐标选择器。

备注：本项目全部代码由 AI 编写。

## 功能概览
- 拆分整包 PDF 到 `pdf/单页PDF文件夹`，每页生成一个独立 PDF
- 通过 Tesseract OCR 识别收件人、地址、城市/州/邮编、追踪号等信息
- 生成 Excel 汇总表与 CSV 日志，便于后续校验与留存
- 根据目标订单表（xlsx）按邮编匹配，将客户订单号与 SKU 文本叠加写入到 PDF
- 提供坐标选择器：
  - v1 模式：选择 OCR 识别区域（最多 4 个）并保存到 `selected_regions.json`
  - v2 模式：选择叠加写入区域（最多 2 个）并保存到 `enhanced_regions.json`
- 处理过程包含日志输出与临时文件清理

## 目录结构
- `main.py`：Tkinter GUI，整合处理流程与交互
- `optimized_pdf_processor.py`：PDF 拆分、重命名、叠加写入、Excel/CSV 输出、临时文件管理
- `ocr_extractor.py`：图像预处理与 OCR 提取，支持坐标缩放
- `excel_writer.py`：汇总 Excel/CSV 生成与样式处理
- `excel_reader.py`：读取目标订单表（需包含若干中文表头）
- `enhanced_region_selector.py`：交互式坐标选择器（支持缩放/平移/列表管理）
- `config.py`：基础配置（Tesseract 路径等）
- `selected_regions.json`：OCR 识别区域配置（可选）
- `enhanced_regions.json`：叠加写入区域配置（可选）

注：示例数据、日志与构建产物已在 `.gitignore` 中忽略（如 `pdf/单页PDF文件夹`、`pdf/已处理PDF文件夹`、`pdf/日志文件夹`、`pdf/表格输出文件夹`、`dist/`、`build/`、`testpdf/` 等）。

## 运行环境与依赖
- Python 3.9+（建议 3.11）
- 第三方依赖：
  - `pytesseract`（需安装 Tesseract OCR）
  - `opencv-python`
  - `numpy`
  - `Pillow`
  - `PyMuPDF`（导入名 `fitz`）
  - `PyPDF2`
  - `openpyxl`

示例安装命令：
```
pip install pytesseract opencv-python numpy Pillow PyMuPDF PyPDF2 openpyxl
```
并确保系统或项目目录存在 `tesseract.exe`。`config.py` 会尝试在常见路径与本地 `tesseract-ocr/tesseract.exe` 下自动探测。

## 快速开始
1. 准备整包 PDF 文件夹和目标订单 `xlsx`（需包含如下表头，多数在首行）：
   - 必需表头（部分）：`日期`、`客户订单号`、`sku编码（含数量）`、`仓库发货地址+姓名`、`收件人姓`、`收件人名`、`收件人详细具体地址（含附加信息如apt）`、`收件人城市`、`收件人州（简写）`、`收件人邮编`、`备注`
2. 启动应用：
   - 命令：`python main.py`
   - 在界面中选择 PDF 文件夹与目标 `xlsx`
3. 坐标配置：
   - 若启用默认坐标且存在 `selected_regions.json` 与/或 `enhanced_regions.json`，直接使用
   - 否则将弹出坐标选择器：先选 v1（OCR），再选 v2（叠加写入）
4. 点击“开始处理”：
   - 自动拆分 PDF → 批量 OCR → 生成汇总 → 复制/重命名至处理目录 → 按邮编匹配叠加订单号与 SKU → 清理临时文件
5. 输出查看：
   - 汇总 Excel：`pdf/表格输出文件夹/<原文件夹名>_汇总数据.xlsx`
   - 处理后的 PDF：`pdf/已处理PDF文件夹`
   - 日志与 CSV：`pdf/日志文件夹`

## 重要说明
- OCR 依赖 Tesseract，请提前安装并配置到系统 PATH 或放置到项目 `tesseract-ocr/tesseract.exe`
- 邮编匹配失败时，系统会回退为按索引顺序写入订单号与 SKU
- 生成的中间切图位于 `pdf/识别切图文件夹`，处理完成后会自动清理
- Excel 汇总列顺序：`区域1`、`区域2`、`区域3-1`、`区域3-2`、`区域3-3`、`区域4`

## 常见问题
- 无法识别或结果为空：检查坐标配置、确认 Tesseract 安装、提高源 PDF 清晰度
- 写入位置不对：用 v2 坐标选择器重新标注并保存到 `enhanced_regions.json`
- Windows 打开目录失败：确保拥有权限，或手动进入相应输出目录

## 许可
未设置明确许可协议，按使用场景自行评估与遵循相关条款。

## 致谢
- Tesseract OCR、OpenCV、PyMuPDF、PyPDF2、openpyxl 等开源组件
- 感谢所有开源社区贡献者