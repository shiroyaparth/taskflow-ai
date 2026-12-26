import logging
from datetime import datetime
from fastapi import HTTPException
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app import models
from services.ai import provider, context, prompts, parser

# In-memory daily summary cache per (user_id, date_str)
DAILY_SUMMARY_CACHE: Dict[str, str] = {}

def process_chat_message(user_message: str, user: models.User, db: Session) -> str:
    """
    Orchestrates AI chat processing: fetches context, formats prompt, calls provider.
    """
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)

    messages = [
        {"role": "system", "content": f"{prompts.SYSTEM_BASE_PROMPT}\n\n=== USER CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": user_message}
    ]
    res = provider.generate(messages)
    return res.get("content", "Sorry, I couldn't process your request.")

def get_productivity_coaching(user: models.User, db: Session, query: Optional[str] = None) -> str:
    """
    Provides context-aware productivity coaching based on real user tasks.
    """
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)
    user_query = query if query else "What should I work on today?"

    messages = [
        {"role": "system", "content": f"{prompts.COACH_SYSTEM_PROMPT}\n\n=== USER TASK CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": user_query}
    ]
    res = provider.generate(messages)
    return res.get("content", "Could not generate coaching advice at this time.")

def breakdown_task(task_title: str, user: models.User, db: Session) -> Dict[str, Any]:
    """
    Decomposes a task title into structured subtasks using JSON mode.
    """
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)

    messages = [
        {"role": "system", "content": f"{prompts.BREAKDOWN_SYSTEM_PROMPT}\n\n=== USER CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": f"Decompose this task into subtasks: {task_title}"}
    ]

    res = provider.generate(messages, json_mode=True)
    content = res.get("content", "{}")
    try:
        parsed = parser.parse_json_response(content)
        items = [
            {"title": str(i["title"]).strip()[:255],
             "priority": i.get("priority") if i.get("priority") in ("low", "medium", "high") else "medium",
             "description": str(i.get("description") or "")}
            for i in parsed["subtasks"] if str(i.get("title") or "").strip()
        ]
        if items:
            return {"task_title": task_title, "subtasks": items}
    except Exception:
        logging.warning("Invalid AI breakdown", exc_info=True)
    raise HTTPException(status_code=502, detail="The AI returned an invalid response. Try again.")

def parse_natural_language_task(nl_input: str, user: models.User, db: Session) -> Dict[str, Any]:
    """
    Parses freeform text like "Tomorrow 6 PM Gym" or "Urgent bugfix" into structured task fields.
    """
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)

    messages = [
        {"role": "system", "content": f"{prompts.PARSE_TASK_PROMPT}\n\n=== USER CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": f"Parse task: {nl_input}"}
    ]

    res = provider.generate(messages, json_mode=True)
    content = res.get("content", "{}")
    try:
        parsed = parser.parse_json_response(content)
        title = str(parsed.get("title") or "").strip()[:255]
        if title:
            priority = parsed.get("priority")
            return {"title": title,
                    "priority": priority if priority in ("low", "medium", "high") else "medium",
                    "description": str(parsed.get("description") or "")}
    except Exception:
        logging.warning("Invalid AI task", exc_info=True)
    raise HTTPException(status_code=502, detail="The AI returned an invalid response. Try again.")

def generate_daily_summary(user: models.User, db: Session, force_refresh: bool = False) -> str:
    """
    Auto-generates a structured daily summary: completed today, pending, 2-3 actionable suggestions.
    Cached per (user_id, today_date).
    """
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    cache_key = f"{user.id}_{today_str}"

    if not force_refresh and cache_key in DAILY_SUMMARY_CACHE:
        return DAILY_SUMMARY_CACHE[cache_key]

    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)

    messages = [
        {"role": "system", "content": f"{prompts.DAILY_SUMMARY_PROMPT}\n\n=== USER CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": f"Generate my daily executive summary for today ({today_str})."}
    ]

    res = provider.generate(messages)
    summary = res.get("content", "Unable to generate daily summary.")
    DAILY_SUMMARY_CACHE[cache_key] = summary
    return summary

def generate_weekly_report(user: models.User, db: Session) -> str:
    """
    Aggregates weekly task statistics and generates AI narrative insights.
    """
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)
    stats = user_ctx["stats"]

    total = stats["total_tasks"]
    completed = stats["completed_count"]
    pending = stats["pending_count"]
    high = stats["high_priority_pending"]
    rate = round((completed / total * 100), 1) if total > 0 else 0.0

    messages = [
        {"role": "system", "content": f"{prompts.WEEKLY_REPORT_PROMPT}\n\n=== AGGREGATE WEEKLY STATS & TASK CONTEXT ===\nCompletion Rate: {rate}%\nTotal: {total}, Completed: {completed}, Pending: {pending}, High Priority Pending: {high}\n\n{formatted_ctx}"},
        {"role": "user", "content": "Synthesize this week's task metrics into an executive narrative productivity report."}
    ]

    res = provider.generate(messages)
    return res.get("content", "Unable to generate weekly productivity report.")

def parse_search_intent(query_text: str, user: models.User, db: Session) -> Dict[str, Any]:
    """
    Translates natural language search queries into structured task filters.
    AI's role is intent -> filter mapping, preserving existing database query execution logic.
    """
    lower = query_text.lower()
    
    user_ctx = context.build_user_context(user, db)
    formatted_ctx = context.format_context_for_prompt(user_ctx)

    messages = [
        {"role": "system", "content": f"{prompts.INTENT_FILTER_PROMPT}\n\n=== USER CONTEXT ===\n{formatted_ctx}"},
        {"role": "user", "content": f"Parse search intent: {query_text}"}
    ]

    res = provider.generate(messages, json_mode=True)
    content = res.get("content", "{}")
    try:
        parsed = parser.parse_json_response(content)
        return {
            "priority": parsed.get("priority"),
            "status": parsed.get("status"),
            "query": parsed.get("query")
        }
    except Exception:
        pass

    return {"priority": None, "status": None, "query": query_text}
