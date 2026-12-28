"""Select one inert V2 planning proposal for a read-only test qualification.

A model-recommended step is not a new requirement, an admission, or a repair.
The original queue item, current pinned plan and exact source citation are the
authority/evidence. A dependent step cannot run under this qualification route.
"""
import re

from . import plan_decomposition as v1, plan_decomposition_v2 as v2, plan_decomposition_v3 as v3
from .autonomous import MAX_SOURCE, SENSITIVE, object_response
from .fedora import load, read
from .prepared import require
from .scheduler import digest, encode

DIRECTORY = "qualification-v1"
VERSION = 1


def protected_text(text):
    return bool(v2.PROTECTED.search(text) or SENSITIVE.search(text)
                or re.search(r"feature[-_ ]?flags?", text, re.I))


def bound_proposal(row, root, head, inventory, *, planner=v2):
    """Verify a locally complete decomposition against the original model receipt.

    No network reads or writes: the caller subsequently rechecks live authority
    and retrieves the exact source bytes before any inference.
    """
    request = row["request"]
    match = v1.PATTERN.fullmatch(row["instruction"])
    require(match and re.fullmatch(r"ibis-discovery-[a-f0-9]{64}", request)
            and row["status"] == "paused" and not row["admitted"], "qualification parent state")
    plan_path, item = match.groups()
    require(not (root/"plan.json").exists(), "parent already has executable plan")
    prior = load(root/"summary.json")
    require(prior.get("request")==request and prior.get("base_commit")==head
            and prior.get("state") in ("blocked","test_plan_deferred")
            and prior.get("verified_repairs")==0, "qualification parent receipt")
    directory = root/planner.DIRECTORY
    summary = load(directory/"summary.json")
    require(summary.get("state")=="plan_decomposed" and summary.get("proposal_origin")=="model"
            and summary.get("decomposition_version")==planner.VERSION and summary.get("parent_request")==request
            and summary.get("base_commit")==head and summary.get("verified_repairs")==0
            and all(summary.get(k) is False for k in ("queue_modified","github_writes",
                    "production_modified","deployment_authorized")), "qualification decomposition receipt")
    snapshot = load(directory/"snapshot.json")
    require(snapshot["version"]==planner.VERSION and snapshot["repository"]==v1.REPO
            and snapshot["parent_request"]==request and snapshot["base_commit"]==head
            and snapshot["plan_path"]==plan_path and snapshot["item_sha256"]==item
            and snapshot["plan_blob"]==inventory[plan_path]["sha"]
            and not protected_text(snapshot["requirement"].splitlines()[0]), "qualification snapshot binding/scope")
    if planner is v3:
        old=v3.prior_deferral(root,request,head,plan_path,item) if (root/v2.DIRECTORY/"summary.json").exists() else None
        require((old is not None or not (root/v2.DIRECTORY/"summary.json").exists())
                and v3.prior_binding(snapshot,old) and v3.expansion_ready(snapshot),"qualification V3 expansion binding")
    intent = load(directory/(planner.ROLE+".intent.json"))
    require(intent["messages"][-1]=={"role":"user","content":planner.prompt(snapshot)}, "qualification intent binding")
    reply = object_response(read(directory/(planner.ROLE+".response.json")))
    proposal = load(directory/"proposal.json")
    require(proposal==planner.proposal_data(snapshot,reply) and proposal["origin"]=="model"
            and proposal["disposition"]=="proposed"
            and summary.get("proposal_steps")==len(proposal["steps"]), "qualification proposal binding")
    return snapshot, proposal


def binding_for(snapshot, proposal, step, inventory):
    path = step["path"]
    require(step["capability"]=="single_module" and step["depends_on"]==[]
            and v2.single_module_path(path)
            and not protected_text(step["title"]+"\n"+step["acceptance"]), "qualification step scope/dependencies")
    row = inventory[path]
    citation = step["evidence_ref"]
    require(row["type"]=="blob" and row["mode"]=="100644" and 0<row["size"]<=MAX_SOURCE
            and row["sha"]==citation["blob"] and path==citation["path"], "qualification source pin")
    return {"version":VERSION,**({"decomposition_version":3} if snapshot["version"]==3 else {}),"parent_request":proposal["parent_request"],
            "base_commit":proposal["base_commit"],"proposal_id":step["proposal_id"],
            "proposal_sha256":digest(encode(proposal).encode()),"snapshot_sha256":proposal["snapshot_sha256"],
            "plan_path":snapshot["plan_path"],"plan_blob":snapshot["plan_blob"],
            "item_sha256":snapshot["item_sha256"],"path":path,"blob":row["sha"],
            "candidate":{"title":step["title"],"acceptance":step["acceptance"],
                         "evidence_ref":citation}, "execution_authorized":False}


def choose(ctx, rows, result_root):
    """At most one independent eligible proposal. Invalid receipts aren't work."""
    for request,row in sorted(rows.items()):
        parent=result_root(request)
        for planner in (v2,v3):
            if not (parent/planner.DIRECTORY/"proposal.json").is_file():continue
            try:snapshot,proposal=bound_proposal(row,parent,ctx.head,ctx.inventory,planner=planner)
            except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
            for step in proposal["steps"]:
                try:binding=binding_for(snapshot,proposal,step,ctx.inventory)
                except (RuntimeError,ValueError,KeyError,TypeError,OSError):continue
                directory=parent/planner.DIRECTORY/DIRECTORY/binding["proposal_id"]
                if not (directory/"summary.json").exists():
                    return row,parent,binding,directory
    return None
