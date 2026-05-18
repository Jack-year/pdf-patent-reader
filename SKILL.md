---
name: pdf-patent-reader
description: >
  PDF 专利文献阅读与分析技能。当用户需要阅读、提取、分析、导入或对比专利 PDF 文档时使用，
  特别适合光学镜头设计类专利。支持文本提取、OCR 识别、光学参数解析、专利对比、
  相似专利搜索推荐、本地PDF导入入库和学习辅助。当用户提到 "读专利"、"看专利"、
  "分析专利"、"PDF专利"、"镜头专利"、"光学设计专利"、"专利对比"、"这个专利说什么"、
  "帮我看看这个专利"、"搜索专利"、"找相近的专利"、"推荐专利"、"根据参数找专利"、
  "导入专利"、"把这个PDF加入库"、"加入我的专利库"、"批量导入" 等时触发。
  也适用于批量专利分析和专利知识学习场景。
compatibility: Python 3.10+, PyMuPDF (fitz), 可选 pytesseract + Tesseract OCR
---

# PDF 专利阅读分析技能

## 核心能力

1. **文本提取** — 从 PDF 提取专利全文（文本型 PDF 用 PyMuPDF，扫描型用 OCR）
2. **结构解析** — 识别专利各部分：发明名称、摘要、权利要求书、说明书、附图说明、IPC 分类
3. **光学参数提取** — 提取镜头结构参数（透镜数量、光焦度、曲率半径、折射率、阿贝数、F数、视场角等）
4. **相似专利搜索** — 输入目标光学系统参数，在已下载的 765 个镜头专利中智能推荐最相近的专利
5. **专利对比** — 对比多个专利的技术方案异同
6. **学习辅助** — 从专利中提炼光学设计知识点

## 工作流程

### 第一步：读取 PDF

使用 `scripts/extract_patent.py` 提取专利全文。

```bash
python <skill-path>/scripts/extract_patent.py "<PDF路径>" --output text
```

脚本会自动选择提取方式：
- 有嵌入文本 → PyMuPDF 直接提取
- 无文本（扫描件） → 转换为图片后用 Tesseract OCR（需安装 Tesseract）
- 首页无文本则自动检测是否需要 OCR

### 第二步：分析专利结构

分析提取出的文本，识别以下结构并标注行号：

| 部分 | 中文标记 | 英文标记 |
|------|---------|---------|
| 发明名称 | (54)实用新型名称 / (54)发明名称 | (54) Title |
| 摘要 | (57)摘要 | (57) Abstract |
| IPC 分类 | (51)Int.Cl. | (51) Int.Cl. |
| 权利要求 | 权利要求书 / 权 利 要 求 书 | Claims |
| 说明书 | 说 明 书 | Description |
| 附图说明 | 附图说明 | Brief Description of Drawings |
| 申请人 | (71)申请人 / (73)专利权人 | (71) Applicant / (73) Assignee |
| 发明人 | (72)发明人 | (72) Inventor |
| 申请号 | (21)申请号 | (21) Application No. |

提供给用户清晰的导航结构。

### 第三步：光学参数提取（镜头专利专用）

从专利中提取以下参数。使用 `scripts/analyze_optics.py` 自动化提取：

```bash
python <skill-path>/scripts/analyze_optics.py "<PDF路径或文本>"
```

**必提取参数：**
- 透镜数量与结构（从物侧到像侧）
- 各透镜光焦度分配（正/负）
- 各透镜面型特征（凸面/凹面）
- 光学总长 TTL
- 有效焦距 f / EFL
- F 数 (Fno)
- 最大视场角 (FOV / Semi-FOV)
- 入瞳直径 EPD
- 像高 (ImgH)
- 各透镜折射率 Nd 和阿贝数 Vd
- 各透镜曲率半径 R
- 空气间隔和中心厚度
- 特殊面型（非球面、自由曲面、DOE 等）

**条件关系式提取：**
专利中常包含参数范围条件式，如：
```
0.3 < ImgH/(f*Fno) < 0.55
5.5 < TTL*tan(Semi-FOV)/EPD < 7.5
```
提取所有不等式关系式并按类别整理。

### 第四步：结构化呈现

每个专利分析完成后，按此模板呈现：

