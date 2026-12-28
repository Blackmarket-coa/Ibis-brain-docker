"""Select one inert V2 planning proposal for a read-only test qualification.

A model-recommended step is not a new requirement, an admission, or a repair.
The original queue item, current pinned plan and exact source citation are the
authority/evidence. A dependent step cannot run under this qualification route.
"""
import re
from pathlib import Path

from . import plan_decomposition as v1, plan_decomposition_v2 as v2, plan_decomposition_v3 as v3
from . import runtime_graph, graph_context, graph_assertions, graph_properties
from .autonomous_schemas import response_format
from .autonomous import MAX_SOURCE, SENSITIVE, object_response, validate_tests, test_receipt, red_green_baseline
from .fedora import load, read
from .draft_publisher import blob_sha
from .prepared import require
from .scheduler import digest, encode

DIRECTORY = "qualification-v1"
VERIFY_DIRECTORY = "behavior-verification-v1"
GRAPH_DIRECTORY = "behavior-runtime-graph-v1"
GRAPH_COMPACT_DIRECTORY = "behavior-runtime-graph-v2"
GRAPH_EVIDENCE_DIRECTORY = "behavior-runtime-graph-v3"
GRAPH_ASSERTION_DIRECTORY = "behavior-runtime-graph-v4"
GRAPH_PROPERTY_DIRECTORY = "behavior-runtime-graph-v5"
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


def settled_deferral(old,binding,prior):
    """Confirm the terminal response, not a summary label alone."""
    roles=("test-plan","test-plan-retry")
    replies=[]
    for role in roles:
        intent=old/(role+".intent.json");response=old/(role+".response.json")
        if not intent.exists() and not response.exists():continue
        require(intent.is_file() and response.is_file(),"uncertain prior qualification")
        messages=load(intent)["messages"]
        require(type(messages) is list and messages[-1]["role"]=="user"
                and type(messages[-1]["content"]) is str,"prior qualification intent")
        replies.append((role,object_response(read(response))))
    require(replies and replies[0][0]==roles[0],"prior qualification response missing")
    role,reply=replies[-1]
    reason=prior["reason"]
    if reason.startswith("TestPlanDeferred: test engineer deferred:"):
        unsupported=reply.get("unsupported")
        require(set(reply)=={"unsupported"} and type(unsupported) is str and 0<len(unsupported)<=1000
                and reason=="TestPlanDeferred: "+("test engineer deferred: "+unsupported)[:400],
                "prior qualification deferral response")
    else:
        # A definitive baseline rejection is a different question from
        # checking existing behavior. Revalidate the final attempted test.
        require(role==roles[1],"prior baseline retry missing")
        d=old/"plan-test-2"
        require(load(d/"rejected.json")["reason"]==reason,"prior baseline rejection")
        raw=read(old/"baseline.ts");tests=read(d/"tests.json")
        require(blob_sha(raw)==binding["blob"],"prior baseline source")
        spec=validate_tests(reply)
        require(tests==encode({**spec,"path":binding["path"]}).encode(),"prior baseline tests")
        receipt=test_receipt(load(d/"baseline-result.json"),raw,tests,spec)
        try:red_green_baseline(receipt,spec)
        except ValueError as exc:require("ValueError: "+str(exc)==reason,"prior baseline rejection reason")
        else:raise ValueError("prior baseline did qualify")



