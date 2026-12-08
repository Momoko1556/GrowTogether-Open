#!/usr/bin/env python3
"""GrowTogether MCP server over stdio. No network, host model or account access."""
import argparse
import json
import os
import sys
from app import core_for, data_dir
from core import DomainError
from service import ACTIONS, READ_ONLY, REQUIRED, MENTOR_ACTIONS, SCHEDULER_ACTIONS, dispatch

VERSIONS={"2024-11-05","2025-03-26","2025-06-18","2025-11-25"}
DEFAULT_VERSION="2025-11-25"

def metadata(allowed):
    return [{
        "name":"grow_"+name,
        "description":desc,
        "inputSchema":{"type":"object","properties":{k:{"type":v} for k,v in fields.items()},"required":REQUIRED.get(name,[]),"additionalProperties":False},
        "annotations":{"readOnlyHint":name in READ_ONLY,"destructiveHint":name=="delete","openWorldHint":False,"idempotentHint":name in READ_ONLY or name in {"checkin","ack_reminder"}}
    } for name,(desc,fields) in ACTIONS.items() if name in allowed]

def output(obj):
    print(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":")),flush=True)

def run(core, role="mentor"):
    allowed = MENTOR_ACTIONS if role=="mentor" else SCHEDULER_ACTIONS
    initialized=False
    for raw in sys.stdin.buffer:
        rpc_id=None
        try:
            if len(raw)>1800000: raise ValueError("message too long")
            request=json.loads(raw,parse_constant=lambda s: (_ for _ in ()).throw(ValueError("invalid number")))
        except (ValueError,UnicodeDecodeError):
            output({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}})
            continue
        if not isinstance(request,dict) or request.get("jsonrpc")!="2.0" or not isinstance(request.get("method"),str):
            output({"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Invalid request"}})
            continue
        rpc_id=request.get("id")
        if "id" not in request:
            if request["method"]=="notifications/initialized":
                initialized=True
            continue
        def result(value):
            output({"jsonrpc":"2.0","id":rpc_id,"result":value})
        def error(code,message):
            output({"jsonrpc":"2.0","id":rpc_id,"error":{"code":code,"message":message}})
        method=request["method"]; params=request.get("params",{})
        if not isinstance(params,dict):
            error(-32602,"Invalid params"); continue
        if method=="initialize":
            supplied=params.get("protocolVersion")
            result({"protocolVersion":supplied if isinstance(supplied,str) and supplied in VERSIONS else DEFAULT_VERSION,
                    "capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"growtogether","version":"0.2.0"},
                    "instructions":"Use alongside the existing AI persona. Read state before advising. Follow the confirmed coaching agreement; do not claim actions succeeded without tool results or send reminders yourself from this server."})
        elif method=="ping":
            result({})
        elif not initialized:
            error(-32002,"Send notifications/initialized before tools")
        elif method=="tools/list":
            result({"tools":metadata(allowed)})
        elif method=="tools/call":
            tool=params.get("name","");args=params.get("arguments",{})
            name=tool.removeprefix("grow_") if isinstance(tool,str) and tool.startswith("grow_") else None
            if name not in allowed:
                error(-32602,"Unknown tool"); continue
            try:
                fields=ACTIONS[name][1]
                if not isinstance(args,dict) or set(args)-set(fields) or any(k not in args for k in REQUIRED.get(name,[])):
                    raise DomainError("工具参数不符合所公布的结构")
                value=dispatch(core,name,args,role=role)
                result({"content":[{"type":"text","text":json.dumps(value,ensure_ascii=False,allow_nan=False)}],"isError":False})
            except (DomainError,ValueError,TypeError,OverflowError) as exc:
                result({"content":[{"type":"text","text":str(exc)}],"isError":True})
            except Exception:
                result({"content":[{"type":"text","text":"本地操作失败，未确认完成。"}],"isError":True})
        else:
            error(-32601,"Method not found")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir")
    parser.add_argument("--profile",default=os.environ.get("GROW_PROFILE","local"))
    parser.add_argument("--role",choices=["mentor","scheduler"],default="mentor")
    args=parser.parse_args()
    os.umask(0o077)
    run(core_for(data_dir(args.data_dir),args.profile), args.role)

if __name__=="__main__":
    main()