```
## 专利信息
- 专利号: [CN/US/JP...编号]
- 发明名称: [中文/原文]
- 申请人/专利权人: [公司名]
- 申请日: [日期]
- IPC 分类: [分类号]
- 专利类型: [发明/实用新型/外观设计]

## 发明摘要
[简明摘要，2-3 句话]

## 光学系统结构
- 透镜数量: [N] 片
- 结构排列: [从物侧到像侧的透镜序列，标注光焦度 +/-]
- 光阑位置: [如：第一透镜物侧 / 第二透镜与第三透镜之间]

## 关键光学参数
| 参数 | 值 | 备注 |
|------|-----|------|
| 焦距 f | X mm | |
| F 数 | X.X | |
| 最大视场角 | X° | |
| 光学总长 TTL | X mm | |
| ... | ... | |

## 设计约束条件
[列出关键不等式关系]

## 技术要点
- [要点 1：技术创新点]
- [要点 2：与传统方案的差异]
- [要点 3：特殊设计考虑]

## 可学习知识点
- [从该专利能学到的光学设计知识，2-3 条]
```

### 第五步：多专利对比（用户需要时）

对比多个专利时，按以下维度：
1. **结构维度**：透镜片数、光焦度分配、光阑位置
2. **性能维度**：F数、视场角、TTL/像高比
3. **材料维度**：玻璃 vs 塑料、特殊材料使用
4. **技术路线**：球面 vs 非球面、折射 vs 折衍混合
5. **应用场景**：安防监控、车载、手机、红外、投影等

### 第六步：学习知识点提炼

从每个专利中提炼出可学习的光学设计知识点，包括：
- 为什么选择这样的光焦度分配？
- 为什么某个透镜用正/负光焦度？
- 条件式的设计含义是什么？
- 该设计的公差敏感度如何？
- 该方案适合什么应用场景？为什么？

参考 `references/光学设计基础知识.md` 辅助理解和解释。

## 批量处理

处理多个专利时：
- 一次只分析 3-5 个专利，避免信息过载
- 每批给出对比小结
- 先处理用户最关心的公司/技术方向
- 用表格汇总各专利的核心参数

## 相似专利智能搜索（新增）

**当用户说 "我想设计一个 XX 镜头，有没有类似的专利"、"根据参数帮我搜专利"、"推荐相近的专利" 时使用此功能。**

### 使用方式

**方式一：命令行搜索**
```bash
python <skill-path>/scripts/search_patents.py \
  --fl 4.0 --fno 1.8 --fov 80 --lens 6 \
  --app 安防监控 --struct 非球面 --company 舜宇 宇瞳 --top 10
```

**方式二：通过 AI 对话自然输入需求**

用户只需描述光学系统的要求，AI 会自动运行搜索：
- "我需要一个焦距 4mm、F1.8、视场角 80° 的安防镜头设计，有类似专利吗？"
- "帮我找 50mm F2.8 的定焦镜头专利，最好是全玻璃非球面的"
- "车载 120° 广角镜头，6片结构，推荐几个相近的"
- "搜一下非球面变焦镜头，红外热成像方向，不限于哪家公司"

### 搜索参数说明

| 参数 | 说��� | 示例 |
|------|------|------|
| `--fl` | 目标焦距 (mm) | `--fl 4.0` |
| `--fl-tol` | 焦距容差(比例) | `--fl-tol 0.3` (默认30%) |
| `--fno` | 目标 F 数 | `--fno 1.8` |
| `--fov` | 目标视场角 (°) | `--fov 80` |
| `--lens` | 透镜片数 | `--lens 6` |
| `--app` | 应用场景(可多选) | `--app 安防监控 车载` |
| `--struct` | 结构特征(可多选) | `--struct 非球面 变焦 玻璃透镜` |
| `--company` | 偏好公司 | `--company 舜宇 大疆` |
| `--top` | 返回结果数 | `--top 10` (默认) |

### 支持的应用场景标签
安防监控、车载、手机/模组、红外热成像、投影、机器视觉/工业、航拍/无人机、全景/360、内窥镜/医疗、显微、望远

### 支持的结构特征标签
非球面、自由曲面、折衍混合、变焦、定焦、玻璃透镜、塑料透镜、双远心、反射式

### 搜索评分机制