def route_binding(snapshot, proposal, step, inventory, parent):
    """Select a separate inert verification question, never convert green to red.

    A new verification route may follow a definitively deferred repair
    qualification, but not a qualified, uncertain or corrupt prior attempt.
    An unfinished previous repair attempt keeps its original binding so the
    existing recovery guard can close it without repeating inference.
    """
    binding=binding_for(snapshot,proposal,step,inventory)
    planner_dir=parent/(v3.DIRECTORY if snapshot["version"]==3 else v2.DIRECTORY)
    old=planner_dir/DIRECTORY/binding["proposal_id"]
    if snapshot["version"]!=3 or not re.match(r"^Verify\b",step["title"],re.I):
        return binding,old
    prior_pin=None
    if (old/"summary.json").exists():
        prior=load(old/"summary.json")
        require(prior.get("state")=="proposal_qualification_deferred"
                and prior.get("qualification_version")==VERSION
                and prior.get("parent_request")==binding["parent_request"]
                and prior.get("base_commit")==binding["base_commit"]
                and prior.get("proposal_id")==binding["proposal_id"]
                and prior.get("path")==binding["path"]
                and prior.get("verified_repairs")==0
                and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified",
                    "github_writes","production_modified","deployment_authorized"))
                and type(prior.get("reason")) is str
                and (prior["reason"].startswith("TestPlanDeferred: test engineer deferred:")
                     or prior["reason"]=="ValueError: baseline must reproduce every red and pass every preservation check")
                and not (old/"plan.json").exists()
                and load(old/"binding.json")==binding,
                "prior qualification not a settled evidence deferral")
        settled_deferral(old,binding,prior)
        prior_pin=digest(read(old/"summary.json"))
    elif old.exists() and any(old.iterdir()):
        return binding,old
    verify={**binding,"verification_only":True,"prior_qualification_sha256":prior_pin}
    directory=planner_dir/VERIFY_DIRECTORY/binding["proposal_id"]
    # A distinct capability may address a settled dependency deferral. Do not
    # reinterpret a completed baseline, rejected review or uncertain request.
    if (directory/"summary.json").is_file():
        graph=graph_binding(verify,directory)
        if graph is not None:
            previous=planner_dir/GRAPH_DIRECTORY/binding["proposal_id"]
            compact_dir=planner_dir/GRAPH_COMPACT_DIRECTORY/binding["proposal_id"]
            if previous.exists() and any(previous.iterdir()):
                compact=compact_timeout_binding(graph,previous,snapshot,inventory)
                if compact is None:return graph,previous
            else:compact={**graph,"graph_prompt_version":2}
            if (compact_dir/"summary.json").exists():
                expanded=expanded_evidence_binding(compact,compact_dir,snapshot,inventory)
                if expanded is not None:
                    expanded_dir=planner_dir/GRAPH_EVIDENCE_DIRECTORY/binding["proposal_id"]
                    if (expanded_dir/"summary.json").exists():
                        corrected=assertion_correction_binding(expanded,expanded_dir,snapshot,inventory)
                        if corrected is not None:
                            corrected_dir=planner_dir/GRAPH_ASSERTION_DIRECTORY/binding["proposal_id"]
                            if (corrected_dir/"summary.json").is_file():
                                properties=property_binding(corrected,corrected_dir,snapshot,inventory)
                                if properties is not None:return properties,planner_dir/GRAPH_PROPERTY_DIRECTORY/binding["proposal_id"]
                            return corrected,corrected_dir
                    return expanded,expanded_dir
            return compact,compact_dir
    return verify,directory


