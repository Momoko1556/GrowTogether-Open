"""Transport-independent API and safe, local reward drafts."""
import hashlib
from core import DomainError
from mentor_bridge import permission

ACTIONS = {
    "dashboard": ("Read current authorized growth state", {}),
    "save_protocol": ("Save user-confirmed growth agreement", {"confirmed":"boolean","mentor_name":"string","timezone":"string","style":"string","intensity":"integer","survey":"object","reminder_time":"string"}),
    "create_goal": ("Create an agreed goal", {"name":"string","category":"string","current_level":"string","target":"number","unit":"string","cadence":"string","minimum":"number","start_date":"string","end_date":"string","reward_title":"string","reward_type":"string","reward_tier":"string","reward_threshold":"number","role_reference":"string","verification":"string","reward_rules":"array","intensity":"integer","style":"string","reminder_time":["string","null"],"reminder_days":"array"}),
    "update_goal": ("Revise an agreed goal without changing its history", {"goal_id":"string","confirmed":"boolean","expected_version":"integer","changes":"object"}),
    "goal_state": ("Pause, resume, or complete a goal", {"goal_id":"string","state":"string"}),
    "rest": ("Set or undo an explicit rest day", {"date":"string","resting":"boolean"}),
    "checkin": ("Record verified/self-reported completion with a stable request key", {"goal_id":"string","date":"string","quantity":"number","idempotency_key":"string"}),
    "claim_reward": ("Record one earned reward's final text and optional asset reference", {"reward_id":"string","content":"string","asset_ref":"string"}),
    "reward_draft": ("Draft a locally generated contextual text reward without issuing it", {"reward_id":"string","character_style":"string"}),
    "review": ("Read the seven-day review preview", {}),
    "save_review": ("Save an agreed review and recommendations; never auto-increase goals", {"notes":"string","changes":["string","array"]}),
    "reminders": ("Read due events; does not mark them sent", {}),
    "ack_reminder": ("Acknowledge an actually delivered reminder by key", {"key":"string"}),
    "export": ("Export authorized profile data only", {}),
    "delete": ("Delete this profile's data after explicit user confirmation; confirm=DELETE", {"confirm":"string"}),
}
REQUIRED = {"save_protocol":["confirmed"],"create_goal":["name","target","cadence"], "update_goal":["goal_id","confirmed","changes"],"goal_state":["goal_id","state"],"rest":["date","resting"],"checkin":["goal_id","date","quantity","idempotency_key"],"claim_reward":["reward_id","content"],"reward_draft":["reward_id"],"save_review":["notes"],"ack_reminder":["key"],"delete":["confirm"]}
V2 = {
    "mentor_context": ("Read a minimal current business snapshot without host memory or raw profile", {}),
    "propose": ("Queue an exact change for owner review; this never applies business changes", {"action":"string","payload":"object","request_id":"string"}),
    "proposal_status": ("Check if the owner applied a proposed change", {"proposal_id":"string"}),
    "owner_pending": ("Owner only: read exact pending proposals", {}),
    "owner_decide": ("Owner only: review and approve or reject a named proposal", {"proposal_id":"string","decision":"string"}),
    "enroll_confirmed": ("Owner only: apply a confirmed protocol and goals in one transaction", {"confirmed":"boolean","idempotency_key":"string","protocol":"object","goals":"array"}),
    "confirm_checkin": ("Resolve similar activity after owner confirmation", {"pending_id":"string","decision":"string","confirmed":"boolean"}),
    "list_pending_checkins": ("List pending duplicate decisions in the current profile", {}),
    "correct_checkin": ("Owner only: correct or void an entry, with audit and version check", {"checkin_id":"string","expected_version":"integer","confirmed":"boolean","idempotency_key":"string","reason":"string","date":"string","quantity":"number","void":"boolean"}),
    "checkin_history": ("Read correction history for a single entry", {"checkin_id":"string"}),
    "reminder_reserve": ("Scheduler only: reserve and return freshly due notifications", {}),
    "reminder_validate": ("Scheduler only: recheck live state immediately before sending", {"key":"string","token":"string"}),
    "reminder_outcome": ("Scheduler only: record the actual send result without delivery overclaim", {"key":"string","token":"string","outcome":"string","receipt":"string"}),
    "reward_context": ("Read a minimised creative brief for an earned reward", {"reward_id":"string"}),
    "reward_begin": ("Reserve an earned reward generation attempt", {"reward_id":"string","request_id":"string"}),
    "reward_finish": ("Store original host-authored text and optional actual image bytes with SHA-256", {"reward_id":"string","attempt_id":"string","format":"string","content":"string","asset_base64":"string","asset_sha256":"string"}),
    "reward_fail": ("Record unsuccessful generation without losing the earned reward", {"reward_id":"string","attempt_id":"string","reason":"string"}),
    "reward_publish": ("Mark a successfully stored reward as issued in this authorized flow", {"reward_id":"string","attempt_id":"string"}),
    "reward_collect": ("Save an issued reward in the user's collection", {"reward_id":"string"}),
    "reward_asset": ("Read existing stored image bytes for an earned reward", {"reward_id":"string"}),
}
ACTIONS.update(V2)
REQUIRED.update({
    "propose":["action","payload","request_id"],"proposal_status":["proposal_id"],"owner_decide":["proposal_id","decision"],
    "enroll_confirmed":["confirmed","idempotency_key","protocol","goals"],
    "confirm_checkin":["pending_id","decision","confirmed"],"correct_checkin":["checkin_id","expected_version","confirmed","idempotency_key","reason"],
    "checkin_history":["checkin_id"],"reminder_validate":["key","token"],"reminder_outcome":["key","token","outcome"],
    "reward_context":["reward_id"],"reward_begin":["reward_id","request_id"],"reward_finish":["reward_id","attempt_id","format"],
    "reward_fail":["reward_id","attempt_id","reason"],"reward_publish":["reward_id","attempt_id"],"reward_collect":["reward_id"],"reward_asset":["reward_id"],
})
MENTOR_ACTIONS={"mentor_context","propose","proposal_status","checkin","review","reward_context",
                "reward_begin","reward_finish","reward_fail","reward_publish","reward_collect"}
