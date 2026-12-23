"""
校验审查结果是否覆盖了审查标准清单中的每一项。
用法: python check-coverage.py <审查标准清单.json> <审查结果.json>
"""

import sys
import json


def load_json(filepath):
    with open(filepath, encoding='utf-8') as f:
        return json.load(f)


def extract_ids(standards):
    items = standards.get('items', [])
    return [item['id'] for item in items]


def main():
    if len(sys.argv) < 3:
        print("用法: python check-coverage.py <审查标准清单.json> <审查结果.json>")
        sys.exit(1)

    standards_path = sys.argv[1]
    results_path = sys.argv[2]

    standards = load_json(standards_path)
    results = load_json(results_path)

    if not isinstance(standards, dict) or not isinstance(results, dict):
        print("[FAIL] 标准清单与审查结果均应为 JSON 对象")
        sys.exit(1)

    standard_ids = extract_ids(standards)
    total = len(standard_ids)
    if total == 0:
        print("[FAIL] 标准清单为空（items 为空）")
        sys.exit(1)

    result_items = results.get('results', [])
    result_ids = set(r['id'] for r in result_items)

    covered = sum(1 for sid in standard_ids if sid in result_ids)
    missing = [sid for sid in standard_ids if sid not in result_ids]
    extra = [rid for rid in result_ids if rid not in set(standard_ids)]

    print("标准项总数: {}".format(total))
    print("已审查: {}".format(covered))
    print("覆盖率: {:.1f}%".format(covered / total * 100))
    print()

    if missing:
        print("[WARN] 缺失项 ({}):".format(len(missing)))
        for mid in missing:
            item = next(i for i in standards['items'] if i['id'] == mid)
            print("  {}: {}".format(mid, item.get('requirement', '?')[:80]))
        print()

    if extra:
        print("多余项 ({}): {}".format(len(extra), ', '.join(extra)))
        print()

    if not missing:
        print("[PASS] 全覆盖，通过")
    else:
        print("[FAIL] 未通过：{} 项未审查".format(len(missing)))
        sys.exit(1)


if __name__ == "__main__":
    main()
