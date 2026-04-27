import json
import os
import anthropic

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM = (
    "你是一位专业的中国合同法律顾问，专门审查合同风险。"
    "你的分析必须严格按照指定JSON格式输出，不得添加任何额外文字或markdown代码块。"
)

PROMPT_TMPL = """请审查以下合同，站在{party}立场进行全面分析。

合同内容：
{text}

请严格按以下JSON格式输出，不要有任何其他文字：
{{
  "contract_summary": "合同基本信息概述（100字以内）",
  "party_role": "{party}",
  "overall_risk": "高|中|低",
  "summary_advice": "总体建议（200字以内）",
  "issues": [
    {{
      "id": 1,
      "category": "问题类别（如：付款条款/违约责任/知识产权等）",
      "severity": "高风险|中风险|低风险",
      "original_clause": "原文条款精确引用（不超过100字）",
      "issue_description": "问题描述",
      "legal_basis": "法律依据（引用具体法条，如《民法典》第X条）",
      "suggested_revision": "建议修改后的完整条款文字",
      "annotation_color": "red|yellow|blue"
    }}
  ]
}}

annotation_color规则：red=高风险条款, yellow=中风险/歧义表述, blue=缺失条款建议"""


def analyze_contract(text: str, party: str = "乙方") -> dict:
    chunks = _chunk(text)
    if len(chunks) == 1:
        return _call_api(chunks[0], party)
    return _merge([_call_api(c, party) for c in chunks])


def _call_api(text: str, party: str) -> dict:
    resp = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=8000,
        system=SYSTEM,
        messages=[{"role": "user", "content": PROMPT_TMPL.format(party=party, text=text)}],
    )
    raw = resp.content[0].text.strip()
    # Strip markdown fences if model adds them
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(raw)


def _chunk(text: str, max_chars: int = 80000) -> list:
    if len(text) <= max_chars:
        return [text]
    chunks, current, length = [], [], 0
    for line in text.split("\n"):
        if length + len(line) > max_chars and current:
            chunks.append("\n".join(current))
            current, length = [], 0
        current.append(line)
        length += len(line)
    if current:
        chunks.append("\n".join(current))
    return chunks


def _merge(results: list) -> dict:
    all_issues = []
    for r in results:
        all_issues.extend(r.get("issues", []))
    for i, issue in enumerate(all_issues, 1):
        issue["id"] = i
    has_high = any(x["severity"] == "高风险" for x in all_issues)
    return {
        "contract_summary": results[0].get("contract_summary", ""),
        "party_role": results[0].get("party_role", ""),
        "overall_risk": "高" if has_high else "中",
        "summary_advice": "；".join(r.get("summary_advice", "") for r in results),
        "issues": all_issues,
    }
