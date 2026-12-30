"""Read mod documentation as inert text, using the catalog or local readme files."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import urllib.parse
import urllib.request
import uuid

LIMIT = 1024 * 1024
executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='imm-readme')
jobs = {}


def local_file(folder):
    candidates = []
    for file in folder.glob('*'):
        if (file.is_file() and not file.is_symlink() and
                file.resolve().parent == folder.resolve() and
                file.name.lower().startswith('readme') and file.suffix.lower() in ('.md', '.txt', '.markdown')):
            candidates.append(file)
    return min(candidates, key=lambda p: (p.stem.lower() != 'readme', len(p.name), p.name.lower()), default=None)


def raw_url(address):
    url = urllib.parse.urlsplit(address or '')
    if url.scheme != 'https' or url.netloc.lower() not in ('github.com', 'raw.githubusercontent.com'):
        raise ValueError('Only GitHub readme URLs are supported.')
    path = url.path
    if url.netloc.lower() == 'github.com':
        match = re.fullmatch(r'/([^/]+/[^/]+)/(?:blob|tree|raw)/(.+)', path)
        if not match:
            raise ValueError('The readme needs a GitHub file URL.')
        path = '/' + match[1] + '/' + match[2]
    if len(path.strip('/').split('/')) < 4:
        raise ValueError('The readme needs a GitHub file URL.')
    return urllib.parse.urlunsplit(('https', 'raw.githubusercontent.com', path, '', ''))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Readme redirects are unsupported.')


def decode(content):
    if len(content) > LIMIT:
        raise ValueError('Readme exceeds 1 MB.')
    if content.startswith((b'\xff\xfe', b'\xfe\xff')):
        return content.decode('utf-16')
    if b'\x00' in content:
        raise ValueError('Readme is not a text document.')
    try:
        return content.decode('utf-8-sig')
    except UnicodeDecodeError:
        return content.decode('cp1252', errors='replace')


def read(folder, address):
    file = local_file(folder) if folder else None
    if file:
        with file.open('rb') as stream:
            return dict(text=decode(stream.read(LIMIT + 1)), source=file.name)
    url = raw_url(address)
    request = urllib.request.Request(url, headers={'Accept': 'text/plain', 'User-Agent': 'Louxav-IMM'})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=12) as response:
        if response.headers.get_content_type() in ('text/html', 'application/xhtml+xml'):
            raise ValueError('The readme URL returned a web page instead of raw text.')
        return dict(text=decode(response.read(LIMIT + 1)), source=url)


def start(folder, address):
    for key in list(jobs):
        if jobs[key].done():
            del jobs[key]
    if len(jobs) >= 2:
        raise ValueError('Readme downloads are busy. Try again in a moment.')
    key = uuid.uuid4().hex
    jobs[key] = executor.submit(read, folder, address)
    return key


def status(key):
    job = jobs.get(key)
    if job is None:
        raise ValueError('Readme request expired. Open it again.')
    if not job.done():
        return None
    del jobs[key]
    return job.result()

window_request = None


def start_window(folder, address, name):
    global window_request
    if window_request is not None:
        raise ValueError('Close the previous readme window first.')
    key = start(folder, address)
    window_request = dict(id=key, name=str(name or 'Readme')[:300])
    return key


def window_info():
    if window_request is None:
        raise ValueError('No readme is selected.')
    return window_request.copy()


def end_window(key):
    global window_request
    if window_request is not None and window_request['id'] == key:
        window_request = None
        job = jobs.get(key)
        if job is not None and (job.done() or job.cancel()):
            jobs.pop(key, None)
