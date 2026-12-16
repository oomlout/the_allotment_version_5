"""Use the normal guarded text and copy-back actions for Reddit's two editors."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import re

from .preparation import PreparationSession

_text = PreparationSession.text
_verify = PreparationSession.verify_text

# A federated or dotted @handle is not a Reddit user reference. Reddit's
# rich editor may convert it to u/… while pasting. Use plain attribution.
_EXTERNAL_HANDLE = re.compile(r"(?<![\w/@.:?=&%#-])@([\w-]+(?:[.@][\w-]+)+)")


def single_line_title(source):
    # Reddit strips line breaks from its title and measures the input in UTF-16 units.
    line = ' '.join(source.split())
    return line.encode('utf-16-le')[:600].decode('utf-16-le', errors='ignore').rstrip()


def headline(post):
    supplied = ((post.get('translation') or {}).get('title') or '').strip()
    lines = post['text'].strip().splitlines()
    if not lines:
        raise ValueError('Add text for Reddit in Platform text before preparing this post.')
    return single_line_title(supplied or lines[0])


@contextmanager
def reddit_field(session, field):
    if field not in ('body', 'headline') or session.recipe.get('id') != 'reddit':
        raise ValueError('This field belongs to the Reddit draft editor.')
    if not session.account_checked or not session.target_checked:
        raise ValueError('Check the Reddit account and subreddit before editing the draft.')
    post = session.post
    value = headline(post) if field == 'headline' else post['text']
    session.post = {**post, 'text': _EXTERNAL_HANDLE.sub(r'\1', value)}
    try:
        yield
    finally:
        session.post = post


def text(self, *, field=None):
    if field is None:
        return _text(self)
    with reddit_field(self, field):
        return _text(self)


def verify_text(self, select_all=1, *, field=None):
    if field is None:
        return _verify(self, select_all)
    with reddit_field(self, field):
        _verify(self, select_all)
    # Finish requires a separate copy-back of the full post body.
    if field == 'headline':
        self.text_checked = False


def bind(recipe):
    PreparationSession.text = text
    PreparationSession.verify_text = verify_text
    return {**recipe, 'headline_runtime': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
