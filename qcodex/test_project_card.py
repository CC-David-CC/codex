import unittest
from unittest.mock import patch
from uuid import uuid4
import fleet_ui as ui
from project_card import add_job, add_result

RID="wf-"+"1"*24
CARD=dict(project="lab",run=RID,state="completed",cc=71,tests=7,rejected=2,branches=["task/one","task/two"])
JOB=dict(label="original",action=dict(op="status",job="job"))

class Formatting(unittest.TestCase):
    def test_jobs(self):
        for view in (dict(body="empty"),dict(options=[JOB])):
            result=add_job(view,CARD)
            row=next(x for x in result["options"] if x["action"].get("op")=="result")
            self.assertEqual(row["action"],dict(op="result",args=RID))
            text=row["label"]+" "+row["detail"]
            for word in ("lab","completed","71 CC"):
                self.assertIn(word,text)
        self.assertIn(JOB,result["options"])

    def test_result(self):
        result=add_result(dict(body="details",evidence=CARD,options=[JOB]))
        self.assertIn("details",result["body"])
        line=result["body"].splitlines()[0]
        for word in ("7 tests","2 rejected","task/one","task/two"):
            self.assertIn(word,line)
        self.assertEqual(result["options"],[JOB])

    def test_old(self):
        for missing in (None,{}):
            self.assertEqual(add_job(dict(body="original"),missing),dict(body="original"))
        self.assertEqual(add_result(dict(body="original")),dict(body="original"))

class Routing(unittest.TestCase):
    def setUp(self):
        self.data=dict(thread=str(uuid4()),model="test",action=dict(op="jobs"))

    def test_preserve_jobs(self):
        with patch.object(ui,"jobs",return_value=dict(options=[JOB])),patch.object(ui,"controller",return_value=dict(latest=CARD)):
            view=ui.dispatch(self.data)
            self.assertIn(JOB,view["options"])
            self.assertTrue(any(x["action"].get("args")==RID for x in view["options"]))
        with patch.object(ui,"jobs",return_value=dict(options=[JOB])),patch.object(ui,"controller",side_effect=RuntimeError):
            self.assertIn(JOB,ui.dispatch(self.data)["options"])
        with patch.object(ui,"jobs",return_value=dict(options=[JOB])),patch.object(ui,"controller",return_value=dict(error="unsupported")):
            self.assertIn(JOB,ui.dispatch(self.data)["options"])

    def test_empty_and_result(self):
        def reply(data):
            op=data["action"]["op"]
            if op=="team-code-latest":
                return dict(latest=CARD)
            if op=="result":
                return dict(body="details",evidence=CARD)
            return dict(body="legacy")
        with patch.object(ui,"jobs",return_value=dict(body="empty")),patch.object(ui,"controller",side_effect=reply):
            view=ui.dispatch(self.data)
            choice=next(x["action"] for x in view["options"] if x["action"].get("args")==RID)
            self.assertIn("7 tests",ui.dispatch(dict(self.data,action=choice))["body"])