def graph_binding(binding,old):
    try:
        prior=load(old/"summary.json")
        require(load(old/"binding.json")==binding
                and prior.get("state")=="proposal_behavior_verification_deferred"
                and prior.get("qualification_version")==VERSION
                and prior.get("parent_request")==binding["parent_request"]
                and prior.get("base_commit")==binding["base_commit"]
                and prior.get("proposal_id")==binding["proposal_id"]
                and prior.get("path")==binding["path"]
                and prior.get("verification_only") is True
                and prior.get("proposal_completed") is False
                and all(prior.get(k)==0 for k in ("behavior_checks","behavior_checks_passed","behavior_fixture_cases","verified_repairs"))
                and prior.get("behavior_plan_sha256") is None and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified",
                       "github_writes","production_modified","deployment_authorized"))
                and not any((old/p).exists() for p in ("plan.json","tests.json","verify-plan-retry.intent.json",
                    "verify-plan-retry.response.json","verify-review.intent.json","verify-review.response.json","plan-test-1","plan-test-2")),
                "prior verification not an initial settled deferral")
        messages=load(old/"verify-plan.intent.json")["messages"]
        require(type(messages) is list and messages[-1]["role"]=="user" and type(messages[-1]["content"]) is str,"prior verification intent")
        response=read(old/"verify-plan.response.json");reply=object_response(response)
        unsupported=reply.get("unsupported")
        require(set(reply)=={"unsupported"} and type(unsupported) is str and 0<len(unsupported)<=1000
                and prior["reason"]=="TestPlanDeferred: "+("test engineer deferred: "+unsupported)[:400]
                and re.search(r"\b(?:imports?|imported|dependenc(?:y|ies)|mocking|mocked|mocks)\b",unsupported,re.I),
                "prior verification is not a dependency deferral")
        return {**binding,"runtime_graph":True,"prior_verification_sha256":digest(read(old/"summary.json")),
                "prior_verification_response_sha256":digest(response)}
    except (RuntimeError,ValueError,KeyError,IndexError,TypeError,OSError):return None



def compact_timeout_binding(binding,old,snapshot,inventory):
    """Only a closed old preflight/initial timeout may seed a distinct compact
    question. Never reissue an uncertain, completed or reviewed inference."""
    try:
        prior=load(old/"summary.json")
        require(load(old/"binding.json")==binding
                and prior.get("state")=="proposal_behavior_verification_deferred"
                and prior.get("reason")=="TimeoutError: timed out"
                and prior.get("qualification_version")==VERSION
                and prior.get("runtime_graph") is True and prior.get("verification_only") is True
                and prior.get("parent_request")==binding["parent_request"]
                and prior.get("base_commit")==binding["base_commit"]
                and prior.get("proposal_id")==binding["proposal_id"]
                and prior.get("path")==binding["path"]
                and prior.get("proposal_completed") is False
                and all(prior.get(k)==0 for k in ("behavior_checks","behavior_checks_passed","behavior_fixture_cases","verified_repairs"))
                and prior.get("behavior_plan_sha256") is None and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified","github_writes",
                    "production_modified","deployment_authorized"))
                and not any((old/p).exists() for p in ("verify-plan.response.json","verify-review.intent.json",
                    "verify-review.response.json","tests.json","baseline-result.json","verification.json")),
                "prior graph not a closed initial timeout")
        raw=read(old/"runtime-graph.json");g=load(old/"runtime-graph.json")
        require(digest(raw)==prior.get("runtime_graph_sha256") and raw==encode(g).encode()
                and len(g["modules"])==prior.get("runtime_graph_modules"),"prior graph pin")
        runtime_graph.validate_graph(g,binding["base_commit"],binding["path"],inventory)
        require(g["modules"][binding["path"]]["blob"]==binding["blob"] and
                binding["candidate"]["evidence_ref"]["quote"] in g["modules"][binding["path"]]["source"],
                "prior graph source citation")
        require(read(old/"test.mjs")==read(Path(__file__).resolve().parents[1]/"autonomous_test_graph.mjs"),
                "prior graph harness pin")
        preflight=encode({"path":binding["path"],"preflight":True}).encode()
        require(read(old/"preflight.json")==preflight,"prior graph preflight identity")
        receipt=test_receipt(load(old/"preflight-result.json"),raw,preflight,{"cases":[]})
        require(receipt["surface"],"prior graph preflight surface")
        intent=load(old/"verify-plan.intent.json")
        original=runtime_graph.verification_prompt(g,snapshot["requirement"],binding["candidate"],receipt["surface"])
        require(intent["messages"][-1]=={"role":"user","content":original}
                and intent.get("max_tokens")==4096 and intent.get("stream") is False
                and intent.get("response_format")==response_format("verify-plan"),"prior graph intent binding")
        compact=runtime_graph.verification_prompt(g,snapshot["requirement"],binding["candidate"],receipt["surface"],compact=True)
        require(len(original.encode())>=20000 and len(compact.encode())*3<=len(original.encode())*2,
                "no material prompt reduction")
        return {**binding,"graph_prompt_version":2,"prior_graph_summary_sha256":digest(read(old/"summary.json")),
                "prior_graph_intent_sha256":digest(read(old/"verify-plan.intent.json")),
                "prior_graph_sha256":digest(raw)}
    except (RuntimeError,ValueError,KeyError,IndexError,TypeError,OSError):return None


