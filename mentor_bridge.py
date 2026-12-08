"""Minimal context, owner-gated proposals and durable notification receipts."""
from datetime import timedelta
import hashlib
import json
import secrets
from core import DomainError

ACTIONS={"mentor_context","propose","proposal_status","owner_pending","owner_decide",
         "reminder_reserve","reminder_validate","reminder_outcome"}
ALLOWED={
    "enroll_confirmed": {"protocol","goals","idempotency_key"},
    "save_protocol": {"mentor_name","timezone","style","intensity","survey","reminder_time"},
    "create_goal": {"name","category","current_level","target","minimum","unit","cadence","start_date","end_date","reward_title","reward_type","reward_threshold","reward_tier","reward_rules","role_reference","verification","style","intensity","reminder_time","reminder_days"},
    "update_goal": {"goal_id","expected_version","changes"},
    "goal_state": {"goal_id","state"},
    "rest": {"date","resting"},
    "checkin": {"goal_id","date","quantity","idempotency_key"},
    "confirm_checkin": {"pending_id","decision"},
    "correct_checkin": {"checkin_id","expected_version","idempotency_key","date","quantity","void","reason"},
    "save_review": {"notes","changes"},
}
LABELS={"enroll_confirmed":"建立协作协议和目标","save_protocol":"修改协作协议","create_goal":"新增目标","update_goal":"修改目标",
        "goal_state":"修改目标状态","rest":"修改休息日","checkin":"确认单次打卡","confirm_checkin":"处理疑似重复记录",
        "correct_checkin":"纠正已有打卡","save_review":"保存复盘"}
PERMISSIONS={"checkin":"allow_chat_checkins","reward":"allow_chat_rewards","schedule":"allow_scheduled_reminders"}

def permission(protocol, key):
    return bool(protocol and protocol.get("confirmed") and protocol.get("survey",{}).get(PERMISSIONS[key]) is True)

def _token(v,label="编号"):
    if not isinstance(v,str) or not 1<=len(v)<=160:
        raise DomainError(label+"无效")
    return v

def _summary(row):
    return {k:row[k] for k in ("id","action","state","created_at","expires_at","summary")}

def _small(data):
    payload=json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    if len(payload.encode())>14000:
        raise DomainError("只接受必要的配置，不接收长文本、聊天历史或媒体")
    return payload

def _context(core,cx):
    dash=core._dashboard(cx,{})
    p=dash.get("protocol")
    review=core._review(cx,{})
    def goal(g):
        fields=("id","name","state","cadence","unit","progress","version","in_window","verification")
        return {k:g[k] for k in fields if k in g}
    return {"date":dash["date"],"protocol":{k:p[k] for k in ("version","mentor_name","timezone","style","intensity","reminder_time","confirmed")} if p else None,
            "permissions":{k:permission(p,k) for k in PERMISSIONS},
            "goals":[goal(g) for g in dash["goals"]],
            "rewards":[{"id":r["id"],"title":r["title"],"state":r.get("studio",{}).get("state",r.get("status"))} for r in dash["rewards"]][-30:],
            "review_ready":bool(review["ready"]),"resting":dash["date"] in dash["rest_dates"],
            "next_reminder":dash.get("reminders",{}).get("next"),
            "context_note":"本地业务状态，不含或改写宿主记忆。无记录不是失约；不要复述不必要的资料。"}

def _binding(core,cx,action,payload):
    p=core._protocol(cx)
    pv=p["version"] if p else 0
    gid=payload.get("goal_id")
    g=core._get(cx,"goals",gid) if isinstance(gid,str) and gid else None
    return {"protocol":pv,"goal_state":g["state"] if g else None,"goal_version":g["version"] if g else None}

