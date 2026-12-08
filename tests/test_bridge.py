from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from core import Core, DomainError
from service import dispatch

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now=datetime(2026,12,3,12,tzinfo=timezone.utc)
        self.core=Core(Path(self.tmp.name)/"test.sqlite3",clock=lambda:self.now)
    def mentor(self,action,d=None):return dispatch(self.core,action,d or {},role="mentor")
    def owner(self,action,d=None):return dispatch(self.core,action,d or {})
    def scheduler(self,action,d=None):return dispatch(self.core,action,d or {},role="scheduler")
    def setup_coaching(self,**survey):
        owner=self.owner
        owner("save_protocol",{"confirmed":True,"mentor_name":"虚构导师","style":"幽默","timezone":"UTC","reminder_time":"11:00","survey":survey})
        return owner("create_goal",{"name":"试验英语","cadence":"daily","target":20})
    def test_owner_gate_is_separate_and_enrollment_atomic(self):
        proposal=self.mentor("propose",{"action":"enroll_confirmed","request_id":"new-fixture","payload":{
            "protocol":{"mentor_name":"试验","timezone":"UTC","survey":{"allow_chat_checkins":True}},
            "goals":[{"name":"英语","target":20,"cadence":"daily"},{"name":"散步","target":1,"cadence":"weekly"}],"idempotency_key":"enrol-fixture"}})
        self.assertIsNone(self.mentor("mentor_context")["protocol"])
        with self.assertRaises(DomainError): self.mentor("owner_decide",{"proposal_id":proposal["id"],"decision":"approve"})
        with self.assertRaises(DomainError): self.mentor("delete",{"confirm":"DELETE"})
        self.owner("owner_decide",{"proposal_id":proposal["id"],"decision":"approve"})
        self.owner("owner_decide",{"proposal_id":proposal["id"],"decision":"approve"})
        self.assertEqual(len(self.mentor("mentor_context")["goals"]),2)
        self.assertEqual(self.mentor("proposal_status",{"proposal_id":proposal["id"]})["state"],"applied")

    def test_invalid_and_expired_proposal_no_mutation(self):
        def propose(name,date,rid):
            return self.mentor("propose",{"action":"enroll_confirmed","request_id":rid,"payload":{"protocol":{"mentor_name":"试验"},"goals":[{"name":name,"target":20,"cadence":"daily"},{"name":"无效","start_date":date,"target":1,"cadence":"daily"}],"idempotency_key":rid}})
        p=propose("有效","not-date","bad")
        with self.assertRaises(DomainError):self.owner("owner_decide",{"proposal_id":p["id"],"decision":"approve"})
        self.assertIsNone(self.mentor("mentor_context")["protocol"])
        self.assertEqual(self.mentor("mentor_context")["goals"],[])
        self.now+=timedelta(minutes=46)
        self.assertEqual(self.mentor("proposal_status",{"proposal_id":p["id"]})["state"],"expired")

    def test_permissions_context_and_revocation(self):
        g=self.setup_coaching(secret_fixture="不传给宿主")
        check={"goal_id":g["id"],"date":"2026-12-03","quantity":20,"idempotency_key":"message-A"}
        with self.assertRaises(DomainError): self.mentor("checkin",check)
        self.assertNotIn("不传给宿主",str(self.mentor("mentor_context")))
        self.owner("save_protocol",{"confirmed":True,"mentor_name":"虚构导师","timezone":"UTC","survey":{"allow_chat_checkins":True}})
        self.mentor("checkin",check)
        self.owner("save_protocol",{"confirmed":True,"mentor_name":"虚构导师","timezone":"UTC","survey":{"allow_chat_checkins":False}})
        with self.assertRaises(DomainError): self.mentor("checkin",{**check,"idempotency_key":"message-B"})
        self.assertEqual(self.owner("dashboard")["goals"][0]["progress"]["value"],20)

    def test_scheduler_rechecks_latest_state_and_has_a_real_receipt_gate(self):
        g=self.setup_coaching(allow_scheduled_reminders=True)
        events=self.scheduler("reminder_reserve")["events"]
        self.assertEqual(len(events),1)
        e=events[0]; k={"key":e["key"],"token":e["token"]}
        self.assertEqual(e["context"]["style"],"幽默")
        with self.assertRaises(DomainError):self.scheduler("reminder_outcome",{**k,"outcome":"accepted","receipt":"fake"})
        self.owner("goal_state",{"goal_id":g["id"],"state":"paused"})
        self.assertFalse(self.scheduler("reminder_validate",k)["send"])
        self.owner("goal_state",{"goal_id":g["id"],"state":"active"})
        e=self.scheduler("reminder_reserve")["events"][0];k={"key":e["key"],"token":e["token"]}
        self.assertTrue(self.scheduler("reminder_validate",k)["send"])
        self.assertEqual(self.scheduler("reminder_outcome",{**k,"outcome":"failed"})["state"],"failed")
        e=self.scheduler("reminder_reserve")["events"][0];k={"key":e["key"],"token":e["token"]}
        self.assertTrue(self.scheduler("reminder_validate",k)["send"])
        self.scheduler("reminder_outcome",{**k,"outcome":"unknown"})
        self.assertEqual(self.scheduler("reminder_reserve")["events"],[])
        self.assertEqual(self.owner("reminders")["acknowledged"],[])
        self.assertNotIn(e["token"],str(self.owner("export")))

    def test_blank_state_never_becomes_personalized_correction(self):
        self.assertEqual(self.scheduler("reminder_reserve")["status"],"unknown")
        self.setup_coaching(allow_scheduled_reminders=False)
        self.assertEqual(self.scheduler("reminder_reserve")["status"],"disabled")

if __name__=="__main__":unittest.main()
