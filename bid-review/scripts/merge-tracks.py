# -*- coding: utf-8 -*-
"""合并三轨审查 JSON → 问题清单 Markdown。

用法:
  python merge-tracks.py [投标标识] [--workdir DIR]

在 <workdir>/2-过程输出/ 中查找:
  审查结果-合规*.json / 审查结果-技术*.json / 审查结果-一致性*.json
投标标识用于从多份投标中筛选（文件名包含该标识）；未提供时要求每类恰好一个。
输出写到 <workdir>/3-输出/问题清单-<标识>.md（无标识时为 问题清单.md）。
"""

import argparse
import json
import os
import re
import sys

VALID_CONCLUSIONS = {
    '满足', '部分满足', '不满足', '未提及', '图片搁置',
    '标前确认', '成交后执行', '开标后执行', '不在审查范围'
}
VALID_SEVERITIES = {'极高', '高', '中', '低'}


def safe_load(path):
    with open(path, 'rb') as fh:
        raw = fh.read()
    if raw[:3] == b'\xef\xbb\xbf':
        raw = raw[3:]
    for enc in ['utf-8', 'utf-8-sig', 'gb18030']:
        try:
            return json.loads(raw.decode(enc))
        except Exception:
            pass
    # 尝试修复字符串内部未转义的 ASCII 双引号
    text = raw.decode('utf-8', errors='replace')
    result = []
    in_str = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '\\' and i + 1 < len(text):
            result.append(ch)
            result.append(text[i + 1])
            i += 2
            continue
        if ch == '"':
            if not in_str:
                in_str = True
                result.append(ch)
            else:
                j = i + 1
                while j < len(text) and text[j] in ' \t\r':
                    j += 1
                if j < len(text) and text[j] in ',:}]\n':
                    in_str = False
                    result.append(ch)
                else:
                    result.append('\\"')
        else:
            result.append(ch)
        i += 1
    return json.loads(''.join(result))


def pick(*values, default=''):
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return default


def validate_compliance(data, filepath):
    errors = []
    if not isinstance(data, dict):
        return False, ["顶层应为 JSON 对象（含 results 数组）"]
    if 'results' not in data:
        return False, ["缺失顶层 'results' 字段"]
    results = data['results']
    if not isinstance(results, list) or len(results) == 0:
        return False, ["'results' 应为非空数组"]

    required = ['id', 'conclusion', 'evidence', 'evidence_location', 'issues']
    declared = data.get('meta', {}).get('total_standards')
    if declared and len(results) != declared:
        errors.append(f"results 条数({len(results)}) != meta.total_standards({declared})")

    for i, r in enumerate(results):
        if not isinstance(r, dict):
            errors.append(f"results[{i}] 不是对象")
            continue
        for field in required:
            if field not in r:
                errors.append(f"results[{i}] (id={r.get('id', '?')}) 缺失字段 '{field}'")
        if r.get('conclusion') not in VALID_CONCLUSIONS:
            errors.append(
                f"results[{i}] (id={r.get('id', '?')}) conclusion='{r.get('conclusion')}' 不在枚举范围"
            )
        severity = r.get('severity')
        if severity not in (None, '', '—') and severity not in VALID_SEVERITIES:
            errors.append(
                f"results[{i}] (id={r.get('id', '?')}) severity='{severity}' 不在枚举范围"
            )
        if not isinstance(r.get('issues'), list):
            errors.append(f"results[{i}] (id={r.get('id', '?')}) issues 应为数组")
        if not r.get('id'):
            errors.append(f"results[{i}] id 为空")

    return len(errors) == 0, errors


def validate_technical(data, filepath):
    errors = []
    if not isinstance(data, dict):
        return False, ["顶层应为 JSON 对象"]
    sections = ['standards_verification', 'parameter_verification',
                'terminology_issues', 'feasibility_issues']
    for section in sections:
        if section not in data:
            errors.append(f"缺失顶层 '{section}' 字段")
        elif not isinstance(data[section], list):
            errors.append(f"'{section}' 应为数组")

    for s in data.get('standards_verification', []):
        if not s.get('source_url') and not s.get('pending_confirmation'):
            errors.append(f"standards_verification: {s.get('ref', '?')} source_url 为空")
    for p in data.get('parameter_verification', []):
        if not p.get('source_url') and not p.get('pending_confirmation'):
            errors.append(f"parameter_verification: {p.get('param', '?')} source_url 为空")

    return len(errors) == 0, errors


def validate_consistency(data, filepath):
    errors = []
    if not isinstance(data, dict):
        return False, ["顶层应为 JSON 对象"]
    if 'findings' not in data:
        return False, ["缺失顶层 'findings' 字段"]
    findings = data['findings']
    if not isinstance(findings, list):
        errors.append("'findings' 应为数组")
        return False, errors

    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            errors.append(f"findings[{i}] 不是对象")
            continue
        for field in ['category', 'item', 'locations', 'conflict', 'severity']:
            if field not in f:
                errors.append(f"findings[{i}] 缺失字段 '{field}'")
        if f.get('severity') not in VALID_SEVERITIES:
            errors.append(f"findings[{i}] severity='{f.get('severity')}' 不在枚举范围")
        if not isinstance(f.get('locations'), list):
            errors.append(f"findings[{i}] locations 应为数组")

    return len(errors) == 0, errors


