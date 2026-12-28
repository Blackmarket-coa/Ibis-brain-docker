"""Transport constraints for the BF test engineer; never an acceptance policy.

The sealed llama.cpp b12977 server supports the json_schema response format.
Use its documented subset (closed properties, anyOf, enums, bounded arrays,
strings and integers). Arbitrary JSON values are still necessary for fixture
data. The host's validate_tests and baseline/review gates remain authoritative.
"""


def closed(properties, optional=()):
    return {"type":"object", "properties":properties,
            "required":[key for key in properties if key not in optional],
            "additionalProperties":False}


def bounded_string(maximum):
    return {"type":"string", "minLength":1, "maxLength":maximum}


def test_plan_schema(*, verification_only=False):
    exception={"type":"string","enum":["Error","TypeError","RangeError"]}
    arguments={"type":"array","items":{},"maxItems":8}
    call=closed({"module":bounded_string(160),"member":bounded_string(203),
                 "args":arguments,"count":{"type":"integer","minimum":0,"maximum":20}})
    call_sequence=closed({"module":bounded_string(160),"member":bounded_string(203),
                          "args":{"type":"array","items":arguments,"maxItems":20}})
    projection={"type":"array","minItems":1,"maxItems":12,
                "items":{"anyOf":[bounded_string(100),
                           {"type":"integer","minimum":0,"maximum":1000}]}}
    expected={"anyOf":[closed({"return":{}}),closed({"throws":exception}),
                       closed({"undefined":{"const":True}}),
                       closed({"at":projection,"equals":{}}),
                       closed({"textIncludes":bounded_string(500)}),
                       closed({"textExcludes":bounded_string(500)}),closed({"call":call}),
                       closed({"call_sequence":call_sequence})]}
    case=closed({"id":{"type":"string","pattern":"^[a-zA-Z0-9_-]{1,60}$"},
                 "kind":{"type":"string","enum":["preserve"] if verification_only else ["red","preserve"]},
                 "export":{"type":"string","pattern":"^[a-zA-Z][a-zA-Z0-9_]{0,100}$"},
                 "args":arguments,"expected":expected,
                 # Dynamic mock modules and nested literals remain host-validated.
                 "mocks":{"type":"object","additionalProperties":True},
                 "globals":{"type":"object","additionalProperties":True},
                 "new_export":{"type":"boolean"}},
                optional=("mocks","globals","new_export"))
    if verification_only:del case["properties"]["new_export"]
    return {"anyOf":[closed({"requirement":bounded_string(1200),
                             "cases":{"type":"array","minItems":3,"maxItems":12,"items":case}}),
                     closed({"unsupported":bounded_string(1000)})]}


def decomposition_schema():
    capability={"type":"string","enum":["single_module","multi_file","integration","owner_decision","insufficient_evidence"]}
    step=closed({"title":bounded_string(160),"capability":capability,
                 "path":{"anyOf":[bounded_string(220),{"type":"null"}]},
                 "source_quote":{"anyOf":[bounded_string(500),{"type":"null"}]},
                 "acceptance":bounded_string(1000),
                 "depends_on":{"type":"array","maxItems":2,"items":{"type":"integer","minimum":0,"maximum":1}}})
    return closed({"disposition":{"type":"string","enum":["proposed","possible_existing_behavior",
                    "historical_or_superseded","insufficient_evidence"]},"reason":bounded_string(1000),
                   "steps":{"type":"array","maxItems":3,"items":step}})


def decomposition_reference_schema(max_sources=4):
    schema=decomposition_schema()
    step=schema["properties"]["steps"]["items"]
    del step["properties"]["path"]
    del step["properties"]["source_quote"]
    step["properties"]["evidence_id"]={"anyOf":[{"type":"string","pattern":f"^S[1-{max_sources}]-[1-9][0-9]{{0,2}}$"},{"type":"null"}]}
    step["required"]=[key for key in step["properties"]]
    return schema


def response_format(role):
    if role in ("decompose-v2","decompose-v3"):
        return {"type":"json_schema","json_schema":{
            "name":"ibis_plan_decomposition_reference","schema":decomposition_reference_schema(6 if role=="decompose-v3" else 4)}}
    if role=="decompose":
        return {"type":"json_schema","json_schema":{
            "name":"ibis_plan_decomposition","schema":decomposition_schema()}}
    if role in ("graph-verify-plan","graph-evidence-plan","graph-assertion-plan","graph-property-plan"):
        schema=test_plan_schema(verification_only=True)
        cases=schema["anyOf"][0]["properties"]["cases"]
        cases["maxItems"]=6
        case=cases["items"]
        for key in ("mocks","globals"):del case["properties"][key]
        expected=case["properties"]["expected"]
        expected["anyOf"]=expected["anyOf"][:4]
        if role in ("graph-assertion-plan","graph-property-plan"):
            from copy import deepcopy
            expected["anyOf"].append(closed({"all":{"type":"array","minItems":2,"maxItems":4,
                                                   "items":deepcopy(expected["anyOf"][3])}}))
        if role=="graph-property-plan":
            expected["anyOf"].extend([closed({"sha256_utf8":{"type":"string","maxLength":1024}}),
                closed({"sha256_hex":{"const":True}}),closed({"repeat_equal":{"const":True}}),
                closed({"relation":closed({"kind":{"type":"string","enum":["equal","different"]},"case":bounded_string(60)})})])
        return {"type":"json_schema","json_schema":{"name":"ibis_property_graph_verification" if role=="graph-property-plan" else "ibis_grouped_graph_verification" if role=="graph-assertion-plan"
                                                     else "ibis_compact_graph_verification","schema":schema}}
    if role in ("verify-plan","verify-plan-retry"):
        return {"type":"json_schema","json_schema":{
            "name":"ibis_behavior_verification","schema":test_plan_schema(verification_only=True)}}
    if role in ("test-plan","test-plan-retry"):
        return {"type":"json_schema","json_schema":{
            "name":"ibis_test_plan","schema":test_plan_schema()}}
    # Preserve the working transport for other roles until separately qualified.
    return {"type":"json_object"}
