import os
import platform
import re
import subprocess
import shutil


def read_file(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except (FileNotFoundError, PermissionError, IOError):
        return default


def run_cmd(cmd, timeout=3, default=None):
    if isinstance(cmd, str):
        cmd = cmd.split()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else default
    except (FileNotFoundError, PermissionError, subprocess.TimeoutExpired):
        return default


def collect_os():
    os_name = read_file("/etc/os-release")
    if os_name:
        for line in os_name.splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')

    os_name = run_cmd(["hostnamectl"], default="")
    for line in os_name.splitlines():
        if "Operating System" in line or "Operating" in line:
            parts = line.split(":", 1)
            if len(parts) == 2:
                return parts[1].strip()

    return f"{platform.system()} {platform.release()}"


def collect_kernel():
    return platform.uname().release


def collect_hostname():
    return platform.node()


def collect_uptime():
    raw = read_file("/proc/uptime")
    if raw:
        try:
            secs = float(raw.split()[0])
            days = int(secs // 86400)
            hours = int((secs % 86400) // 3600)
            mins = int((secs % 3600) // 60)
            parts = []
            if days:
                parts.append(f"{days}d")
            parts.append(f"{hours}h")
            parts.append(f"{mins}m")
            return " ".join(parts)
        except (ValueError, IndexError):
            pass

    raw = run_cmd("uptime -p")
    if raw:
        return raw.replace("up ", "")
    return "Unknown"


def collect_cpu():
    name = None
    cores = os.cpu_count() or 0
    mhz = None

    cpuinfo = read_file("/proc/cpuinfo")
    if cpuinfo:
        for line in cpuinfo.splitlines():
            if line.startswith("model name"):
                name = line.split(":", 1)[1].strip()
                break
        for line in cpuinfo.splitlines():
            if line.startswith("cpu MHz"):
                mhz = float(line.split(":", 1)[1].strip())
                break

    if not name:
        name = run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
    if not name:
        name = platform.processor() or "Unknown"

    parts = [name]
    if cores:
        parts.append(f"({cores})")
    if mhz:
        parts.append(f"@{mhz:.0f}MHz")

    return " ".join(parts)


def collect_cpu_usage():
    raw = read_file("/proc/stat")
    if raw:
        for line in raw.splitlines():
            if line.startswith("cpu "):
                parts = line.split()
                if len(parts) >= 5:
                    user = int(parts[1])
                    nice = int(parts[2])
                    sys = int(parts[3])
                    idle = int(parts[4])
                    total = user + nice + sys + idle
                    usage = ((total - idle) / total) * 100 if total else 0
                    return f"{usage:.1f}%"
    return None


def collect_ram():
    raw = read_file("/proc/meminfo")
    if raw:
        data = {}
        for line in raw.splitlines():
            parts = line.split(":")
            if len(parts) == 2:
                key = parts[0].strip()
                val = parts[1].strip().split()[0]
                try:
                    data[key] = int(val)
                except ValueError:
                    pass

        total = data.get("MemTotal", 0)
        avail = data.get("MemAvailable", 0)
        used = total - avail

        def fmt(kb):
            if kb >= 1024 * 1024:
                return f"{kb / (1024*1024):.1f}G"
            return f"{kb / 1024:.0f}M"

        return f"{fmt(used)} / {fmt(total)}"

    raw = run_cmd(["vm_stat"])
    if raw:
        return "See: vm_stat"

    raw = run_cmd(["sysctl", "-n", "hw.memsize"])
    if raw:
        total = int(raw) // (1024 * 1024)
        return f"?? / {total}M"

    return "Unknown"


def collect_swap():
    raw = read_file("/proc/meminfo")
    if raw:
        data = {}
        for line in raw.splitlines():
            parts = line.split(":")
            if len(parts) == 2:
                key = parts[0].strip()
                val = parts[1].strip().split()[0]
                try:
                    data[key] = int(val)
                except ValueError:
                    pass
        total = data.get("SwapTotal", 0)
        free = data.get("SwapFree", 0)
        used = total - free
        if total == 0:
            return "None"
        return f"{used / 1024:.0f}M / {total / 1024:.0f}M"

    return "Unknown"


def collect_disk(path="/"):
    raw = run_cmd(["df", "-h", path])
    if raw:
        lines = raw.splitlines()
        if len(lines) >= 2:
            parts = lines[1].split()
            return f"{parts[2]} / {parts[1]}"
    return "Unknown"


def collect_gpu():
    raw = run_cmd(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])
    if raw:
        lines = [l.strip() for l in raw.strip().splitlines()]
        gpus = []
        for l in lines:
            if l.startswith("NVIDIA "):
                l = l[7:]
            gpus.append(l)
        return gpus

    raw = run_cmd(["lspci"])
    if raw:
        for line in raw.splitlines():
            if "VGA" in line or "3D" in line or "Display" in line:
                parts = line.split(":", 2)
                if len(parts) >= 3:
                    return [parts[2].strip()]

    raw = run_cmd(["system_profiler", "SPDisplaysDataType"])
    if raw:
        for line in raw.splitlines():
            if "Chipset Model" in line or "VRAM" in line:
                val = line.split(":", 1)[1].strip()
                return [val]

    return None


def collect_temp():
    temps = []

    raw = read_file("/sys/class/thermal/thermal_zone0/temp")
    if raw:
        try:
            c = int(raw.strip()) / 1000
            temps.append(f"CPU: {c:.1f}°C")
        except ValueError:
            pass

    for i in range(10):
        path = f"/sys/class/thermal/thermal_zone{i}/temp"
        label_path = f"/sys/class/thermal/thermal_zone{i}/type"
        label = read_file(label_path)
        raw = read_file(path)
        if raw and label:
            try:
                c = int(raw.strip()) / 1000
                temps.append(f"{label.strip()}: {c:.1f}°C")
            except ValueError:
                pass

    if not temps:
        raw = run_cmd(["sensors", "-u"])
        if raw:
            for line in raw.splitlines():
                if "temp1_input" in line:
                    try:
                        val = float(line.split()[-1])
                        temps.append(f"Sensor: {val:.1f}°C")
                        break
                    except ValueError:
                        pass

    return temps if temps else None


def collect_load():
    raw = read_file("/proc/loadavg")
    if raw:
        parts = raw.split()
        if len(parts) >= 3:
            return f"{parts[0]} {parts[1]} {parts[2]}"
    raw = run_cmd(["sysctl", "-n", "vm.loadavg"])
    if raw:
        return raw.strip()
    return None


def collect_processes():
    raw = read_file("/proc/loadavg")
    if raw:
        parts = raw.split()
        if len(parts) >= 4:
            return parts[3]
    return None


def collect_network():
    interfaces = []
    raw = run_cmd(["ip", "-o", "addr", "show"])
    if raw:
        for line in raw.splitlines():
            parts = line.split()
            if len(parts) >= 4:
                iface = parts[1].rstrip(":")
                ip = parts[3]
                if iface != "lo":
                    interfaces.append((iface, ip))
        return interfaces

    raw = run_cmd(["ifconfig"])
    if raw:
        current_iface = ""
        for line in raw.splitlines():
            m = re.match(r"^(\w+):", line)
            if m and m.group(1) != "lo":
                current_iface = m.group(1)
            m = re.match(r"\s+inet\s+(\S+)", line)
            if m and current_iface:
                interfaces.append((current_iface, m.group(1)))
        return interfaces

    return None


def collect_packages():
    if shutil.which("dpkg"):
        raw = run_cmd(["dpkg", "--list"])
        if raw:
            count = sum(1 for line in raw.splitlines() if line.startswith("ii"))
            return f"{count} (dpkg)"
    if shutil.which("rpm"):
        raw = run_cmd(["rpm", "-qa"])
        if raw:
            count = len(raw.splitlines())
            return f"{count} (rpm)"
    if shutil.which("pacman"):
        raw = run_cmd(["pacman", "-Q"])
        if raw:
            count = len(raw.splitlines())
            return f"{count} (pacman)"
    return None


def collect_shell():
    return os.environ.get("SHELL", "").split("/")[-1] or None


def collect_terminal():
    return os.environ.get("TERM") or None


def collect_desktop():
    return os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or None


def collect_resolution():
    raw = run_cmd(["xrandr", "--current"])
    if raw:
        for line in raw.splitlines():
            if " connected" in line and "x" in line:
                m = re.search(r"(\d+x\d+)", line)
                if m:
                    return m.group(1)
    return None


COLLECTORS = {
    "os": ("OS", collect_os),
    "host": ("Host", collect_hostname),
    "kernel": ("Kernel", collect_kernel),
    "uptime": ("Uptime", collect_uptime),
    "cpu": ("CPU", collect_cpu),
    "cpu_usage": ("CPU Usage", collect_cpu_usage),
    "ram": ("RAM", collect_ram),
    "swap": ("Swap", collect_swap),
    "disk": ("Disk", collect_disk),
    "gpu": ("GPU", collect_gpu),
    "temp": ("Temperature", collect_temp),
    "load": ("Load", collect_load),
    "processes": ("Processes", collect_processes),
    "network": ("Network", collect_network),
    "packages": ("Packages", collect_packages),
    "shell": ("Shell", collect_shell),
    "terminal": ("Terminal", collect_terminal),
    "desktop": ("Desktop", collect_desktop),
    "resolution": ("Resolution", collect_resolution),
}

SECTIONS = {
    "system": ["os", "host", "kernel", "uptime"],
    "hardware": ["cpu", "cpu_usage", "ram", "swap", "disk", "gpu", "temp"],
    "status": ["load", "processes"],
    "network": ["network"],
    "software": ["packages", "shell", "terminal", "desktop", "resolution"],
}
