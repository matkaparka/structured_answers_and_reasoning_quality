"""Offline checks. Neither a model nor a network connection is needed."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import unittest

import infer


def mock(payload, content, finish="stop"):
    return {"model":payload["model"], "usage":{"prompt_tokens":4,"completion_tokens":8},
            "choices":[{"message":{"content":content,"reasoning":"discard me"},
                        "finish_reason":finish, "logprobs":"discard me"}]}


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings,cls.items,cls.jobs=infer.load(infer.DATA)
        cls.plan={(j["study"],j["sequence"]):infer.payload(j,cls.settings,cls.items) for j in cls.jobs}

    def test_coverage(self):
        self.assertEqual(len(self.plan),2240)
        for j in self.jobs:
            payload=self.plan[j["study"],j["sequence"]]
            self.assertEqual(len(payload["messages"]),1)
            self.assertEqual(set(payload["messages"][0]),{"role","content"})
            self.assertEqual(payload["messages"][0]["role"],"user")
            self.assertEqual(payload["max_tokens"],6144)
            self.assertEqual(payload["thinking_token_budget"],4096)
            self.assertEqual(payload["model"],infer.alias(self.settings["models"][j["model"]]))

    def test_prefix_only(self):
        lookup={(j["study"],j["item"],j["model"],j["seed"],j["format"]):
                self.plan[j["study"],j["sequence"]] for j in self.jobs}
        for j in self.jobs:
            if j["format"]!="SPACE": continue
            control=lookup["prefix",j["item"],j["model"],42,"CONTROL"]
            regular=lookup["validation",j["item"],j["model"],42,"F3"]
            space=self.plan[j["study"],j["sequence"]]
            self.assertEqual(control,regular)
            self.assertEqual(space,dict(control,structured_outputs={"regex":" "+regular["structured_outputs"]["regex"]}))

    def test_failure_envelope(self):
        j=next(j for j in self.jobs if j["format"]=="SPACE" and j["item"].startswith("VF"))
        req=self.plan[j["study"],j["sequence"]]
        for response,expected in [(mock(req," 2,1,P1"),"valid"),(mock(req,"2,1,P1"),"format"),
                                  (mock(req,"  2,1,P1"),"format"),(mock(req," 2,1,P1\n"),"format"),
                                  (mock(req,"free text"),"format"),(mock(req," 2,1,P1","length"),"length"),
                                  (dict(mock(req," 2,1,P1"),model="unexpected"),"model_mismatch")]:
            r=infer.retain(j,req,self.items[j["item"]],response)
            self.assertEqual(r["status"],expected)
            self.assertNotIn("discard me",json.dumps(r))
            if expected!="valid":
                self.assertIsNone(r["visible"])
                self.assertEqual((r["exact"],r["wrong_pass"],r["referred"]),(0,0,1))

    def test_archived_visible_responses(self):
        totals=defaultdict(lambda:defaultdict(int))
        fields=("A","B","label","exact","wrong_pass","referred","prompt_tokens","completion_tokens")
        with (infer.DATA/"observations.jsonl").open(encoding="utf8") as src:
            actual={(r["study"],r["sequence"]):r for r in map(json.loads,src) if r["study"] in infer.STUDIES}
        for j in self.jobs:
            ix=j["study"],j["sequence"]
            src,req=actual[ix],self.plan[ix]
            response=mock(req,src["visible"])
            response["usage"]={k:src[k] for k in ("prompt_tokens","completion_tokens")}
            item=self.items[j["item"]]
            r=infer.retain(j,req,item,response)
            self.assertEqual(r["status"],"valid")
            self.assertEqual(r["visible"],src["visible"])
            c=totals[j["study"],item["task"],j["model"],j["format"]]
            c["n"]+=1
            for key in fields:
                c[key]+=r[key]
        tables=infer.DATA.parent/"tables"
        for name in ("delivery","prefix"):
            with (tables/(name+".csv")).open(encoding="utf8",newline="") as source:
                for row in csv.DictReader(source):
                    if name=="delivery":
                        if row["seed"]!="all" or row["protocol"] not in ("F1","F3","J1"):continue
                        key=row["sample"],row["task"],row["model"],row["protocol"]
                    else:
                        if row["condition"] not in ("CONTROL","SPACE"):continue
                        key="prefix",row["task"],row["model"],row["condition"]
                    values=totals.pop(key)
                    for k in (*fields,"n"):
                        self.assertEqual(values[k],int(row[k]),(key,k))
        self.assertFalse(totals)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=infer.DATA)
    infer.DATA=parser.parse_args().data
    unittest.main(argv=["test_infer"])
