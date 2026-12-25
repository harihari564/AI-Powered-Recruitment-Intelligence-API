import json
import concurrent.futures
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from rag.retriever import search_cvs, get_cv_sections, list_candidates_for_role
from chains.screening import fmt_cv, clean_json, resolve_outcome
from chains.comparison import run_comparison
from prompts.registry import registry

_screen_cache = {}


def _fast_screen(candidate_id: str, role_title: str) -> dict:
    from rag.retriever import get_jd_rubric
    cid = candidate_id.strip().upper()
    key = f"{cid}_{role_title}"
    if key in _screen_cache:
        return json.loads(_screen_cache[key])
    sections = get_cv_sections(cid)
    if not sections:
        return {"candidate_id": cid, "error": "not found"}
    rubric = get_jd_rubric(role_title) or {}
    cname = sections[0]["meta"].get("candidate_name", cid)
    msgs = registry.get_messages("cv_screening",
        cv_context=fmt_cv(sections),
        rubric_json=json.dumps(rubric, indent=2),
        candidate_id=cid,
        candidate_name=cname,
        role_title=role_title)
    raw = json.loads(clean_json(chat(msgs)))
    decision, score, _ = resolve_outcome(raw)
    result = {
        "candidate_id": cid,
        "name": raw.get("candidate_name", cname),
        "decision": decision,
        "score": score,
        "rationale": raw.get("rationale") or raw.get("deal_breaker_reason") or ""
    }
    _screen_cache[key] = json.dumps(result)
    return result


def search_candidates(query: str, role_title: str = "", k: int = 6) -> str:
    docs = search_cvs(query, role=role_title or None, k=k)
    if not docs:
        return "No candidates found."
    seen = set()
    out = []
    for d in docs:
        cid = d.metadata.get("candidate_id", "?")
        if cid in seen:
            continue
        seen.add(cid)
        out.append(f"- {d.metadata.get('candidate_name', cid)} ({cid}) | role:{d.metadata.get('role_applied','?')} | {d.page_content[:120]}")
    return "\n".join(out)


def get_candidate_profile(candidate_id: str) -> str:
    secs = get_cv_sections(candidate_id)
    if not secs:
        return f"No profile for {candidate_id}."
    meta = secs[0]["meta"]
    header = f"Name:{meta.get('candidate_name', candidate_id)} Role:{meta.get('role_applied','?')} Yrs:{meta.get('years_experience','?')}\n"
    return header + "\n\n".join(f"[{s['meta'].get('section_type','?').upper()}]\n{s['text']}" for s in secs)


def run_screening_tool(candidate_id: str, role_title: str) -> str:
    try:
        result = _fast_screen(candidate_id, role_title)
        if "error" in result:
            return f"Screening failed: {result['error']}"
        return json.dumps(result)
    except Exception as e:
        return f"Screening failed: {e}"


def screen_top_candidates(candidate_ids_str: str, role_title: str) -> str:
    ids = [x.strip().upper() for x in candidate_ids_str.split(",") if x.strip()]
    if not ids:
        return "No candidate IDs provided."

    def screen_one(cid):
        try:
            return _fast_screen(cid, role_title)
        except Exception as e:
            return {"candidate_id": cid, "error": str(e)}

    # max_workers=3 avoids Azure rate limiting while staying parallel
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(screen_one, ids))

    results.sort(key=lambda x: x.get("score", 0), reverse=True)
    out = []
    for r in results:
        if "error" in r:
            out.append(f"- {r['candidate_id']}: ERROR - {r['error']}")
        else:
            out.append(
                f"- {r['name']} ({r['candidate_id']}): "
                f"{r['decision']} score={r['score']} | "
                f"{r['rationale'][:150]}"
            )
    return "\n".join(out)


def run_comparison_tool(candidate_ids_str: str, role_title: str) -> str:
    ids = [x.strip() for x in candidate_ids_str.split(",") if x.strip()]
    if len(ids) < 2:
        return "Need at least 2 IDs comma-separated."
    try:
        c = run_comparison(ids, role_title)["comparison"]
        return json.dumps({
            "recommendation": c.recommendation,
            "confidence": c.confidence,
            "key_differentiator": c.key_differentiator,
            "too_close_to_call": c.too_close_to_call
        })
    except Exception as e:
        return f"Comparison failed: {e}"


def list_candidates_tool(role_title: str) -> str:
    ids = list_candidates_for_role(role_title)
    return f"Candidates for '{role_title}': {', '.join(ids)} ({len(ids)} total)" if ids else f"No candidates for {role_title}"


