"""Spike: start a smol cloud machine serving a page and print its public port link."""
import os
import sys
import time
import urllib.request

from dotenv import load_dotenv
from smol import ConnectOptions, ExecOptions, Machine, MachineConfig, PortSpec

load_dotenv()
conn = ConnectOptions(target="cloud", api_key=os.environ["SMOL_CLOUD_TOKEN"])
m = Machine.create(
    MachineConfig(
        name="owed-spike",
        image="python:3.12-slim",
        ports=[PortSpec(host=8000, guest=8000)],
        auto_stop_seconds=600,
        ttl_seconds=1800,
        wait_for_ports=False,
    ),
    conn,
)
try:
    print("machine", m.id, m.state())
    m.write_file("/workspace/index.html", "<h1>owed spike ok</h1>")
    m.exec(["sh", "-c", "cd /workspace && python -m http.server 8000 --bind 0.0.0.0"],
           ExecOptions(background=True))
    time.sleep(3)
    print("url", m.url())
    links = m.port_links()
    print("links", links)
    link = links.get(8000) or next(iter(links.values()))
    body = urllib.request.urlopen(link, timeout=30).read()[:200]
    print("fetched", body)
finally:
    if "--keep" not in sys.argv:
        m.delete()
        print("deleted")
