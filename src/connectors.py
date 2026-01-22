
import re
import asyncio
import time

from dataclasses import dataclass
from datetime import datetime
import platform
import subprocess
from src.utils import REQUESTS, DNS_SERVERS, Request


@dataclass
class HostResponse:
    host: str
    request_type: str # ping/curl
    return_code: int  # subprocess return code, 0 if all ok.
    http_code: int  # http response code
    latency: int  # ms
    stdout: str
    stderr: str
    request_time: str
    cnt_pings: int = 1
    wifi_name: str = "Unknown"
    dns_resp: dict = None
    
    def __post_init__(self):     
        if self.request_type == 'curl':
            self.clean_curl_response()
                   
        self.wifi_name = self.get_wifi_name()

    def clean_curl_response(self):
        # clean http codes error messages
        if self.http_code == 200:
            self.return_code = 0
            if self.latency<1000:
                self.stderr = ""
        else:
            self.return_code = 1

        if self.http_code == 429:
            self.stderr = "Too many requests"
        elif self.http_code == 500:
            self.stderr = "Internal Server Error"
        elif self.http_code == 502:
            self.stderr = "Bad Gateway"            
        elif self.http_code == 504:
            self.stderr = "Gateway Timeout"
            
        # extract curl error
        match = re.search("curl: [(0-9)]* .*", self.stderr)
        if match:
            self.stderr = match.group(0)

    @staticmethod
    def get_wifi_name() -> str:
        network_name = "Unknown"
        if 'macOS' in platform.platform():
            script = "networksetup listpreferredwirelessnetworks en0 | awk 'NR==2 {sub(/^[ \t]+/, \"\"); print}'"        
            
            try:
                proc = subprocess.run(script,  shell=True, capture_output=True)
                network_name = proc.stdout.decode().strip()
            except Exception as e:
                print(e)
        
        return network_name

    def is_error(self):
        return self.return_code != 0
    
    def get_dns_info(self):
        if self.dns_resp:
            dns_info = f"{self.dns_resp}"
        else:
            dns_info = None
        return dns_info    
    
    def get_err_message(self):
        if self.request_type == 'curl':

            return f"http_code: {self.http_code}, error: {self.stderr}"
        else:
            return f"{self.stderr}"            


@dataclass
class ProcResult:
    stderr: str
    stdout: str
    return_code: int
    time_ms: int

    
def is_ip(host: str) -> bool:
    if re.search("[0-9]{1,3}[.][0-9]{1,3}[.][0-9]{1,3}[.][0-9]{1,3}",host):
        return True
    else:
        return False


async def run_proc(args: list, timeout_s: int) -> ProcResult:
    try:
        async with asyncio.timeout(timeout_s):
            start_time = time.perf_counter()
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()
            time_ms = (time.perf_counter() - start_time) * 1000

        stdout = stdout.decode().strip()
        stderr = stderr.decode().strip()        
        return_code = proc.returncode
    except asyncio.TimeoutError:
        stdout = ""
        stderr = f"Timeout >={timeout_s} seconds"
        time_ms = timeout_s * 1000
        return_code = 1
    except Exception as e:        
        raise e
    
    result = ProcResult(stdout = stdout, stderr=stderr, return_code=return_code, time_ms=time_ms)
    return result
    

async def ping_host(host, cnt_pings: int, timeout_s: int):
    """
    Pings a given host (website or IP address) and returns the result.

    Args:
        host (str): The host to ping.
    """
    # Determine the correct ping command parameters based on the OS
    
    request_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
        
    if platform.system() == "Windows":
        command = ["ping", "-n", str(cnt_pings), host]  # -n for Windows, 4 packets
    else:
        command = ["ping", "-t", str(timeout_s),  "-c", str(cnt_pings),host]  # -c for Linux/macOS, 4 packets
    
    result = await run_proc(command, timeout_s)

    match = re.search("packets received, ([0-9.]*)% packet loss", result.stdout)
    loss = float(match.group(1))
    if loss>=50:
        return_code = 1
        stderr = f"ping result in {loss}% packet loss"
    else:
        return_code = 0
        stderr = ""

    match = re.search("min/avg/max/stddev = [0-9.]*/([0-9.]*)/", result.stdout)
    try:
        latency = float(match.group(1))
    except: 
        latency = result.time_ms / cnt_pings

    ping_res = HostResponse(
        host = host,
        request_type='ping',
        return_code=return_code,
        http_code=-1,
        stdout=result.stdout,
        stderr=stderr,
        latency=latency,
        request_time=request_time,
        cnt_pings=cnt_pings
    )
    
    return ping_res
     
    
async def curl_host(host: str, cnt_pings: int, timeout_s: int) -> HostResponse:
    """Pings a single host and returns its latency and status.

    curl params:
    -L - follows redirect
    -o /dev/null - redirect request body to None

    ## curl times
    https://stackoverflow.com/questions/17638026/calculating-server-processing-time-with-curl
    """


    request_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    
    script = r"curl -L -o /dev/null -w '%{response_code}\n%{time_connect}\n' " + host
    args = script.split()
    latency_ms = []
    
    for _ in range(cnt_pings):      
        # script returns 'response_code' and 'time_connected'
        result = await run_proc(args, timeout_s)

        return_code = result.return_code
        try:
            vars = re.findall("[0-9.]+", result.stdout)
            http_code = int(vars[0])
            latency = float(vars[1]) * 1000
            
            if http_code != 200:
                return_code = 1

            if latency == 0:
                # 'time_connect' was zero
                latency = result.time_ms        
        except:
            http_code = -1
            return_code = 1
            latency = result.time_ms
        
        if return_code != 1:
            latency_ms = [latency]
            break
        
        latency_ms.append(latency)
        
    try:
        av_lat = sum(latency_ms) / len(latency_ms)  # ms, average latency
    except Exception as e:
        raise e
        

    curl_res = HostResponse(
        host = host,
        request_type='curl',
        return_code=return_code,
        http_code=http_code,
        stdout=result.stdout,
        stderr=result.stderr,
        latency=av_lat,
        request_time=request_time,
        cnt_pings=cnt_pings
    )
    
    return curl_res


async def dig_host(host: str, timeout_s: int) -> dict:
    
    p = host.find("/")
    if p>0:
        host = host[:p]
    
    dns_lookup = {}
    for dns_ip in DNS_SERVERS:
        script = f"dig @{dns_ip} {host} A +short"
        args = script.split()
        result = await run_proc(args, timeout_s)
        t = re.findall("[0-9.]+",result.stdout)
        host_found = len(t)>0        
        dns_lookup[dns_ip] = t[0] if len(t)>0 else ""
    return dns_lookup
        
    

async def get_request_latency(request: Request) -> HostResponse:
    """ Get host latency based on curl or ping request. """
    
    host = request.host
    timeout_s = request.timeout_s
    
    if request.method == 'ping':
        resp = await ping_host(host, 
                               cnt_pings = request.cnt_pings, 
                               timeout_s=timeout_s)
        
    elif request.method == 'curl':
        resp = await curl_host(host, cnt_pings = request.cnt_curls, timeout_s=timeout_s) 
        if resp.is_error():
            dns_res = await dig_host(host, timeout_s=timeout_s)        
            resp.dns_resp = dns_res
    else:
        raise NotImplementedError(f"Method of the request is not supported {request}")

    return resp