SCHEDULER_ACTIONS={"reminder_reserve","reminder_validate","reminder_outcome"}
REWARD_WRITES={"reward_begin","reward_finish","reward_fail","reward_publish","reward_collect"}

READ_ONLY = {"dashboard","reward_draft","review","reminders","export","mentor_context","proposal_status","owner_pending","list_pending_checkins","checkin_history","reward_context","reward_asset"}

def reward_draft(core, args):
    if not isinstance(args.get("reward_id"), str):
        raise DomainError("需要奖励编号")
    dash = core.call("dashboard", {})
    reward = next((x for x in dash.get("rewards",[]) if x.get("id")==args["reward_id"]),None)
    if not reward:
        raise DomainError("奖励尚未解锁")
    goal = next((x for x in dash.get("goals",[]) if x.get("id")==reward.get("goal_id")),{})
    name=goal.get("name") or "自己的计划"
    mentor=(dash.get("protocol") or {}).get("mentor_name") or "你的导师"
    title=reward.get("title") or "星庭纪念"
    color=args.get("character_style",goal.get("role_reference","")[:160])
    if not isinstance(color,str) or len(color)>160:
        raise DomainError("角色特征须为不超过 160 字的文本")
    variant=int(hashlib.sha256(args["reward_id"].encode()).hexdigest()[:8],16)%3
    lead=("星庭的灯亮了一盏。","把今天折成一张小小的书签。","给今天留一枚不必向谁证明的印章。")[variant]
    line=("真正值得收藏的是你练过的那一次。","这些时间没有消失，已经变成了你的本领。","不为连胜，只为下次更从容地开始。")[variant]
    scene=f"镜头里，{mentor}带着这样的形象细节：{color.strip()}。" if color.strip() else f"{mentor}把它放在窗边。"
    return {"title":title,"content":f"《{title}》\n\n{lead}你为「{name}」完成了一段约定的练习。{scene}{line}\n\n想休息也可以，下一次照自己的节奏来。","provider":"local_contextual_text_draft","issued":False}

def dispatch(core, name, args, role="owner"):
    if name not in ACTIONS:
        raise DomainError("未知操作")
    if not isinstance(args,dict):
        raise DomainError("参数必须是 JSON 对象")
    if role=="mentor":
        if name not in MENTOR_ACTIONS:
            raise DomainError("此操作必须由本机所有者授权；使用提案，不得绕过。",403)
        if name=="checkin" or name in REWARD_WRITES:
            # Enforce policy in the same SQLite transaction as the write; do not race with revocation.
            return core.call_authorized(name,args,"checkin" if name=="checkin" else "reward")
    elif role=="scheduler":
        if name not in SCHEDULER_ACTIONS:
            raise DomainError("调度角色仅可读取及处理自己的提醒",403)
    elif role!="owner":
        raise DomainError("未知角色",403)
    if name=="reward_draft":
        return reward_draft(core,args)
    return core.call(name,args)
