"""Select one inert V2 planning proposal for a read-only test qualification.

A model-recommended step is not a new requirement, an admission, or a repair.
The original queue item, current pinned plan and exact source citation are the
authority/evidence. A dependent step cannot run under this qualification route.
"""
import re

from . import plan_decomposition as v1, plan_decomposition_v2 as v2
from .autonomous import MAX_SOURCE, SENSITIVE, object_response
from .fedora import load, read
from .prepared import require
from .scheduler import digest, encode

DIRECTORY = "qualification-v1"
VERSION = 1


def protected_text(text):
    return bool(v2.PROTECTED.search(text) or SENSITIVE.search(text)
                or re.search(r"feature[-_ ]?flags?", text, re.I))


def bound_proposal(row, root, head, inventory):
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
    directory = root/v2.DIRECTORY
    summary = load(directory/"summary.json")
    require(summary.get("state")=="plan_decomposed" and summary.get("proposal_origin")=="model"
            and summary.get("decomposition_version")==2 and summary.get("parent_request")==request
            and summary.get("base_commit")==head and summary.get("verified_repairs")==0
            and all(summary.get(k) is False for k in ("queue_modified","github_writes",
                    "production_modified","deployment_authorized")), "qualification decomposition receipt")
    snapshot = load(directory/"snapshot.json")
    require(snapshot["version"]==2 and snapshot["repository"]==v1.REPO
            and snapshot["parent_request"]==request and snapshot["base_commit"]==head
            and snapshot["plan_path"]==plan_path and snapshot["item_sha256"]==item
            and snapshot["plan_blob"]==inventory[plan_path]["sha"]
            and not protected_text(snapshot["requirement"].splitlines()[0]), "qualification snapshot binding/scope")
    intent = load(directory/(v2.ROLE+".intent.json"))
    require(intent["messages"][-1]=={"role":"user","content":v2.prompt(snapshot)}, "qualification intent binding")
    reply = object_response(read(directory/(v2.ROLE+".response.json")))
    proposal = load(directory/"proposal.json")
    require(proposal==v2.proposal_data(snapshot,reply) and proposal["origin"]=="model"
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
    return {"version":VERSION,"parent_request":proposal["parent_request"],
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
        if not (parent/v2.DIRECTORY/"proposal.json").is_file():continue
        try:snapshot,proposal=bound_proposal(row,parent,ctx.head,ctx.inventory)
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
        for step in proposal["steps"]:
            try:binding=binding_for(snapshot,proposal,step,ctx.inventory)
            except (RuntimeError,ValueError,KeyError,TypeError,OSError):continue
            directory=parent/v2.DIRECTORY/DIRECTORY/binding["proposal_id"]
            if not (directory/"summary.json").exists():
                return row,parent,binding,directory
    return None