def expanded_evidence_binding(binding,old,snapshot,inventory):
    """Only the exact closed v2 missing-contract response can seed v3 evidence."""
    try:
        prior=load(old/"summary.json")
        require(load(old/"binding.json")==binding
                and prior.get("state")=="proposal_behavior_verification_deferred"
                and prior.get("graph_prompt_version")==2 and prior.get("qualification_version")==VERSION
                and prior.get("runtime_graph") is True and prior.get("verification_only") is True
                and all(prior.get(k)==binding[k] for k in ("parent_request","base_commit","proposal_id","path"))
                and prior.get("proposal_completed") is False
                and all(prior.get(k)==0 for k in ("behavior_checks","behavior_checks_passed","behavior_fixture_cases","verified_repairs","model_review_prompt_bytes"))
                and prior.get("model_review_usage") is None and prior.get("behavior_plan_sha256") is None
                and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified","github_writes",
                    "production_modified","deployment_authorized"))
                and not any((old/p).exists() for p in ("graph-verify-review.intent.json","graph-verify-review.response.json",
                    "tests.json","baseline-result.json","verification.json","plan.json")),
                "prior compact graph not an initial settled evidence deferral")
        raw=read(old/"runtime-graph.json");g=load(old/"runtime-graph.json")
        require(raw==encode(g).encode() and digest(raw)==prior.get("runtime_graph_sha256")
                and len(g["modules"])==prior.get("runtime_graph_modules")
                and ("prior_graph_sha256" not in binding or binding["prior_graph_sha256"]==digest(raw)),
                "prior compact graph pin")
        runtime_graph.validate_graph(g,binding["base_commit"],binding["path"],inventory)
        require(g["modules"][binding["path"]]["blob"]==binding["blob"] and
                binding["candidate"]["evidence_ref"]["quote"] in g["modules"][binding["path"]]["source"],
                "prior compact graph source citation")
        require(read(old/"test.mjs")==read(Path(__file__).resolve().parents[1]/"autonomous_test_graph.mjs"),
                "prior compact graph harness pin")
        preflight=encode({"path":binding["path"],"preflight":True}).encode()
        require(read(old/"preflight.json")==preflight,"prior compact preflight identity")
        receipt=test_receipt(load(old/"preflight-result.json"),raw,preflight,{"cases":[]})
        require(receipt["surface"],"prior compact preflight surface")
        evidence=encode(runtime_graph.compact_view(g,binding["candidate"])).encode()
        require(read(old/"model-evidence.json")==evidence and digest(evidence)==prior.get("model_evidence_sha256"),
                "prior compact model evidence pin")
        role=runtime_graph.COMPACT_PLAN_ROLE
        intent=load(old/(role+".intent.json"))
        prompt=runtime_graph.verification_prompt(g,snapshot["requirement"],binding["candidate"],receipt["surface"],compact=True)
        require(intent["messages"][-1]=={"role":"user","content":prompt}
                and intent.get("max_tokens")==1536 and intent.get("stream") is False
                and intent.get("cache_prompt") is False and intent.get("response_format")==response_format(role)
                and prior.get("model_plan_prompt_bytes")==len(prompt.encode())
                and prior.get("model_full_plan_prompt_bytes")==len(runtime_graph.verification_prompt(g,snapshot["requirement"],
                    binding["candidate"],receipt["surface"]).encode()),"prior compact intent binding")
        response=read(old/(role+".response.json"));reply=object_response(response)
        reason=reply.get("unsupported")
        require(set(reply)=={"unsupported"} and type(reason) is str and 0<len(reason)<=1000
                and prior["reason"]=="TestPlanDeferred: "+("test engineer deferred: "+reason)[:400]
                and prior.get("model_plan_usage")==runtime_graph.reported_usage(old,role),
                "prior compact response not settled deferral")
        selected=graph_context.requests(g,binding["candidate"],inventory,reason)
        return {**binding,"graph_prompt_version":3,"prior_graph_sha256":digest(raw),
                "prior_compact_summary_sha256":digest(read(old/"summary.json")),
                "prior_compact_intent_sha256":digest(read(old/(role+".intent.json"))),
                "prior_compact_response_sha256":digest(response),
                "prior_compact_evidence_sha256":digest(evidence),"evidence_requests":selected}
    except (RuntimeError,ValueError,KeyError,IndexError,TypeError,OSError):return None


