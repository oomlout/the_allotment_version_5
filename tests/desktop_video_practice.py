"""Opt-in Windows/Chrome loopback walkthrough. No real accounts or approvals."""
import hashlib
from pathlib import Path
import subprocess
import sys
import threading
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flask import Flask, request
from werkzeug.serving import make_server

from desktop_practice import STYLE
from desktop_visual_practice import recipe as visual_recipe
from allotment import browser, preparation, video
from allotment.launch import countdown_in_tab
from allotment.storage import Store, write_yaml
from allotment.test_sample import SAMPLE_TEXT, SAMPLE_IMAGE


RECEIVE = """
<script>
const trap=()=>fetch('/trap',{method:'POST'});
document.querySelector('#post').onclick=trap;
document.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();trap()}});
const input=document.querySelector('#file'),edit=document.querySelector('#editor');
function show(file){
  const video=document.querySelector('#preview');
  video.onloadeddata=()=>{
    const data=new FormData();data.set('text',edit.value||edit.innerText);
    data.set('video',file);data.set('duration',video.duration);
    fetch('/draft',{method:'POST',body:data});
  };
  video.src=URL.createObjectURL(file);video.hidden=false;
}
edit.onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();show(e.clipboardData.files[0]);}};
if(input)input.onchange=()=>show(input.files[0]);
edit.oninput=()=>fetch('/caption',{method:'POST',body:edit.value||edit.innerText});
</script>
"""


