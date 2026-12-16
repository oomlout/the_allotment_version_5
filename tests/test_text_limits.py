from copy import deepcopy
import json
import pytest
from allotment.translations import catalog,validate,preparation_text,platform_fields
from allotment.platform_text import import_pack,view,save
from allotment.lifecycle import publish_local
from allotment.sowing import enqueue
from test_translations import prepared
from test_platform_text import edit_form
from test_sow_review import store,NS,USER


def test_all_translation_destinations_fit_and_revalidate(store,monkeypatch):
    choices=catalog(store)
    post,run,pack=prepared(store,monkeypatch,tuple(choices))
    source='Original 🌱 '*1200
    run['source']['text']=pack['source']['text']=source
    for key,value in pack['posts'].items():
        unit = 'body 🌱 '
        repeats = choices[key]['max_chars'] // len(unit) + 1
        value['message']=source if key=='twitter' else key+' '+unit*repeats
    result=validate(pack,run)
    for key,value in result['posts'].items():
        assert len(preparation_text(key,value))==choices[key]['max_chars']
    assert result['source']['text']==source
    assert validate(deepcopy(result),run)==result
    import_pack(store,NS,USER,post['id'],json.dumps({**result,'source':{'text':post['text']}}))
    entries=view(store,NS,USER,post['id'])['entries']
    save(store,NS,USER,post['id'],edit_form(post,entries))
    assert view(store,NS,USER,post['id'])['entries']==entries


@pytest.mark.parametrize('title',['A title','T'*12000])
def test_medium_combined_budget_is_idempotent(store,monkeypatch,title):
    _,run,pack=prepared(store,monkeypatch,('medium',))
    pack['posts']['medium'].update(title=title,message='This post was drafted with AI assistance.\n\n'+'Body '*2500)
    result=validate(pack,run)
    value=result['posts']['medium']
    assert len(preparation_text('medium',value))==10000
    assert value['title'] and value['message']
    assert validate(deepcopy(result),run)==result


def test_truncation_collisions_do_not_fail_a_run(store,monkeypatch):
    _,run,pack=prepared(store,monkeypatch,('bluesky','threads'))
    for key,value in pack['posts'].items():
        run['catalog'][key]['max_chars']=5
        value['message']='Hello '+key
    result=validate(pack,run)
    assert {v['message'] for v in result['posts'].values()}=={'Hello'}
    assert validate(deepcopy(result),run)==result


def test_sow_bounds_every_payload_before_approval_and_keeps_source(store,monkeypatch):
    choices=catalog(store);source=('Source 🌱 '*1500).rstrip()
    post=store.save_draft(NS,USER,source);publish_local(store,NS,USER,post['id'])
    checked={}
    def gate(*args):checked[args[3]['id']]=args[-1]['text']
    monkeypatch.setattr('allotment.preparation_approval.require_approval',gate)
    job=enqueue(store,NS,USER,post['id'],list(choices))
    for key,recipe in choices.items():
        assert checked[key]==job['destination_posts'][key]['text']==source[:recipe['max_chars']]
    assert job['post']['text']==job['destination_posts']['static']['text']==source
    assert store.published(NS,USER,post['id'])['text']==source


def test_short_and_exact_text_are_unchanged():
    for n in (299,300):
        assert platform_fields('bluesky',None,'🌱'*n,300)=={'title':None,'message':'🌱'*n}


def test_reddit_fits_only_the_headline_and_preserves_the_body():
    from allotment.reddit_fields import headline
    body = 'First line\n\nSecond paragraph with a URL https://example.com/'
    assert headline({'text': body}) == 'First line'
    fields = platform_fields('reddit', 'A\n' + '🌱' * 150, body, 40000)
    assert fields == {'title': 'A ' + '🌱' * 149, 'message': body}
    assert headline({'text': body, 'translation': fields}) == fields['title']
    with pytest.raises(ValueError, match='Add text for Reddit'):
        headline({'text': ''})


def test_reddit_headline_copy_failure_restores_the_full_payload(monkeypatch):
    from types import SimpleNamespace
    from allotment import reddit_fields
    post = {'text': 'Headline\nMore detail'}
    session = SimpleNamespace(recipe={'id':'reddit'}, post=post, account_checked=True, target_checked=True)
    def fail_copy(session, select_all):
        assert session.post['text'] == 'Headline'
        raise ValueError('copy failed')
    monkeypatch.setattr(reddit_fields, '_verify', fail_copy)
    with pytest.raises(ValueError, match='copy failed'):
        reddit_fields.verify_text(session, field='headline')
    assert session.post is post


def test_reddit_uses_plain_external_attribution_and_verifies_the_whole_body():
    from types import SimpleNamespace
    from allotment import reddit_fields

    body = 'Thanks to @gadgetoid.com and @maker@mastodon.social.\nContact hi@example.com or see https://example.com/@maker.social.'
    expected = 'Thanks to gadgetoid.com and maker@mastodon.social.\nContact hi@example.com or see https://example.com/@maker.social.'
    post = {'text': body}
    pasted = []
    session = SimpleNamespace(
        recipe={'id': 'reddit'}, post=post, account_checked=True, target_checked=True, focused=True,
        paste_text=lambda text: pasted.append(text), capture_text=lambda name: expected,
    )
    reddit_fields.text(session, field='body')
    assert pasted == [expected]
    reddit_fields.verify_text(session, field='body')
    assert session.text_checked and session.post is post
    session.capture_text = lambda name: expected.replace('gadgetoid.com', 'u/gadgetoid.com')
    with pytest.raises(ValueError, match='does not contain exactly'):
        reddit_fields.verify_text(session, field='body')
