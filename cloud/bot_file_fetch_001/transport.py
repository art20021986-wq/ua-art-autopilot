"""Read-only PythonAnywhere Files-API transport for BOTSRC-FILES: GET a source file directly, no always-on task."""
import hashlib
import json
from pathlib import PurePosixPath
import re
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
HOME = '/home/Carix/'
ALLOWED = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:py|txt)')  # source files only


class TransportError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


class API:
    def __init__(self, token):
        if not token:
            raise TransportError('TOKEN_UNAVAILABLE')
        self.token = token

    def request(self, method, endpoint, allowed=(200,)):
        headers = {'Authorization': 'Token ' + self.token}
        for attempt in range(3):
            req = urllib.request.Request(BASE + endpoint, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=40) as response:
                    status, body = response.status, response.read(12 * 1024 * 1024 + 1)
            except urllib.error.HTTPError as error:
                status, body = error.code, error.read(4096)
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt == 2:
                    raise TransportError('NETWORK_' + type(error).__name__) from error
                time.sleep(2 ** attempt)
                continue
            if len(body) > 12 * 1024 * 1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if status not in (500, 502, 503, 504) or attempt == 2:
                raise TransportError('HTTP_' + str(status))
            time.sleep(2 ** attempt)

    def read_home(self, name, missing=True):
        """Read /home/Carix/<name> (read-only GET). Returns bytes, or None if missing. Scope: source files only."""
        if not ALLOWED.fullmatch(name) or '..' in PurePosixPath(name).parts:
            raise TransportError('PATH_SCOPE:' + name)
        path = HOME + name
        status, content = self.request('GET', 'files/path' + urllib.parse.quote(path, safe='/'), allowed=(200, 404))
        if status == 404:
            if missing:
                return None
            raise TransportError('FILE_MISSING:' + name)
        return content


def json_loads(data):
    return json.loads(data or b'{}')