def _proposal(core,cx,d):
    action=d.get("action")
    payload=d.get("payload")
    rid=_token(d.get("request_id"),"请求编号")
    if not isinstance(action,str) or action not in ALLOWED or not isinstance(payload,dict) or not payload:
        raise DomainError("不支持的待确认操作")
    if set(payload)-ALLOWED[action]:
        raise DomainError("提案含不允许字段；宿主不能自行提交 confirmed")
    if action=="enroll_confirmed":
        if not isinstance(payload.get("protocol"),dict) or not isinstance(payload.get("goals"),list):
            raise DomainError("初始化需要协议对象和目标列表")
        if set(payload["protocol"])-ALLOWED["save_protocol"] or any(not isinstance(g,dict) or set(g)-ALLOWED["create_goal"] for g in payload["goals"]):
            raise DomainError("初始化计划包含未知字段")
    fingerprint=hashlib.sha256(_small([action,payload]).encode()).hexdigest()
    rows=core._all(cx,"mentor_proposals")
    old=next((r for r in rows if r["request_id"]==rid),None)
    if old:
        if old["fingerprint"]!=fingerprint:
            raise DomainError("请求编号已用于其他提案",409)
        return _summary(old)
    now=core._now()
    if sum(r["state"]=="pending" and r["expires_at"]>now.isoformat() for r in rows)>=25:
        raise DomainError("待确认提案过多，请先处理现有提案",409)
    row={"id":secrets.token_urlsafe(18),"request_id":rid,"fingerprint":fingerprint,
         "action":action,"payload":payload,"binding":_binding(core,cx,action,payload),
         "state":"pending","summary":LABELS[action],"created_at":now.isoformat(),
         "expires_at":(now+timedelta(minutes=45)).isoformat()}
    core._put(cx,"mentor_proposals",row["id"],row)
    return _summary(row)

def _get_proposal(core,cx,d):
    row=core._get(cx,"mentor_proposals",_token(d.get("proposal_id"),"提案编号"))
    if not row:
        raise DomainError("找不到提案",404)
    return row

def _decide(core,cx,d):
    row=_get_proposal(core,cx,d)
    decision=d.get("decision")
    if decision not in ("approve","reject"):
        raise DomainError("请选择批准或拒绝")
    if row["state"] in {"applied","rejected"}:
        if row["state"] != ("applied" if decision=="approve" else "rejected"):
            raise DomainError("提案已经作了相反决定",409)
        return _summary(row)
    if row["expires_at"]<=core._now().isoformat():
        raise DomainError("提案已过期，请重新核对状态再提交",409)
    action,payload=row["action"],row["payload"]
    if decision=="approve":
        if _binding(core,cx,action,payload)!=row["binding"]:
            raise DomainError("协议或目标已改变，请查看新状态再提案",409)
        if action=="enroll_confirmed" and (core._protocol(cx) or core._all(cx,"goals")):
            raise DomainError("已有协议或目标；请分别提出修改，不重建旧档",409)
        result=core._apply(cx,action,{**payload,"confirmed":True})
        row["state"]="applied"
    else:
        result=None
        row["state"]="rejected"
    row["decided_at"]=core._stamp()
    core._put(cx,"mentor_proposals",row["id"],row)
    return {**_summary(row),"result":result}

def _fresh(core,cx,key):
    p=core._protocol(cx)
    if not permission(p,"schedule"):
        return None
    return next((x for x in core._reminders(cx,{})["due"] if x["key"]==key),None)

def _fingerprint(event, protocol_version):
    return hashlib.sha256(_small([event,protocol_version]).encode()).hexdigest()

def _reserved_conflict(core,cx,event,ignore=None):
    goal_ids={g["id"] for g in event.get("goals",[])}
    if not goal_ids:
        return False
    now=core._now().isoformat()
    for r in core._all(cx,"mentor_delivery"):
        if r["key"]==ignore or r.get("date")!=event.get("date"):
            continue
        locked=(r["state"] in {"dispatching","unknown","accepted"} or
                (r["state"]=="reserved" and r["expires_at"]>now))
        if locked and goal_ids.intersection(r.get("goal_ids",[])):
            return True
    return False

