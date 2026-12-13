"""Project card helpers for Qcodex job and result views."""


def add_job(view, card):
    """Append a navigation option for *card* to *view*. Returns updated view."""
    if not card:
        return view
    if 'options' not in view:
        view['options'] = []
    if 'title' not in view:
        view['title'] = 'Jobs'
    project = card.get('project', '')
    state = card.get('state', '')
    cc = card.get('cc', 0)
    run = card.get('run', '')
    label = f"{project} {state} {cc} CC"
    detail = f"{project} {state} {cc} CC run={run}"
    view['options'].append({
        'label': label,
        'detail': detail,
        'action': {'op': 'result', 'args': card['run']},
    })
    return view


def add_result(view):
    """Prepend a summary evidence line to *view* body. Returns updated view."""
    card = view.get('evidence')
    if not card:
        return view
    tests = card.get('tests', 0)
    rejected = card.get('rejected', 0)
    branches = card.get('branches', [])
    branch_str = ', '.join(branches) if branches else ''
    line = f"{tests} tests, {rejected} rejected"
    if branch_str:
        line += f", {branch_str}"
    body = view.get('body', '')
    if body:
        view['body'] = line + '\n' + body
    else:
        view['body'] = line
    return view
