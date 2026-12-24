"""Single-step host supervisor interface for an already approved owner plan.

A trusted adapter owns model execution, production pause/resource checks, and
independent verification. No model, user request or HTTP endpoint supplies an
adapter. Never retry a launch when its outcome is unknown: a later tick polls
that exact wave. A missing launch requires operator reconciliation.
"""
import copy


def advance(owner, request, runner):
    """Advance one approved request without waiting for inference.

    runner.guard() must fail closed for global pause, resource or policy issues.
    runner.launch(request, wave) must record the exact lease-bound launch before
    starting work. runner.poll(request, wave) returns None while pending or a
    complete independently authenticated settlement. Both operations must bind
    the owner identity and wave leases, and must use the shared host worker lock.
    runner.cancel(request, wave) stops only an exactly bound owned service.
    Pause prevents dispatch/settlement; already-running bounded work may finish.
    The caller supplies a trusted implementation, not untrusted task data.
    """
    view = owner.view(request)
    if view['owner_status'] != 'queued':
        if view['owner_status'] == 'cancelled':
            wave = owner.active_wave(request)
            if wave is not None:
                runner.cancel(request, copy.deepcopy(wave))
        return {'state': view['owner_status']}
    try:
        runner.guard()
    except Exception:
        wave = owner.active_wave(request)
        if wave is not None:
            runner.cancel(request, copy.deepcopy(wave))
        raise
    tasks = view['tasks']
    if all(t['state'] == 'verified' for t in tasks.values()):
        owner.reconcile_review(request)
        return {'state': 'awaiting_review'}
    claim = owner.claim_next(request)
    wave = claim['wave']
    if wave is None:
        # No eligible work (exhausted or blocked dependencies). Do not fabricate
        # a successful owner review or implicitly rewrite the approved plan.
        return {'state': 'blocked'}
    if claim['new_claim']:
        def launch():
            runner.guard()
            runner.launch(request, copy.deepcopy(wave))
        owner.launch_claim(request, wave, launch)
        return {'state': 'launched', 'wave': wave['id']}
    # A claimed wave is never launched again, including after a process crash.
    records = runner.poll(request, copy.deepcopy(wave))
    if records is None:
        return {'state': 'pending', 'wave': wave['id']}
    runner.guard()
    result = owner.settle(request, wave['id'], records)
    if all(t['state'] == 'verified' for t in owner.view(request)['tasks'].values()):
        owner.reconcile_review(request)
        return {'state': 'awaiting_review', 'wave': wave['id']}
    return {'state': 'settled', 'wave': wave['id'], 'retry': result['retry']}