def assertion_correction_binding(binding,old,snapshot,inventory):
    """One exact closed pre-execution validation error, never a failed baseline."""
    try:
        prior=load(old/"summary.json")
        require(load(old/"binding.json")==binding
                and prior.get("state")=="proposal_behavior_verification_deferred"
                and prior.get("graph_prompt_version")==3 and prior.get("qualification_version")==VERSION
                and prior.get("runtime_graph") is True and prior.get("verification_only") is True
                and all(prior.get(k)==binding[k] for k in ("parent_request","base_commit","proposal_id","path","evidence_requests"))
                and prior.get("proposal_completed") is False
                and all(prior.get(k)==0 for k in ("behavior_checks","behavior_checks_passed","behavior_fixture_cases","verified_repairs","model_review_prompt_bytes"))
                and prior.get("model_review_usage") is None and prior.get("behavior_plan_sha256") is None
                and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified","github_writes",
                    "production_modified","deployment_authorized"))
                and not any((old/p).exists() for p in ("graph-evidence-review.intent.json","graph-evidence-review.response.json",
                    "tests.json","baseline-result.json","verification.json","plan.json")),
                "prior expanded graph not a pre-execution validation deferral")
        raw=read(old/"runtime-graph.json");g=load(old/"runtime-graph.json")
        require(raw==encode(g).encode() and digest(raw)==prior.get("runtime_graph_sha256")==binding["prior_graph_sha256"]
                and len(g["modules"])==prior.get("runtime_graph_modules"),"prior expanded graph pin")
        runtime_graph.validate_graph(g,binding["base_commit"],binding["path"],inventory)
        require(g["modules"][binding["path"]]["blob"]==binding["blob"] and
                binding["candidate"]["evidence_ref"]["quote"] in g["modules"][binding["path"]]["source"],
                "prior expanded graph source citation")
        require(read(old/"test.mjs")==read(Path(__file__).resolve().parents[1]/"autonomous_test_graph.mjs"),
                "prior expanded graph harness pin")
        preflight=encode({"path":binding["path"],"preflight":True}).encode()
        require(read(old/"preflight.json")==preflight,"prior expanded preflight identity")
        receipt=test_receipt(load(old/"preflight-result.json"),raw,preflight,{"cases":[]})
        require(receipt["surface"],"prior expanded preflight surface")
        # Recreate exact old view solely from immutable graph/type-only evidence,
        # validating every type-only source against the current pinned inventory.
        type_raw=read(old/"type-only-evidence.json");type_only=load(old/"type-only-evidence.json")
        require(type_raw==encode(type_only).encode() and digest(type_raw)==prior.get("type_only_evidence_sha256")
                and len(type_only["files"])==prior.get("type_only_evidence_files"),"prior type-only evidence pin")
        view,source_only=graph_context.expand(g,binding["candidate"],inventory,binding["evidence_requests"],
            lambda row:type_only["files"][row["path"]]["source"].encode())
        evidence=encode(view).encode()
        require(source_only==type_only and read(old/"model-evidence.json")==evidence
                and digest(evidence)==prior.get("model_evidence_sha256"),"prior expanded model evidence pin")
        role=graph_context.PLAN_ROLE
        prompt=graph_context.plan_prompt(snapshot["requirement"],binding["candidate"],receipt["surface"],view)
        intent=load(old/(role+".intent.json"))
        require(intent["messages"][-1]=={"role":"user","content":prompt}
                and intent.get("max_tokens")==1536 and intent.get("stream") is False
                and intent.get("cache_prompt") is False and intent.get("response_format")==response_format(role)
                and prior.get("model_plan_prompt_bytes")==len(prompt.encode())
                and prior.get("model_full_plan_prompt_bytes")==len(runtime_graph.verification_prompt(g,snapshot["requirement"],
                    binding["candidate"],receipt["surface"]).encode()),"prior expanded intent binding")
        response=read(old/(role+".response.json"));reply=object_response(response)
        reason=graph_assertions.validation_failure(reply)
        require(reason is not None and prior["reason"]==reason
                and prior.get("model_plan_usage")==runtime_graph.reported_usage(old,role)
                and len(encode(reply).encode())<=runtime_graph.MAX_COMPACT_TEST_BYTES,
                "prior expanded response not exact recoverable validation failure")
        # Check that the new correction question itself fits before scheduling.
        graph_assertions.plan_prompt(snapshot["requirement"],binding["candidate"],receipt["surface"],view,reply,reason)
        return {**binding,"graph_prompt_version":4,
                "prior_expanded_summary_sha256":digest(read(old/"summary.json")),
                "prior_expanded_intent_sha256":digest(read(old/(role+".intent.json"))),
                "prior_expanded_response_sha256":digest(response),
                "prior_expanded_evidence_sha256":digest(evidence),"prior_type_only_evidence_sha256":digest(type_raw),
                "prior_expanded_surface":receipt["surface"],"validation_feedback":reason}
    except (RuntimeError,ValueError,KeyError,IndexError,TypeError,OSError):return None


