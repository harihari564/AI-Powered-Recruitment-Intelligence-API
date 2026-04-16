import json
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from rag.retriever import search_cvs, get_cv_sections, list_candidates_for_role
from chains.screening import run_screening
from chains.comparison import run_comparison


def search_candidates(query: str, role_title: str = "", k: int = 6) -> str:
    docs = search_cvs(query, role=role_title or None, k=k)
    if not docs: return "No candidates found."
    seen = set(); out = []
    for d in docs:
        cid = d.metadata.get("candidate_id", "?")
        if cid in seen: continue
        seen.add(cid)
        out.append(f"- {d.metadata.get('candidate_name', cid)} ({cid}) | role:{d.metadata.get('role_applied','?')} | {d.page_content[:120]}")
    return "\n".join(out)


def get_candidate_profile(candidate_id: str) -> str:
    secs = get_cv_sections(candidate_id)
    if not secs: return f"No profile for {candidate_id}."
    meta = secs[0]["meta"]
    header = f"Name:{meta.get('candidate_name', candidate_id)} Role:{meta.get('role_applied','?')} Yrs:{meta.get('years_experience','?')}\n"
    return header + "\n\n".join(f"[{s['meta'].get('section_type','?').upper()}]\n{s['text']}" for s in secs)


def run_screening_tool(candidate_id: str, role_title: str) -> str:
    try:
        r = run_screening(candidate_id, role_title).screening
        return json.dumps({"candidate_id": r.candidate_id, "name": r.candidate_name,
                           "decision": r.decision, "score": r.overall_score, "rationale": r.rationale})
    except Exception as e:
        return f"Screening failed: {e}"


def run_comparison_tool(candidate_ids_str: str, role_title: str) -> str:
    ids = [x.strip() for x in candidate_ids_str.split(",") if x.strip()]
    if len(ids) < 2: return "Need at least 2 IDs comma-separated."
    try:
        c = run_comparison(ids, role_title)["comparison"]
        return json.dumps({"recommendation": c.recommendation, "confidence": c.confidence,
                           "key_differentiator": c.key_differentiator, "too_close_to_call": c.too_close_to_call})
    except Exception as e:
        return f"Comparison failed: {e}"


def list_candidates_tool(role_title: str) -> str:
    ids = list_candidates_for_role(role_title)
    return f"Candidates for '{role_title}': {', '.join(ids)} ({len(ids)} total)" if ids else f"No candidates for {role_title}"


TOOLS = {
    "search_candidates": {"fn": search_candidates, "desc": "Search CVs by query. Args: query (str), role_title (str, optional)"},
    "get_candidate_profile": {"fn": get_candidate_profile, "desc": "Get full CV for a candidate. Args: candidate_id (str, e.g. C001)"},
    "run_screening": {"fn": run_screening_tool, "desc": "Screen a candidate for a role. Args: candidate_id (str), role_title (str)"},
    "run_comparison": {"fn": run_comparison_tool, "desc": "Compare 2-3 candidates. Args: candidate_ids_str (comma-separated e.g. C001,C002), role_title (str)"},
    "list_candidates": {"fn": list_candidates_tool, "desc": "List all candidate IDs for a role. Args: role_title (str)"},
}

TOOL_DESCRIPTIONS = "\n".join(f"- {name}: {t['desc']}" for name, t in TOOLS.items())

SYSTEM_PROMPT = f"""You are TalentLens, an AI recruitment assistant.
Help recruiters by reasoning step by step and using tools to get real data.

Available tools:
{TOOL_DESCRIPTIONS}

To use a tool respond EXACTLY like this:
THOUGHT: your reasoning
TOOL: tool_name
ARGS: {{"arg1": "value1", "arg2": "value2"}}

After seeing the tool result continue reasoning.
When done respond EXACTLY like this:
THOUGHT: I have enough informations
FINAL: your complete answer

Rules:
- Always use tools before making claims about candidates
- Never invent names or scores
- Maximum 10 tool calls
"""


def run_agent(question: str, chat_history: list = None) -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if chat_history:
        for h in chat_history[-6:]:
            role = "assistant" if h.get("role") == "assistant" else "user"
            messages.append({"role": role, "content": h["content"]})
    messages.append({"role": "user", "content": question})

    trace = []
    tools_used = []

    for i in range(10):
        response = chat(messages, temp=0)
        messages.append({"role": "assistant", "content": response})

        if "FINAL:" in response:
            answer = response.split("FINAL:")[-1].strip()
            return {"answer": answer, "thought_trace": trace, "tools_used": list(set(tools_used))}

        if "TOOL:" in response and "ARGS:" in response:
            try:
                tool_name = response.split("TOOL:")[-1].split("\n")[0].strip()
                args_str = response.split("ARGS:")[-1].strip()
                start = args_str.find("{")
                end = args_str.rfind("}") + 1
                args = json.loads(args_str[start:end])
                thought = response.split("TOOL:")[0].replace("THOUGHT:", "").strip()
                trace.append({"thought": thought, "action": tool_name, "action_input": str(args), "observation": ""})
                if tool_name in TOOLS:
                    tools_used.append(tool_name)
                    observation = TOOLS[tool_name]["fn"](**args)
                else:
                    observation = f"Unknown tool: {tool_name}. Use one of: {list(TOOLS.keys())}"
                trace[-1]["observation"] = str(observation)[:400]
                messages.append({"role": "user", "content": f"Tool result:\n{observation}\n\nContinue."})
            except Exception as e:
                messages.append({"role": "user", "content": f"Tool call failed: {e}. Try again."})
        else:
            messages.append({"role": "user", "content": "Use a tool or provide your FINAL answer."})

    return {"answer": "Reached max steps. " + response, "thought_trace": trace, "tools_used": list(set(tools_used))}


talent_agent = type("TA", (), {
    "invoke": staticmethod(lambda i: run_agent(i["question"], i.get("chat_history")))
})()