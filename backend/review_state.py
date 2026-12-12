def effective(t):
    return t.get('revised_review') or t.get('review',{})

def unresolved(t):
    return t.get('disagreement') and not t.get('disagreement_resolved')

def pending(t):
    return bool(effective(t).get('flag') or unresolved(t))

def author(p, review):
    return review.get('reviewer_id') or p.get('legacy_reviewer') or p['reviewer_id']