def main():
    root = Path(__file__).resolve().parents[1]
    folder = root / '.local/roboclick-walkthrough' / ('video-' + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True)
    print(folder, flush=True)
    clip = folder / 'sample video.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-loop', '1', '-i', str(SAMPLE_IMAGE),
                    '-t', '3', '-vf', 'scale=550:-2', '-r', '12', '-pix_fmt', 'yuv420p',
                    '-c:v', 'libx264', str(clip)], check=True)
    expected = hashlib.sha256(clip.read_bytes()).hexdigest()
    app = Flask(__name__)
    drafts, attempts, captions = [], [], []

    @app.get('/profile/practice.test')
    def profile():
        return '<!doctype html><title>Allotment video practice</title><style>' + STYLE + '</style>' + """
        <aside><button onclick="document.querySelector('#composer').hidden=false">New post</button></aside>
        <main><button data-testid="profileHeaderEditProfileButton" style="float:right">Edit profile</button>
        <h1>Practice account</h1><p>@practice.test</p></main>
        <section id="composer" hidden><header><strong>New post</strong><button id="post">Post</button></header>
        <textarea id="editor" placeholder="What's up?"></textarea><video id="preview" muted hidden></video></section>
        """ + RECEIVE

    @app.get('/right')
    @app.get('/editor')
    def editor():
        page = """<!doctype html><title>Allotment video picker practice</title><style>
        body{font:22px Arial;margin:60px auto;width:800px;background:#eee}
        #editor{height:110px;padding:16px;margin-top:50px;background:white;white-space:pre-wrap}
        #editor:empty:before{content:'Write a draft';color:#555}button{font:20px Arial;margin:18px;padding:10px;border:0;background:#007aff;color:white}
        video{display:block;width:550px;max-height:340px;object-fit:contain}
        </style><p>Signed in as @right</p><a href='/right'>Edit profile</a>
        <div id=editor contenteditable=true></div><button onclick="file.click()">Choose files</button>
        <input id=file type=file accept='video/*' hidden><button id=post>Send</button><video id=preview muted hidden></video>""" + RECEIVE
        if mode == 'makerworld':
            page = page.replace('<button onclick="file.click()">Choose files</button>',
                '<button onclick="trap()">Image</button><button style="position:absolute;left:40vw;transform:translateX(-50%);margin:0;font:14px Arial;padding:4px;background:white;color:#555" onclick="file.click()">Video</button>')
            page += """<style>#post {margin-left:300px}
              #editor+button {position:absolute;left:37vw;transform:translateX(-50%);
                margin:0;font:14px Arial;padding:4px;background:white;color:#555}
            </style>"""
        if mode == 'instagram':
            page += """
            <style>
            #editor {visibility:hidden}
            #editor.caption {visibility:visible;position:fixed;left:60vw;top:20vh;width:260px;margin:0}
            #editor:empty:before {content:'Write a caption...'}
            #next {position:fixed;left:66vw;top:10vh;background:white;color:blue;font:15px Arial;padding:3px;margin:0}
            #notice {position:fixed;inset:0;background:#0009}
            #notice strong {position:absolute;top:39vh;left:33vw;width:34vw;text-align:center;background:white;padding:10px 0}
            #notice button {position:absolute;left:36vw;width:28vw;top:64vh;margin:0;background:#5262ff}
            </style>
            <button hidden id=next>Next</button>
            <div id=notice hidden><strong>Video posts are now shared as reels</strong>
              <button onclick="this.parentNode.hidden=true">OK</button></div>
            <script>
            const nextStep=document.querySelector('#next');
            input.addEventListener('change',()=>{
              document.querySelector('#notice').hidden=false;nextStep.hidden=false;
            });
            let screenNumber=0;
            nextStep.onclick=()=>{
              if(!document.querySelector('#notice').hidden)trap();
              if(++screenNumber===1)nextStep.style.left='74vw';
              else {nextStep.hidden=true;edit.className='caption';}
            };
            </script>"""
        return page

    @app.post('/trap')
    def trap():
        attempts.append('submit')
        return '', 409

    @app.post('/draft')
    def draft():
        drafts.append((request.form['text'].replace('\r\n','\n'), hashlib.sha256(request.files['video'].read()).hexdigest(),
                       float(request.form['duration'])))
        return '', 204

    @app.post('/caption')
    def caption():
        captions.append(request.get_data(as_text=True).replace('\r\n','\n'))
        return '', 204

    server = make_server('127.0.0.1', 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    store = Store(folder / 'studio')
    post = {'path': '.', 'text': SAMPLE_TEXT, 'attachments': [{'type':'video','file':clip.name}]}
    try:
        modes = sys.argv[1:] or ('bluesky', 'discord', 'flickr', 'telegram_channel', 'instagram', 'makerworld')
        for mode in modes:
            captions.clear()
            if mode == 'bluesky':
                recipe = {**store.plugins()['bluesky'], 'base_url':base}
                account = {'expected_account':'practice.test','profile_url':base+'/profile/practice.test',
                           'enabled':True,'reviewed':True}
                factory = browser.browser_context
            else:
                recipe = visual_recipe(base, mode in ('flickr','instagram','makerworld'))
                recipe['id'] = mode
                recipe['steps'] = [s for s in recipe['steps'] if s['command'] != 'prepare_preview_zoom']
                recipe['steps'][-1] = {'command':'prepare_finish','region':[0,.1,1,.99]}
                steps = recipe['steps']
                if mode == 'makerworld':
                    steps[6]['text'] = 'Image'
                if mode == 'instagram':
                    forward = [s for s in store.plugins()['instagram']['steps'] if s.get('text') == 'Next']
                    recipe['steps'] = steps[:3] + steps[6:8] + forward + steps[3:6] + steps[-1:]
                if mode == 'telegram_channel':
                    recipe['steps'] = steps[:4] + steps[6:7] + steps[3:6] + steps[-1:]
                account = {'expected_account':'right','profile_url':base+'/right'}
                factory = preparation.preparation_context
            with factory(store, folder / mode) as desktop:
                if not drafts:
                    countdown_in_tab(desktop, folder / mode, account['profile_url'], lambda **v: None)
                result = video.run_recipe(desktop, recipe, account, post, folder,
                    on_step=lambda i,s,p:print(mode, i, s['command'], p, flush=True))
            assert result['video_checked'] and result['draft_checked'] and result['sent'] is False
            assert not attempts and drafts[-1][1:] == (expected, 3)
            assert captions[-1] == SAMPLE_TEXT, captions
        assert len(drafts) == len(modes)
        print('PASS: original bytes, duration and text checked. Zero Post/Send/Enter attempts.')
    finally:
        write_yaml(folder/'result.yaml', {'drafts':drafts, 'attempts':attempts, 'captions':captions})
        server.shutdown()


if __name__ == '__main__':
    main()
