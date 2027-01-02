"""What comes first when something is searched in the Hub.

The window and the web page both use it, so the same words give the same list.
"""
import difflib


def relevance(words, name, pkgid, summary, keywords=""):
    """How well an app answers: 0 is the best, None when it is not an answer.

    Every word has to be there, in any order: "image editor" finds an "Editor of
    images and photos". The keywords are the ones its author gave it: GIMP never says
    "editor" in its name."""
    asked = " ".join((words or "").lower().split())
    name, pkgid = (name or "").lower(), (pkgid or "").lower()
    summary = "%s %s" % ((summary or "").lower(), (keywords or "").lower())
    each = asked.split()
    if not each or not all(w in name or w in pkgid or w in summary for w in each):
        return None
    last = pkgid.split("/")[1] if pkgid.startswith("app/") and pkgid.count("/") > 1 else pkgid
    if asked in (name, last, last.rsplit(".", 1)[-1]):
        return 0
    if name.startswith(asked):
        return 1
    if len(each) > 1:                       # a description, not a name: the best known first
        return 2
    if all(any(part.startswith(w) for part in name.replace("-", " ").split()) for w in each):
        return 2
    if asked in name:
        return 3
    return 4 if asked in pkgid else 5


def best(words, apps, fields):
    """(the apps that answer, the best first; whether they are only the closest ones).

    fields(app) gives name, pkgid, summary, keywords and votes. When nothing answers by
    its name, the names spelled almost like that come first: "stema" is Steam. When
    nothing answers at all, the apps with some of the words."""
    rows = [(app, *fields(app)) for app in apps]
    hits = []
    for app, name, pkgid, summary, keywords, votes in rows:
        rank = relevance(words, name, pkgid, summary, keywords)
        if rank is not None:
            hits.append((rank, -(votes or 0), (name or "").lower(), app))
    hits.sort(key=lambda h: h[:3])
    found = [h[3] for h in hits]
    if hits and hits[0][0] <= 2:
        return found, False
    near = _spelled_like(words, rows)
    if hits:
        there = {id(app) for app in near}
        return near + [app for app in found if id(app) not in there], False
    there = {id(app) for app in near}
    near += [app for app in _some_of(words, rows) if id(app) not in there]
    return near, bool(near)


def _spelled_like(words, rows, most=12):
    asked = " ".join((words or "").lower().split())
    if len(asked) < 4:                      # with three letters everything is alike
        return []
    # more words have more room for a likeness by chance
    least = 0.85 if " " in asked else 0.75
    same, found = difflib.SequenceMatcher(b=asked, autojunk=False), []
    for app, name, pkgid, _summary, _keywords, votes in rows:
        name = (name or "").lower()
        like = 0
        for text in {name, *name.split()} if " " not in asked else {name}:
            same.set_seq1(text)
            if min(same.real_quick_ratio(), same.quick_ratio()) >= least:
                like = max(like, same.ratio())
        if like >= least:
            # the better known of two that are almost as alike is the one that was meant
            found.append((-like - min(votes or 0, 500) / 2500, name, app))
    return [f[2] for f in sorted(found, key=lambda f: f[:2])[:most]]


def _some_of(words, rows, most=40):
    """The apps with some of the words. The word that few have says more: in "retro
    games" it is "retro"."""
    points = {}
    for word in set((words or "").lower().split()):
        ranks = [(i, relevance(word, *row[1:5])) for i, row in enumerate(rows)] if len(word) > 2 else []
        ranks = [(i, rank) for i, rank in ranks if rank is not None]
        for i, rank in ranks:
            weight, first = points.get(i, (0, 9))
            points[i] = (weight + 1 / len(ranks), min(first, rank))
    order = sorted(points, key=lambda i: (-points[i][0], points[i][1], -(rows[i][5] or 0), (rows[i][1] or "").lower()))
    return [rows[i][0] for i in order[:most]]


def score(rating, votes):
    """A rating that one enthusiastic vote cannot bring to the top: as if ten people had
    already said 3.5."""
    votes = votes or 0
    return ((rating or 0) * votes + 35.0) / (votes + 10) if votes else 0.0
