#!/usr/bin/env python3
"""Demo with fictional data in a disposable local directory; no real profile writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from app import core_for, make_server

def main():
    with TemporaryDirectory(prefix="growtogether-demo-") as temp:
        directory=Path(temp)
        c=core_for(directory,"local")
        p=c.call("save_protocol",{"mentor_name":"白榆（演示）","timezone":"Asia/Shanghai","style":"gentle","intensity":2,"confirmed":True,
                                   "survey":{"隐私约定":"仅在本地保存虚构的演示进度"}})
        for record in [
            {"name":"英语散步","cadence":"daily","target":20,"minimum":20,"unit":"分钟","category":"学习",
             "reward_title":"窗边书签","reward_threshold":20,"reward_rules":[{"tier":"weekly","title":"星庭双语来信","type":"story","threshold":5}]},
            {"name":"适合自己的运动","cadence":"weekly","target":3,"unit":"次","category":"运动","reward_title":"运动主题纪念卡","reward_type":"story"},
        ]:
            c.call("create_goal",record)
        server=make_server(directory,0)
        print(f"虚构案例，退出后清除：http://127.0.0.1:{server.server_port}",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()

if __name__=="__main__":
    main()
