from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen
import json
import unittest

from app import make_server, core_for
from core import DomainError
from supervision import Supervisor


class SupervisionTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.directory=Path(t.name)
        self.core=core_for(self.directory,"local")
        self.now=datetime(2026,12,4,1,0,tzinfo=timezone.utc)
        self.s=Supervisor(self.core.path,lambda:self.now)
        self.common={"title":"英语","goal":"读20分钟","criteria":"照片展示3行笔记",
                     "reward_rule":"原 AI 写一段书签","host":"ChatGPT","window":"demo-english",
                     "tz":"Asia/Shanghai","remind":"10:00","review":"16:00","consent":True}
        self.a=self.s.call("create",self.common)
        self.b=self.s.call("create",dict(self.common,title="创作",window="demo-writing"))

    def use(self,a,action,role="mentor",**kw):
        return self.s.call(action,{**{k:a[k] for k in ("host","window")},"task":a["id"],
                                   "day":self.s.date(a).date().isoformat(),**kw},role=role)

    def test_early_photo_in_a_only(self):
        with self.assertRaises(DomainError) as cm:
            self.use(self.a,"submit",window=self.b["window"],kind="photo",ref="ref-A")
        self.assertEqual(cm.exception.status,403)
        self.now+=timedelta(hours=1)
        for a in (self.a,self.b):
            c=self.use(a,"claim","scheduler",phase="remind")
            self.assertTrue(c["send"])
            kwargs={"phase":"remind","token":c["token"]}
            self.assertTrue(self.use(a,"validate","scheduler",**kwargs)["send"])
            self.assertFalse(self.use(a,"validate","scheduler",**kwargs)["send"])
            self.use(a,"outcome","scheduler",**kwargs,outcome="accepted",receipt="synthetic:"+a["id"])
        self.now+=timedelta(hours=2)
        self.assertEqual(self.use(self.a,"submit",kind="photo",ref="r1")["status"],"submitted")
        self.assertEqual(self.use(self.a,"decide",ref="r1",verdict="needs_evidence",feedback="照片模糊")["status"],"needs_evidence")
        with self.assertRaises(DomainError):
            self.use(self.a,"reward",reward="不能发奖")
        self.use(self.a,"submit",kind="photo",ref="r2")
        self.use(self.a,"decide",ref="r2",verdict="passed",feedback="符合三行笔记")
        self.assertTrue(self.use(self.a,"reward",reward="今日书签")["first_award"])
        self.assertEqual(self.use(self.a,"reward",reward="不应该覆盖")["reward"],"今日书签")
        self.assertFalse(self.use(self.a,"reward",reward="不应该重发")["first_award"])
        self.now+=timedelta(hours=4)
        self.s=Supervisor(self.core.path,lambda:self.now)
        self.assertFalse(self.use(self.a,"claim","scheduler",phase="review")["send"])
        self.assertTrue(self.use(self.b,"claim","scheduler",phase="review")["send"])
        self.assertEqual(self.use(self.b,"context")["assignment"]["status"],"not_submitted")

    def test_pause_rest_date_and_privacy(self):
        self.assertIn(self.a["window"],self.s.call("workflow",{"task":self.a["id"]})["shared"])
        with self.assertRaises(DomainError):
            self.use(self.a,"pause")
        self.s.call("pause",{"task":self.a["id"]})
        self.now+=timedelta(hours=1)
        self.assertFalse(self.use(self.a,"claim","scheduler",phase="remind")["send"])
        c=self.use(self.b,"claim","scheduler",phase="remind")
        self.s.call("pause",{"task":self.b["id"]})
        self.assertFalse(self.use(self.b,"validate","scheduler",phase="remind",token=c["token"])["send"])
        self.assertNotIn(c["token"], json.dumps(self.core.call("export")))
        self.s.call("resume",{"task":self.a["id"]})
        with self.assertRaises(DomainError):
            self.use(self.a,"submit",kind="photo",ref="r",day="2026-12-03")
        rest=self.s.call("create",dict(self.common,days=[0]))
        self.assertFalse(self.use(rest,"claim","scheduler",phase="remind")["send"])
        self.core.call("delete",{"confirm":"DELETE"})
        self.assertEqual(self.s.call("list",{})["tasks"],[])

    def test_workflow_daily_pdf_is_for_remind_not_review(self):
        prompts=self.s.call("workflow",{"task":self.a["id"]})
        for phrase in ("PDF", "绑定窗口", "回执", "可打印正文"):
            self.assertIn(phrase, prompts["remind"])
        self.assertNotIn("PDF", prompts["review"])

    def test_settings_http(self):
        http=make_server(self.directory,0)
        t=Thread(target=http.serve_forever,daemon=True)
        t.start()
        root=f"http://127.0.0.1:{http.server_port}"
        try:
            page=urlopen(root+"/supervision").read().decode()
            self.assertIn('id="create"',page)
            self.assertIn("作业验收",page)
            api=lambda action,data:json.load(urlopen(Request(root+"/api/supervise_"+action,
                                    json.dumps(data).encode(),headers={"Content-Type":"application/json"})))["result"]
            self.assertEqual(len(api("list",{})["tasks"]),2)
            row=api("create",dict(self.common,title="HTTP 验证",window="window-3"))
            self.assertEqual(row["window"],"window-3")
            self.assertEqual(len(api("list",{})["tasks"]),3)
        finally:
            http.shutdown()
            http.server_close()
            t.join()


if __name__=="__main__":
    unittest.main()
