"""Known synthetic controls for FUTURE reviewer calibration; no inference here."""
import escaped_task
import review_protocol as protocol


def fixtures():
    ref=escaped_task.REFERENCE['keys.mjs']
    variants=[('correct',ref,set()),
        ('unknown-escape',ref.replace("else throw new Error('unknown escape');","else field += escaped;"),{'R-ESCAPES'}),
        ('drop-empty',ref.replace('return fields;','return fields.filter(v => v.length);'),{'R-FIELDS'}),
        ('trim-values',ref.replace('return fields;','return fields.map(v => v.trim());'),{'R-FIELDS'}),
        ('raw-newline',ref.replace(" || /[\\r\\n]/.test(text)",''),{'R-TYPES'})]
    if len({s for _,s,_ in variants})!=len(variants):raise ValueError('Calibration mutation did not change source')
    return variants


def score(value,source,expected):
    normalized=protocol.validate(value,source)
    observed={(f['requirement_id'],f['line_id']) for f in normalized['findings']}
    rubric={(f['requirement_id'],f['line_id']) for f in fixture_response(source,expected)['findings']}
    # Protocol-valid wrong citations/claims must not count as reviewer quality passes.
    return {'passed':observed==rubric and (normalized['disposition']=='approve')==(not expected),
            'normalized':normalized,'expected_requirement_ids':sorted(expected)}


def fixture_response(source,expected):
    """Trusted transport fixture ONLY: never describe this as an actual model review."""
    snap=protocol.snapshot(source)
    needles={'R-ESCAPES':'else field += escaped;',
             'R-FIELDS':'return fields.',
             'R-TYPES':"if (typeof text !== 'string' || !validDelimiter(delimiter))"}
    findings=[]
    for requirement in sorted(expected):
        matches=[i for i,t in snap['lines'].items() if needles[requirement] in t]
        if len(matches)!=1:raise ValueError('Calibration fixture anchor differs')
        findings.append({'requirement_id':requirement,'line_id':matches[0],
            'comment':'Trusted synthetic transport fixture; not a model reasoning result.'})
    return {'source_sha256':snap['source_sha256'],'disposition':'needs_changes' if expected else 'approve',
            'findings':findings,'limitations':'Trusted offline fixtures only; no model has evaluated these cases.'}
