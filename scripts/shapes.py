"""Structural reading of provider-shaped model output. No words are matched.

inspect(msgs) -> Shape(tool, text, reas, hidden, unknown)
  tool     a tool call is present (Anthropic tool_use/server_tool_use; OpenAI Responses function_call,
           computer_call, custom_tool_call, local_shell_call; chat-completions tool_calls;
           Gemini functionCall)
  text     visible message text, joined (Anthropic text, Responses output_text, chat content string,
           Gemini parts without thought=true, refusals)
  reas     visible reasoning text, joined (Anthropic thinking, Responses reasoning summary/content,
           chat reasoning_content/reasoning, Gemini parts with thought=true)
  hidden   the output contains reasoning that exposes no text (redacted_thinking, encrypted Responses
           reasoning, encrypted chat reasoning_details, Gemini thoughtSignature without thought text),
           whether or not visible reasoning is also present. Where there is no visible reasoning,
           reasoning length is unavailable, not zero.
  unknown  an item or content block of a type none of the rules recognize (diagnostic)

Shapes were written from the dataset's raw rows (Anthropic Messages, OpenAI Responses,
OpenAI-style chat completions, Gemini candidates/parts). Revised 2026-11-25 after a Codex review
found Anthropic messages (type "message") were routed to the Responses branch.
"""
from typing import NamedTuple

TOOL_ITEM_TYPES = {"function_call", "computer_call", "custom_tool_call", "local_shell_call",
                   "mcp_call", "web_search_call", "file_search_call", "code_interpreter_call"}
TOOL_BLOCK_TYPES = {"tool_use", "server_tool_use", "mcp_tool_use"}
TEXT_BLOCK_TYPES = {"text", "output_text", "refusal"}
KNOWN_KEYS = {"type", "content", "tool_calls", "reasoning_content", "reasoning", "parts",
              "candidates", "role", "functionCall"}
KNOWN_ITEM_TYPES = TOOL_ITEM_TYPES | {"reasoning", "message", None}
KNOWN_BLOCK_TYPES = TOOL_BLOCK_TYPES | TEXT_BLOCK_TYPES | TOOL_ITEM_TYPES | {
    "thinking", "redacted_thinking", "image", "tool_result", "server_tool_result", "web_search_tool_result"}


class Shape(NamedTuple):
    tool: bool
    text: str
    reas: str
    hidden: bool
    unknown: bool


def _block_text(b):
    t = b.get("text")
    if isinstance(t, str):
        return t
    r = b.get("refusal")
    return r if isinstance(r, str) else ""


def inspect(msgs):
    st = {"tool": False, "hidden": False, "unknown": False}
    text, reas = [], []

    def parts(ps):
        for p in ps or []:
            if not isinstance(p, dict):
                continue
            if "functionCall" in p:
                st["tool"] = True
            t = p.get("text")
            if isinstance(t, str) and t:
                (reas if p.get("thought") else text).append(t)
            elif p.get("thoughtSignature") or p.get("thought_signature"):
                st["hidden"] = True

    def item(it):
        if not isinstance(it, dict):
            return
        if "candidates" in it:  # Gemini response envelope
            for c in it.get("candidates") or []:
                if isinstance(c, dict):
                    item(c.get("content") if isinstance(c.get("content"), dict) else c)
            return
        t = it.get("type")
        recognized = False
        if t not in KNOWN_ITEM_TYPES:
            st["unknown"] = True
        if t in TOOL_ITEM_TYPES:
            st["tool"] = True
            recognized = True
        if t == "reasoning":  # OpenAI Responses reasoning item
            recognized = True
            got = False
            for b in (it.get("summary") or []) + (it.get("content") or []):
                if isinstance(b, dict) and isinstance(b.get("text"), str) and b["text"]:
                    reas.append(b["text"])
                    got = True
            if not got and (it.get("encrypted_content") or it.get("summary") is not None):
                st["hidden"] = True
            return
        if it.get("tool_calls"):
            st["tool"] = True
            recognized = True
        for k in ("reasoning_content", "reasoning"):
            v = it.get(k)
            if isinstance(v, str) and v:
                reas.append(v)
                recognized = True
        rd = it.get("reasoning_details")  # OpenRouter-style chat reasoning
        if isinstance(rd, list):
            recognized = True
            has_plain = any(isinstance(it.get(k), str) and it.get(k) for k in ("reasoning_content", "reasoning"))
            for b in rd:
                if not isinstance(b, dict):
                    continue
                txt = b.get("text") or b.get("summary")
                if isinstance(txt, str) and txt:
                    if not has_plain:  # the plain field already carries the same reasoning
                        reas.append(txt)
                elif b.get("data") or b.get("type") == "reasoning.encrypted":
                    st["hidden"] = True
        if isinstance(it.get("refusal"), str) and it.get("refusal") and t is None:
            text.append(it["refusal"])  # chat-completions top-level refusal
            recognized = True
        if "parts" in it:
            parts(it.get("parts"))
            recognized = True
        if "functionCall" in it:
            st["tool"] = True
            recognized = True
        c = it.get("content")
        if isinstance(c, str):
            if c:
                text.append(c)
            recognized = True
        elif isinstance(c, list):
            recognized = True
            for b in c:
                if not isinstance(b, dict):
                    continue
                bt = b.get("type")
                if bt in TOOL_BLOCK_TYPES:
                    st["tool"] = True
                elif bt in TEXT_BLOCK_TYPES:
                    s = _block_text(b)
                    if s:
                        text.append(s)
                elif bt == "thinking":
                    s = b.get("thinking")
                    if isinstance(s, str) and s:
                        reas.append(s)
                    else:
                        st["hidden"] = True
                elif bt == "redacted_thinking":
                    st["hidden"] = True
                elif bt in TOOL_ITEM_TYPES:
                    st["tool"] = True
                if bt not in KNOWN_BLOCK_TYPES:
                    st["unknown"] = True
        elif c is None and t == "message":
            recognized = True
        if not recognized and not (set(it) & KNOWN_KEYS):
            st["unknown"] = True

    if isinstance(msgs, list):
        for it in msgs:
            item(it)
    elif isinstance(msgs, dict):
        item(msgs)
    return Shape(st["tool"], " ".join(text).strip(), " ".join(reas).strip(), st["hidden"], st["unknown"])