def _reserve(core,cx,d):
    now=core._now().isoformat()
    p=core._protocol(cx)
    if not p:
        return {"status":"unknown","reason":"no_confirmed_agreement","events":[]}
    if not permission(p,"schedule"):
        return {"status":"disabled","reason":"no_schedule_permission","events":[]}
    events=[]
    for e in core._reminders(cx,{})["due"]:
        row=core._get(cx,"mentor_delivery",e["key"])
        # A crashed process after dispatch may have sent the message: do not auto-retry a lease.
        if row and ((row["state"] not in {"failed","stale"} and not
                     (row["state"]=="reserved" and row["expires_at"]<=now)) or row["retries"]>=2):
            continue
        if _reserved_conflict(core,cx,e,ignore=e["key"]):
            continue
        token=secrets.token_urlsafe(24)
        lease={"key":e["key"],"token":token,"state":"reserved","fingerprint":_fingerprint(e,p["version"]),
               "date":e.get("date"),"goal_ids":[g["id"] for g in e.get("goals",[])],
               "reserved_at":now,"expires_at":(core._now()+timedelta(minutes=10)).isoformat(),
               "retries":(row["retries"]+1 if row else 0)}
        core._put(cx,"mentor_delivery",e["key"],lease)
        # Only allowlisted state, not the entire profile or survey, goes to a scheduler.
        events.append({**e,"token":token,"expires_at":lease["expires_at"],
                       "context":{"style":p["style"],"intensity":p["intensity"],"mentor_name":p["mentor_name"],
                                  "unlogged_is_unknown":True}})
    return {"status":"ready" if events else "quiet","events":events}

def _lease(core,cx,d):
    key=_token(d.get("key"),"提醒编号")
    token=_token(d.get("token"),"提醒租约")
    row=core._get(cx,"mentor_delivery",key)
    if not row or not secrets.compare_digest(row["token"],token):
        raise DomainError("提醒租约无效",409)
    return row

def _validate(core,cx,d):
    row=_lease(core,cx,d)
    if row["state"]!="reserved" or row["expires_at"]<=core._now().isoformat():
        return {"send":False,"reason":"inactive_lease"}
    event=_fresh(core,cx,row["key"])
    if (not event or _reserved_conflict(core,cx,event,ignore=row["key"]) or
            _fingerprint(event,core._protocol(cx)["version"])!=row["fingerprint"]):
        row["state"]="stale"
        core._put(cx,"mentor_delivery",row["key"],row)
        return {"send":False,"reason":"state_changed"}
    row["state"]="dispatching"
    core._put(cx,"mentor_delivery",row["key"],row)
    return {"send":True,"event":event}

def _outcome(core,cx,d):
    row=_lease(core,cx,d)
    result=d.get("outcome")
    if result not in {"accepted","failed","unknown"}:
        raise DomainError("提醒结果必须为已接受、失败或未知")
    receipt=d.get("receipt","")
    if result=="accepted":
        receipt=_token(receipt,"发送回执")
    elif receipt:
        raise DomainError("仅已接受的发送可以记录回执")
    if row["state"]==result and row.get("receipt","")==receipt:
        return {"state":result,"duplicate":True}
    if row["state"]!="dispatching":
        raise DomainError("提醒未进入发送阶段；不得伪造回执",409)
    row.update(state=result,receipt=receipt,finished_at=core._stamp())
    core._put(cx,"mentor_delivery",row["key"],row)
    # Record accepted handoff, not human read/delivery; don't require the task to still be due.
    if result=="accepted":
        core._put(cx,"outbox",row["key"],{"key":row["key"],"type":row["key"].split(":")[0],"date":core._now(core._protocol(cx)).date().isoformat(),"acknowledged_at":core._stamp(),"delivery":"accepted","goal_ids":row.get("goal_ids",[])})
    return {"state":result,"duplicate":False}

def export_metadata(core,cx):
    return {table:[{k:v for k,v in row.items() if k not in {"token","fingerprint","request_id"}} for row in core._all(cx,table)]
            for table in ("mentor_proposals","mentor_delivery")}

def handle(core,cx,action,d):
    if action=="mentor_context": return _context(core,cx)
    if action=="propose": return _proposal(core,cx,d)
    if action=="proposal_status":
        row=_get_proposal(core,cx,d)
        return {**_summary(row),"state":"expired" if row["state"]=="pending" and row["expires_at"]<=core._now().isoformat() else row["state"]}
    if action=="owner_pending":
        now=core._now().isoformat()
        return {"proposals":[{**_summary(r),"payload":r["payload"]} for r in core._all(cx,"mentor_proposals") if r["state"]=="pending" and r["expires_at"]>now]}
    if action=="owner_decide": return _decide(core,cx,d)
    if action=="reminder_reserve": return _reserve(core,cx,d)
    if action=="reminder_validate": return _validate(core,cx,d)
    if action=="reminder_outcome": return _outcome(core,cx,d)
    raise DomainError("未知操作",404)
