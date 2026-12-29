#!/usr/bin/env python3
"""Create and lint an NSFC policy evidence ledger; do not adjudicate legal validity."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from urllib.parse import urlparse


STATUSES = {
    "current_official": "当年官方已核实",
    "standing_official": "持续有效规则已复核",
    "prior_year_reference": "上年参考待更新",
    "needs_applicant_info": "待申请人信息",
    "unverified": "未核实",
    "not_applicable": "不适用",
}
ANNUAL_TYPES = {"annual_guide", "annual_notice", "system_template"}
OFFICIAL_TYPES = ANNUAL_TYPES | {"standing_rule"}
TOPICS = (
    "当年指南与接收时间", "申请资格与限项", "项目类型与研究属性",
    "申请代码与学科归口", "正文提纲与附件", "期限与预算方式",
    "合作单位与代表作", "AI 使用、伦理与数据",
)


def china_today() -> str:
    return datetime.now(timezone(timedelta(hours=8))).date().isoformat()


def official_url(url: object) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (
        host == "nsfc.gov.cn" or host.endswith(".nsfc.gov.cn")
        or host == "gov.cn" or host.endswith(".gov.cn")
    )


def valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except (ValueError, TypeError):
        return False


def new_ledger(year: int, project_type: str, checked_on: str) -> dict:
    return {
        "target_year": year,
        "project_type": project_type,
        "checked_on": checked_on,
        "items": [
            {
                "topic": topic,
                "status": "unverified",
                "rule_summary": "",
                "source_type": "",
                "source_title": "",
                "source_url": "",
                "source_year": None,
                "published_on": "",
                "locator": "",
                "verified_on": "",
                "needed_fact": "",
                "action": "查找目标年度官方原文并逐项核对",
            }
            for topic in TOPICS
        ],
    }


def validate(ledger: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(ledger, dict):
        return ["根节点必须是 JSON 对象"]
    year = ledger.get("target_year")
    if not isinstance(year, int) or isinstance(year, bool) or not 2020 <= year <= 2100:
        errors.append("target_year 必须是 2020–2100 之间的整数")
        year = None
    if not isinstance(ledger.get("project_type"), str) or not ledger["project_type"].strip():
        errors.append("project_type 不能为空")
    checked_on = ledger.get("checked_on")
    if not valid_date(checked_on):
        errors.append("checked_on 必须是 YYYY-MM-DD")
    items = ledger.get("items")
    if not isinstance(items, list) or not items:
        return errors + ["items 必须是非空数组"]

    for index, item in enumerate(items, 1):
        prefix = f"第 {index} 项"
        if not isinstance(item, dict):
            errors.append(prefix + "必须是对象")
            continue
        topic = item.get("topic")
        status = item.get("status")
        if not isinstance(topic, str) or not topic.strip():
            errors.append(prefix + "缺少 topic")
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(prefix + "的 status 不在允许范围内")
            continue
        url = item.get("source_url") or ""
        source_type = item.get("source_type") or ""
        if not isinstance(source_type, str):
            source_type = ""
        source_year = item.get("source_year")
        action = item.get("action") or ""
        rule = item.get("rule_summary") or ""
        if not isinstance(action, str):
            action = ""
        if not isinstance(rule, str):
            rule = ""

        if status in {"current_official", "standing_official", "needs_applicant_info",
                      "prior_year_reference"}:
            if not official_url(url):
                errors.append(prefix + "缺少 https 官方来源（nsfc.gov.cn 或 gov.cn）")
            for field in ("rule_summary", "source_title", "locator"):
                if not isinstance(item.get(field), str) or not item[field].strip():
                    errors.append(prefix + f"缺少 {field}")
            if not valid_date(item.get("published_on")):
                errors.append(prefix + "缺少有效的 published_on")
            if not valid_date(item.get("verified_on")):
                errors.append(prefix + "缺少有效的 verified_on")
            if not isinstance(source_year, int) or isinstance(source_year, bool):
                errors.append(prefix + "缺少整数 source_year（规则适用年度）")

        if status == "current_official":
            if source_type not in ANNUAL_TYPES:
                errors.append(prefix + "的当年规则必须来自年度指南、通告或系统表格")
            if year is not None and source_year != year:
                errors.append(prefix + "把非目标年度规则标成了当年官方已核实")
        elif status == "standing_official":
            if source_type != "standing_rule":
                errors.append(prefix + "的持续规则应标为 standing_rule")
            if year is not None and isinstance(source_year, int) and source_year > year:
                errors.append(prefix + "的持续规则适用年度晚于目标年度")
        elif status == "prior_year_reference":
            if year is not None and isinstance(source_year, int) and source_year >= year:
                errors.append(prefix + "的上一年度参考必须早于目标年度")
            if not action.strip():
                errors.append(prefix + "缺少发布当年指南后的复核动作")
        elif status == "needs_applicant_info":
            if source_type not in OFFICIAL_TYPES:
                errors.append(prefix + "的待个人信息规则仍须来自官方规则")
            if source_type in ANNUAL_TYPES and year is not None and source_year != year:
                errors.append(prefix + "的个人资格判断引用了非目标年度规则")
            if not isinstance(item.get("needed_fact"), str) or not item["needed_fact"].strip():
                errors.append(prefix + "缺少 needed_fact")
            if not action.strip():
                errors.append(prefix + "缺少下一步动作")
        elif status == "unverified" and not action.strip():
            errors.append(prefix + "未核实事项需要下一步动作")
        elif status == "not_applicable" and not (rule.strip() or action.strip()):
            errors.append(prefix + "不适用事项需要说明原因")

        verified_on = item.get("verified_on")
        published_on = item.get("published_on")
        if valid_date(checked_on) and valid_date(published_on) and published_on > checked_on:
            errors.append(prefix + "的 published_on 晚于清单 checked_on")
        if valid_date(checked_on) and valid_date(verified_on) and verified_on > checked_on:
            errors.append(prefix + "的 verified_on 晚于清单 checked_on")
        if valid_date(published_on) and valid_date(verified_on) and verified_on < published_on:
            errors.append(prefix + "的 verified_on 早于文件 published_on")
    return errors


def cell(value: object) -> str:
    return " ".join(str(value or "").replace("|", "\\|").split())


def render(ledger: dict, errors: list[str]) -> str:
    lines = ["# NSFC 政策核验表", "",
             f"申请年度：{ledger.get('target_year', '待填')}；项目类型：{cell(ledger.get('project_type'))}；"
             f"核验日期：{cell(ledger.get('checked_on'))}", "",
             "| 事项 | 状态 | 规则摘要 | 官方来源 | 下一步 |",
             "| --- | --- | --- | --- | --- |"]
    for item in ledger.get("items", []):
        if not isinstance(item, dict):
            continue
        source = cell(item.get("source_title"))
        url = item.get("source_url") or ""
        if source and isinstance(url, str) and url.startswith("https://"):
            source = f"[{source}]({url})"
        year_label = "规则版本" if item.get("source_type") == "standing_rule" else "适用年度"
        source += (f"；{year_label} {item['source_year']}；发布 {cell(item.get('published_on'))}；"
                   f"{cell(item.get('locator'))}；"
                   f"核于 {cell(item.get('verified_on'))}" if item.get("source_year") else "")
        action = cell(item.get("action"))
        if item.get("status") == "needs_applicant_info" and item.get("needed_fact"):
            action = f"需提供：{cell(item['needed_fact'])}；{action}"
        lines.append("| " + " | ".join([
            cell(item.get("topic")), STATUSES.get(item.get("status"), "状态无效"),
            cell(item.get("rule_summary")), source or "—", action or "—",
        ]) + " |")
    lines.extend(["", "校验只检查记录格式、来源域名和明显年度错配；仍须人工核对原文、修订和适用范围。"])
    if errors:
        lines.extend(["", "## 记录校验问题", ""])
        lines.extend(f"- {error}" for error in errors)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", action="store_true", help="Create a blank policy ledger")
    mode.add_argument("--input", help="Read an evidence ledger JSON file")
    parser.add_argument("--year", type=int, help="Target application year for --init")
    parser.add_argument("--project-type", help="NSFC project type for --init")
    parser.add_argument("--checked-on", default=china_today(), help="YYYY-MM-DD for --init")
    parser.add_argument("--output", help="Write JSON template or Markdown report here")
    args = parser.parse_args(argv)

    if args.init:
        if not args.year or not args.project_type or not args.output:
            parser.error("--init requires --year, --project-type, and --output")
        if not valid_date(args.checked_on):
            parser.error("--checked-on must be YYYY-MM-DD")
        ledger = new_ledger(args.year, args.project_type, args.checked_on)
        output = json.dumps(ledger, ensure_ascii=False, indent=2) + "\n"
    else:
        try:
            ledger = json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            parser.error(f"cannot read ledger: {exc}")
        errors = validate(ledger)
        output = render(ledger if isinstance(ledger, dict) else {}, errors)

    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output, encoding="utf-8")
        print(f"已写入 {path}")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(output, end="")
    return 0 if args.init or not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