def property_binding(binding,old,snapshot,inventory):
    """One settled inability to compute an exact oracle; never replay old work."""
    try:
        prior=load(old/"summary.json")
        require(load(old/"binding.json")==binding
                and prior.get("state")=="proposal_behavior_verification_deferred"
                and prior.get("graph_prompt_version")==4 and prior.get("qualification_version")==VERSION
                and prior.get("runtime_graph") is True and prior.get("verification_only") is True
                and prior.get("assertion_contract")=="grouped-projections-v1"
                and all(prior.get(k)==binding[k] for k in ("parent_request","base_commit","proposal_id","path",
                    "evidence_requests","validation_feedback","prior_expanded_response_sha256"))
                and prior.get("proposal_completed") is False
                and all(prior.get(k)==0 for k in ("behavior_checks","behavior_checks_passed","behavior_fixture_cases",
                                                "verified_repairs","model_review_prompt_bytes"))
                and prior.get("model_review_usage") is None and prior.get("behavior_plan_sha256") is None
                and prior.get("qualified_plan_sha256") is None
                and all(prior.get(k) is False for k in ("execution_authorized","queue_modified","github_writes",
                    "production_modified","deployment_authorized"))
                and not any((old/p).exists() for p in ("graph-assertion-review.intent.json","graph-assertion-review.response.json",
                    "tests.json","baseline-result.json","verification.json","plan.json")),
                "prior grouped graph not a settled oracle deferral")
        raw=read(old/"runtime-graph.json");g=load(old/"runtime-graph.json")
        require(raw==encode(g).encode() and digest(raw)==prior.get("runtime_graph_sha256")==binding["prior_graph_sha256"]
                and len(g["modules"])==prior.get("runtime_graph_modules"),"prior grouped graph pin")
        runtime_graph.validate_graph(g,binding["base_commit"],binding["path"],inventory)
        require(read(old/"test.mjs")==read(Path(__file__).resolve().parents[1]/"autonomous_test_graph_assertions.mjs"),
                "prior grouped harness pin")
        preflight=encode({"path":binding["path"],"preflight":True}).encode()
        require(read(old/"preflight.json")==preflight,"prior grouped preflight identity")
        receipt=test_receipt(load(old/"preflight-result.json"),raw,preflight,{"cases":[]})
        require(receipt["surface"]==binding["prior_expanded_surface"],"prior grouped preflight surface")
        type_raw=read(old/"type-only-evidence.json");type_only=load(old/"type-only-evidence.json")
        require(type_raw==encode(type_only).encode() and digest(type_raw)==prior.get("type_only_evidence_sha256")==binding["prior_type_only_evidence_sha256"]
                and len(type_only["files"])==prior.get("type_only_evidence_files"),"prior grouped source-only pin")
        view,source_only=graph_context.expand(g,binding["candidate"],inventory,binding["evidence_requests"],
            lambda row:type_only["files"][row["path"]]["source"].encode())
        evidence=encode(view).encode()
        require(source_only==type_only and read(old/"model-evidence.json")==evidence
                and digest(evidence)==prior.get("model_evidence_sha256")==binding["prior_expanded_evidence_sha256"],
                "prior grouped evidence pin")
        expanded=old.parent.parent/GRAPH_EVIDENCE_DIRECTORY/binding["proposal_id"]
        expanded_raw=read(expanded/(graph_context.PLAN_ROLE+".response.json"))
        require(digest(expanded_raw)==binding["prior_expanded_response_sha256"],"prior rejected plan pin")
        rejected=object_response(expanded_raw)
        require(graph_assertions.validation_failure(rejected)==binding["validation_feedback"],"prior validation feedback")
        role=graph_assertions.PLAN_ROLE
        prompt=graph_assertions.plan_prompt(snapshot["requirement"],binding["candidate"],receipt["surface"],view,rejected,binding["validation_feedback"])
        intent=load(old/(role+".intent.json"))
        require(intent["messages"][-1]=={"role":"user","content":prompt}
                and intent.get("max_tokens")==1536 and intent.get("stream") is False
                and intent.get("cache_prompt") is False and intent.get("response_format")==response_format(role)
                and prior.get("model_plan_prompt_bytes")==len(prompt.encode())
                and prior.get("model_full_plan_prompt_bytes")==len(runtime_graph.verification_prompt(g,snapshot["requirement"],
                    binding["candidate"],receipt["surface"]).encode()),"prior grouped intent binding")
        response=read(old/(role+".response.json"));reply=object_response(response)
        reason=graph_properties.oracle_deferral(reply)
        require(reason is not None and reason==prior["reason"]
                and prior.get("model_plan_usage")==runtime_graph.reported_usage(old,role),"prior not exact oracle deferral")
        graph_properties.plan_prompt(snapshot["requirement"],binding["candidate"],receipt["surface"],view,reply)
        return {**binding,"graph_prompt_version":5,
                "prior_grouped_summary_sha256":digest(read(old/"summary.json")),
                "prior_grouped_intent_sha256":digest(read(old/(role+".intent.json"))),
                "prior_grouped_response_sha256":digest(response),"oracle_deferral":reason}
    except (RuntimeError,ValueError,KeyError,IndexError,TypeError,OSError):return None


def choose(ctx, rows, result_root):
    """At most one independent eligible proposal. Invalid receipts aren't work."""
    for request,row in sorted(rows.items()):
        parent=result_root(request)
        for planner in (v2,v3):
            if not (parent/planner.DIRECTORY/"proposal.json").is_file():continue
            try:snapshot,proposal=bound_proposal(row,parent,ctx.head,ctx.inventory,planner=planner)
            except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
            for step in proposal["steps"]:
                try:binding,directory=route_binding(snapshot,proposal,step,ctx.inventory,parent)
                except (RuntimeError,ValueError,KeyError,TypeError,IndexError,OSError):continue
                if not (directory/"summary.json").exists():
                    return row,parent,binding,directory
    return None
