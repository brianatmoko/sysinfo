RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
WHITE = "\033[97m"
GRAY = "\033[38;5;245m"
RED = "\033[91m"


def fmt_value(val):
    if val is None:
        return f"{GRAY}N/A{RESET}"
    if isinstance(val, list):
        if len(val) == 1:
            return str(val[0])
        return "\n" + "\n".join(f"  {GRAY}└─{RESET} {CYAN}{v}{RESET}" for v in val)
    if isinstance(val, tuple):
        return f"{val[0]} {val[1]}"
    return str(val)


def fmt_section(name, data):
    lines = [f"\n  {BOLD}{name}{RESET}"]
    lines.append(f"  {'─' * 40}")
    for key, val in data:
        label = key.ljust(18)
        formatted = fmt_value(val)
        if isinstance(val, list) and len(val) > 1:
            lines.append(f"  {label}{formatted.split(chr(10))[0]}")
            for extra in formatted.split(chr(10))[1:]:
                lines.append(f"  {'':18}{extra}")
        else:
            lines.append(f"  {label}{formatted}")
    return "\n".join(lines)


def fmt_compact(data):
    key_len = max(len(k) for k in data)
    lines = []
    for key, val in data.items():
        formatted = fmt_value(val)
        line = f"  {key:<{key_len}}  {formatted}"
        if isinstance(val, list) and len(val) > 1:
            lines.append(line.split("\n")[0])
            for extra in line.split("\n")[1:]:
                lines.append(extra)
        else:
            lines.append(line)
    return "\n".join(lines)


def fmt_json(data):
    import json
    return json.dumps(data, indent=2, default=str)


def fmt_csv(data):
    lines = ["Key,Value"]
    for key, val in data.items():
        if isinstance(val, list):
            v = "; ".join(str(x) for x in val)
        else:
            v = str(val).replace(",", ";")
        lines.append(f"{key},{v}")
    return "\n".join(lines)
