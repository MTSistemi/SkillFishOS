"""What comes first when something is searched in the Hub.

The window and the web page both use it, so the same words give the same list.
"""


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


def score(rating, votes):
    """A rating that one enthusiastic vote cannot bring to the top: as if ten people had
    already said 3.5."""
    votes = votes or 0
    return ((rating or 0) * votes + 35.0) / (votes + 10) if votes else 0.0
