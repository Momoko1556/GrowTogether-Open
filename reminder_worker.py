#!/usr/bin/env python3
"""Optional local terminal reminder runner. No chat or push service is used."""
import argparse
import os
import time
from app import core_for, data_dir
from core import DomainError

def run_once(core, emit):
    """Emit only deliberately accepted, title-free messages and record emission after success."""
    count=0
    for item in core.call("reminders",{})["due"]:
        line="与君共进：七天复盘可以开始了。" if item["type"]=="review" else "与君共进：可以到成长面板查看今天的进度。"
        emit(line)
        try:
            core.call("ack_reminder",{"key":item["key"]})
        except DomainError as e:
            if e.status!=409:
                raise
        count+=1
    return count

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir")
    p.add_argument("--profile",default=os.environ.get("GROW_PROFILE","local"))
    p.add_argument("--watch",action="store_true",help="Run in an open terminal, polling every 60 seconds")
    p.add_argument("--deliver-terminal",action="store_true",required=True,help="Accept terminal output as this profile's reminder channel")
    a=p.parse_args()
    os.umask(0o077)
    core=core_for(data_dir(a.data_dir),a.profile)
    try:
        while True:
            run_once(core,lambda line: print(line,flush=True))
            if not a.watch:
                return 0
            time.sleep(60)
    except KeyboardInterrupt:
        return 0

if __name__=="__main__":
    raise SystemExit(main())