def tool_names(msgs):
    """Names of tool calls in the output (structural field 'name', not text search)."""
    out = []
    items = msgs if isinstance(msgs, list) else [msgs] if isinstance(msgs, dict) else []
    expanded = []
    for it in items:
        if isinstance(it, dict) and "candidates" in it:  # Gemini envelope
            for c in it.get("candidates") or []:
                if isinstance(c, dict):
                    expanded.append(c.get("content") if isinstance(c.get("content"), dict) else c)
        else:
            expanded.append(it)
    for it in expanded:
        if not isinstance(it, dict):
            continue
        if it.get("type") in TOOL_ITEM_TYPES and it.get("name"):
            out.append(it["name"])
        for tc in it.get("tool_calls") or []:
            if isinstance(tc, dict):
                f = tc.get("function") or {}
                out.append(f.get("name") or tc.get("name"))
        c = it.get("content")
        if isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") in TOOL_BLOCK_TYPES:
                    out.append(b.get("name"))
        for p in it.get("parts") or []:
            if isinstance(p, dict) and isinstance(p.get("functionCall"), dict):
                out.append(p["functionCall"].get("name"))
    return [n for n in out if n]


GEM_BLOCK = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


def _items(msgs):
    out = msgs if isinstance(msgs, list) else [msgs] if isinstance(msgs, dict) else []
    return [it for it in out if isinstance(it, dict)]


def refusal_kind(msgs):
    """Provider refusal marker, by structure: Anthropic stop_reason 'refusal'; Responses content block of
    type 'refusal'; chat 'refusal' field or finish_reason 'content_filter'; Gemini finishReason in a
    blocking set. None if no marker. (Added 2026-11-25; Greg: refusals are a separate mechanism.)"""
    for it in _items(msgs):
        if it.get("stop_reason") == "refusal":
            return "anthropic"
        c = it.get("content")
        if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "refusal" for b in c):
            return "responses"
        if (isinstance(it.get("refusal"), str) and it["refusal"]) or it.get("finish_reason") == "content_filter":
            return "chat"
        for ch in it.get("choices") or []:
            if isinstance(ch, dict) and (ch.get("finish_reason") == "content_filter"
                                         or (ch.get("message") or {}).get("refusal")):
                return "chat"
        for cand in it.get("candidates") or []:
            if isinstance(cand, dict) and cand.get("finishReason") in GEM_BLOCK:
                return "gemini"
    return None


def hidden_kinds(msgs):
    """Which mechanism hides reasoning, by structure (added 2026-11-25):
      openai_encrypted   Responses reasoning item with encrypted_content and no summary text
      chat_encrypted     chat reasoning_details entry of type reasoning.encrypted (or with data, no text)
      gemini_signature   Gemini part carrying only a thoughtSignature
      anthropic_redacted redacted_thinking block (the provider's safety system redacted the thinking)
      anthropic_empty    thinking block with no text"""
    k = set()
    for it in _items(msgs):
        for cand in it.get("candidates") or []:
            for p in ((cand or {}).get("content") or {}).get("parts") or []:
                if isinstance(p, dict) and not p.get("text") and (p.get("thoughtSignature") or p.get("thought_signature")) \
                        and not p.get("functionCall"):
                    k.add("gemini_signature")
        if it.get("type") == "reasoning":
            if not any(isinstance(s, dict) and s.get("text") for s in it.get("summary") or []) \
                    and not any(isinstance(s, dict) and s.get("text") for s in it.get("content") or []):
                if it.get("encrypted_content"):
                    k.add("openai_encrypted")
        for rd in it.get("reasoning_details") or []:
            if isinstance(rd, dict) and (rd.get("type") == "reasoning.encrypted" or (rd.get("data") and not rd.get("text"))):
                k.add("chat_encrypted")
        c = it.get("content")
        for b in c if isinstance(c, list) else []:
            if isinstance(b, dict):
                if b.get("type") == "redacted_thinking":
                    k.add("anthropic_redacted")
                elif b.get("type") == "thinking" and not b.get("thinking"):
                    k.add("anthropic_empty")
    return k
