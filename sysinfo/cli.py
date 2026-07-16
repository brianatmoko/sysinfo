import argparse
import sys
from sysinfo.collectors import COLLECTORS, SECTIONS
from sysinfo import formatter as fmt


def main():
    parser = argparse.ArgumentParser(
        description="sysinfo — system information",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Sections:
  system     OS, host, kernel, uptime
  hardware   CPU, RAM, disk, GPU, temp
  status     load, processes
  network    IP addresses
  software   packages, shell, terminal, desktop

Examples:
  sysinfo                         # Compact system info
  sysinfo --full                  # All available info
  sysinfo --section hardware      # Only hardware info
  sysinfo --select os,ram,disk    # Pick specific fields
  sysinfo --format json           # JSON output
  sysinfo --format csv            # CSV output
""",
    )

    parser.add_argument("--full", "-f", action="store_true",
                        help="Show all available info")
    parser.add_argument("--section", "-s", nargs="+",
                        choices=list(SECTIONS.keys()),
                        help="Show specific section(s)")
    parser.add_argument("--select", "-S",
                        help="Comma-separated field names to show")
    parser.add_argument("--format", "-F", choices=["human", "json", "csv"],
                        default="human", help="Output format")
    parser.add_argument("--compact", "-C", action="store_true",
                        help="Compact output (key: val per line)")

    args = parser.parse_args()

    # Determine which fields to collect
    if args.select:
        keys = [k.strip() for k in args.select.split(",") if k.strip() in COLLECTORS]
    elif args.section:
        keys = []
        for s in args.section:
            keys.extend(SECTIONS.get(s, []))
    elif args.full:
        keys = list(COLLECTORS.keys())
    else:
        keys = SECTIONS["system"] + SECTIONS["hardware"] + ["load"]

    # Collect data
    data = {}
    section_data = {}

    for key in keys:
        collector = COLLECTORS.get(key)
        if not collector:
            continue
        label, func = collector
        try:
            val = func()
        except Exception:
            val = None
        data[key] = val
        section_data.setdefault(label.rsplit(" ", 1)[0] if " " in label else "Info", {})[label] = val

    if args.format == "json":
        print(fmt.fmt_json(data))
    elif args.format == "csv":
        print(fmt.fmt_csv(data))
    elif args.compact:
        flat = {}
        for key, collector in COLLECTORS.items():
            if key in data:
                flat[collector[0]] = data[key]
        print(fmt.fmt_compact(flat))
    else:
        sections_used = set()
        for key in keys:
            for sname, skeys in SECTIONS.items():
                if key in skeys:
                    sections_used.add(sname)

        for sname in ["system", "hardware", "status", "network", "software"]:
            if sname in sections_used:
                section_keys = [k for k in SECTIONS[sname] if k in data]
                items = [(COLLECTORS[k][0], data[k]) for k in section_keys if data.get(k) is not None]
                if items:
                    print(fmt.fmt_section(sname.capitalize(), items))


if __name__ == "__main__":
    main()
