from typing import Literal
from dataclasses import dataclass


# default variables
CNT_PINGS = 2
CNT_CURLS = 1
TIMEOUT_S = 10 # cancel request that takes to long to response
SLEEP_S = 20 # sleep time between requests


@dataclass
class Request:
    host: str
    cnt_pings: int = CNT_PINGS
    cnt_curls: int = CNT_CURLS
    timeout_s: int = TIMEOUT_S
    sleep_s: int = SLEEP_S
    method: Literal['curl','ping'] | None = None
    prev_time: int = 0  # previous run time
    running: bool = False

    @classmethod
    def curl(cls, *args, **kwgs):
        kwgs['method'] = 'curl'
        return cls(*args, **kwgs)
    
    @classmethod
    def ping(cls,  *args, **kwgs):
        kwgs['method'] = 'ping'
        return cls(*args, **kwgs)
    
    def __hash__(self):
        # The built-in hash() is used on the tuple (which is immutable)
        return hash((self.host, self.method))
    
    def host_len(self):
        return len(self.host)
    
DNS_SERVERS = [
    '8.8.8.8',
    '172.20.10.1',
]

REQUESTS = [
    Request.curl("google.com", sleep_s = 45),
    Request.curl("yandex.ru"),
    Request.curl("mail.ru",),
    Request.curl("github.com"),
    Request.curl("stackoverflow.com"),
    Request.curl("habr.com/ru/feed"),
    Request.curl("https://www.youtube.com/"),
    Request.curl("https://outline.mlrnd.ru/"),    
    Request.ping("127.0.0.1"), # loopback address    
]
