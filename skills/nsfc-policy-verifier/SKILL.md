---
name: nsfc-policy-verifier
description: Verify current NSFC application policies against official sources for a specified year and project type. Use for eligibility, limits, application codes, forms, budgets, AI use, ethics, and submission checks; distinguish current rules from prior-year references.
---

# NSFC 政策核验

面向申报流程的第一步及提交前复核。交付可追溯的政策核验表，不凭记忆或其他 Skill 的政策摘要给出当年结论。

## 工作方法

1. 确定**申请年度、项目类型、学科方向、核验阶段**。缺少信息时可先做通用核验，并把推定范围写明；个人资格、限项和具体申请代码需要申请人的真实情况才能判定。
2. 联网查找目标年度的基金委《项目指南》、申请与结题通告、项目类型说明、科学部注意事项、申请代码和信息系统中的最新版表格。优先打开[基金委官网](https://www.nsfc.gov.cn/)及其原始文件；《国家自然科学基金条例》等持续性规则查[中国政府网](https://www.gov.cn/)或基金委政策法规页。用 `site:nsfc.gov.cn 年度 项目类型 事项` 等组合发现网页，再打开原文核实，不能只凭搜索摘要。用户提供的官方文件须核对版本和来源；高校通知、媒体、其他 Skill、旧提纲只作线索。
3. 按实际任务核验：申请条件与限项、申请代码和科学部归口、研究属性、正文提纲与页数、资助期限与预算方式、合作单位、代表作和附件、生成式 AI 使用与声明、科技伦理及数据要求、接收时间和提交方式。写作或排版任务还要核验目标年度系统模板、摘要字数、文件接收格式，以及字体、字号、行距、页边距、页码和固定提纲文字是否有官方明确要求。区分**硬性要求**、官方建议与写作策略；不要把旧提纲的二级标题或自定 Word 版式当作新模板的必填格式。
4. 每条结论记录原文标题、发布日期或生效日期、适用年度与项目类型、具体条款/页面位置、官方链接、核验日期和对申请的操作影响。遇到相互矛盾的页面，检查时间、适用范围及是否修订；未解决前标为待核实。
5. 对每项给出状态：**当年官方已核实 / 持续有效规则已复核 / 上年参考待更新 / 待申请人信息 / 未核实 / 不适用**。当年指南未发布时，旧年度的日期、资助额、模板、代码、限项和 AI 口径不能写成当年已确认。
   对排版细项未查到官方数值时，明确写“在已核对页面未找到，待系统模板核实”，不推断为“没有要求”；官方模板可用时，以其实际格式和保护区域为准。
6. 输出简短总判断和核验表（事项｜适用范围｜状态｜规则摘要｜官方来源与日期｜下一步）。最后列出阻止个人合规结论的真实信息缺口，以及正式指南发布后需要重查的项目。不得据不完整信息宣布申请人“符合资格”或“必然不予受理”。

## 证据清单工具

多项规则需要反复核验时，用 Python 3.10+ 的 [scripts/check_ledger.py](scripts/check_ledger.py) 建立和检查证据清单；单条问答可直接给出处，无须生成文件。脚本检查来源域名、年度匹配和必填证据字段，**不能代替人工阅读原文或判定法规效力**。

```powershell
py -3.13 .\scripts\check_ledger.py --init --year 2027 --project-type "面上项目" --output policy-ledger.json
# 阅读官方原文后填写 JSON，再生成核验表
py -3.13 .\scripts\check_ledger.py --input policy-ledger.json --output policy-report.md
```

清单中的 `status` 使用 `current_official`、`standing_official`、`prior_year_reference`、`needs_applicant_info`、`unverified`、`not_applicable`。`current_official` 只用于目标年度官方指南、通告或系统表格；`standing_official` 需确认规则仍有效。`prior_year_reference` 须写下一步复核动作。脚本校验通过只表示记录格式和明显年度错误过关，不代表政策内容已被机器证实。

清单的 `source_year` 对年度文件填写其适用申报年度；对持续性管理办法填写规则版本年份。`published_on` 是实际发布日期，两者可以不同。

## 与现有 Skill 的关系

`nsfc-policy` 可提示要查的政策主题，但其中的 2026 年数值与表述不能自动移用于其他年度。`nsfc-grant-assistant` 的证据门禁、`nsfc-benzi-audit` 的逐项状态可用于后续写作和诊断；本 Skill 专门完成**官方政策来源核验**，不生成申请书正文。
