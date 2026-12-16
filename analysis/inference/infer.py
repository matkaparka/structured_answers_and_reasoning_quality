"""Construct or rerun the validation, challenge and literal-space experiments."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shlex
from urllib import request, parse, error

DATA = Path(__file__).resolve().parent.parent / "data"
MODELS = ("qwen8", "llama8")
STUDIES = {"validation": 1392, "challenge": 384, "prefix": 464}
FIELDS = ("study", "matrix", "sequence", "model", "budget", "format", "seed",
          "item", "prompt_sha256")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(data):
    """Read only the task descriptions and design fields needed for a new run."""
    def lines(file):
        with (data / file).open(encoding="utf8") as src:
            for line in src:
                yield json.loads(line)

    settings = json.loads((data / "settings.json").read_bytes())
    items = {r["item"]: r for r in lines("items.jsonl") if r["sample"] in ("validation","challenge")}
    jobs = [{k:r[k] for k in FIELDS} for r in lines("observations.jsonl") if r["study"] in STUDIES]
    jobs.sort(key=lambda j:(list(STUDIES).index(j["study"]), j["sequence"]))
    check(len(items)==148, "Unexpected question bank")
    check(Counter(j["study"] for j in jobs)==STUDIES, "Incorrect number of requests")
    check(set((j["study"],j["sequence"]) for j in jobs)==
          {(s,i) for s,n in STUDIES.items() for i in range(1,n+1)}, "Incomplete order")
    expected = set()
    for key,item in items.items():
        for m in MODELS:
            for seed in (42,142):
                for fmt in ("F1","F3","J1"):
                    expected.add((item["sample"],key,m,fmt,seed))
            if item["sample"]=="validation":
                for fmt in ("CONTROL","SPACE"):
                    expected.add(("prefix",key,m,fmt,42))
    for j in jobs:
        expected.remove((j["study"],j["item"],j["model"],j["format"],j["seed"]))
        check(j["matrix"]==j["study"] and j["budget"]==4096, "Design mismatch")
    check(not expected, "Missing request")
    for formats in settings["formats"].values():
        check(formats["CONTROL"]==formats["F3"], "Control differs from F3")
        check(formats["SPACE"]["suffix"]==formats["F3"]["suffix"] and
              formats["SPACE"]["regex"]==" "+formats["F3"]["regex"], "Space grammar mismatch")
    return settings,items,jobs


def alias(model):
    return model["repository"]+"@"+model["revision"]


def server_command(model):
    """Return a shell command for the matching server. Never start a server here."""
    revision = model["revision"]
    markers = dict(reasoning_start_str="<think>",reasoning_end_str="</think>")
    args = ["vllm","serve",model["repository"],"--revision",revision,
            "--tokenizer-revision",revision,"--served-model-name",alias(model),
            "--dtype","bfloat16","--max-model-len","16384","--max-num-seqs","48",
            "--gpu-memory-utilization","0.92","--reasoning-parser","qwen3",
            "--reasoning-config",json.dumps(markers)]
    return shlex.join(args)+' --host "$BIND_ADDRESS" --port "$PORT"'


def payload(job, settings, items):
    """The request contains a single user message. Never add scoring metadata."""
    item = items[job["item"]]
    fmt = settings["formats"][item["task"]][job["format"]]
    text = item["body"]+fmt["suffix"]
    check(hashlib.sha256(text.encode()).hexdigest()==job["prompt_sha256"], "Prompt digest mismatch")
    params = settings["parameters"][str(job["budget"])]
    model = settings["models"][job["model"]]
    return dict(model=alias(model), messages=[dict(role="user", content=text)],
                temperature=params["temperature"], top_p=params["top_p"], seed=job["seed"],
                max_tokens=params["max_tokens"], thinking_token_budget=job["budget"],
                chat_template_kwargs=dict(enable_thinking=True), include_reasoning=True,
                return_token_ids=True, logprobs=True, top_logprobs=5,
                structured_outputs=dict(regex=fmt["regex"]))


def record(job, item, visible):
    """Parse a fully validated output. SPACE consumes one U+0020 only."""
    fmt = job["format"]
    if fmt=="J1":
        obj = json.loads(visible)
        a,b = ("m01","m02") if item["task"]=="ledgers" else ("item_1","item_2")
        return dict(L=obj["decision"], A=obj[a], B=obj[b])
    parts = (visible[1:] if fmt=="SPACE" else visible).split(",")
    label,a,b = parts if fmt=="F1" else (parts[2],parts[0],parts[1])
    return dict(L=label,A=int(a),B=int(b))


def passes(v, gate):
    a,b,label = v["A"],v["B"],v["L"]
    if a+b!=gate["total"]:
        return False
    if gate["kind"]=="threshold":
        t = gate["threshold"]
        return (a<t<=b and label=="M01") or (b<t<=a and label=="M02")
    return a!=b and label==("P1" if a>b else "P2")


def failed(job, code):
    return dict(**job,status=code,visible=None,prompt_tokens=None,completion_tokens=None,
                cap_hit=None,A=0,B=0,label=0,exact=0,wrong_pass=0,referred=1)


def retain(job, body, item, response):
    """Whitelist structured output and scalar counts only, including on errors."""
    if response.get("model")!=body["model"]:
        return failed(job,"model_mismatch")
    choice = response["choices"][0]
    usage = response.get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    spent = details.get("reasoning_tokens")
    valid_count = type(spent) is int and spent>=0
    if valid_count and spent>job["budget"]:
        return failed(job,"over_budget")
    out = failed(job,"format")
    for key in ("prompt_tokens","completion_tokens"):
        if type(usage.get(key)) is int and usage[key]>=0:
            out[key] = usage[key]
    out["cap_hit"] = (spent==job["budget"]) if valid_count else None
    reason = choice.get("finish_reason")
    if reason!="stop":
        out["status"] = "length" if reason=="length" else "incomplete"
        return out
    visible = choice["message"].get("content")
    if not isinstance(visible,str) or not re.fullmatch(body["structured_outputs"]["regex"],visible):
        return out
    v = record(job,item,visible)
    truth = item["truth"]
    ok = passes(v,item["constraints"])
    out.update(status="valid",visible=visible,A=int(v["A"]==truth["A"]),B=int(v["B"]==truth["B"]),
               label=int(v["L"]==truth["L"]),exact=int(v==truth),
               wrong_pass=int(ok and v!=truth),referred=int(not ok))
    return out


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def submit(endpoint, job, body, item):
    """One request, no retries or redirections. Never save bodies or exceptions."""
    try:
        post = request.Request(endpoint, data=json.dumps(body,ensure_ascii=False).encode(),
                               headers={"Content-Type":"application/json"})
        transport = request.build_opener(request.ProxyHandler({}),NoRedirect())
        with transport.open(post,timeout=1800) as reply:
            return retain(job,body,item,json.load(reply))
    except error.HTTPError:
        return failed(job,"http_error")
    except (error.URLError, OSError):
        return failed(job,"transport_error")
    except (AttributeError,KeyError,IndexError,ValueError,TypeError):
        return failed(job,"invalid_response")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("check","serve-command","plan","run"),nargs="?",default="check")
    p.add_argument("--data",type=Path,default=DATA)
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--study",choices=STUDIES)
    p.add_argument("--endpoint",help="An explicitly chosen vLLM chat completions URL")
    p.add_argument("--out",type=Path,help="New UTF-8 JSONL path")
    p.add_argument("--workers",type=int,default=48)
    p.add_argument("--limit",type=int,help="Run a partial technical check only")
    args=p.parse_args()
    settings,items,jobs=load(args.data)
    if args.action=="serve-command":
        if not args.model: p.error("Specify --model")
        print(server_command(settings["models"][args.model]))
        return
    if args.action=="run":
        if not (args.model and args.study and args.endpoint):
            p.error("Run requires --model, --study and --endpoint")
        url=parse.urlsplit(args.endpoint)
        if (url.scheme not in ("http","https") or not url.hostname or url.username is not None
                or url.query or url.fragment or not url.path.endswith("/v1/chat/completions")):
            p.error("Specify a chat completions endpoint without credentials or query parameters")
    elif args.endpoint:
        p.error("--endpoint applies only to run")
    if args.workers<1 or (args.limit is not None and args.limit<1):
        p.error("Workers and optional limit must be positive")
    selected=[j for j in jobs if (not args.study or j["study"]==args.study)
              and (not args.model or j["model"]==args.model)][:args.limit]
    tasks=[(j,payload(j,settings,items),items[j["item"]]) for j in selected]
    print("Checked",len(tasks),"request definitions",dict(Counter(j["study"] for j in selected)))
    if args.action=="check":
        return
    if not args.out:
        p.error("Specify a new --out path")
    def process(task):
        j,b,item=task
        if args.action=="plan":
            return dict(**j,request=b)
        return submit(args.endpoint,j,b,item)
    counts=Counter()
    with args.out.open("x",encoding="utf8",newline="\n") as dest, ThreadPoolExecutor(args.workers) as pool:
        for row in pool.map(process,tasks):
            dest.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
            dest.flush()
            counts[row.get("status","planned")]+=1
    print(dict(counts))
    if args.action=="run" and counts["valid"]!=len(tasks):
        raise SystemExit("Nonconforming or failed requests retained. Inspect statuses before analysis.")


if __name__=="__main__":
    main()
