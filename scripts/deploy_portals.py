"""Deploy the fake portals to a smol cloud machine and print the public link Notte should use.

Usage: uv run python scripts/deploy_portals.py        (prints PORTALS_URL; machine stops after 2h idle)
       uv run python scripts/deploy_portals.py --down (deletes it)
"""
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from smol import ConnectOptions, ExecOptions, Machine, MachineConfig, PortSpec

NAME = "owed-portals"
load_dotenv()
conn = ConnectOptions(target="cloud", api_key=os.environ["SMOL_CLOUD_TOKEN"])

for old in Machine.list(conn):  # replace any previous deployment
    if old.name == NAME:
        Machine.connect(old.id, conn).delete()
        print("deleted old", old.id)
if "--down" in sys.argv:
    sys.exit()

m = Machine.create(MachineConfig(
    name=NAME, image="python:3.12-slim", network=True,
    ports=[PortSpec(host=8000, guest=8000)],
    auto_stop_seconds=7200, ttl_seconds=8 * 3600, wait_for_ports=False,
), conn)
src = Path(__file__).resolve().parents[1] / "src/owed/portals/app.py"
m.write_file("/workspace/app.py", src.read_text())
for name in ("settlements.json", "lookups.json"):
    m.write_file(f"/workspace/{name}", (src.parents[3] / "data" / name).read_text())
r = m.exec(["pip", "install", "-q", "fastapi", "uvicorn", "python-multipart"])
r.assert_success()
m.exec(["sh", "-c", "cd /workspace && uvicorn app:app --host 0.0.0.0 --port 8000"], ExecOptions(background=True, env={"PORTAL_PASSWORD": os.environ["PORTAL_PASSWORD"]}))  # fake login
time.sleep(4)
link = m.port_links()[8000]
print(f"PORTALS_URL={link}")