TOOLS = {
    "search_candidates": {
        "fn": search_candidates,
        "desc": "Search CVs by query. Args: query (str), role_title (str, optional)"
    },
    "get_candidate_profile": {
        "fn": get_candidate_profile,
        "desc": "Get full CV for a candidate. Args: candidate_id (str, e.g. C001)"
    },
    "run_screening": {
        "fn": run_screening_tool,
        "desc": "Screen ONE candidate for a role. Args: candidate_id (str), role_title (str)"
    },
    "screen_top_candidates": {
        "fn": screen_top_candidates,
        "desc": "Screen MULTIPLE candidates in parallel and get ranked results. Args: candidate_ids_str (comma-separated e.g. C001,C002,C003), role_title (str). Always use this instead of run_screening when screening more than one candidate."
    },
    "run_comparison": {
        "fn": run_comparison_tool,
        "desc": "Compare 2-3 candidates head to head. Args: candidate_ids_str (comma-separated e.g. C001,C002), role_title (str)"
    },
    "list_candidates": {
        "fn": list_candidates_tool,
        "desc": "List all candidate IDs for a role. Args: role_title (str)"
    },
}

TOOL_DESCRIPTIONS = "\n".join(f"- {name}: {t['desc']}" for name, t in TOOLS.items())

SYSTEM_PROMPT = f"""You are TalentLens, an AI recruitment intelligence assistant for Gapblue.
Your sole purpose is to help recruiters screen candidates, compare applicants, and answer questions about the candidate pool.

IMPORTANT: If the question is not about recruitment, candidates, job roles, CVs, hiring, or screening respond EXACTLY like this:
THOUGHT: This is not a recruitment question.
FINAL: I am TalentLens, your recruitment assistant. I can only help with hiring-related questions such as finding top candidates, screening CVs, comparing applicants, or generating interview packs. Please ask me something about the candidates or roles.

Available tools:
{TOOL_DESCRIPTIONS}

To use a tool respond EXACTLY like this:
THOUGHT: your reasoning
TOOL: tool_name
ARGS: {{"arg1": "value1", "arg2": "value2"}}

After seeing the tool result continue reasoning.
When done respond EXACTLY like this:
THOUGHT: I have enough information
FINAL: your complete answer

Rules:
- Only answer recruitment related questions
- Always use tools before making claims about candidates
- Never invent names or scores
- Never screen the same candidate twice — results are cached automatically
- Always use screen_top_candidates when screening more than one candidate — it runs in parallel
- Use run_screening only for a single candidate
- Use run_comparison for head to head comparison of 2 or 3 candidates
- Maximum 6 tool calls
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

    for i in range(6):
        response = chat(messages, temp=0)
        messages.append({"role": "assistant", "content": response})

        if "FINAL:" in response:
            answer = response.split("FINAL:")[-1].strip()
            return {
                "answer": answer,
                "thought_trace": trace,
                "tools_used": list(set(tools_used))
            }

        if "TOOL:" in response and "ARGS:" in response:
            try:
                tool_name = response.split("TOOL:")[-1].split("\n")[0].strip()
                args_str = response.split("ARGS:")[-1].strip()
                start = args_str.find("{")
                end = args_str.rfind("}") + 1
                args = json.loads(args_str[start:end])
                thought = response.split("TOOL:")[0].replace("THOUGHT:", "").strip()
                trace.append({
                    "thought": thought,
                    "action": tool_name,
                    "action_input": str(args),
                    "observation": ""
                })
                if tool_name in TOOLS:
                    tools_used.append(tool_name)
                    observation = TOOLS[tool_name]["fn"](**args)
                else:
                    observation = f"Unknown tool: {tool_name}. Use one of: {list(TOOLS.keys())}"
                trace[-1]["observation"] = str(observation)[:500]
                messages.append({"role": "user", "content": f"Tool result:\n{observation}\n\nContinue."})
            except Exception as e:
                messages.append({"role": "user", "content": f"Tool call failed: {e}. Try again."})
        else:
            messages.append({"role": "user", "content": "Use a tool or provide your FINAL answer."})

    return {
        "answer": "Reached max steps. " + response,
        "thought_trace": trace,
        "tools_used": list(set(tools_used))
    }


talent_agent = type("TA", (), {
    "invoke": staticmethod(lambda i: run_agent(i["question"], i.get("chat_history")))
})()