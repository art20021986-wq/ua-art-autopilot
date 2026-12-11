"""Minimal, read-only PythonAnywhere API transport: list always_on tasks only."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'


class TransportError(RuntimeError):
    pass


class API:
    def __init__(self, token):
        if not token:
            raise TransportError('TOKEN_UNAVAILABLE')
        self.token = token

    def request(self, method, endpoint, allowed=(200,)):
        headers = {'Authorization': 'Token ' + self.token}
        for attempt in range(3):
            request = urllib.request.Request(BASE + endpoint, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=40) as response:
                    status, body = response.status, response.read(4 * 1024 * 1024 + 1)
            except urllib.error.HTTPError as error:
                status, body = error.code, error.read(4096)
            except (urllib.error.URLError, TimeoutError) as error:
                if method != 'GET' or attempt == 2:
                    raise TransportError('NETWORK_' + type(error).__name__) from error
                time.sleep(2 ** attempt)
                continue
            if len(body) > 4 * 1024 * 1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if method != 'GET' or status not in (500, 502, 503, 504) or attempt == 2:
                raise TransportError('HTTP_' + str(status))
            time.sleep(2 ** attempt)

    def json(self, method, endpoint, allowed=(200,)):
        _, body = self.request(method, endpoint, allowed)
        return json.loads(body or b'{}')
