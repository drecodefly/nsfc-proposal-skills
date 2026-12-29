# Word 版式：从 NSFC_Young LaTeX 模板借鉴

适用场景：总流程需要交付可编辑 `.docx`，且目标年度、目标项目类型的官方 Word 模板尚未取得。此文件只提供**临时工作稿的参考样式**。若已取得当年官方模板，直接在其允许编辑的区域填入正文，保留固定提纲、样式、页眉页脚和保护设置；用户指定的格式优先。不得把青年科学基金 C 类的 2026 年模板参数宣称为 2027 年面上项目规定。

## 来源和取舍

- 来源：[NSFC_Young README](https://github.com/huangwb8/ChineseResearchLaTeX/blob/main/projects/NSFC_Young/README.md)、[项目级配置 `@config.tex`](https://github.com/huangwb8/ChineseResearchLaTeX/blob/main/projects/NSFC_Young/extraTex/%40config.tex)、[正文入口 `main.tex`](https://github.com/huangwb8/ChineseResearchLaTeX/blob/main/projects/NSFC_Young/main.tex)，核对日期 2026-12-18。上游是民间 LaTeX 模板，项目是 2026 年青年科学基金 C 类；不能替代基金委模板。
- README 的更新日志提到“段后 7.8pt”，但当前 `@config.tex` 中正文 `BodyParSkip` 为 **0pt**。以实际配置为准；不要同时套用两个值。
- `main.tex` 的栏目标题、括号提示、30 页表述及 AI 说明属于该年份和项目类型。它们不作为其他申请书的正文标题或政策结论移植。

## 可转用到 Word 的样式

| LaTeX 配置或做法 | Word 工作稿中的对应设置 | 使用边界 |
| --- | --- | --- |
| `a4paper`；左右 3.20 cm、上下 2.54 cm | “布局→纸张”设 A4；“页边距”分别填入数值 | 仅作无当年模板时的参考预设 |
| 正文 12pt；中文楷体、英文 Times New Roman | 修改“正文/Normal”样式：东亚文字楷体，西文 Times New Roman，小四/12pt | 字体不存在时先检查系统字体，不悄悄替换；正式模板优先 |
| 固定行距 22pt；正文段后 0pt；首行缩进 2em | “正文”样式设固定值 22pt、段前段后 0pt、首行缩进 2 字符、两端对齐 | 长段落可按实际可读性微调工作稿；不为凑页数压缩 |
| `section/subsection/subsubsection` 分层 | 使用 Word“标题 1/2/3”样式；参考字号 14/14/13.5pt，统一标题与正文距离 | 标题文字和编号以目标项目当年提纲为准；不要把青年模板标题复制进去 |
| 蓝色标题 `RGB(0,113,192)` | 可在工作稿标题样式中设置蓝色以区分层级 | 蓝色是该仓库样式，非通用官方要求；正式模板无此样式时不加 |
| 图注、表注独立配置及 `\label/\ref` | 使用 Word“题注”与交叉引用，统一“图 1/表 1”编号；图注置于图下，表题置于表上 | 逐项核查正文所引编号、图表文件和图注一致 |
| 参考文献独立区块、条目间距一致 | 单独的“参考文献”标题与文献条目样式；条目编号、正文引文统一 | 引文与实际核实的文献一致，不因改版式改变来源 |

## 生成与检查

1. 先读取第一阶段政策核验表，明确目标年度/项目类型的官方模板状态。没有模板时使用上表作**参考样式**，并在文件属性或交付说明标注“Word 工作稿，非官方模板”。
2. 在 Word 中修改命名样式和节的页面设置，不靠逐段手工空格、Tab 或空行模拟缩进及间距。创建文档时可调用 [`scripts/word_style.py`](../scripts/word_style.py) 的 `configure_reference_styles(doc)`；正文与链接全部写入后再运行 `normalize_working_draft_body(doc)`，以免旧的字符级宋体或局部加粗覆盖正文样式。这些函数只用于新建或明确为工作稿的 DOCX，不用于覆盖官方模板。
3. 将章节、图表、引文和摘要排入同一可编辑文档。需要改变分页时优先改段落的“与下段同页/段中不分页”，不要直接移植 LaTeX 的 `\vspace`、`\linebreak`、`\parskip` 等命令，也不要用负间距挤页数。
4. 保存后核对文本、数字、文献和图表与定稿相同；可用时渲染逐页检查。若无法渲染，报告已核查的 DOCX 结构与未目视检查的分页，不宣称版式已通过。

已有非官方工作稿可用 `python scripts/word_style.py <原稿.docx> --output <统一版.docx> --working-draft` 另存统一版；随后运行 `python scripts/word_style.py <统一版.docx> --check-reference`。它会将普通正文和超链接字符统一为楷体/Times New Roman、12pt、常规字重，保留标题、图题、图片和链接目标；因此先确认局部加粗不是用户有意要求的强调。正式模板不运行此脚本。

Word 自带的 `Title`/`Heading` 样式可能带有 `eastAsiaTheme`，即使另设中文字体仍可能被解析为 MS Gothic，产生日文字形。工作稿脚本会清除该主题属性，给标题样式和标题字符明确指定 Microsoft YaHei、语言 `zh-CN`，并可用 `--source-markdown <正文.md>` 核对标题文字是否与原稿一致。用户看到的灰色“↵”等编辑标记须先检查 DOCX 是否真的含该字符或换行节点；若没有，属于编辑器的格式标记显示，不能通过改写正文删除。

行距固定为 22pt 只适用于普通正文；**嵌入图片的段落必须单独设为“最小值 22pt”或自动行距**，否则 Word/WPS 可能把整张行内图片裁成一条。图题紧邻图片，并用图示检查脚本核对图片段落没有继承“固定值”行距；脚本无法代替打开 Word 目视检查整页。

XeLaTeX、BibTeX、`ctexart`、宏包、`\cite`、`\label`、字体打包及图表浮动参数只是 LaTeX 实现细节，不写入 Word，也不作为 Word 文件合格性的判断标准。