VALIDATORS = {
    '合规': validate_compliance,
    '技术': validate_technical,
    '一致性': validate_consistency,
}


def validate_and_report(filepath):
    data = safe_load(filepath)
    fname = os.path.basename(filepath)
    for keyword, validator in VALIDATORS.items():
        if keyword in fname:
            ok, errors = validator(data, filepath)
            if not ok:
                print(f"[SCHEMA FAIL] {fname}:")
                for e in errors:
                    print(f"  - {e}")
                sys.exit(2)
            print(f"[SCHEMA PASS] {fname}: {keyword} 结构校验通过")
            return data
    return data


def find_track_files(proc_dir, bid):
    if not os.path.isdir(proc_dir):
        print(f"[ERROR] 目录不存在: {proc_dir}")
        sys.exit(1)
    files = sorted(f for f in os.listdir(proc_dir)
                   if f.startswith("审查结果-") and f.endswith(".json"))
    tracks = {'合规': [], '技术': [], '一致性': []}
    for f in files:
        if bid and bid not in f:
            continue
        for key in tracks:
            if f"审查结果-{key}" in f:
                tracks[key].append(f)
                break
    selected = {}
    for key, candidates in tracks.items():
        if len(candidates) == 1:
            selected[key] = os.path.join(proc_dir, candidates[0])
        elif not candidates:
            tip = f"（当前投标标识: {bid}）" if bid else ""
            print(f"[ERROR] 2-过程输出/ 中缺少「{key}」审查结果 JSON{tip}")
            sys.exit(1)
        else:
            print(f"[ERROR] 「{key}」匹配到多个文件，请指定投标标识区分：")
            for c in candidates:
                print(f"  - {c}")
            sys.exit(1)
    return selected


def page_sort_key(page):
    m = re.search(r'\d+', str(page))
    return (0, int(m.group(0))) if m else (1, str(page))


