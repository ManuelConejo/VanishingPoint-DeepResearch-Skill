#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One executable mission ledger per session; never launch models.
init PLAN LEDGER --person NAME --request-words FILE: {seconds,total:{missions,tokens}}.
Tokens measurable: supply total tokens, with no implicit mission ceiling; otherwise tokens:null and a finite mission total (implicit 100, freely raisable).
Default shares are named unmeasured defaults; explicit stages remain accepted.
rebalance LEDGER PLAN --reason TEXT: freely redistribute inside the authorized total.
record-launched LEDGER REFUSAL --reason TEXT: record a mission launched despite refusal.
regenerate-batch LEDGER REGISTRY --prefix OLD --new-prefix NEW --reason TEXT --not-launched:
retire an unsent prepared batch, preserve its files, reserve its replacement; then judgments.py batch in NEW folders.
Optional rounds {id:{stages:...}} share the authorized session total/deadline.
reserve-batch LEDGER REGISTRY --prefix ID: atomic full proof path, default first 3 fitting rows.
reserve-wave LEDGER STAGE --prefix ID --missions N: after complete proof and settled children.
reserve LEDGER STAGE CALL [--round ID --role agent|orchestrator --tokens N].
settle LEDGER CALL [--used N --reported-tokens N]: measured child notifications
are recorded even with tokens:null. Every parent value is declared, not measured.
amend LEDGER PLAN --decision FILE [--redirection FILE]: person, reason, date_utc, quote.
Quote must be exact request words or a dated redirection {person,words,date_utc}.
These local records do not protect against a hostile agent.
summary LEDGER computes missions, settled calls, measured costs and round shares.
With no enforceable token telemetry use finite missions, never estimate compliance.
All IO is confined to --work (default cwd); run python3 -I. Mutations are locked.
"""
import argparse
import datetime
import math
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _workspace import Refusal, Workspace, file_guard


# Product defaults, informed by course 4, not measured capacity guarantees.
TOTAL_MISSIONS_DEFAULT = 100
STAGE_SHARES_DEFAULT = dict(proof=50, delivery=10, baseline=10, discovery=10, reading=8, code=7, tests=5)
GAP_STAGE_SHARES_DEFAULT = dict(proof=50, delivery=10, baseline=25, discovery=5, reading=4, code=3, tests=3)
SUBAGENT_TOKENS_DEFAULT = 25000  # unmeasured default, replaced by observed session mean


def plan_total(plan):
    if 'total' in plan:
        total = dict(plan['total'])
        total.setdefault('tokens', None)
        total.setdefault('missions', None)
        return total
    stages = list(plan['stages'].values())
    return dict(missions=None if any(s['missions'] is None for s in stages) else sum(s['missions'] for s in stages),
                tokens=None if any(s['tokens'] is None for s in stages) else sum(s['tokens'] for s in stages))


def allocate(plan):
    plan = dict(plan)
    if 'stages' not in plan:
        total = dict(plan['total'])
        total.setdefault('tokens', None)
        if 'missions' not in total:
            total['missions'] = None if positive(total.get('tokens')) else TOTAL_MISSIONS_DEFAULT
            if total['missions'] is not None: plan['implicit_missions'] = True
        if not valid_cap(total):
            raise Refusal('positive total missions and measurable tokens or tokens:null required')
        shares = GAP_STAGE_SHARES_DEFAULT if plan.get('mode', 'survey') == 'gap_chase' else STAGE_SHARES_DEFAULT
        def split(value, proof_minimum=1):
            if value is None: return {k: None for k in shares}
            minimum = {k: proof_minimum if k == 'proof' else 1 for k in shares}
            if value < sum(minimum.values()):
                raise Refusal('total too small for default stages; provide explicit stage allocations')
            parts = {k: max(minimum[k], value * weight // 100) for k, weight in shares.items()}
            # Proof and delivery receive their shares first; adjust only the rounding remainder.
            while sum(parts.values()) > value:
                key = next(k for k in reversed(parts) if parts[k] > minimum[k])
                parts[key] -= 1
            parts['proof'] += value - sum(parts.values())
            return parts
        missions = split(total['missions'], proof_minimum=5)
        tokens = split(total['tokens']) if total.get('tokens') is not None else None
        plan.update(total=total, stages={k: dict(missions=n, tokens=tokens[k] if tokens else None) for k, n in missions.items()},
                    allocation_default=dict(name='GAP_STAGE_SHARES_DEFAULT' if plan.get('mode') == 'gap_chase' else 'SURVEY_STAGE_SHARES_DEFAULT', status='unmeasured default',
                        percentages=shares),
                    proof_first=plan.get('proof_first', True))
    plan['total'] = plan_total(plan)
    validate_plan(plan)
    return plan


def positive(value):
    return type(value) is int and value > 0


def valid_cap(cap):
    return ((cap.get('missions') is None or positive(cap['missions']))
            and (cap.get('tokens') is None or positive(cap['tokens']))
            and (positive(cap.get('missions')) or positive(cap.get('tokens'))))


def over_total(state):
    active = [c for c in state['calls'].values() if not c.get('skipped')]
    total = state['plan']['total']
    return ((total['missions'] is not None and len(active) > total['missions']) or
            (total['tokens'] is not None and sum(c['charged'] or 0 for c in active) > total['tokens']))


def token_default(state):
    values = [c['used'] if c.get('used') is not None else c['reported_tokens'] for c in state['calls'].values() if c['role'] == 'agent'
              and c['settled'] and not c.get('skipped') and (c.get('used') is not None or c.get('reported_tokens') is not None)]
    return dict(name='SESSION_MEAN_SUBAGENT_TOKENS' if values else 'SUBAGENT_TOKENS_DEFAULT',
                status='observed session mean' if values else 'unmeasured default',
                tokens=max(1, math.ceil(sum(values) / len(values))) if values else SUBAGENT_TOKENS_DEFAULT,
                observations=len(values))


def _mutate(args):
    path = args.ledger
    fs = Workspace(getattr(args, 'work', None) or Path.cwd())
    fs.relative(path)
    if path.is_symlink():
        raise Refusal('linked ledger forbidden')
    lock = path.with_suffix(path.suffix + '.lock')
    with file_guard(fs, lock, label='budget guard'):
        try:
            _apply(args, fs)
        except Refusal as error:
            if args.action in ('reserve', 'reserve-batch', 'reserve-wave'):
                state = fs.json(path)
                refusals = state.setdefault('refusals', {})
                identifier = 'refused-' + str(len(refusals) + 1)
                refusals[identifier] = dict(action=args.action, call=getattr(args, 'call', None),
                    stage=getattr(args, 'stage', 'proof'), tokens=getattr(args, 'tokens', None),
                    round=getattr(args, 'round', '1'), role=getattr(args, 'role', 'agent'),
                    at=time.time(), reason=str(error), launched=False)
                fs.save(path, state, replace=True)
                raise Refusal(str(error) + '; mission must not launch; refusal ' + identifier) from None
            raise


def _apply(args, fs):
    path = args.ledger
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    if args.action == 'init':
        supplied = dict(fs.json(args.plan))
        supplied.pop('implicit_missions', None)
        plan = allocate(supplied)
        seconds = plan['seconds']
        if path.exists():
            raise Refusal('ledger already exists')
        person = getattr(args, 'person', None)
        words_file = getattr(args, 'request_words', None)
        if not isinstance(person, str) or not person.strip() or words_file is None:
            raise Refusal('person and request words file required at init')
        words = fs.read(words_file).decode('utf-8')
        if not words.strip(): raise Refusal('nonempty request words required')
        # Exclusive creation preserves any earlier access attempts.
        journal = fs.root / 'access-attempts.jsonl'
        if not journal.exists(): fs.write(journal, b'')
        fs.save(path, dict(plan=plan, started=now, deadline=now + seconds, calls={},
            requester=dict(person=person, words=words), access_journal_created=now), replace=True)
        return
    state = fs.json(path)
    calls = state['calls']
    if args.action in ('amend', 'rebalance'):
        plan = dict(fs.json(args.plan))
        if 'stages' not in plan: raise Refusal('amend/rebalance require explicit stages')
        if state['plan'].get('implicit_missions'): plan['implicit_missions'] = True
        else: plan.pop('implicit_missions', None)
        # A stage-only edit retains the authorized total, including any unallocated remainder.
        plan.setdefault('total', state['plan']['total'])
        plan = allocate(plan)
        before, after = state['plan']['total'], plan['total']
        extension = ((before['missions'] is not None and (after['missions'] is None or after['missions'] > before['missions']) and not state['plan'].get('implicit_missions')) or
                     (before['tokens'] is not None and (after['tokens'] is None or after['tokens'] > before['tokens'])))
        extension = extension or plan['seconds'] > state['plan']['seconds']
        if args.action == 'rebalance' and plan['seconds'] != state['plan']['seconds']:
            raise Refusal('rebalance keeps the session deadline; set seconds to the existing value')
        if args.action == 'rebalance' and extension:
            raise Refusal('total ceiling exceeded; use amend --decision FILE with the person words')
        decision = fs.json(args.decision) if getattr(args, 'decision', None) else {}
        reason = getattr(args, 'reason', None) or decision.get('reason')
        if not isinstance(reason, str) or not reason.strip(): raise Refusal('rebalance reason required')
        if extension:
            if not all(isinstance(decision.get(k), str) and decision[k].strip() for k in ('person', 'reason', 'date_utc')):
                raise Refusal('recorded person, reason and UTC date required for total extension')
            utc_date(decision['date_utc'])
            requester = state['requester']
            if decision['person'] != requester['person']:
                raise Refusal('decision person must match the registered requester')
            words = requester['words']
            redirection = getattr(args, 'redirection', None)
            if redirection is not None:
                redirection = fs.json(redirection)
                if redirection['person'] != requester['person']:
                    raise Refusal('redirection person must match the registered requester')
                if utc_date(redirection['date_utc']) <= state['started']:
                    raise Refusal('redirection date must be after session init')
                words = redirection['words']
                decision['redirection'] = redirection
            if not decision_sentence(decision.get('quote'), words):
                raise Refusal('decision requires an exact complete sentence of at least 30 characters from request words or a dated person redirection')
            state.setdefault('decisions', []).append(decision)
        validate_committed(state, plan)
        state.setdefault('rebalances', []).append(dict(at=now, reason=reason, before=state['plan'], after=plan,
                                                      total_extension=extension))
        state['plan'] = plan
        state['deadline'] = state['started'] + plan['seconds']
        state['breached'] = over_total(state)
    elif args.action == 'code-route':
        import check_outgoing
        route = fs.json(args.route)
        if route.get('mode') not in ('authenticated-search', 'public-repo', 'document'):
            raise Refusal('code route mode must be authenticated-search, public-repo or document')
        check_outgoing.secret_free(json.dumps(route))
        if state.get('code_route'): raise Refusal('code route already recorded')
        fs.save(fs.root / 'state' / 'code-route.json', route)
        state['code_route'] = route
    elif args.action == 'record-launched':
        refusal = state.get('refusals', {}).get(args.refusal)
        if not refusal or (refusal['action'] == 'reserve' and refusal.get('launched')):
            raise Refusal('unused recorded refusal required')
        name = getattr(args, 'call', None) or refusal['call']
        stage = getattr(args, 'stage', None) or refusal['stage']
        if not name or not name.strip():
            raise Refusal('wave/batch refusal requires --call ID for each actual launch')
        if stage not in state['plan']['stages']: raise Refusal('cannot charge an unknown stage; rebalance a valid stage first')
        if not args.reason.strip(): raise Refusal('launch reason required')
        if name in calls: raise Refusal('call identifier already reserved; use a distinct identifier for the actual launch')
        token = getattr(args, 'tokens', None)
        if token is None: token = refusal['tokens']
        if token is not None and not positive(token): raise Refusal('positive token charge required')
        if state['plan']['stages'][stage]['tokens'] is not None and token is None:
            raise Refusal('measurable stage needs --tokens to charge the actual launch')
        calls[name] = dict(stage=stage, round=refusal['round'], role=refusal['role'],
            started=now, reported_tokens=None, reserved=token, charged=token, settled=False, used=None,
            status='lancée malgré refus', refusal=args.refusal, reason=args.reason)
        refusal.update(launched=True, launch_recorded=now)
        refusal.setdefault('launched_calls', []).append(name)
        active = [c for c in calls.values() if not c.get('skipped')]
        total = state['plan']['total']
        if over_total(state):
            state['breached'] = True
    elif args.action in ('reserve-batch', 'regenerate-batch'):
        if args.action == 'regenerate-batch':
            old = state.get('proof_batches', {}).get(args.prefix)
            if not old or old.get('complete') or old.get('superseded_by'):
                raise Refusal('active prepared batch required')
            if not args.not_launched or not args.reason.strip():
                raise Refusal('regeneration requires --not-launched and --reason; launched work must be collected and paid')
            if old.get('collected') or old.get('receipts') or any(calls[n]['settled'] for n in old['calls']):
                raise Refusal('collected or settled batch cannot be regenerated')
            if old.get('private'):
                replies = fs.root / old['private'] / 'replies'
                if any(replies.iterdir()): raise Refusal('batch has replies; collect and pay launched work instead')
            if args.new_prefix in state['proof_batches'] or not args.new_prefix.strip():
                raise Refusal('unique nonempty replacement prefix required')
            old.update(superseded_by=args.new_prefix, complete=True, reason=args.reason, retired_at=now)
            for name in old['calls']:
                if not calls[name].get('exposed'):
                    calls[name].update(skipped=True, settled=True, charged=0 if calls[name]['reserved'] is not None else None)
            args.prefix = args.new_prefix
        import judgments
        prefix = args.prefix
        if not prefix.strip() or prefix in state.get('proof_batches', {}):
            raise Refusal('unique nonempty proof batch prefix required')
        if not positive(args.limit): raise Refusal('positive priority row limit required')
        if args.tokens is None and state['plan']['total']['tokens'] is not None:
            args.tokens = token_default(state)['tokens']
        available = (state['plan']['stages']['proof']['missions'] or math.inf) - sum(
            c['stage'] == 'proof' and not c.get('skipped') for c in calls.values())
        caps = [state['plan']['stages']['proof']]
        round_plan = state['plan'].get('rounds', {}).get(args.round)
        if round_plan:
            allocation = round_plan['stages'].get('proof')
            if allocation is None: raise Refusal('proof not allocated for this round')
            available = min(available, (allocation['missions'] or math.inf) - sum(
                c['stage'] == 'proof' and c['round'] == args.round and not c.get('skipped') for c in calls.values()))
            caps.append(allocation)
        row_limit = min(args.limit, available // 5)
        if positive(args.tokens):
            for index, allocation in enumerate(caps):
                if allocation['tokens'] is not None:
                    charged = sum(c['charged'] or 0 for c in calls.values() if c['stage'] == 'proof' and
                                  (index == 0 or c['round'] == args.round))
                    row_limit = min(row_limit, (allocation['tokens'] - charged) // (5 * args.tokens))
        if row_limit <= 0: raise Refusal('no remaining allocation for a complete five-call proof path')
        _, selected, excluded = judgments.layout(args.registry, args.work, args.max_brief_bytes, row_limit)
        if not selected: raise Refusal('no priority row with an entire source fitting this batch')
        reservations = []
        for index in range(1, len(selected) + 1):
            reservations.append(('proof', prefix + '-correct-' + str(index), 'agent'))
            for phase in ('verify', 'score'):
                for number in (1, 2):
                    reservations.append(('proof', prefix + '-' + phase + '-' + str(index) + '-' + str(number), 'agent'))
        reservations.append(('delivery', prefix + '-delivery', 'orchestrator'))
        for stage, name, role in reservations:
            reserve_call(state, argparse.Namespace(stage=stage, call=name, role=role,
                tokens=args.tokens if stage == 'proof' else args.delivery_tokens, round=args.round), now)
        state.setdefault('proof_batches', {})[prefix] = dict(
            registry_sha256=hashlib.sha256(fs.read(args.registry)).hexdigest(),
            maximum=args.max_brief_bytes, limit=row_limit, requested_limit=args.limit, calls=[r[1] for r in reservations],
            selected=[r['id'] for r in selected], excluded=excluded, complete=False, collected=[])
    elif args.action in ('reserve', 'reserve-wave'):
        if args.action == 'reserve-wave':
            groups = state.get('proof_batches', {})
            if not groups or not any(g['complete'] for g in groups.values()) or any(not g['complete'] for g in groups.values()):
                raise Refusal('finish a complete proof batch and partial delivery before discovery')
            if any(c['role'] != 'orchestrator' and not c['settled'] for c in calls.values()):
                raise Refusal('settle all child costs before another discovery wave')
            if not positive(args.missions): raise Refusal('positive finite wave size required')
            for index in range(1, args.missions + 1):
                reserve_call(state, argparse.Namespace(stage=args.stage, call=args.prefix + '-' + str(index),
                    role='agent', tokens=args.tokens, round=args.round), now)
        else:
            if state['plan'].get('proof_first') and args.stage in ('reading', 'code', 'tests', 'discovery'):
                if state.get('proof_batches') or any(c['stage'] in ('reading', 'code', 'tests', 'discovery') for c in calls.values()):
                    raise Refusal('use reserve-wave after the first complete proof batch; only one initial source-gathering call')
            reserve_call(state, args, now)

    else:
        call = calls[args.call]
        if call['settled']:
            raise Refusal('call already settled')
        if args.used is not None and (type(args.used) is not int or args.used < 0):
            raise Refusal('non-negative usage required')
        if call['reserved'] is None and args.used is not None:
            raise Refusal('token telemetry was declared unavailable')
        reported = getattr(args, 'reported_tokens', None)
        if reported is not None and (type(reported) is not int or reported < 0):
            raise Refusal('non-negative reported tokens required')
        call.update(settled=True, reported_tokens=reported if reported is not None else args.used, ended=now, used=args.used,
                    charged=call['reserved'] if args.used is None else args.used)
        state['breached'] = over_total(state)
    fs.save(path, state, replace=True)
    if args.action == 'settle' and state.get('breached'):
        raise Refusal('recorded usage exceeded total; stop the run')


def reserve_call(state, args, now):
    calls = state['calls']
    if state.get('breached'):
        raise Refusal('total ceiling exceeded; stop the run')
    if now >= state['deadline'] or now < state['started']:
        raise Refusal('deadline reached or clock moved backwards')
    if not args.call.strip() or args.call in calls:
        raise Refusal('empty or reused call identifier')
    if args.stage not in state['plan']['stages']: raise Refusal('unknown stage')
    total = state['plan']['total']
    if args.tokens is None and total['tokens'] is not None:
        args.tokens = token_default(state)['tokens']
    active = [c for c in calls.values() if not c.get('skipped')]
    if total['missions'] is not None and len(active) >= total['missions']: raise Refusal('total mission ceiling reached')
    if total['tokens'] is not None and (not positive(args.tokens) or sum(c['charged'] or 0 for c in active) + args.tokens > total['tokens']):
        raise Refusal('total token ceiling exceeded')
    stage = state['plan']['stages'][args.stage]
    prior = [x for x in calls.values() if x['stage'] == args.stage and not x.get('skipped')]
    if stage['missions'] is not None and len(prior) >= stage['missions']:
        raise Refusal('stage mission ceiling reached')
    round_id = getattr(args, 'round', None) or '1'
    round_plan = state['plan'].get('rounds', {}).get(round_id)
    if state['plan'].get('rounds') and round_plan is None:
        raise Refusal('round allocation required at session start')
    if round_plan:
        allocation = round_plan['stages'].get(args.stage)
        if allocation is None:
            raise Refusal('stage not allocated for this round')
        round_calls = [c for c in prior if c['round'] == round_id]
        if allocation['missions'] is not None and len(round_calls) >= allocation['missions']:
            raise Refusal('round stage mission ceiling reached')
        if allocation['tokens'] is not None and (not positive(args.tokens) or sum(c['charged'] for c in round_calls) + args.tokens > allocation['tokens']):
            raise Refusal('round stage token ceiling exceeded')
    cap = stage['tokens']
    if cap is not None:
        if not positive(args.tokens):
            raise Refusal('token reservation required')
        charged = sum(x['charged'] for x in prior)
        if charged + args.tokens > cap:
            raise Refusal('stage token ceiling exceeded')
    elif args.tokens is not None:
        raise Refusal('token telemetry declared unavailable for this stage')
    calls[args.call] = dict(stage=args.stage, round=round_id, role=getattr(args, 'role', 'agent'), started=now, reported_tokens=None, reserved=args.tokens,
                            charged=args.tokens, settled=False, used=None)

def decision_sentence(quote, words):
    if (not isinstance(quote, str) or len(quote.strip()) < 30 or not isinstance(words, str)
            or quote != quote.strip() or quote[-1] not in '.!?…'):
        return False
    for match in re.finditer(re.escape(quote), words):
        before = words[:match.start()].rstrip()
        if ((not before or before[-1] in '.!?…')
                and (match.end() == len(words) or words[match.end()].isspace())):
            return True
    return False


def utc_date(value):
    stamp = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.utcoffset() != datetime.timedelta(0):
        raise Refusal('decision/redirection date must be UTC')
    return stamp.timestamp()


def validate_plan(plan):
    stages = plan['stages']
    if plan.get('mode', 'survey') not in ('survey', 'gap_chase'): raise Refusal('unknown allocation mode')
    if (not isinstance(plan['seconds'], (int, float)) or isinstance(plan['seconds'], bool)
            or not math.isfinite(plan['seconds']) or plan['seconds'] <= 0
            or not {'proof', 'delivery'} <= set(stages)):
        raise Refusal('finite deadline and proof/delivery reserves required')
    for name, stage in stages.items():
        if not isinstance(name, str) or not name.strip() or not valid_cap(stage):
            raise Refusal('positive mission/token ceilings required')
    total = plan_total(plan)
    if not valid_cap(total):
        raise Refusal('positive total mission/token ceilings required')
    if total['missions'] is not None and (any(s['missions'] is None for s in stages.values()) or sum(s['missions'] for s in stages.values()) > total['missions']):
        raise Refusal('stage allocations exceed total mission ceiling')
    if total['tokens'] is not None and (any(s['tokens'] is None for s in stages.values()) or sum(s['tokens'] for s in stages.values()) > total['tokens']):
        raise Refusal('stage allocations exceed total token ceiling')
    for name in stages:
        allocations = [r['stages'].get(name, dict(missions=0, tokens=0)) for r in plan.get('rounds', {}).values()]
        if stages[name]['missions'] is not None and (any(a['missions'] is None for a in allocations) or sum(a['missions'] for a in allocations) > stages[name]['missions']):
            raise Refusal('round allocations exceed session mission ceiling')
        if stages[name]['tokens'] is not None and any(a['tokens'] is None for a in allocations):
            raise Refusal('round token allocation required')
        if stages[name]['tokens'] is not None and sum(a['tokens'] for a in allocations) > stages[name]['tokens']:
            raise Refusal('round allocations exceed session token ceiling')
    for round_plan in plan.get('rounds', {}).values():
        validate_plan(dict(seconds=plan['seconds'], stages=round_plan['stages']))


def validate_committed(state, plan):
    active = [c for c in state['calls'].values() if not c.get('skipped')]
    def check(rows, cap):
        if (cap['missions'] is not None and len(rows) > cap['missions']) or (cap['tokens'] is not None and
                (any(c['charged'] is None for c in rows) or sum(c['charged'] for c in rows) > cap['tokens'])):
            raise Refusal('new allocation below committed missions/tokens')
    check(active, plan['total'])
    for name in {c['stage'] for c in active}:
        if name not in plan['stages']: raise Refusal('cannot remove a committed stage')
        rows = [c for c in active if c['stage'] == name]
        check(rows, plan['stages'][name])
        if plan.get('rounds'):
            for round_id in {c['round'] for c in rows}:
                cap = plan['rounds'].get(round_id, {}).get('stages', {}).get(name)
                if cap is None: raise Refusal('cannot remove a committed round allocation')
                check([c for c in rows if c['round'] == round_id], cap)


def mutate(args):
    fs = Workspace(getattr(args, 'work', None) or Path.cwd())
    relative = str(fs.relative(args.ledger))
    marker = fs.root / '.mechanisms-session.json'
    with file_guard(fs, fs.root / '.session-budget-lock', label='budget guard'):
        anchor = fs.json(marker) if marker.exists() else None
        if anchor and anchor['ledger'] != relative:
            raise Refusal('one ledger per session; reuse the registered ledger')
        if anchor and args.action == 'init':
            raise Refusal('session already initialized; ceiling changes require a recorded person decision')
        if anchor:
            current = fs.json(args.ledger)
            if any(current.get(k) != anchor.get(k) for k in ('plan', 'deadline', 'requester', 'baselines')):
                raise Refusal('ceiling or deadline changed without a recorded person decision')
        if args.action == 'init':
            # Detect surviving ledgers even after the marker was removed or the ledger renamed.
            for candidate in fs.root.rglob('*'):
                if candidate.name == '.mechanisms-session.json':
                    raise Refusal('session marker or access journal already exists')
                if not candidate.is_file() or candidate.is_symlink(): continue
                try: existing = fs.json(candidate)
                except (ValueError, UnicodeError): continue
                if isinstance(existing, dict) and {'plan', 'started', 'deadline', 'calls'} <= set(existing):
                    raise Refusal('session ledger already exists; init forbidden')
            allocate(fs.json(args.plan))
        if args.action != 'init' and anchor is None:
            raise Refusal('session ledger not registered')
        _mutate(args)
        state = fs.json(args.ledger)
        fs.save(marker, dict(ledger=relative, **{k: state.get(k) for k in ('plan', 'deadline', 'requester', 'baselines')}), replace=True)


def _phase_ledger(work, prefix, update):
    fs = Workspace(work)
    marker_path = Path(work) / '.mechanisms-session.json'
    with file_guard(fs, Path(work) / '.session-budget-lock', label='budget guard'):
        marker = fs.json(marker_path)
        path = Path(work) / marker['ledger']
        state = fs.json(path)
        if any(state.get(k) != marker.get(k) for k in ('plan', 'deadline', 'requester', 'baselines')):
            raise Refusal('session ledger changed without registration')
        group = state.get('proof_batches', {}).get(prefix)
        if not group: raise Refusal('unknown block reservation')
        if group.get('superseded_by'): raise Refusal('batch superseded; use replacement ' + group['superseded_by'])
        exceeded = update(state, group)
        fs.save(path, state, replace=True)
        if exceeded: raise Refusal('recorded usage exceeded total; stop the run')


def claim_batch(work, prefix, private):
    relative = str(Workspace(work).relative(private))
    def update(state, group):
        if group.get('private') or group.get('complete'):
            raise Refusal('block reservation already bound to a proof batch')
        group['private'] = relative
    _phase_ledger(work, prefix, update)


def expose_batch(work, prefix, jobs):
    def update(state, group):
        if time.time() >= state['deadline'] or state.get('breached'):
            raise Refusal('total exhausted or deadline reached; no dispatch')
        for job in jobs:
            name = prefix + '-' + job['id']
            if name not in group['calls']: raise Refusal('dispatch exceeds block reservation')
            state['calls'][name]['exposed'] = True
    _phase_ledger(work, prefix, update)


def record_batch_phase(work, prefix, jobs, replies, phase):
    def update(state, group):
        # An interrupted collection may safely replay the same immutable replies.
        stamp = hashlib.sha256(json.dumps(replies, sort_keys=True).encode()).hexdigest()
        prior = group.setdefault('receipts', {}).get(phase)
        if prior:
            if prior != stamp: raise Refusal('phase already collected with different replies')
            return state.get('breached', False)
        for job in jobs:
            name = prefix + '-' + job['id']
            if name not in group['calls']: raise Refusal('dispatch exceeds block reservation')
            call = state['calls'][name]
            value = replies[job['id']]
            for field in ('used', 'reported_tokens'):
                if value.get(field) is not None and (type(value[field]) is not int or value[field] < 0):
                    raise Refusal('non-negative child usage required')
            used = value.get('used')
            if used is not None and call['reserved'] is None: raise Refusal('token telemetry was declared unavailable')
            call.update(settled=True, used=used, reported_tokens=value.get('reported_tokens', used),
                charged=call['reserved'] if used is None else used,
                ended=datetime.datetime.now(datetime.timezone.utc).timestamp())
        state['breached'] = over_total(state)
        if phase == 'score': group['scored_rows'] = len({r for job in jobs for r in job['rows']})
        group['receipts'][phase] = stamp
        group['collected'].append(phase)
        return state.get('breached', False)
    _phase_ledger(work, prefix, update)


def finish_batch(work, prefix):
    def update(state, group):
        if not {'correct', 'verify', 'score'} <= set(group['collected']): raise Refusal('complete proof path required')
        for name in group['calls']:
            call = state['calls'][name]
            if not call['settled'] and not call.get('exposed'):
                # No model was dispatched for unused slots. Delivery is declared parent work.
                used = 0 if call['reserved'] is not None and call['role'] != 'orchestrator' else None
                call.update(settled=True, ended=datetime.datetime.now(datetime.timezone.utc).timestamp(),
                            used=used, charged=call['reserved'] if call['role'] == 'orchestrator' else used,
                            reported_tokens=None if call['role'] == 'orchestrator' else 0,
                            skipped=call['role'] != 'orchestrator')
        group['complete'] = True
    _phase_ledger(work, prefix, update)


def record_cut(work, prefix):
    def update(state, group):
        state.setdefault('cut_at', datetime.datetime.now(datetime.timezone.utc).timestamp())
    _phase_ledger(work, prefix, update)


def cut(state):
    # Rendering is replayable: wall time at delivery is not model execution time.
    last = max([state['started']] + [c['ended'] for c in state['calls'].values()
               if c['settled'] and not c.get('skipped') and 'ended' in c])
    pending = any(not c['settled'] and not c.get('skipped') for c in state['calls'].values())
    return bool(state.get('breached') or state.get('cut_at') is not None or last >= state['deadline']
                or (pending and time.time() >= state['deadline']))


def remaining(state):
    return {name: dict(missions=None if stage['missions'] is None else stage['missions'] - sum(c['stage'] == name and not c.get('skipped') for c in state['calls'].values()),
        tokens=None if stage['tokens'] is None else stage['tokens'] - sum(c['charged'] for c in state['calls'].values() if c['stage'] == name))
        for name, stage in state['plan']['stages'].items()}


def summary(state):
    calls = state['calls']
    def counts(rows):
        known = [r['reported_tokens'] for r in rows if r.get('role') != 'orchestrator' and r.get('reported_tokens') is not None]
        return dict(missions=sum(not r.get('skipped', False) for r in rows), reservations=len(rows), settled=sum(r['settled'] for r in rows),
                    known_tokens=sum(known), unmeasured=sum(r.get('role') == 'orchestrator' or r.get('reported_tokens') is None for r in rows))
    parent = [r for r in calls.values() if r.get('role') == 'orchestrator']
    coverage = [dict(stage=s, reason='no reserved mission recorded', missing='execution and evidence for this stage')
                for s in ('code', 'tests', 'reading', 'proof', 'delivery') if not any(r['stage'] == s for r in calls.values())]
    measurable = bool(calls) and not parent and all(
        state['plan']['stages'][r['stage']]['tokens'] is not None and r['settled'] and r['used'] is not None
        for r in calls.values())
    compliance = ('exceeded' if state.get('breached') else 'children only' if measurable else 'not established')
    return dict(authorized_total=state['plan']['total'], implicit_missions=state['plan'].get('implicit_missions', False),
        call_reservation_default=token_default(state), allocation_default=state['plan'].get('allocation_default'),
        rebalances=state.get('rebalances', []), refusals=state.get('refusals', {}),
        launched_despite_refusal=[dict(call=n, **c) for n, c in calls.items() if c.get('refusal')],
        allocations=state['plan']['stages'], round_allocations=state['plan'].get('rounds', {}),
        remaining=remaining(state), proof_batches=state.get('proof_batches', {}), total=counts(list(calls.values())), missing_stage_records=coverage,
        stages={s: counts([r for r in calls.values() if r['stage'] == s]) for s in state['plan']['stages']},
        rounds={s: counts([r for r in calls.values() if r.get('round', '1') == s]) for s in sorted({r.get('round', '1') for r in calls.values()})},
        unknown_child_costs=[dict(call=name, status='coût inconnu', charged=c['charged'])
            for name, c in calls.items() if c['role'] != 'orchestrator' and c['settled'] and not c.get('skipped') and c['reported_tokens'] is None],
        orchestrator_tokens=dict(value=sum(r['reported_tokens'] for r in parent) if parent and all(r.get('reported_tokens') is not None for r in parent) else None, status='declared, not measured'),
        token_ceiling_compliance=compliance, breached=state.get('breached', False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    init = commands.add_parser('init')
    init.add_argument('plan', type=Path)
    init.add_argument('ledger', type=Path)
    init.add_argument('--person', required=True)
    init.add_argument('--request-words', type=Path, required=True)
    reserve = commands.add_parser('reserve')
    reserve.add_argument('ledger', type=Path)
    reserve.add_argument('stage')
    reserve.add_argument('call')
    reserve.add_argument('--tokens', type=int)
    block = commands.add_parser('reserve-batch', help='atomically reserve correction, verify x2, score x2 and partial delivery from raw registry')
    block.add_argument('ledger', type=Path)
    block.add_argument('registry', type=Path)
    block.add_argument('--prefix', required=True)
    block.add_argument('--limit', type=int, default=3, help='maximum priority rows, in registry order; default 3')
    block.add_argument('--tokens', type=int, help='token reservation per proof call; defaults to session mean or unmeasured 25000; null stages need no flag')
    block.add_argument('--delivery-tokens', type=int)
    block.add_argument('--max-brief-bytes', type=int, default=262144)
    block.add_argument('--round', default='1')
    regen = commands.add_parser('regenerate-batch', help='retire unsent prepared batch; preserve files and reserve replacement before judgments.py batch in new folders')
    regen.add_argument('ledger', type=Path)
    regen.add_argument('registry', type=Path)
    regen.add_argument('--prefix', required=True)
    regen.add_argument('--new-prefix', required=True)
    regen.add_argument('--reason', required=True)
    regen.add_argument('--not-launched', action='store_true', help='attest that NONE of the old jobs was sent; otherwise collect and pay it')
    for flag in ('limit', 'max-brief-bytes'):
        regen.add_argument('--' + flag, type=int, default=3 if flag == 'limit' else 262144)
    regen.add_argument('--tokens', type=int)
    regen.add_argument('--delivery-tokens', type=int)
    regen.add_argument('--round', default='1')
    launched = commands.add_parser('record-launched', help='record actual work sent despite a recorded reservation refusal; never authorizes sending')
    launched.add_argument('ledger', type=Path)
    launched.add_argument('refusal')
    launched.add_argument('--reason', required=True)
    launched.add_argument('--call', help='actual call ID, required for a refused wave/batch')
    launched.add_argument('--stage', help='actual stage, e.g. delivery for a refused batch')
    launched.add_argument('--tokens', type=int, help='charge if missing from the refusal; usage is later settled')
    rebalance = commands.add_parser('rebalance', help='redistribute within the total, logging the reason; no person quote')
    rebalance.add_argument('ledger', type=Path)
    rebalance.add_argument('plan', type=Path)
    rebalance.add_argument('--reason', required=True)
    wave = commands.add_parser('reserve-wave', help='reserve a finite discovery wave only after proof and settled child costs')
    wave.add_argument('ledger', type=Path)
    wave.add_argument('stage')
    wave.add_argument('--prefix', required=True)
    wave.add_argument('--missions', type=int, required=True)
    wave.add_argument('--tokens', type=int)
    wave.add_argument('--round', default='1')
    settle = commands.add_parser('settle')
    settle.add_argument('ledger', type=Path)
    settle.add_argument('call')
    settle.add_argument('--used', type=int)
    settle.add_argument('--reported-tokens', type=int, help='measured child notification; orchestrator values are declared, not measured')
    reserve.add_argument('--round', default='1')
    reserve.add_argument('--role', choices=('agent', 'orchestrator'), default='agent')
    amend = commands.add_parser('amend', help='explicit total or deadline extension requires person words; internal changes only a reason')
    amend.add_argument('ledger', type=Path)
    amend.add_argument('plan', type=Path)
    amend.add_argument('--decision', type=Path)
    amend.add_argument('--reason')
    amend.add_argument('--redirection', type=Path)
    route = commands.add_parser('code-route', help='record the shared code route once, included in batch briefs')
    route.add_argument('ledger', type=Path)
    route.add_argument('route', type=Path)
    report = commands.add_parser('summary')
    report.add_argument('ledger', type=Path)
    for command in (init, reserve, block, regen, launched, rebalance, wave, settle, amend, route, report):
        command.add_argument('--work', type=Path, default=Path.cwd(), help='confine all IO to this workspace (default: current directory)')
    args = parser.parse_args()
    try:
        if args.action == 'summary':
            print(json.dumps(summary(Workspace(args.work).json(args.ledger))))
        else:
            mutate(args)
            if args.action in ('init', 'reserve-batch', 'regenerate-batch', 'rebalance', 'amend', 'record-launched', 'reserve-wave'):
                print(json.dumps(summary(Workspace(args.work).json(args.ledger))))
            else: print('Budget recorded')
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, 'REFUSED: ' + (str(error) if isinstance(error, Refusal) else 'invalid budget input') + '\n')


if __name__ == '__main__':
    main()
