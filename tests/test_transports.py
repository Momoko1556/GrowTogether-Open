import contextlib
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from app import make_server
from core import Core
from reminder_worker import run_once

ROOT=Path(__file__).resolve().parents[1]
A="test_alpha_AAAAAAAAAAAAAAAAAAAA"
B="test_bravo_BBBBBBBBBBBBBBBBBBBB"

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory=Path(self.tmp.name)
        with patch.dict(os.environ,{"GROW_PROFILE_TOKENS":json.dumps({"a":A,"b":B})}):
            self.server=make_server(self.directory,0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url=f"http://127.0.0.1:{self.server.server_port}"

    def api(self, name, body=None, token=A, more=None):
        headers={"Content-Type":"application/json",**({"Authorization":"Bearer "+token} if token else {}),**(more or {})}
        request=Request(self.url+"/api/"+name,json.dumps(body or {}).encode(),headers)
        try:
            with urlopen(request,timeout=5) as resp:
                return resp.status,json.load(resp)
        except HTTPError as exc:
            return exc.code,json.load(exc)

    def test_isolation_origin_and_deletion(self):
        self.assertEqual(self.api("dashboard",token=None)[0],401)
        self.assertEqual(self.api("dashboard",more={"Host":"unrelated.invalid"})[0],403)
        self.assertEqual(self.api("dashboard",more={"Origin":"https://unrelated.invalid"})[0],403)
        self.assertEqual(self.api("login",{"token":A},token=None)[1]["result"],{"profile":"a"})
        self.assertEqual(self.api("save_protocol",{"mentor_name":"演示导师","confirmed":True})[0],200)
        self.assertIsNone(self.api("dashboard",token=B)[1]["result"]["protocol"])
        self.assertEqual(self.api("save_protocol",{"mentor_name":"用户 B","confirmed":True},token=B)[0],200)
        self.assertEqual(self.api("delete",{"confirm":"not yet"})[0],400)
        self.assertEqual(self.api("delete",{"confirm":"DELETE"})[0],200)
        self.assertIsNone(self.api("dashboard")[1]["result"]["protocol"])
        self.assertEqual(self.api("dashboard",token=B)[1]["result"]["protocol"]["mentor_name"],"用户 B")

    def test_cross_transport_state_and_reward_draft(self):
        _, p=self.api("save_protocol",{"mentor_name":"试验伙伴","confirmed":True,"style":"humorous","intensity":4})
        self.assertTrue(p["ok"])
        dash=self.api("dashboard")[1]["result"]
        data={"name":"英语小说","target":20,"minimum":20,"unit":"分钟","cadence":"daily","reward_title":"窗边书签",
              "role_reference":"深蓝围巾"}
        _, obj=self.api("create_goal",data)
        gid=obj["result"]["id"]
        ci={"goal_id":gid,"date":dash["date"],"quantity":20,"idempotency_key":"fake-study-session-001"}
        self.assertEqual(self.api("checkin",ci)[0],200)
        self.assertTrue(self.api("checkin",ci)[1]["result"]["duplicate"])
        self.assertEqual(self.api("checkin",{**ci,"quantity":18})[0],409)
        dash=self.api("dashboard")[1]["result"]
        aid=dash["rewards"][0]["id"]
        drafted=self.api("reward_draft",{"reward_id":aid})[1]["result"]
        self.assertFalse(drafted["issued"])
        for x in ("英语小说","深蓝围巾","试验伙伴"):
            self.assertIn(x,drafted["content"])
        self.assertEqual(self.api("dashboard")[1]["result"]["rewards"][0]["status"],"unlocked")
        self.assertEqual(self.api("claim_reward",{"reward_id":aid,"content":drafted["content"]})[0],200)
        context,proposal=self.mcp("a",[
            {"name":"grow_mentor_context","arguments":{}},
            {"name":"grow_propose","arguments":{"action":"update_goal","request_id":"request-plan-mvp-2","payload":{"goal_id":gid,"expected_version":1,"changes":{"target":25}}}},
        ])
        self.assertEqual(context["goals"][0]["progress"]["value"],20)
        self.assertEqual(context["rewards"][0]["id"],aid)
        self.assertEqual(proposal["state"],"pending")
        self.assertEqual(self.api("dashboard")[1]["result"]["goals"][0]["version"],1)
        approved=self.api("owner_decide",{"proposal_id":proposal["id"],"decision":"approve"})[1]["result"]
        self.assertEqual(approved["result"]["version"],2)
        result=self.mcp("a",[{"name":"grow_proposal_status","arguments":{"proposal_id":proposal["id"]}}])
        self.assertEqual(result[0]["state"],"applied")
        v=self.api("save_review",{"notes":"试运行反馈","changes":["先保留频率"]})[1]["result"]
        self.assertEqual(v["changes"],["先保留频率"])

    def mcp(self,profile, calls):
        req=[
            {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"growtogether-tests","version":"0"}}},
            {"jsonrpc":"2.0","method":"notifications/initialized"},
            {"jsonrpc":"2.0","id":2,"method":"tools/list"},
            *[{"jsonrpc":"2.0","id":i+3,"method":"tools/call","params":call} for i,call in enumerate(calls)],
        ]
        proc=subprocess.run([sys.executable,str(ROOT/"mcp_server.py"),"--data-dir",str(self.directory),"--profile",profile],
                            input="".join(json.dumps(r,ensure_ascii=False)+"\n" for r in req), text=True,encoding="utf-8",
                            capture_output=True,check=True,timeout=15)
        results=[json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(results[0]["result"]["protocolVersion"],"2025-11-25")
        self.assertEqual(len(results),len(req)-1)
        names={x["name"] for x in results[1]["result"]["tools"]}
        self.assertIn("grow_mentor_context",names)
        self.assertTrue({"grow_owner_decide","grow_delete","grow_export","grow_update_goal","grow_reminder_outcome"}.isdisjoint(names))
        data=[]
        for response in results[2:]:
            self.assertIn("result",response,response)
            self.assertFalse(response["result"]["isError"],response)
            data.append(json.loads(response["result"]["content"][0]["text"]))
        return data

    def test_reminder_emission_then_receipt(self):
        core=Core(self.directory/"test-reminder.sqlite",clock=lambda:datetime(2026,12,3,21,tzinfo=timezone.utc))
        core.call("save_protocol",{"confirmed":True,"mentor_name":"试验搭档","timezone":"UTC","reminder_time":"20:00"})
        core.call("create_goal",{"name":"不应泄露的示范标题","cadence":"daily","target":20})
        def broken(_):
            raise OSError("output lost")
        with self.assertRaises(OSError):
            run_once(core,broken)
        self.assertEqual(core.call("reminders",{})["acknowledged"],[])
        output=io.StringIO()
        self.assertEqual(run_once(core,lambda line:print(line,file=output)),1)
        self.assertIn("查看今天的进度",output.getvalue())
        self.assertNotIn("不应泄露",output.getvalue())
        self.assertEqual(run_once(core,lambda line:self.fail("duplicate local reminder")),0)

if __name__=="__main__":
    unittest.main()