每个候选专利基于以下维度加权评分（总分 0-100%）：
- **焦距匹配** (权重 2x)：与目标焦距的比值越接近 1 分越高
- **F数匹配** (权重 2x)：F数越接近分越高
- **视场角匹配** (权重 1.5x)：视场角越接近分越高
- **透镜片数匹配** (权重 1x)：片数差 0→100%, 差 1→70%, 差 2→30%
- **应用场景匹配** (权重 1.5x)：标签越匹配分越高
- **结构特征匹配** (权重 1.5x)：特征越匹配分越高
- **公司偏好** (加分/减分)：偏好公司 +5%

### 首次使用前

需要先构建索引数据库：
```bash
python <skill-path>/scripts/build_index.py
```
重建索引（新增专利后）：
```bash
python <skill-path>/scripts/build_index.py --force
```

### 搜索结果输出模板

对每个匹配的专利，呈现：
```
#N 匹配度: XX% | 公司名
  专利名称: [发明名称]
  专利号: [CN/US...编号]
  参数: 焦距=Xmm | F/X.X | FOV=X° | X片透镜 | TTL=Xmm
  标签: [应用分类], [结构特征]
  推荐理由: [为什么这个专利匹配用户的需求]
  → 详见: D:\claudetest\专利\[公司]\镜头光学设计\[文件名]
```

AI 应进一步打开排名前 3 的专利 PDF，用「第一步~第四步」分析每个专利的详细内容，
帮用户理解每个匹配专利的技术方案，比较其优劣。

## 专利一键入库（新增）

**当你发现新专利、拿到一个专利号、或想手动添加专利时使用此功能。**

### 使用方式

**方式一：命令行**
```bash
# 基础用法
python <skill-path>/scripts/add_patent.py CN215297810U

# 指定公司文件夹
python <skill-path>/scripts/add_patent.py CN119781148A --company 宇瞳

# 强制使用指定公司（跳过自动识别）
python <skill-path>/scripts/add_patent.py US2021001234A1 --company 尼康 --force

# 从 Google Patents URL 添加
python <skill-path>/scripts/add_patent.py "https://patents.google.com/patent/CN112285884A/zh"

# 不入搜索索引
python <skill-path>/scripts/add_patent.py CN123456789A --no-index
```

**方式二：对话中直接告诉 AI**
- "帮我把 CN119781148A 这个专利入库"
- "把这个专利加到我的库里: https://patents.google.com/patent/US20250012345A1/en"
- "新发现一个不错的镜头专利 CN112345678B，加到福光那边"

### 自动化流程（6 步）

```
输入专利号/URL
  │
  ├─ [1/6] 用 Playwright 访问 Google Patents 获取详情
  │        提取: PDF链接、英文标题、摘要、受让人、申请日、IPC分类
  │
  ├─ [2/6] 访问 /zh 端点获取中文发明名称
  │        用于后续文件重命名
  │
  ├─ [3/6] 自动识别受让人 → 匹配已有公司文件夹
  │        内置中/英/日文公司名映射表
  │        匹配不到时会提示手动指定 --company
  │
  ├─ [4/6] 基于标题+摘要关键词判断是否镜头专利
  │        中文关键词 + 英文关键词双重覆盖
  │        自动分入「镜头光学设计」或「其他专利」
  │
  ├─ [5/6] 下载 PDF 到正确文件夹，以中文发明名称重命名
  │        自动处理文件名非法字符和重名冲突
  │
  └─ [6/6] 更新 patents.json + 自动重建搜索索引
           使新专利立即可被搜索
```

### 内置公司名映射

支持从以下专利受让人自动匹配到对应文件夹：

| 专利中出现的 Assignee | → 匹配文件夹 |
|----------------------|------------|
| DJI, Shenzhen DJI | 大疆 |
| Insta360 | 影石 |
| Union Optech, 中山联合, 联合光电 | 中山联合光电 |
| Sunny Optical, 浙江舜宇 | 舜宇 |
| Yutong Optical, 东莞市宇瞳 | 宇瞳 |
| O-Film, 欧菲光 | 欧菲光 |
| Nikon, 株式会社尼康 | 尼康 |
| Canon, キヤノン | 佳能 |
| Sony, ソニー | 索尼 |
| Fujifilm, 富士フイルム | 富士 |
| Ricoh, リコー, 株式会社リコー | 理光 |
| Forecam, 福建福光 | 福光 |

