# PDF Patent Reader — 光学专利智能阅读分析 Skill

AI 驱动的专利文献阅读与分析技能，专为光学镜头设计领域优化。

## 核心能力

- **文本提取** — 文本型 PDF（PyMuPDF）+ 扫描版 OCR（Tesseract），支持中/英/日文
- **光学参数提取** — 自动识别焦距、F数、视场角、透镜结构、材料参数、设计约束
- **相似专利搜索** — 输入光学系统要求（焦距/F数/FOV/应用场景），在专利库中智能匹配
- **专利一键入库** — 输入专利号 → 自动下载、中文命名、分类、入库、更新索引
- **本地批量导入** — 拖入 PDF 文件/文件夹 → 自动分类入库

## 快速开始

```bash
# 1. 安装依赖
pip install pymupdf pytesseract pillow

# 2. (可选) 安装 Tesseract OCR 处理扫描版专利
# Windows: 下载 https://github.com/tesseract-ocr/tesseract
# Mac: brew install tesseract tesseract-lang
# 语言包: chi_sim (中文简体), jpn (日文)

# 3. 配置专利库路径
# 编辑 scripts/ 中各脚本的 BASE_DIR 变量, 指向你的专利库根目录
```

## 使用方式

### 阅读专利
```bash
# 提取文本（自动 OCR 扫描版）
python scripts/extract_patent.py "专利.pdf" --output text

# 分析光学参数
python scripts/analyze_optics.py "专利.pdf" --output text
```

### 搜索相似专利
```bash
# 按光学参数搜索
python scripts/search_patents.py --fl 4.0 --fno 1.8 --fov 80 --app 安防监控 --top 5

# 先建索引再搜索
python scripts/build_index.py --force && python scripts/search_patents.py --fov 120 --app 红外热成像
```

### 添加专利到库
```bash
# 在线（从 Google Patents 下载）
python scripts/add_patent.py CN215297810U --company 舜宇

# 本地（已有 PDF 文件）
python scripts/import_local.py "D:/Downloads/专利文件夹" --company 福光

# 递归导入含子目录
python scripts/import_local.py "D:/Downloads/专利合集" --company 大疆 --recursive
```

## 专利库结构

```
BASE_DIR/
├── 公司A/
│   ├── 镜头光学设计/    ← 镜头类专利 PDF
│   ├── 其他专利/        ← 非镜头专利 PDF
│   └── patents.json     ← 专利元数据索引
├── 公司B/
│   └── ...
└── index/
    └── patent_index.json ← 全库光学参数索引（本地，不入 git）
```

## 脚本说明

| 脚本 | 功能 |
|------|------|
| `extract_patent.py` | PDF 文本提取（PyMuPDF + OCR） |
| `analyze_optics.py` | 光学参数自动提取与分析 |
| `build_index.py` | 全库扫描，建立光学参数索引 |
| `search_patents.py` | 多维度加权评分搜索 |
| `add_patent.py` | 专利号 → 下载 → 分类 → 入库 |
| `import_local.py` | 本地 PDF/文件夹批量导入 |

## 搜索参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--fl` | 目标焦距 (mm) | `--fl 4.0` |
| `--fno` | 目标 F 数 | `--fno 1.8` |
| `--fov` | 目标视场角 (°) | `--fov 80` |
| `--lens` | 透镜片数 | `--lens 6` |
| `--app` | 应用场景 | `安防监控 车载 红外热成像 投影 手机/模组 航拍/无人机 全景/360 内窥镜/医疗` |
| `--struct` | 结构特征 | `非球面 自由曲面 变焦 定焦 玻璃透镜 塑料透镜 双远心 反射式` |
| `--company` | 偏好公司 | `舜宇 宇瞳 福光 大疆 佳能 尼康` |

## 应用场景标签

安防监控、车载、手机/模组、红外热成像、投影、机器视觉/工业、航拍/无人机、全景/360、内窥镜/医疗、显微、望远

## 支持的公司（内置映射）

大疆 (DJI)、影石 (Insta360)、中山联合光电 (Union Optech)、舜宇 (Sunny Optical)、宇瞳 (Yutong Optical)、欧菲光 (O-Film)、尼康 (Nikon)、佳能 (Canon)、索尼 (Sony)、富士 (Fujifilm)、理光 (Ricoh)、福光 (Forecam)

## 依赖

- Python 3.10+
- PyMuPDF (fitz)
- Playwright (Chromium) — `add_patent.py`
- pytesseract + Tesseract OCR — 扫描版 PDF（可选）
- Pillow — OCR 图片处理

## License

MIT
