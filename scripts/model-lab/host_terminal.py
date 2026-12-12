"""Terminal facts come from current cached executions after mandatory native work, never model prose."""
import qualify_coding_episode as old


def terminal_receipt(episode):
    if episode.available():return None
    episode.current()
    if (not episode.read or not 1<=episode.edits<=2 or episode.last is None
            or len(episode.submissions)!=episode.edits or len(episode.development_reports)!=episode.edits):
        raise ValueError('Mandatory edit/test history is incomplete')
    sid=episode.sid;tool=episode.tool
    if sid not in tool.cache or sid not in tool.spent or tool.registered.get(sid) is not episode.gate:
        raise ValueError('No cached executed truth for current terminal snapshot')
    before=(tool.executions,tool.parse_executions,tool.behavioral_executions)
    truth=tool.invoke({'snapshot_id':sid})
    if before!=(tool.executions,tool.parse_executions,tool.behavioral_executions):raise ValueError('Terminal inspection performed new work')
    source_sha=old.sha(episode.source.encode());submission=episode.submissions[-1];verification=episode.development_reports[-1]
    if (truth!=episode.last or truth!=verification['result'] or verification['snapshot_id']!=sid
            or verification['submission']!=episode.edits or submission['snapshot_id']!=sid or submission['source_sha256']!=source_sha
            or truth['snapshot_id']!=sid or truth['profile_sha256']!=tool.profile_sha
            or truth['syntax']['source_sha256']!=source_sha or type(truth['passed']) is not bool
            or truth['kind'] not in ('behavioral','runtime_failure')):
        raise ValueError('Terminal source, profile or execution lineage differs')
    return {'origin':'host-derived-terminal-v1','snapshot_id':sid,'source_sha256':source_sha,'profile_sha256':tool.profile_sha,
        'submissions':episode.edits,'development_passed':truth['passed'],'runtime_failure':truth['kind']=='runtime_failure',
        'failed_groups':list(truth['failed_groups']),'model_final_requested':False,
        'status':'pending_independent_acceptance' if truth['passed'] else 'blocked_development'}


def independent_terminal(controller,episode,receipt,label):
    if terminal_receipt(episode)!=receipt:raise ValueError('Terminal receipt is no longer current')
    if not receipt['development_passed']:
        return {**receipt,'independent_passed':None,'status':'blocked_development'},None
    private=controller.verify_final(label,episode.gate)
    from cache_episode_acceptance import complete
    passed=complete(private)
    if terminal_receipt(episode)!=receipt:raise ValueError('Source/profile/authority changed during final checks')
    return {**receipt,'independent_passed':passed,'status':'awaiting_review' if passed else 'blocked_independent'},private