### 新增公司

如果遇到新公司，只需在 `BASE_DIR` 下手动创建文件夹，然后用 `--company` 指定即可。AI 可以协助完成。

## 本地 PDF/文件夹导入（新增）

**当用户有本地 PDF 专利文件需要入库时使用——支持拖入、复制粘贴文件夹。**

### 使用方式

```bash
# 导入单个 PDF
python <skill-path>/scripts/import_local.py "D:/Downloads/CN123456789A.pdf" --company 宇瞳

# 导入整个文件夹（所有 PDF）
python <skill-path>/scripts/import_local.py "D:/Downloads/专利文件夹" --company 福光

# 递归导入（含子目录）
python <skill-path>/scripts/import_local.py "D:/Downloads/专利文件夹" --company 舜宇 --recursive

# 移动模式（不保留原始文件）
python <skill-path>/scripts/import_local.py "D:/Downloads/专利文件夹" --company 大疆 --move
```

### 对话中触发
- "帮我把这个 PDF 加到我的专利库里：`D:/Downloads/CN_镜头.pdf`"
- "我下载了一批福光的专利在桌面文件夹里，帮我导进去"
- "把这个文件夹里的专利全部导入宇瞳"

### 自动处理流程

```
PDF文件/文件夹
  │
  ├─ 扫描所有 .pdf 文件（支持递归子目录）
  │
  ├─ 从文件名提取专利号（如 CN123456789A）
  │    用于更新 patents.json 时去重
  │
  ├─ 基于文件名关键词判断镜头 vs 其他
  │    含 "镜头/透镜/光学/变焦/lens/optical/..." → 镜头光学设计
  │    否则 → 其他专利
  │
  ├─ 确定目标公司（需指定 --company）
  │    或从文件名自动检测公司关键词
  │
  ├─ 复制/移动到目标文件夹
  │    自动处理重名冲突（添加 _1, _2 后缀）
  │
  └─ 批量更新 patents.json + 自动重建搜索索引
```

### 与 add_patent.py 的区别

| | `add_patent.py` | `import_local.py` |
|---|---|---|
| 输入 | 专利号 或 Google Patents URL | 本地 PDF 文件/文件夹 |
| 获取方式 | 从 Google Patents 下载 PDF | 用户已有 PDF |
| 重命名 | 自动获取中文发明名称 | 保留原文件名 |
| 公司识别 | 从网页提取 assignee | 需用户指定 `--company` |
| 适用场景 | 发现新专利号 | 已下载的 PDF 或外部来源 |

## OCR 安装指南

扫描版 PDF 需要 OCR。如果用户需要处理扫描件，指导他们安装：

**Windows (管理员 PowerShell):**
```powershell
# 下载安装 Tesseract
Invoke-WebRequest -Uri "https://github.com/tesseract-ocr/tesseract/releases/download/5.5.0/tesseract-ocr-w64-setup-5.5.0.20241111.exe" -OutFile "$env:TEMP\tesseract.exe"
Start-Process -FilePath "$env:TEMP\tesseract.exe" -ArgumentList "/S" -Wait -Verb RunAs
# 安装中文语言包
# 下载 https://github.com/tesseract-ocr/tessdata/raw/main/chi_sim.traineddata
# 放入 C:\Program Files\Tesseract-OCR\tessdata\
```

**Mac:**
```bash
brew install tesseract tesseract-lang
```

**Linux:**
```bash
sudo apt install tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-chi-tra
```

## 注意事项

- 专利文本可能含大量法律术语，聚焦技术内容的解读
- 扫描版专利的 OCR 质量取决于原始清晰度，可能需要人工校准
- 日本专利 (JP) 的破折号/片假名可能 OCR 错误较多
- 专利中的公式和表格尽量保持原始格式呈现
- 条件不等式中的参数含义：ImgH=半像高, TTL=光学总长, EPD=入瞳直径, Semi-FOV=最大半视场角
- 光焦度：Positive(正)=会聚, Negative(负)=发散
- 物侧面=朝向物体的面（前端）, 像侧面=朝向像面的面（后端）