def main():
    parser = argparse.ArgumentParser(description="合并三轨审查 JSON → 问题清单 Markdown")
    parser.add_argument("bid", nargs="?", default="", help="投标标识（文件名包含该标识，可省略）")
    parser.add_argument("--workdir", default=os.getcwd(), help="工作目录，默认当前目录")
    args = parser.parse_args()

    workdir = os.path.abspath(args.workdir)
    proc_dir = os.path.join(workdir, "2-过程输出")
    out_dir = os.path.join(workdir, "3-输出")
    bid = args.bid

    files = find_track_files(proc_dir, bid)
    compliance = validate_and_report(files['合规'])
    tech = validate_and_report(files['技术'])
    consistency = validate_and_report(files['一致性'])

    issues = []

    # ===== 合规（A 轨）：跳过非可操作结论 =====
    skip_concl = {'图片搁置', '标前确认', '成交后执行', '开标后执行', '不在审查范围'}
    for r in compliance.get('results', []):
        concl = r.get('conclusion', '')
        ilist = r.get('issues') or []
        if concl in skip_concl or not ilist:
            continue
        sev = pick(r.get('severity'), default='低')
        if sev not in VALID_SEVERITIES:
            sev = '低'
        page = str(r.get('evidence_location') or '-')[:25]
        section = f"{r.get('id', '')} {r.get('category', '')}".strip()[:25]
        problem = '; '.join(str(x) for x in ilist)[:120]
        fix = pick(r.get('suggestion'), r.get('fix_note'), default='按要求修正')[:80]
        issues.append([page, section, problem, fix, sev, 'A'])

    # ===== 技术（B 轨）=====
    for s in tech.get('standards_verification', []):
        match = s.get('match')
        sev = pick(s.get('severity'), default='')
        is_problem = (match is False) or (match is None and sev in VALID_SEVERITIES)
        if not is_problem:
            continue
        ref = pick(s.get('ref'), s.get('standard_number'))
        if not ref:
            continue
        page = str(s.get('location') or '-')[:20]
        claimed = pick(s.get('claimed'), s.get('claimed_name'), s.get('claimed_use'))[:35]
        actual = pick(s.get('actual'), s.get('actual_name'),
                      s.get('verification_result'), s.get('detail'))[:50]
        problem = f"{ref}: 声称{claimed} / 实际是{actual}"
        fix = pick(s.get('suggestion'), s.get('fix_note'),
                   default=f"将{ref}替换为正确的标准编号和名称")[:80]
        if sev not in VALID_SEVERITIES:
            sev = '极高'
        issues.append([page, '标准引用', problem[:130], fix, sev, 'B'])

    for p in tech.get('parameter_verification', []):
        sev = pick(p.get('severity'), default='低')
        if sev not in ('极高', '高', '中'):
            continue
        page = str(p.get('location') or '-')[:20]
        product = pick(p.get('product'))[:18]
        param = pick(p.get('param'))[:12]
        claimed = pick(p.get('claimed'), p.get('claimed_spec'))[:25]
        actual = pick(p.get('actual'), p.get('verification_result'))[:50]
        problem = f"{param}: {claimed} / {actual}" if param else f"{claimed} / {actual}"
        fix = pick(p.get('suggestion'), p.get('fix_note'), p.get('notes'),
                   default='提供证明材料核实')[:80]
        issues.append([page, product, problem[:120], fix, sev, 'B'])

    for t in tech.get('terminology_issues', []):
        sev = pick(t.get('severity'), default='低')
        if sev not in ('极高', '高', '中'):
            continue
        page = str(t.get('location') or '-')[:20]
        term = pick(t.get('term'))[:25] or '术语'
        problem = pick(t.get('issue'), t.get('description'))[:120]
        fix = pick(t.get('suggestion'), t.get('fix_note'), default='统一术语')[:80]
        issues.append([page, term, problem, fix, sev, 'B'])

    for f in tech.get('feasibility_issues', []):
        sev = pick(f.get('severity'), default='低')
        if sev not in ('极高', '高', '中'):
            continue
        loc = str(f.get('location') or '-')[:20]
        problem = pick(f.get('issue'), f.get('description'), f.get('issue_type'))[:100]
        fix = pick(f.get('suggestion'), f.get('fix_note'), default='调整方案')[:80]
        issues.append([loc, '可行性', problem, fix, sev, 'B'])

    # ===== 一致性（C 轨）=====
    for f in consistency.get('findings', []):
        sev = pick(f.get('severity'), default='低')
        if sev not in ('极高', '高', '中'):
            continue
        locs = f.get('locations') or [{}]
        page = str(locs[0].get('position', '-') if locs else '-')[:20]
        item = str(f.get('item', ''))[:25]
        conflict = str(f.get('conflict', ''))[:130]
        fix = pick(f.get('fix_note'), f.get('suggestion'), default='修正不一致处')[:80]
        issues.append([page, item, conflict, fix, sev, 'C'])

    # ===== 合并去重 =====
    sev_order = {'极高': 0, '高': 1, '中': 2, '低': 3}
    merged = []
    for iss in sorted(issues, key=lambda x: x[2][:60]):
        dup = False
        for m in merged:
            if m[0][:15] == iss[0][:15] and m[2][:60] == iss[2][:60]:
                m[5] += iss[5]
                if sev_order[iss[4]] < sev_order[m[4]]:
                    m[4] = iss[4]
                dup = True
                break
        if not dup:
            merged.append(iss[:])

    merged.sort(key=lambda x: page_sort_key(x[0]))

    # ===== 输出 =====
    bidder = compliance.get('meta', {}).get('bidder', '?')
    bid_amount = pick(compliance.get('meta', {}).get('bid_amount'),
                      tech.get('meta', {}).get('bid_amount'))
    title = f"# 投标文件-{bid} 问题清单" if bid else "# 投标文件 问题清单"
    lines = [title + "\n\n"]
    header = f"**投标人**: {bidder}"
    if bid_amount:
        try:
            bid_amount = f"{int(float(bid_amount)):,}"
        except ValueError:
            pass
        header += f" | **报价**: {bid_amount}元"
    lines.append(header + "\n\n")
    lines.append("> 按页码排序。🔴必须改 🟡建议改 🟢低优先级。对照修改即可。\n\n")
    lines.append("| # | 页码 | 位置 | 问题 | 怎么改 | |\n")
    lines.append("|:--:|------|------|------|---------|:--:|\n")

    marker = {'极高': '🔴', '高': '🔴', '中': '🟡', '低': '🟢'}
    for i, iss in enumerate(merged, 1):
        page, section, problem, fix, sev, tracks = iss
        tracks = ''.join(sorted(set(tracks)))
        lines.append(
            f"| {i} | {page} | {section[:22]} | {problem[:100]} | {fix[:80]} | {marker[sev]}{tracks} |\n"
        )

    hi = sum(1 for m in merged if m[4] in ('极高', '高'))
    mi = sum(1 for m in merged if m[4] == '中')
    lo = sum(1 for m in merged if m[4] == '低')
    lines.append(
        f"\n\n共 **{len(merged)}** 项：🔴{hi}项必须改 🟡{mi}项建议改 🟢{lo}项低优先级"
        f" | A=合规 B=技术 C=一致性\n"
    )

    os.makedirs(out_dir, exist_ok=True)
    outname = f"问题清单-{bid}.md" if bid else "问题清单.md"
    outpath = os.path.join(out_dir, outname)
    with open(outpath, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    print(f"{len(merged)} items ({hi}H/{mi}M/{lo}L) -> {outpath}")


if __name__ == '__main__':
    main()
