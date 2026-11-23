from __future__ import annotations

import platform
import time


class SystemMonitor:
    def snapshot(self) -> dict[str, object]:
        try:
            import psutil
            memory=psutil.virtual_memory(); disk=psutil.disk_usage('/')
            net=psutil.net_io_counters()
            return {"platform":platform.platform(),"cpu_percent":psutil.cpu_percent(interval=0.05),"memory_percent":memory.percent,"disk_percent":disk.percent,"network_sent":net.bytes_sent,"network_recv":net.bytes_recv,"boot":time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(psutil.boot_time())),"available":True}
        except ImportError:
            return {"platform":platform.platform(),"available":False,"message":"Installe l’extra monitor : pip install -e '.[monitor]'"}

    def connections(self) -> list[dict[str, object]]:
        try:
            import psutil
            result=[]
            for connection in psutil.net_connections(kind="inet"):
                result.append({"status":connection.status,"local":str(connection.laddr),"remote":str(connection.raddr) if connection.raddr else ""})
            return result[:100]
        except Exception:
            return []
